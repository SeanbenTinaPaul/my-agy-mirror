# Antigravity (AGY) Harness Mirror (`my-agy-skills`)

Complete cross-rig synchronization mirror for **Google Antigravity (AGY)** — bundling all **21 custom skills**, **3 global rules**, **2 plugins**, **lifecycle hooks (`hooks.json`)**, **MCP server definitions (`mcp_config.json`)**, and **secondary-drive runtime engines (`harness2`, `sysinternals`, `Zero-Breach-Toolkit`, `drive_C_cache_store`)**.

---

## Cross-Rig Drive Mapping (`E:` ↔ `D:`)

To protect limited `C:` system SSD capacity on both machines, all heavy tools, virtual environments, caches, and runtime engines live on the secondary drive:

| Component Category | Rig 1: Lenovo Laptop (`E:`) | Rig 2: Desktop Workstation (`D:`) | Mirror Location in Repo |
| :--- | :--- | :--- | :--- |
| **AGY Global Config** | `C:\Users\USER\.gemini\config\` | `$HOME\.gemini\config\` | `skills/`, `rules/`, `plugins/`, `config/` |
| **Harness² Memory & FTS5 Engine** | `E:\harness2` | `D:\harness2` | `external/harness2/` |
| **CLI Shims & RepoGuard (`PATH`)** | `E:\tools\sysinternals` | `D:\tools\sysinternals` | `external/tools/sysinternals/` |
| **Zero Breach Spyware Triage** | `E:\tools\Zero-Breach-Toolkit` | `D:\tools\Zero-Breach-Toolkit` | `external/tools/Zero-Breach-Toolkit/` |
| **Browser-Use Tier 2 VLM Venv** | `E:\tools\browser-use\.venv` | `D:\tools\browser-use\.venv` | *(Created on setup via `uv venv`)* |
| **Elephant-Goldfish Plugin** | `E:\tools\plugins\elephant-goldfish-model` | `D:\tools\plugins\elephant-goldfish-model` | `plugins/elephant-goldfish-model/` |
| **Cache Redirection Registry** | `E:\drive_C_cache_store` | `D:\drive_C_cache_store` | `external/drive_C_cache_store/` |
| **UV Binaries & Cache** | `E:\uv\bin`, `E:\uv\cache` | `D:\uv\bin`, `D:\uv\cache` | *(Configured by `sync-agy-harness.ps1`)* |
| **NPM & Pip Caches** | `E:\npm-cache`, `E:\pip-cache` | `D:\npm-cache`, `D:\pip-cache` | *(Configured by `sync-agy-harness.ps1`)* |
| **Hugging Face & Ollama Weights** | `E:\Download_hub\hf_cache`, `ollama_models` | `D:\Download_hub\hf_cache`, `ollama_models` | *(Configured by `sync-agy-harness.ps1`)* |

---

## Quick Pull & Setup on Rig 2 (Desktop Workstation — `D:` Drive)

### Step 1: Clone the Mirror to `D:\`
Open PowerShell on the Desktop Workstation and clone onto `D:\`:
```powershell
git clone https://github.com/SeanbenTinaPaul/my-agy-skills.git D:\my-agy-skills
cd D:\my-agy-skills
```

### Step 2: Run the 1-Click Rig Synchronizer (`-Drive D:`)
Run [`sync-agy-harness.ps1`](sync-agy-harness.ps1). It automatically copies all skills, rules, plugins, hooks, MCP configs, and external tools into `$HOME\.gemini\config\` and `D:\`, **and dynamically rewrites every `E:\` and `C:\Users\USER` reference to `D:\` and your workstation's `$HOME`**:
```powershell
powershell -ExecutionPolicy Bypass -File .\sync-agy-harness.ps1 -Drive D:
```

> **Updating Either Rig Later:**
> Whenever you pull updates (`git pull`), simply re-run:
> - **Desktop Workstation (`D:`):** `.\sync-agy-harness.ps1 -Drive D:`
> - **Lenovo Laptop (`E:`):** `.\sync-agy-harness.ps1 -Drive E:`

---

### Step 3: One-Time Runtime Dependencies on Desktop Workstation (`D:`)

After running `sync-agy-harness.ps1`, initialize the local CLI/Python virtual environments on `D:\` (only needed once):

```powershell
# 1. Ensure uv / uvx is installed and available in D:\uv\bin
where.exe uv
# If not installed yet:
# powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# Copy-Item "$HOME\.local\bin\uv*.exe" "D:\uv\bin\" -Force

