#!/usr/bin/env python3
"""Generic greedy chat generation against an OpenAI-compatible server, resumable.

Input jsonl rows need "key" (or "id") and "prompt". Output jsonl rows: {"key", "prompt", "response",
"finish", "completion_tokens", "wall"} — the "prompt"/"response" pair is what IFBench's run_eval reads.

usage: gen_chat.py IN.jsonl OUT.jsonl [--base URL] [--model M] [--max-tokens N] [--reasoning none]
"""
import argparse, json, time, urllib.request
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--base", default="http://127.0.0.1:8000")
ap.add_argument("--model", default="deepseek-v4.1-flash")
ap.add_argument("--max-tokens", type=int, default=4096)
ap.add_argument("--reasoning", default="none")
a = ap.parse_args()

rows = [json.loads(l) for l in open(a.inp) if l.strip()]
out = Path(a.out)
done = {json.loads(l)["key"] for l in out.open()} if out.exists() else set()
print(f"{len(rows)} prompts, {len(done)} done", flush=True)
for n, r in enumerate(rows):
    key = str(r.get("key", r.get("id", n)))
    if key in done:
        continue
    body = {"model": a.model, "messages": [{"role": "user", "content": r["prompt"]}], "max_tokens": a.max_tokens,
            "temperature": 0, "top_k": 1, "seed": 1, "reasoning_effort": a.reasoning}
    req = urllib.request.Request(a.base + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    d = json.loads(urllib.request.urlopen(req, timeout=7200).read())
    ch = d["choices"][0]; u = d.get("usage") or {}
    rec = {"key": key, "prompt": r["prompt"], "response": ch["message"].get("content") or "",
           "finish": ch.get("finish_reason"), "prompt_tokens": u.get("prompt_tokens"),
           "completion_tokens": u.get("completion_tokens"), "wall": round(time.time() - t0, 2)}
    with out.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"[{n + 1}/{len(rows)}] {key} {rec['wall']:6.1f} s {rec['completion_tokens']} tok finish={rec['finish']}",
          flush=True)
