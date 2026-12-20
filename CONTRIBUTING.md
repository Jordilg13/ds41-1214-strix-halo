# Contributing

Thanks for helping. The most useful contribution right now is **running it on another machine** and
reporting what you get.

## Reporting numbers or problems

Use the issue templates: [numbers](https://github.com/Jordilg13/ds41-1214-strix-halo/issues/new?template=numbers.yml)
for "it works on my box", [problem](https://github.com/Jordilg13/ds41-1214-strix-halo/issues/new?template=problem.yml)
for anything that fails. Include the output of `./ds41 doctor` and `./ds41 config`, your SSD model, and for
speed reports the output of `./ds41 bench`.

Problems in gufo itself (crashes that also happen with `DS41_LEVERS=off`) belong upstream in
[gufo's issues](https://github.com/gufo-org/gufo/issues).

## Changing the scripts or docs

- `./ds41` and `scripts/*.sh` must pass `shellcheck -S warning`; CI also checks the docs' links, the pinned
  manifest and that the patch applies to the pinned gufo (`.github/workflows/checks.yml`).
- Keep the docs factual: every number says what was measured, on which machine and build.

## Changing the patch

1. `./ds41 build` once, so `.build/gufo` holds gufo v0.43.0 with the patch applied.
2. Edit the sources in `.build/gufo`, rebuild with `./ds41 build`.
3. Regenerate the patch: `git -C .build/gufo diff > patches/gufo-0.43.0-ds41.patch`.
4. New behaviour goes behind a `DS41_*` switch, and `DS41_LEVERS=off` must still give stock gufo behaviour.

A change that claims a speed-up needs a **back-to-back A/B** on one machine (speeds on Strix Halo drift by up
to a third between sessions), and a claim of "lossless" needs greedy outputs identical to stock gufo.
[docs/PERFORMANCE.md](docs/PERFORMANCE.md) and [docs/CORRECTNESS.md](docs/CORRECTNESS.md) describe how the
published numbers were measured. [docs/PATCH.md](docs/PATCH.md) maps each lever to the files it touches.

## Pull requests

Small, focused pull requests are easiest to review. Say what you changed, how you tested it, and on which
machine. By contributing you agree that your contribution is licensed under the MIT license of this
repository.

Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).
