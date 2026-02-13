import pandas as pd
import os
import sys
import logging
from datetime import datetime
from pathlib import Path

# Path Setup
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
project_root = os.path.dirname(parent_dir)
sys.path.append(parent_dir)
sys.path.append(project_root)

from generate_full_rule_verification import RuleVerifier

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class DraftGenerator(RuleVerifier):
    def __init__(self, data_folder, rules_file):
        super().__init__(data_folder, rules_file)
        
    def _get_friendly_name(self, col_code):
        if not col_code: return "Unknown Field"
        return self.column_meta.get(col_code, col_code)

    def _get_involved_variables(self, mp_id, rule):
        """
        Fetches ALL columns involved in the rule (Col 1, 2, 3, etc.)
        Returns a formatted string: "Label: Value | Label: Value"
        """
        variables = []
        
        # 1. Identify columns to fetch
        cols_to_fetch = []
        for col_key in ['column_1', 'column_2', 'column_3', 'column_4']:
            if pd.notna(rule.get(col_key)):
                c_str = str(rule.get(col_key))
                if ',' in c_str:
                    cols_to_fetch.extend([c.strip() for c in c_str.split(',')])
                else:
                    cols_to_fetch.append(c_str.strip())
        
        # 2. Identify Tables
        primary_table = self._clean_table_name(rule.get('primary_table'))
        ref_table = self._clean_table_name(rule.get('reference_table'))
        
        seen_cols = set()
        
        # 3. Fetch Values
        for col in cols_to_fetch:
            if col in seen_cols or not col: continue
            seen_cols.add(col)
            
            val = "N/A"
            found = False
            
            # Try Primary Table
            if primary_table:
                df = self.loader.get_ulb_data(mp_id, primary_table)
                if df is not None and col in df.columns and not df.empty:
                    val = df[col].iloc[0]
                    found = True
            
            # Try Ref Table if not found
            if not found and ref_table:
                df = self.loader.get_ulb_data(mp_id, ref_table)
                if df is not None and col in df.columns and not df.empty:
                    val = df[col].iloc[0]
            
            # Format Value
            formatted_val = str(val)
            try:
                if isinstance(val, (int, float)):
                    if abs(val) > 1000:
                        formatted_val = f"{val:,.2f}"
                    else:
                        formatted_val = f"{val}"
            except: pass

            label = self._get_friendly_name(col)
            # Store in format: "Field Name::Value" (Double colon separator)
            variables.append(f"{label}::{formatted_val}")
            
        # Join with "||" for Excel storage
        return " || ".join(variables)

    def generate_draft(self, output_folder):
        logger.info("Step 1: Running validation logic...")
        
        all_findings = []
        
        # Loop through rules
        for idx, rule in self.rules_df.iterrows():
            chk_id = str(rule['checkpoint_id'])
            v_type = str(rule['validation_type']).lower()
            
            try:
                # Run Logic
                df_res = pd.DataFrame()
                if v_type in ['threshold', 'percentage']: df_res = self.process_threshold_rule(rule)
                elif v_type == 'cross_table': df_res = self.process_cross_table_rule(rule)
                elif v_type == 'consistency': df_res = self.process_consistency_rule(rule)
                elif v_type in ['outlier_iqr', 'outlier_zscore']: df_res = self.process_statistical_rule(rule)
                elif v_type == 'completeness': df_res = self.process_completeness_rule(rule)
                
                if df_res.empty: continue
                
                # Filter Failures
                failures = df_res[df_res['Pass/Fail'].astype(str).isin(['1', '1.0', 'Fail'])]
                
                for _, row in failures.iterrows():
                    # Get the Raw Data Payload (e.g., "Population::500 || Area::10")
                    raw_payload = self._get_involved_variables(row['mp_id'], rule)

                    all_findings.append({
                        'ULB ID': row['mp_id'],
                        'Municipality': row.get('ULB Name'),
                        'District': row.get('District'),
                        'Part': str(rule.get('part', 'General')),
                        'Rule ID': chk_id,
                        'Metric Description': rule.get('description'),
                        'Raw Data Payload': raw_payload,  # <--- THIS IS THE KEY FIX
                        'System Logic': row.get('Detail', 'Check Failed'),
                        'Auditor Comment': '', 
                        'Include in PDF': 'TRUE'
                    })
                    
            except Exception as e:
                pass

        # Save to Excel
        if all_findings:
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"Draft_Audit_Findings_{timestamp}.xlsx"
            filepath = os.path.join(output_folder, filename)
            
            df = pd.DataFrame(all_findings)
            df.to_excel(filepath, index=False)
            
            # Auto-adjust column width for readability
            try:
                import openpyxl
                wb = openpyxl.load_workbook(filepath)
                ws = wb.active
                ws.column_dimensions['G'].width = 50 # Raw Data Payload
                ws.column_dimensions['H'].width = 40 # System Logic
                ws.column_dimensions['I'].width = 40 # Auditor Comment
                wb.save(filepath)
            except: pass

            logger.info(f"✅ Draft Excel generated: {filepath}")
            logger.info("👉 Check column 'Raw Data Payload'. It contains the input values (e.g. 'Pop::500 || Area::10').")
        else:
            logger.info("No errors found.")

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    RULES_FILE = os.path.join(BASE_DIR, 'config', 'ValidationRules_v1_Corrected.csv')
    OUTPUT_DIR = os.path.join(BASE_DIR, 'Rule_Validation_Excels')
    
    gen = DraftGenerator(DATA_DIR, RULES_FILE)
    gen.generate_draft(OUTPUT_DIR)