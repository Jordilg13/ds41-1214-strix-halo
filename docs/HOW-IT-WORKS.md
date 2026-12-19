# How it works

DeepSeek-V4.1-Flash is a mixture-of-experts model: 40 layers, 384 routed experts per layer, each token
uses 6 of them plus one shared expert. The Unsloth UD-IQ1_M build is 130 GiB of backbone (123 GiB of it
routed experts) plus a 103 GiB Engram n-gram table. A 128 GB Strix Halo shows about 122.7 GiB to Linux,
so the model cannot be held in memory. gufo keeps the dense weights resident, streams routed experts from
the SSD into an **expert cache** in GPU-visible memory, and reads Engram rows from disk on demand.

## Where a token's time goes

Measured with a profiler on the replay below (before this recipe's decode work, 27.8 tok/s, DSpark on):

| part | ms per token | share |
|---|---:|---:|
| reading the dense weights (shared by every token of a pass) | 10.2 | 28 % |
| computing the routed experts | 9.4 | 26 % |
| **GPU idle, waiting for missed experts to arrive from the SSD** | **9.4** | **26 %** |
| attention + indexer (55-77K context) | 2.8 | 8 % |
| everything else (hyper-connections, drafter, sampling) | 4.2 | 12 % |

The expert cache already served ~99 % of expert lookups, yet the 1 % of misses cost a quarter of the
time: one expert (~8 MiB) comes from RAM at ~170 GB/s but from the SSD at ~4 GB/s. Every lever below
attacks one row of that table.

## The levers

All of them are lossless: with greedy decoding the output is token-for-token identical to stock gufo 0.43.0
(36/36 turns of the replay). The kernel changes are bit-identical.

| lever | switch (set by `./ds41`) | mechanism | measured effect | cost |
|---|---|---|---|---|
| bigger expert cache, 1 session, 1 GiB prompt cache | `--expert-cache-bytes`, `--sessions=1`, `--cache-ram-bytes` | memory goes to experts instead of a second session or prompt snapshots | SSD reads per verified row 39 → 16 MiB (with the two below); 78 → 82 GiB alone: +5.6 % decode | free RAM at the worst moment ~12 → ~8 GiB; parallel requests queue |
| steal cap | `DS41_STEAL_CAP_GIB=3` | layers 0-19 may hold at most 3 GiB of the bigger slot classes of layers 20-39, where decode misses concentrate | reads −8 %, decode +2-4 % | none measured |
| no expert prediction during decode | upstream since 0.43.0 | the old predictor was right 26 % of the time; its other reads were wasted | reads −27 % | the next prompt gets 10 % slower when the cache is small (fine at 82+ GiB) |
| expert repack at upload | `DS41_EXPERT_REPACK` (default on) | experts are rewritten into 32-row tiles when they enter the cache, so the GPU reads each row in long coalesced 16-byte loads | routed-expert time −16 %, decode +6.7 % | none (same bytes, bit-identical) |
| ss2 Q6_K kernel | `DS41_GEMV_SS2` (default on) | a staged Q6_K matrix-vector kernel for 2-6 tokens | decode +1.1 % | none (bit-identical) |
| timing-aware sampled draft cut | `DS41_SAMPLED_CUT=1` | at temperature > 0, verify a draft only if its acceptance odds pay for the ~21 ms a verify row costs (see DSpark below) | decode +4.1 % at T=1 | a seeded sampled request may not repeat bit for bit across runs (upstream keeps a fixed cut for exactly that reason; samples still follow the model's distribution); set `DS41_SAMPLED_CUT=0` if you need seed replay |
| wide prompt passes when idle | `GUFO_WIDE_WHEN_IDLE=1 DS41_WIDE_BATCH=8192 DS41_WIDE_MIN=2049 GUFO_WIDE_KEEP=1` | a pass of 2,048 tokens makes 12,288 expert choices (~32 per expert), so it touches nearly every expert anyway; 8,192-token passes read each expert ~4× less often | fresh 54.7K-token prompt: 448 → 877 tok/s | ~4 GiB more memory during long prompts; one prompt at a time holds the wide rows |
| DSpark speculative decoding | `--speculative=dspark` (upstream feature) | a small drafter proposes tokens; DeepSeek checks them in one pass and keeps the matching prefix | 20.0 → 27.0 tok/s on agent text | ~4.7 GiB taken from the expert cache; gains depend on the text (code and agent turns draft well, prose less) |

`DS41_LEVERS=off` in the config turns all of this patch's switches off: the same binary then behaves like
stock gufo 0.43.0, which is how the A/B below was run.

## Why each verify row costs ~21 ms

One DSpark cycle measured `42 ms + ~21 ms per row` on this model. The dense weights are read once per cycle
and shared by every row, but each row picks its own 6 experts per layer and rarely the same ones, so a row
brings ~10 ms of expert compute and ~8 ms of expert misses. A draft with a 20 % chance of acceptance costs
21 ms for ~0.2 tokens, worse than the ~37 ms per token the cycle averages. That is why the cut exists, and
why 15 drafts per cycle would need more than 10 accepted tokens to break even.

## gufo's prompt shortcut (upstream default, not part of this patch)

gufo runs layers 0-19 over every prompt token and layers 20-39 only over the last 140 positions (layer 20
still compresses every position into the global KV). That is about half the prompt work. gufo's own
quality report: the top token agrees at 254-255 of 256 positions, mean KL 0.0002-0.0023. Keep this in mind
when comparing prompt speeds with engines that run every layer over every token.

## Quality

The engine changes do not change outputs. Quality is set by the quantization: on a private-text perplexity
pass UD-IQ1_M scores 3.80 against UD-IQ2_XXS's 3.64 (a multiple-choice set tied at 60.7 %), while UD-IQ1_M
decodes ~12 % faster on gufo's bench and roughly 1.6× in our agent replay (one UD-IQ2_XXS run), because
more of its experts fit the cache.
