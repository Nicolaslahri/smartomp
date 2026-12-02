"""NickFlix AI front door.

Listens on :8090 (home network + Tailscale) and passes every request straight through to
the model server (llama.cpp on 127.0.0.1:8089), streaming included.

One extra model, "nickflix-web": the same model WITH INTERNET ACCESS as tools it calls itself
(web_search via self-hosted SearXNG, open_url), in a tool loop run here on the server.
For each chat request to it:
  1. ask the model (short, no thinking) whether the last message needs the web, and for queries;
  2. search SearXNG (self-hosted, no API keys), read the top pages;
  3. add the results as context and answer with the base model, citing [n] sources.
Apps need no search settings: choosing the model "nickflix-web" is enough.
"""
import asyncio
import heapq
import datetime as dt
import json
import os
import re

import trafilatura
from aiohttp import ClientSession, ClientTimeout, web

UPSTREAM = os.environ.get("UPSTREAM", "http://127.0.0.1:8089")
SEARXNG = os.environ.get("SEARXNG", "http://127.0.0.1:8898")
LISTEN = [x.strip() for x in os.environ.get("LISTEN", "0.0.0.0:8090").split(",") if x.strip()]
WEB_MODEL = "nickflix-web"
BASE_MODEL = "qwen3.8-27b"
HOP = {"host", "content-length", "transfer-encoding", "connection", "accept-encoding"}

session: ClientSession = None  # type: ignore

# Server-wide thinking level, set from the AI page (home.shizuka.in/ai) via datatrack.
# off = no thinking (short replies, small context); low / medium = think first.
SETTINGS_FILE = os.environ.get("SETTINGS_FILE", "/data/settings.json")
THINKING_LEVELS = ("off", "low", "medium")
settings = {"thinking": "medium"}
try:
    with open(SETTINGS_FILE) as f:
        settings.update(json.load(f))
except (OSError, ValueError):
    pass


def save_settings():
    tmp = SETTINGS_FILE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(settings, f)
    os.replace(tmp, SETTINGS_FILE)


def apply_thinking(body):
    """Add the server-wide thinking level, unless the app chose one itself."""
    kw = dict(body.get("chat_template_kwargs") or {})
    if "enable_thinking" in kw or "reasoning_effort" in kw:
        return body
    level = settings.get("thinking", "medium")
    if level == "off":
        kw["enable_thinking"] = False
    else:
        kw["reasoning_effort"] = level
    return {**body, "chat_template_kwargs": kw}


# ---------- Priority device ----------
# The model has one slot (-np 1), so requests are served one at a time. Requests from
# PRIORITY_IPS jump the queue, and (PREEMPT=1) cut off a running request from any other
# device, which then gets a dropped connection and can retry behind it.
PRIORITY_IPS = {x.strip() for x in os.environ.get("PRIORITY_IPS", "").split(",") if x.strip()}
PREEMPT = os.environ.get("PREEMPT", "1") == "1"
GATED = ("completion", "/v1/messages", "/v1/responses", "/infill")


class Gate:
    """One request at a time; priority waiters first, FIFO within a class."""

    def __init__(self):
        self.holder = None      # (task, prio) while held
        self.waiters = []       # heap of (0 prio / 1 normal, seq, future)
        self.seq = 0

    async def acquire(self, prio):
        me = asyncio.current_task()
        if self.holder is None and not self.waiters:
            self.holder = (me, prio)
            return
        if prio and PREEMPT and self.holder and self.holder[0] is not None and not self.holder[1]:
            log("priority: cutting off a request from another device")
            self.holder[0].cancel()
        fut = asyncio.get_running_loop().create_future()
        self.seq += 1
        heapq.heappush(self.waiters, (0 if prio else 1, self.seq, fut))
        try:
            await fut
        except asyncio.CancelledError:
            if fut.done() and not fut.cancelled():
                self.release()     # it was handed to us as we were cancelled: pass it on
            else:
                fut.cancel()
            raise
        self.holder = (me, prio)

    def release(self):
        self.holder = None
        while self.waiters:
            _, _, fut = heapq.heappop(self.waiters)
            if not fut.done():
                self.holder = (None, None)   # reserved until the waiter wakes
                fut.set_result(None)
                return


gate = Gate()


def log(*a):
    print(dt.datetime.now().strftime("%H:%M:%S"), *a, flush=True)


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(p.get("text", "") for p in content if isinstance(p, dict) and p.get("type") == "text")
    return ""


