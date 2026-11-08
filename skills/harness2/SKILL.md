---
name: harness2
description: >
  Token-efficient cross-session memory, Context-Mode FTS5 working memory, friction digestion,
  and harness evolution (Harness²) for Antigravity. Use when asked to "/harness2", "reflect on this session",
  "cache this lesson", "promote this script", search spilled tool outputs (`ctx-search`), resume after
  compaction (`ctx-resume`), or validate/evolve a workspace harness.
---

# Harness² — Token-Efficient Memory & Context-Mode Engine (`E:\harness2`)

Adapted from Google Research's **Harness²** and extended with **Context-Mode (Option A)** serverless SQLite FTS5 (`porter` + `trigram` + Reciprocal Rank Fusion) around Antigravity's progressive disclosure (`<skills>`) and lifecycle hooks (`~/.gemini/config/hooks.json`).

## 1. Automatic Background Memory & Context-Mode Hook (`hooks.json`)

Configured in [`~/.gemini/config/hooks.json`](file:///C:/Users/USER/.gemini/config/hooks.json) and powered by [`E:\harness2\agy_memory.py`](file:///E:/harness2/agy_memory.py) (0 ports, 0 background daemons):

- **`PreInvocation` (`hook-pre`):**
  - Fires **only** on `invocationNum == 1` (first model call of a user prompt; 0 tokens mid-turn).
  - Deduplicates per `conversationId` (`E:\harness2\library\seen_sessions.json`) so a lesson is injected **at most once per conversation**.
  - Matches prompt keywords against `E:\harness2\library\index.json` and emits at most 2 bullets (**hard cap: 320 chars / ~80 tokens**) as an `ephemeralMessage` that **auto-drops after the turn**.
- **`PostToolUse` (`hook-post`):**
  - **0 prompt tokens.**
  - **Friction Log:** Whenever a tool call returns an `"error"`, appends a compact record to `E:\harness2\library\friction.jsonl` (capped at 200 lines).
  - **Session Continuity Journal (`context.db`):** Logs edits, commands, MCP calls, and errors to the `journal` table in `E:\harness2\library\context.db` for deterministic post-`/compact` state recovery via `ctx-resume`.
  - **Auto-Index Spilled Outputs (`context.db`):** Automatically detects Antigravity `.system_generated/steps/<N>/output.txt` spills ($>4\text{ KB}$) and indexes them into SQLite FTS5 (`chunks_porter` + `chunks_trigram`) for instant BM25 + trigram retrieval via `ctx-search`.

## 2. Cost-Hierarchy Routing (Where Knowledge Belongs)

Never bloat `AGENTS.md` / `GEMINI.md` when a cheaper tier enforces the behavior:

1. **0 Prompt Tokens (Mechanical & Off-Context FTS5):** Promote deterministic checks or parsers into `scripts/<name>.py`, or run noisy commands through `ctx-exec` / `ctx-search` (`E:\harness2\library\context.db`).
2. **0–80 Transient Tokens (Cue Cache):** Store 1-line `INV` (environment/tooling) and `DOM` (domain) lessons in `E:\harness2\library\index.json` via `record`.
3. **On-Demand Progressive Disclosure (~50 tokens):** Put multi-step domain runbooks in `.agents/skills/<name>/SKILL.md` (with required `name` and `description` frontmatter; **never** duplicate skill trigger lines into `AGENTS.md`).
4. **Always-On Rules (`AGENTS.md` / `GEMINI.md` / `.agents/rules/*.md`):** Capped at 24 KB per file. Never duplicate [`karpathy-guidelines.md`](file:///C:/Users/USER/.gemini/config/rules/karpathy-guidelines.md) or global skills.

## 3. CLI Commands (`E:\harness2\agy_memory.py`)

```powershell
# --- Cross-Session Memory & Harness Validation ---
# 1. Digest recent tool failures (or a session transcript.jsonl) in <400 tokens
python E:\harness2\agy_memory.py digest

# 2. Record/promote a deduplicated lesson (+ optional verified Python script)
python E:\harness2\agy_memory.py record --dim INV --domain windows-env --cues "keyword1,keyword2" --lesson "Concise 1-line rule" --evidence "What failed -> what fixed it" --script path\to\helper.py

# 3. Query persistent cue memory manually
python E:\harness2\agy_memory.py recall "keywords"

# 4. Validate a workspace's Antigravity harness & check always-on char delta
python E:\harness2\agy_memory.py validate <workspace_dir> --diff <base_dir>

# --- Context-Mode (Option A: Serverless SQLite FTS5 Working Memory) ---
# 5. Index a large file, log, or URL into E:\harness2\library\context.db
python E:\harness2\agy_memory.py ctx-index <path_or_url> --label "optional-label"

# 6. Search indexed chunks via BM25 + Trigram Reciprocal Rank Fusion (<=800 B snippets)
python E:\harness2\agy_memory.py ctx-search "query one" "query two" --top 5

# 7. Thinking-in-Code / Batch Exec: run a noisy command, index full output, return only matching snippets
python E:\harness2\agy_memory.py ctx-exec --cmd "git log -n 100 --stat" --query "memory" --query "hook"

# 8. Restore deterministic session state block (<=2 KB) after /compact (or inspect a journal seq)
python E:\harness2\agy_memory.py ctx-resume
python E:\harness2\agy_memory.py ctx-resume --seq 12

# 9. View token/byte savings or purge indexed context
python E:\harness2\agy_memory.py ctx-stats
python E:\harness2\agy_memory.py ctx-purge --source s1
```
