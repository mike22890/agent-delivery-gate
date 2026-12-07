# agent-delivery-gate

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE) [![Python](https://img.shields.io/badge/python-3.9%2B-green.svg)](README.md) [![Stdlib only](https://img.shields.io/badge/runtime-stdlib-brightgreen.svg)](README.md)

Six standalone checks for the part of agent work that fails quietly: claiming a deliverable is done when it is not, editing user files without a backup, and losing project state between sessions.

> Last link in a three-part chain: [agent-self-audit](https://github.com/mike22890/agent-self-audit) (will the agent use a guardrail?) → [agent-audit-kit](https://github.com/mike22890/agent-audit-kit) (did a self-change get evidence?) → **this one** (is the deliverable real?).

**Proof, not promise.** Run this after cloning:

```
$ python scripts/delivery_gate.py --json README.md
[
 {
  "file": "README.md",
  "status": "PASS",
  "tool": "内置结构检查",
  "detail": "结构 OK"
 }
]
```

Real command output, not a screenshot of a hypothetical result. No validator found means `UNVERIFIED`, never `PASS`.

Every tool here was pulled out of a working daily-use agent setup. Each was verified to run independently before packaging.

## The problem

Coding agents report success incorrectly. One controlled study found false success reports made up 45–48% of single-control-domain failures and 75.8% on AppWorld; another specifically measured "work report does not match trajectory." A self-report cannot be audited. An external command echo can.

Human reviewers have the same blind spot. Self-review in the same context shares the same blind spots as the author, so it is not review.

## Tools

### `accept.py` — external-command acceptance

Define acceptance checks as commands, run them, report the real output. Does not trust the agent's word.

```bash
python scripts/accept.py <project-dir-or-accept.json> --list
python scripts/accept.py <project-dir> --json
```

Without a config it prints usage and exits 2 — it never invents a passing result.

### `critique.py` — non-self-congratulatory rubric scoring

A nine-dimension 0/1/2 rubric plus a hard gate for UI/visual work, built from published external rubrics (Anti-AI UI Rubric, design QA fidelity checks) rather than self-invented criteria. Scoring anchors on observable artifacts, not the agent's own account of what it improved.

```bash
python scripts/critique.py --help
python scripts/critique.py gate --help
python scripts/critique.py rubric --help
python scripts/critique.py score --help
```

### `delivery_gate.py` — pre-delivery verification

Verifies files before you hand them over. Delegates to real validators rather than reimplementing them; if no validator is found it reports `UNVERIFIED`, never `PASS`.

```bash
python scripts/delivery_gate.py --json file1.py file2.md
```

Built-in structural checks: Python (compile + nearby tests), Markdown (structure), SVG/XML, file signatures. Office documents (`.docx`, `.pptx`, `.xlsx`) require external validators in a Hermes skills tree (`HERMES_HOME/skills/**/office/validate.py`, `xlsx_recalc.py`); without them those files report `UNVERIFIED`. That is deliberate — a missing verifier is not a passing grade.

### `bulk_edit.py` — safe bulk file edits

Three guards around a high-risk operation:

1. Preview by default; writes require explicit `--apply`.
2. Full backup of affected files to `<root>/.bulk_backup/<timestamp>/` before applying.
3. Re-checks that each file still matches the previewed content before writing; skips and reports if someone changed it meanwhile.

```bash
python scripts/bulk_edit.py --help
```

### `project_card.py` — project-level handoff state

Creates and reads `PROJECT_CARD.md` in any directory: goal, current state, what was verified, what was not, next step, resume point, rollback point. Offline, no model, no scanning that could guess wrong. It records only what you give it.

```bash
python scripts/project_card.py write --help
python scripts/project_card.py boot --help
```

Unlike a global handoff file, this one travels with the project.

### `ship_one.py` — single-artifact release check

Catches the `dev/` vs `dist/` double-track class of failure: checks the executable exists, all `--include` items are present, and no second copy sits alongside.

```bash
python scripts/ship_one.py --help
```

## Scope limits

- No network, no model calls. `meme.py`-style network tools are deliberately not included.
- `delivery_gate.py` does not fake validation for formats it cannot verify.
- These tools check deliverables; they do not fix persona drift, instruction hierarchy, or agent self-modification policy. See `agent-self-audit` for that.

## Verify the install

```bash
for f in scripts/*.py; do python "$f" --help >/dev/null 2>&1 || echo "BROKEN: $f"; done
python scripts/accept.py                       # expect: CONFIG ERROR + exit 2
python scripts/delivery_gate.py --json README.md
```

A tool that prints its own usage is alive. A tool that silently exits 0 on no input is suspect.

## License

MIT
