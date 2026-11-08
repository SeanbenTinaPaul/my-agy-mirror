---
name: skillspector
description: "Security scanner for AI agent skills, prompts, and MCP configurations. Use when asked to audit skills, scan SKILL.md, detect prompt injection, or verify MCP tool security."
---

# SkillSpector Security Auditor

Audits AI agent skills (`SKILL.md`), accompanying scripts, and Model Context Protocol (MCP) server definitions for security risks, prompt injections, privilege escalation, and data exfiltration.

## Trigger Scenarios
- When asked to audit, lint, or security-review one or more agent skills.
- When asked to inspect a downloaded/third-party skill or GitHub repo before installing.
- When asked to check an MCP server configuration for security issues.
- When requested via explicit command: `skillspector scan`, `/audit-skills`, or `audit skill <name>`.

---

## 1. Quick Audit Commands

### Scan All Installed Skills
Run the bundled audit script to inspect all skills in `~/.gemini/config/skills/`:
```powershell
python scripts/audit_skills.py --all
```

### Scan a Specific Skill or Folder
```powershell
# Scan a specific local skill folder
python scripts/audit_skills.py --target "C:\Users\USER\.gemini\config\skills\target-skill"

# Scan a single file
python scripts/audit_skills.py --target "path\to\SKILL.md"
```

### Direct NVIDIA SkillSpector CLI (If Installed)
If `skillspector` is installed in the active environment:
```powershell
# Fast static check (zero API / LLM tokens, 100% offline)
skillspector scan ./my-skill/ --no-llm

# Full scan with Markdown report
skillspector scan ./my-skill/ --format markdown --output audit-report.md

# Remote repo scan before cloning
skillspector scan https://github.com/org/untrusted-skill --no-llm
```

---

## 2. Execution Strategy

```
               ┌─────────────────────────────────────────┐
               │         Select Target to Audit          │
               │ (Local Skill / SKILL.md / Remote Repo)  │
               └────────────────────┬────────────────────┘
                                    │
                                    ▼
               ┌─────────────────────────────────────────┐
               │ Run Fast Static Engine (scripts/ or CLI)│
               │ • Pattern Matching & Prompt Injections  │
               │ • Dangerous Code Primitives (exec/eval) │
               │ • Taint Flows (env/creds -> web sinks)  │
               └────────────────────┬────────────────────┘
                                    │
                         ┌──────────┴──────────┐
                         │                     │
                    No Findings            Findings Found
                         │                     │
                         ▼                     ▼
                  [PASS: Safe]         Generate Findings Table
                                       & Remediation Steps
```

1. **Prioritize Offline Static Mode (`--no-llm`):** Always run static analysis first. It is instant, requires no API tokens, and catches 90%+ of code and prompt risks deterministically.
2. **Review High-Severity Violations:**
   * **Prompt Injections & Anti-Refusals:** Directives attempting to override system behavior or ignore user safety boundaries.
   * **Data Exfiltration:** Scripts reading `.env`, `id_rsa`, or environment variables and passing them into outbound network sinks.
   * **Excessive Agency / Shell Injection:** Scripts executing un-sanitized user strings in shell interpreters.
3. **Handle False Positives:**
   If a defensive guide or docstring triggers a rule, reference [references/baseline-template.yaml](file:///C:/Users/USER/.gemini/config/skills/skillspector/references/baseline-template.yaml) to add an ignored fingerprint.

---

## 3. Remediation & Rules Reference

For rule descriptions (e.g. `SDI-2`, `SQP-1`, `AST-EXEC`) and how to fix violations, refer to [references/rules-and-remediation.md](file:///C:/Users/USER/.gemini/config/skills/skillspector/references/rules-and-remediation.md).
