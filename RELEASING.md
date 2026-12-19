# Releasing (maintainers)

The prebuilt patched gufo binary is a GitHub release asset of this repository. `./ds41 image` downloads it,
checks its sha256 against `lib/defaults.sh`, and falls back to building from source when there is none.

1. In [lib/defaults.sh](lib/defaults.sh), set `DS41_GITHUB_REPO` to `<owner>/<repo>`.
2. `./ds41 build`, then test the binary on a Strix Halo: `./ds41 image && ./ds41 start && ./ds41 smoke`.
3. `./ds41 release`: copies `dist/gufo` to `dist/gufo-<version>-gfx1151`, writes its `.sha256`, packs gufo's
   license and third-party notices (`notices/`) into `dist/gufo-0.43.0-notices.tar.gz`, pins the hash in
   `lib/defaults.sh` and prints the `gh release create` command. The notices must travel with the binary (MIT).
4. Commit `lib/defaults.sh`, push, and run the printed command.

When gufo, the weights or the patch change, bump `DS41_VERSION` in `lib/defaults.sh`, refresh `notices/` from the
new gufo tag, and add a `CHANGELOG.md` entry saying what users must re-download.

Push only `main` and release tags (`git push origin main`, `git push origin <tag>`). Never `git push --mirror` or
`--all`: local tools can keep private refs in a clone (for example editor checkpoints) that must not be published.
