#!/usr/bin/env python3
"""HumanEval+ generation against an OpenAI-compatible server, EvalPlus chat protocol: greedy, thinking off, one
sample per task, no repair. Writes EvalPlus samples jsonl (task_id, solution) plus a raw log (OUT.raw.jsonl).
Resumes: tasks already in the samples file are skipped. Needs `pip install evalplus` for the dataset and the
sanitizer; score the samples with `evalplus.evaluate` (see evals/README.md).

usage: humaneval_gen.py MODEL OUT.jsonl [--step 1] [--max-tokens 1536] [--base http://127.0.0.1:8000]"""
import argparse, json, time, urllib.request
from pathlib import Path
from evalplus.data import get_human_eval_plus
from evalplus.sanitize import sanitize

ap = argparse.ArgumentParser()
ap.add_argument("model"); ap.add_argument("out")
ap.add_argument("--step", type=int, default=1)
ap.add_argument("--max-tokens", type=int, default=1536)
ap.add_argument("--base", default="http://127.0.0.1:8000")
a = ap.parse_args()

# Canonical EvalPlus chat-mode instruction (evalplus/codegen.py)
PREFIX = "Please provide a self-contained Python script that solves the following problem in a markdown code block:"

data = get_human_eval_plus()
tasks = [t for i, t in enumerate(data) if i % a.step == 0]
out = Path(a.out)
done = set()
if out.exists():
    done = {json.loads(l)["task_id"] for l in out.open()}
raw = out.with_suffix(".raw.jsonl")
print(f"{a.model}: {len(tasks)} tasks, {len(done)} done", flush=True)
for n, tid in enumerate(tasks):
    if tid in done:
        continue
    t = data[tid]
    prompt = f"{PREFIX}\n```python\n{t['prompt'].strip()}\n```\n"
    body = {"model": a.model, "messages": [{"role": "user", "content": prompt}], "max_tokens": a.max_tokens,
            "temperature": 0, "top_k": 1, "seed": 1, "reasoning_effort": "none"}
    req = urllib.request.Request(a.base + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    d = json.loads(urllib.request.urlopen(req, timeout=3600).read())
    wall = time.time() - t0
    msg = d["choices"][0]["message"]
    text = msg.get("content") or ""
    code = sanitize(text, entrypoint=t["entry_point"])
    with raw.open("a") as f:
        f.write(json.dumps({"task_id": tid, "wall": round(wall, 2), "usage": d.get("usage"),
                            "finish": d["choices"][0].get("finish_reason"),
                            "reasoning_chars": len(msg.get("reasoning_content") or ""), "text": text}) + "\n")
    with out.open("a") as f:
        f.write(json.dumps({"task_id": tid, "solution": code}) + "\n")
    u = d.get("usage") or {}
    print(f"[{n+1}/{len(tasks)}] {tid} {wall:5.1f} s, {u.get('completion_tokens')} tok, "
          f"finish={d['choices'][0].get('finish_reason')}", flush=True)
