#!/usr/bin/env python3
"""Compare two logprobs.py outputs (e.g. stock gufo vs this recipe): same generated tokens, and the largest
difference between the top-5 log-probabilities at every position.

usage: logprobs_cmp.py A.jsonl B.jsonl
"""
import json
import sys

a = {r["key"]: r for r in map(json.loads, open(sys.argv[1]))}
b = {r["key"]: r for r in map(json.loads, open(sys.argv[2]))}
worst = 0.0
for key in a:
    ta = (a[key].get("logprobs") or {}).get("content") or []
    tb = (b.get(key, {}).get("logprobs") or {}).get("content") or []
    same_text = a[key].get("content") == b.get(key, {}).get("content")
    same_tokens = [x["token"] for x in ta] == [x["token"] for x in tb]
    diff = 0.0
    for x, y in zip(ta, tb):
        diff = max(diff, abs(x["logprob"] - y["logprob"]))
        xa = {t["token"]: t["logprob"] for t in x.get("top_logprobs", [])}
        ya = {t["token"]: t["logprob"] for t in y.get("top_logprobs", [])}
        if set(xa) != set(ya):
            diff = float("inf")
        else:
            diff = max([diff] + [abs(xa[t] - ya[t]) for t in xa])
    worst = max(worst, diff)
    print(f"{key:12s} tokens {len(ta):4d}  same text {same_text}  same tokens {same_tokens}  max |dlogprob| {diff:.3g}")
print(f"worst max |dlogprob|: {worst:.3g}")
