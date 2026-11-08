# Antigravity Automation Controller

A full-featured autonomous system controller built on the [Google Antigravity SDK](https://github.com/google-antigravity/antigravity-sdk-python).

## Overview

The Automation Controller lets you plan, orchestrate, and execute real-world automation tasks using either:
- **Cloud Models**: Google Gemini via Express Mode API Key (`GEMINI_API_KEY`)
- **Local Models**: Self-hosted models via OpenAI-compatible endpoints (Ollama, vLLM, LM Studio)

## Features

- **Autonomous Execution**: Integrated with `policy.allow_all()` for hands-free command execution, file generation, scheduling, and subagent orchestration.
- **Safe Mode**: Switchable to `policy.confirm_run_command()` for interactive confirmation of sensitive shell commands.
- **Built-in System Tools**:
  - `system_status`: Inspects CPU, RAM, and disk capacity across `C:`, `D:`, and `E:`.
  - `http_dispatch`: Sends HTTP requests and webhooks to integrate with external systems.
  - `execute_powershell_script`: Safely invokes `.ps1` scripts with parameters and timeout controls.
  - `write_audit_log`: Maintains a persistent audit trail in `logs/automation_audit.log`.
- **Pre-configured Virtual Environment**: Fully isolated in `E:\antigravity-controller\.venv` protecting `C:` drive space.

---

## Quick Start

### 1. Configure Credentials

Copy `.env.example` to `.env`:

```powershell
cp .env.example .env
```

Edit `.env` and set your preferred configuration:
- For **Gemini API**: Set `GEMINI_API_KEY=your_key_here`
- For **Local Models (Ollama/vLLM)**:
  ```env
  AGY_PROVIDER=local
  LOCAL_MODEL_URL=http://localhost:11434/v1
  LOCAL_MODEL_NAME=typhoon2.1-gemma3-12b
  ```

### 2. Check System Health

Verify the installation and registered tools:

```powershell
.\run_controller.bat --health
# Or with PowerShell:
.\run_controller.ps1 -Health
```

### 3. Run a One-Shot Task

```powershell
.\run_controller.bat "Inspect free disk space on drive E: and log the results to the audit log."
```

### 4. Interactive Mode

```powershell
.\run_controller.bat --interactive
```

---

## Programmatic Usage

You can also import and use the controller directly in your Python automation scripts:

```python
import asyncio
from controller import create_controller, ControllerConfig

async def main():
    controller = create_controller(
        ControllerConfig(
            mode="autonomous",
            model="gemini-2.5-flash",
        )
    )

    output = await controller.execute_task(
        "Generate a report of the top 5 largest directories in E:\\Dev"
    )
    print(output)

if __name__ == "__main__":
    asyncio.run(main())
```
