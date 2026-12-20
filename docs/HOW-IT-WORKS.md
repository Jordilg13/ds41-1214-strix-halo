# How it works

## How a 233 GiB model runs in 128 GB

DeepSeek-V4.1-Flash is a mixture-of-experts (MoE) model with 40 layers. Each layer has 384 routed experts
plus one shared expert, and every token uses 6 routed experts per layer. It also carries a large
**Engram** n-gram table (16 million rows) that the model looks up as it reads text.

With the UD-IQ1_M weights:

| part | size | where it lives while serving |
|---|---:|---|
| routed experts (543 B parameters, ~1.95 bits each) | 123.1 GiB | the **expert cache** in GPU-visible RAM (79 GiB by default here); the rest is read from the SSD when a token needs it |
| dense weights: attention, shared experts, embeddings, head | 7.1 GiB | resident |
| Engram table (IQ4_NL) | 103 GiB | on the SSD; each lookup reads one 144-byte row |
| DSpark draft model | 4.7 GiB | resident |
| vision projector | 0.9 GiB | resident |

A 128 GB Strix Halo shows ~122.7 GiB to Linux, so about two thirds of the expert bytes fit. gufo streams
the rest from the SSD with direct I/O.

```mermaid
flowchart LR
  SSD[("NVMe SSD<br/>233 GiB of GGUF")] -->|"missed experts<br/>~4 GB/s"| CACHE["expert cache<br/>~79 GiB, in GTT"]
  SSD -->|"Engram rows<br/>on demand"| GPU
  CACHE -->|"~170 GB/s"| GPU["Radeon 8060S<br/>gfx1151"]
  RES["resident: dense weights,<br/>KV cache, drafter, vision<br/>~23 GiB"] --> GPU
```

At the worst moment the server holds the expert cache, ~10.3 GiB of dense weights, runtime and KV cache,
4.75 GiB of drafter, 1.0 GiB of vision and up to ~4 GiB of scratch for wide prompt passes. `./ds41` sizes
the cache from `MemAvailable` when it starts so that `DS41_RAM_FLOOR_GIB` (12 GiB by default) stays free,
because a Strix Halo that runs out of memory with GPU buffers mapped can freeze.

## Where a token's time goes

One generated token, measured with a profiler on the agent replay (see [PERFORMANCE.md](PERFORMANCE.md)) on a
gufo 0.42 build before this patch's decode work, at 27.8 tok/s with DSpark on:

| part of a token | ms | share |
|---|---:|---:|
| reading the dense weights (one read per pass, shared by its tokens) | 10.2 | 28 % |
| computing the routed experts | 9.4 | 26 % |
| **GPU idle, waiting for missed experts to arrive from the SSD** | **9.4** | **26 %** |
| attention and indexer (55-77K context) | 2.8 | 8 % |
| everything else (hyper-connections, drafter, sampling) | 4.2 | 12 % |

The expert cache served ~99 % of lookups, yet the 1 % of misses cost a quarter of the time:

- an expert is ~8 MiB, and the SSD delivers it ~40× slower than RAM;
- a token makes 240 expert choices (6 × 40 layers), so 1 % is 2-3 misses for every token.

The SSD-wait row is the one that depends most on the drive: a faster SSD shrinks it, a slower or hotter
one grows it. Each lever below shrinks one row of this table.

## What gufo does (used as is)

- **Expert streaming with a bounded cache** (`--stream-experts`, `--expert-cache-bytes`). Dense weights stay
  resident; routed experts live in a slot cache in GTT and missed ones are read with direct I/O. Since
  0.43.0, gufo no longer predicts experts during decode.
- **DSpark speculative decoding.** A 4.7 GiB draft model proposes the next tokens. DeepSeek checks the
  anchor plus the drafts in one pass (each one a "row") and keeps the prefix it agrees with. The dense
  weights are read once per pass and shared by every row. It is lossless: the big model decides every
  token.
- **Prompt shortcut.** Layers 0-19 run over every prompt token; layers 20-39 run only over the last 140
  positions, and layer 20 still compresses every position into the global KV. That is about half the prompt
  work. It is an approximation of a full prompt pass, on by default in gufo. This recipe does not change it.

## What this patch adds

One patch per lever in `patches/gufo-0.43.0/` ([PATCH.md](PATCH.md)). Every lever has its own switch in
`ds41.conf` (`./ds41 levers` lists them); `DS41_LEVERS=off` turns them all off, so the same binary behaves like
stock gufo 0.43.0.

Each lever was measured on its own, back to back with and without it, on the build it was developed on.
The gains overlap and were measured on different builds, so they don't add up to the end-to-end result;
the A/B in [PERFORMANCE.md](PERFORMANCE.md) is the number to trust.