# 2. Install Browser-Harness CLI (Tier 1 Deterministic Browser Automation)
cmd.exe /c "$HOME\.gemini\config\skills\browser-harness\scripts\setup_harness.bat"

# 3. Create Browser-Use Venv (Tier 2 Vision Fallback at D:\tools\browser-use\.venv)
uv venv --python 3.12 D:\tools\browser-use\.venv
uv pip install --python D:\tools\browser-use\.venv\Scripts\python.exe browser-use langchain-google-genai langchain-ollama langchain-openai langchain-anthropic

# 4. Create Zero-Breach-Toolkit Venv (Optional, for spyware/backup triage)
uv venv --python 3.12 D:\tools\Zero-Breach-Toolkit\.venv
uv pip install --python D:\tools\Zero-Breach-Toolkit\.venv\Scripts\python.exe -r D:\tools\Zero-Breach-Toolkit\requirements-patterns.txt
```

### Step 4: Verify Workstation Setup
```powershell
# Verify Harness² Memory & Context-Mode FTS5 Engine
python D:\harness2\agy_memory.py ctx-stats
python D:\harness2\agy_memory.py recall "drive space"

# Verify Security Scanners in PATH
skillspector --all
guard D:\my-agy-skills
```

---

## Complete Harness Inventory

### 1. Skills (`skills/` → `~/.gemini/config/skills/`)

| Skill | External Dependency on `E:` / `D:` | Description |
| :--- | :--- | :--- |
| **archify** | Self-contained | Create polished architecture, sequence, data-flow, and state diagrams as standalone HTML with inline SVG. |
| **brag** | Self-contained | Turn project websites into short launch videos using Hyperframes. |
| **brag-slim** | Self-contained | Lightweight, zero-dependency launch video generator for projects and sites. |
| **browser-harness** | `<Drive>:\tools\browser-use\.venv`, `<Drive>:\tools\sysinternals\agent-*.cmd` | Automate authenticated web tasks using an isolated Chrome profile (`port 9333`), Darkside offscreen mode, and Tier 2 VLM fallback. |
| **deep-research** | Uses MCP stack + `browser-harness` | Multi-wave deep research, literature review, citation/retraction checks (`paper_graph`), and dialectical synthesis. |
| **design-skills** | Self-contained (67 design systems) | Curated registry and implementation engine for 67 UI/UX design systems. |
| **gguf-ollama-compatibility-check** | Self-contained | Compatibility verifier for Hugging Face model architectures before downloading/converting for Ollama. |
| **grilling** | Self-contained | Stress-test decisions, architectural designs, and project plans through interactive Socratic questioning. |
| **harness2** | `<Drive>:\harness2\agy_memory.py`, `hooks.json` | Token-efficient cross-session memory, Context-Mode SQLite FTS5 working memory (`ctx-search`, `ctx-resume`), and harness evolution. |
| **hf-safetensors-gguf-conversion** | `<Drive>:\Download_hub` | Workflow for converting Hugging Face Safetensors models into GGUF format for `llama.cpp` and Ollama. |
| **markitdown-office-to-md** | Self-contained | High-fidelity conversion of Office documents (Word, Excel, PowerPoint) and PDFs into Markdown with Thai Unicode safety. |
| **ollama-gguf-import** | `<Drive>:\Download_hub\ollama_models` | Procedures and automation for importing GGUF models into Ollama on Windows. |
| **ollama-multimodal-import** | `<Drive>:\Download_hub\ollama_models` | Workflow for importing multimodal vision-language models with `mmproj` adapters into Ollama. |
| **ollama-windows-management** | `<Drive>:\Download_hub\ollama_models` | Safely migrate Ollama model storage to secondary drives (`E:` / `D:`) and manage startup behavior. |
| **papermorph** | `<Drive>:\tools\ms-playwright`, `ffmpeg`, `uv` | Make or edit animated, narrated, interactive web books, picture books, documentaries, and vertical shorts. |
| **ponytail-audit** | Self-contained | Whole-codebase quality audit for bugs, load bottlenecks, dead code, and security risks. |
| **ponytail-debt** | Self-contained | Technical debt ledger tracking deferred tasks and `ponytail:` shortcut comments. |
| **ponytail-review** | Self-contained | In-depth quality review of code changes and pull requests. |
| **skillspector** | `<Drive>:\tools\sysinternals\skillspector.cmd` | Security scanner for AI agent skills, prompts, and MCP configurations (prompt injection, taint flows, dangerous exec). |
| **spec-researcher** | Uses MCP stack (`mcpsurfr`, `free-search`, `context7`) | Strict zero-parametric-trust tool/library evaluator with live 2026 search verification and calibrated verdicts. |
| **zero-breach-toolkit** | `<Drive>:\tools\Zero-Breach-Toolkit` | Spyware forensic triage and indicator scanner for authorized computer scopes or Android/iPhone backups. |

---

### 2. Global Rules (`rules/` → `~/.gemini/config/rules/`)

| Rule | Trigger | Description |
| :--- | :--- | :--- |
| **[`disk-storage-allocation.md`](rules/disk-storage-allocation.md)** | `always_on` | Enforces `C:` drive protection; directs tools, venvs, caches, and AI models to `E:` (Lenovo) or `D:` (Desktop Workstation). |
| **[`karpathy-guidelines.md`](rules/karpathy-guidelines.md)** | `always_on` | Disciplined software engineering guidelines biasing toward simplicity, surgical changes, and rigorous verification. |
| **[`up-to-date-research.md`](rules/up-to-date-research.md)** | `always_on` | Enforces Zero-Parametric-Trust Mode and live MCP verification (`free-search`, `exa`, `parallel-search`, `context7`). |

---

### 3. Plugins (`plugins/` → `~/.gemini/config/plugins/`)

| Plugin | Description |
| :--- | :--- |
| **`elephant-goldfish-model`** | Google's EGM plugin for drafting specs, reviewing designs with fresh-context subagents, and checking implementation drift. |
| **`modern-web-guidance-plugin`** | Chrome DevRel plugin providing `modern-web-guidance` and `chrome-extensions` (Manifest V3) skills. |

---

### 4. Lifecycle Hooks & MCP Servers (`config/` → `~/.gemini/config/`)

- **[`config/hooks.json`](config/hooks.json):**
  - `PreInvocation`: Runs `python <Drive>:\harness2\agy_memory.py hook-pre` on the first turn of a prompt to inject at most 2 matched memory cues ($\le 80$ transient tokens).
  - `PostToolUse`: Runs `python <Drive>:\harness2\agy_memory.py hook-post` at 0 prompt tokens to log tool errors (`friction.jsonl`), maintain session continuity (`context.db`), and auto-index spilled tool outputs ($>4\text{ KB}$) into SQLite FTS5.
- **[`config/mcp_config.json`](config/mcp_config.json):**
  - `parallel-search` (`https://search.parallel.ai/mcp`)
  - `exa` (`https://mcp.exa.ai/mcp`)
  - `context7` (`npx -y @upstash/context7-mcp`)
  - `free-search` (`<Drive>:\uv\bin\uvx.exe free-search-mcp`)
  - `mcpsurfr` (`<Drive>:\uv\bin\uvx.exe --from git+https://github.com/nkapila6/mcpsurfr mcpsurfr`)
  - `open-websearch` (`npx -y open-websearch@latest`)

---

### 5. External Secondary-Drive Tools (`external/` → `<Drive>:\`)

- **[`external/harness2/`](external/harness2/):** Complete Harness² codebase + [`agy_memory.py`](external/harness2/agy_memory.py) serverless SQLite FTS5 Context-Mode engine + curated cross-session lesson index ([`library/index.json`](external/harness2/library/index.json)).
- **[`external/tools/sysinternals/`](external/tools/sysinternals/):** Global CLI shims (`agent-chrome.cmd`, `agent-task.cmd`, `stop-agent-chrome.cmd`, `guard.cmd`, `repo-guard.cmd`, `skillspector.cmd`, `socket.cmd`), [`repo_guard.py`](external/tools/sysinternals/repo_guard.py) offline supply-chain scanner, and Sysinternals `sigcheck`.
- **[`external/tools/Zero-Breach-Toolkit/`](external/tools/Zero-Breach-Toolkit/):** Offline spyware & indicator forensic scanner (`run.cmd`, `run.ps1`, `scan/`, `iocs/`, `indicator_cache/`).
- **[`external/drive_C_cache_store/`](external/drive_C_cache_store/):** Master cache redirection ledger (`CACHE_DIRECTORY_INFO.md`) and recovery instructions.
