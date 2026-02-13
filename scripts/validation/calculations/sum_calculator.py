"""
Sum Calculator - Sums multiple column values
"""

import pandas as pd
from typing import Optional, Tuple
from .base_calculator import BaseCalculator


class SumCalculator(BaseCalculator):
    """Sums values from column_1, column_2, column_3, column_4"""
    
    def calculate(self, rule: pd.Series, ulb_data: pd.DataFrame) -> Tuple[Optional[float], Optional[str]]:
        total = 0
        cols_used = []
        for col_key in ['column_1', 'column_2', 'column_3', 'column_4']:
            if pd.notna(rule.get(col_key)):
                val, err = self.extractor.get_column_value(rule[col_key], ulb_data)
                if err:
                    return None, f"{col_key}: {err}"
                total += val
                cols_used.append(col_key)
        
        if not cols_used:
            return None, "No columns specified for sum"
        return total, None
