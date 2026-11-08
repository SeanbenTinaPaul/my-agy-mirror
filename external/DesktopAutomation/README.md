# Desktop GUI Automation Hub (Drive E:)

This directory contains standalone, isolated Python environments for automating Windows desktop applications without vision models, screen-capture token drain, or external API keys.

---

## Directory Index

| Folder | Tool | Focus & Strength | Virtual Environment |
| :--- | :--- | :--- | :--- |
| **`./uiautomation/`** | [uiautomation](file:///E:/DesktopAutomation/uiautomation/README.md) | Pure Microsoft UI Automation 3.0. Fast, lightweight, explicit `searchDepth`. Ideal for Electron, WPF, Qt, Chromium. | `.venv/Scripts/python.exe` |
| **`./pywinauto/`** | [pywinauto](file:///E:/DesktopAutomation/pywinauto/README.md) | Dual-backend (`win32` + `uia`). Mature, high-level abstractions (`menu_select()`). Ideal for legacy Win32 / MFC apps. | `.venv/Scripts/python.exe` |

---

## Quick Activation

### uiautomation:
```powershell
E:\DesktopAutomation\uiautomation\.venv\Scripts\Activate.ps1
python -m uiautomation -d 2
```

### pywinauto:
```powershell
E:\DesktopAutomation\pywinauto\.venv\Scripts\Activate.ps1
python scripts/inspect_window.py
```
