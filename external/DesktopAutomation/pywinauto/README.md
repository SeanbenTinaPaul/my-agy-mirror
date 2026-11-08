# pywinauto

Dedicated environment for `pywinauto` on drive `E:`.

## Location
- **Virtual Environment:** `E:\DesktopAutomation\pywinauto\.venv\`
- **Python Executable:** `E:\DesktopAutomation\pywinauto\.venv\Scripts\python.exe`
- **Scripts:** `E:\DesktopAutomation\pywinauto\scripts\`

## Key Advantages
1. **Dual Backend:** Supports both legacy Win32 (`user32.dll` messages) and modern UIA (`UIAutomationCore.dll`).
2. **High-Level Menu Handling:** Built-in `menu_select()` for traditional Win32 desktop applications.

## Usage

### 1. Inspect Open Windows
```powershell
E:\DesktopAutomation\pywinauto\.venv\Scripts\python.exe scripts/inspect_window.py
```

### 2. Inspect a Specific Window by Title
```powershell
E:\DesktopAutomation\pywinauto\.venv\Scripts\python.exe scripts/inspect_window.py "Notepad"
```

### 3. Example Code
```python
from pywinauto.application import Application

# Connect to window using UIA backend
app = Application(backend="uia").connect(title_re=".*Notepad.*")
dlg = app.window(title_re=".*Notepad.*")

# Click or send text
edit = dlg.child_window(control_type="Edit")
edit.type_keys("Hello World", with_spaces=True)
```
