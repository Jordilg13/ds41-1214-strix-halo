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
  manifest and that the patches apply to the pinned gufo (`.github/workflows/checks.yml`).
- Keep the docs factual: every number says what was measured, on which machine and build.

## Changing the patch

Each lever is one patch in `patches/gufo-0.43.0/` ([docs/PATCH.md](docs/PATCH.md)). The easiest way to change
one is as a git commit:

1. `git clone https://github.com/gufo-org/gufo ~/gufo-dev`, then
   `python3 scripts/patches.py to-git ~/gufo-dev`: one commit per patch on branch `ds41-series`.
2. Change the commit you mean (`git commit --fixup <commit>` + `git rebase -i --autosquash`, or add a new
   commit for a new lever and its line in `series`).
3. `python3 scripts/patches.py from-git ~/gufo-dev` writes the patch files back;
   `python3 scripts/patches.py check ~/gufo-dev` checks every combination still applies.
4. `./ds41 build && ./ds41 image`, then test.

New behaviour goes behind a `DS41_*` switch, with a line in `./ds41`'s lever list, and `DS41_LEVERS=off` must
still give stock gufo behaviour.

A change that claims a speed-up needs a **back-to-back A/B** on one machine (speeds on Strix Halo drift by up
to a third between sessions), and a claim of "lossless" needs greedy outputs identical to stock gufo.
[docs/PERFORMANCE.md](docs/PERFORMANCE.md) and [docs/CORRECTNESS.md](docs/CORRECTNESS.md) describe how the
published numbers were measured. [docs/PATCH.md](docs/PATCH.md) maps each lever to the files it touches.

## Pull requests

Small, focused pull requests are easiest to review. Say what you changed, how you tested it, and on which
machine. By contributing you agree that your contribution is licensed under the MIT license of this
repository.

Everyone taking part is expected to follow the [code of conduct](CODE_OF_CONDUCT.md).