async def ask_model(messages, max_tokens=200):
    body = {"model": BASE_MODEL, "messages": messages, "max_tokens": max_tokens, "temperature": 0,
            "stream": False, "chat_template_kwargs": {"enable_thinking": False}}
    async with session.post(UPSTREAM + "/v1/chat/completions", json=body, timeout=ClientTimeout(total=60)) as r:
        d = await r.json()
    return (d.get("choices") or [{}])[0].get("message", {}).get("content") or ""


async def plan_search(messages):
    """-> list of queries (empty = no search needed)."""
    today = dt.date.today().strftime("%A %d %B %Y")
    users = [text_of(m.get("content")) for m in messages if m.get("role") == "user"]
    if not users or not users[-1].strip():
        return []
    recent = "\n".join(f"- {u[:400]}" for u in users[-3:-1])
    router = [
        {"role": "system", "content": (
            f"Today is {today}. You decide whether answering the user's LAST message needs a live web search. "
            "Search for: news, current events, prices, weather, sports, releases, anything after 2025, specific "
            "websites/products/people you may not know well, or when the user asks to look something up. "
            "Do NOT search for: greetings, coding help, maths, writing, general knowledge you are sure of. "
            'Reply with ONLY compact JSON: {"search": true or false, "recent": true or false, "queries": ["...", "..."]} '
            "with at most 2 short, specific search queries in English. Set recent=true when the answer depends on "
            "the last few weeks (news, latest results, today's prices, new releases); then include the month and "
            "year in the queries.")},
        {"role": "user", "content": (f"Earlier messages:\n{recent}\n\n" if recent else "") + f"LAST message:\n{users[-1][:1500]}"},
    ]
    try:
        out = await ask_model(router)
        m = re.search(r"\{.*\}", out, re.S)
        plan = json.loads(m.group(0)) if m else {}
        if plan.get("search"):
            qs = [q for q in plan.get("queries", []) if isinstance(q, str) and q.strip()][:2]
            return [(q, bool(plan.get("recent"))) for q in qs]
    except Exception as e:
        log("plan failed:", e)
    return []


async def searx(q, recent=False):
    """Recent topics: news from the last month first, then general results."""
    params = {"q": q, "format": "json", "language": "en"}
    if recent:
        params.update(categories="news,general", time_range="month")
    try:
        async with session.get(SEARXNG + "/search", params=params, timeout=ClientTimeout(total=12)) as r:
            d = await r.json(content_type=None)
        res = d.get("results", [])
        if recent:  # newest first when SearXNG gives a date
            res.sort(key=lambda x: x.get("publishedDate") or "", reverse=True)
        return res[:6]
    except Exception as e:
        log("searx failed:", q, e)
        return []


async def read_page(url, limit=2500):
    try:
        async with session.get(url, timeout=ClientTimeout(total=7),
                               headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) NickFlixAI/1.0"}) as r:
            if r.status != 200 or "html" not in r.headers.get("content-type", ""):
                return ""
            html = await r.text(errors="ignore")
        text = await asyncio.to_thread(trafilatura.extract, html, include_comments=False, include_tables=True)
        return (text or "")[:limit]
    except Exception:
        return ""


async def web_context(queries):
    found = await asyncio.gather(*(searx(q, r) for q, r in queries))
    seen, results = set(), []
    for lst in found:
        for x in lst:
            u = x.get("url")
            if u and u not in seen:
                seen.add(u)
                results.append(x)
    results = results[:8]
    pages = await asyncio.gather(*(read_page(x["url"]) for x in results[:5]))
    blocks = []
    for i, x in enumerate(results, 1):
        body = pages[i - 1] if i <= 5 and pages[i - 1] else (x.get("content") or "")
        when = f" ({x['publishedDate'][:10]})" if x.get("publishedDate") else ""
        blocks.append(f"[{i}] {x.get('title', '')}{when}\nURL: {x['url']}\n{body.strip()[:2200]}")
    return results, "\n\n".join(blocks)


# ---------- the model's own tools: it KNOWS it has internet access and calls them itself ----------
TOOLS = [
    {"type": "function", "function": {
        "name": "web_search",
        "description": "Search the internet (Google, Bing, DuckDuckGo and more). Returns the top results with the text of the best pages. Use it for anything current, specific or that you are not sure about.",
        "parameters": {"type": "object", "properties": {
            "query": {"type": "string", "description": "Short, specific search query"},
            "recent": {"type": "boolean", "description": "true for news or anything from the last few weeks"}},
            "required": ["query"]}}},
    {"type": "function", "function": {
        "name": "open_url",
        "description": "Open a web page and read its main text. Use it for a link the user gives you, or to read a search result in full.",
        "parameters": {"type": "object", "properties": {"url": {"type": "string"}}, "required": ["url"]}}},
]
MAX_ROUNDS = 5


