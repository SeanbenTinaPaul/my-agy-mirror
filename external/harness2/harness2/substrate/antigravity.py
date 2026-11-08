# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""AntigravitySubstrate: Google Antigravity (agy) as a first-class Harness² substrate.

Maps the c1..c8 editable component tree onto Antigravity's native customization surface:
- c1/c3/c4/c6 always-on rules: `AGENTS.md` and `GEMINI.md`
- c6 on-demand skills: `.agents/skills/<name>/SKILL.md` (+ `.agents/skills/<name>/scripts/*`)
- c5 delegated subagents: `sub_agents/<name>/AGENT.md`
- c7 deterministic helpers: `scripts/<name>.py`
- c8 lifecycle hooks: `hooks.json`
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Mapping

from ..core import runmark as RM
from ..core import tree as HT
from ..core.tree import SurfaceSpec
from .base import Install, Launcher, RunRequest

AGY_SURFACE = SurfaceSpec(
    name="antigravity",
    always_on=("AGENTS.md", "GEMINI.md"),
    always_on_max=24_000,
    always_on_cap_reason=(
        "Antigravity caps each rule file at 24,000 bytes (20,000-token aggregate budget); "
        "over-budget rules are truncated or demoted to file pointers"
    ),
    skill_dir=".agents/skills",
    skill_name_rule="must_match",
    trigger_hint=(
        'Ensure .agents/skills/{name}/SKILL.md has a clear `description:` frontmatter '
        'for Antigravity progressive disclosure.'
    ),
    autotrigger_file="AGENTS.md",
    trigger_line="- When {desc}, read .agents/skills/{name}/SKILL.md and follow it.\n",
    subagent_requires_mode=False,
    plugin_dir=None,
    hooks_file=".agents/hooks.json",
    hook_events=frozenset(
        {
            "SessionStart",
            "PreToolUse",
            "PostToolUse",
            "PreInvocation",
            "PostInvocation",
            "Stop",
        }
    ),
    compile_skill_scripts=True,
    reject_empty_always_on=True,
    require_skill_trigger_in_always_on=False,
    hooks_schema="antigravity",
    rules_dir=".agents/rules",
    stubs=(
        (
            "scripts/README.md",
            "<!-- c7: deterministic helpers, run as `python scripts/<name>.py`. "
            "Add one by emitting scripts/<name>.py. -->\n",
        ),
        (
            "sub_agents/README.md",
            "<!-- c5: delegated Antigravity subagents, invoked in their OWN context. "
            "Add one as sub_agents/<name>/AGENT.md with frontmatter `description:`. -->\n",
        ),
        (
            ".agents/skills/README.md",
            "<!-- c6: reusable workflows discovered by Antigravity. Add one as "
            ".agents/skills/<name>/SKILL.md with YAML frontmatter `name:` matching the "
            "directory and `description:`. Only name+description are injected until activated. -->\n",
        ),
    ),
)

AGY_ROOT_ENTRIES = ("AGENTS.md", "GEMINI.md", ".agents", "scripts", "sub_agents", "hooks.json")


class AntigravitySubstrate:
    """Google Antigravity (agy) behind the Substrate interface."""

    name = "agy"

    def __init__(self, launcher: Launcher | None = None):
        self._launcher = launcher

    def surface(self) -> SurfaceSpec:
        return AGY_SURFACE

    def materialise(self, tree_dir: Path, spec, ctx: Mapping[str, str]) -> Install:
        if spec.install_mode not in ("agy_root", "codex_root", "workspace_config"):
            raise ValueError(
                f"install_mode {spec.install_mode!r} is not supported by AntigravitySubstrate"
            )
        tree_dir = Path(tree_dir)
        if not HT.is_tree(AGY_SURFACE, tree_dir):
            raise ValueError(f"{tree_dir} is not an Antigravity harness tree (no AGENTS.md/GEMINI.md)")
        staged = Path(tempfile.mkdtemp(prefix="adapt-agy-root-"))
        for entry in AGY_ROOT_ENTRIES:
            src = tree_dir / entry
            if not src.exists():
                continue
            if src.is_dir():
                shutil.copytree(src, staged / entry)
            else:
                shutil.copy2(src, staged / entry)
        for key, body in ctx.items():
            if key.startswith("file:"):
                rel = HT.normalize_rel(key[len("file:") :])
                p = staged / rel
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(body, encoding="utf-8")
        return Install(
            staging_dir=staged,
            fingerprint=RM.fingerprint(tree_dir),
            extras={
                "install_mode": spec.install_mode,
                **{k: v for k, v in ctx.items() if not k.startswith("file:")},
            },
        )

    def execute(
        self, task_ref: str, install: Install, run_ids: list[str], timeout: int
    ) -> list[Path]:
        if self._launcher is None:
            raise RuntimeError(
                "AntigravitySubstrate was constructed without a launcher body; the benchmark "
                "adapter must supply one"
            )
        return self._launcher(
            RunRequest(task_ref=task_ref, run_ids=tuple(run_ids), timeout=int(timeout)), install
        )

    def read_trajectory(
        self, stream_path: Path, *, obs_trunc: int, max_chars: int, args_trunc: int = 1000
    ) -> str:
        return render_agy_transcript(
            Path(stream_path), obs_trunc=obs_trunc, max_chars=max_chars, args_trunc=args_trunc
        )

    def preflight(self) -> None:
        return None


_TRUNC_FMT = "…(+{n} chars — render truncation)"


def _clip(s, n: int) -> str:
    s = "" if s is None else str(s)
    s = s.replace("\x00", "")
    if n <= 0 or len(s) <= n:
        return s
    return s[:n] + _TRUNC_FMT.format(n=len(s) - n)


def render_agy_transcript(
    path: Path, *, obs_trunc: int, max_chars: int, args_trunc: int = 1000
) -> str:
    """Render an Antigravity `transcript.jsonl` stream into the shared [ACTION]/[OBSERVATION] grammar."""
    try:
        raw = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return f"(failed to read trajectory: {e})"
    lines: list[str] = []
    for ln in raw.splitlines():
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            step = json.loads(ln)
        except json.JSONDecodeError:
            continue
        if not isinstance(step, dict):
            continue
        stype = step.get("type", "")
        thinking = step.get("thinking")
        if isinstance(thinking, str) and thinking.strip():
            lines.append(f"[THINKING] {_clip(thinking, obs_trunc)}")
        content = step.get("content")
        if stype == "USER_INPUT" and isinstance(content, str) and content.strip():
            lines.append(f"[USER] {_clip(content, obs_trunc)}")
        elif stype == "PLANNER_RESPONSE":
            if isinstance(content, str) and content.strip():
                lines.append(f"[ASSISTANT] {_clip(content, obs_trunc)}")
            for tc in step.get("tool_calls") or []:
                if not isinstance(tc, dict):
                    continue
                tname = tc.get("name") or tc.get("tool") or "tool"
                targs = json.dumps(tc.get("args") or tc.get("arguments") or {}, ensure_ascii=False)
                lines.append(f"[ACTION] {tname}({_clip(targs, args_trunc)})")
        elif isinstance(content, str) and content.strip():
            tag = "OBSERVATION ERROR" if step.get("status") == "ERROR" else "OBSERVATION"
            lines.append(f"[{tag}] {_clip(content, obs_trunc)}")
    rendered = "\n".join(lines).strip()
    if not rendered:
        return "(no parseable events in trajectory)"
    if len(rendered) > max_chars:
        dropped = len(rendered) - max_chars
        rendered = rendered[:max_chars] + "\n" + _TRUNC_FMT.format(n=dropped)
    return rendered
