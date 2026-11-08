# Excel Automation Hub (Drive E:) - `openpyxl`

A lightweight, standalone Python workspace for Excel automation running 100% on **Drive E:** with **zero disk consumption on Drive C:**.

---

## Storage & Independence Guarantee

* **No C: drive footprint:** `openpyxl` is pure Python (OpenXML standard). It requires no system DLLs, COM registrations, or files on `C:`.
* **Zero Office dependency:** Operates completely without Microsoft Excel installed.
* **Isolated Pip Cache:** Redirected via `.venv/pip.ini` to store all future wheel downloads on `E:\ExcelAutomation\.cache\pip` instead of `C:\Users\...\AppData\Local\pip\cache`.

---

## Quick Activation

### PowerShell:
```powershell
E:\ExcelAutomation\.venv\Scripts\Activate.ps1
```

### Direct Python Execution:
```powershell
E:\ExcelAutomation\.venv\Scripts\python.exe openpyxl_demo.py
```

---

## Directory Contents

| Path | Purpose |
| :--- | :--- |
| [`.venv/`](file:///E:/ExcelAutomation/.venv) | Self-contained Python virtual environment on E: |
| [`.venv/pip.ini`](file:///E:/ExcelAutomation/.venv/pip.ini) | Directs pip cache to `E:\ExcelAutomation\.cache\pip` |
| [`openpyxl_demo.py`](file:///E:/ExcelAutomation/openpyxl_demo.py) | Full sample: styled tables, borders, formulas, auto-fit columns, reading & writing |
| [`openpyxl_sample.xlsx`](file:///E:/ExcelAutomation/openpyxl_sample.xlsx) | Generated sample spreadsheet |
| [`test_verification.py`](file:///E:/ExcelAutomation/test_verification.py) | Environment integrity test script |

---

## Essential `openpyxl` Recipes

### 1. Load and Modify an Existing Workbook
```python
import openpyxl

wb = openpyxl.load_workbook("data.xlsx")
ws = wb.active

# Modify cell
ws["B2"] = 4500

# Append a row
ws.append(["2026-10-24", "Service Fee", 250.00])

wb.save("data_updated.xlsx")
```

### 2. Add Formatting & Excel Formulas
```python
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

wb = openpyxl.Workbook()
ws = wb.active

# Header
ws["A1"] = "Total Revenue"
ws["A1"].font = Font(bold=True, color="FFFFFF")
ws["A1"].fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")

# Data & Formula
ws["A2"] = 1000
ws["A3"] = 2500
ws["A4"] = "=SUM(A2:A3)"

wb.save("report.xlsx")
```

### 3. Read Formulas vs Evaluated Values
* To read the raw formula string (`=SUM(A2:A3)`):
  ```python
  wb = openpyxl.load_workbook("report.xlsx", data_only=False)
  ```
* To read the cached calculated value (as computed when last opened in Excel):
  ```python
  wb = openpyxl.load_workbook("report.xlsx", data_only=True)
  ```
