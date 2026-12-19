# Results

All numbers come from one box: a Bosgame M5 (Ryzen AI Max+ 395, 128 GB LPDDR5X, BIOS UMA 512 MB, GTT
~122 GiB, Ubuntu 26.04, Linux 7.0) with a single **YMTC PC41Q 2 TB** NVMe (`PC41Q-2TB-B`, firmware YM11D343;
QLC NAND, PCIe 4.0 x4) that holds the OS, the weights and the disk prompt cache. That SSD is slow for this
job (3.2-4.3 GB/s on expert-sized reads, throttling at ~78-80 °C), so a faster drive should do at least
as well. Decode is the number most tied to the drive, because missed experts are read from it while
generating; prompt speed and `gufo bench` (whose experts end up cached) depend on it less. Benchmarks on this machine drift by up to a third between sessions, so only back-to-back runs
are compared.

## A/B: this recipe vs stock gufo 0.43.0

Same weights (Unsloth UD-IQ1_M + Lucebox DSpark + mmproj), same memory settings (86 GiB expert cache,
1 GiB RAM prompt cache, one session, DSpark, vision on), page cache dropped before each run, runs in
mirrored order (stock, recipe, recipe, stock) so a linear drift cancels.

Workload: a replay of a real coding-agent session: a 54.7K-token fresh context, then 35 turns that resend
the growing conversation plus the next message (14 to 3,668 new tokens, median 170; answers up to 1,200
tokens, median 72), thinking on, greedy. The session is private, so the replay
file is not published; [smoke.py](../scripts/smoke.py) and `./ds41 bench` are the public checks.

| build | decode tok/s (2 runs) | mean | fresh 54.7K prompt | time to first token per turn | min free RAM |
|---|---|---:|---:|---:|---:|
| stock gufo 0.43.0 | 31.62 · 29.54 | 30.6 | 448 tok/s | 2.34 s | 12.2 GiB |
| **this recipe** | 33.30 · 32.82 | **33.1** | **877 tok/s** | 2.33 s | 8.5 GiB |

- +8.1 % decode, ×1.96 fresh-prompt speed; the slowest recipe run beat the fastest stock run.
- Output: 36 of 36 responses identical token for token (6,410 generated tokens).
- A long sampled probe (113,891-token prompt, 8,192 tokens generated, T=1) decoded at 26.0 tok/s and
  prefilled at 947 tok/s.

## gufo bench (public, reproducible: `./ds41 bench`)

Run with this repo's `./ds41 bench` on the same box (installed from the pinned downloads: Unsloth's own
shard 5 and vision file, the binary built by `./ds41 build`). 89 GiB cache without the drafter, 85 GiB with
it; each column is the mean of runs made back to back in the order on, off, on.

| test | patch off (stock behaviour) | **patch on** |
|---|---:|---:|
| pp2048 (first test, includes filling the cache) | 931 | 920 |
| pp2048 @ 8K context | 1,092 | 1,092 |
| pp2048 @ 32K context | 1,066 | 1,072 |
| tg128, plain | 19.1 | 19.2 |
| tg128 @ 8K, plain | 20.6 | 20.9 |
| tg128 @ 32K, plain | 20.6 | 20.9 |
| tg128 @ 8K, DSpark | 74.6 | **79.0** |
| tg128 @ 32K, DSpark | 75.1 | **79.9** |

**Read this table carefully.** On gufo's bench the patch adds ~1 % to plain decoding (noise) and ~6 % with
DSpark. That is expected: the bench repeats one text, so after warm-up ~100 % of experts are cached and
the drafter guesses almost every token. The patch's levers act on what the bench hides: several drafted
rows checked per pass (expert repack, sampled cut), expert-cache misses on varied text (steal cap), and
prompts longer than 2,048 tokens (wide passes; pp2048 is below that). The ~79 tok/s DSpark figure is a
repeated-text number; real agent work gives ~33 (table above). For comparison with other Strix Halo
reports, the plain tg128 (~21 tok/s) is the number to use.

`gufo bench` repeats one synthetic text, so the expert cache warms up on it: it measures compute more
than SSD streaming and is optimistic next to real, varied prompts. It is the number other Strix Halo
reports use, which is why it is here.

## Install path tested

On the box above, as a new user would run it: `./ds41 doctor` (all PASS), `./ds41 build` from a fresh gufo
clone (577 steps, ~6 min with the toolchain already cached), `./ds41 download` (all 7 pinned sha256 values
verified), `./ds41 image`, `./ds41 start` (ready in 148 s, auto expert cache 85 GiB, 13 GiB free after
load), `./ds41 smoke` (5/5: model list, text, tool call, image, code) and `./ds41 bench`.

## What was not tested

- Other Strix Halo boxes, other SSDs, Podman, or a host user whose uid differs from the container's
  default (the scripts pass `--user $(id -u):$(id -g)`; not exercised with another uid).
- `./ds41 build` with an empty toolchain volume (the ~19 GB first download) and the GitHub-release
  download of the binary (no release exists yet).
- Concurrent requests (the recipe uses one session; parallel requests queue).
- TP2 (two boxes over USB4): the patch was not tried there.