def system_note():
    today = dt.date.today().strftime("%A %d %B %Y")
    return (f"You are NickFlix AI. Today is {today}. You HAVE live internet access through two tools: "
            "web_search (search the web) and open_url (read a page). Use them whenever a question needs current, "
            "local or specific information, when the user gives you a link, or asks you to look something up. "
            "You may call them several times (search, read a page, search again more precisely). Do not search for "
            "things you clearly know (coding, maths, writing). When you used the web, cite sources inline as [n] "
            "and list the URLs at the end. Never say you cannot browse the internet.")


async def run_tool(name, args):
    if name == "web_search":
        q = str(args.get("query", "")).strip()
        if not q:
            return "error: empty query"
        results, ctx = await web_context([(q, bool(args.get("recent")))])
        log(f"tool web_search: {q!r} recent={bool(args.get('recent'))} -> {len(results)} results")
        return ctx or "No results."
    if name == "open_url":
        url = str(args.get("url", "")).strip()
        text = await read_page(url, limit=8000) if url.startswith("http") else ""
        log(f"tool open_url: {url} -> {len(text)} chars")
        return text or "Could not read that page (blocked, not HTML, or empty)."
    return f"error: unknown tool {name}"


def sse(obj):
    return ("data: " + json.dumps(obj) + "\n\n").encode()


