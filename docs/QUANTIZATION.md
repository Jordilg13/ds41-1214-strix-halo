# Quantization

## What gets downloaded (~256 GB, pinned)

Every file is pinned by revision and sha256 in [lib/manifest.tsv](../lib/manifest.tsv).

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

## Why UD-IQ1_M

Three builds of the 1214 checkpoint were measured on the test machine (same SSD) with gufo 0.42, before
this patch. The quality rows and the bench row are back to back. The replay rows compare one UD-IQ2_XXS run
(with tracing on) against three UD-IQ1_M runs, so treat them as indicative.

| | GSQ-RCO IQ1_M (AtomicChat) | **UD-IQ1_M** | UD-IQ2_XXS |
|---|---:|---:|---:|
| routed experts | 106.7 GiB | 123.1 GiB | 146.1 GiB |
| share that fits an 86 GiB cache | 81 % | 70 % | 59 % |
| perplexity on private text (lower is better) | 3.98 | 3.80 | 3.64 |
| next-token top-1 | 66.3 % | 67.0 % | 68.0 % |
| multiple choice, no thinking (257 questions) | 56.0 % | 60.7 % | 60.7 % |
| gufo bench tg128 @ 8K, plain, 76 GiB cache | 23.6 tok/s | 20.6 | 18.4 |
| agent replay decode, DSpark | — | **27.0 tok/s** | 16.5 tok/s |
| agent replay, fresh 54.7K prompt | — | **927 tok/s** | 633 tok/s |

- **vs GSQ-RCO IQ1_M:** clearly better than the smaller build on both quality measures.
- **vs UD-IQ2_XXS:** within ~4 % of its perplexity, with the same multiple-choice score, and ~12 % faster
  on the bench and ~1.6× in the agent replay, because 70 % of its experts fit the cache instead of 59 %.

gufo's own guide recommends UD-IQ2_XXS for 128 GB. This recipe trades that ~4 % of perplexity for speed.
If answer quality matters more to you than tokens per second, UD-IQ2_XXS is the safer pick.

## Other builds

Only UD-IQ1_M is wired into `lib/manifest.tsv`. gufo 0.43.0 also loads UD-IQ1_S and UD-IQ2_XXS, and the
3-bit and MXFP4 expert types of UD-Q2_K_XL and UD-Q4_K_XL. Bigger builds stream more bytes, so they decode
slower here. To try one, swap the manifest rows and the `SHARD1` path in `ds41`. None has been tested with
this recipe.

## The other files

- **Engram, IQ4_NL:** read from disk one row at a time; it costs ≈ 0 ms per token in the profile, so a
  bigger quant would only cost disk space.
- **Draft model, Q2K-Q4K (4.7 GiB resident):** a bigger drafter takes memory from the expert cache.
  Lucebox's MXFP4-Q8 drafter (7.4 GiB) was measured against it on the agent replay (gufo 0.43 with this patch): tokens
  per cycle +5.3 %, decode +3.4 % at the same cache size, but the lowest free RAM fell from 9.5 to 6.9 GiB,
  so it was not adopted.
- **Vision projector, BF16:** about 1 GiB.
