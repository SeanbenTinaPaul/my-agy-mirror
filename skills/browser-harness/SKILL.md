---
name: browser-harness
description: "Automate authenticated web tasks using an isolated Chrome profile and browser-harness. Use when logging into SaaS dashboards, solving 2FA, scraping protected web pages, or when invoking /darkside, darkside, /whiteside, or whiteside (which control ONLY the browser-harness Chrome window positioning, never general desktop GUIs or programming UI themes)."
---

# Browser Harness (Occasional Authenticated Web Automation)

Enables browser automation for tasks requiring pre-authenticated user sessions (SaaS dashboards, internal portals, invoice downloading, or sites behind CAPTCHAs/Cloudflare) using a dedicated, isolated Chrome profile.

---

## 1. Golden Rule: The Dedicated Agent Profile

To protect personal passwords, banking, and sensitive accounts, **never connect to your everyday personal Chrome instance**. 

This skill enforces a dedicated profile (`C:\Users\USER\agent-chrome-profile`) that preserves work/SaaS logins across sessions without touching your personal browser data.

---

## 2. Quick Workflow

### Step 1: Launch the Agent Chrome Profile (or Discover Port)

**Standard Agent Profile (Dedicated Port 9333):**
* **Casual / Desktop 1-Click:** Double-click **`Agent Chrome`** on your Desktop (or `Stop Agent Chrome`).
* **Terminal Command (Anywhere in CLI via PATH):**
  ```cmd
  agent-chrome
  ```
  *(To stop: `stop-agent-chrome`)*
* **Original Canonical Path (Failsafe Fallback if Desktop / GUI is down):**
  ```cmd
  cmd.exe /c "C:\Users\USER\.gemini\config\skills\browser-harness\scripts\launch_agent_chrome.bat"
  ```
* Chrome opens with an orange/independent profile bound to remote debugging port `9333` (port `9222` is reserved/occupied by Lenovo Vantage on this machine).
* **One-time step for the user:** Navigate to the target website (e.g., your SaaS or portal) and log in / complete 2FA once. The session cookies will be stored safely in this agent profile for future runs.

**Connecting to Existing / Manual Chrome Instance:**
If attaching to an already running Chrome or using Chrome's built-in remote debugging feature:
1. Open `chrome://inspect/#remote-debugging` in Chrome.
2. Check the active debugging endpoint banner: `Server running at: http://127.0.0.1:<port>`.
3. Provide that port to the browser-harness connection script (`python run_task.py --port <port>`).

### Step 2: Run Automation Tasks

**Tier 1: Fast / Deterministic Tasks (browser-harness default)**
Execute via global CLI or canonical script:
```powershell
agent-task --url "https://target-portal.com" --action "download_invoices"
# Or canonical path:
python "C:\Users\USER\.gemini\config\skills\browser-harness\scripts\run_task.py" --url "https://target-portal.com" --action "download_invoices"
```

**Tier 2: Visual Fallback for Messy / Unknown UIs (browser-use)**
When a target page has obfuscated DOM, canvas elements, or requires autonomous visual navigation (Set-of-Marks):
```powershell
# Fast global command:
agent-task --vision "Search for product and export specifications"

# Or batch wrapper / canonical path:
cmd.exe /c "C:\Users\USER\.gemini\config\skills\browser-harness\scripts\run_vision_agent.bat" --task "Search for product and export specifications"

# Or via run_task.py:
python "C:\Users\USER\.gemini\config\skills\browser-harness\scripts\run_task.py" --vision "Search for product and export specifications"

# To force local Ollama VLM only ($0 API cost, requires GPU VRAM):
cmd.exe /c "C:\Users\USER\.gemini\config\skills\browser-harness\scripts\run_vision_agent.bat" --task "..." --local
```

### Step 3: Shut Down When Finished
When the session is complete, terminate the debugging instance to release the port:
```cmd
cmd.exe /c "C:\Users\USER\.gemini\config\skills\browser-harness\scripts\stop_agent_chrome.bat"
```

---

## 4. DLD Moodle LMS Automation & Chrome Auto-Approver

