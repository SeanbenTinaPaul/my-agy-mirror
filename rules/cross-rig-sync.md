---
name: cross-rig-sync
description: Cross-rig synchronization policy between Lenovo Laptop (E:\my-agy-skills) and Desktop Workstation (D:\my-agy-mirror). Enforces mirroring and synchronizing harness tools, skills, rules, and configs.
trigger: always_on
---

# Cross-Rig Synchronization Policy (Lenovo Laptop ↔ Desktop Workstation)

## 1. Dual-Rig Environment Topology
- **Rig 1 (Lenovo Laptop):** Low-power portable machine, primary AGY harness authoring rig.
  - Secondary Drive: **`E:`**
  - Synchronization Mirror: **`E:\my-agy-skills`** (`https://github.com/SeanbenTinaPaul/my-agy-mirror.git`)
  - Global AGY Config: `C:\Users\USER\.gemini\config\`
- **Rig 2 (Desktop Workstation):** Resource-bulky compute powerhouse (large local models, heavy workloads).
  - Secondary Drive: **`D:`**
  - Synchronization Mirror: **`D:\my-agy-mirror`** (or `D:\my-agy-skills`)
  - Global AGY Config: `$HOME\.gemini\config\`

## 2. Synchronization Trigger Directive
Whenever performing ANY modification, creation, or update to the AGY harness or tooling:
1. **Components in Scope:**
   - Skills (`~/.gemini/config/skills/` ↔ `skills/`)
   - Rules (`~/.gemini/config/rules/` ↔ `rules/`)
   - Plugins (`~/.gemini/config/plugins/` ↔ `plugins/`)
   - Lifecycle Hooks (`~/.gemini/config/hooks.json` ↔ `config/hooks.json`)
   - MCP Servers (`~/.gemini/config/mcp_config.json` ↔ `config/mcp_config.json`)
   - Secondary Tools (`external/` ↔ `<Drive>:\harness2`, `<Drive>:\tools\...`)
   - On-Demand Packs (`on-demand/`)
2. **Mandatory Sync Workflow:**
   - **Update Mirror:** Copy/mirror the modified or newly created files directly to `E:\my-agy-skills\` (or `D:\my-agy-mirror\`).
   - **Commit & Push:** Prompt or commit changes to git (`git add`, `git commit`, `git push origin main`).
   - **Synchronize Target Rig:** Remind or run `sync-agy-harness.ps1` on the other rig (`-Drive D:` for Desktop Workstation, `-Drive E:` for Lenovo Laptop).

## 3. Path & Storage Discipline
- Follow `disk-storage-allocation.md`: never install heavy dependencies, venvs, or caches on `C:`.
- Maintain path adaptability: `sync-agy-harness.ps1` dynamically rewrites `E:\` ↔ `D:\` and user profiles across rigs.
