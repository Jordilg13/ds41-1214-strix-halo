#!/usr/bin/env python3
"""Work with the patch series in patches/gufo-<version>/.

  patches.py check   GUFO_DIR   every combination that includes 0001 applies to the pinned commit
  patches.py to-git  GUFO_DIR   reset GUFO_DIR to the pinned commit, one commit per patch (branch ds41-series)
  patches.py from-git GUFO_DIR  write the commits of ds41-series back to the patch files (after you edit them)

GUFO_DIR is a gufo clone, e.g. .build/gufo after `./ds41 build`. `to-git` and `from-git` let you change a patch
with normal git tools (`git rebase -i`, `git commit --fixup`), then export the series again. A commit's message
is its patch's description (the text above the first `diff --git`).
"""
import itertools
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRANCH = "ds41-series"


def defaults():
    out = subprocess.run(["bash", "-c", f'source "{ROOT}/lib/defaults.sh"; echo "$GUFO_COMMIT $GUFO_TAG"'],
                         capture_output=True, text=True, check=True).stdout.split()
    return out[0], out[1]


def series():
    commit, tag = defaults()
    pdir = ROOT / "patches" / f"gufo-{tag.lstrip('v')}"
    names = [l.strip() for l in (pdir / "series").read_text().splitlines()
             if l.strip() and not l.startswith("#")]
    return commit, pdir, names


def git(gdir, *args, **kw):
    return subprocess.run(["git", "-C", str(gdir), *args], check=kw.pop("check", True), text=True, **kw)


def split(text):
    i = text.find("diff --git ")
    return text[:i].strip() + "\n", text[i:]


def check(gdir):
    commit, pdir, names = series()
    first, rest = names[0], names[1:]
    bad = 0
    combos = [c for r in range(len(rest) + 1) for c in itertools.combinations(rest, r)]
    for combo in combos:
        git(gdir, "reset", "--quiet", "--hard", commit)
        for n in (first, *combo):
            r = git(gdir, "apply", str(pdir / n), capture_output=True, check=False)
            if r.returncode:
                print(f"FAIL {' + '.join((first, *combo))}: {n}\n{r.stderr.strip()}")
                bad += 1
                break
    git(gdir, "reset", "--quiet", "--hard", commit)
    print(f"{len(combos)} combinations with {first}, {bad} failed")
    return 1 if bad else 0


def to_git(gdir):
    commit, pdir, names = series()
    git(gdir, "checkout", "--quiet", "-B", BRANCH, commit)
    git(gdir, "reset", "--quiet", "--hard", commit)
    for n in names:
        desc, _ = split((pdir / n).read_text())
        git(gdir, "apply", "--index", str(pdir / n))
        git(gdir, "-c", "user.name=ds41", "-c", "user.email=ds41@localhost", "commit", "--quiet",
            "-m", desc)
        print(f"committed {n}")
    print(f"{gdir}: branch {BRANCH}, one commit per patch on {commit[:7]}")
    return 0


def from_git(gdir):
    commit, pdir, names = series()
    revs = git(gdir, "rev-list", "--reverse", f"{commit}..{BRANCH}", capture_output=True).stdout.split()
    if len(revs) != len(names):
        print(f"{BRANCH} has {len(revs)} commits, the series {len(names)} patches", file=sys.stderr)
        return 1
    for rev, n in zip(revs, names):
        msg = git(gdir, "log", "-1", "--format=%B", rev, capture_output=True).stdout.strip() + "\n"
        diff = git(gdir, "diff", f"{rev}~1", rev, capture_output=True).stdout
        new = msg + "\n" + diff
        old = (pdir / n).read_text()
        if new != old:
            (pdir / n).write_text(new)
            print(f"updated {n}")
    return 0


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("check", "to-git", "from-git"):
        print(__doc__, file=sys.stderr)
        return 2
    gdir = Path(sys.argv[2])
    return {"check": check, "to-git": to_git, "from-git": from_git}[sys.argv[1]](gdir)


if __name__ == "__main__":
    sys.exit(main())
