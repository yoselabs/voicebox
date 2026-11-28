# Blueprint: stack/python-uv (Stack-specific)

Written by `blueprint check --write` on 2026-11-28; rewritten only when a checkpoint verdict changes.

verdicts: 211d21b7bcb5

kind: application · stacks: python-uv (from pyproject.toml, uv.lock) · surfaces: - · traits: - · tracker: beads · checkpoint set: `1c940c1d8237`

engine: shelf `e3d6826cb` · blueprint 0.12.0

concerns checked: stack, gate, backlog, hooks, agents, secrets · not run: framework · audit-only checkpoints included

## Overrides

none

| | checkpoint | set up | working | evidence | remediation | fixed by |
|---|---|---|---|---|---|---|
| ✅ | `stack.python-uv.profile` | yes | yes | evidenced profile: toolchain: uv, with a committed lockfile and a declared Python range · formatter: ruff format · linter: ruff check, the shelf's rule set · types: pyrefly, strict preset · spelling: codespell · dependencies: deptry (unused, missing, transitive) · tests: pytest, strict markers · coverage: pytest-cov with a floor · architecture: import-linter (layers, forbidden, independence, acyclic_siblings, protected) for import edges; ruff TID251 banned-api for banned APIs; both read pyproject.toml, one declaration each · hooks: prek runs ruff check and ruff format --check on staged Python files; python-uv detected from pyproject.toml, uv.lock | - | - |
| ✅ | `stack.python-uv.toolchain` | yes | yes | uv, with a committed lockfile and a declared Python range, run by the gate (`uv lock --check`) | - | - |
| ✅ | `stack.python-uv.formatter` | yes | yes | ruff format, run by the gate (`ruff format --check`) | - | - |
| ✅ | `stack.python-uv.linter` | yes | yes | ruff check, the shelf's rule set, run by the gate (`ruff check`) | - | - |
| ✅ | `stack.python-uv.types` | yes | yes | pyrefly, strict preset, run by the gate (`pyrefly check`) | - | - |
| ✅ | `stack.python-uv.dependencies` | yes | yes | deptry (unused, missing, transitive), run by the gate (`deptry`) | - | - |
| ✅ | `stack.python-uv.tests` | yes | yes | pytest, strict markers; the gate reaches a test runner | - | - |
| ✅ | `stack.python-uv.coverage` | yes | yes | a `--cov-fail-under` or `coverage report --fail-under` flag, run by the gate | - | - |
| ✅ | `stack.python-uv.spelling` | yes | yes | codespell, run by the gate (`codespell`) | - | - |
| ❌ | `stack.python-uv.architecture` | yes | no | import-linter (layers, forbidden, independence, acyclic_siblings, protected) for import edges; ruff TID251 banned-api for banned APIs; both read pyproject.toml, one declaration each set up, but the gate never runs `lint-imports` | run `lint-imports` from `just check` | agent |
| ❌ | `stack.python-uv.hooks` | no | - | prek runs ruff check and ruff format --check on staged Python files not set up (missing .pre-commit-config.yaml with 'ruff check'; .pre-commit-config.yaml with 'ruff format') | add ruff-check and ruff-format local hooks (types: [python]) to .pre-commit-config.yaml after bd's entries | agent |
| ✅ | `stack.python-uv.python-pin` | yes | yes | .python-version 3.12 | - | - |
| ✅ | `stack.python-uv.python-range` | yes | yes | .: >=3.12 | - | - |
| ✅ | `stack.python-uv.uv-version` | yes | yes | pyproject.toml: required-version >=0.13.0 | - | - |
| ✅ | `stack.python-uv.uv-images` | yes | yes | no image copies uv | - | - |
| - | `stack.python-uv.cli-help-tested` | - | - | no [project.scripts] in pyproject.toml and no directly run script that parses arguments | - | - |
| - | `stack.python-uv.uv-tool` | - | - | no [project.scripts] entry point: nothing is installed as a uv tool | - | - |
