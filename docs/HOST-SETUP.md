# Host setup

`./ds41 doctor` checks every item below and prints what to change.

## 1. Hardware

- **AMD Ryzen AI Max+ 395 class APU (Strix Halo, Radeon 8060S, gfx1151) with 128 GB of RAM.** Smaller
  memory configurations cannot hold the dense weights plus a useful expert cache.
- **An NVMe SSD with ~260 GB free.** Decoding reads missed experts from it, so its random-read speed
  matters. Measured on the test machine: a PCIe 4.0 QLC drive (YMTC PC41Q) gives ~32 tok/s decode and ~900
  tok/s prefill, a PCIe 4.0 TLC drive (WD_BLACK SN7100) ~36 and ~1,190. Slower drives give less; see
  [PERFORMANCE.md](PERFORMANCE.md#same-recipe-two-ssds). With two drives, put the weights on the faster one
  (`DS41_MODELS_DIR`).
- **Ideally headless,** or with little else running (see [Memory](#memory)).

## 2. BIOS

Set the **UMA frame buffer / iGPU memory to the minimum (512 MB)**. The model runs from GTT, system RAM
the GPU maps on demand. A large fixed carve-out (e.g. 96 GB) takes that memory away from Linux and leaves
an expert cache of a few GiB, and decode becomes very slow.

## 3. Kernel parameters

Let the GPU map ~119 GiB of system RAM, then reboot. On Ubuntu/Debian:

```sh
sudo sed -i 's/^GRUB_CMDLINE_LINUX_DEFAULT="/&amdgpu.gttsize=121539 ttm.pages_limit=31113984 /' /etc/default/grub
sudo update-grub && sudo reboot
cat /sys/class/drm/card*/device/mem_info_gtt_total   # ≈ 127000000000 afterwards
```

Linux 6.18.4 or newer is recommended (the test machine runs 7.0). If `grep CmaTotal /proc/meminfo` shows
several GiB, a kernel feature (e.g. kexec handover, "KHO") has reserved memory the GPU cannot use;
`kho=off` or a smaller `cma=` returns it.

## 4. Software

- **Docker** (tested) or Podman (untested), with your user in the `docker` group.
- `curl`, `sha256sum`, `python3` (for `./ds41 smoke`), `git` (only for `./ds41 build`).
- **No ROCm on the host:** the container brings ROCm 10.1. The host only needs the in-kernel `amdgpu`
  driver (`/dev/kfd`, `/dev/dri/renderD*`).

## 5. Install

```sh
./ds41 doctor     # PASS/WARN/FAIL for every item above, plus port, disk, SSD and cache size
./ds41 install    # downloads ~256 GB (resumable, sha256-checked), builds the image, writes the config
./ds41 start      # first start 2-3 min, later ones ~35 s
./ds41 smoke      # 5 checks: model list, text, tool call, image, code
```

On the test machine: ~40 min to download at ~110 MB/s, ~3 min to verify the checksums, ~2.5 min for the first start.

## Memory

At its worst moment the server leaves about `DS41_RAM_FLOOR_GIB` free: 12 GiB by default, enough for a
light desktop. On a headless box 8 is fine and gives the expert cache 4 GiB more (~+5 % decode). The cache
is sized from `MemAvailable` at start, so close browsers, IDEs and other models before `./ds41 start`, or
raise the floor. Running out of memory with GPU buffers mapped can freeze a Strix Halo hard: do not run a
second large GPU job next to the server.
