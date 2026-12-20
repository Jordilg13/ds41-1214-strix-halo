# Releasing (maintainers)

The prebuilt patched gufo binary is a GitHub release asset of this repository. `./ds41 image` downloads it,
checks its sha256 against `lib/defaults.sh`, and falls back to building from source when there is none.

## Checklist

1. Bump `DS41_VERSION` in [lib/defaults.sh](lib/defaults.sh) (and `GUFO_*` when gufo changes; refresh
   `notices/` from the new gufo tag).
2. `./ds41 build`, then on a Strix Halo: `./ds41 image && ./ds41 start && ./ds41 smoke`.
3. Re-run the back-to-back A/B and the checks of [docs/CORRECTNESS.md](docs/CORRECTNESS.md) against stock
   gufo (scripts in [evals/](evals/README.md)); update the numbers in the README and `docs/`.
4. `./ds41 release`: copies `dist/gufo` to `dist/gufo-<version>-gfx1151`, writes its `.sha256`, packs gufo's
   license and third-party notices into `dist/gufo-0.43.0-notices.tar.gz`, pins the hash in `lib/defaults.sh`
   and prints the `gh release create` command. The notices must travel with the binary (MIT).
5. Add a [CHANGELOG](CHANGELOG.md) entry that says what users must re-download.
6. Commit, wait for the `checks` workflow, push the tag, and run the printed release command.

Push only `main` and release tags (`git push origin main`, `git push origin <tag>`). Never `git push --mirror` or
`--all`: local tools can keep private refs in a clone (for example editor checkpoints) that must not be published.
