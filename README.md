# Antigravity (AGY) Harness Mirror (`my-agy-mirror`)

Complete cross-rig synchronization mirror for **Google Antigravity (AGY)** — bundling all **23 custom skills**, **4 global rules**, **2 plugins**, **lifecycle hooks (`hooks.json`)**, **MCP server definitions (`mcp_config.json`)**, and **secondary-drive runtime engines (`harness2`, `sysinternals`, `Zero-Breach-Toolkit`, `drive_C_cache_store`)**.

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
| **Elephant-Goldfish Plugin (`egm`)** | `E:\tools\plugins\elephant-goldfish-model` | `D:\tools\plugins\elephant-goldfish-model` | `on-demand/elephant-goldfish-model/` & `plugins/` |
| **GDM Science Skills (36 Skills)** | `E:\skillsmd_backup\science` | `D:\skillsmd_backup\science` | `on-demand/science/` |
| **AGY SDK & CLI-Anything Packs** | `E:\antigravity-sdk-python`, `E:\CLI-anything` | On-demand mount via `agy-ondemand.ps1` | `on-demand/google-antigravity-sdk/`, `cli-hub-meta-skill/`, `cli-anything-plugin/` |
| **AGY Autonomous Controller** | `E:\antigravity-controller` | `D:\antigravity-controller` | `external/antigravity-controller/` |
| **Desktop & Excel Automation** | `E:\DesktopAutomation`, `E:\ExcelAutomation` | `D:\DesktopAutomation`, `D:\ExcelAutomation` | `external/DesktopAutomation/`, `external/ExcelAutomation/` |
| **Sherlock, Kensaku & Herdr** | `E:\tools\sherlock`, `kensaku`, `herdr*` | `D:\tools\sherlock`, `kensaku`, `herdr*` | `external/tools/sherlock/`, `kensaku/`, `setup_herdr_suite.ps1` |
| **REA (Reverse Engineer Anything)** | `E:\tools\rea` | `D:\tools\rea` | `external/tools/setup_rea.ps1` & `rea.cmd` |
| **CursorLingo Keyboard Indicator** | `E:\tools\CursorLingo` | `D:\tools\CursorLingo` | `external/tools/CursorLingo/` |
| **Cache Redirection Registry** | `E:\drive_C_cache_store` | `D:\drive_C_cache_store` | `external/drive_C_cache_store/` |
| **UV Binaries & Cache** | `E:\uv\bin`, `E:\uv\cache` | `D:\uv\bin`, `D:\uv\cache` | *(Configured by `sync-agy-harness.ps1`)* |
| **NPM & Pip Caches** | `E:\npm-cache`, `E:\pip-cache` | `D:\npm-cache`, `D:\pip-cache` | *(Configured by `sync-agy-harness.ps1`)* |
| **Hugging Face & Ollama Weights** | `E:\Download_hub\hf_cache`, `ollama_models` | `D:\Download_hub\hf_cache`, `ollama_models` | *(Configured by `sync-agy-harness.ps1`)* |

---

## Quick Pull & Setup on Rig 2 (Desktop Workstation — `D:` Drive)

