"""Statistical package - Outlier detection and statistical analysis"""

from .statistical_engine import StatisticalEngine
from .iqr_detector import IQRDetector
from .zscore_detector import ZScoreDetector

__all__ = [
    'StatisticalEngine',
    'IQRDetector',
    'ZScoreDetector'
]
