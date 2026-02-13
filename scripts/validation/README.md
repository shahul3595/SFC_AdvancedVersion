# ULB Audit Framework - Refactored Validation System

## 📁 Architecture Overview

This is a clean, modular refactoring of the original `rule_executor.py` into a maintainable architecture following SOLID principles and separation of concerns.

```
validation/
│
├── __init__.py                  # Package exports
├── rule_engine.py               # Main orchestrator (lightweight)
│
├── calculations/                # Metric calculation strategies
│   ├── __init__.py
│   ├── base_calculator.py       # Abstract base class
│   ├── calculation_engine.py    # Factory + main interface
│   ├── ratio_calculator.py      # Ratio: col1/col2
│   ├── percentage_calculator.py # Percentage: (col1/col2)*100
│   ├── sum_calculator.py        # Sum: col1+col2+col3+col4
│   ├── difference_calculator.py # Difference: col1-col2
│   ├── cagr_calculator.py       # CAGR calculation
│   └── growth_calculator.py     # Growth rate calculation
│
├── extractors/                  # Column value extraction
│   ├── __init__.py
│   └── column_value_extractor.py # Clean numeric, get values
│
├── validators/                  # Validation rule types
│   ├── __init__.py
│   ├── threshold_checker.py     # Threshold validation
│   ├── consistency_validator.py # Consistency checks
│   ├── completeness_validator.py # Completeness checks
│   └── cross_table_validator.py # Cross-table validation
│
├── statistical/                 # Statistical outlier detection
│   ├── __init__.py
│   ├── statistical_engine.py    # Main statistical orchestrator
│   ├── iqr_detector.py          # IQR outlier bounds
│   └── zscore_detector.py       # Z-score outlier bounds
│
└── grouping/                    # Peer grouping logic
    ├── __init__.py
    └── peer_grouping.py         # Population, district, grade
```

## 🔄 How the System Works

### 1. Entry Point: `RuleExecutor` (rule_engine.py)

The main engine is now a lightweight orchestrator that:
- Loads rules and separates statistical vs threshold rules
- Delegates to appropriate components
- Does NOT contain calculation or validation logic itself

```python
from validation import RuleExecutor

executor = RuleExecutor(rules_df, data_loader)
findings = executor.execute_all_ulbs()
```

### 2. Calculation Flow

**Old way (monolithic):**
```python
# All in one class
calc_engine._calc_ratio(rule, data)
calc_engine._calc_percentage(rule, data)
```

**New way (modular):**
```python
# Factory pattern - engine delegates to specialized calculators
calc_engine = CalculationEngine()
value, error = calc_engine.calculate('ratio', rule, data)
```

Internally:
1. `CalculationEngine` receives request
2. Factory selects appropriate calculator (e.g., `RatioCalculator`)
3. Calculator uses `ColumnValueExtractor` to get clean values
4. Returns result

### 3. Validation Flow

**Threshold Validation:**
```python
RuleExecutor → CalculationEngine → ThresholdChecker → Finding
```

**Consistency Validation:**
```python
RuleExecutor → ConsistencyValidator → ColumnValueExtractor → Finding
```

**Cross-Table Validation:**
```python
RuleExecutor → CrossTableValidator → DataLoader → ColumnValueExtractor → Finding
```

**Completeness Validation:**
```python
RuleExecutor → CompletenessValidator → Finding
```

### 4. Statistical Flow

**IQR Outlier Detection:**
```python
RuleExecutor → StatisticalEngine → PeerGrouping → CalculationEngine → IQRDetector → Findings
```

**Z-score Outlier Detection:**
```python
RuleExecutor → StatisticalEngine → PeerGrouping → CalculationEngine → ZScoreDetector → Findings
```

## 🎯 Key Design Patterns

### 1. Strategy Pattern (Calculations)

Each calculation type implements `BaseCalculator`:

```python
class BaseCalculator(ABC):
    @abstractmethod
    def calculate(self, rule, ulb_data):
        pass

class RatioCalculator(BaseCalculator):
    def calculate(self, rule, ulb_data):
        # Ratio-specific logic
```

### 2. Factory Pattern (Calculation Selection)

```python
calculators = {
    'ratio': RatioCalculator(extractor),
    'percentage': PercentageCalculator(extractor),
    'sum': SumCalculator(extractor),
    # ... etc
}
calculator = calculators.get(calc_type)
```

### 3. Dependency Injection

Components receive dependencies in constructors:

```python
class ConsistencyValidator:
    def __init__(self, calc_engine, data_loader):
        self.calc_engine = calc_engine
        self.data_loader = data_loader
```

### 4. Single Responsibility Principle

Each class has ONE job:
- `ColumnValueExtractor` → extract and clean numeric values
- `RatioCalculator` → calculate ratios
- `IQRDetector` → calculate IQR bounds
- `PeerGrouping` → group ULBs by criteria
- etc.

