# The patch

`patches/gufo-0.43.0-ds41.patch` applies to gufo v0.43.0 (`b4ffa66`): 13 files, +1,936 / −80 lines. It adds
six levers to the DeepSeek-V4.1-Flash model code and to gufo's expert-streaming store. Each lever has its own
switch, and `DS41_LEVERS=off` in `./ds41` turns all of them off so the same binary behaves like stock gufo.
What each lever does and what it measured: [HOW-IT-WORKS.md](HOW-IT-WORKS.md#what-this-patch-adds).

## Where each lever lives

| lever | switch (default) | files |
|---|---|---|
| expert repack at upload | `DS41_EXPERT_REPACK` (on), `DS41_EXPERT_REPACK_TYPES` | `kernels/rocm/ds41_expert_gemv.hip.cpp` (new repacked GEMV kernels), `kernels/rocm/ds41_routed_f16.hip.cpp`, `kernels/rocm/ds41_v41.h`, `runtime/expert_store.cpp`, `src/runtime/hip/expert_stream/store.{cpp,hpp}` (upload hook) |
| multi-row indexer | `DS41_MR_INDEXER` (on) | `kernels/rocm/ds41_v41.hip.cpp` |
| ss2 Q6_K kernel | `DS41_GEMV_SS2` (on) | `kernels/rocm/ds41_gemv.hip.cpp` |
| steal cap | `DS41_STEAL_CAP_GIB` (`./ds41` sets 3; unset = off) | `src/runtime/hip/expert_stream/store.cpp` |
| wide prompt passes when idle | `GUFO_WIDE_WHEN_IDLE`, `DS41_WIDE_BATCH`, `DS41_WIDE_MIN`, `GUFO_WIDE_KEEP` (`./ds41` sets them; unset = off) | `src/runtime/sched/policy.cpp`, `runner.cpp`, `runtime/v41_decode.cpp`, `runtime/model.h` |
| timing-aware sampled draft cut | `DS41_SAMPLED_CUT` (`./ds41` sets 1; unset = gufo's fixed cut) | `runtime/v41_session.cpp` |

Paths without `src/` are under `src/models/deepseek41flash/`.

The store also reads five tuning overrides (`DS41_DEMAND_ROWS`, `DS41_PREFETCH_ROWS`, `DS41_HALF_LIFE`,
`DS41_SWEEP_TOKENS`, `DS41_RECENT_ROWS`). Unset, they keep gufo's defaults, and `./ds41` doesn't set them.
At start the server logs the active settings on lines that begin with `ds41:`.

## Why a patch, and not a fork or a container image

- **Small and auditable.** One file shows every line that differs from a tagged gufo release. CI checks that it
  still applies to the pinned commit.
- **Nothing third-party is redistributed but the binary.** The runtime image (ROCm, the nix store) is pulled
  from gufo's registry, pinned by digest, and `./ds41 image` adds the patched binary locally. Publishing a full
  image would mean redistributing everything inside it, with its licenses.
- **Builds from source in one command** (`./ds41 build`), and the prebuilt binary is checked against a
  pinned sha256.

The patch is also what can go upstream: the bit-identical levers (expert repack, multi-row indexer, ss2
kernel) are the natural candidates for pull requests to gufo. The scheduling levers (wide passes, steal cap)
and the sampled cut are policy choices for a one-user box, so they stay opt-in.

## Rebasing onto a new gufo release

1. Clone the new tag and `git apply --3way patches/gufo-0.43.0-ds41.patch`; fix the conflicts.
2. Build, then re-run the [correctness](CORRECTNESS.md) and [performance](PERFORMANCE.md) checks against
   the new stock gufo, back to back.
3. Save the diff as `patches/gufo-<version>-ds41.patch`, update `GUFO_TAG`, `GUFO_COMMIT`, `GUFO_BASE_IMAGE`
   and `DS41_VERSION` in `lib/defaults.sh`, refresh `notices/`, and add a [CHANGELOG](../CHANGELOG.md) entry.
