"""
Cross-Table Validator - Validates consistency across different tables
"""

import pandas as pd
from typing import Optional, Dict, Any


class CrossTableValidator:
    """Validates relationships between values in different tables"""
    
    def __init__(self, calc_engine, data_loader):
        """
        Args:
            calc_engine: CalculationEngine instance
            data_loader: DataLoader instance
        """
        self.calc_engine = calc_engine
        self.data_loader = data_loader
    
    def validate(self, mp_id: str, rule: pd.Series, ulb_data: pd.DataFrame,
                 create_finding_func, create_error_finding_func) -> Optional[Dict[str, Any]]:
        """
        Check cross-table rule
        
        Args:
            mp_id: Municipality ID
            rule: Rule configuration
            ulb_data: Primary table data
            create_finding_func: Function to create findings
            create_error_finding_func: Function to create error findings
            
        Returns:
            Finding dict if mismatch found, None otherwise
        """
        ref_table = rule.get('reference_table')
        if pd.isna(ref_table):
            return None
        
        if str(ref_table).startswith('mp_'):
            parts = str(ref_table).split('_')
            if len(parts) > 2:
                ref_table = '_'.join(parts[2:])
        
        ref_data = self.data_loader.get_ulb_data(mp_id, ref_table)
        if ref_data is None or ref_data.empty:
            return None
        
        val1, err1 = self.calc_engine._get_column_value(rule['column_1'], ulb_data)
        if err1:
            if "non-numeric" in err1.lower():
                return None
            return create_error_finding_func(mp_id, rule, f"Primary: {err1}")
        
        val2, err2 = self.calc_engine._get_column_value(rule['column_2'], ref_data)
        if err2:
            if "non-numeric" in err2.lower():
                return None
            return create_error_finding_func(mp_id, rule, f"Reference: {err2}")
        
        operator = str(rule.get('operator', '=')).strip()
        try:
            failed = False
            if operator in ['=', '==']:
                tolerance = max(abs(val2) * 0.01, 0.01)
                failed = abs(val1 - val2) > tolerance
                detail = f"{val1:.2f} != {val2:.2f}"
            elif operator == '>=':
                failed = not (val1 >= val2)
                detail = f"{val1:.2f} not >= {val2:.2f}"
            elif operator == '<=':
                failed = not (val1 <= val2)
                detail = f"{val1:.2f} not <= {val2:.2f}"
            elif operator == '>':
                failed = not (val1 > val2)
                detail = f"{val1:.2f} not > {val2:.2f}"
            elif operator == '<':
                failed = not (val1 < val2)
                detail = f"{val1:.2f} not < {val2:.2f}"
            
            if failed:
                detail_text = (
                    f"Cross-table mismatch: primary column '{rule['column_1']}' = {val1:.2f}, "
                    f"reference column '{rule['column_2']}' = {val2:.2f}"
                )
                return create_finding_func(mp_id, rule, detail_text)
        except Exception as e:
            return create_error_finding_func(mp_id, rule, f"Cross-table error: {str(e)}")
        return None
