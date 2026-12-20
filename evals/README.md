# Validation scripts

How the checks in [docs/CORRECTNESS.md](../docs/CORRECTNESS.md) were run. Every script talks to a running
server (`./ds41 start`, default `http://127.0.0.1:8000`, model `deepseek-v4.1-flash`) and is greedy with
thinking off. The server answers one request at a time, so run one script at a time.

| check | how | time on the test machine |
|---|---|---:|
| needle in a haystack, 32K / 128K / 240K | `python3 evals/niah.py out/niah.jsonl` | ~15 min |
| log-probabilities, two builds | `python3 evals/logprobs.py out/A.jsonl` on each build, then `python3 evals/logprobs_cmp.py out/A.jsonl out/B.jsonl` | ~5 min per build |
| HumanEval+ | see below | ~40 min |
| IFEval, tool calling, GSM8K | [tool-eval-bench](https://github.com/SeraphimSerapis/tool-eval-bench), see below | ~17 min tools, ~3 h IFEval, ~14 min GSM8K |
| IFBench | `python3 evals/gen_chat.py IFBench_test.jsonl out/ifbench.jsonl`, then IFBench's `run_eval` | ~1 h 45 min |

To compare against stock gufo, run the same script against a stock gufo 0.43.0 server started with the same
flags (`./ds41` with `DS41_LEVERS=off` and an image whose `/opt/ds41/bin/gufo` is gufo's own launcher), then
diff the outputs.

## HumanEval+

```sh
python3 -m venv .venv && .venv/bin/pip install evalplus
.venv/bin/python evals/humaneval_gen.py deepseek-v4.1-flash out/humaneval.jsonl
# The evaluation executes model-written code: run it in a throwaway container without network.
docker run --rm --network none -v "$PWD/out:/w" -w /w python:3.12-slim sh -c \
  "pip install -q evalplus && python -m evalplus.evaluate --dataset humaneval --samples humaneval.jsonl"
```

(`pip install` inside `--network none` needs a pre-built image or a wheel cache; any sandbox that keeps the
code away from your files works.)

## tool-eval-bench: tool calling, IFEval, GSM8K

```sh
A=(--base-url http://127.0.0.1:8000 --model deepseek-v4.1-flash --backend vllm --no-probe-engine --no-warmup
   --timeout 1800 --seed 42 --backend-kwargs '{"reasoning_effort": "none", "top_k": 1}')
tool-eval-bench "${A[@]}"                  # 69 tool-calling scenarios
tool-eval-bench "${A[@]}" --ifeval-only    # IFEval, 541 prompts
tool-eval-bench "${A[@]}" --gsm8k-only     # GSM8K, the tool's default 200 problems, 8-shot
```

## IFBench

```sh
git clone https://github.com/allenai/IFBench && pip install -r IFBench/requirements.txt
python3 evals/gen_chat.py IFBench/data/IFBench_test.jsonl out/ifbench.jsonl --max-tokens 4096
cd IFBench && python3 -m run_eval --input_data=data/IFBench_test.jsonl \
  --input_response_data=../out/ifbench.jsonl --output_dir=../out/ifbench-eval
```