async def handle_web_chat(request, body):
    # An app that brings its own tools keeps them; then we fall back to searching up front.
    if body.get("tools"):
        return await handle_web_chat_prefetch(request, body)
    want_stream = bool(body.get("stream"))
    messages = list(body.get("messages", []))
    note = system_note()
    if messages and messages[0].get("role") == "system":
        messages[0] = {**messages[0], "content": note + "\n\n" + text_of(messages[0].get("content"))}
    else:
        messages.insert(0, {"role": "system", "content": note})
    base = {k: v for k, v in body.items() if k not in ("messages", "model", "stream", "tools", "tool_choice")}
    created = int(dt.datetime.now().timestamp())
    cid = f"chatcmpl-web-{created}"
    resp = None
    if want_stream:
        resp = web.StreamResponse(status=200, headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache"})
        await resp.prepare(request)

    async def emit(delta, finish=None):
        await resp.write(sse({"id": cid, "object": "chat.completion.chunk", "created": created, "model": WEB_MODEL,
                              "choices": [{"index": 0, "delta": delta, "finish_reason": finish}]}))

    answer, usage = "", None
    for rnd in range(MAX_ROUNDS + 1):
        req = {**base, "model": BASE_MODEL, "messages": messages, "stream": True}
        if rnd < MAX_ROUNDS:
            req.update(tools=TOOLS, tool_choice="auto")
        calls, content = {}, ""
        async with session.post(UPSTREAM + "/v1/chat/completions", json=req,
                                timeout=ClientTimeout(total=None, sock_read=900)) as up:
            if up.status != 200:
                err = await up.text()
                if want_stream:
                    await emit({"content": f"[server error {up.status}] {err[:300]}"}, "stop")
                    await resp.write(b"data: [DONE]\n\n")
                    return resp
                return web.json_response({"error": err[:500]}, status=up.status)
            buf = b""
            async for chunk in up.content.iter_any():
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line.startswith(b"data:") or line == b"data: [DONE]":
                        continue
                    try:
                        d = json.loads(line[5:])
                    except ValueError:
                        continue
                    usage = d.get("usage") or usage
                    for ch in d.get("choices", []):
                        dl = ch.get("delta", {})
                        for tc in dl.get("tool_calls") or []:
                            c = calls.setdefault(tc.get("index", 0), {"id": "", "name": "", "args": ""})
                            c["id"] = tc.get("id") or c["id"]
                            fn = tc.get("function") or {}
                            c["name"] = fn.get("name") or c["name"]
                            c["args"] += fn.get("arguments") or ""
                        if dl.get("reasoning_content") and want_stream:
                            await emit({"reasoning_content": dl["reasoning_content"]})
                        if dl.get("content"):
                            content += dl["content"]
                            if want_stream:
                                await emit({"content": dl["content"]})
        if not calls:
            answer = content
            break
        # The model asked for tools: run them, show a short status, and go round again.
        tool_calls = [{"id": c["id"] or f"call_{i}", "type": "function", "function": {"name": c["name"], "arguments": c["args"] or "{}"}}
                      for i, c in sorted(calls.items())]
        messages.append({"role": "assistant", "content": content or None, "tool_calls": tool_calls})
        for tc in tool_calls:
            try:
                args = json.loads(tc["function"]["arguments"] or "{}")
            except ValueError:
                args = {}
            label = args.get("query") or args.get("url") or ""
            if want_stream:
                await emit({"reasoning_content": f"\n🔎 {tc['function']['name']}: {label}\n"})
            out = await run_tool(tc["function"]["name"], args)
            messages.append({"role": "tool", "tool_call_id": tc["id"], "content": out[:16000]})
    if want_stream:
        await emit({}, "stop")
        await resp.write(b"data: [DONE]\n\n")
        await resp.write_eof()
        return resp
    return web.json_response({"id": cid, "object": "chat.completion", "created": created, "model": WEB_MODEL,
                              "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
                              "usage": usage or {}})


async def handle_web_chat_prefetch(request, body):
    messages = body.get("messages", [])
    queries = await plan_search(messages)
    if queries:
        results, ctx = await web_context(queries)
        log(f"web: {[q for q, _ in queries]} recent={queries[0][1]} -> {len(results)} results")
        if ctx:
            today = dt.date.today().strftime("%d %B %Y")
            note = (f"Live web search results, fetched {today} for the user's latest message "
                    f"(queries: {', '.join(q for q, _ in queries)}):\n\n{ctx}\n\n"
                    "Use these results when they are relevant. Cite sources inline as [n] and list the URLs you "
                    "used at the end. If the results do not answer the question, say so.")
            if messages and messages[0].get("role") == "system":
                messages = [{**messages[0], "content": text_of(messages[0].get("content")) + "\n\n" + note}] + messages[1:]
            else:
                messages = [{"role": "system", "content": note}] + messages
    else:
        log("web: no search needed")
    body = {**body, "model": BASE_MODEL, "messages": messages}
    return await forward(request, json.dumps(body).encode())


async def forward(request, data: bytes):
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
    url = UPSTREAM + request.rel_url.path_qs
    async with session.request(request.method, url, data=data, headers=headers,
                               timeout=ClientTimeout(total=None, sock_read=900)) as up:
        resp = web.StreamResponse(status=up.status, headers={k: v for k, v in up.headers.items() if k.lower() not in HOP})
        await resp.prepare(request)
        async for chunk in up.content.iter_any():
            await resp.write(chunk)
        await resp.write_eof()
        return resp


async def handle(request):
    if request.method == "POST" and any(g in request.rel_url.path for g in GATED):
        prio = request.remote in PRIORITY_IPS
        await gate.acquire(prio)
        try:
            return await _handle(request)
        finally:
            gate.release()
    return await _handle(request)


async def _handle(request):
    data = await request.read()
    path = request.rel_url.path
    if path == "/nickflix/settings":
        if request.method == "POST":
            t = request.rel_url.query.get("thinking", "")
            if t not in THINKING_LEVELS:
                return web.json_response({"ok": False, "reason": "thinking must be off, low or medium"}, status=400)
            settings["thinking"] = t
            save_settings()
            log("settings: thinking ->", t)
        return web.json_response({"ok": True, **settings})
    if request.method == "GET" and path in ("/v1/models", "/models"):
        async with session.get(UPSTREAM + path) as r:
            d = await r.json(content_type=None)
        lst = d.get("data", [])
        if lst and not any(m.get("id") == WEB_MODEL for m in lst):
            lst.append({**lst[0], "id": WEB_MODEL, "owned_by": "nickflix (web search)"})
        if isinstance(d.get("models"), list) and d["models"]:
            d["models"].append({**d["models"][0], "name": WEB_MODEL, "model": WEB_MODEL})
        return web.json_response(d)
    if request.method == "POST" and path in ("/v1/chat/completions", "/chat/completions") and data:
        try:
            body = json.loads(data)
        except ValueError:
            body = None
        if isinstance(body, dict):
            body = apply_thinking(body)
            if body.get("model") == WEB_MODEL:
                return await handle_web_chat(request, body)
            data = json.dumps(body).encode()
    return await forward(request, data)


async def main():
    global session
    session = ClientSession()
    app = web.Application(client_max_size=64 * 1024 ** 2)
    app.router.add_route("*", "/{tail:.*}", handle)
    runner = web.AppRunner(app)
    await runner.setup()
    for hp in LISTEN:
        host, port = hp.rsplit(":", 1)
        await web.TCPSite(runner, host, int(port)).start()
        log("listening on", hp)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
