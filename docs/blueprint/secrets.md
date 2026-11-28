# Blueprint: secrets (Generic: any repo)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 18f7d7790309

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| - | `secrets.encrypted` | - | - | no sops files and no .sops.yaml: this repo seals no secrets | - | - |
| - | `secrets.rule-coverage` | - | - | no sops files and no .sops.yaml: this repo seals no secrets | - | - |
| ✅ | `secrets.scanner` | yes | yes | gitleaks pinned; run from .pre-commit-config.yaml | - | - |
