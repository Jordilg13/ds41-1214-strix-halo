# Changelog

Versions are `<gufo version>-ds41.<n>`. Each entry says what to re-download when you update.

## v0.43.0-ds41.1 — 2026-12-19 (first release, beta)

- Engine: gufo v0.43.0 (`b4ffa66`) + `patches/gufo-0.43.0-ds41.patch` (12 files): expert repack at upload, steal cap,
  timing-aware sampled draft cut, ss2 Q6_K kernel, wide prompt passes when idle. All switches in `./ds41 config`;
  `DS41_LEVERS=off` gives stock gufo 0.43.0 behaviour.
- Release asset: `gufo-0.43.0-ds41.1-gfx1151` (sha256 `7d04da61…`, pinned in `lib/defaults.sh`) and
  `gufo-0.43.0-notices.tar.gz` (gufo's license and third-party notices).
- Weights (pinned in `lib/manifest.tsv`): Unsloth UD-IQ1_M (5 shards, rev `d84dcdef`), Unsloth `mmproj-BF16.gguf`,
  Lucebox DSpark Q2K-Q4K drafter (rev `645a552d`). ~256 GB.
- Runtime image: official `gufo-runtime:0.43.0`, pinned by digest.
- Measured on one machine (see README): 33.1 vs 30.6 tok/s decode on a coding-agent replay, 877 vs 448 tok/s on a fresh
  54.7K-token prompt, identical output.
- Defaults: 12 GiB of RAM kept free (`DS41_RAM_FLOOR_GIB`; the reference numbers used 8 on a headless box), API on
  127.0.0.1:8000, one session, 256K context.
