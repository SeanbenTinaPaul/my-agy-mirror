---
name: openresearch-cli
description: Use the `orx` CLI to run local OpenResearch research workflows from a terminal — search academic literature (alphaXiv, bioRxiv, PubMed, OpenAlex), fetch papers, create experiment branches, and inspect logs.
---

# OpenResearch CLI (`orx`)

`orx` is the local-first research engine developed by alphaXiv.

> [!IMPORTANT]
> **Hardened Operational Discipline:**
> - Never execute unattended autonomous runs that strip permission prompts (`--dangerously-skip-permissions`). Always maintain human-in-the-loop review.
> - Telemetry is permanently disabled via `orx telemetry off` and `OPENRESEARCH_CLI_DISABLE_UPDATE=1`.
> - All binaries and experiment worktrees live on secondary storage (`E:\` on Lenovo, `D:\` on Desktop Workstation).

## Command Quick-Reference

### Literature & Papers (No Login Required)
Use before web search for academic and scientific queries:
| Command | What it does |
|---|---|
| `orx discover keyword "<query>"` | Full-text retrieval across alphaXiv papers with match snippets. |
| `orx discover embedding "<query>"` | Semantic embedding retrieval on alphaXiv. |
| `orx discover openalex "<query>"` | Cross-disciplinary search over the OpenAlex scholarly graph. |
| `orx discover biorxiv "<query>"` | Search bioRxiv preprints through OpenAlex's index. |
| `orx discover pubmed "<query>"` | Search PubMed biomedical literature via NCBI E-utilities. |
| `orx paper <id\|url> [--full]` | Fetch paper details: alphaXiv report with automatic full-text fallback (`--full` forces raw text), or OpenAlex/bioRxiv/PubMed metadata. |

### Discover & Status (Local Project Store)
| Command | What it does |
|---|---|
| `orx projects [--json]` | List local research projects. |
| `orx project view <projectId>` | Inspect a local project's details and experiment tree. |
| `orx runs <projectId> [--experiment <id>]` | List experiment runs, newest first. |
| `orx logs <runId>` | Locate and preview run output logs. |

### Dashboard & Server
| Command | What it does |
|---|---|
| `orx up` | Start local dashboard at `http://127.0.0.1:4791`. Bound only to localhost. |
| `orx telemetry off` | Turn off all usage analytics and background reports. |
| `orx skill [name]` | Read bundled OpenResearch module guides. |
