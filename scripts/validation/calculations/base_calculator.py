"""
Base Calculator - Abstract base class for all calculation types
"""

from abc import ABC, abstractmethod
import pandas as pd
from typing import Optional, Tuple


class BaseCalculator(ABC):
    """Abstract base class for all calculation strategies"""
    
    def __init__(self, extractor):
        """
        Args:
            extractor: ColumnValueExtractor instance for getting column values
        """
        self.extractor = extractor
    
    @abstractmethod
    def calculate(self, rule: pd.Series, ulb_data: pd.DataFrame) -> Tuple[Optional[float], Optional[str]]:
        """
        Perform the calculation based on rule specification
        
        Args:
            rule: Pandas Series containing rule configuration
            ulb_data: DataFrame containing ULB data
            
        Returns:
            Tuple of (calculated_value, error_message)
            If successful, error_message is None
        """
        pass
