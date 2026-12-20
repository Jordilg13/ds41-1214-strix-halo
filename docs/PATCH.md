# The patches

[`patches/gufo-0.43.0/`](../patches/gufo-0.43.0/) holds seven patches for gufo v0.43.0 (`b4ffa66`), applied in
the order of its [`series`](../patches/gufo-0.43.0/series) file: a small common part, then one patch per lever.
Together they touch 13 files (+1,936 / −80 lines). Each patch starts with a short description of what it
changes and how to switch it off. What each lever does and what it measured:
[HOW-IT-WORKS.md](HOW-IT-WORKS.md#what-this-patch-adds).

| patch | lever | runtime switch in `ds41.conf` (default) | results vs stock gufo | files |
|---|---|---|---|---|
| `0001-common` | none: store tuning overrides and two log lines; required by the others | (none) | identical | `runtime/expert_store.cpp`, `src/runtime/hip/expert_stream/store.cpp` |
| `0002-wide-prompt-passes` | wide prompt passes when idle | `DS41_WIDE_PASSES` (1) | identical in all checks | `src/runtime/sched/policy.cpp`, `runner.cpp`, `runtime/v41_decode.cpp`, `runtime/model.h` |
| `0003-expert-repack` | expert repack at upload | `DS41_EXPERT_REPACK` (1) | bit-identical | `kernels/rocm/ds41_expert_gemv.hip.cpp`, `kernels/rocm/ds41_routed_f16.hip.cpp`, `kernels/rocm/ds41_v41.h`, `runtime/expert_store.cpp`, `src/runtime/hip/expert_stream/store.{cpp,hpp}` |
| `0004-ss2-q6k-gemv` | ss2 Q6_K kernel | `DS41_GEMV_SS2` (1) | bit-identical | `kernels/rocm/ds41_gemv.hip.cpp` |
| `0005-multi-row-indexer` | multi-row indexer | `DS41_MR_INDEXER` (1) | bit-identical | `kernels/rocm/ds41_v41.hip.cpp` |
| `0006-steal-cap` | steal cap | `DS41_STEAL_CAP_GIB` (3; 0 = off) | identical in all checks | `src/runtime/hip/expert_stream/store.cpp` |
| `0007-sampled-draft-cut` | timing-aware sampled draft cut | `DS41_SAMPLED_CUT` (1) | greedy: identical; T > 0: a seed can give a different sample | `runtime/v41_session.cpp` |

Paths without `src/` are under `src/models/deepseek41flash/`.

## Turning levers on and off

**At run time (no rebuild).** Every lever is compiled into the release binary and has its own switch. Set it in
`~/.config/ds41/ds41.conf`, then `./ds41 stop && ./ds41 start`:

```sh
./ds41 levers                 # each lever, its switch and whether it is on
echo DS41_MR_INDEXER=0 >> ~/.config/ds41/ds41.conf
```

`DS41_LEVERS=off` turns them all off: the same binary then behaves like stock gufo 0.43.0, which is how the
A/B in [PERFORMANCE.md](PERFORMANCE.md) was run.

**At build time.** To leave a lever's code out of the binary, skip its patch:

```sh
DS41_SKIP_PATCHES="steal-cap sampled-draft-cut" ./ds41 build
./ds41 image                  # uses the custom dist/gufo (versioned <version>-custom)
```

`0001-common` is required; every other combination applies (CI checks all of them). Only the full set is
benchmarked and released. To go back to the release binary: `rm dist/gufo && ./ds41 image`.

The store also reads five tuning overrides from `0001-common` (`DS41_DEMAND_ROWS`, `DS41_PREFETCH_ROWS`,
`DS41_HALF_LIFE`, `DS41_SWEEP_TOKENS`, `DS41_RECENT_ROWS`). Unset, they keep gufo's defaults, and `./ds41`
doesn't set them; pass them through `DS41_EXTRA_ENV` to experiment. At start the server logs the active
settings on lines that begin with `ds41:`.

## Why patches, and not a fork or a container image

- **Small and auditable.** Each patch shows every line one lever changes against a tagged gufo release. CI
  checks that they still apply to the pinned commit, alone and in every combination.
- **Nothing third-party is redistributed but the binary.** The runtime image (ROCm, the nix store) is pulled
  from gufo's registry, pinned by digest, and `./ds41 image` adds the patched binary locally. Publishing a full
  image would mean redistributing everything inside it, with its licenses.
- **Builds from source in one command** (`./ds41 build`), and the prebuilt binary is checked against a
  pinned sha256.

The patches are also what can go upstream: the bit-identical levers (expert repack, multi-row indexer, ss2
kernel) are the natural candidates for pull requests to gufo. The scheduling levers (wide passes, steal cap)
and the sampled cut are policy choices for a one-user box, so they stay opt-in.

## Rebasing onto a new gufo release

1. Clone the new tag and apply the series one patch at a time with `git apply --3way`, fixing conflicts as
   they come; commit after each one.
2. Build, then re-run the [correctness](CORRECTNESS.md) and [performance](PERFORMANCE.md) checks against
   the new stock gufo, back to back.
3. Export each commit back to its patch file (`git diff <prev> <commit>`, keeping the description at the top)
   under `patches/gufo-<version>/`, update `GUFO_TAG`, `GUFO_COMMIT`, `GUFO_BASE_IMAGE` and `DS41_VERSION` in
   `lib/defaults.sh`, refresh `notices/`, and add a [CHANGELOG](../CHANGELOG.md) entry.
