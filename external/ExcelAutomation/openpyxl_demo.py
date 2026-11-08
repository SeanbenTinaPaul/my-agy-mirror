"""
Standalone openpyxl Automation Script (Drive E:)
Pure Python - No Microsoft Excel or C: drive dependencies required.
"""

from pathlib import Path
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

WORKSPACE = Path(__file__).parent
OUTPUT_FILE = WORKSPACE / "openpyxl_sample.xlsx"

def create_styled_workbook():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Monthly Report"

    # Define reusable styles
    header_fill = PatternFill(start_color="1F4E79", end_color="1F4E79", fill_type="solid")
    header_font = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    data_font = Font(name="Calibri", size=11)
    bold_font = Font(name="Calibri", size=11, bold=True)
    center_align = Alignment(horizontal="center", vertical="center")
    right_align = Alignment(horizontal="right", vertical="center")
    
    thin_border = Border(
        left=Side(style='thin', color='D9D9D9'),
        right=Side(style='thin', color='D9D9D9'),
        top=Side(style='thin', color='D9D9D9'),
        bottom=Side(style='thin', color='D9D9D9')
    )

    # 1. Header Row
    headers = ["ID", "Category", "Item Description", "Qty", "Unit Price", "Subtotal"]
    ws.append(headers)

    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = center_align

    # 2. Data Rows with Formulas
    items = [
        (101, "Hardware", "Dell UltraSharp 27'' 4K", 3, 420.00),
        (102, "Hardware", "Logitech MX Master 3S", 12, 99.00),
        (103, "Accessory", "USB-C Multiport Hub", 25, 45.00),
        (104, "Accessory", "Braided HDMI 2.1 Cable", 40, 15.00),
        (105, "Hardware", "Keychron Q1 Pro Wireless", 8, 195.00),
    ]

    for row_idx, item in enumerate(items, start=2):
        row_values = list(item) + [f"=D{row_idx}*E{row_idx}"]
        ws.append(row_values)
        
        # Apply formatting
        for col_idx in range(1, len(headers) + 1):
            cell = ws.cell(row=row_idx, column=col_idx)
            cell.font = data_font
            cell.border = thin_border
            if col_idx in (4, 5, 6):
                cell.alignment = right_align
            if col_idx in (5, 6):
                cell.number_format = '$#,##0.00'

    # 3. Total Row
    total_row = len(items) + 2
    ws.cell(row=total_row, column=3, value="Total Expenses").font = bold_font
    ws.cell(row=total_row, column=3).alignment = right_align
    
    total_cell = ws.cell(row=total_row, column=6, value=f"=SUM(F2:F{total_row-1})")
    total_cell.font = bold_font
    total_cell.number_format = '$#,##0.00'
    total_cell.alignment = right_align

    # 4. Auto-fit column widths
    for col in ws.columns:
        max_len = max(len(str(cell.value or '')) for cell in col)
        col_letter = get_column_letter(col[0].column)
        ws.column_dimensions[col_letter].width = max(max_len + 4, 12)

    # 5. Save workbook
    wb.save(OUTPUT_FILE)
    print(f"Created workbook successfully: {OUTPUT_FILE}")

def read_and_inspect_workbook():
    wb = openpyxl.load_workbook(OUTPUT_FILE, data_only=False)
    ws = wb["Monthly Report"]
    print("\nWorkbook Inspection:")
    print(f"Sheet Name: {ws.title}")
    print(f"Cell C1: {ws['C1'].value}")
    print(f"Cell F2 Formula: {ws['F2'].value}")
    print(f"Cell F7 Formula: {ws['F7'].value}")

if __name__ == "__main__":
    create_styled_workbook()
    read_and_inspect_workbook()
