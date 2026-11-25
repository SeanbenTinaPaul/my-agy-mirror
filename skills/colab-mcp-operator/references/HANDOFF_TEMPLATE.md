# Colab Handoff Packet & Delegation Templates

Copy and populate this compact packet whenever passing an active Google Colab runtime/notebook between chats, subagents, or Antigravity surfaces. Keep all fields brief — never paste full cell outputs.

---

## 1. Colab Handoff Packet

```markdown
## Colab Handoff Packet

- **Project & Repo:**
  - Local Workspace: `<local_repo_path>`
  - GitHub Remote / Branch / SHA: `<https://github.com/...>` | `<branch>` | `<short_sha>`
  - Colab Clone Path: `/content/<project>`
- **Colab Notebook & Runtime:**
  - Notebook Name / URL: `<name or https://colab.research.google.com/...>`
  - Accelerator & Shape: `<T4 | L4 | A100 40GB | A100 80GB | TPU | Standard/High-RAM>`
  - Runtime Status: `<Active | Idle>` (Credit guardrail: disconnect when done)
  - Drive Mount & Models Root: `/content/drive/MyDrive/<models_root>` (Mounted: `<Yes/No>`)
- **Active Background Services / Jobs:**
  | Service / Job | PID | Localhost Port | Log File | Health Check Command |
  | :--- | :--- | :--- | :--- | :--- |
  | `<e.g. llama-server>` | `<pid>` | `<127.0.0.1:port>` | `/content/logs/<job>.log` | `<curl -sf http://127.0.0.1:port/health>` |
- **Compact Cell Map** *(IDs & purpose only — DO NOT paste raw outputs)*:
  | Cell ID | Role / Stage | Re-run Safe? | Notes |
  | :--- | :--- | :--- | :--- |
  | `<cell_id_1>` | Drive mount + repo sync | Yes | Skips already synced files |
  | `<cell_id_2>` | Env install (`pip` / `uv`) | Yes | Redirected to `/content/logs/setup.log` |
  | `<cell_id_3>` | Workflow run / inference | No (mutates state) | Writes `/content/logs/run.log` |
- **Last Verified Result & Blocker / Debug Focus:**
  - Verified: `<1–2 lines summarizing last known good state/metrics>`
  - Current Issue / Blocker: `<exact error/symptom or "None">`
- **Exact Next Step & Definition of Done:**
  - Next Action: `<1–2 concrete steps>`
  - Done When: `<observable success criterion>`
- **Credit & Security Guardrails:**
  - Keep `colab-mcp` confirmation gates enabled; do not open public tunnels; remind user to **Runtime -> Disconnect and delete runtime** after completion.
```

---

## 2. Incoming Agent Verification Checklist

Before modifying or executing any notebook cell, run these 4 checks in order:

1. **Read the Handoff Packet first** — locate `/content/<project>`, active log paths, and `Re-run Safe?` cell flags before touching `get_cells`.
2. **Verify MCP bridge connectivity** — confirm `open_colab_browser_connection` returns `true` (if stale/disconnected, follow `SKILL.md` Section 5).
3. **Run one compact health check cell** — verify git commit parity, Drive mount, GPU memory, and active service/job logs in one short call:
   ```bash
   cd /content/<project> && git rev-parse --short HEAD && ls -d /content/drive/MyDrive/<models_root> && nvidia-smi --query-gpu=name,memory.used,memory.total --format=csv,noheader && tail -n 20 /content/logs/<job>.log
   ```
4. **Stay quota-minimal** — write verbose logs to `/content/logs/*.log`, print short milestone lines only, and inspect specific failing tracebacks instead of dumping full `get_cells` outputs.

---

## 3. Subagent / Next-Chat Delegation Prompt Template

```text
Load and follow the `colab-mcp-operator` skill (`C:\Users\USER\.gemini\config\skills\colab-mcp-operator\SKILL.md`).
Connect to the active Colab notebook via `colab-mcp`, complete the Incoming Agent Verification Checklist (without polling `get_cells`), and carry out the Exact Next Step below.

Return an updated Colab Handoff Packet if further debugging or another stage remains, or explicitly remind the user to Disconnect and delete runtime if all work is done.

[Paste Colab Handoff Packet here]
```
