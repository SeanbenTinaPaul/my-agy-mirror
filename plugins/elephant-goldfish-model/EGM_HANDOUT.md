# Elephant-Goldfish Model (EGM) — Agent Handout & Quickstart

> **Role & Purpose:** This handout is a compact, high-density reference for AI coding agents (Antigravity, Claude Code, Codex) and human engineers. It details how to trigger, orchestrate, and interpret EGM design and review workflows without unnecessary overhead.

---

## 1. Core Operating Invariant (When to Use vs. Skip)

```text
               Is this task a small bug fix, script, or localized edit?
                                  │
                  ┌───────────────┴───────────────┐
                 YES                              NO
                  │                               │
                  ▼                               ▼
       ❌ DO NOT TRIGGER EGM              Does it involve:
       Use standard, fast workflows;       • Multi-component architecture?
       EGM will waste time & tokens.       • New public API contracts?
                                           • High-blast-radius system changes?
                                                  │
                                  ┌───────────────┴───────────────┐
                                 YES                              NO
                                  │                               │
                                  ▼                               ▼
                         ✅ TRIGGER EGM               Use standard planning
                         Follow Workflow below.       (/plan or grilling).
```

---

## 2. The Metaphor & Agent Responsibilities

| Role | Context Depth | Mandate & Behavior |
| :--- | :--- | :--- |
| **🐘 The Elephant** (Primary Agent) | **Full / Deep Context** | Maps the codebase, holds project history and goals, explores trade-offs with the user, and authors the technical spec. |
| **🐠 The Goldfish** (Review Subagents) | **Zero Context** | Ephemeral subagents spawned with **zero chat history**. Reads *only* the written design document. Finds unstated assumptions, broken invariants, and comprehension gaps. |
| **🧑‍💻 The Human** | **Owner / Arbiter** | Retains all decision authority. Approves design trade-offs and authorizes implementation. |

---

## 3. Trigger Commands Reference

In Antigravity (`agy`) and Claude Code, use the slash commands below (both unprefixed and `/egm:` prefixed work):

| Stage | Command | Inputs | Output Artifact |
| :--- | :--- | :--- | :--- |
| **1. Brainstorm** | `/egm-brainstorm <feature idea>` | High-level goal or problem statement | `concepts_brief.md` |
| **2. Draft** | `/egm-draft` | References `concepts_brief.md` or notes | `design_draft.md` |
| **3. Review** | `/egm-review <path_to_draft>` | Path to markdown design draft | `zoom_out_report.md`, `critic_report.md`, etc. |
| **4. Resolve** | `/egm-resolve` | Review findings + design draft | Updated design draft + accepted trade-offs |
| **5. Drift Audit** | `/egm-drift-report` | Checked-in docs vs. current code | `drift_report.md` |

---

## 4. The 5-Stage Goldfish Review Protocol (`/egm-review`)

When running `/egm-review <path_to_draft>`, the orchestrator guides the document through 5 specialized gates:

```mermaid
flowchart LR
    S5["Stage 5: Initial Zoom Out<br/>(Skeptical Architect)"] --> S6["Stage 6: Comprehension Test<br/>(Naive Reader / 0-Context)"]
    S6 --> S7["Stage 7: Critic Review<br/>(Design, Structure, Style)"]
    S7 --> S8["Stage 8: Intermediate Zoom Out<br/>(Re-check Direction)"]
    S8 --> S9["Stage 9: Implementation Readiness<br/>(Files, Diffs, Test Sanity)"]
```

### Review Presets
When invoking `/egm-review`, the agent will prompt for (or accept via parameter) one of 4 presets:
1. **Interactive Review:** Step-by-step through all 5 stages with human checkpoints between stages.
2. **Consolidated Report (Uninterrupted):** Runs all 5 stages without stopping; aggregates findings into `consolidated_review_report.md`.
3. **Feature Spec Only:** Runs Stages 5 → 8 (evaluates high-level design; skips implementation checklist).
4. **Implementation Plan Only:** Jumps directly to Stage 9 (verifies file paths, diff blast radius, and verification steps).

---

## 5. Critical Execution Rules for Subagents

When acting as an **Elephant** or spawning a **Goldfish Reviewer**, you **MUST** adhere to these strict invariants:

1. **Artifact-First Delivery (Strict):**
   - Never dump lengthy specs, draft sections, or review findings directly into chat.
   - Always write deliverables to disk (`docs/designs/<feature>.md` or conversation artifacts) and provide concise chat links to the files.
2. **Ruthless Anti-Sycophancy (No Glazing):**
   - Banned words: `great`, `brilliant`, `smart`, `correct`, `perfect`, `excellent`, `spot-on`.
   - Never praise the user's idea. Compliments without substance are noise.
   - Lead immediately with what is missing, risky, or overengineered.
3. **No Fluff or Promotional Adjectives:**
   - Banned descriptors: `seamless`, `seamlessly`, `robust`, `blazingly fast`, `effortlessly`, `drastically`, `obviously`.
   - State concrete technical mechanisms (e.g., instead of "robust error handling", state "catches `IOError` and retries up to 3 times with exponential backoff").
4. **Zero-Context Isolation for Reviewers:**
   - A Goldfish review is invalid if run in the same context window as the drafting conversation.
   - Always spawn isolated subagents (using `invoke_subagent` in Antigravity) passing *only* the design doc path and relevant standards.

---

## 6. Fast End-to-End Checklist for Agents

```text
1. [User requests complex feature] → verify: Does this warrant formal design? (If not, proceed with standard coding).
2. [Drafting phase]                 → action: Run /egm-draft to generate docs/designs/<feature>_draft.md.
3. [Review phase]                   → action: Run /egm-review docs/designs/<feature>_draft.md.
4. [Remediation phase]              → action: Run /egm-resolve to address blockers and major concerns.
5. [Approval & Implementation]      → action: Once approved by user, switch to surgical code edits (Karpathy Guidelines).
```

---

## 7. Storage & Environment Locations

* **Cloned Source & Skills:** `E:\tools\plugins\elephant-goldfish-model`
* **Junction (Antigravity Discovery):** `C:\Users\USER\.gemini\config\plugins\elephant-goldfish-model`
* **Configuration Registration:** Enabled in `C:\Users\USER\.gemini\config\config.json`
* **Upstream Docs:** [https://egm.dev](https://egm.dev) · [GitHub Repo](https://github.com/google/elephant-goldfish-model)
