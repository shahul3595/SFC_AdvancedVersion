"""
Consistency Validator - Validates consistency between column values
"""

import pandas as pd
from typing import Optional, Dict, Any


class ConsistencyValidator:
    """Validates consistency relationships between columns"""
    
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
        Check consistency rule
        
        Args:
            mp_id: Municipality ID
            rule: Rule configuration
            ulb_data: ULB data DataFrame
            create_finding_func: Function to create findings
            create_error_finding_func: Function to create error findings
            
        Returns:
            Finding dict if inconsistent, None otherwise
        """
        calc_type = str(rule.get('calculation_type', '')).strip().lower()

        if calc_type == 'difference' and pd.notna(rule.get('column_3')):
            expected_val, err1 = self.calc_engine._get_column_value(rule['column_1'], ulb_data)
            if err1:
                if "non-numeric" in err1.lower():
                    return None
                return create_error_finding_func(mp_id, rule, f"Column 1: {err1}")

            minuend, err2 = self.calc_engine._get_column_value(rule['column_2'], ulb_data)
            if err2:
                if "non-numeric" in err2.lower():
                    return None
                return create_error_finding_func(mp_id, rule, f"Column 2: {err2}")

            subtrahend, err3 = self.calc_engine._get_column_value(rule['column_3'], ulb_data)
            if err3:
                if "non-numeric" in err3.lower():
                    return None
                return create_error_finding_func(mp_id, rule, f"Column 3: {err3}")

            val1 = expected_val
            val2 = minuend - subtrahend
        else:
            val1, err1 = self.calc_engine._get_column_value(rule['column_1'], ulb_data)
            if err1:
                if "non-numeric" in err1.lower():
                    return None
                return create_error_finding_func(mp_id, rule, f"Column 1: {err1}")

            val2, err2 = self.calc_engine._get_column_value(rule['column_2'], ulb_data)
            if err2:
                if "non-numeric" in err2.lower():
                    return None
                return create_error_finding_func(mp_id, rule, f"Column 2: {err2}")
        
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
                return create_finding_func(mp_id, rule, f"Consistency: {detail}")
        except Exception as e:
            return create_error_finding_func(mp_id, rule, f"Consistency error: {str(e)}")
        return None
