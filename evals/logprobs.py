#!/usr/bin/env python3
"""Greedy generations with top-5 logprobs for every generated token, on prompts of ~0.3K, 3K, 18K and 64K
tokens (pydoc text + a question). Run on two builds, then compare with logprobs_cmp.py: identical tokens and
identical logprobs mean the builds compute the same distribution, not just the same argmax.

usage: logprobs.py OUT.jsonl [--base URL] [--model M]
"""
import argparse, importlib, json, pydoc, re, urllib.request, warnings
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--base", default="http://127.0.0.1:8000")
ap.add_argument("--model", default="deepseek-v4.1-flash")
a = ap.parse_args()
warnings.filterwarnings("ignore")

mods = ["collections", "itertools", "functools", "pathlib", "subprocess", "threading", "asyncio", "json", "re",
        "datetime", "decimal", "statistics", "argparse", "typing", "dataclasses", "inspect", "unittest", "socket",
        "shutil", "tarfile", "zipfile", "hashlib", "struct", "codecs", "heapq", "contextlib", "ast", "pickle",
        "configparser", "email.message", "http.client", "urllib.request", "sqlite3", "logging", "multiprocessing"]
hay = "\n\n".join(pydoc.render_doc(importlib.import_module(m), renderer=pydoc.plaintext) for m in mods)
hay = re.sub(r" at 0x[0-9a-f]+", "", hay)  # object addresses change per process; both builds must get the same prompt
CPT = 4.1  # chars per token for this text (measured by niah.py's calibration)
prompts = [
    ("code-short", "Write a Python function that merges overlapping intervals, with a docstring and two doctests."),
    ("doc-3k", hay[:int(3000 * CPT)] + "\n\nSummarise the main classes described above in five bullet points."),
    ("doc-18k", hay[:int(18000 * CPT)] + "\n\nWhich of the documented modules would you use to parse a date, "
                "and why? Answer in one paragraph."),
    ("doc-64k", hay[:int(64000 * CPT)] + "\n\nList three functions documented above that deal with files, "
                "one line each."),
]
out = Path(a.out)
for key, text in prompts:
    body = {"model": a.model, "messages": [{"role": "user", "content": text}], "max_tokens": 128,
            "temperature": 0, "top_k": 1, "seed": 1, "reasoning_effort": "none", "logprobs": True,
            "top_logprobs": 5}
    req = urllib.request.Request(a.base + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    d = json.loads(urllib.request.urlopen(req, timeout=7200).read())
    ch = d["choices"][0]
    rec = {"key": key, "prompt_tokens": (d.get("usage") or {}).get("prompt_tokens"),
           "content": ch["message"].get("content"), "logprobs": ch.get("logprobs")}
    with out.open("a") as f:
        f.write(json.dumps(rec) + "\n")
    lp = (ch.get("logprobs") or {}).get("content") or []
    print(key, rec["prompt_tokens"], "tokens with logprobs:", len(lp), flush=True)