| lever (switch) | the problem | what it does | measured | build | cost |
|---|---|---|---|---|---|
| **Wide prompt passes when idle** (`GUFO_WIDE_WHEN_IDLE`, `DS41_WIDE_BATCH=8192`) | A 2,048-token pass makes 12,288 expert choices per layer, ~32 per expert, so it touches nearly every expert anyway, and each pass pays one read of all of them. Stock gufo only widens passes when the SSD is very busy, which this quant never reaches. | When no other request waits, long prompts run in 8,192-token passes: each expert is read ~4× less often (7 passes instead of 27 for 55K tokens). | fresh 54.7K prompt ×2.07 (see PERFORMANCE) | 0.43 | ~4 GiB more memory while a long prompt runs |
| **Expert repack at upload** (`DS41_EXPERT_REPACK`, default on) | Routed-expert kernels read weights in short scattered pieces. | When an expert enters the cache, its weights are rewritten into 32-row tiles, so the GPU reads each row with long, coalesced 16-byte loads. Same bytes, same arithmetic. | routed-expert time −16 %, decode +6.7 %, bit-identical | 0.42 | none |
| **Multi-row indexer** (`DS41_MR_INDEXER`, default on) | When DSpark checks several rows, the attention indexer scored each row separately, reloading the same keys and reading the queries through shared memory. | One kernel scores up to 4 rows per key tile: keys are loaded once, queries come in through scalar loads. | indexer GPU time −62 % (0.69 ms per token); decode +3 to +6 %; bit-identical | 0.43 | none |
| **Steal cap** (`DS41_STEAL_CAP_GIB=3`) | Decode misses sit in layers 20-39. Smaller experts of layers 0-19 were taking the bigger slots of layers 20-39: 78 % of decode misses were experts that decoding itself had evicted. | Layers 0-19 may hold at most 3 GiB of the larger slot classes. | SSD reads −8 %, decode +2-4 % | 0.42 | none |
| **ss2 Q6_K kernel** (`DS41_GEMV_SS2`, default on) | DSpark passes multiply the dense Q6_K weights by 2-6 tokens at a time. | A staged Q6_K kernel specialised for 2-6 tokens. | decode +1.1 %, bit-identical | 0.42 | none |
| **Timing-aware sampled draft cut** (`DS41_SAMPLED_CUT=1`) | Each extra row in a DSpark pass costs ~21 ms. At temperature > 0, gufo checks every draft above a fixed 60 % confidence. | Checks a draft only if its chance of acceptance pays for its ~21 ms. | decode +4.1 % at T=1 | 0.42 | a seeded sampled request may not repeat bit for bit; `DS41_SAMPLED_CUT=0` restores gufo's fixed cut |

`./ds41` also sets the memory for one user: one session, a 1 GiB RAM prompt cache and a 16 GiB disk prompt
cache, so the expert cache gets the rest. Parallel requests queue.

### Why each checked row costs ~21 ms

One DSpark cycle measured `42 ms + ~21 ms per row` on this model. The dense weights are read once per cycle
and shared by every row, but each row picks its own 6 experts per layer, rarely the same ones, so a row
brings ~10 ms of expert compute and ~8 ms of expert misses. A draft with a 20 % chance of acceptance costs
21 ms for ~0.2 tokens, worse than the ~37 ms per token the cycle averages. That is why the cut exists.

It is also why checking 15 drafts per pass doesn't pay: 16 rows take ~380 ms, so more than 10 of the 15
drafts would have to be accepted. In one logged cycle, the draft model's confidence for tokens 1-5 was
99.9 %, 97.9 %, 66 %, 22 % and 15 %: the cut checked three.

### Why prefill doubles but time to first token improves much less

Most agent turns add a few hundred new tokens to a cached conversation (median 170 in the replay). Wide
passes only start above 2,048 new tokens, so they speed up fresh contexts and big pastes, not short turns.

## Quality

- **Lossless at greedy decoding:** the output is token for token identical to stock gufo 0.43.0. Expert repack,
  the multi-row indexer and the ss2 kernel compute bit-identical results; the scheduling levers change what is
  cached and when, not the arithmetic.
- **Sampling:** at temperature > 0 every token is still drawn from the model's own distribution, but the sampled
  draft cut can change *which* sample a given seed produces. `DS41_SAMPLED_CUT=0` turns it off.
- **The quantization sets the quality,** see [QUANTIZATION.md](QUANTIZATION.md); gufo's prompt shortcut is
  the one approximation in the serving path.

The checks behind these claims, and benchmark scores of the served model: [CORRECTNESS.md](CORRECTNESS.md).
