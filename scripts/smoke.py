#!/usr/bin/env python3
"""Quick API test for a running ds41 server (Python 3 standard library only).

usage: smoke.py BASE_URL MODEL [case ...]      cases: models capital tool vision code
Each case streams one chat completion at temperature 0 and prints the answer, the time to the first
token and the decode rate. Exits 1 if a case fails its check.
"""
import base64
import json
import struct
import sys
import time
import urllib.request
import zlib

BASE, MODEL = sys.argv[1].rstrip("/"), sys.argv[2]
ONLY = set(sys.argv[3:])

WEATHER = {"type": "function", "function": {
    "name": "get_weather", "description": "Current weather for a city",
    "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}


def png_two_colours(w=256, h=128):
    """A PNG whose left half is red and right half is blue (no third-party imaging library needed)."""
    row = b"".join(b"\xd0\x20\x20" if x < w // 2 else b"\x20\x40\xd0" for x in range(w))
    raw = b"".join(b"\x00" + row for _ in range(h))

    def chunk(kind, data):
        c = kind + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def chat(content, think=False, tools=None, max_tokens=2048):
    body = {"model": MODEL, "messages": [{"role": "user", "content": content}], "temperature": 0,
            "max_tokens": max_tokens, "stream": True, "stream_options": {"include_usage": True}}
    if not think:
        body["reasoning_effort"] = "none"
    if tools:
        body["tools"] = tools
    req = urllib.request.Request(BASE + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time(); first = None; answer, calls, usage, finish = [], [], None, None
    with urllib.request.urlopen(req, timeout=1800) as r:
        for raw in r:
            line = raw.decode().strip()
            if not line.startswith("data:") or line == "data: [DONE]":
                continue
            ev = json.loads(line[5:])
            usage = ev.get("usage") or usage
            for ch in ev.get("choices", []):
                d = ch.get("delta", {})
                finish = ch.get("finish_reason") or finish
                if d.get("content") or d.get("reasoning_content") or d.get("tool_calls"):
                    first = first or time.time()
                answer.append(d.get("content") or "")
                for tc in d.get("tool_calls") or []:
                    calls.append(tc)
    t1 = time.time()
    gen = (usage or {}).get("completion_tokens") or 0
    rate = gen / (t1 - first) if first and t1 > first and gen else 0.0
    return "".join(answer).strip(), calls, finish, (first or t1) - t0, rate, gen


def case_models():
    with urllib.request.urlopen(BASE + "/v1/models", timeout=30) as r:
        ids = [m["id"] for m in json.load(r)["data"]]
    return MODEL in ids, f"served models: {ids}"


def case_capital():
    a, _, f, ttft, rate, n = chat("What is the capital of France? Answer with one word.")
    return "paris" in a.lower(), f"{a!r}  (first token {ttft:.1f} s, {n} tokens, {rate:.1f} tok/s)"


def case_tool():
    a, calls, f, ttft, rate, n = chat("What's the weather in Valencia right now?", tools=[WEATHER])
    args = "".join((c.get("function") or {}).get("arguments") or "" for c in calls)
    names = {(c.get("function") or {}).get("name") for c in calls} - {None}
    ok = "get_weather" in names and "valencia" in args.lower()
    return ok, f"tool_calls={sorted(names)} args={args!r} finish={f}"


def case_vision():
    url = "data:image/png;base64," + base64.b64encode(png_two_colours()).decode()
    content = [{"type": "image_url", "image_url": {"url": url}},
               {"type": "text", "text": "This image has two halves. Name the colour of the left half and of the "
                                        "right half, in the form: left=<colour>, right=<colour>."}]
    a, _, f, ttft, rate, n = chat(content)
    low = a.lower()
    ok = "red" in low and "blue" in low and low.find("red") < low.find("blue")
    return ok, f"{a!r}  (first token {ttft:.1f} s)"


def case_code():
    a, _, f, ttft, rate, n = chat("Write a Python function is_prime(n: int) -> bool. Only the code.", max_tokens=1024)
    scope = {}
    try:
        code = a.split("```python")[-1].split("```")[0] if "```" in a else a
        exec(code, scope)  # noqa: S102 - model output, run in this throwaway process only
        ok = [scope["is_prime"](k) for k in (1, 2, 3, 4, 17, 21, 97)] == [False, True, True, False, True, False, True]
    except Exception as e:  # noqa: BLE001
        ok, a = False, f"{a!r} -> {e}"
    return ok, f"is_prime checks {'pass' if ok else 'FAIL'} ({n} tokens, {rate:.1f} tok/s)"


CASES = [("models", case_models), ("capital", case_capital), ("tool", case_tool),
         ("vision", case_vision), ("code", case_code)]
fails = 0
for name, fn in CASES:
    if ONLY and name not in ONLY:
        continue
    try:
        ok, msg = fn()
    except Exception as e:  # noqa: BLE001
        ok, msg = False, f"error: {e}"
    fails += not ok
    print(f"[{'PASS' if ok else 'FAIL'}] {name:8s} {msg}", flush=True)
sys.exit(1 if fails else 0)
