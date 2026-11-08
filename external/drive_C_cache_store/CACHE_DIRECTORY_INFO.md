# Drive C -> Drive E Cache Redirection Store & Registry

> **Purpose:** This directory (`E:\drive_C_cache_store`) serves as the official tracking registry for all developer tool caches, model directories, and package stores redirected from Drive `C:` to Drive `E:`.
> 
> Preserves limited `C:` SSD storage and prevents unexpected bloat from package managers, compilers, and AI weights.

---

## 1. Master Cache Redirection Map

| Tool / Ecosystem | Default Location on C: | Active Redirected Location on E: | Configuration Mechanism |
| :--- | :--- | :--- | :--- |
| **NPM (Node.js)** | `C:\Users\USER\AppData\Local\npm-cache` | `E:\npm-cache` | `NPM_CONFIG_CACHE` env var + `npm config set cache` |
| **Pip (Python)** | `C:\Users\USER\AppData\Local\pip\cache` | `E:\pip-cache` | `PIP_CACHE_DIR` env var + `pip.ini` (`cache-dir`) |
| **UV (Python)** | `C:\Users\USER\AppData\Local\uv\cache` | `E:\uv\cache` | `UV_CACHE_DIR` env var |
| **Hugging Face Hub** | `C:\Users\USER\.cache\huggingface` | `E:\Download_hub\hf_cache` | `HF_HOME` env var |
| **Gradle (Android/Java)** | `C:\Users\USER\.gradle` | `E:\Mobile_dev\.gradle` | `GRADLE_USER_HOME` env var |
| **Go Mod / Workspace** | `C:\Users\USER\go` | `E:\GoWorkspace` | `GOPATH` env var |
| **Ollama (AI Models)** | `C:\Users\USER\.ollama\models` | `E:\Download_hub\ollama_models` | `OLLAMA_MODELS` env var |
| **Kensaku (Index & Models)** | `C:\Users\USER\AppData\Roaming\com.gochi.kensaku` | `E:\tools\kensaku\data` | `portable` marker + `KENSAKU_DATA_DIR` env var |
| **Kensaku WebView2 Profile** | `C:\Users\USER\AppData\Local\com.gochi.kensaku` | `E:\tools\kensaku\webview2-data` | `WEBVIEW2_USER_DATA_FOLDER` env var (`kensaku-launch.cmd`) |
| **Playwright Browsers** | `C:\Users\USER\AppData\Local\ms-playwright` | `E:\tools\ms-playwright` | Directory Junction + `PLAYWRIGHT_BROWSERS_PATH` env var |
| **Context-Mode / Harness² FTS5** | `C:\Users\USER\.context-mode` | `E:\harness2\library\context.db` | Native Option A in `E:\harness2\agy_memory.py` (`hooks.json`) |

---

## 2. Configuration Details by Tool

### NPM
* **Config File:** `%USERPROFILE%\.npmrc` or `%APPDATA%\npm\etc\npmrc`
* **Environment Variable:** `NPM_CONFIG_CACHE = E:\npm-cache`
* **Verification Command:** `npm config get cache`

### Python / Pip
* **Config File:** `C:\Users\USER\AppData\Roaming\pip\pip.ini`
  ```ini
  [global]
  cache-dir = E:\pip-cache
  ```
* **Environment Variable:** `PIP_CACHE_DIR = E:\pip-cache`
* **Verification Command:** `python -m pip config list`

### UV (Fast Python Manager)
* **Environment Variable:** `UV_CACHE_DIR = E:\uv\cache`
* **Verification Command:** `uv cache dir`

### Hugging Face (Transformers / Datasets / Models)
* **Environment Variable:** `HF_HOME = E:\Download_hub\hf_cache`
* **Coverage:** Prevents GGUF, PyTorch checkpoints, and tokenizer models from landing in `%USERPROFILE%\.cache`.

### Gradle
* **Environment Variable:** `GRADLE_USER_HOME = E:\Mobile_dev\.gradle`
* **Coverage:** Keeps Gradle wrappers, dependencies (`caches/modules-2`), and build artifacts off `C:`.

---

## 3. Disaster Recovery: What If Drive E: Disconnects?

If Drive `E:` becomes unplugged, detached, or its drive letter shifts:

### Symptoms
* `npm install` fails with `ENOENT: no such file or directory, open 'E:\npm-cache\...'`
* `pip install` warns `Could not access cache directory E:\pip-cache` and falls back to running uncached.
* `uv` warns that cache directory is inaccessible.

### Quick Fix Steps
1. **Restore Drive Letter:** Ensure the secondary drive is mounted as `E:`. In Windows Disk Management (`diskmgmt.msc`), assign `E:` to this volume.
2. **Temporary Fallback (Emergency Reset to C:):**
   ```powershell
   # Fallback NPM to temporary local directory
   npm config delete cache --global
   $env:NPM_CONFIG_CACHE = "$env:LOCALAPPDATA\npm-cache"

   # Fallback Pip to default
   Remove-Item "$env:APPDATA\pip\pip.ini" -ErrorAction SilentlyContinue
   $env:PIP_CACHE_DIR = "$env:LOCALAPPDATA\pip\cache"
   ```
3. **Re-attach to E: (Once reconnected):**
   ```powershell
   npm config set cache "E:\npm-cache" --global
   [System.Environment]::SetEnvironmentVariable("NPM_CONFIG_CACHE", "E:\npm-cache", "User")
   [System.Environment]::SetEnvironmentVariable("PIP_CACHE_DIR", "E:\pip-cache", "User")
   Set-Content -Path "$env:APPDATA\pip\pip.ini" -Value "[global]`ncache-dir = E:\pip-cache"
   ```

---
*Maintained in adherence to: `disk-storage-allocation.md`.*
