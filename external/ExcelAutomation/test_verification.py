import os
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
import xlsxwriter
import pandas as pd

output_dir = os.path.dirname(os.path.abspath(__file__))
test_file_openpyxl = os.path.join(output_dir, "test_openpyxl.xlsx")
test_file_xlsxwriter = os.path.join(output_dir, "test_xlsxwriter.xlsx")

print("--- 1. Testing openpyxl (Non OS-bound, Pure Python) ---")
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Summary"

# Add Header with styling
headers = ["ID", "Item", "Quantity", "Unit Price", "Total Price"]
ws.append(headers)

for col_num, header in enumerate(headers, 1):
    cell = ws.cell(row=1, column=col_num)
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill(start_color="1F497D", end_color="1F497D", fill_type="solid")
    cell.alignment = Alignment(horizontal="center")

# Add Sample Rows
data = [
    [101, "Laptop Pro", 5, 1200],
    [102, "Wireless Mouse", 20, 25],
    [103, "Mechanical Keyboard", 10, 85],
    [104, "4K Monitor", 4, 350],
]

for row_idx, row_data in enumerate(data, start=2):
    ws.append(row_data + [f"=C{row_idx}*D{row_idx}"])

# Add total row
total_row = len(data) + 2
ws.cell(row=total_row, column=2, value="Grand Total").font = Font(bold=True)
ws.cell(row=total_row, column=5, value=f"=SUM(E2:E{total_row-1})").font = Font(bold=True)

wb.save(test_file_openpyxl)
print(f"Successfully generated: {test_file_openpyxl}")

# Verify reading with openpyxl
wb_read = openpyxl.load_workbook(test_file_openpyxl, data_only=False)
sheet = wb_read["Summary"]
print(f"Read verify: Header cell A1 = {sheet['A1'].value}, Formula E2 = {sheet['E2'].value}")

print("\n--- 2. Testing xlsxwriter (Non OS-bound, High-performance Excel Generator) ---")
workbook = xlsxwriter.Workbook(test_file_xlsxwriter)
worksheet = workbook.add_worksheet("Dashboard")

bold_fmt = workbook.add_format({'bold': True, 'bg_color': '#D9E1F2'})
currency_fmt = workbook.add_format({'num_format': '$#,##0.00'})

worksheet.write('A1', 'Metric', bold_fmt)
worksheet.write('B1', 'Value', bold_fmt)
worksheet.write('A2', 'Quarterly Revenue')
worksheet.write('B2', 154200, currency_fmt)
worksheet.write('A3', 'Quarterly Operating Cost')
worksheet.write('B3', 68400, currency_fmt)

workbook.close()
print(f"Successfully generated: {test_file_xlsxwriter}")

print("\n--- 3. Testing pandas integration ---")
df = pd.read_excel(test_file_openpyxl, sheet_name="Summary")
print("Pandas successfully read dataframe:")
print(df.head())

print("\nAll non OS-bound Excel automation tools verified successfully!")
