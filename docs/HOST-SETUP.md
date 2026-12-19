# Host setup

`./ds41 doctor` checks every item below and prints what to change.

## Hardware

- **AMD Ryzen AI Max+ 395 class APU (Strix Halo, Radeon 8060S, gfx1151) with 128 GB of RAM.** Smaller
  memory configurations cannot hold the dense weights plus a useful expert cache.
- **An NVMe SSD with ~260 GB free** for the weights. Decoding reads missed experts from it, so its
  random-read speed matters: a PCIe 4.0 TLC drive (e.g. Samsung 990 PRO class) is the safe choice. The
  numbers in [RESULTS.md](RESULTS.md) come from a QLC drive (YMTC PC41Q) that throttled at ~78-80 °C;
  a heatsink helps.

## BIOS

Set the **UMA frame buffer / iGPU memory to the minimum (512 MB)**. The model runs from GTT (system RAM
the GPU maps on demand); a large fixed carve-out (e.g. 96 GB) removes that memory from Linux and leaves
an expert cache of a few GiB (gufo issues #2105 and #2136: ~3 tok/s).

## Kernel command line

Let the GPU map ~119 GiB of system RAM:

```
amdgpu.gttsize=121539 ttm.pages_limit=31113984
```

On Ubuntu/Debian: add them to `GRUB_CMDLINE_LINUX_DEFAULT` in `/etc/default/grub`, run
`sudo update-grub`, reboot. Check: `cat /sys/class/drm/card*/device/mem_info_gtt_total` should print
about 127 000 000 000.

If `/proc/meminfo` shows a large `CmaTotal` (some kernels reserve CMA for kexec handover, "KHO"), GPU
buffers cannot use that memory; `kho=off` (or a smaller `cma=`) returns it.

gufo is tested on Linux 6.18.4 or newer.

## Software

- Docker (tested) or Podman (not tested by us). Your user needs access to the daemon (`docker` group).
- `curl`, `sha256sum`, `python3` (for `./ds41 smoke`), `git` (only for `./ds41 build`).
- No ROCm install on the host: the container brings ROCm 10.1. The host only needs the `amdgpu` kernel
  driver (`/dev/kfd`, `/dev/dri/renderD*`).

## Memory discipline

At its worst moment the server leaves about `DS41_RAM_FLOOR_GIB` (12 GiB by default; 8 is fine on a headless box) free. On a box with a
desktop session, a browser or another model loaded, either close them before `./ds41 start` (the expert
cache is sized from `MemAvailable` at start) or raise `DS41_RAM_FLOOR_GIB`. Running out of memory with
GPU buffers mapped can freeze a Strix Halo hard; do not run a second large GPU job next to the server.
