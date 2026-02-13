"""
CAGR Calculator - Calculates Compound Annual Growth Rate
"""

import pandas as pd
from typing import Optional, Tuple
from .base_calculator import BaseCalculator


class CAGRCalculator(BaseCalculator):
    """Calculates CAGR: ((final_value / initial_value) ^ (1/years) - 1) * 100"""
    
    def calculate(self, rule: pd.Series, ulb_data: pd.DataFrame) -> Tuple[Optional[float], Optional[str]]:
        val_final, err1 = self.extractor.get_column_value(rule['column_1'], ulb_data)
        if err1:
            return None, f"Final value: {err1}"
        val_initial, err2 = self.extractor.get_column_value(rule['column_2'], ulb_data)
        if err2:
            return None, f"Initial value: {err2}"
        if val_initial <= 0 or val_final <= 0:
            return None, "Values must be positive for CAGR"
        years = 14
        if pd.notna(rule.get('time_period')):
            try:
                years = int(''.join(filter(str.isdigit, str(rule['time_period']))))
            except:
                pass
        cagr = (pow(val_final / val_initial, 1 / years) - 1) * 100
        return cagr, None
