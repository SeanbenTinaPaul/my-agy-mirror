# Harness² — Antigravity Agent Instructions

Harness² optimizes the full **8-mechanism agent harness surface (`c1..c8`)** (`AGENTS.md`/`GEMINI.md`, `.agents/skills/*/SKILL.md`, `scripts/*.py`, `sub_agents/`, and `hooks.json`) through two alternating stages — **INV** (task-invariant operational discipline) and **DOM** (domain-specialized workflows and verification scripts) — followed by **Probe** verification, **Compose** conflict resolution, and persistent **Experience Reflection**.

## Surface Contract (`AGY_SURFACE`)

- **`AGENTS.md`** (`c1`, `c2`, `c4`, `c7`): Root instructions, workspace exploration order, output path conventions, and pre-exit verification checklist. Every skill under `.agents/skills/<name>/SKILL.md` must be explicitly referenced in `AGENTS.md`.
- **`.agents/skills/<name>/SKILL.md`** (`c3`): Domain workflows with YAML frontmatter (`name` matching `<name>`, `description`) and procedure body.
- **`scripts/<name>.py`** (`c5`, `c7`): Executable Python helpers and deliverable auditors. Every script must compile cleanly with `ast.parse` and be invoked from `AGENTS.md`, a `SKILL.md`, or `hooks.json`.
- **`sub_agents/`** (`c6`): Subagent roles (`research`, `self`, or custom Markdown definitions).
- **`hooks.json`** (`c8`): Lifecycle hook triggers (`SessionStart`, `PreToolUse`, `PostToolUse`, `Stop`).

## Quick Commands

- Run unit tests: `python -m unittest discover -s tests -v`
- Run offline end-to-end demo: `python -m harness2.cli.demo`
- Validate an Antigravity harness tree: `python C:/Users/USER/.gemini/config/skills/harness2/scripts/validate_harness.py <workspace_dir>`
