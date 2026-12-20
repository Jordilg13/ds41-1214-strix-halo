#!/usr/bin/env bash
# Maintainer: publish the patched binary as a GitHub release asset of this repo.
#   1. set DS41_GITHUB_REPO in lib/defaults.sh to "<you>/<repo>"
#   2. ./ds41 build            (or keep a dist/gufo you built and tested)
#   3. ./ds41 release          (pins the sha256 in lib/defaults.sh and prints the gh command)
set -euo pipefail
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
source "$ROOT/lib/defaults.sh"
case "$DS41_GITHUB_REPO" in CHANGE-ME/*) echo "set DS41_GITHUB_REPO in lib/defaults.sh first" >&2; exit 1 ;; esac
[ -f "$ROOT/dist/gufo" ] || { echo "dist/gufo missing: run ./ds41 build" >&2; exit 1; }
cp "$ROOT/dist/gufo" "$ROOT/dist/$DS41_BINARY_NAME"
sha=$(sha256sum "$ROOT/dist/$DS41_BINARY_NAME" | cut -d' ' -f1)
tar -C "$ROOT/notices" -czf "$ROOT/dist/gufo-0.43.0-notices.tar.gz" gufo-0.43.0
echo "$sha  $DS41_BINARY_NAME" > "$ROOT/dist/$DS41_BINARY_NAME.sha256"
sed -i -E "s#^DS41_BINARY_SHA256=.*#DS41_BINARY_SHA256=\"\${DS41_BINARY_SHA256:-$sha}\"#" "$ROOT/lib/defaults.sh"
echo "pinned sha256 $sha in lib/defaults.sh"
echo
echo "Commit lib/defaults.sh, push, then publish the release:"
echo "  gh release create v$DS41_VERSION --repo $DS41_GITHUB_REPO --title \"v$DS41_VERSION\" \\"
echo "     --notes \"gufo $GUFO_TAG + the patches in patches/gufo-0.43.0/, gfx1151\" \\"
echo "     dist/$DS41_BINARY_NAME dist/$DS41_BINARY_NAME.sha256 dist/gufo-0.43.0-notices.tar.gz"
