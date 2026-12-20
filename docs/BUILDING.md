# Building from source

`./ds41 image` downloads the prebuilt patched binary from this repository's GitHub release and checks its
sha256. When there is no release asset, or the download fails, it builds from source instead. You can also
build on purpose:

```sh
./ds41 build    # no GPU needed
./ds41 image    # wraps dist/gufo into the runtime image
```

What `./ds41 build` does:

1. Clones gufo v0.43.0 into `.build/gufo` and checks the commit (`b4ffa66`).
2. Applies the patches in `patches/gufo-0.43.0/series`, minus any named in `DS41_SKIP_PATCHES`
   ([PATCH.md](PATCH.md#turning-levers-on-and-off)). A tree patched differently before is reset to the pinned
   commit first.
3. Compiles a gfx1151 binary in a `nixos/nix` container. The first run downloads gufo's ~19 GB toolchain
   into the Docker volume `ds41-nix`; after that a build takes ~6-10 minutes.
4. Writes `dist/gufo`, `dist/gufo.version` and `dist/gufo.patches` (the patches it contains).

`./ds41 image` then wraps the binary into the official `gufo-runtime:0.43.0` image, pinned by digest,
through gufo's own launcher, so it loads the same patched ROCm runtime as stock gufo.

Build settings: `DS41_BUILD_JOBS` (default: half the cores), `DS41_BUILD_MEM` (default `16g`),
`DS41_BUILD_DIR`, `DS41_NIX_VOLUME`, `DS41_SKIP_PATCHES`.

Maintainers publishing a release: see [RELEASING.md](../RELEASING.md).
