"""
Threshold Checker - Validates values against threshold specifications
"""

import pandas as pd
from typing import Tuple


class ThresholdChecker:
    """Validates values against threshold specifications with various operators"""
    
    def check_threshold(self, value: float, threshold_spec: str, rule: pd.Series) -> Tuple[bool, str]:
        """
        Check if value meets threshold criteria
        
        Args:
            value: The calculated/extracted value to check
            threshold_spec: Threshold specification (number or range)
            rule: Rule containing operator specification
            
        Returns:
            Tuple of (passed, failure_detail_message)
        """
        threshold_spec = str(threshold_spec).strip()
        operator = str(rule.get('operator', '')).strip().lower()
        
        if operator == 'between':
            return self._check_between(value, threshold_spec)
        
        try:
            threshold = float(threshold_spec)
            if operator in ['>', 'gt']:
                return value > threshold, f"{value:.2f} not > {threshold}"
            elif operator in ['<', 'lt']:
                return value < threshold, f"{value:.2f} not < {threshold}"
            elif operator in ['>=', 'gte']:
                return value >= threshold, f"{value:.2f} not >= {threshold}"
            elif operator in ['<=', 'lte']:
                return value <= threshold, f"{value:.2f} not <= {threshold}"
            elif operator in ['==', '=', 'eq']:
                tolerance = max(abs(threshold) * 0.01, 0.01)
                return abs(value - threshold) <= tolerance, f"{value:.2f} != {threshold}"
            elif operator in ['!=', 'neq']:
                tolerance = max(abs(threshold) * 0.01, 0.01)
                return abs(value - threshold) > tolerance, f"{value:.2f} == {threshold}"
            else:
                return True, ""
        except ValueError:
            return True, f"Invalid threshold: {threshold_spec}"
    
    def _check_between(self, value: float, threshold_spec: str) -> Tuple[bool, str]:
        """
        Check if value is within a range
        
        Args:
            value: Value to check
            threshold_spec: Range specification "lower|upper"
            
        Returns:
            Tuple of (in_range, failure_message)
        """
        try:
            parts = threshold_spec.split('|')
            if len(parts) != 2:
                return True, f"Invalid 'between' format: {threshold_spec}"
            
            lower = float(parts[0].strip())
            upper = float(parts[1].strip())
            
            if lower <= value <= upper:
                return True, ""
            else:
                return False, f"{value:.2f} not in range [{lower}, {upper}]"
        except ValueError:
            return True, f"Invalid 'between' values: {threshold_spec}"
