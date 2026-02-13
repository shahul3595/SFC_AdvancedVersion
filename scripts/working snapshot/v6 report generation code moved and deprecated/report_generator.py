"""
ULB Audit Framework - Report Generator (Merged Version)
Combines:
1. Robust Logic Engine (Timestamped folders, Regex parsing, Excel/Dashboard generation)
2. Modern Visual Design (Card-based layout, Professional styling)
3. Field Trace Reporting (Raw Data View)
"""

import logging
import math
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Optional

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ReportLab Imports
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, cm, mm
from reportlab.platypus import (
    SimpleDocTemplate, 
    Spacer, 
    Table, 
    TableStyle, 
    Paragraph, 
    KeepTogether,
    PageBreak,
    Flowable,
    HRFlowable
)

class ReportGenerator:
    """Generates audit reports in timestamped folders with modern visual layout"""
    
    def __init__(self, output_folder):
        # --- CORE ENGINE: Timestamped Folder Logic ---
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.output_folder = Path(output_folder) / f"Audit_{timestamp}"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Reports will be saved to: {self.output_folder}")
        self.column_map = self._load_column_map()

        # --- VISUAL STYLING: Color Palette ---
        self.TN_BLUE = colors.HexColor('#1e4c8c')
        self.LIGHT_GRAY = colors.HexColor('#f8f9fa')
        self.BORDER_GRAY = colors.HexColor('#e0e0e0')
        self.TEXT_DARK = colors.HexColor('#333333')
        self.TEXT_LIGHT = colors.HexColor('#666666')
        
        # Severity Colors
        self.SEVERITY_COLORS = {
            'CRITICAL': colors.HexColor('#dc3545'),  # Red
            'HIGH': colors.HexColor('#fd7e14'),      # Orange
            'MEDIUM': colors.HexColor('#ffc107'),    # Yellow
            'LOW': colors.HexColor('#28a745')        # Green
        }
        
        # Text colors for badges (Black for yellow background, white for others)
        self.SEVERITY_TEXT_COLORS = {
            'CRITICAL': colors.white,
            'HIGH': colors.white,
            'MEDIUM': colors.HexColor('#333333'),
            'LOW': colors.white
        }

    # =========================================================================
    #  DATA INTELLIGENCE LAYER
    # =========================================================================

    def _load_column_map(self):
        """Load optional column label/section mapping from mp-map.xlsx."""
        map_path = Path(__file__).resolve().parents[2] / 'mp-map.xlsx'
        csv_path = Path(__file__).resolve().parents[0] / 'column_metadata.csv'

        mapping = {}
        
        # Try Loading Excel
        if map_path.exists():
            try:
                df = pd.read_excel(map_path, sheet_name='consolidated', header=None)
                for _, row in df.iterrows():
                    col_key = str(row.iloc[0]).strip() if pd.notna(row.iloc[0]) else ''
                    if not col_key: continue
                    mapping[col_key] = {
                        'section': str(row.iloc[1]).strip() if pd.notna(row.iloc[1]) else '',
                        'label': str(row.iloc[2]).strip() if pd.notna(row.iloc[2]) else '',
                    }
                return mapping
            except Exception:
                pass

        # Try Loading CSV
        if csv_path.exists():
            try:
                df = pd.read_csv(csv_path)
                for _, row in df.iterrows():
                    col_key = str(row['Database Column']).strip()
                    mapping[col_key] = {
                        'section': str(row.get('Section Name', '')),
                        'label': str(row.get('Description', col_key))
                    }
                return mapping
            except Exception:
                pass
                
        return {}

    def _get_field_label(self, column_code: str) -> str:
        if pd.isna(column_code) or str(column_code).strip() == '':
            return 'Calculated Field'
        column_code = str(column_code).strip()
        map_item = self.column_map.get(column_code, {})
        return map_item.get('label') or column_code

    def _format_number(self, value):
        if value is None: return ''
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return str(value)
        if math.isnan(numeric): return ''
        
        # Formatting logic
        if abs(numeric) >= 100:
            return f"{numeric:,.0f}"
        if abs(numeric) >= 10:
            return f"{numeric:,.1f}".rstrip('0').rstrip('.')
        return f"{numeric:,.2f}".rstrip('0').rstrip('.')

    def _get_raw_field_values(self, mp_id: str, finding: dict, data_loader: Any) -> List[Dict]:
        """
        Fetches the actual raw values from the DataLoader for all columns involved in a finding.
        Returns a list of dicts: [{'label': 'Pop', 'value': '1000'}, ...]
        """
        if not data_loader:
            return []
            
        unique_fields = {} # Keyed by column code to prevent duplicates
        
        # Helper to process columns
        def process_col(col_key, table_key):
            col_str = finding.get(col_key)
            tbl_str = finding.get(table_key)
            
            if pd.isna(col_str) or str(col_str).strip() == '':
                return
            
            # Handle multiple columns (comma sep)
            cols = [c.strip() for c in str(col_str).split(',') if c.strip()]
            
            # Normalize table name for fetching
            clean_table = tbl_str
            if pd.notna(tbl_str) and str(tbl_str).startswith('mp_'):
                 parts = str(tbl_str).split('_')
                 if len(parts) > 2:
                     clean_table = '_'.join(parts[2:])
            
            for c in cols:
                if c in unique_fields:
                    continue
                    
                # Fetch Label
                label = self._get_field_label(c)
                
                # Fetch Raw Value
                raw_value = "N/A"
                if clean_table:
                    df = data_loader.get_ulb_data(mp_id, clean_table)
                    if df is not None and not df.empty and c in df.columns:
                        val = df[c].iloc[0]
                        raw_value = self._format_number(val)
                    elif df is None:
                        raw_value = "(Table Not Found)"
                    else:
                        raw_value = "(Field Not Found)"
                
                unique_fields[c] = {
                    'label': label,
                    'value': raw_value,
                    'code': c
                }

        # Process all column/table pairs
        process_col('column_1', 'primary_table')
        
        # Check reference table
        if pd.notna(finding.get('column_2')):
             # Determine table for column 2
             tbl = finding.get('reference_table') if pd.notna(finding.get('reference_table')) else finding.get('primary_table')
             
             col_str = finding.get('column_2')
             cols = [c.strip() for c in str(col_str).split(',') if c.strip()]
             
             clean_table = tbl
             if pd.notna(tbl) and str(tbl).startswith('mp_'):
                 parts = str(tbl).split('_')
                 if len(parts) > 2:
                     clean_table = '_'.join(parts[2:])
            
             for c in cols:
                 if c in unique_fields: continue
                 label = self._get_field_label(c)
                 raw_value = "N/A"
                 if clean_table:
                     df = data_loader.get_ulb_data(mp_id, clean_table)
                     if df is not None and not df.empty and c in df.columns:
                         val = df[c].iloc[0]
                         raw_value = self._format_number(val)
                 unique_fields[c] = {'label': label, 'value': raw_value, 'code': c}

        return list(unique_fields.values())

    def _build_finding_components(self, finding: dict) -> dict:
        """Parses the finding dictionary and regex-extracts values."""
        check_label = str(finding.get('description', '')).strip()
        detail = str(finding.get('detail', '')).strip()
        check_type = str(finding.get('check_type', '')).lower().strip()
        
        finding_text = "This check did not meet the expected condition."
        why_text = "This value is outside the acceptable range defined for this data item."
        
        captured_values = [] 
        metric_data = None

        primary_col_code = finding.get('column_1')
        ref_col_code = finding.get('column_2')
        
        def get_labels(col_entry):
            if pd.isna(col_entry) or str(col_entry).strip() == '':
                return []
            return [self._get_field_label(c.strip()) for c in str(col_entry).split(',') if c.strip()]

        primary_labels = get_labels(primary_col_code)
        ref_labels = get_labels(ref_col_code)
        
        primary_label = primary_labels[0] if primary_labels else "Primary Field"
        ref_label = ref_labels[0] if ref_labels else "Reference Field"

        # --- LOGIC PARSING ---
        if detail.startswith('Unable to evaluate:'):
            reason = detail.replace('Unable to evaluate:', '').strip()
            finding_text = f"The check could not be evaluated because {reason}."
            why_text = "This check could not be evaluated due to missing or invalid data."
            
        elif check_type in {'outlier_iqr', 'outlier_zscore'}:
            match = re.search(
                r'Value\s+(?P<value>-?\d+(\.\d+)?)\s+is\s+(?P<position>below lower bound|above upper bound)\s+(?P<bound>-?\d+(\.\d+)?)',
                detail
            )
            if match:
                val = self._format_number(match.group('value'))
                bound = self._format_number(match.group('bound'))
                pos = match.group('position')
                finding_text = f"Value is {val}, which is {pos} (Limit: {bound})."
                why_text = "Statistically unusual compared with similar municipalities."
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {
                    'rule': check_label, 
                    'result': val, 
                    'expected': f"{'< ' if 'below' in pos else '> '} {bound}"
                }
            else:
                finding_text = "Value appears statistically unusual."

        elif detail.startswith('Cross-table mismatch:'):
            match = re.search(
                r"primary column '.*?'\s*=\s*(?P<primary>-?\d+(\.\d+)?),\s*reference column '.*?'\s*=\s*(?P<reference>-?\d+(\.\d+)?)",
                detail
            )
            if match:
                p_val = self._format_number(match.group('primary'))
                r_val = self._format_number(match.group('reference'))
                finding_text = f"Primary value ({p_val}) does not match Reference value ({r_val})."
                captured_values.append({'label': primary_label, 'value': p_val})
                captured_values.append({'label': ref_label, 'value': r_val})
                metric_data = {
                    'rule': 'Equality Check',
                    'result': f"{p_val} != {r_val}",
                    'expected': "Values should match"
                }

        elif detail.startswith('Consistency:'):
            comp = detail.replace('Consistency:', '').strip()
            match = re.search(r'(?P<value>-?\d+(\.\d+)?)\s*(?P<op>!=|==|>=|<=|>|<)\s*(?P<other>-?\d+(\.\d+)?)', comp)
            if match:
                val = self._format_number(match.group('value'))
                other = self._format_number(match.group('other'))
                op = match.group('op')
                captured_values.append({'label': primary_label, 'value': val})
                if ref_label and ref_label != 'Calculated Field':
                    captured_values.append({'label': ref_label, 'value': other})
                metric_data = {
                    'rule': check_label,
                    'result': val,
                    'expected': f"{op} {other}"
                }
                finding_text = f"Value {val} violates condition: {op} {other}"

        else:
            range_match = re.search(r'(?P<value>-?\d+(\.\d+)?)\s+not in range\s+\[(?P<lower>-?\d+(\.\d+)?),\s*(?P<upper>-?\d+(\.\d+)?)\]', detail)
            comp_match = re.search(r'(?P<value>-?\d+(\.\d+)?)\s+not\s+(?P<op>!=|==|>=|<=|>|<)\s+(?P<threshold>-?\d+(\.\d+)?)', detail)
            
            if range_match:
                val = self._format_number(range_match.group('value'))
                lower = self._format_number(range_match.group('lower'))
                upper = self._format_number(range_match.group('upper'))
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {
                    'rule': check_label,
                    'result': val,
                    'expected': f"{lower} to {upper}"
                }
                finding_text = f"Value {val} is outside expected range."
            elif comp_match:
                val = self._format_number(comp_match.group('value'))
                thresh = self._format_number(comp_match.group('threshold'))
                op = comp_match.group('op')
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {
                    'rule': check_label,
                    'result': val,
                    'expected': f"{op} {thresh}"
                }
                finding_text = f"Value {val} failed condition {op} {thresh}"
            else:
                finding_text = detail
                captured_values.append({'label': primary_label, 'value': 'See Details'})

        fields_lines = []
        if primary_labels:
            fields_lines.append(f"Primary Field: {', '.join(primary_labels)}")
        if ref_labels:
            fields_lines.append(f"Reference Field: {', '.join(ref_labels)}")
        if primary_col_code:
            first_col = str(primary_col_code).split(',')[0].strip()
            section = self.column_map.get(first_col, {}).get('section', '')
            if section:
                fields_lines.append(f"Section: {section}")

        return {
            'check_label': check_label,
            'finding_text': finding_text,
            'why_text': why_text,
            'captured_values': captured_values,
            'metric_data': metric_data,
            'part_no': finding.get('part_no', 'General'),
            'rule_id': finding.get('rule_id', ''),
            'severity': finding.get('severity', 'Medium'),
            'fields_lines': fields_lines
        }

    # =========================================================================
    #  VISUAL DESIGN LAYER
    # =========================================================================

    def _create_styles(self):
        """Create paragraph styles for the report"""
        styles = getSampleStyleSheet()
        
        styles.add(ParagraphStyle(
            name='ReportTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=self.TN_BLUE,
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        styles.add(ParagraphStyle(
            name='ReportSubtitle',
            parent=styles['Heading2'],
            fontSize=18,
            textColor=colors.HexColor('#546e7a'),
            spaceAfter=0,
            alignment=TA_CENTER,
            fontName='Helvetica'
        ))
        
        styles.add(ParagraphStyle(
            name='PartHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.white,
            backColor=self.TN_BLUE,
            spaceAfter=6,
            spaceBefore=12,
            leftIndent=10,
            fontName='Helvetica-Bold',
            keepWithNext=True
        ))
        
        styles.add(ParagraphStyle(
            name='FindingTitle',
            parent=styles['Normal'],
            fontSize=11,
            textColor=self.TEXT_DARK,
            fontName='Helvetica-Bold',
            keepWithNext=True
        ))
        
        styles.add(ParagraphStyle(
            name='NoteText',
            parent=styles['Normal'],
            fontSize=10,
            textColor=self.TEXT_LIGHT,
            fontName='Helvetica-Oblique',
            leftIndent=0,
            rightIndent=0,
            spaceBefore=8,
            spaceAfter=0
        ))
        
        styles.add(ParagraphStyle(
            name='IntroBox',
            parent=styles['Normal'],
            fontSize=11,
            textColor=colors.HexColor('#0c5460'),
            leftIndent=10,
            rightIndent=10,
            spaceBefore=6,
            spaceAfter=6
        ))

        styles.add(ParagraphStyle(
            name='Footer',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#adb5bd'),
            alignment=TA_CENTER
        ))

        # Styles for Field Trace Report
        styles.add(ParagraphStyle(
            name='TraceHeader',
            parent=styles['Heading3'],
            fontSize=12,
            textColor=self.TN_BLUE,
            spaceBefore=10,
            spaceAfter=5,
            fontName='Helvetica-Bold'
        ))
        
        return styles

    def generate_ulb_report(self, mp_id, ulb_info, findings, data_loader=None):
        """Generate Standard PDF report - FLATTENED VERSION (No Card Wrapper)"""
        filename = f"Audit_Report_{ulb_info['municipality_name'].replace(' ', '_')}_ID{mp_id}.pdf"
        filepath = self.output_folder / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1.5*cm,
            leftMargin=1.5*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        styles = self._create_styles()
        story = []
        
        # 1. HEADER
        story.append(Paragraph("Tamil Nadu State Finance Commission", styles['ReportTitle']))
        story.append(Paragraph("ULB Questionnaire – Data Re-Verification Report", styles['ReportSubtitle']))
        story.append(Spacer(1, 0.3*cm))
        
        # 2. METADATA TABLE
        meta_data_content = [
            ["Municipality Name", ulb_info.get('municipality_name', 'N/A')],
            ["District Name", ulb_info.get('district_name', 'N/A')],
            ["ULB ID", str(mp_id)],
            ["Report Date", datetime.now().strftime('%d-%b-%Y')]
        ]
        
        t_meta = Table(meta_data_content, colWidths=[4.5*cm, None])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e9ecef')),
            ('BACKGROUND', (1, 0), (1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
            ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#495057')),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 0.4*cm))
        
        # 3. INTRO BOX
        intro_text = (
            "<b>Audit Summary:</b> This report highlights questionnaire values that appear "
            "inconsistent or unusual. Please verify the data entered in the original form. "
            "Below each issue, the system explains why the value was flagged based on "
            "standard municipal norms."
        )
        t_intro = Table([[Paragraph(intro_text, styles['IntroBox'])]], colWidths=[None])
        t_intro.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e3f2fd')),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LINEABOVE', (0, 0), (-1, 0), 3, self.TN_BLUE),
        ]))
        story.append(t_intro)
        story.append(Spacer(1, 0.5*cm))
        
        # 4. FINDINGS LOOP
        if not findings:
            story.append(Paragraph("No inconsistencies found. Data verification passed.", styles['Normal']))
        else:
            # Sort findings by part
            findings_by_part = {}
            for f in findings:
                part = str(f.get('part_no', '99'))
                if part not in findings_by_part: findings_by_part[part] = []
                findings_by_part[part].append(f)
            
            part_map = {
                '1': 'PART I – DEMOGRAPHICS AND GEOGRAPHY',
                '2': 'PART II – HUMAN RESOURCES',
                '3': 'PART III – ACCOUNTS',
                '4': 'PART IV – TAXATION AND DCB',
                '5': 'PART V – LIABILITIES',
                '6': 'PART VI – CAPITAL WORKS',
                '7': 'PART VII – ASSETS',
                '8': 'PART VIII – SERVICE LEVELS',
                '9': 'PART IX – FUTURE NEEDS'
            }
            
            def get_part_sort(k):
                try: return int(k.split(',')[0]) 
                except: return 99

            for part_key in sorted(findings_by_part.keys(), key=get_part_sort):
                # A. Part Header
                part_name = part_map.get(part_key, f"PART {part_key} – GENERAL")
                header_table = Table([[Paragraph(part_name, styles['PartHeader'])]], colWidths=[None])
                header_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), self.TN_BLUE),
                    ('LEFTPADDING', (0, 0), (-1, -1), 10),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ]))
                story.append(KeepTogether([header_table, Spacer(1, 0.3*cm)]))

                # B. Findings Cards (Flattened to prevent KeepTogether crashes)
                for f in findings_by_part[part_key]:
                    processed = self._build_finding_components(f)
                    
                    # --- OVERRIDE WITH RAW DATA IF AVAILABLE ---
                    if data_loader:
                        raw_fields = self._get_raw_field_values(mp_id, f, data_loader)
                        if raw_fields:
                            processed['captured_values'] = raw_fields

                    # --- B.1 Finding Header ---
                    rule_title = f"{processed['rule_id']} – {processed['check_label']}"
                    title_para = Paragraph(rule_title, styles['FindingTitle'])
                    
                    severity = processed['severity'].upper()
                    sev_color = self.SEVERITY_COLORS.get(severity, colors.grey)
                    sev_text_color = self.SEVERITY_TEXT_COLORS.get(severity, colors.black)
                    
                    sev_badge_style = ParagraphStyle(
                        'SeverityBadge', parent=styles['Normal'],
                        fontSize=9, textColor=sev_text_color,
                        fontName='Helvetica-Bold', alignment=TA_CENTER
                    )
                    
                    badge_width = max(2*cm, len(severity) * 0.18*cm)
                    header_data = [[title_para, Paragraph(severity, sev_badge_style)]]
                    t_header = Table(header_data, colWidths=[None, badge_width])
                    t_header.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, -1), self.LIGHT_GRAY),
                        ('BACKGROUND', (1, 0), (1, 0), sev_color),
                        ('LINEBELOW', (0, 0), (-1, -1), 1, self.BORDER_GRAY),
                        ('LEFTPADDING', (0, 0), (0, 0), 8),
                        ('RIGHTPADDING', (1, 0), (1, 0), 8),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ]))
                    story.append(t_header)
                    story.append(Spacer(1, 0.2*cm))
                    
                    # --- B.2 Data Table ---
                    if processed['captured_values']:
                        table_data = [["Field Name", "Value Entered"]]
                        for item in processed['captured_values']:
                            table_data.append([item['label'], str(item['value'])])
                            
                        t_data = Table(table_data, colWidths=[9*cm, 6*cm])
                        t_data.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f3f5')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#495057')),
                            ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                            ('FONT', (0, 1), (-1, -1), 'Courier', 9),
                            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#212529')),
                            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor('#dee2e6')),
                            ('LINEBELOW', (0, 1), (-1, -1), 0.5, colors.HexColor('#eeeeee')),
                            ('LEFTPADDING', (0, 0), (-1, -1), 6),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                        ]))
                        story.append(t_data)
                        story.append(Spacer(1, 0.25*cm))
                    
                    # --- B.3 Metric Table ---
                    if processed['metric_data']:
                        m = processed['metric_data']
                        t_metric_data = [
                            ["Calculated Metric / Rule", "Result", "Expected"],
                            [m['rule'], str(m['result']), str(m['expected'])]
                        ]
                        t_metric = Table(t_metric_data, colWidths=[7*cm, 4*cm, 4*cm])
                        t_metric.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f3f5')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#495057')),
                            ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                            ('FONT', (0, 1), (-1, 1), 'Courier', 9),
                            ('TEXTCOLOR', (0, 1), (-1, 1), colors.HexColor('#212529')),
                            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor('#dee2e6')),
                            ('LEFTPADDING', (0, 0), (-1, -1), 6),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ]))
                        story.append(t_metric)
                        story.append(Spacer(1, 0.25*cm))
                    
                    # --- B.4 Note Text ---
                    full_note = f"{processed['finding_text']} {processed['why_text']}"
                    story.append(Paragraph(full_note, styles['NoteText']))
                    
                    # --- B.5 Separator (Replaces Card Wrapper) ---
                    story.append(Spacer(1, 0.3*cm))
                    story.append(HRFlowable(width="100%", thickness=1, color=self.BORDER_GRAY))
                    story.append(Spacer(1, 0.4*cm))

        # 5. FOOTER
        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph("Generated automatically by State Finance Commission Audit System", styles['Footer']))
        
        doc.build(story)
        self.logger.info(f"[OK] Generated report: {filename}")
        return filepath

    def generate_field_trace_report(self, mp_id: str, ulb_info: Dict[str, Any], findings: List[Dict[str, Any]], data_loader: Any):
        """
        Generate Field Trace Report showing ONLY the original fields and values entered
        for failed validations, plus a summary of the calculated metrics.
        """
        filename = f"Field_Trace_Report_{ulb_info['municipality_name'].replace(' ', '_')}_ID{mp_id}.pdf"
        filepath = self.output_folder / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1.5*cm,
            leftMargin=1.5*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        styles = self._create_styles()
        story = []
        
        # 1. HEADER
        story.append(Paragraph("Tamil Nadu State Finance Commission", styles['ReportTitle']))
        story.append(Paragraph("Questionnaire Field Trace Report", styles['ReportSubtitle']))
        story.append(Spacer(1, 0.3*cm))
        
        # 2. METADATA
        meta_data_content = [
            ["Municipality Name", ulb_info.get('municipality_name', 'N/A')],
            ["District Name", ulb_info.get('district_name', 'N/A')],
            ["ULB ID", str(mp_id)],
            ["Report Date", datetime.now().strftime('%d-%b-%Y')]
        ]
        
        t_meta = Table(meta_data_content, colWidths=[4.5*cm, None])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e9ecef')),
            ('BACKGROUND', (1, 0), (1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
            ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#495057')),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 0.4*cm))
        
        # 3. INTRO
        intro_text = (
            "<b>Usage Guide:</b> This report lists the specific database fields and user-entered values "
            "that contributed to validation failures. Use this document to pinpoint exactly which "
            "entries in the questionnaire need to be reviewed or corrected."
        )
        t_intro = Table([[Paragraph(intro_text, styles['IntroBox'])]], colWidths=[None])
        t_intro.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e3f2fd')),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LINEABOVE', (0, 0), (-1, 0), 3, self.TN_BLUE),
        ]))
        story.append(t_intro)
        story.append(Spacer(1, 0.5*cm))
        
        if not findings:
            story.append(Paragraph("No validation errors found.", styles['Normal']))
            doc.build(story)
            return filepath

        # Group findings by Part
        findings_by_part = {}
        for f in findings:
            part = str(f.get('part_no', '99'))
            if part not in findings_by_part: findings_by_part[part] = []
            findings_by_part[part].append(f)
        
        part_map = {
            '1': 'PART I – DEMOGRAPHICS AND GEOGRAPHY',
            '2': 'PART II – HUMAN RESOURCES',
            '3': 'PART III – ACCOUNTS',
            '4': 'PART IV – TAXATION AND DCB',
            '5': 'PART V – LIABILITIES',
            '6': 'PART VI – CAPITAL WORKS',
            '7': 'PART VII – ASSETS',
            '8': 'PART VIII – SERVICE LEVELS',
            '9': 'PART IX – FUTURE NEEDS'
        }
        
        def get_part_sort(k):
            try: return int(k.split(',')[0]) 
            except: return 99

        for part_key in sorted(findings_by_part.keys(), key=get_part_sort):
            part_findings = findings_by_part[part_key]
            
            # --- PART HEADER ---
            part_name = part_map.get(part_key, f"PART {part_key} – GENERAL")
            header_table = Table([[Paragraph(part_name, styles['PartHeader'])]], colWidths=[None])
            header_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), self.TN_BLUE),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(KeepTogether([header_table, Spacer(1, 0.1*cm)]))
            
            # --- SECTION 1: FIELDS INVOLVED ---
            story.append(Paragraph("1. Fields Involved in Failed Checks", styles['TraceHeader']))
            
            # Deduplicate fields for this part
            unique_fields = []
            seen_codes = set()
            
            for f in part_findings:
                raw_fields = self._get_raw_field_values(mp_id, f, data_loader)
                for rf in raw_fields:
                    if rf['code'] not in seen_codes:
                        seen_codes.add(rf['code'])
                        unique_fields.append(rf)

            # Build Fields Table
            if unique_fields:
                field_data = [["Field Label", "DB Column Code", "Value Entered"]]
                for data in unique_fields:
                    field_data.append([
                        Paragraph(data['label'], styles['Normal']),
                        Paragraph(data['code'], styles['Normal']),
                        data['value']
                    ])
                
                t_fields = Table(field_data, colWidths=[8*cm, 6*cm, 4*cm])
                t_fields.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f3f5')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#495057')),
                    ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                    ('FONT', (0, 1), (-1, -1), 'Helvetica', 9),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ]))
                story.append(t_fields)
            else:
                story.append(Paragraph("No specific fields identified.", styles['Normal']))
            
            story.append(Spacer(1, 0.3*cm))
            
            # --- SECTION 2: METRICS SUMMARY ---
            story.append(Paragraph("2. Problematic Calculated Metrics (Summary)", styles['TraceHeader']))
            
            metric_data_table = [["Rule ID", "Metric Description", "Calculated Result"]]
            for f in part_findings:
                processed = self._build_finding_components(f)
                result = "See Details"
                if processed.get('metric_data'):
                     result = str(processed['metric_data']['result'])
                
                metric_data_table.append([
                    f.get('rule_id', ''),
                    Paragraph(f.get('description', ''), styles['Normal']),
                    result
                ])
                
            t_metrics = Table(metric_data_table, colWidths=[3*cm, 11*cm, 4*cm])
            t_metrics.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#fff3cd')), # Yellowish header for warning
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#856404')),
                ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                ('FONT', (0, 1), (-1, -1), 'Helvetica', 9),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(t_metrics)
            story.append(Spacer(1, 0.6*cm))

        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph("Generated automatically by State Finance Commission Audit System", styles['Footer']))
        
        doc.build(story)
        self.logger.info(f"[OK] Generated Field Trace report: {filename}")
        return filepath

    # =========================================================================
    #  EXCEL & DASHBOARD SYSTEMS
    # =========================================================================

    def generate_ulb_excel_report(self, mp_id, ulb_info, findings):
        """Generate individual ULB audit report Excel with remark entry."""
        filename = f"Audit_Report_{ulb_info['municipality_name'].replace(' ', '_')}_ID{mp_id}.xlsx"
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
        ws["B3"] = ulb_info["municipality_name"]
        ws["A4"] = "District"
        ws["B4"] = ulb_info["district_name"]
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
                components = self._build_finding_components(f)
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
                    'Municipality': ulb['municipality_name'],
                    'District': ulb['district_name'],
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