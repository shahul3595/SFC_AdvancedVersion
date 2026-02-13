"""
Percentage Calculator - Calculates percentage between two values
"""

import pandas as pd
from typing import Optional, Tuple
from .base_calculator import BaseCalculator


class PercentageCalculator(BaseCalculator):
    """Calculates percentage: (column_1 / column_2) * 100"""
    
    def calculate(self, rule: pd.Series, ulb_data: pd.DataFrame) -> Tuple[Optional[float], Optional[str]]:
        val1, err1 = self.extractor.get_column_value(rule['column_1'], ulb_data)
        if err1:
            return None, f"Numerator: {err1}"
        val2, err2 = self.extractor.get_column_value(rule['column_2'], ulb_data)
        if err2:
            return None, f"Denominator: {err2}"
        if val2 == 0:
            return None, "Division by zero"
        return (val1 / val2) * 100, None
