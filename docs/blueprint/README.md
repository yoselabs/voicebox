# Blueprint

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 970f29408482

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| layer | concern | ✅ | ❌ | ⚠️ | 🔒 | first to fix |
|---|---|---|---|---|---|---|
| Generic: any repo | gate | 10 | 2 | 0 | 0 | `gate.clean-clone`: `just check` fails in a fresh clone (5s): error: no justfile found |
|  | backlog | 12 | 1 | 0 | 0 | `backlog.strict-config`: no-git-ops unset (want true); create.require-description=false (want true)… |
|  | hooks | 7 | 0 | 0 | 0 | - |
|  | secrets | 1 | 0 | 0 | 0 | - |
| Stack-specific | stack/python-uv | 13 | 2 | 0 | 0 | `stack.python-uv.architecture`: import-linter (layers, forbidden, independence, acyclic_siblings, protected) for import… |
|  | stack | 5 | 0 | 0 | 0 | - |
| Agent harness | agents | 4 | 0 | 0 | 0 | - |
