# Third-party components

This repository contains scripts, documentation and a patch. It does not redistribute weights or
container images; `./ds41` downloads them from their publishers at pinned versions.

| Component | Where it comes from | License |
|---|---|---|
| gufo inference engine (the patch in `patches/` modifies it; the release binary is built from it) | https://github.com/gufo-org/gufo, tag v0.43.0 | MIT, Copyright (c) 2026 gufo contributors |
| gufo runtime container image (ROCm 10.1 user space, nix store) | `ghcr.io/gufo-org/toolboxes/gufo-runtime:0.43.0` | gufo toolboxes MIT; bundled ROCm and other packages under their own licenses |
| DeepSeek-V4.1-Flash-1214 | https://huggingface.co/deepseek-ai | MIT |
| UD-IQ1_M GGUF quantization + vision projector (mmproj) | https://huggingface.co/unsloth/DeepSeek-V4.1-Flash-1214-GGUF | MIT |
| DSpark draft model (Q2K-Q4K) | https://huggingface.co/Lucebox/DeepSeek-V4.1-Flash-1214-ROCMFP-GGUF | MIT |

The patch in `patches/gufo-0.43.0-ds41.patch` is a modification of gufo and is distributed under gufo's MIT
license. The prebuilt binary is gufo 0.43.0 plus that patch: gufo's `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md`
and `licenses/` are copied unchanged in `notices/gufo-0.43.0/` and attached to each release as
`gufo-0.43.0-notices.tar.gz`. The binary loads FFmpeg (GPL) only on demand from the gufo runtime image for video
features this recipe does not use; it does not link it. Binaries built from it must keep gufo's copyright notice (it is in the gufo source tree and in
the runtime image). This project is not affiliated with gufo, DeepSeek, Unsloth, Lucebox or AMD.