### Step 1: Clone the Mirror to `D:\`
Open PowerShell on the Desktop Workstation and clone onto `D:\`:
```powershell
git clone https://github.com/SeanbenTinaPaul/my-agy-mirror.git D:\my-agy-mirror
cd D:\my-agy-mirror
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
guard D:\my-agy-mirror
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
| **openresearch-cli** | `<Drive>:\tools\openresearch\bin\orx.exe`, `<Drive>:\tools\sysinternals\orx.cmd` | Academic literature search (alphaXiv, bioRxiv, PubMed, OpenAlex) and local-first research experiment tracking. |
| **papermorph** | `<Drive>:\tools\ms-playwright`, `ffmpeg`, `uv` | Make or edit animated, narrated, interactive web books, picture books, documentaries, and vertical shorts. |
| **ponytail-audit** | Self-contained | Whole-codebase quality audit for bugs, load bottlenecks, dead code, and security risks. |
| **ponytail-debt** | Self-contained | Technical debt ledger tracking deferred tasks and `ponytail:` shortcut comments. |
| **ponytail-review** | Self-contained | In-depth quality review of code changes and pull requests. |
| **reverse-engineer-anything** | `<Drive>:\tools\rea`, `<Drive>:\tools\sysinternals\rea.cmd` | Reverse engineer native binaries, Electron/JS apps, .NET assemblies, APKs, firmware, and browser targets via REA MCP (`255` tools) and CLI. |
| **skillspector** | `<Drive>:\tools\sysinternals\skillspector.cmd` | Security scanner for AI agent skills, prompts, and MCP configurations (prompt injection, taint flows, dangerous exec). |
| **spec-researcher** | Uses MCP stack (`mcpsurfr`, `free-search`, `context7`) | Strict zero-parametric-trust tool/library evaluator with live 2026 search verification and calibrated verdicts. |
| **zero-breach-toolkit** | `<Drive>:\tools\Zero-Breach-Toolkit` | Spyware forensic triage and indicator scanner for authorized computer scopes or Android/iPhone backups. |

---

### 2. Global Rules (`rules/` → `~/.gemini/config/rules/`)

| Rule | Trigger | Description |
| :--- | :--- | :--- |
| **[`disk-storage-allocation.md`](rules/disk-storage-allocation.md)** | `always_on` | Enforces `C:` drive protection; directs tools, venvs, caches, and AI models to `E:` (Lenovo) or `D:` (Desktop Workstation). |
| **[`cross-rig-sync.md`](rules/cross-rig-sync.md)** | `always_on` | Dual-rig sync policy between Lenovo Laptop (`E:`) and Desktop Workstation (`D:`); auto-triggers mirror sync on harness changes. |
| **[`karpathy-guidelines.md`](rules/karpathy-guidelines.md)** | `always_on` | Disciplined software engineering guidelines biasing toward simplicity, surgical changes, and rigorous verification. |
| **[`up-to-date-research.md`](rules/up-to-date-research.md)** | `always_on` | Enforces Zero-Parametric-Trust Mode and live MCP verification (`free-search`, `exa`, `parallel-search`, `context7`). |

---

### 3. Plugins & On-Demand Packs (`plugins/` & `on-demand/`)

To keep everyday prompt overhead near zero while having heavy multi-stage workflows ready when needed, use [`agy-ondemand.ps1`](agy-ondemand.ps1) (or `agy-ondemand` anywhere in terminal after running `sync-agy-harness.ps1`):

```powershell
# Check status of all on-demand packs and external toolkits
.\agy-ondemand.ps1 status

# Mount Elephant-Goldfish Model (EGM plugin + all 7 /egm-* skills)
.\agy-ondemand.ps1 enable egm
# Unmount EGM when finished to keep context lean
.\agy-ondemand.ps1 disable egm

# Mount/unmount other on-demand packs:
.\agy-ondemand.ps1 enable science       # 36 Google DeepMind Science Skills
.\agy-ondemand.ps1 enable sdk           # Google Antigravity Python SDK Skill
.\agy-ondemand.ps1 enable cli-hub       # CLI-Hub Meta-Skill (discover agent-native CLIs)
.\agy-ondemand.ps1 enable cli-anything  # CLI-Anything Generator & Harness Plugin
```

