# Correctness

Two questions, checked separately:

1. **Does the patch change what the model says?** Compared against stock gufo 0.43.0 on the same machine,
   weights and settings. Under greedy decoding the answer should be "no", token for token.
2. **Is the whole recipe good?** Public benchmarks on the served model (the UD-IQ1_M quant, gufo and this
   patch together). Because the patch doesn't change greedy output, these scores belong to the quant and gufo;
   the patch only makes them faster.

All runs: v0.43.0-ds41.2 release binary, the test machine of [PERFORMANCE.md](PERFORMANCE.md), started with
`./ds41 start` (79 GiB expert cache, DSpark and vision on), greedy (temperature 0), 2026-12-20. Scripts and
commands to reproduce them: [evals/](../evals/README.md).

## 1. Same output as stock gufo

| check | prompts | result |
|---|---:|---|
| coding-agent replay (54.7K-token context, 35 turns) | 36 | 36 of 36 identical, token for token |
| HumanEval+ answers | 164 | 164 of 164 identical |
| needle in a haystack at 32K, 128K and 240K tokens | 9 | 9 of 9 answers identical (see note) |
| tool-calling scenarios (multi-turn, with tool results) | 69 | 69 of 69 transcripts identical, same score |
| top-5 log-probabilities of every generated token, prompts of 0.3K-64K tokens | 4 | 436 of 436 tokens identical, top-5 log-probabilities identical (largest difference 0) |

The stock side ran in a container with gufo 0.43.0's official binary and the same `./ds41` flags
(`DS41_LEVERS=off`). The expert repack, the multi-row indexer and the ss2 kernel compute bit-identical results
by design; the scheduling levers (wide passes, steal cap) change what is cached and when, not the arithmetic.

Note: the 128K and 240K needle prompts were up to 4 tokens apart between the two runs: the haystack text
included Python object addresses, which change per process. `evals/niah.py` strips them now. The log-probability
check ran with the fixed prompts and matched exactly up to 64K.

What is not covered: sampling at temperature > 0. There, every token is still drawn from the model's own
distribution, but the sampled draft cut changes which drafts get checked, so a given seed can produce a
different sample. `DS41_SAMPLED_CUT=0` restores gufo's behaviour.

## 2. Quality of the served model

Thinking off (`reasoning_effort: "none"`), one sample per prompt, no retries. Thinking on would score higher on
most of these; it was left off to keep the runs to a few hours.

| benchmark | what it measures | items | score |
|---|---|---:|---|
| HumanEval+ ([EvalPlus](https://github.com/evalplus/evalplus)) | writing a correct Python function from a docstring | 164 | 95.7 % base tests, 89.6 % with the extra tests |
| IFEval | following verifiable format instructions ("no commas", "3 bullet points") | 541 | 88.0 % of prompts, 91.8 % of instructions |
| [IFBench](https://github.com/allenai/IFBench) | following new, out-of-distribution instructions | 300 | 42.0 % of prompts strict, 44.0 % loose (45.1 % / 47.7 % of instructions) |
| tool calling ([tool-eval-bench](https://github.com/SeraphimSerapis/tool-eval-bench)) | picking tools, filling arguments, chaining calls, refusing when it should | 69 | 86 / 100 (118 of 138 points) |
| GSM8K | grade-school math, 8-shot | 200 of 1,319 (tool-eval-bench's fixed sample, seed 42) | 97.5 % (195 of 200) |

There is no full-precision reference here: the full model is ~5× larger than this machine's memory. Unsloth
publishes how far UD-IQ1_M is from the full-precision model (KL divergence and top-1 agreement) on its
[model card](https://huggingface.co/unsloth/DeepSeek-V4.1-Flash-1214-GGUF). The choice of UD-IQ1_M over the
other quants is in [QUANTIZATION.md](QUANTIZATION.md).

## 3. Long context

A fact hidden at 10 %, 50 % and 90 % depth of a long real text (Python standard-library documentation), then
asked for at the end:

| context | 10 % | 50 % | 90 % | time per question |
|---|:-:|:-:|:-:|---:|
| 32K | ✓ | ✓ | ✓ | 18-30 s |
| 128K | ✓ | ✓ | ✓ | 58-108 s |
| 240K | ✓ | ✗ ¹ | ✓ | 115-199 s |

¹ Gave the right number but left out the word that goes with it. Stock gufo gave the same answer.
Times include reading the whole prompt from scratch (no cache).

The served context is 256K tokens. The model's native 1M is not tested.

## 4. The one approximation: gufo's prompt shortcut

For prompts, gufo runs layers 20-39 only over the last 140 positions (see
[HOW-IT-WORKS.md](HOW-IT-WORKS.md#what-gufo-does-used-as-is)). This is gufo's default, unchanged here, and it is
part of every score above. Its cost was not measured separately on UD-IQ1_M: the server has no switch to turn
it off, and gufo's probe tool that measures it was not built for this release.

## 5. Functional checks

- `./ds41 smoke`: model list, a short answer, a tool call, an image (two colours, left and right), and a code
  answer whose tests pass. 5/5 on the release image.

## Install path tested

On the test machine, as a new user would run it:

- **v0.43.0-ds41.1:** `./ds41 doctor` (all PASS), `./ds41 build` from a fresh gufo clone, `./ds41 download`
  (all 7 pinned sha256 values verified), `./ds41 image`, `./ds41 start`, `./ds41 smoke` 5/5 and
  `./ds41 bench`. Then a fresh clone of this repository: `./ds41 image` downloaded the release binary (the
  real asset, served locally while the repository was private) and verified its sha256, and the server ran
  as uid 4242 (not the host user) with `./ds41 smoke` 5/5.
- **v0.43.0-ds41.2:** `./ds41 build` over a tree patched by ds41.1, `./ds41 image`, `./ds41 start` (ready in
  35 s, 79 GiB auto expert cache), `./ds41 smoke` 5/5, and `./ds41 bench` above.

## Not validated

- Other Strix Halo machines, other SSDs, Podman.
- Quality at temperature > 0, with thinking on, or with parallel requests (the recipe serves one at a time).
- Contexts above 256K.
- `./ds41 build` with an empty toolchain volume (the ~19 GB first download), and downloading the release
  binary from the public GitHub URL (the repository was private during the tests; the same file was served
  locally and its sha256 checked).
