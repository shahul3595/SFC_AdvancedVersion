import pandas as pd
import os
import sys
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

# ReportLab Imports
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, 
    Spacer, 
    Table, 
    TableStyle, 
    Paragraph, 
    KeepTogether, 
    HRFlowable,
    PageBreak
)

# -----------------------------------------------------------------------------
# Path Setup
# -----------------------------------------------------------------------------
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir) # scripts/
project_root = os.path.dirname(parent_dir) # Project Root
sys.path.append(parent_dir) 
sys.path.append(project_root)

# Import existing core modules
from generate_full_rule_verification import RuleVerifier

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class PartWiseErrorReporter:
    """
    Generates per-ULB PDF reports focusing on Data Entry Errors.
    Layout: Prominent Field/Value -> Footnote explaining the Rule Failure.
    """
    
    def __init__(self, data_folder, rules_file, output_folder):
        # Initialize the engine to load data and rules
        self.verifier = RuleVerifier(data_folder, rules_file)
        self.column_meta = self.verifier.column_meta
        self.loader = self.verifier.loader
        
        # Output Folder Setup
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.output_folder = Path(output_folder) / f"Error_Reports_ULB_Wise_{timestamp}"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        # Styling Constants
        self.TN_BLUE = colors.HexColor('#1e4c8c')
        self.TEXT_DARK = colors.HexColor('#333333')
        self.TEXT_LIGHT = colors.HexColor('#666666')
        self.BG_LIGHT = colors.HexColor('#f8f9fa')
        self.BORDER_GRAY = colors.HexColor('#e0e0e0')

    # =========================================================================
    #  HELPER: Data Extraction (Reused Logic)
    # =========================================================================
    
    def _get_friendly_name(self, col_code):
        """Get friendly name from metadata"""
        if not col_code: return "Unknown Field"
        return self.column_meta.get(col_code, col_code)

    def _get_raw_values_for_rule(self, mp_id, rule):
        """
        Fetches raw data for columns involved in a specific rule.
        Returns list of dicts: [{'code': 'p1..', 'label': 'Area', 'value': 500}]
        """
        raw_data = []
        
        # Identify columns to fetch
        cols_to_fetch = []
        for col_key in ['column_1', 'column_2', 'column_3']:
            if pd.notna(rule.get(col_key)):
                c_str = str(rule.get(col_key))
                # Handle comma separated columns
                if ',' in c_str:
                    cols_to_fetch.extend([c.strip() for c in c_str.split(',')])
                else:
                    cols_to_fetch.append(c_str.strip())
        
        # Identify Tables
        primary_table = self.verifier._clean_table_name(rule.get('primary_table'))
        ref_table = self.verifier._clean_table_name(rule.get('reference_table'))
        
        seen_cols = set()
        
        for col in cols_to_fetch:
            if col in seen_cols: continue
            seen_cols.add(col)
            
            val = "N/A"
            found = False
            
            # Try Primary Table
            if primary_table:
                df = self.loader.get_ulb_data(mp_id, primary_table)
                if df is not None and col in df.columns:
                    val = df[col].iloc[0]
                    found = True
            
            # Try Ref Table if not found
            if not found and ref_table:
                df = self.loader.get_ulb_data(mp_id, ref_table)
                if df is not None and col in df.columns:
                    val = df[col].iloc[0]
            
            # Format Value
            formatted_val = str(val)
            try:
                if isinstance(val, (int, float)):
                    if abs(val) > 1000:
                        formatted_val = f"{val:,.2f}"
                    else:
                        formatted_val = f"{val}"
            except:
                pass

            raw_data.append({
                'code': col,
                'label': self._get_friendly_name(col),
                'value': formatted_val
            })
            
        return raw_data

    # =========================================================================
    #  VISUAL: Styles Definition
    # =========================================================================
    
    def _create_styles(self):
        styles = getSampleStyleSheet()
        
        styles.add(ParagraphStyle(
            name='ReportTitle', parent=styles['Heading1'],
            fontSize=22, textColor=self.TN_BLUE, alignment=1, spaceAfter=20, fontName='Helvetica-Bold'
        ))
        
        styles.add(ParagraphStyle(
            name='PartHeader', parent=styles['Heading2'],
            fontSize=14, textColor=colors.white, backColor=self.TN_BLUE,
            spaceBefore=15, spaceAfter=10, leftIndent=5, rightIndent=5,
            leading=20, fontName='Helvetica-Bold'
        ))
        
        styles.add(ParagraphStyle(
            name='FieldLabel', parent=styles['Normal'],
            fontSize=10, textColor=self.TEXT_LIGHT, fontName='Helvetica'
        ))
        
        styles.add(ParagraphStyle(
            name='FieldValue', parent=styles['Normal'],
            fontSize=12, textColor=self.TEXT_DARK, fontName='Helvetica-Bold'
        ))
        
        styles.add(ParagraphStyle(
            name='FootnoteRule', parent=styles['Normal'],
            fontSize=9, textColor=colors.HexColor('#dc3545'), fontName='Helvetica-Bold'
        ))
        
        styles.add(ParagraphStyle(
            name='FootnoteDetail', parent=styles['Normal'],
            fontSize=9, textColor=self.TEXT_LIGHT, fontName='Helvetica-Oblique'
        ))
        
        return styles

    # =========================================================================
    #  CORE: PDF Generation Logic
    # =========================================================================

    def generate_all_reports(self):
        """Main loop to generate reports for all ULBs"""
        
        # 1. Run Verification Logic first (to get all failures)
        logger.info("Running verification engine to detect errors...")
        
        # We need to run the verifier logic manually to capture findings per ULB
        # This mirrors RuleVerifier.generate_excel but keeps data in memory
        
        ulb_findings = {} # {mp_id: [list of finding dicts]}
        
        total_rules = len(self.verifier.rules_df)
        
        for idx, rule in self.verifier.rules_df.iterrows():
            chk_id = str(rule['checkpoint_id'])
            v_type = str(rule['validation_type']).lower()
            
            # Process rule
            try:
                df_res = pd.DataFrame()
                if v_type == 'threshold' or v_type == 'percentage': df_res = self.verifier.process_threshold_rule(rule)
                elif v_type == 'cross_table': df_res = self.verifier.process_cross_table_rule(rule)
                elif v_type == 'consistency': df_res = self.verifier.process_consistency_rule(rule)
                elif v_type in ['outlier_iqr', 'outlier_zscore']: df_res = self.verifier.process_statistical_rule(rule)
                elif v_type == 'completeness': df_res = self.verifier.process_completeness_rule(rule)
                
                if df_res.empty: continue
                
                # Filter failures
                failures = df_res[df_res['Pass/Fail'].astype(str).isin(['1', '1.0', 'Fail'])]
                
                for _, row in failures.iterrows():
                    mp_id = row['mp_id']
                    if mp_id not in ulb_findings: ulb_findings[mp_id] = []
                    
                    ulb_findings[mp_id].append({
                        'rule': rule,
                        'detail': row.get('Detail', row.get('Missing/Zero Cols', 'Failure')),
                        'calc_val': row.get('Calculated Value', row.get('Calculated Ratio', '')),
                        'val1': row.get('Val 1 (Raw)', row.get('Primary Value', '')),
                        'val2': row.get('Val 2 (Raw)', row.get('Ref Value', ''))
                    })
                    
            except Exception as e:
                logger.warning(f"Skipping rule {chk_id}: {e}")

        # 2. Generate PDF per ULB
        logger.info(f"Generating PDF reports for {len(ulb_findings)} ULBs with errors...")
        
        for mp_id, findings in ulb_findings.items():
            ulb_info = self.verifier.loader.get_ulb_info(mp_id)
            self._create_ulb_pdf(mp_id, ulb_info, findings)

    def _create_ulb_pdf(self, mp_id, ulb_info, findings):
        """Creates the PDF for a single ULB"""
        
        filename = f"{ulb_info.get('municipality_name', 'ULB')}_{mp_id}_Error_Report.pdf"
        filepath = self.output_folder / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1.5*cm, leftMargin=1.5*cm,
            topMargin=1.5*cm, bottomMargin=1.5*cm
        )
        
        styles = self._create_styles()
        story = []
        
        # --- HEADER ---
        story.append(Paragraph("Data Entry Error Report", styles['ReportTitle']))
        
        # Meta Table
        meta_data = [
            ["Municipality:", ulb_info.get('municipality_name', 'N/A')],
            ["District:", ulb_info.get('district_name', 'N/A')],
            ["ULB ID:", str(mp_id)],
            ["Date:", datetime.now().strftime('%d-%b-%Y')]
        ]
        t_meta = Table(meta_data, colWidths=[3.5*cm, 10*cm], hAlign='LEFT')
        t_meta.setStyle(TableStyle([
            ('FONT', (0,0), (0,-1), 'Helvetica-Bold', 10),
            ('TEXTCOLOR', (0,0), (0,-1), self.TN_BLUE),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 1*cm))
        
        # --- GROUP BY PART ---
        findings_by_part = {}
        for f in findings:
            part = str(f['rule'].get('part', 'General'))
            if part not in findings_by_part: findings_by_part[part] = []
            findings_by_part[part].append(f)
            
        def sort_key(k):
            try: return int(k)
            except: return 99
            
        for part in sorted(findings_by_part.keys(), key=sort_key):
            # Part Header
            story.append(Paragraph(f"PART {part}", styles['PartHeader']))
            
            for finding in findings_by_part[part]:
                rule = finding['rule']
                chk_id = rule['checkpoint_id']
                desc = rule['description']
                detail = finding['detail']
                
                # Get Raw Data (The "Prominent" part)
                raw_data = self._get_raw_values_for_rule(mp_id, rule)
                
                if not raw_data:
                    # Fallback if raw data fetching fails
                    raw_data = [{'label': 'Columns used in calculation', 'value': 'Check raw data', 'code': ''}]

                # 1. THE PROMINENT DATA TABLE
                data_rows = []
                for item in raw_data:
                    # Row 1: Label
                    data_rows.append([Paragraph(item['label'], styles['FieldLabel'])])
                    # Row 2: Value (Large)
                    data_rows.append([Paragraph(str(item['value']), styles['FieldValue'])])
                    # Row 3: Spacer
                    data_rows.append([Spacer(1, 0.1*cm)])

                t_data = Table(data_rows, colWidths=[17*cm])
                t_data.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,-1), self.BG_LIGHT),
                    ('LEFTPADDING', (0,0), (-1,-1), 12),
                    ('RIGHTPADDING', (0,0), (-1,-1), 12),
                    ('TOPPADDING', (0,0), (-1,-1), 2),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                    ('GRID', (0,0), (-1,-1), 0.5, colors.white), # Invisible grid for spacing
                ]))
                
                # 2. THE FOOTNOTE (Reason)
                footnote_text = f"<b>Suspected Error:</b> [{chk_id}] {desc} <br/> <b>Why:</b> {detail}"
                t_foot = Table([[Paragraph(footnote_text, styles['FootnoteDetail'])]], colWidths=[17*cm])
                t_foot.setStyle(TableStyle([
                    ('LEFTPADDING', (0,0), (-1,-1), 12),
                    ('TOPPADDING', (0,0), (-1,-1), 4),
                    ('LINEABOVE', (0,0), (-1,0), 0.5, self.BORDER_GRAY),
                ]))

                # Keep data + footnote together
                container = [t_data, t_foot, Spacer(1, 0.6*cm)]
                story.append(KeepTogether(container))
                
        # Footer
        story.append(Spacer(1, 1*cm))
        story.append(HRFlowable(width="100%", thickness=1, color=self.BORDER_GRAY))
        story.append(Paragraph("Generated by ULB Audit Framework", ParagraphStyle('tiny', fontSize=8, textColor=colors.grey, alignment=1)))

        doc.build(story)
        logger.info(f"  -> Created {filename}")

if __name__ == "__main__":
    # Define paths
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    RULES_FILE = os.path.join(BASE_DIR, 'config', 'ValidationRules_v1_Corrected.csv')
    OUTPUT_DIR = os.path.join(BASE_DIR, 'Rule_Validation_Excels')
    
    if not os.path.exists(RULES_FILE):
        print(f"Error: Rules file not found at {RULES_FILE}")
        sys.exit(1)

    reporter = PartWiseErrorReporter(DATA_DIR, RULES_FILE, OUTPUT_DIR)
    reporter.generate_all_reports()