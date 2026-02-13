"""
Calculation Engine - Main interface for performing calculations with factory pattern
"""

import pandas as pd
from typing import Optional, Tuple
from ..extractors.column_value_extractor import ColumnValueExtractor
from .ratio_calculator import RatioCalculator
from .percentage_calculator import PercentageCalculator
from .sum_calculator import SumCalculator
from .difference_calculator import DifferenceCalculator
from .cagr_calculator import CAGRCalculator
from .growth_calculator import GrowthRateCalculator


class CalculationEngine:
    """
    Main calculation engine that delegates to specific calculator classes.
    Uses factory pattern to select appropriate calculator based on calculation type.
    """
    
    def __init__(self):
        self.extractor = ColumnValueExtractor()
        
        # Factory mapping: calculation_type -> Calculator class
        self.calculators = {
            'ratio': RatioCalculator(self.extractor),
            'percentage': PercentageCalculator(self.extractor),
            'percentage_of': PercentageCalculator(self.extractor),
            'sum': SumCalculator(self.extractor),
            'difference': DifferenceCalculator(self.extractor),
            'cagr': CAGRCalculator(self.extractor),
            'growth_rate': GrowthRateCalculator(self.extractor)
        }
    
    def calculate(self, calc_type: str, rule: pd.Series, ulb_data: pd.DataFrame) -> Tuple[Optional[float], Optional[str]]:
        """
        Perform calculation based on type using factory pattern
        
        Args:
            calc_type: Type of calculation (ratio, percentage, sum, etc.)
            rule: Rule configuration
            ulb_data: ULB data DataFrame
            
        Returns:
            Tuple of (calculated_value, error_message)
        """
        calc_type = str(calc_type).lower().strip()
        
        if calc_type == 'none' or pd.isna(calc_type):
            return None, None
        
        try:
            calculator = self.calculators.get(calc_type)
            if calculator:
                return calculator.calculate(rule, ulb_data)
            else:
                return None, f"Unknown calculation type: {calc_type}"
        except Exception as e:
            return None, f"Calculation error ({calc_type}): {str(e)}"
    
    # Legacy compatibility: expose extractor methods for existing code
    def _get_column_value(self, col_spec: str, data: pd.DataFrame, support_sum: bool = True) -> Tuple[Optional[float], Optional[str]]:
        """Legacy method for backward compatibility"""
        return self.extractor.get_column_value(col_spec, data, support_sum)
    
    def _clean_numeric(self, value):
        """Legacy method for backward compatibility"""
        return self.extractor.clean_numeric(value)
    
    def _is_numeric_column(self, col_spec: str, data: pd.DataFrame) -> bool:
        """Legacy method for backward compatibility"""
        return self.extractor.is_numeric_column(col_spec, data)
