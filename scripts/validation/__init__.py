"""
ULB Audit Framework - Validation Module
Clean, modular architecture for data validation

Main Components:
- rule_engine: Main orchestration engine
- calculations: Metric calculation strategies
- validators: Validation rule implementations
- statistical: Outlier detection and peer comparison
- grouping: Peer grouping logic
- extractors: Column value extraction
"""

from .rule_engine import RuleExecutor
from .calculations import CalculationEngine
from .validators import ThresholdChecker
from .statistical import StatisticalEngine

__all__ = [
    'RuleExecutor',
    'CalculationEngine',
    'ThresholdChecker',
    'StatisticalEngine'
]