For Moodle course automation (`https://e-learning.dld.go.th/moodle/`):
- **Detailed Playbook:** See [moodle_dld_playbook.md](file:///C:/Users/USER/.gemini/config/skills/browser-harness/references/moodle_dld_playbook.md).
- **Quiz Submission Sequence:**
  1. Attempt page: Click `<input type="submit" name="next" value="Finish attempt ...">`
  2. Summary page: Click `<input type="submit" value="ส่งคำตอบแล้วสิ้นสุดการทำแบบทดสอบ">`
  3. Modal dialog: Click `<input type="button" id^="id_yuiconfirmyes" value="ส่งคำตอบแล้วสิ้นสุดการทำแบบทดสอบ">`
  4. Review page: Click `<a class="mod_quiz-next-nav">Finish review</a>`
- **EP Progression:** All video clips and URL activities must be completed sequentially EP-by-EP.
- **Windows Auto-Approval:** The `"Allow remote debugging?"` Chrome dialog is auto-approved via native Win32/MSAA in `windows.py` without requiring manual user intervention.

---

## 5. Window Positioning: Darkside Mode (`/darkside`) vs. Whiteside Mode (`/whiteside`)

> [!IMPORTANT]
> **Strict Scope — Controlled Chrome Browser ONLY (Not General GUI or Programming UI):**
> - **`/darkside` (or `darkside`) and `/whiteside` (or `whiteside`) apply EXCLUSIVELY to the Chrome browser instance controlled by `browser-harness` (`agent-chrome` / CDP-attached Chrome).**
> - **Never misinterpret them** as instructions for arbitrary desktop GUI software (Win32/WPF/Electron apps, IDEs, terminals) or as programming/frontend UI color themes (CSS dark mode / light mode).
> - **Why Darkside Exists:** Due to limited desktop display space, invoking `/darkside` moves the controlled Chrome window offscreen to omit desktop-display workspace interference (preventing window popups, screen occlusion, and focus stealing). This allows the user to smoothly continue other desktop routines simultaneously alongside `browser-harness` execution.

Depending on whether you want zero-interference background execution or live visual observation of the controlled Chrome browser, two window positioning modes are supported:

### A. Darkside Mode (`/darkside` — Offscreen Stealth Bounding for Controlled Chrome)
* **Trigger Shorthand:** `/darkside` or `darkside`
* **Target:** Only the `browser-harness` controlled Chrome browser window.
* **Coordinates:** Offscreen at `(-32000, -32000)` using `0x0014` flags (`SWP_NOZORDER | SWP_NOACTIVATE`).
* **Purpose & Use Case:** Eliminates desktop-display workspace interference when display space is limited. The user can comfortably run other desktop routines and applications without Chrome covering the screen, flashing popups, or stealing window focus.
* **Advantage Over Headless:** Runs real interactive GUI Chrome (GPU acceleration, extensions, session cookies) while avoiding anti-bot/Cloudflare headless triggers.
* **Fallback Guarantee:** Safely returns to normal bounding `(0, 0)` upon task completion or unexpected error.

### B. Whiteside Mode (`/whiteside` — Usual Visible `(0, 0)` Bounding for Controlled Chrome)
* **Trigger Shorthand:** `/whiteside` or `whiteside`
* **Target:** Only the `browser-harness` controlled Chrome browser window.
* **Coordinates:** Onscreen at usual `(0, 0)` bounding (or user-specified coordinates).
* **Purpose & Use Case:** Restores or keeps the controlled Chrome browser window onscreen for live visual observation, human-in-the-loop inspection, screen demos, and interactive debugging.

---

### Quick Commands & Usage:

**1. Fast Global CLI:**
```powershell
# Move to darkside (-32000, -32000):
browser-harness win-darkside

# Move / stay on whiteside (usual 0,0 position):
browser-harness win-whiteside
# Or restore from darkside to (0,0):
browser-harness win-darkside --restore
```

**2. 1-Click Task Runner:**
```powershell
# Stealth background execution:
agent-task --darkside --url "https://target-portal.com"

# Live visual inspection at usual (0,0):
agent-task --whiteside --url "https://target-portal.com"
```

**3. Programmatic Python Automation:**
```python
# Darkside Scope (stealth execution, auto-fallback to (0,0)):
from browser_harness.windows import darkside_scope

with darkside_scope():
    print("Working in darkside...")
    # Your automation tasks...

# Whiteside Scope (stay on usual (0,0) position):
from browser_harness.windows import whiteside_scope

with whiteside_scope():
    print("Working visibly in whiteside at (0, 0)...")
    # Your automation tasks...

# Or direct functions:
from browser_harness.windows import move_to_darkside, move_to_whiteside

move_to_darkside()     # offscreen (-32000, -32000)
move_to_whiteside()    # visible at (0, 0)
```

---

## 6. Troubleshooting & Darkside Caveats

### 1. Eliminating Window Swapping (Continuous Darkside)
* **Symptom:** Browser window repeatedly flashes or bounces back and forth between `(-32000, -32000)` and visible bounds `(0, 0)`.
* **Cause:** Wrapping individual sub-tasks or commands in separate `darkside_scope()` blocks causes Chrome to restore to `(0, 0)` between steps.
* **Fix:** Lock Chrome in Darkside at the start of multi-step pipelines and maintain it continuously across all navigations/actions. Only restore to `(0, 0)` in the outermost `finally` block once the 100% completion condition (e.g., `"Get Certificate"`, `"รับประกาศนียบัตร"`, `"cert_..."`) is verified.

### 2. Window Trapped in Minimized State on Restore (`-25600, -25600`)
* **Symptom:** After restore, window coordinates report `(-25600, -25600)` instead of `(0, 0)` and Chrome remains hidden on the taskbar.
* **Cause:** When Chrome is offscreen and the user interacts with other desktop applications, Windows marks the background window as iconic/minimized (`win32gui.IsIconic(hwnd) == True`). `SetWindowPos` alone will not un-minimize an iconic window.
* **Fix:** Invoke `ShowWindow(hwnd, SW_RESTORE)` (`ctypes.windll.user32.ShowWindow(hwnd, 9)` / `win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)`) prior to `SetWindowPos`. This is automatically handled by `restore_from_darkside()`.

### 3. Windows Console Encoding (`UnicodeEncodeError`)
* **Symptom:** `UnicodeEncodeError: 'charmap' codec can't encode character '\U0001f434'` when printing page info or error tracebacks on Windows (`cp874`, `cp1252`).
* **Cause:** Console default encoding cannot encode emojis like the horse marker (`🐴`) used by browser-harness for tab tracking.
* **Fix:** Proactively reconfigure standard output streams:
  ```python
  if sys.platform == "win32":
      for s in (sys.stdout, sys.stderr):
          if hasattr(s, "reconfigure"):
              try: s.reconfigure(encoding="utf-8", errors="replace")
              except Exception: pass
  ```
  *(Integrated automatically upon importing `browser_harness.windows`).*

### 4. Background Subshell Desktop Separation
* **Symptom:** `find_window()` or `EnumWindows()` returns `None` when running inside background task managers or non-interactive subshells.
* **Fix:** Ensure the thread is attached to the interactive desktop:
  ```python
  user32 = ctypes.windll.user32
  hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
  if hdesk:
      user32.SetThreadDesktop(hdesk)
  ```

### 5. Multi-Step LMS Gating & 100% Completion Verification
* **Symptom:** Final certificate activity displays *"Not available unless: ..."*.
* **Cause:** Gated learning systems (such as Moodle) require passing scores on post-tests before unlocking subsequent evaluation polls, and require completed polls before unlocking certificates.
* **Fix:** Do not rely on page URLs alone. Poll for explicit completion terms in the DOM before ending Darkside:
  - Check for `completion-auto-y` on prerequisite activities.
  - Search for certificate indicator terms: `"Get Certificate"`, `"รับประกาศนียบัตร"`, `"ดาวน์โหลดประกาศนียบัตร"`, `"พิมพ์ประกาศนียบัตร"`, `"cert_..."`.
  - Trigger certificate download button before falling back to `(0, 0)`.

---

## 7. Authenticated Login via Bitwarden Agent Access (`aac` + `bw`)

For sites without saved cookies in `C:\Users\USER\agent-chrome-profile`, use `agent-login` (wrapping `aac run` + `login_via_aac.py`) so vault secrets pass exclusively through child-process environment memory and **never** enter stdout, disk, or LLM context.

### Installed Binaries & Storage
- **Tools (`E:\tools\agent-access\`):** `aac.exe` (`v0.11.0`) and standalone `bw.exe` (`cli-v2026.11.0`, on `PATH` directly — do not use npm `bw` shims on Windows).
- **Session & PSK store:** `C:\Users\USER\.access-protocol\` (ACL hardened to current user only).

### One-Time User Setup (Interactive)
1. **Log into Bitwarden CLI** (run once in a terminal):
   ```powershell
   bw login
   ```
2. **Start the local approval listener** (keep open in a dedicated terminal):
   ```powershell
   aac listen --reusable-psk
   ```
   Inside the `aac listen` TUI, run `/unlock` to unlock your Bitwarden vault and copy the displayed PSK token (`<64hex>_<64hex>`).
3. **One-time PSK pairing** (pair your agent session using the PSK token — avoids unauthenticated rendezvous MITM):
   ```powershell
   agent-login --token "<PSK_TOKEN>" --domain example.com --url "https://example.com/login"
   ```
   Subsequent runs reuse the cached session automatically (`aac connections list`).

### Safe Agent Invocation (Zero-LLM-Leak)
```powershell
# Standard login (single-step or 2-step email -> password)
agent-login --domain example.com --url "https://example.com/login"

# Multi-account domain (disambiguate by Bitwarden item UUID)
agent-login --id "<vault-item-id>" --url "https://example.com/login"

# Login with 2FA TOTP (seed resolved to 6-digit code in memory, never printed)
agent-login --domain example.com --url "https://example.com/login" --totp

# Override relay URL in v0.11.0 if using a self-hosted relay
agent-login --proxy-url "wss://your-relay.example" --domain example.com --url "https://example.com/login"
```
Approve the prompt with `[y]` (once) or `[a]` (auto-approve for 10m) in `aac listen`. Session cookies then persist inside `C:\Users\USER\agent-chrome-profile` for subsequent `agent-task` runs.

### Mandatory Guardrails
- **Never** invoke `aac connect --output json` or `--output text` from agent prompts — that dumps plaintext secrets into model context.
- **Always** pair with PSK tokens (`--psk` / `--reusable-psk`), not single-shot rendezvous codes (`verify_fingerprint` is skipped in single-shot mode).
- Only pass `--totp` when 2FA is actually needed (`bw get item` supplies the underlying TOTP secret seed, which `login_via_aac.py` converts locally in memory).
