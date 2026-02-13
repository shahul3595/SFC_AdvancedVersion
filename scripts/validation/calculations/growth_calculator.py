"""
Growth Rate Calculator - Calculates simple growth rate percentage
"""

import pandas as pd
from typing import Optional, Tuple
from .base_calculator import BaseCalculator


class GrowthRateCalculator(BaseCalculator):
    """Calculates growth rate: ((final - initial) / initial) * 100"""
    
    def calculate(self, rule: pd.Series, ulb_data: pd.DataFrame) -> Tuple[Optional[float], Optional[str]]:
        val_final, err1 = self.extractor.get_column_value(rule['column_1'], ulb_data)
        if err1:
            return None, f"Final value: {err1}"
        val_initial, err2 = self.extractor.get_column_value(rule['column_2'], ulb_data)
        if err2:
            return None, f"Initial value: {err2}"
        if val_initial == 0:
            return None, "Initial value cannot be zero"
        growth = ((val_final - val_initial) / val_initial) * 100
        return growth, None
