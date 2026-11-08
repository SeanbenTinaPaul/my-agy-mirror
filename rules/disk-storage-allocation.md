---
name: disk-storage-allocation
description: Directs tool installations, virtual environments, caches, and large workspaces to secondary drives (E: on this Lenovo machine, D: on others) to protect limited C: drive capacity.
trigger: always_on
---

# Disk Storage & Tool Installation Guidelines

## Core Directive: Preserve C: Drive Space
Drive `C:` has strictly limited capacity and must be protected from bloat. Do not install non-essential tools, virtual environments, large dependencies, or caches to `C:` unless technically unavoidable.

## Secondary Drive Selection
- **This Machine (Lenovo):** Default to drive **`E:`** for all tools, CLI utilities, Python virtual environments (`.venv`), package repositories, and project workspaces.
- **Other Machines:** Default to drive **`D:`** (or the respective secondary data drive).

## When C: is Permitted
Only use `C:` when:
1. The tool is an OS/system-level component with an unavoidable hardcoded path requirement (e.g., standard Windows binaries, core system runtime).
2. The installer or software strictly lacks relocation support and cannot operate outside `C:`.

## Cache & Package Discipline
- **Central Cache Registry (`E:\drive_C_cache_store`):**
  - Designated lightweight informational tracking registry for all caches relocated from `C:` to `E:`.
  - Holds `CACHE_DIRECTORY_INFO.md` and `cache_directory_info.txt` mapping tool cache paths, configuration methods, and recovery steps if drive connections detach.
  - **Do NOT store heavy cache payloads in `E:\drive_C_cache_store`**; keep it purely as an information ledger.
- **Python / Pip:** Place environments on `E:\` (or `D:\`). Configured with `E:\pip-cache` via `pip.ini` (`cache-dir = E:\pip-cache`) and `PIP_CACHE_DIR` to prevent caching wheels in `%LOCALAPPDATA%\pip\cache`.
- **Package Managers (NPM / Bun / UV / Cargo):** Ensure package stores and caches target `E:\` (or `D:\`). NPM uses `E:\npm-cache` (`NPM_CONFIG_CACHE`), UV uses `E:\uv\cache` (`UV_CACHE_DIR`).
- **Security Tools / Utilities:** Placed in `E:\tools\sysinternals` (`sigcheck`, `socket`, `guard`/`repo-guard`, `skillspector`).
- **AI Models & Datasets:** Never download models (Ollama, Hugging Face, GGUF, weights) or heavy datasets to `C:`. Always allocate them on `E:` (or `D:`). Hugging Face uses `E:\Download_hub\hf_cache` (`HF_HOME`).
