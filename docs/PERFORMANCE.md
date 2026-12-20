# Performance

All numbers come from one machine, measured back to back: speeds on it drift by up to a third between
sessions, so only runs made one after another are compared, in mirrored order.

## Test machine

| | |
|---|---|
| computer | Bosgame M5: Ryzen AI Max+ 395, 128 GB LPDDR5X, BIOS UMA 512 MB, GTT ~122 GiB |
| OS | Ubuntu 26.04, Linux 7.0 |
| SSD | YMTC PC41Q 2 TB (`PC41Q-2TB-B`, firmware YM11D343): QLC NAND, PCIe 4.0 x4 |
| SSD role | the only drive: OS, weights and the disk prompt cache share it |
| SSD speed | 3.2-4.3 GB/s on expert-sized reads, measured; the controller throttles at ~78-80 °C |

This is a slow drive for the job. Decode is the number most tied to it, because missed experts are read
from it while generating; prompt speed and `gufo bench` depend on it less.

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

- **The SSD.** Decode reads the experts the cache misses (24 MiB per checked row in the A/B above), so a faster
  drive helps decode most. Prefill and `gufo bench` depend on it less.
- **The expert-cache size.** `DS41_RAM_FLOOR_GIB=8` on a headless box gives the cache 4 GiB more, worth ~5 %
  decode in earlier measurements. A busy desktop at start leaves less.
- **The text.** DSpark accepts more drafts on code and agent turns than on prose, so decode on chat text is
  lower than on the replay.
- **Context length.** Long contexts cost more attention per token; the replay runs at 55-77K.
