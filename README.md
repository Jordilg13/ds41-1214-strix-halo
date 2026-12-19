# ds41-1214-strix-halo

> **Beta.** The whole install path is tested end to end, but on one machine only. If you run it, please
> [report your numbers or problems](https://github.com/Jordilg13/ds41-1214-strix-halo/issues/new/choose): it is the fastest way to make this work on more boxes.

**DeepSeek-V4.1-Flash-1214 on one 128 GB AMD Strix Halo** (Ryzen AI Max+ 395, Radeon 8060S): a 233 GiB
model served from a mini PC, with vision, tool calls, thinking and 256K context, at **~33 tokens/s** on a
coding-agent workload and **~900 tokens/s** on long prompts.

It is a recipe, not a new engine. It combines [gufo](https://github.com/gufo-org/gufo) 0.43.0 with a
[lossless](#quality) patch that changes how routed experts are cached, scheduled and computed. It uses
[Unsloth's UD-IQ1_M](https://huggingface.co/unsloth/DeepSeek-V4.1-Flash-1214-GGUF) weights and
[Lucebox's DSpark](https://huggingface.co/Lucebox/DeepSeek-V4.1-Flash-1214-ROCMFP-GGUF) draft model, all
pinned by revision and checksum. One script checks your machine, downloads everything, builds the
container and runs an OpenAI-compatible server.

| same box, same weights, run back to back | stock gufo 0.43.0 | **this recipe** |
|---|---:|---:|
| decode, real coding-agent session replayed (DSpark on) | 30.6 tok/s | **33.1 tok/s** (+8 %) |
| prefill, fresh 54.7K-token prompt | 448 tok/s | **877 tok/s** (×1.96) |
| time to first token, per agent turn | 2.34 s | 2.33 s |
| lowest free RAM during the run | 12.2 GiB | 8.5 GiB |
| output (greedy) | — | **identical**, 36 of 36 responses |

<sub>Measured 2026-12-19 on one Bosgame M5 (Ryzen AI Max+ 395, 128 GB, Linux 7.0). **SSD:** a single YMTC PC41Q
2 TB (QLC NAND, PCIe 4.0 x4, firmware YM11D343), holding both the OS and the weights; it reads expert-sized
chunks at 3.2-4.3 GB/s and throttles at ~80 °C. Decode depends on this drive, since missed experts are read
from it while generating. Software: gufo 0.43.0 `b4ffa66` with and without `patches/gufo-0.43.0-ds41.patch` (sha256 `8080ebc7d20e…`), 86 GiB
expert cache (`DS41_RAM_FLOOR_GIB=8`, a headless box; the default of 12 gives ~82 GiB and ~5 % less decode), DSpark and vision on, two runs each in mirrored order. The slowest recipe run beat the fastest
stock run. The replay is a private session, so this table can't be re-run as is; `./ds41 bench` can (see
[Performance](#performance)). A 114K-token prompt sampled at T=1 decoded at 26.0 tok/s.</sub>

```sh
git clone https://github.com/Jordilg13/ds41-1214-strix-halo && cd ds41-1214-strix-halo
./ds41 doctor && ./ds41 install && ./ds41 start && ./ds41 smoke
```

**Contents:** [How a 233 GiB model runs in 128 GB](#how-a-233-gib-model-runs-in-128-gb) ·
[Where the time goes](#where-the-time-goes) · [Techniques](#techniques) · [Quantization](#quantization) ·
[Performance](#performance) · [Quality](#quality) · [Limits](#limits) · [Setup](#setup) · [Usage](#usage) ·
[Configuration](#configuration) · [Troubleshooting](#troubleshooting) · [Building from source](#building-from-source) ·
[Credits](#credits-and-license)

---

## How a 233 GiB model runs in 128 GB

DeepSeek-V4.1-Flash is a mixture-of-experts (MoE) model with 40 layers. Each layer has 384 routed experts
plus one shared expert, and every token uses 6 routed experts per layer. It also carries a large
**Engram** n-gram table (16 million rows) that the model looks up as it reads text.

With the UD-IQ1_M weights, the pieces are:

| part | size | where it lives while serving |
|---|---:|---|
| routed experts (543 B parameters, ~1.95 bits each) | 123.1 GiB | the **expert cache** in GPU-visible RAM (~86 GiB); the rest is read from the SSD when a token needs it |
| dense weights: attention, shared experts, embeddings, head | 7.1 GiB | resident |
| Engram table (IQ4_NL) | 103 GiB | on the SSD; each lookup reads one 144-byte row |
| DSpark draft model | 4.7 GiB | resident |
| vision projector | 0.9 GiB | resident |

A 128 GB Strix Halo shows ~122.7 GiB to Linux, so only about 70 % of the expert bytes fit. gufo streams the
rest from the SSD with direct I/O.

```mermaid
flowchart LR
  SSD[("NVMe SSD<br/>233 GiB of GGUF")] -->|"missed experts<br/>~4 GB/s"| CACHE["expert cache<br/>~86 GiB, in GTT"]
  SSD -->|"Engram rows<br/>on demand"| GPU
  CACHE -->|"~170 GB/s"| GPU["Radeon 8060S<br/>gfx1151"]
  RES["resident: dense weights,<br/>KV cache, drafter, vision<br/>~23 GiB"] --> GPU
```

Memory at the worst moment, measured: expert cache 85-86 GiB; dense weights, runtime and KV ~10.3 GiB;
drafter 4.75 GiB; vision 1.0 GiB; up to ~4 GiB of scratch for wide prompt passes. That left ~8 GiB free
for the OS on this headless box. `./ds41` keeps 12 GiB free by default (`DS41_RAM_FLOOR_GIB`), because a
Strix Halo that runs out of memory with GPU buffers mapped can freeze. This is why the box should run little
else, and why `./ds41` sizes the cache from
`MemAvailable` when it starts.

## Where the time goes

One generated token, measured with a profiler on the agent replay, on the YMTC PC41Q QLC SSD described under
[Performance](#performance). This was before this patch's decode work, at 27.8 tok/s with DSpark on. The
SSD-wait row is the one that depends most on the drive: a faster SSD shrinks it, a slower or hotter one grows it.

| part of a token | ms | share |
|---|---:|---:|
| reading the dense weights (one read per pass, shared by its tokens) | 10.2 | 28 % |
| computing the routed experts | 9.4 | 26 % |
| **GPU idle, waiting for missed experts to arrive from the SSD** | **9.4** | **26 %** |
| attention and indexer (55-77K context) | 2.8 | 8 % |
| everything else (hyper-connections, drafter, sampling) | 4.2 | 12 % |

The expert cache already served ~99 % of lookups. The 1 % of misses still cost a quarter of the time,
for two reasons:

- an expert is ~8 MiB, and the SSD delivers it ~40× slower than RAM;
- a token makes 240 expert choices (6 × 40 layers), so 1 % is 2-3 misses for every token.

Each technique below shrinks one row of this table.

## Techniques

### From gufo itself (used as is)

- **Expert streaming with a bounded cache** (`--stream-experts`, `--expert-cache-bytes`). The dense
  weights stay resident. Routed experts live in a slot cache in GTT and missed ones are read with direct
  I/O. Since 0.43.0, gufo no longer *predicts* experts during decode: the old predictor was right 26 % of
  the time, so 3 of 4 reads it issued were wasted (−27 % reads without it).
- **DSpark speculative decoding.** A 4.7 GiB draft model proposes the next tokens. DeepSeek checks the
  anchor plus the drafts in one pass ("rows") and keeps the prefix it agrees with. The dense weights are
  read once per pass and shared by every row, so on agent text decode goes from 20.0 to 27.0 tok/s.
  It is lossless: the big model decides every token.
- **Prompt shortcut.** Layers 0-19 run over every prompt token. Layers 20-39 run only over the last 140
  positions; layer 20 still compresses every position into the global KV. That is about half the prompt
  work, as in DeepSeek's own inference engine. gufo measures the cost: the top token agrees at 254-255 of
  256 positions, mean KL 0.0002-0.0023. Compare prompt speeds only with engines that do the same.

### Added by this patch

`patches/gufo-0.43.0-ds41.patch` (12 files). Every lever has its own switch, and `DS41_LEVERS=off` turns
them all off so the same binary behaves like stock gufo.

| technique | the problem | what it does | measured | cost |
|---|---|---|---|---|
| **Wide prompt passes when idle** | A pass of 2,048 tokens makes 2,048 × 6 = 12,288 expert choices per layer, ~32 per expert, so it touches nearly every expert anyway. Each pass pays one read of all of them. Stock gufo only widens passes when the SSD is very busy (≥12 MiB per row), which this quant never reaches. | When no other request is waiting, long prompts run in 8,192-token passes, so each expert is read ~4× less often (7 passes instead of 27 for 55K tokens). | fresh 54.7K prompt: 448 → **877 tok/s**; SSD wait during that prompt 82 s → 24 s | ~4 GiB more memory while a long prompt runs; one prompt at a time holds the wide rows |
| **Expert repack at upload** | Routed-expert kernels read weights in short scattered pieces. | When an expert enters the cache, its weights are rewritten into 32-row tiles, so the GPU reads each row with long, coalesced 16-byte loads. Same bytes, same arithmetic. | routed-expert time −16 %, decode **+6.7 %**, bit-identical | none |
| **Steal cap** (`DS41_STEAL_CAP_GIB=3`) | Decode misses sit in layers 20-39 (7-12 GiB of misses each, against 1-3 GiB in layers 0-19). Smaller experts from the first half were taking the bigger slots of the second half. 78 % of decode misses were experts that decoding itself had evicted. | Layers 0-19 may hold at most 3 GiB of the larger slot classes. | SSD reads −8 %, decode +2-4 % | none |
| **Timing-aware sampled draft cut** (`DS41_SAMPLED_CUT=1`) | Each extra row in a DSpark pass costs ~21 ms (each row brings its own experts: ~10 ms of compute, ~8 ms of misses). At temperature > 0, gufo verifies every draft above a fixed 60 % confidence. | Verifies a draft only if its chance of acceptance pays for its ~21 ms. | decode **+4.1 %** at T=1 | a seeded sampled request may not repeat bit for bit across runs; `DS41_SAMPLED_CUT=0` restores gufo's fixed cut |
| **ss2 Q6_K kernel** | DSpark passes multiply the dense Q6_K weights by 2-6 tokens at a time. | A staged Q6_K kernel specialised for 2-6 tokens. | decode +1.1 %, bit-identical | none |
| **Memory layout for one user** | Memory spent on a second session or on RAM prompt snapshots is memory the expert cache doesn't get. | 1 session, 1 GiB RAM prompt cache, 16 GiB disk prompt cache; the expert cache gets the rest. | with the two above: SSD reads per row 39 → 16 MiB | parallel requests queue |

Why not check 15 drafts per pass? A pass costs about 42 ms plus ~21 ms per row, so 16 rows take ~380 ms.
That only pays if more than 10 of the 15 drafts are accepted. In one logged cycle, the draft model's
confidence for tokens 1-5 was 99.9 %, 97.9 %, 66 %, 22 % and 15 %: the cut verified three.

[docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) has the same material with more detail.

## Quantization

### What gets downloaded (~256 GB, pinned)

| file | source | quant | size |
|---|---|---|---:|
| backbone, 4 shards | Unsloth `UD-IQ1_M` | routed experts IQ1_S / IQ2_XXS / IQ2_XS / IQ2_S by layer; attention Q6_K; shared experts Q8_0 / Q5_K; head Q6_K; embeddings Q8_0 | 140 GB |
| Engram table (shard 5) | Unsloth `UD-IQ1_M` | IQ4_NL | 111 GB |
| vision projector | Unsloth `mmproj-BF16.gguf` | BF16 | 1 GB |
| DSpark draft model | Lucebox `DSpark-draft-Q2K-Q4K` | Q2_K / Q4_K | 4.9 GB |

Despite its name, **UD-IQ1_M contains no IQ1_M tensors.** Unsloth's "dynamic" recipe gives each layer and
matrix its own type:

| routed matrices | IQ1_S (1.56 bit) | IQ2_XXS (2.06) | IQ2_XS (2.31) | IQ2_S (2.56) |
|---|---:|---:|---:|---:|
| gate and up (40 layers each) | 20 layers | 18 | 2 | — |
| down (40 layers) | 5 | 15 | 10 | 10 |

The average is ~1.95 bits per routed weight. The down projections get the most bits.

### Why UD-IQ1_M

All three builds were measured on this box (same YMTC PC41Q QLC SSD) with gufo 0.42. The quality rows and the bench row are back to back;
the replay rows compare one UD-IQ2_XXS run (with tracing on) against three UD-IQ1_M runs, so treat them as indicative:

| | GSQ-RCO IQ1_M (AtomicChat) | **UD-IQ1_M** | UD-IQ2_XXS |
|---|---:|---:|---:|
| routed experts | 106.7 GiB | 123.1 GiB | 146.1 GiB |
| share that fits an 86 GiB cache | 81 % | 70 % | 59 % |
| perplexity on private text (lower is better) | 3.98 | 3.80 | 3.64 |
| next-token top-1 | 66.3 % | 67.0 % | 68.0 % |
| multiple choice, no thinking (257 questions) | 56.0 % | 60.7 % | 60.7 % |
| gufo bench tg128 @ 8K, plain, 76 GiB cache | 23.6 tok/s | 20.6 | 18.4 |
| agent replay decode, DSpark, same tuning | — | **27.0 tok/s** | 16.5 tok/s |
| agent replay, fresh 54.7K prompt | — | **927 tok/s** | 633 tok/s |

UD-IQ1_M is the sweet spot here:

- **vs GSQ-RCO IQ1_M:** clearly better than the smaller build on both quality measures.
- **vs UD-IQ2_XXS:** within ~4 % of its perplexity, with the same multiple-choice score.
- **Speed:** ~12 % faster on the bench, and roughly 1.6× in our agent replay, because 70 % of its experts fit
  the cache instead of 59 %.

gufo's own guide recommends UD-IQ2_XXS (with a Q5_K Engram) for 128 GB. This recipe trades that ~4 %
perplexity for speed. If answer quality matters more to you than tokens per second, UD-IQ2_XXS is the
safer pick (see the last paragraph of this section).

<sub>The two replay rows were measured with gufo 0.42 and an earlier version of this patch, on a different
day. That is why UD-IQ1_M's 927 tok/s prefill there differs from the 877 tok/s in the headline table.</sub>

Unsloth's own measurements point the same way:

- **On 1214** (KLD against their BF16 build): UD-IQ1_M averages 91.0 % top-1 agreement and KLD 0.103;
  UD-IQ1_S gets 88.5 % and 0.161.
- **On the earlier 1017 checkpoint:** UD-IQ1_M scored 85.6 on their 6-benchmark average against 87.7 for
  UD-Q8_K_XL.

Only UD-IQ1_M is wired into `lib/manifest.tsv`. gufo 0.43.0 also loads UD-IQ1_S and UD-IQ2_XXS, and since
0.43.0 the 3-bit and MXFP4 expert types of UD-Q2_K_XL and UD-Q4_K_XL. Bigger builds stream more bytes, so
they decode slower here. To try one, swap the manifest rows and the `SHARD1` path in `ds41`. None has been
tested with this recipe.

### The other files

- **Engram, IQ4_NL:** it is read from disk a row at a time and costs ≈ 0 ms per token in the profile, so
  a bigger quant would only cost disk space.
- **Draft model, Q2K-Q4K (4.7 GiB resident):** chosen over larger drafters (Unsloth's Q8_0 is 8 GB) to
  leave memory for the expert cache. Their acceptance rates were not compared here.
- **Vision projector, BF16:** about 1 GiB.

## Performance

All on one box: a Bosgame M5 (Ryzen AI Max+ 395, 128 GB, BIOS UMA 512 MB, Ubuntu 26.04, Linux 7.0).

| SSD | |
|---|---|
| model | YMTC PC41Q 2 TB (`PC41Q-2TB-B`, firmware YM11D343) |
| NAND / interface | QLC, PCIe 4.0 x4 (16 GT/s) |
| role | the only drive: OS, weights and the disk prompt cache share it |
| reads of expert-sized chunks | 3.2-4.3 GB/s, measured |
| thermals | the controller throttles at ~78-80 °C, dropping reads from ~4.3 to 3.2-3.9 GB/s |

This is a slow drive for this job. A TLC PCIe 4.0 drive (Samsung 990 PRO class) should do at least as
well, likely better on decode; a second drive was not tested. Speeds on this machine drift by up to a third between sessions, so every
comparison is back to back, in mirrored order.

### Real use (agent replay)

The workload replays a real coding-agent session:

- a fresh 54.7K-token context;
- then 35 turns that resend the growing conversation (14 to 3,668 new tokens, median 170);
- answers up to 1,200 tokens, thinking on, greedy decoding.

The session is private, so the replay is not published.

| | stock gufo 0.43.0 | this recipe |
|---|---:|---:|
| decode (2 runs each) | 31.62 · 29.54 → **30.6** | 33.30 · 32.82 → **33.1** |
| fresh 54.7K prompt | 448 tok/s | 877 tok/s |
| time to first token per turn | 2.34 s | 2.33 s |
| lowest free RAM | 12.2 GiB | 8.5 GiB |

A long sampled probe (113,891-token prompt, 8,192 tokens generated, T=1) ran at 26.0 tok/s decode and
947 tok/s prefill.

### gufo bench (`./ds41 bench`, anyone can reproduce it)

| test | patch off | patch on |
|---|---:|---:|
| pp2048 @ 8K / 32K context | 1,092 / 1,066 | 1,092 / 1,072 |
| tg128 @ 8K / 32K, plain decode | 20.6 / 20.6 | 20.9 / 20.9 |
| tg128 @ 8K / 32K, DSpark | 74.6 / 75.1 | 79.0 / 79.9 |

**Read this table with care.** `gufo bench` repeats one synthetic text:

- After warm-up ~100 % of experts are cached, and the drafter guesses almost every token.
- The patch therefore shows ~1 % on plain decode and ~6 % with DSpark.
- Its levers act on what the bench hides: several rows per pass, misses on varied text, prompts over
  2,048 tokens (pp2048 is just under that).
- The ~79 tok/s DSpark figure is a repeated-text artefact; real agent work gives ~33.
- To compare with other Strix Halo reports, use the plain tg128 (~21 tok/s).

### Other engines for this model on Strix Halo

Methods differ (varied vs repeated text, exact vs shortcut prefill, different SSDs), so these are
pointers, not a ranking:

- [libosmos](https://github.com/mrsirg97-rgb/libosmos) reports 42.8 tok/s greedy / 39.1 sampled with
  the same UD-IQ1_M on its own coding-session replay, and 398-651 tok/s prefill. That is more decode than
  we measure; nobody has run both on the same box and workload.
- [Project Maya](https://github.com/mw00/project-maya),
  [DeepRiver](https://github.com/BlackRiver-AI/DeepRiver-Flash-Server) (also gufo-based) and
  [Crucible](https://github.com/jaedync/crucible-strix-halo) publish their own numbers.

## Quality

- **What "lossless" means here.** With greedy decoding (temperature 0) the output is identical token for
  token to stock gufo 0.43.0: 36 of 36 replay responses. The expert repack and ss2 kernels compute
  bit-identical results. With sampling (temperature > 0), every token is still drawn from the model's own
  distribution, but one lever (the sampled draft cut) can change *which* sample a given seed produces.
- **The quantization sets the quality.** See [Quantization](#quantization). Per Unsloth's per-task
  measurements, UD-IQ1_M stays closest to the full model on tool calling, code and math (95-97 % top-1
  agreement) and drifts most on multilingual and web text (~83 %).
- **gufo's prompt shortcut** is a small approximation, on by default in gufo and in DeepSeek's own engine
  (see [Techniques](#from-gufo-itself-used-as-is)).
- **The sampled draft cut** keeps sampling exact but can change which sample a given seed produces.
  `DS41_SAMPLED_CUT=0` turns it off.

## Limits

- **Tested on one box.** The whole install path ran on the reference machine as a new user would run it:
  `doctor`, a fresh `build`, `download` (all 7 checksums), `image`, `start`, `smoke` 5/5, `bench`.
  **Not tested:** other Strix Halo machines or SSDs, Podman, a host user whose uid is not 1000, a first
  build with an empty toolchain volume, and downloading the binary from a GitHub release.
- **Modest decode gain.** The patch adds 8 % to decode in real use and ~1 % on gufo's bench. Its big win is
  long prompts (×1.96). [libosmos](https://github.com/mrsirg97-rgb/libosmos) reports more decode than this
  on the same quant, on its own workload.
- **The headline decode number comes from a private replay.** The public checks are `./ds41 smoke` and
  `./ds41 bench`.
- **One request at a time.** Parallel requests queue.
- **Memory is tight.** By default 12 GiB stays free at the worst moment. That is enough for a light desktop,
  not for a desktop running a browser, an IDE and other models; the reference numbers used 8 GiB on a headless box.
- **256K context tested.** The model's native 1M is untested here.

## Setup

### 1. Hardware

- Strix Halo (gfx1151) with **128 GB** RAM.
- An NVMe SSD with **~260 GB free**. Decode reads missed experts from it, so a fast PCIe 4.0 TLC drive
  with a heatsink is worth it.
- Ideally headless, or with little else running.

### 2. BIOS

Set the iGPU memory / **UMA frame buffer to 512 MB** (the minimum). The model runs from GTT, system RAM
that the GPU maps on demand. A large fixed carve-out (e.g. 96 GB) takes that memory away from Linux and
leaves a cache of a few GiB, around 3 tok/s.

### 3. Kernel parameters

Let the GPU map ~119 GiB, then reboot:

```sh
sudo sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="/&amdgpu.gttsize=121539 ttm.pages_limit=31113984 /' /etc/default/grub
sudo update-grub && sudo reboot
cat /sys/class/drm/card*/device/mem_info_gtt_total   # ≈ 127000000000 afterwards
```

Linux ≥ 6.18.4 is recommended. If `grep CmaTotal /proc/meminfo` shows several GiB, a kernel feature
(e.g. kexec handover) has reserved memory the GPU cannot use; `kho=off` or a smaller `cma=` returns it.

### 4. Software

Install Docker and add yourself to the `docker` group. You also need `curl`, `python3` (for the smoke
test) and `git` (to build from source). ROCm is **not** needed on the host: the container brings ROCm
10.1. The host only needs the in-kernel `amdgpu` driver.

### 5. Install and start

```sh
./ds41 doctor     # PASS/WARN/FAIL for every item above, plus port, disk, SSD and cache size
./ds41 install    # downloads ~256 GB (resumable, sha256-checked), builds the image, writes the config
./ds41 start      # first load takes 1-3 min; later starts are similar
./ds41 smoke      # 5 checks: model list, text, tool call, image, code
```

Measured on the reference box (YMTC PC41Q QLC SSD): ~40 min to download at ~110 MB/s, ~3 min to verify checksums, 148 s to load,
13 GiB free after load.

[docs/HOST-SETUP.md](docs/HOST-SETUP.md) has more detail on each step.

## Usage

The server speaks the OpenAI API at `http://127.0.0.1:8000/v1`, model `deepseek-v4.1-flash`:

```sh
curl -s http://127.0.0.1:8000/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "deepseek-v4.1-flash",
  "messages": [{"role": "user", "content": "Explain mixture-of-experts in two sentences."}],
  "reasoning_effort": "low"
}'
```

- **Thinking** is on by default. `"reasoning_effort": "none" | "low" | "medium" | "high" | "max"` sets
  its budget. Agent harnesses that ask for `max` will think a lot; most of a session's time is spent
  writing tokens.
- **Images:** base64 PNG data URLs in `image_url` content parts.
- **Tools:** OpenAI `tools` / `tool_calls`.
- **Context:** 256K tokens per request. The model's native limit is 1M; raise `DS41_CONTEXT` at your own
  risk, it is untested here.
- **Concurrency:** one request at a time; others queue.
- **Prompt cache:** a conversation that resends its history only processes the new tokens. Snapshots
  persist on disk (16 GiB) across restarts.

| command | what it does |
|---|---|
| `./ds41 doctor` | host check (exits non-zero on a FAIL) |
| `./ds41 install [--force]` | doctor + download + image + config |
| `./ds41 download [--no-verify]` | fetch the pinned weights (honours `HF_TOKEN`, `HF_ENDPOINT`) |
| `./ds41 image` | get the patched binary (release asset, or build from source) and build the image |
| `./ds41 build` | compile the patched gufo in a `nixos/nix` container; no GPU needed |
| `./ds41 start` · `stop` · `status` · `logs -f` | background server; Docker restarts it after a reboot |
| `./ds41 serve` | foreground server |
| `./ds41 smoke` | API checks |
| `./ds41 bench` | gufo's pp/tg benchmark (stop the server first) |
| `./ds41 config` | effective settings, including the cache size it would use now |
| `./ds41 uninstall` | remove the container and image; the weights stay |

## Configuration

`~/.config/ds41/ds41.conf` is created by `install`. Every line is optional:

| setting | default | notes |
|---|---|---|
| `DS41_MODELS_DIR` | `~/.local/share/ds41/models` | put it on your fastest NVMe |
| `DS41_HOST` / `DS41_PORT` | `127.0.0.1` / `8000` | the API has no authentication: firewall it before using `0.0.0.0` |
| `DS41_EXPERT_CACHE_GIB` | `auto` | MemAvailable at start − ~23 GiB − `DS41_RAM_FLOOR_GIB`, at most 92 |
| `DS41_RAM_FLOOR_GIB` | `12` | RAM left for the OS at the worst moment; `8` on a headless box (+~5 % decode), more on a busy desktop |
| `DS41_DSPARK` | `1` | `0` frees 4.7 GiB for the cache but decodes ~25 % slower on agent text |
| `DS41_VISION` | `1` | `0` frees ~1 GiB |
| `DS41_LEVERS` | `on` | `off` = stock gufo 0.43.0 behaviour, for your own A/B |
| `DS41_SAMPLED_CUT` | `1` | `0` = seed-reproducible sampling, ~4 % slower at T > 0 |
| `DS41_CONTEXT` | `262144` | tokens per request |
| `DS41_PROMPT_RAM_GIB` / `DS41_PROMPT_DISK_GIB` | `1` / `16` | prompt-cache budgets |
| `DS41_EXTRA_ENV` / `DS41_EXTRA_ARGS` | empty | extra server environment / `gufo serve llm` flags |

## Troubleshooting

| symptom | cause and fix |
|---|---|
| `doctor`: GTT small or carve-out large | kernel parameters or BIOS, see [Setup](#setup); with a 96 GB carve-out decode drops to ~3 tok/s |
| `doctor`: port in use | another server owns 8000: set `DS41_PORT` |
| slow decode | `./ds41 status` prints the last expert-cache line. Many MiB read per token means a small cache (close other programs, or `DS41_DSPARK=0`) or a slow or hot SSD |
| exits while loading | `./ds41 logs`; out of memory → lower `DS41_EXPERT_CACHE_GIB` or raise `DS41_RAM_FLOOR_GIB` |
| the whole machine freezes | a Strix Halo that runs out of memory with GPU buffers mapped can hang hard. Do not run a second large GPU job (another model, a game, a Vulkan browser tab) next to the server |

## Building from source

`./ds41 build` clones gufo v0.43.0 (checking the commit), applies the patch and compiles a gfx1151 binary
in a `nixos/nix` container. The first run downloads gufo's ~19 GB toolchain into a Docker volume. After
that a build takes ~6-10 minutes. `./ds41 image` wraps the binary into the official
`gufo-runtime:0.43.0` image (pinned by digest), through gufo's own launcher, so it loads the same patched
ROCm runtime as stock gufo. `./ds41 install` builds from source by itself when no prebuilt binary is
published. Maintainers: see [RELEASING.md](RELEASING.md).

## Credits and license

MIT, see [LICENSE](LICENSE). This project builds on:

- [gufo](https://github.com/gufo-org/gufo) (MIT, gufo contributors), which did the hard part;
- Unsloth's GGUF quantization and vision projector;
- Lucebox's DSpark draft model;
- DeepSeek's weights.

All are MIT licensed; see [NOTICE.md](NOTICE.md). gufo's own license and third-party notices, which cover the
prebuilt binary, are in [notices/gufo-0.43.0/](notices/gufo-0.43.0/) and attached to every release. This project is not affiliated with any of them, nor
with AMD.
