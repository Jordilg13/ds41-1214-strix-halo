#!/usr/bin/env python3
"""Needle in a haystack at long context: one fact hidden at 10 / 50 / 90 % depth of a long, real text
(Python standard-library documentation rendered by pydoc), then asked for at the end. Greedy, thinking off.
Calibrates characters per token on the server first, so the prompts land near the target token counts.

usage: niah.py OUT.jsonl [--base URL] [--model M] [--targets 32000,128000,240000]
"""
import argparse, re, json, pydoc, random, sys, time, urllib.request, pkgutil, importlib, warnings
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--base", default="http://127.0.0.1:8000")
ap.add_argument("--model", default="deepseek-v4.1-flash")
ap.add_argument("--targets", default="32000,128000,240000")
a = ap.parse_args()
warnings.filterwarnings("ignore")


def ask(text, max_tokens=64):
    body = {"model": a.model, "messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
            "temperature": 0, "top_k": 1, "seed": 1, "reasoning_effort": "none"}
    req = urllib.request.Request(a.base + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    t0 = time.time()
    d = json.loads(urllib.request.urlopen(req, timeout=7200).read())
    return d["choices"][0]["message"].get("content") or "", d.get("usage") or {}, time.time() - t0


# Haystack: pydoc text of standard-library modules, in a fixed order.
parts = []
for name in ["os", "re", "json", "collections", "itertools", "functools", "pathlib", "subprocess", "threading",
             "asyncio", "http.client", "urllib.request", "email.message", "xml.etree.ElementTree", "sqlite3",
             "datetime", "decimal", "fractions", "statistics", "random", "string", "textwrap", "difflib", "csv",
             "logging", "argparse", "typing", "dataclasses", "enum", "inspect", "unittest", "doctest", "socket",
             "ssl", "selectors", "shutil", "tarfile", "zipfile", "gzip", "hashlib", "hmac", "secrets", "base64",
             "struct", "codecs", "locale", "gettext", "calendar", "heapq", "bisect", "array", "weakref", "copy",
             "pprint", "reprlib", "contextlib", "abc", "numbers", "math", "cmath", "operator", "tokenize", "ast",
             "dis", "pickle", "shelve", "dbm", "configparser", "tomllib", "plistlib", "mailbox", "mimetypes",
             "html.parser", "webbrowser", "wsgiref.simple_server", "xmlrpc.client", "ipaddress", "uuid",
             "zoneinfo", "graphlib", "queue", "sched", "multiprocessing", "concurrent.futures", "tempfile",
             "glob", "fnmatch", "filecmp", "stat", "platform", "sysconfig", "trace", "tracemalloc", "timeit",
             "cProfile", "pstats", "pdb", "traceback", "warnings", "importlib", "pkgutil", "zipimport", "runpy"]:
    try:
        parts.append(re.sub(r" at 0x[0-9a-f]+", "", pydoc.render_doc(importlib.import_module(name), renderer=pydoc.plaintext)))
    except Exception:
        pass
hay = "\n\n".join(parts)
print(f"haystack source: {len(hay):,} chars", flush=True)

# Calibrate characters per token.
probe = hay[:60000]
_, u, _ = ask(probe + "\n\nReply with OK.", max_tokens=4)
cpt = len(probe) / max(1, u.get("prompt_tokens", 1))
print(f"calibration: {cpt:.2f} chars/token", flush=True)

rng = random.Random(1214)
colors = ["amber", "cobalt", "crimson", "jade", "ivory", "violet", "copper", "silver", "scarlet"]
words = ["lantern", "harbor", "falcon", "meadow", "glacier", "orchard", "compass", "thistle", "ember"]
out = Path(a.out)
i = 0
for target in [int(x) for x in a.targets.split(",")]:
    n_chars = int((target - 200) * cpt)
    if n_chars > len(hay):
        hay = hay * (n_chars // len(hay) + 1)
    body = hay[:n_chars]
    for depth in (0.1, 0.5, 0.9):
        color, word, code = colors[i], words[i], rng.randint(10000, 99999); i += 1
        needle = f"\n\nImportant note for later: the access code for the {color} archive is {code} {word}.\n\n"
        cut = body.rfind("\n", 0, int(len(body) * depth)) + 1
        prompt = (body[:cut] + needle + body[cut:] +
                  f"\n\nQuestion: what is the access code for the {color} archive? Reply with the code only.")
        text, u, wall = ask(prompt)
        ok = str(code) in text and word in text.lower()
        rec = {"target": target, "depth": depth, "prompt_tokens": u.get("prompt_tokens"), "expected": f"{code} {word}",
               "answer": text.strip()[:200], "pass": ok, "wall": round(wall, 1)}
        with out.open("a") as f:
            f.write(json.dumps(rec) + "\n")
        print(json.dumps(rec), flush=True)
