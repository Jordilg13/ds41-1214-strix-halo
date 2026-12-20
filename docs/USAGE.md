# Usage

## The API

The server speaks the OpenAI API at `http://127.0.0.1:8000/v1`, model `deepseek-v4.1-flash`.

- **Thinking** is on by default. `"reasoning_effort": "none" | "low" | "medium" | "high" | "max"` sets its
  budget. Agent harnesses that ask for `max` think a lot, and most of a session's time goes into writing
  tokens.
- **Images:** base64 PNG data URLs in `image_url` content parts.
- **Tools:** OpenAI `tools` / `tool_calls`.
- **Context:** 256K tokens per request. The model's native limit is 1M; raising `DS41_CONTEXT` is untested.
- **Concurrency:** one request at a time; others queue.
- **Prompt cache:** a conversation that resends its history only processes the new tokens. Snapshots
  persist on disk (16 GiB) across restarts.

## Commands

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
| `DS41_RAM_FLOOR_GIB` | `12` | RAM left for the OS at the worst moment. `8` on a headless box gives the cache 4 GiB more (~+5 % decode); raise it on a busy desktop |
| `DS41_DSPARK` | `1` | `0` frees 4.7 GiB for the cache but decodes ~25 % slower on agent text |
| `DS41_VISION` | `1` | `0` frees ~1 GiB |
| `DS41_LEVERS` | `on` | `off` = every lever off: stock gufo 0.43.0 behaviour with the same binary, for your own A/B |
| `DS41_WIDE_PASSES` | `1` | lever: long prompts in 8,192-token passes; `0` halves prefill on long prompts |
| `DS41_EXPERT_REPACK` / `DS41_MR_INDEXER` / `DS41_GEMV_SS2` | `1` | the three bit-identical levers |
| `DS41_STEAL_CAP_GIB` | `3` | lever: steal cap in GiB; `0` = off |
| `DS41_SAMPLED_CUT` | `1` | lever: `0` = seed-reproducible sampling, ~4 % slower at T > 0 |
| `DS41_CONTEXT` | `262144` | tokens per request |
| `DS41_PROMPT_RAM_GIB` / `DS41_PROMPT_DISK_GIB` | `1` / `16` | prompt-cache budgets |
| `DS41_EXTRA_ENV` / `DS41_EXTRA_ARGS` | empty | extra server environment / `gufo serve llm` flags |

`./ds41 levers` shows every lever, its switch and whether it is on. Restart after a change
(`./ds41 stop && ./ds41 start`). What each lever does: [HOW-IT-WORKS.md](HOW-IT-WORKS.md#what-this-patch-adds);
leaving one out of the binary: [PATCH.md](PATCH.md#turning-levers-on-and-off).

## Troubleshooting

| symptom | cause and fix |
|---|---|
| `doctor`: GTT small or carve-out large | kernel parameters or BIOS, see [HOST-SETUP.md](HOST-SETUP.md); with a large carve-out the expert cache shrinks to a few GiB and decode becomes very slow |
| `doctor`: port in use | another server owns 8000: set `DS41_PORT` |
| slow decode | `./ds41 status` prints the last expert-cache line. Many MiB read per token means a small cache (close other programs, or `DS41_DSPARK=0`) or a slow or hot SSD |
| exits while loading | `./ds41 logs`; out of memory → lower `DS41_EXPERT_CACHE_GIB` or raise `DS41_RAM_FLOOR_GIB` |
| the whole machine freezes | a Strix Halo that runs out of memory with GPU buffers mapped can hang hard. Do not run a second large GPU job (another model, a game, a Vulkan browser tab) next to the server |
| `./ds41 image` keeps an old binary | it reuses `dist/gufo` only when `dist/gufo.version` matches this release; delete `dist/` to force a fresh download |
