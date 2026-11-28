# Blueprint: agents (Agent harness)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 1f88a9daf134

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| ✅ | `agents.bd-metrics-off` | yes | yes | BD_DISABLE_METRICS=1 in .claude/settings.json | - | - |
| ✅ | `agents.session-hooks` | yes | yes | SessionStart runs bd prime; Stop flags in-progress beads | - | - |
| ✅ | `agents.instructions` | yes | yes | AGENTS.md is the only instructions file (no CLAUDE.md) | - | - |
| ✅ | `agents.worktrees` | yes | yes | ignored: .claude/worktrees/, .worktrees/; the rule is in docs/agents/working-with-agents.md | - | - |
| - | `agents.worktrees-in-sync` | - | - | no linked worktrees | - | - |
