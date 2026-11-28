# Blueprint: backlog (Generic: any repo)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 89438cadb350

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| ✅ | `backlog.tracker` | yes | yes | beads initialised (.beads/config.yaml) | - | - |
| ❌ | `backlog.strict-config` | yes | no | no-git-ops unset (want true); create.require-description=false (want true); validation.on-create=none (want error); validation.on-close=none (want error); validation.metadata.mode=none (want error); export.auto comes from default, not .beads/config.yaml; export.git-add comes from default, not .beads/config.yaml; import.auto=true (want false); dolt.auto-push unset (want true) | edit .beads/config.yaml directly (a dotted key is nested YAML, `import.auto` is `import:` then `  auto: false`): no-git-ops: true; create.require-description: true; validation.on-create: error; validation.on-close: error; validation.metadata.mode: error; export.auto: false; export.git-add: false; import.auto: false; dolt.auto-push: true; not `bd config set`, which writes bd's database; unset any BD_*/BEADS_* override, then confirm `bd config show --json` lists each with "source": "config.yaml" | agent |
| ✅ | `backlog.lock-ignored` | yes | yes | .beads.gate.lock is git-ignored | - | - |
| ✅ | `backlog.no-tracked-export` | yes | yes | no JSONL under .beads is tracked | - | - |
| ✅ | `backlog.no-export-file` | yes | yes | no .beads/issues.jsonl | - | - |
| ✅ | `backlog.no-duplicate-remote` | yes | yes | no sync.remote: bd uses git origin | - | - |
| ✅ | `backlog.hooks-recipe` | yes | yes | .pre-commit-config.yaml runs bd's five events | - | - |
| ✅ | `backlog.hooks-installed` | yes | yes | no bd block in the installed hooks | - | - |
| ✅ | `backlog.worktree-database` | yes | yes | not a linked worktree | - | - |
| ✅ | `backlog.no-local-override` | yes | yes | no local file or session env overrides bd | - | - |
| ✅ | `backlog.lint` | yes | yes | `bd lint` passes for open, blocked beads | - | - |
| ✅ | `backlog.no-tracker-file` | yes | yes | beads is the only backlog | - | - |
| ✅ | `backlog.hooks-spare-beads` | yes | yes | no end-of-file-fixer reaches .beads/ | - | - |