## 🔧 Extending the System

### Adding a New Calculation Type

1. Create new calculator in `calculations/`:

```python
# median_calculator.py
from .base_calculator import BaseCalculator

class MedianCalculator(BaseCalculator):
    def calculate(self, rule, ulb_data):
        # Your logic here
        pass
```

2. Register in `CalculationEngine`:

```python
self.calculators = {
    # ... existing
    'median': MedianCalculator(self.extractor)
}
```

### Adding a New Validation Type

1. Create validator in `validators/`:

```python
# range_validator.py
class RangeValidator:
    def validate(self, mp_id, rule, ulb_data, create_finding_func):
        # Your logic here
        pass
```

2. Add to `RuleExecutor._execute_single_rule()`:

```python
elif validation_type == 'range':
    return self.range_validator.validate(mp_id, rule, ulb_data, self._create_finding)
```

### Adding a New Statistical Method

1. Create detector in `statistical/`:

```python
# mad_detector.py (Median Absolute Deviation)
class MADDetector:
    def calculate_bounds(self, values, threshold):
        # Your logic here
        pass
```

2. Add to `StatisticalEngine.evaluate_statistical_rule()`:

```python
elif validation_type == 'outlier_mad':
    threshold = float(rule.get('mad_threshold', 3.0))
    bounds = self.mad_detector.calculate_bounds(list(group_metrics.values()), threshold)
```

## 📊 Module Responsibilities

| Module | Responsibility | Dependencies |
|--------|---------------|--------------|
| `rule_engine.py` | Orchestration, rule execution loop | All components |
| `calculation_engine.py` | Calculation factory, delegation | All calculators, extractor |
| `column_value_extractor.py` | Extract/clean numeric values | None |
| `threshold_checker.py` | Threshold comparison logic | None |
| `consistency_validator.py` | Validate column consistency | calc_engine, data_loader |
| `completeness_validator.py` | Check data completeness | None |
| `cross_table_validator.py` | Cross-table comparisons | calc_engine, data_loader |
| `statistical_engine.py` | Statistical orchestration | grouping, detectors, calc_engine |
| `iqr_detector.py` | IQR bounds calculation | None |
| `zscore_detector.py` | Z-score bounds calculation | None |
| `peer_grouping.py` | Group ULBs by criteria | data_loader |

## ✅ Migration Checklist

- [x] Extract column handling logic → `ColumnValueExtractor`
- [x] Split calculations into strategy classes
- [x] Move threshold logic → `ThresholdChecker`
- [x] Move validators → separate validator classes
- [x] Refactor statistical system → `StatisticalEngine` + detectors
- [x] Create lightweight orchestrator → `RuleExecutor`
- [x] Preserve 100% functionality (no logic changes)
- [x] Add proper imports and `__init__.py` files
- [x] Document architecture

## 🚀 Usage Example

```python
import pandas as pd
from validation import RuleExecutor

# Load your rules and data
rules_df = pd.read_excel('rules.xlsx')
data_loader = DataLoader(...)  # Your existing data loader

# Create executor
executor = RuleExecutor(rules_df, data_loader)

# Execute all rules
findings = executor.execute_all_ulbs()

# Process findings
findings_df = pd.DataFrame(findings)
findings_df.to_excel('audit_findings.xlsx', index=False)
```

## 🔍 Testing the Refactored Code

The refactored code preserves 100% of the original functionality. To verify:

1. **Run with existing data:**
   ```python
   # Should produce identical results to original
   findings = executor.execute_all_ulbs()
   ```

2. **Unit test individual components:**
   ```python
   # Test extractor
   extractor = ColumnValueExtractor()
   val, err = extractor.get_column_value('revenue', df)
   
   # Test calculator
   calculator = RatioCalculator(extractor)
   result, err = calculator.calculate(rule, df)
   
   # Test detector
   detector = IQRDetector()
   bounds = detector.calculate_bounds([1, 2, 3, 100])
   ```

## 📝 Benefits of This Architecture

1. **Maintainability**: Each module has a single, clear purpose
2. **Testability**: Components can be tested in isolation
3. **Extensibility**: Easy to add new calculation/validation types
4. **Readability**: Code organization mirrors conceptual structure
5. **Reusability**: Components can be used independently
6. **Type Safety**: Clear interfaces and type hints
7. **Debugging**: Easier to trace issues to specific modules

## 🎓 Design Principles Applied

- **Single Responsibility Principle**: Each class does one thing
- **Open/Closed Principle**: Open for extension (new calculators), closed for modification
- **Dependency Inversion**: High-level modules depend on abstractions
- **Interface Segregation**: Clients only depend on methods they use
- **DRY (Don't Repeat Yourself)**: Shared logic extracted to common modules

---

**No functionality was changed** — only the code structure. All formulas, thresholds, logic, and return values remain identical to the original implementation.
