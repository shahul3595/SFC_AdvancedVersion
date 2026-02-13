"""
IQR Detector - Interquartile Range based outlier detection
"""

import numpy as np
from typing import List, Dict, Optional


class IQRDetector:
    """Detects outliers using the Interquartile Range (IQR) method"""
    
    def calculate_bounds(self, values: List[float], multiplier: float = 1.5) -> Optional[Dict[str, float]]:
        """
        Calculate IQR-based outlier bounds
        
        Args:
            values: List of numeric values
            multiplier: IQR multiplier (default 1.5 for standard outlier detection)
            
        Returns:
            Dictionary with bounds and statistics, or None if insufficient data
        """
        values_array = np.array([v for v in values if v is not None])
        
        if len(values_array) < 4:  # Need at least 4 values for quartiles
            return None
        
        q1 = np.percentile(values_array, 25)
        q3 = np.percentile(values_array, 75)
        iqr = q3 - q1
        
        lower_bound = q1 - (multiplier * iqr)
        upper_bound = q3 + (multiplier * iqr)
        
        return {
            'q1': q1,
            'q3': q3,
            'iqr': iqr,
            'lower_bound': lower_bound,
            'upper_bound': upper_bound,
            'multiplier': multiplier,
            'n': len(values_array)
        }
