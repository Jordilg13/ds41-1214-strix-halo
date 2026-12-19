# ds41-strix-halo

Run **DeepSeek-V4.1-Flash-1214** on a single 128 GB AMD Strix Halo (Ryzen AI Max+ 395, Radeon 8060S),
with vision, tool calls and 256K context, at **~33 tokens/s** on a coding-agent workload.

It is a recipe, not a new engine: [gufo](https://github.com/gufo-org/gufo) 0.43.0 plus a lossless patch
that speeds up how routed experts are streamed from the SSD, cached and computed, Unsloth's UD-IQ1_M
weights, and Lucebox's DSpark draft model. One script checks your box, downloads everything at pinned
versions, builds the container image and runs an OpenAI-compatible server.

| same box, same weights, back-to-back | stock gufo 0.43.0 | **this recipe** |
|---|---:|---:|
| decode, coding-agent replay (DSpark) | 30.6 tok/s | **33.1 tok/s** (+8 %) |
| fresh 54.7K-token prompt | 448 tok/s | **877 tok/s** (×1.96) |
| gufo bench tg128 @ 8K, plain decode | 20.6 tok/s | 20.9 tok/s (+1 %) |
| output | — | identical, 36/36 responses |

The patch speeds up real use (many drafted tokens checked per pass, cache misses on varied text, long
prompts), not gufo's short repeated-text bench; see [RESULTS](docs/RESULTS.md) for why.

Details and caveats: [docs/RESULTS.md](docs/RESULTS.md). How it works: [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md).

## Requirements

- Strix Halo (gfx1151) with **128 GB** RAM, BIOS iGPU memory (UMA) set to **512 MB**
- Kernel parameters `amdgpu.gttsize=121539 ttm.pages_limit=31113984`, Linux ≥ 6.18.4
- **~260 GB free on an NVMe SSD** (experts are read from it while generating; faster SSD = faster decode)
- Docker, curl, python3. No ROCm on the host: the container brings it.
- Best on a headless box or with little else running: the server wants ~110 GiB of the 122.7 GiB Linux sees.

[docs/HOST-SETUP.md](docs/HOST-SETUP.md) explains each item. `./ds41 doctor` checks them all.

## Quick start

```sh
git clone https://github.com/CHANGE-ME/ds41-strix-halo
cd ds41-strix-halo
./ds41 doctor      # every line should say PASS
./ds41 install     # ~256 GB download (resumable, sha256-checked) + runtime image + config
./ds41 start       # first load 1-3 min
./ds41 smoke       # text, tool call, image, code
```

Then point any OpenAI client at `http://127.0.0.1:8000/v1`, model `deepseek-v4.1-flash`:

```sh
curl -s http://127.0.0.1:8000/v1/chat/completions -H 'Content-Type: application/json' -d '{
  "model": "deepseek-v4.1-flash",
  "messages": [{"role": "user", "content": "Explain mixture-of-experts in two sentences."}],
  "reasoning_effort": "low"
}'
```

- Thinking is on by default; `"reasoning_effort": "none" | "low" | "medium" | "high" | "max"` sets its budget.
- Images: send base64 PNG data URLs in `image_url` content parts.
- Tools: OpenAI `tools` / `tool_calls`.
- One request runs at a time; others queue.

## Commands

| command | what it does |
|---|---|
| `./ds41 doctor` | checks GPU, RAM, BIOS carve-out, GTT, CMA, container engine, disk, SSD, expert-cache size |
| `./ds41 install [--force]` | doctor + `download` + `image` + writes `~/.config/ds41/ds41.conf` |
| `./ds41 download` | fetches the pinned weights (resumes; `HF_TOKEN` and `HF_ENDPOINT` are honoured) |
| `./ds41 image` | gets the patched binary (GitHub release, or `build` from source) and builds the image |
| `./ds41 build` | compiles the patched gufo from source in a `nixos/nix` container (no GPU needed) |
| `./ds41 start` / `stop` / `status` / `logs -f` | run the server in the background (restarts with Docker) |
| `./ds41 serve` | run in the foreground |
| `./ds41 smoke` | quick API test |
| `./ds41 bench` | gufo's own pp2048/tg128 benchmark (stop the server first) |
| `./ds41 config` | effective settings, including the expert-cache size it will use |

## Configuration

`~/.config/ds41/ds41.conf` (created by `install`, every line optional):

| setting | default | notes |
|---|---|---|
| `DS41_MODELS_DIR` | `~/.local/share/ds41/models` | put it on your fastest NVMe |
| `DS41_HOST` / `DS41_PORT` | `127.0.0.1` / `8000` | the API has no auth: firewall it before using `0.0.0.0` |
| `DS41_EXPERT_CACHE_GIB` | `auto` | MemAvailable at start − ~23 GiB − `DS41_RAM_FLOOR_GIB`, max 92 |
| `DS41_RAM_FLOOR_GIB` | `8` | RAM left for the OS at the worst moment; raise it on a desktop |
| `DS41_DSPARK` | `1` | speculative decoding, lossless; `0` frees ~4.7 GiB for the cache |
| `DS41_VISION` | `1` | image input; `0` frees ~1 GiB |
| `DS41_LEVERS` | `on` | `off` = same binary, stock gufo 0.43.0 behaviour, for your own A/B |
| `DS41_PROMPT_DISK_GIB` | `16` | prompt (KV) cache on disk, survives restarts |
| `DS41_SAMPLED_CUT` | `1` | `0` = seed-reproducible sampling (gufo's fixed draft cut), ~4 % slower at T>0 |
| `DS41_EXTRA_ENV` / `DS41_EXTRA_ARGS` | empty | extra server environment / `gufo serve llm` flags |

To reproduce stock gufo on your box: `DS41_LEVERS=off ./ds41 start`. One lever has a side effect: with the
timing-aware draft cut, a seeded sampled request may not repeat bit for bit across runs (samples still follow
the model's distribution). `DS41_SAMPLED_CUT=0` restores gufo's fixed cut
([HOW-IT-WORKS](docs/HOW-IT-WORKS.md#the-levers)).

## Troubleshooting

- **`doctor` says GTT is small / carve-out is large:** fix the kernel parameters or the BIOS setting
  ([HOST-SETUP](docs/HOST-SETUP.md)). With a 96 GB carve-out the cache is a few GiB and decode drops to ~3 tok/s.
- **Slow decode:** `./ds41 status` prints the last expert-cache line. Many MiB read per token means a small
  cache (close other programs, or `DS41_DSPARK=0`) or a slow/hot SSD.
- **The server exits while loading:** `./ds41 logs`. Out of memory: lower `DS41_EXPERT_CACHE_GIB`.
- **Never run a second big GPU job next to the server**: running a Strix Halo out of memory with GPU
  buffers mapped can freeze it.

## Building and publishing (maintainers)

The prebuilt binary is a GitHub release asset of this repository. To publish your own:

1. Set `DS41_GITHUB_REPO` in [lib/defaults.sh](lib/defaults.sh) to `<you>/<repo>`; replace `CHANGE-ME` in this README.
2. `./ds41 build` (first run downloads the ~19 GB toolchain into a Docker volume; ~10 min to compile).
3. `./ds41 release` pins the binary's sha256 in `lib/defaults.sh` and prints the `gh release create` command.
4. Commit, push, run the printed command.

Until a release exists, `./ds41 install` builds from source automatically.

## Credits and license

MIT ([LICENSE](LICENSE)). Built on gufo (MIT, gufo contributors), Unsloth's GGUF quantization and vision
projector, Lucebox's DSpark draft model and DeepSeek's weights (all MIT); see [NOTICE.md](NOTICE.md). Not
affiliated with any of them, nor with AMD.
