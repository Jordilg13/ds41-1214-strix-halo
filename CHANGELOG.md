# Changelog

Versions are `<gufo version>-ds41.<n>`. Each entry says what to re-download when you update.

## Unreleased

**Update:** `git pull`. The binary is unchanged (same sha256); nothing to re-download.

- The patch is split into a series in `patches/gufo-0.43.0/`: `0001-common` plus one patch per lever, each
  with a description at the top. Applied in order they are byte-identical to the ds41.2 patch.
- Every lever has its own switch in `ds41.conf` (`DS41_WIDE_PASSES`, `DS41_EXPERT_REPACK`, `DS41_MR_INDEXER`,
  `DS41_GEMV_SS2`, `DS41_STEAL_CAP_GIB`, `DS41_SAMPLED_CUT`); new `./ds41 levers` lists them and their state.
  An existing `ds41.conf` keeps working (all levers default on).
- `DS41_SKIP_PATCHES="<names>" ./ds41 build` leaves levers out of the binary; `./ds41 image` then uses that
  custom build (`<version>-custom`) instead of downloading the release binary.
- `scripts/patches.py`: check every combination applies, and turn the series into git commits and back for
  editing. CI checks all 64 combinations.
- Docs: performance on a second, faster SSD (WD_BLACK SN7100, TLC): ~36 tok/s decode and ~1,190 tok/s
  prefill vs ~32 and ~900 on the QLC drive, plus what to expect from slower drives.

## v0.43.0-ds41.2 — 2026-12-20 (beta)

**Update:** `git pull && ./ds41 stop && ./ds41 image && ./ds41 start`. Only the binary changes (~590 MB); the
weights stay.

- Engine: gufo v0.43.0 (`b4ffa66`) + `patches/gufo-0.43.0-ds41.patch` (13 files). New lever: the
  **multi-row indexer** (`DS41_MR_INDEXER`, default on, bit-identical): the attention indexer scores all
  rows of a draft check per key tile, with scalar query loads. Indexer GPU time −62 %.
- Measured on the test machine at default settings (79 GiB cache): 32.4 vs 29.8 tok/s decode on a
  coding-agent replay against stock gufo 0.43.0, 907 vs 438 tok/s on a fresh 54.7K-token prompt, identical
  output. See [docs/PERFORMANCE.md](docs/PERFORMANCE.md) and [docs/CORRECTNESS.md](docs/CORRECTNESS.md).
- Fixes:
  - `./ds41 image` no longer reuses a `dist/gufo` from an older version (`dist/gufo.version`).
  - `./ds41 build` resets a tree patched by an older version before applying the new patch, and re-applies the
    release version to an existing build tree (the binary reported the old version).
  - `./ds41` no longer pipes into `grep -q` under `pipefail`: a SIGPIPE race could report "server exited" while
    the server was starting.
- Release asset: `gufo-0.43.0-ds41.2-gfx1151` (sha256 `9ad0b18452d88e5e…`, pinned in `lib/defaults.sh`) and
  `gufo-0.43.0-notices.tar.gz`.
- Validation: greedy output and log-probabilities compared with stock gufo on more prompts, plus HumanEval+,
  IFEval, IFBench, tool calling, GSM8K and long-context needle tests ([docs/CORRECTNESS.md](docs/CORRECTNESS.md));
  the scripts are in `evals/`.
- Docs: README restructured; new `docs/` pages PERFORMANCE (was RESULTS), CORRECTNESS, USAGE, QUANTIZATION,
  BUILDING and PATCH.
- Project: CONTRIBUTING, SECURITY, CODE_OF_CONDUCT, a pull-request template and CI checks (shellcheck, docs
  links, pinned manifest, patch applies to the pinned gufo).

## v0.43.0-ds41.1 — 2026-12-19 (first release, beta)

- Engine: gufo v0.43.0 (`b4ffa66`) + `patches/gufo-0.43.0-ds41.patch` (12 files): expert repack at upload, steal cap,
  timing-aware sampled draft cut, ss2 Q6_K kernel, wide prompt passes when idle. All switches in `./ds41 config`;
  `DS41_LEVERS=off` gives stock gufo 0.43.0 behaviour.
- Release asset: `gufo-0.43.0-ds41.1-gfx1151` (sha256 `7d04da61…`) and `gufo-0.43.0-notices.tar.gz` (gufo's license
  and third-party notices).
- Weights (pinned in `lib/manifest.tsv`): Unsloth UD-IQ1_M (5 shards, rev `d84dcdef`), Unsloth `mmproj-BF16.gguf`,
  Lucebox DSpark Q2K-Q4K drafter (rev `645a552d`). ~256 GB.
- Runtime image: official `gufo-runtime:0.43.0`, pinned by digest.
- Measured on one machine with an 86 GiB cache: 33.1 vs 30.6 tok/s decode on a coding-agent replay, 877 vs 448 tok/s
  on a fresh 54.7K-token prompt, identical output.
- Defaults: 12 GiB of RAM kept free (`DS41_RAM_FLOOR_GIB`), API on 127.0.0.1:8000, one session, 256K context.
