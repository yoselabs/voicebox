# Blueprint: gate (Generic: any repo)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 67a5400e426f

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| ✅ | `gate.one-command` | yes | yes | `just --dry-run check` resolves | - | - |
| ✅ | `gate.runner` | yes | yes | a justfile holds the gate | - | - |
| ✅ | `gate.no-ci` | yes | yes | no .github/workflows or .github/actions configuration | - | - |
| ✅ | `gate.step-inputs` | yes | yes | 10 steps declare their inputs | - | - |
| ✅ | `gate.hooks-recipe` | yes | yes | .pre-commit-config.yaml owns the hooks and pre-push runs the gate | - | - |
| ✅ | `gate.hooks-installed` | yes | yes | prek's hooks installed in .git/hooks | - | - |
| ✅ | `gate.runs-blueprint` | yes | yes | `just check` reaches `blueprint check --brief` | - | - |
| - | `gate.guards-have-red-tests` | - | - | `just check` runs no repo-local script | - | - |
| ❌ | `gate.clean-clone` | yes | no | `just check` fails in a fresh clone (5s): error: no justfile found | make the gate pass from a clean checkout | agent |
| - | `gate.checkers-wired` | - | - | no check_*/lint_* script under tools/ or scripts/ | - | - |
| ✅ | `gate.superseded-scripts` | yes | yes | none of affected.py, changed.py, gate_state.py, preset_drift.py under tools/ or scripts/ | - | - |
| ✅ | `gate.default-branch` | yes | yes | the default branch is main | - | - |
| ❌ | `gate.git-remote` | no | - | no git remote | git remote add origin <url> and push; a repo kept local on purpose is an override of gate.git-remote with a reason and an adr | agent |
| - | `gate.lfs-binaries` | - | - | the repo declares no LFS pattern (.gitattributes has no filter=lfs) | - | - |
| ✅ | `gate.git-config-clean` | yes | yes | no core.worktree and no core.bare in .git/config | - | - |
| - | `gate.lfs-installed` | - | - | the repo declares no LFS pattern (.gitattributes has no filter=lfs) | - | - |
