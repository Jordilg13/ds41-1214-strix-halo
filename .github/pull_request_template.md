## What changes

<!-- One or two sentences. -->

## How it was tested

<!-- Machine (box, RAM, SSD), commands run (./ds41 smoke, ./ds41 bench, a back-to-back A/B...), results. -->

- [ ] `shellcheck -S warning ds41 scripts/*.sh` is clean
- [ ] Docs updated (numbers say what was measured, on which machine and build)
- [ ] For patch changes: `DS41_LEVERS=off` still behaves like stock gufo, and greedy output is unchanged