| Pack / Plugin | Location in Mirror | Target on Secondary Drive (`E:` / `D:`) | What It Provides |
| :--- | :--- | :--- | :--- |
| **`elephant-goldfish-model` (`egm`)** | `on-demand/elephant-goldfish-model/` & `plugins/` | `<Drive>:\tools\plugins\elephant-goldfish-model` | 🐘 Elephant (deep-context spec drafting) + 🐠 Goldfish (0-context subagent reviews): `/egm-brainstorm`, `/egm-draft`, `/egm-review`, `/egm-resolve`, `/egm-drift-report`, `/egm-bootstrap`, `/egm-review-loop` + [`EGM_HANDOUT.md`](on-demand/elephant-goldfish-model/EGM_HANDOUT.md). |
| **`science`** | `on-demand/science/` | `<Drive>:\skillsmd_backup\science` | 36 Google DeepMind scientific research skills (AlphaFold, AlphaGenome, ChEMBL, PubMed, OpenAlex, Datamol, RDKit, Scanpy, etc.). |
| **`google-antigravity-sdk` (`sdk`)** | `on-demand/google-antigravity-sdk/` | Mounted to `~/.gemini/config/skills/` on demand | Complete reference & examples for building autonomous agents with the `google-antigravity` Python SDK (`Agent`, `LocalAgentConfig`, `LiteRTAgentConfig`, MCP, policies). |
| **`cli-hub-meta-skill` (`cli-hub`)** | `on-demand/cli-hub-meta-skill/` | Mounted to `~/.gemini/config/skills/` on demand | Marketplace & matrix discovery for agent-native CLIs (`cli-hub search`, `cli-hub matrix preflight`). |
| **`cli-hub-matrix` (`cli-matrix`)** | `on-demand/cli-hub-matrix/` | Mounted to `~/.gemini/config/skills/` on demand | 5 multi-tool capability matrices: `3d-cad`, `game-development`, `image-design`, `knowledge-research`, and `video-creation` (`video_doctor.py`). |
| **`cli-anything-skills`** | `on-demand/cli-anything-skills/` & `on-demand/cli-hub/` | `<Drive>:\my-agy-mirror\on-demand\cli-anything-skills` | Full catalog of **70 agent-native software CLI skills** (`blender`, `gimp`, `krita`, `inkscape`, `kdenlive`, `shotcut`, `obsidian`, `zotero`, `libreoffice`, `audacity`, `comfyui`, `godot`, `qgis`, `renderdoc`, `wireshark`/`wiremock`, etc.) + `cli-hub` installer package. |
| **`cli-anything-plugin` (`cli-anything`)** | `on-demand/cli-anything-plugin/` | Mounted to `~/.gemini/config/plugins/` on demand | Build, test, and refine stateful agent-native CLIs for any GUI/CLI software (`HARNESS.md` methodology). |
| **`docling`** | `on-demand/docling/` | Mounted to `~/.gemini/config/skills/` on demand | Convert PDFs (born-digital or scanned via OCR/VLM), DOCX, PPTX, XLSX, HTML, audio, and XML into `DoclingDocument` (Markdown or lossless JSON). |
| **`building-pydantic-ai-agents` (`pydantic-ai`)** | `on-demand/building-pydantic-ai-agents/` | Mounted to `~/.gemini/config/skills/` on demand | Production patterns for building typed multi-agent systems with `pydantic_ai` (`Agent`, `RunContext`, capabilities, hooks, MCP, Logfire). |
| **`dignified-python`** | `on-demand/dignified-python/` | Mounted to `~/.gemini/config/skills/` on demand | Production Python 3.10–3.13 engineering standards, LBYL patterns, `pathlib`, ABC/Protocol interfaces, and CLI patterns. |
| **`modern-web-guidance-plugin`** | `plugins/modern-web-guidance-plugin/` | `~/.gemini/config/plugins/modern-web-guidance-plugin` | Chrome DevRel `modern-web-guidance` and `chrome-extensions` (Manifest V3) skills. |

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
  - `rea` (`<Drive>:\nodejs\node.exe <Drive>:\tools\rea\scripts\rea.mjs mcp`)

---

### 5. External Secondary-Drive Tools & On-Demand Automation Hubs (`external/` → `<Drive>:\`)

