# Blueprint: hooks (Generic: any repo)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 4c96a88aa645

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| ✅ | `hooks.no-tests-at-commit` | yes | yes | no commit-time hook runs tests or the gate | - | - |
| ✅ | `hooks.pre-push-is-the-gate` | yes | yes | pre-push runs the gate and bd's events only | - | - |
| ✅ | `hooks.fail-closed` | yes | yes | no hook ends in an unconditional exit 0 | - | - |
| ✅ | `hooks.no-clone-path` | yes | yes | no hook path goes through a shelf clone | - | - |
| ✅ | `hooks.gate-always-runs` | yes | yes | the gate hook always runs | - | - |
| ✅ | `hooks.parses` | yes | yes | every entry, name and args value is readable YAML | - | - |
| ✅ | `hooks.beads-sync` | yes | yes | `bd sync` runs at pre-push, post-merge and post-checkout | - | - |
