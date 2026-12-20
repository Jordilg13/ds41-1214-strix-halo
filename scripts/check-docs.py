#!/usr/bin/env python3
"""Check that every relative link and #anchor in the Markdown files points at something that exists."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def anchors(md: Path) -> set[str]:
    heads = re.findall(r"^#+ (.+)$", md.read_text(), re.M)
    return {re.sub(r"[^\w\- ]", "", h.strip().lower()).replace(" ", "-") for h in heads}


bad = 0
for md in sorted(ROOT.glob("*.md")) + sorted(ROOT.glob("docs/*.md")) + sorted(ROOT.glob(".github/*.md")):
    text = re.sub(r"```.*?```", "", md.read_text(), flags=re.S)
    for path, anchor in re.findall(r"\]\(([^)#\s]*)(#[^)\s]+)?\)", text):
        if path.startswith(("http://", "https://", "mailto:")):
            continue
        target = (md.parent / path).resolve() if path else md
        if not target.exists():
            print(f"{md.relative_to(ROOT)}: missing {path}")
            bad += 1
        elif anchor and target.suffix == ".md" and anchor[1:] not in anchors(target):
            print(f"{md.relative_to(ROOT)}: no heading for {path}{anchor}")
            bad += 1
print(f"{bad} broken link(s)" if bad else "links ok")
sys.exit(1 if bad else 0)