- **[`external/harness2/`](external/harness2/):** Complete Harness² codebase + [`agy_memory.py`](external/harness2/agy_memory.py) serverless SQLite FTS5 Context-Mode engine + curated cross-session lesson index ([`library/index.json`](external/harness2/library/index.json)).
- **[`external/tools/sysinternals/`](external/tools/sysinternals/):** Global CLI shims (`agent-chrome.cmd`, `agent-task.cmd`, `stop-agent-chrome.cmd`, `guard.cmd`, `rea.cmd`, `repo-guard.cmd`, `skillspector.cmd`, `socket.cmd`, `agy-ondemand.cmd`) and [`repo_guard.py`](external/tools/sysinternals/repo_guard.py) offline supply-chain scanner.
- **[`external/tools/Zero-Breach-Toolkit/`](external/tools/Zero-Breach-Toolkit/):** Offline spyware & indicator forensic scanner (`run.cmd`, `run.ps1`, `scan/`, `iocs/`, `indicator_cache/`).
- **[`external/antigravity-controller/`](external/antigravity-controller/):** Autonomous system controller (`controller.py`, `cli.py`, `tools.py`, `run_controller.ps1`) built on the Google Antigravity Python SDK (supports Cloud Gemini + Local Ollama/vLLM).
- **[`external/DesktopAutomation/`](external/DesktopAutomation/):** Native Windows GUI automation hub (`uiautomation` + `pywinauto` scripts & playbooks) for controlling Win32/WPF/Electron apps with zero vision token drain.
- **[`external/ExcelAutomation/`](external/ExcelAutomation/):** Pure-Python `openpyxl` spreadsheet automation workspace (`openpyxl_demo.py`, `test_verification.py`).
- **[`external/lab-api-observer/`](external/lab-api-observer/):** Puppeteer-based network & API traffic forensic observer (`src/observer.js` + `notes/hands-on-puppeteer-forensic.md` playbook).
- **[`external/spec_downloader/`](external/spec_downloader/) & [`external/sideProjectScripts/`](external/sideProjectScripts/):** Automated procurement spec PDF downloader and browser form/auto-next helper scripts.
- **[`external/Zero-Noise-Procurement/`](external/Zero-Noise-Procurement/):** Compute-optimized multi-agent DAG architecture blueprint (`Compile-Time-vs-Runtime-split.md` — pairing Cloud Architect AGY with local Oh-My-Pi / SLM execution).
- **[`external/references/`](external/references/):** Command execution policy regexes (`allow-list-policy.txt`), `uv`/venv quick sheet (`python-venv-guide.txt`), and target local GGUF/OCR models list (`wanted-local-models.txt`).
- **[`external/tools/sherlock/`](external/tools/sherlock/):** Curated "Social Life" OSINT profile & handle checker (`check_social.ps1`, `check_social.py`).
- **[`external/tools/kensaku/`](external/tools/kensaku/):** Portable local search & ONNX Runtime bootstrap (`install-verify.ps1`, `kensaku-cli.cmd`, `kensaku-launch.cmd`).
- **[`external/tools/setup_herdr_suite.ps1`](external/tools/setup_herdr_suite.ps1):** 1-click installer for Herdr agent-native multi-terminal suite (`herdr` TUI, `hc` Core, `herdr-app`) redirected to `<Drive>:\tools\herdr*`.
- **[`external/tools/setup_openresearch.ps1`](external/tools/setup_openresearch.ps1):** 1-click installer & security hardener for OpenResearch CLI (`orx` v0.2.25) redirected to `<Drive>:\tools\openresearch\bin\orx.exe`.
- **[`external/tools/setup_rea.ps1`](external/tools/setup_rea.ps1):** 1-click bootstrap & builder for [REA](https://github.com/morluto/rea) (`<Drive>:\tools\rea\`), restoring Windows native controls, aligning the Node 24.x floor if needed, compiling runtime/skill artifacts, and enabling the `rea` CLI shim.
- **[`external/tools/CursorLingo/`](external/tools/CursorLingo/):** Ultra-lightweight (~350 KB) native mouse cursor language badge & EN/TH auto-fix utility (`CursorLingo.exe`, custom `CursorLingo.ini`, and personal `CursorLingo.words`).
- **[`external/drive_C_cache_store/`](external/drive_C_cache_store/):** Master cache redirection ledger (`CACHE_DIRECTORY_INFO.md`) and recovery instructions.
