"""
Z-score Detector - Standard deviation based outlier detection
"""

import numpy as np
from typing import List, Dict, Optional


class ZScoreDetector:
    """Detects outliers using Z-score (standard deviation) method"""
    
    def calculate_bounds(self, values: List[float], stddev_limit: float = 2.0) -> Optional[Dict[str, float]]:
        """
        Calculate Z-score based outlier bounds
        
        Args:
            values: List of numeric values
            stddev_limit: Number of standard deviations from mean (default 2.0)
            
        Returns:
            Dictionary with bounds and statistics, or None if insufficient data
        """
        values_array = np.array([v for v in values if v is not None])
        
        if len(values_array) < 3:  # Need at least 3 values for meaningful stats
            return None
        
        mean = np.mean(values_array)
        std = np.std(values_array, ddof=1)  # Sample standard deviation
        
        lower_bound = mean - (stddev_limit * std)
        upper_bound = mean + (stddev_limit * std)
        
        return {
            'mean': mean,
            'std': std,
            'lower_bound': lower_bound,
            'upper_bound': upper_bound,
            'stddev_limit': stddev_limit,
            'n': len(values_array)
        }
