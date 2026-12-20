#!/usr/bin/env bash
# Build the patched gufo from source:
#   clone gufo v0.43.0 -> apply the patches in patches/gufo-0.43.0/series -> compile for gfx1151 in a nixos/nix
#   container.
# The toolchain (~19 GB, ROCm 10.1 from gufo's binary cache) is kept in a docker volume, so rebuilds are quick.
# No GPU is needed to compile. Output: dist/gufo (runs inside the official gufo-runtime:0.43.0 image).
#   DS41_NIX_VOLUME  docker volume for /nix        [ds41-nix]
#   DS41_BUILD_DIR   where the source is cloned     [<repo>/.build]
#   DS41_BUILD_JOBS  parallel compile jobs          [half the CPUs]
#   DS41_BUILD_MEM   container memory limit         [16g]
#   DS41_SKIP_PATCHES  patches to leave out, by name (e.g. "steal-cap sampled-draft-cut"); the binary is then
#                    versioned <version>-custom, and ./ds41 image uses it instead of the release download
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
source "$ROOT/lib/defaults.sh"
ENGINE="${DS41_ENGINE:-$(command -v docker >/dev/null && echo docker || echo podman)}"
WORK="${DS41_BUILD_DIR:-$ROOT/.build}"
VOL="${DS41_NIX_VOLUME:-ds41-nix}"
JOBS="${DS41_BUILD_JOBS:-$(( $(nproc) / 2 ))}"
MEM="${DS41_BUILD_MEM:-16g}"
PDIR="$ROOT/patches/gufo-0.43.0"
SKIP="${DS41_SKIP_PATCHES:-}"
SRC="$WORK/gufo"
command -v git >/dev/null || { echo "git is required" >&2; exit 1; }

mkdir -p "$WORK" "$ROOT/dist"
if [ ! -d "$SRC/.git" ]; then
  echo "==> cloning gufo $GUFO_TAG"
  git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$GUFO_TAG" "$GUFO_GIT" "$SRC"
fi
got=$(git -C "$SRC" rev-parse HEAD)
[ "$got" = "$GUFO_COMMIT" ] || { echo "gufo checkout is $got, expected $GUFO_COMMIT ($GUFO_TAG)" >&2; exit 1; }

# The patches to apply, in series order, minus DS41_SKIP_PATCHES (0001-common is required by the others).
PATCHES=()
while read -r p; do
  case "$p" in ''|'#'*) continue ;; esac
  name="${p#[0-9][0-9][0-9][0-9]-}"; name="${name%.patch}"
  if [[ " $SKIP " == *" $name "* ]]; then
    [ "$name" = common ] && { echo "0001-common.patch is required by the other patches" >&2; exit 1; }
    echo "==> skipping $p"; continue
  fi
  PATCHES+=("$PDIR/$p")
done < "$PDIR/series"
for n in $SKIP; do
  grep -q -- "-$n.patch\$" "$PDIR/series" || { echo "DS41_SKIP_PATCHES: no patch named $n (see $PDIR/series)" >&2; exit 1; }
done
VER="$DS41_VERSION"; [ -n "$SKIP" ] && VER="$DS41_VERSION-custom"

# Re-apply only when the wanted set differs from what the tree has, so an unchanged tree rebuilds incrementally.
want=$(cat "${PATCHES[@]}" | sha256sum | cut -d" " -f1)
mark="$(git -C "$SRC" rev-parse --absolute-git-dir)/ds41-patches"
if [ "$(cat "$mark" 2>/dev/null)" = "$want" ] && [ -n "$(git -C "$SRC" status --porcelain)" ]; then
  echo "==> patches already applied"
else
  # Start from the pinned commit, so a different patch set also applies over a tree patched before.
  git -C "$SRC" reset --quiet --hard "$GUFO_COMMIT"
  for p in "${PATCHES[@]}"; do echo "==> applying $(basename "$p")"; git -C "$SRC" apply "$p"; done
  printf '%s\n' "$want" > "$mark"
fi

echo "==> compiling in nixos/nix (volume $VOL, $JOBS jobs, memory $MEM); the first run downloads the toolchain"
"$ENGINE" run --rm --memory "$MEM" -v "$VOL:/nix" -v "$SRC:/src" -w /src \
  -e JOBS="$JOBS" -e VER="$VER" -e HUID="$(id -u)" -e HGID="$(id -g)" docker.io/nixos/nix:latest sh -c '
  set -e
  printf "[safe]\n\tdirectory = *\n" > /root/.gitconfig
  nix --extra-experimental-features "nix-command flakes" --accept-flake-config develop .#release -c bash -c "
    set -e
    if [ ! -f build/ds41/build.ninja ]; then
      cmake -S . -B build/ds41 -G Ninja \$(echo \$cmakeFlags | tr \" \" \"\\n\" | grep -v -E \"SDK_INSTALL|HIP_ARCH|RELEASE_VERSION\") \
        -DGUFO_RELEASE_VERSION=\$VER -DCMAKE_HIP_ARCHITECTURES=gfx1151 -DCMAKE_HIP_STANDARD_LIBRARIES=\"-lstdc++ -lm\"
    else
      cmake -B build/ds41 -DGUFO_RELEASE_VERSION=\$VER >/dev/null   # an existing tree keeps the version it was configured with
    fi
    nice -n 10 ninja -C build/ds41 -j\$JOBS gufo
  "
  chown -R "$HUID:$HGID" /src
'
install -m 755 "$SRC/build/ds41/gufo" "$ROOT/dist/gufo"
printf '%s\n' "$VER" > "$ROOT/dist/gufo.version"
printf '%s\n' "${PATCHES[@]##*/}" > "$ROOT/dist/gufo.patches"
echo "==> dist/gufo  sha256 $(sha256sum "$ROOT/dist/gufo" | cut -d" " -f1)"
