# Performance

All numbers come from one machine, measured back to back: speeds on it drift by up to a third between
sessions, so only runs made one after another are compared, in mirrored order.

## Test machine

| | |
|---|---|
| computer | Bosgame M5: Ryzen AI Max+ 395, 128 GB LPDDR5X, BIOS UMA 512 MB, GTT ~122 GiB |
| OS | Ubuntu 26.04, Linux 7.0 |
| slow SSD | YMTC PC41Q 2 TB (`PC41Q-2TB-B`, firmware YM11D343): QLC NAND, PCIe 4.0 x4. OS, weights and the disk prompt cache share it |
| slow SSD speed | 4 MiB random reads: 3.8 GB/s at QD1, 4.1 GB/s at QD8 (fio, direct I/O); the controller throttles at ~78-80 °C |
| fast SSD | WD_BLACK SN7100 1 TB (firmware 7615M0WD): TLC NAND, PCIe 4.0 x4, no heatsink. Weights only, added 2026-12-20 |
| fast SSD speed | 4 MiB random reads: 5.9 GB/s at QD1, 7.0 GB/s at QD8 (same fio run); 73 °C max after 5 min of reads |

The YMTC is a slow drive for the job. Decode and long prompts both read the experts the cache misses from
the SSD, so the drive sets a large part of the speed; `gufo bench` depends on it less. Unless a section
says otherwise, numbers below are on the slow SSD. [Same recipe, two SSDs](#same-recipe-two-ssds) compares
them.

## A/B: this recipe vs stock gufo 0.43.0

- **Builds:** stock gufo 0.43.0 (`b4ffa66`) vs the v0.43.0-ds41.2 release binary (same commit + this
  patch, all levers at their defaults).
- **Same weights:** Unsloth UD-IQ1_M + Lucebox DSpark + vision projector.
- **Same memory settings:** 79 GiB expert cache (what `./ds41` picks by default on this machine,
  `DS41_RAM_FLOOR_GIB=12`), 1 GiB RAM prompt cache, one session, DSpark and vision on.
- **Procedure:** page cache dropped and GPU cooled before each run; order stock, recipe, recipe, stock, so
  a linear drift cancels. 2026-12-20.
- **Harness:** our replay harness starts the server with the same flags as `./ds41`, except a 4 GiB disk
  prompt cache. Its copy of the Engram shard has the same tensor data as Unsloth's, and its vision file
  comes from another upload; a text-only replay doesn't use it.

**Workload:** a replay of a real coding-agent session. A 54.7K-token fresh context, then 35 turns that
resend the growing conversation plus the next message (14 to 3,668 new tokens, median 170), answers up to
1,200 tokens (median 72), thinking on, greedy. The session is private, so the replay is not published;
`./ds41 smoke` and `./ds41 bench` are the public checks.

| build | decode tok/s (2 runs) | mean | fresh 54.7K prompt | time to first token per turn | lowest free RAM |
|---|---|---:|---:|---:|---:|
| stock gufo 0.43.0 | 30.42 · 29.16 | 29.8 | 438 tok/s | 2.63 s | 17.4 GiB |
| **this recipe** | 33.12 · 31.72 | **32.4** | **907 tok/s** | 2.40 s | 13.5 GiB |

- Decode +8.8 %, fresh-prompt speed ×2.07. The slower recipe run beat the faster stock run.
- Output: 36 of 36 responses identical token for token (6,410 generated tokens).
- Time to first token per turn improves much less (−9 %) than fresh prefill, because most turns add only
  a few hundred new tokens; see
  [HOW-IT-WORKS.md](HOW-IT-WORKS.md#why-prefill-doubles-but-time-to-first-token-improves-much-less).

## Same recipe, two SSDs

The v0.43.0-ds41.2 release binary with the same settings as the A/B above. Only the directory holding the
weights changes (`DS41_MODELS_DIR`); the 7 files were copied to the SN7100 and checked by sha256. The disk
prompt cache stays on the YMTC in both arms. Order: slow, fast, fast, 2026-12-20 evening.

| weights on | decode tok/s | fresh 54.7K prompt | time to first token per turn | lowest free RAM | peak SSD temperature |
|---|---:|---:|---:|---:|---|
| slow SSD (YMTC, QLC) | 31.39 | 743 tok/s | 2.80 s | 14.4 GiB | 81 °C (YMTC controller) |
| **fast SSD (SN7100, TLC)**, run 1 | **36.17** | **1,183 tok/s** | **1.80 s** | 14.4 GiB | 70 °C |
| **fast SSD (SN7100, TLC)**, run 2 | **36.16** | **1,189 tok/s** | **1.79 s** | 14.3 GiB | 69 °C |

- **Decode +15 %, fresh-prompt speed +59 %, time to first token −36 %** with the faster drive. Output:
  36 of 36 responses identical in every run.
- The model reads the same amount from the SSD in both arms (~24 MiB per checked row, 98.5 % cache hits):
  the gain is read speed, not fewer reads.
- The slow-SSD control came out below the A/B table above on prefill (743 vs 835-978 tok/s): its
  controller reached 81 °C, its throttle range. With the weights moved off it, it stayed at ≤ 74 °C.
- Not mirrored (a second slow-SSD run was skipped); the two fast runs agree to 0.03 %. The fast copies were
  freshly written; TLC should keep its read speed as data ages, but that is not measured yet.

`./ds41 bench` on the fast SSD (two runs each, mean; ~21 h after the slow-SSD rows below, so only a rough
comparison):

| test | slow SSD | fast SSD |
|---|---:|---:|
| pp2048 @ 8K context | 1,016 | 1,106 |
| pp2048 @ 32K context | 1,044 | 1,088 |
| tg128 @ 8K, plain | 20.8 | 21.0 |
| tg128 @ 32K, plain | 21.0 | 21.1 |
| tg128 @ 8K, DSpark | 80.0 | 82.6 |
| tg128 @ 32K, DSpark | 81.2 | 82.9 |

The bench repeats one text and is nearly compute-bound (see below), so the drive barely moves it; the
replay is where the SSD shows.

### What to expect with your drive

Rule of thumb from the two drives: per generated token, about 20 ms is compute and the rest is waiting on
the SSD, roughly 45 ms divided by the drive's GB/s on 4 MiB random reads. That predicts (estimate, not
measured):

| 4 MiB random-read speed (QD1) | typical drive | decode, agent replay |
|---|---|---:|
| ~6 GB/s | PCIe 4.0 TLC (measured: SN7100) | ~36 tok/s |
| ~3.8 GB/s | PCIe 4.0 QLC (measured: YMTC PC41Q) | ~31 tok/s |
| ~3 GB/s | PCIe 3.0 NVMe | ~28 tok/s |
| ~2 GB/s | DRAM-less or throttling NVMe | ~24 tok/s |
| ~0.5 GB/s | SATA SSD | ~9 tok/s |

Prefill and time to first token fall faster than decode on a slow drive. QLC drives read settled data
slower than freshly written data, and a hot controller throttles; measure yours with `fio` (4 MiB random
reads, direct I/O, on a file of the weights) before comparing.

## gufo bench (public: `./ds41 bench`)

The same release binary with the patch on and off (`DS41_LEVERS=off`), in the order on, off, off, on, right
after the A/B above. 83 GiB cache without the drafter, 79 GiB with it; the pp rows come from the runs
without the drafter.

| test | patch off | **patch on** |
|---|---:|---:|
| pp2048 @ 8K context | 1,055 | 1,016 |
| pp2048 @ 32K context | 1,038 | 1,044 |
| tg128 @ 8K, plain | 20.5 | 20.8 |
| tg128 @ 32K, plain | 20.6 | 21.0 |
| tg128 @ 8K, DSpark | 75.2 | 80.0 |
| tg128 @ 32K, DSpark | 74.8 | 81.2 |

**Read this table with care.** `gufo bench` repeats one synthetic text:

- After warm-up nearly every expert is cached and the drafter guesses almost every token, so the bench
  measures compute more than SSD streaming and is optimistic next to real, varied prompts.
- Most levers act on what the bench hides: several rows checked per pass, misses on varied text, and
  prompts over 2,048 tokens (pp2048 is just under that).
- The DSpark tg128 figure is a repeated-text number; the agent replay above is the realistic one.
- On this bench the patch adds ~1-2 % to plain decode and ~6-9 % with DSpark. pp2048 at 8K came out 3.7 %
  lower with the patch this time and equal at 32K. The ds41.1 bench measured both equal (1,092 / 1,092),
  and the two patch-off runs here differ from each other by 2.6 %, so we read it as noise, but it is what
  was measured.

## What the speed depends on

- **The SSD.** Decode and long prompts read the experts the cache misses (24 MiB per checked row in the A/B
  above). Moving the weights from a QLC to a TLC drive gave +15 % decode and +59 % prefill; see
  [Same recipe, two SSDs](#same-recipe-two-ssds). `gufo bench` depends on it little.
- **The expert-cache size.** `DS41_RAM_FLOOR_GIB=8` on a headless box gives the cache 4 GiB more, worth ~5 %
  decode in earlier measurements. A busy desktop at start leaves less.
- **The text.** DSpark accepts more drafts on code and agent turns than on prose, so decode on chat text is
  lower than on the replay.
- **Context length.** Long contexts cost more attention per token; the replay runs at 55-77K.
