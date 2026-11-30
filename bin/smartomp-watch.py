#!/usr/bin/env python3
"""Live view of what omp is doing: follows the newest omp session log and prints each step as it happens.
Usage: smartomp watch        (Ctrl+C to stop)"""
import glob, json, os, sys, time

def newest():
    files = glob.glob(os.path.expanduser("~/.omp/agent/sessions/*/*.jsonl"))
    return max(files, key=os.path.getmtime) if files else None

C = {"tool": "\033[36m", "text": "\033[37m", "think": "\033[90m", "ok": "\033[32m", "err": "\033[31m", "end": "\033[0m"}

def show(d):
    t = d.get("timestamp", "")[11:19]
    if d.get("type") == "custom" and d.get("customType") == "tool_execution_start":
        a = d["data"].get("args", {})
        what = a.get("command") or a.get("path") or a.get("code") or json.dumps(a)[:200]
        intent = d["data"].get("intent") or ""
        print(f"{C['tool']}{t} ▶ {d['data']['toolName']}{C['end']} {intent}\n    {str(what)[:300].replace(chr(10), ' ⏎ ')}", flush=True)
    m = d.get("message") or {}
    if m.get("role") == "assistant":
        for part in m.get("content", []):
            if part.get("type") == "text" and part.get("text", "").strip():
                print(f"{C['text']}{t} 💬 {part['text'].strip()[:600]}{C['end']}", flush=True)
            elif part.get("type") == "thinking" and part.get("thinking", "").strip():
                print(f"{C['think']}{t} 💭 {part['thinking'].strip()[:200]}{C['end']}", flush=True)
    if m.get("role") == "toolResult":
        txt = json.dumps(m.get("content", ""))[:160]
        bad = m.get("isError") or "error" in txt.lower()
        print(f"{C['err'] if bad else C['ok']}    ↳ {txt}{C['end']}", flush=True)

cur, pos = None, 0
print("watching omp sessions… (Ctrl+C to stop)", flush=True)
while True:
    f = newest()
    if f and f != cur:
        cur, pos = f, 0
        print(f"\n=== session {os.path.basename(f)} ===", flush=True)
    if cur:
        with open(cur) as fh:
            fh.seek(pos)
            for line in fh:
                if not line.endswith("\n"):
                    break
                pos += len(line.encode())
                try: show(json.loads(line))
                except Exception: pass
    time.sleep(0.5)
