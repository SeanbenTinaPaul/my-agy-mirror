---
name: colab-mcp-operator
description: >-
  Universal Google Colab MCP operating runbook and cross-agent handoff protocol.
  Use whenever connecting to Google Colab via the global `colab-mcp` server,
  running or debugging ML/OCR/agentic workflows on Colab GPUs/TPUs, passing an
  active Colab session between chats or subagents, or recovering from stale
  `colab-mcp` browser connections.
---

# Colab MCP Operator

Central runbook for driving Google Colab through the global `colab-mcp` server (`googlecolab/colab-mcp`) across any workspace, agent surface, subagent, or chat.

## 1. Global Setup & Security Boundary

- **Global registration:** Server `"colab-mcp"` (`E:\uv\tools\colab-mcp\Scripts\colab-mcp.exe`, `timeoutSeconds: 300`) in `C:\Users\USER\.gemini\config\mcp_config.json` is shared across Antigravity CLI (`agy`), Antigravity App, and Antigravity IDE (`sync-agy-harness.ps1` maps `E:\` <-> `D:\` across rigs).
- **Local-only security boundary:** `colab-mcp` binds `127.0.0.1` only, restricts `Origin` to `colab.research.google.com` / `colab.google.com`, authenticates via per-process ephemeral token, and requires zero `gcloud` or `cloud-platform` credentials on disk.
- **No public exposure:** Never launch unauthenticated public tunnels (`ngrok`, `localtunnel`, or `--host 0.0.0.0` without auth) inside a Colab VM.
- **Credit protection:** Confirm with the user before starting heavy GPU/TPU workloads or multi-hour runs, and always remind the user to click **Runtime -> Disconnect and delete runtime** when finished.

## 2. Connect & Project Bootstrap Protocol

1. **Select runtime in Chrome first:** Ask the user to open Google Colab in Chrome and select the target hardware (`T4` / `L4` / `A100` / TPU) before connecting; `colab-mcp` does not assign GPU types programmatically.
2. **Bridge session:** Call `open_colab_browser_connection` (waits up to 60s) to unlock the notebook tools (`add_code_cell`, `add_text_cell`, `update_cell`, `delete_cell`, `move_cell`, `run_code_cell`, `get_cells`) via `notifications/tools/list_changed`.
3. **Attach to an existing notebook (optional):** `open_colab_browser_connection` opens a scratch `empty.ipynb` by default. To target an existing notebook instead, copy `#mcpProxyToken=...&mcpProxyPort=...` from the opened URL and use `Ctrl+Shift+P` -> connect to local MCP in the target Colab tab.
4. **Code vs. weights split (zero duplicate downloads):**
   - Pull source code from GitHub into `/content/<project>` (`git clone` / `git pull`).
   - Mount Google Drive once interactively for large cached models/datasets:
     ```python
     from google.colab import drive
     drive.mount('/content/drive')
     ```
     Access weights under `/content/drive/MyDrive/<models_root>`.

## 3. Quota-Safe Execution & Live Observation

- **Chrome is the live monitor (0 Antigravity quota):** Watch execution spinners, live stdout, and charts directly in Chrome instead of polling from the agent.
- **Never tight-poll `get_cells`:** Calling `get_cells` returns cell source and captured outputs across the notebook and inflates token replay on every agent turn.
- **Keep cell output terse:** Redirect verbose `tqdm` bars, `pip` output, server logs, and batch OCR/training traces to `/content/logs/<job>.log` and print only compact milestone summaries to cell stdout.
- **Sparse long-job monitoring:** For runs longer than 3 minutes, wait for the user's cue from Chrome or schedule sparse checks (every 15–20 minutes) via one small probe cell running:
  ```bash
  tail -n 30 /content/logs/<job>.log && nvidia-smi --query-gpu=utilization.gpu,memory.used,memory.total --format=csv,noheader
  ```
- **Context hygiene:** Run `/compact` or start a clean chat between major experiment stages so each `run_code_cell` round-trip stays small.

## 4. Universal Cross-Agent Handoff Protocol

Use [references/HANDOFF_TEMPLATE.md](./references/HANDOFF_TEMPLATE.md) whenever transferring an active Colab session to another chat, subagent, or project workflow.

- **Outgoing agent (before handoff):** Produce a filled **Colab Handoff Packet** (repo/commit, Colab notebook URL & GPU tier, Drive mount & model root, active background PIDs/ports/logs, compact cell-ID map, last verified result, next action, and credit status). Save to `<project>/.agents/colab_handoff.md` (gitignored/scratch) or embed directly in the delegation prompt.
- **Incoming agent (first action):** Read the Handoff Packet **before** calling `get_cells` or `run_code_cell`. Verify/re-open the browser bridge (`open_colab_browser_connection`), then run one compact sanity cell checking `/content/<project>` (`git rev-parse --short HEAD`), `/content/drive` mount, GPU VRAM (`nvidia-smi`), and `tail -n 20` of any active log before touching cells.

## 5. Windows Troubleshooting (`colab-mcp#100` Stale Port Recovery)

If Chrome shows `"Disconnected from the local Colab MCP server"` or `open_colab_browser_connection` times out after 60s:

1. Inspect orphaned `colab-mcp.exe` processes using [scripts/cleanup_stale_colab_mcp.ps1](./scripts/cleanup_stale_colab_mcp.ps1) (dry-run list first, then `-Kill`):
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\USER\.gemini\config\skills\colab-mcp-operator\scripts\cleanup_stale_colab_mcp.ps1"
   ```
2. Reload MCP in Antigravity (`/mcp` in `agy` CLI; Restart `colab-mcp` in App/IDE).
3. Re-run `open_colab_browser_connection` (if Chrome still dials a cached stale port, reload the Colab tab or clear `colab.research.google.com` site data).
