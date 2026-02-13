"""
Row Consistency Validator - Validates rules row-by-row
"""
import pandas as pd
import logging
from typing import Optional, Dict, Any, List

class RowConsistencyValidator:
    def __init__(self):
        self.logger = logging.getLogger(__name__)

    def validate(self, mp_id: str, rule: pd.Series, ulb_data: pd.DataFrame, 
                 create_finding_func) -> List[Dict[str, Any]]:
        findings = []
        
        # 1. Apply Filters (if configured)
        df_to_check = self._filter_rows(ulb_data, rule)
        if df_to_check.empty:
            return findings

        # 2. Identify ID Column (Fallback to index if missing)
        row_id_col = rule.get('row_id_column')
        if pd.isna(row_id_col) or row_id_col not in df_to_check.columns:
            row_id_col = None

        col1_name = rule.get('column_1')
        col2_name = rule.get('column_2')
        operator = rule.get('operator', '=')
        
        # 3. Iterate Rows
        for index, row in df_to_check.iterrows():
            try:
                # Determine Row Identifier
                if row_id_col:
                    row_id_val = str(row[row_id_col])
                else:
                    # Fallback: Try to find a "name" column, else use Row #
                    name_cols = [c for c in df_to_check.columns if 'name' in c.lower()]
                    if name_cols:
                        row_id_val = str(row[name_cols[0]])
                    else:
                        row_id_val = f"Row {index+1}"

                # Extract Values
                val1 = self._get_value(row, col1_name, rule.get('value_mode_col1', 'column'))
                val2 = self._get_value(row, col2_name, rule.get('value_mode_col2', 'column'))

                if val1 is None or val2 is None:
                    continue

                # Check Logic
                if self._check_failure(val1, val2, operator):
                    detail = (f"{row_id_val} → {col1_name} ({val1}) {operator} {col2_name} ({val2})")
                    findings.append(create_finding_func(mp_id, rule, detail, val1))

            except Exception as e:
                # Log strictly unique errors to avoid spamming logs
                continue

        return findings

    def _get_value(self, row: pd.Series, source: Any, mode: str) -> Optional[float]:
        try:
            if str(mode).lower().strip() == 'constant':
                return float(source)
            
            if pd.isna(source) or source not in row.index:
                return None
            
            val = row[source]
            if pd.isna(val): return None
            
            if isinstance(val, str):
                val = val.replace(',', '').replace(' ', '')
                if val == '': return None
            
            return float(val)
        except:
            return None

    def _filter_rows(self, df: pd.DataFrame, rule: pd.Series) -> pd.DataFrame:
        filter_col = rule.get('row_filter_column')
        if pd.isna(filter_col) or filter_col not in df.columns:
            return df
            
        op = str(rule.get('row_filter_operator', '=')).strip()
        target_val = rule.get('row_filter_value')
        
        # Simple string/numeric comparison helper
        def check(x):
            try:
                # Try numeric first
                fv = float(x)
                tv = float(target_val)
                if op == '=': return fv == tv
                if op == '!=': return fv != tv
                if op == '>': return fv > tv
                if op == '<': return fv < tv
            except:
                # Fallback to string
                fs = str(x).lower().strip()
                ts = str(target_val).lower().strip()
                if op == '=': return fs == ts
                if op == '!=': return fs != ts
                if op == 'in': return ts in fs
            return False

        return df[df[filter_col].apply(check)]

    def _check_failure(self, val1: float, val2: float, operator: str) -> bool:
        # Returns TRUE if the validation FAILS
        if operator in ['=', '==']: return abs(val1 - val2) > 0.01
        if operator == '!=': return abs(val1 - val2) <= 0.01
        if operator == '>=': return not (val1 >= val2)
        if operator == '<=': return not (val1 <= val2)
        if operator == '>': return not (val1 > val2)
        if operator == '<': return not (val1 < val2)
        return False