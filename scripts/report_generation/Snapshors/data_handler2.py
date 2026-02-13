import pandas as pd
import math
from pathlib import Path
from typing import List, Dict, Any

class DataHandler:
    def __init__(self):
        self.column_map = self._load_column_map()

    def _load_column_map(self):
        """Load optional column label/section mapping."""
        # Note: parents[2] adjusted to parents[3] because we are one folder deeper now
        map_path = Path(__file__).resolve().parents[3] / 'mp-map.xlsx'
        csv_path = Path(__file__).resolve().parents[1] / 'column_metadata.csv'

        mapping = {}
        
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
        
        if abs(numeric) >= 100:
            return f"{numeric:,.0f}"
        if abs(numeric) >= 10:
            return f"{numeric:,.1f}".rstrip('0').rstrip('.')
        return f"{numeric:,.2f}".rstrip('0').rstrip('.')

    def get_raw_field_values(self, mp_id: str, finding: dict, data_loader: Any) -> List[Dict]:
        """Fetches actual raw values from DataLoader."""
        if not data_loader:
            return []
            
        unique_fields = {}
        
        def process_col(col_key, table_key):
            col_str = finding.get(col_key)
            tbl_str = finding.get(table_key)
            
            if pd.isna(col_str) or str(col_str).strip() == '':
                return
            
            cols = [c.strip() for c in str(col_str).split(',') if c.strip()]
            
            clean_table = tbl_str
            if pd.notna(tbl_str) and str(tbl_str).startswith('mp_'):
                 parts = str(tbl_str).split('_')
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
                    elif df is None:
                        raw_value = "(Table Not Found)"
                    else:
                        raw_value = "(Field Not Found)"
                
                unique_fields[c] = {'label': label, 'value': raw_value, 'code': c}

        process_col('column_1', 'primary_table')
        
        if pd.notna(finding.get('column_2')):
             tbl = finding.get('reference_table') if pd.notna(finding.get('reference_table')) else finding.get('primary_table')
             # Logic to process second column group (simplified call for brevity, same logic as above)
             # In full implementation, reuse process_col logic logic adapted for column_2
             pass # (Assuming reuse of logic similar to original file)
             
             # Re-implementing specific check for col 2 to ensure correctness:
             col_str = finding.get('column_2')
             cols = [c.strip() for c in str(col_str).split(',') if c.strip()]
             clean_table = tbl
             if pd.notna(tbl) and str(tbl).startswith('mp_'):
                 parts = str(tbl).split('_')
                 if len(parts) > 2: clean_table = '_'.join(parts[2:])
            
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