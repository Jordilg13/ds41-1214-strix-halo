# DeepSeek-V4.1-Flash-1214 on one 128 GB Strix Halo

[![checks](https://github.com/Jordilg13/ds41-1214-strix-halo/actions/workflows/checks.yml/badge.svg)](https://github.com/Jordilg13/ds41-1214-strix-halo/actions/workflows/checks.yml)
[![release](https://img.shields.io/github/v/release/Jordilg13/ds41-1214-strix-halo?include_prereleases)](https://github.com/Jordilg13/ds41-1214-strix-halo/releases)
[![license: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

> **Beta.** Tested end to end on one machine. If you run it, please
> [report your numbers or problems](https://github.com/Jordilg13/ds41-1214-strix-halo/issues/new/choose).

## TL;DR

- Serves **DeepSeek-V4.1-Flash-1214** (a 233 GiB mixture-of-experts model) from one AMD Strix Halo mini PC with
  128 GB, with vision, tool calls, thinking and 256K context, through an OpenAI-compatible API.
- **~32 tokens/s** on a real coding-agent session and **~900 tokens/s** on long prompts: +8.8 % decode and
  ×2.07 prefill over stock [gufo](https://github.com/gufo-org/gufo) 0.43.0, back to back on the same box.
- **Lossless:** greedy output is token for token identical to stock gufo.
- A recipe, not a new engine: gufo plus one patch, Unsloth's UD-IQ1_M weights and Lucebox's DSpark draft
  model, all pinned by revision and checksum. One script checks the machine, downloads, builds and serves.

## Hardware

| | needed | tested on |
|---|---|---|
| computer | Strix Halo (Ryzen AI Max+ 395 class, Radeon 8060S / gfx1151), **128 GB** | Bosgame M5 |
| storage | NVMe SSD with ~260 GB free; decode reads from it, faster is better | YMTC PC41Q 2 TB (QLC, PCIe 4.0), shared with the OS |
| BIOS | iGPU memory (UMA) at the minimum, 512 MB | 512 MB |
| kernel | Linux ≥ 6.18.4 with `amdgpu.gttsize=121539 ttm.pages_limit=31113984` | Ubuntu 26.04, Linux 7.0 |
| software | Docker, curl, python3; no ROCm on the host | Docker |

`./ds41 doctor` checks all of it. Step by step: [docs/HOST-SETUP.md](docs/HOST-SETUP.md).

## Quick start

```sh
git clone https://github.com/Jordilg13/ds41-1214-strix-halo && cd ds41-1214-strix-halo
./ds41 doctor     # PASS / WARN / FAIL for every requirement
./ds41 install    # ~256 GB download (resumable, sha256-checked), container image, config
./ds41 start      # first start 2-3 min, later ones ~35 s
./ds41 smoke      # 5 checks: model list, text, tool call, image, code
```

## Usage

```sh
curl -s http://127.0.0.1:8000/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "deepseek-v4.1-flash",
  "messages": [{"role": "user", "content": "Explain mixture-of-experts in two sentences."}],
  "reasoning_effort": "low"
}'
```

Any OpenAI client works with base URL `http://127.0.0.1:8000/v1`. Thinking is on by default
(`reasoning_effort` `none` … `max`); images go in `image_url` parts; tools use OpenAI `tools` / `tool_calls`.
One request runs at a time. Commands, settings and troubleshooting: [docs/USAGE.md](docs/USAGE.md).

## Performance

Stock gufo 0.43.0 vs this recipe, same machine and weights, back to back, two runs each in mirrored order:

| | stock gufo 0.43.0 | **this recipe** |
|---|---:|---:|
| decode, real coding-agent session replayed | 29.8 tok/s | **32.4 tok/s** (+8.8 %) |
| prefill, fresh 54.7K-token prompt | 438 tok/s | **907 tok/s** (×2.07) |
| time to first token, per agent turn | 2.63 s | 2.40 s |
| lowest free RAM during the run | 17.4 GiB | 13.5 GiB |

Default settings (79 GiB expert cache, DSpark and vision on), on the hardware above, 2026-12-20. Decode
depends most on the SSD. The full A/B, the public `./ds41 bench` numbers and what moves them:
[docs/PERFORMANCE.md](docs/PERFORMANCE.md).

## Correctness

| check | result |
|---|---|
| greedy output vs stock gufo: agent replay, HumanEval+, long-context and tool prompts | identical: 36 of 36 replay turns, 164 of 164 HumanEval+ answers, 69 of 69 tool transcripts; 9 of 9 needle answers the same |
| log-probabilities vs stock gufo (top 5, every generated token) | identical (largest difference 0) over 436 tokens, prompts up to 64K |
| HumanEval+, 164 problems | 95.7 % base tests, 89.6 % with the extra tests |
| IFEval, 541 prompts | 88.0 % of prompts, 91.8 % of instructions |
| IFBench, 300 prompts | 42.0 % strict, 44.0 % loose |
| tool calling, 69 scenarios | 86 / 100 |
| GSM8K, 200 problems | 97.5 % |
| needle in a haystack at 32K / 128K / 240K tokens | 8 of 9 found (one miss at 240K, the same on stock gufo) |
| `./ds41 smoke`; install from a fresh clone | 5/5; passed |

Greedy, thinking off, one sample per prompt. The benchmark scores measure the quantized model as served; the
patch doesn't change them. Method, settings and what is not covered: [docs/CORRECTNESS.md](docs/CORRECTNESS.md).

## How it works

The model doesn't fit in memory. gufo keeps the dense weights resident, holds about two thirds of the routed
experts in an **expert cache** in GPU-visible RAM, and reads the rest from the SSD when a token needs them.
The cache serves ~99 % of lookups, but the misses still cost about a quarter of each token's time. Six
levers, one patch each, attack that. Each has its own switch in `ds41.conf` (`./ds41 levers` lists them, and
`DS41_LEVERS=off` turns them all off):

| lever | switch | effect |
|---|---|---|
| wide prompt passes when idle | `DS41_WIDE_PASSES` | long prompts in 8,192-token passes read each expert ~4× less often: the prefill gain |
| expert repack at upload | `DS41_EXPERT_REPACK` | GPU-friendly tiles for the routed-expert kernels (bit-identical) |
| multi-row indexer | `DS41_MR_INDEXER` | the attention indexer scores all rows of a draft check together (bit-identical) |
| ss2 Q6_K kernel | `DS41_GEMV_SS2` | faster dense kernel for 2-6 tokens at a time (bit-identical) |
| steal cap | `DS41_STEAL_CAP_GIB` | stops the first layers from taking the cache slots the last layers miss most |
| timing-aware sampled draft cut | `DS41_SAMPLED_CUT` | at temperature > 0, checks a draft only when it pays for its cost |

Details: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) (memory map, time budget, each lever's measurements) ·
[docs/QUANTIZATION.md](docs/QUANTIZATION.md) (why UD-IQ1_M) · [docs/PATCH.md](docs/PATCH.md) (the patches,
turning levers on and off, why patches) · [docs/BUILDING.md](docs/BUILDING.md) (build from source).

## Limitations / known issues

- **Tested on one machine.** Other boxes and SSDs are untested; decode depends on the SSD.
- **One request at a time.** Parallel requests queue.
- **Memory is tight.** By default 12 GiB stays free at the worst moment: fine for a light desktop, not for a
  browser, an IDE and another model at once. Running out of memory with GPU buffers mapped can freeze a
  Strix Halo.
- **The headline decode comes from a private session replay.** `./ds41 bench` and the checks in
  [docs/CORRECTNESS.md](docs/CORRECTNESS.md) are public.
- **256K context.** The model's native 1M is untested. gufo's prompt shortcut (an approximation on by default
  in gufo) is part of every number here; its cost was not measured separately.
- At temperature > 0 a fixed seed can produce a different sample than stock gufo (`DS41_SAMPLED_CUT=0` turns
  that lever off).

More in [docs/USAGE.md#troubleshooting](docs/USAGE.md#troubleshooting) and the [CHANGELOG](CHANGELOG.md).

## Contributing, license

Reports from other machines are the most useful contribution: see [CONTRIBUTING.md](CONTRIBUTING.md) and
[SECURITY.md](SECURITY.md). MIT licensed ([LICENSE](LICENSE)). Built on [gufo](https://github.com/gufo-org/gufo)
(MIT), Unsloth's GGUF quantization, Lucebox's DSpark draft model and DeepSeek's weights, all MIT; see
[NOTICE.md](NOTICE.md). Not affiliated with any of them, nor with AMD.
