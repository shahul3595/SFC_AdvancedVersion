import math
import re
import pandas as pd
from pathlib import Path
from typing import List, Dict, Any, Optional

class DataIntelligence:
    """
    Handles data processing, finding parsing, and column metadata logic.
    Extracted from the Data Intelligence Layer of the original ReportGenerator.
    """
    
    def __init__(self):
        self.column_map = self._load_column_map()

    def _load_column_map(self):
        """
        Load optional column label/section mapping from mp-map.xlsx.
        
        NOTE: Path indices adapted for the new 'report_generation' subfolder structure.
        Original: parents[2] for Excel, parents[0] for CSV.
        New: parents[3] for Excel (one level deeper), parents[0] for CSV (assuming it moves with script).
        """
        # Adjusted for being inside scripts/report_generation/
        map_path = Path(__file__).resolve().parents[3] / 'mp-map.xlsx'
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

    def get_field_label(self, column_code: str) -> str:
        if pd.isna(column_code) or str(column_code).strip() == '':
            return 'Calculated Field'
        column_code = str(column_code).strip()
        map_item = self.column_map.get(column_code, {})
        return map_item.get('label') or column_code

    def format_number(self, value):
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

    def get_raw_field_values(self, mp_id: str, finding: dict, data_loader: Any) -> List[Dict]:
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
                label = self.get_field_label(c)
                
                # Fetch Raw Value
                raw_value = "N/A"
                if clean_table:
                    df = data_loader.get_ulb_data(mp_id, clean_table)
                    if df is not None and not df.empty and c in df.columns:
                        val = df[c].iloc[0]
                        raw_value = self.format_number(val)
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
                 label = self.get_field_label(c)
                 raw_value = "N/A"
                 if clean_table:
                     df = data_loader.get_ulb_data(mp_id, clean_table)
                     if df is not None and not df.empty and c in df.columns:
                         val = df[c].iloc[0]
                         raw_value = self.format_number(val)
                 unique_fields[c] = {'label': label, 'value': raw_value, 'code': c}

        return list(unique_fields.values())

    def build_finding_components(self, finding: dict) -> dict:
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
            return [self.get_field_label(c.strip()) for c in str(col_entry).split(',') if c.strip()]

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
                val = self.format_number(match.group('value'))
                bound = self.format_number(match.group('bound'))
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
                p_val = self.format_number(match.group('primary'))
                r_val = self.format_number(match.group('reference'))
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
                val = self.format_number(match.group('value'))
                other = self.format_number(match.group('other'))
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
                val = self.format_number(range_match.group('value'))
                lower = self.format_number(range_match.group('lower'))
                upper = self.format_number(range_match.group('upper'))
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {
                    'rule': check_label,
                    'result': val,
                    'expected': f"{lower} to {upper}"
                }
                finding_text = f"Value {val} is outside expected range."
            elif comp_match:
                val = self.format_number(comp_match.group('value'))
                thresh = self.format_number(comp_match.group('threshold'))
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