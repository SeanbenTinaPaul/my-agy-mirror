# uiautomation (Windows UI Automation 3.0)

Dedicated environment for `yannb/uiautomation` on drive `E:`.

## Location
- **Virtual Environment:** `E:\DesktopAutomation\uiautomation\.venv\`
- **Python Executable:** `E:\DesktopAutomation\uiautomation\.venv\Scripts\python.exe`
- **Scripts:** `E:\DesktopAutomation\uiautomation\scripts\`

## Key Advantages
1. **Zero Vision Tokens:** Hooks directly into Windows `UIAutomationCore.dll`.
2. **Explicit `searchDepth`:** Avoids scanning deep control trees, executing lookups in milliseconds.
3. **Electron & WPF Native:** Fully supports modern desktop apps (Discord, Slack, VS Code, Spotify, Chromium apps).

## Usage

### 1. Dump UI Tree (Built-in tool)
Inspect open windows up to depth 2 (saves tokens):
```powershell
E:\DesktopAutomation\uiautomation\.venv\Scripts\python.exe -m uiautomation -d 2
```

### 2. Inspect a Specific Window by Title
```powershell
E:\DesktopAutomation\uiautomation\.venv\Scripts\python.exe scripts/inspect_window.py "Notepad"
```

### 3. Example Code
```python
import uiautomation as auto

# Find window (searchDepth=1 searches top-level desktop windows)
window = auto.WindowControl(searchDepth=1, SubName="App Title")

# Target button and click
button = window.ButtonControl(searchDepth=2, Name="Save")
button.Click()
```
