# Pinned versions. Everything a user downloads is pinned here or in lib/manifest.tsv.
# shellcheck shell=bash
DS41_VERSION="0.43.0-ds41.2"

# Where the prebuilt patched binary is published (GitHub release of THIS repo).
# Maintainer: set this to your fork before publishing, e.g. "alice/ds41-strix-halo".
DS41_GITHUB_REPO="${DS41_GITHUB_REPO:-Jordilg13/ds41-1214-strix-halo}"
DS41_BINARY_NAME="gufo-${DS41_VERSION}-gfx1151"
DS41_BINARY_URL="${DS41_BINARY_URL:-https://github.com/${DS41_GITHUB_REPO}/releases/download/v${DS41_VERSION}/${DS41_BINARY_NAME}}"
DS41_BINARY_SHA256="${DS41_BINARY_SHA256:-9ad0b18452d88e5ed21fe33796f445816065ea7c84c12b46a1b522584e976b72}"

# Upstream engine: gufo (MIT), https://github.com/gufo-org/gufo
GUFO_GIT="https://github.com/gufo-org/gufo"
GUFO_TAG="v0.43.0"
GUFO_COMMIT="b4ffa663343bc76d565d554a91a4985e8fe005e7"
# Official runtime image (ROCm 10.1 + gufo 0.43.0), pinned by digest. The patched binary runs inside it.
GUFO_BASE_IMAGE="ghcr.io/gufo-org/toolboxes/gufo-runtime:0.43.0@sha256:c4595aabf4e4222b0daa2966e851ef05612c3bc3704e12569fb838c4ae34cf6d"

DS41_IMAGE="${DS41_IMAGE:-ds41-strix-halo:${DS41_VERSION}}"
DS41_CONTAINER="${DS41_CONTAINER:-ds41}"
