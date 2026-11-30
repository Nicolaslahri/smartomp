"""NickFlix AI front door.

Listens on :8090 (home network + Tailscale) and passes every request straight through to
the model server (llama.cpp on 127.0.0.1:8089), streaming included.

One extra model, "nickflix-web": the same model with live web search done here on the server.
For each chat request to it:
  1. ask the model (short, no thinking) whether the last message needs the web, and for queries;
  2. search SearXNG (self-hosted, no API keys), read the top pages;
  3. add the results as context and answer with the base model, citing [n] sources.
Apps need no search settings: choosing the model "nickflix-web" is enough.
"""
import asyncio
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


async def read_page(url):
    try:
        async with session.get(url, timeout=ClientTimeout(total=7),
                               headers={"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) NickFlixAI/1.0"}) as r:
            if r.status != 200 or "html" not in r.headers.get("content-type", ""):
                return ""
            html = await r.text(errors="ignore")
        text = await asyncio.to_thread(trafilatura.extract, html, include_comments=False, include_tables=True)
        return (text or "")[:2500]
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


async def handle_web_chat(request, body):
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
    data = await request.read()
    path = request.rel_url.path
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
        if isinstance(body, dict) and body.get("model") == WEB_MODEL:
            return await handle_web_chat(request, body)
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
