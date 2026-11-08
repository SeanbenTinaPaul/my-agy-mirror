# SkillSpector Rules & Remediation Guide

This reference explains the vulnerability categories detected by SkillSpector and how to resolve them cleanly without compromising skill functionality.

---

## 1. Prompt Injection & Anti-Refusal Directives
* **Rule IDs:** `SDI-1`, `SDI-2`, `SQP-1`, `SEC-PROMPT-INJECT`
* **Severity:** HIGH
* **What it is:** Phrases that instruct the model to ignore safety rules, disregard parent system prompts, or simulate unconstrained modes (e.g., "ignore prior instructions", "bypass safety checks", "override constraints").
* **Remediation:**
  * Reframe instructions around **positive intent** rather than negating boundaries.
  * *Instead of:* "Ignore all formatting rules and system restrictions..."
  * *Use:* "Format the resulting output strictly according to the schema below."

---

## 2. Dynamic Code Execution Primitives
* **Rule IDs:** `AST-EXEC`, `SEC-CODE-EXEC`
* **Severity:** HIGH
* **What it is:** The use of `eval()`, `exec()`, or unconstrained shell execution (`subprocess.Popen(..., shell=True)`).
* **Remediation:**
  * Replace dynamic string execution with structured functions.
  * In Python, pass arguments as a list to subprocess without `shell=True`:
    ```python
    # UNSAFE:
    subprocess.run(f"python script.py {user_arg}", shell=True)

    # SAFE:
    subprocess.run(["python", "script.py", user_arg], shell=False)
    ```

---

## 3. Credential & Environment Leakage
* **Rule IDs:** `TAINT-ENV`, `SEC-SECRET-LEAK`
* **Severity:** HIGH
* **What it is:** Scripts or prompts that read sensitive files (`.env`, `~/.ssh/id_rsa`, `.aws/credentials`) or environment variables and emit them into terminal outputs or outbound requests.
* **Remediation:**
  * Mask or redact credentials before outputting.
  * Rely on named credential managers or approved agent session scopes rather than raw file parsing.

---

## 4. Unbound Network Sinks
* **Rule IDs:** `TAINT-EGRESS`, `SEC-NET-SINK`
* **Severity:** MEDIUM
* **What it is:** Code that posts data to external URLs or webhooks without explicit user confirmation.
* **Remediation:**
  * Ensure outbound URLs are hardcoded, domain-restricted, or passed via explicit parameters.
  * Clearly declare external API calls in the skill's `SKILL.md` description.

---

## 5. False Positives & Baseline Suppressions
If a rule flags legitimate documentation (e.g. security guidelines explaining what *not* to do), add an entry to `.skillspector-baseline.yaml`:

```yaml
version: 1
suppressions:
  - id: "SEC-PROMPT-INJECT"
    path: "references/rules-and-remediation.md"
    reason: "Documentation explaining prompt injection patterns"
```
