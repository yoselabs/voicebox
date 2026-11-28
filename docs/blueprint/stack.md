# Blueprint: stack (Stack-specific)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 9672cf74d206

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| ✅ | `stack.python-installed` | yes | yes | Python 3.12 found: /Users/iorlas/Workspaces/voicebox/.venv/bin/python | - | - |
| ✅ | `stack.tool-pins` | yes | yes | 5 tools pinned and locked: bd 1.3.1, ffmpeg 8.0.1, gitleaks 8.30.1, prek 0.5.5, uv 0.13.0 | - | - |
| ✅ | `stack.agent-cli-pins` | yes | yes | no self-updating agent CLI is pinned | - | - |
| ✅ | `stack.tools-installed` | yes | yes | installed as pinned: uv 0.13.0, prek 0.5.5, bd 1.3.1 | - | - |
| ✅ | `stack.one-owner` | yes | yes | 3 facts, each in its one owner file | - | - |
| - | `stack.shelf-sources` | - | - | no shelf git source in pyproject.toml | - | - |
