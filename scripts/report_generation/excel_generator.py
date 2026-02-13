import logging
from datetime import datetime
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# Local import
from .data_utils import DataIntelligence

class ExcelGenerator:
    """
    Generates Excel reports and Dashboards.
    """
    
    def __init__(self, output_folder, data_intel: DataIntelligence):
        self.output_folder = output_folder
        self.data_intel = data_intel
        self.logger = logging.getLogger(__name__)

    def generate_ulb_excel_report(self, mp_id, ulb_info, findings):
        """Generate individual ULB audit report Excel with remark entry."""
        ulb_name = str(ulb_info.get('municipality_name') or ulb_info.get('ulb_name') or 'ULB')
        filename = f"Audit_Report_{ulb_name.replace(' ', '_')}_ID{mp_id}.xlsx"
        filepath = self.output_folder / filename

        wb = Workbook()
        ws = wb.active
        ws.title = "Audit Findings"

        title_font = Font(size=14, bold=True, color="1F4788")
        heading_font = Font(size=11, bold=True, color="2E5C8A")
        header_font = Font(size=10, bold=True, color="FFFFFF")
        header_fill = PatternFill("solid", fgColor="366092")
        wrap_alignment = Alignment(wrap_text=True, vertical="top")
        center_alignment = Alignment(horizontal="center", vertical="center")
        thin_border = Border(
            left=Side(style="thin", color="999999"),
            right=Side(style="thin", color="999999"),
            top=Side(style="thin", color="999999"),
            bottom=Side(style="thin", color="999999"),
        )

        ws.merge_cells("A1:J1")
        ws["A1"] = "TAMIL NADU STATE FINANCE COMMISSION - ULB Questionnaire Audit Report"
        ws["A1"].font = title_font
        ws["A1"].alignment = center_alignment

        ws["A3"] = "Municipality"
        ws["B3"] = ulb_info.get("municipality_name", "N/A")
        ws["A4"] = "District"
        ws["B4"] = ulb_info.get("district_name", "N/A")
        ws["A5"] = "ULB ID"
        ws["B5"] = str(mp_id)
        ws["A6"] = "Report Date"
        ws["B6"] = datetime.now().strftime("%d-%b-%Y")

        for row in range(3, 7):
            ws[f"A{row}"].font = heading_font

        start_row = 8
        headers = [
            "#",
            "Rule",
            "Severity",
            "Check",
            "Finding",
            "Why this was flagged",
            "Primary Field",
            "Reference Field",
            "Section",
            "Remarks",
        ]
        ws.append([""] * len(headers))
        for col, header in enumerate(headers, 1):
            cell = ws.cell(row=start_row, column=col, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = center_alignment
            cell.border = thin_border

        row_cursor = start_row + 1
        if findings:
            for idx, f in enumerate(findings, 1):
                components = self.data_intel.build_finding_components(f)
                fields_lines = components['fields_lines']
                primary_field = next((line.replace("Primary Field: ", "") for line in fields_lines if line.startswith("Primary Field: ")), "")
                reference_field = next((line.replace("Reference Field: ", "") for line in fields_lines if line.startswith("Reference Field: ")), "")
                section = next((line.replace("Section: ", "") for line in fields_lines if line.startswith("Section: ")), "")

                row_values = [
                    idx,
                    f.get("rule_id", ""),
                    f.get("severity", ""),
                    components["check_label"],
                    components["finding_text"],
                    components["why_text"],
                    primary_field,
                    reference_field,
                    section,
                    "",
                ]
                for col, value in enumerate(row_values, 1):
                    cell = ws.cell(row=row_cursor, column=col, value=value)
                    cell.alignment = wrap_alignment if col >= 4 else center_alignment
                    cell.border = thin_border
                row_cursor += 1
        else:
            ws.merge_cells(start_row=row_cursor, start_column=1, end_row=row_cursor, end_column=10)
            cell = ws.cell(row=row_cursor, column=1, value="No audit observations found. All validations passed successfully.")
            cell.alignment = wrap_alignment
            row_cursor += 1

        column_widths = [5, 10, 10, 28, 45, 40, 30, 30, 30, 25]
        for idx, width in enumerate(column_widths, 1):
            ws.column_dimensions[get_column_letter(idx)].width = width

        ws.freeze_panes = "A9"
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.print_area = f"A1:J{row_cursor - 1}"

        ws.protection.sheet = True
        ws.protection.enable()
        for row in ws.iter_rows(min_row=start_row + 1, max_row=row_cursor - 1, min_col=1, max_col=10):
            for cell in row:
                cell.protection = cell.protection.copy(locked=True)
        for row in ws.iter_rows(min_row=start_row + 1, max_row=row_cursor - 1, min_col=10, max_col=10):
            for cell in row:
                cell.protection = cell.protection.copy(locked=False)

        wb.save(filepath)
        self.logger.info(f"[OK] Generated Excel report: {filename}")
        return filepath
    
    def generate_master_dashboard(self, all_findings, data_loader):
        """Generate master dashboard Excel"""
        filepath = self.output_folder / f"Master_Audit_Dashboard.xlsx"
        
        with pd.ExcelWriter(str(filepath), engine='openpyxl') as writer:
            summary_data = []
            for ulb in data_loader.ulb_list:
                mp_id = ulb['mp_id']
                ulb_findings = [f for f in all_findings if f['mp_id'] == mp_id]
                
                severity_counts = {'Critical': 0, 'High': 0, 'Medium': 0, 'Low': 0}
                for f in ulb_findings:
                    sev = f['severity']
                    if sev in severity_counts:
                        severity_counts[sev] += 1
                
                summary_data.append({
                    'ULB_ID': mp_id,
                    'Municipality': ulb.get('municipality_name', 'N/A'),
                    'District': ulb.get('district_name', ''),
                    'Total_Findings': len(ulb_findings),
                    'Critical': severity_counts['Critical'],
                    'High': severity_counts['High'],
                    'Medium': severity_counts['Medium'],
                    'Low': severity_counts['Low'],
                })
            
            df_summary = pd.DataFrame(summary_data)
            df_summary.to_excel(writer, sheet_name='Summary', index=False)
            
            if all_findings:
                df_findings = pd.DataFrame(all_findings)
                df_findings = df_findings[[
                    'mp_id', 'ulb_name', 'district', 'rule_id', 'part_no', 
                    'severity', 'check_type', 'description', 'detail'
                ]]
                df_findings.columns = [
                    'ULB_ID', 'Municipality', 'District', 'Rule_ID', 'Part', 
                    'Severity', 'Check_Type', 'Validation_Rule', 'Finding_Detail'
                ]
                df_findings.to_excel(writer, sheet_name='All_Findings', index=False)
                
                for sev in ['Critical', 'High']:
                    df_sev = df_findings[df_findings['Severity'] == sev]
                    if not df_sev.empty:
                        sheet_name = f'{sev}_Priority'
                        df_sev.to_excel(writer, sheet_name=sheet_name, index=False)
            else:
                df_empty = pd.DataFrame({'Message': ['No audit findings. All validations passed.']})
                df_empty.to_excel(writer, sheet_name='All_Findings', index=False)
        
        self.logger.info(f"[OK] Generated master dashboard: {filepath.name}")
        return filepath
    
    def generate_master_tabular_report(self, all_findings, data_loader):
        """Generate detailed tabular master report Excel"""
        filepath = self.output_folder / f"Master_Detailed_Report.xlsx"
        
        with pd.ExcelWriter(str(filepath), engine='openpyxl') as writer:
            if all_findings:
                df_all = pd.DataFrame(all_findings)
                
                def part_sort_key(part_str):
                    try:
                        return int(str(part_str))
                    except:
                        return 999
                
                for part_no in sorted(df_all['part_no'].unique(), key=part_sort_key):
                    df_part = df_all[df_all['part_no'] == part_no]
                    
                    df_output = df_part[[
                        'mp_id', 'ulb_name', 'district', 'rule_id', 
                        'severity', 'description', 'detail'
                    ]].copy()
                    
                    df_output.columns = [
                        'ULB_ID', 'Municipality', 'District', 'Rule_ID',
                        'Severity', 'Validation_Rule', 'Finding_Detail'
                    ]
                    
                    sheet_name = f'Part_{part_no}'[:31]
                    df_output.to_excel(writer, sheet_name=sheet_name, index=False)
            else:
                df_empty = pd.DataFrame({'Message': ['No audit findings. All validations passed.']})
                df_empty.to_excel(writer, sheet_name='Summary', index=False)
        
        self.logger.info(f"[OK] Generated detailed report: {filepath.name}")
        return filepath