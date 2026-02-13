# Migration Guide: From Monolithic to Modular Architecture

## 🔄 Quick Migration

### Step 1: Replace the Import

**Old code:**
```python
from rule_executor import RuleExecutor
```

**New code:**
```python
from validation import RuleExecutor
```

### Step 2: That's it! 

The external interface is identical. Your existing code will work without changes:

```python
# This code works with BOTH old and new implementations
executor = RuleExecutor(rules_df, data_loader)
findings = executor.execute_all_ulbs()
```

## 📦 File Structure Changes

### Before (Single File):
```
your_project/
├── rule_executor.py  (1032 lines)
├── data_loader.py
└── main.py
```

### After (Modular):
```
your_project/
├── validation/
│   ├── __init__.py
│   ├── rule_engine.py
│   ├── calculations/
│   ├── extractors/
│   ├── validators/
│   ├── statistical/
│   └── grouping/
├── data_loader.py
└── main.py
```

## 🔧 Internal API Changes (if you were accessing internals)

### If you were using CalculationEngine directly:

**Old:**
```python
from rule_executor import CalculationEngine

calc_engine = CalculationEngine()
value, error = calc_engine._calc_ratio(rule, data)
```

**New:**
```python
from validation.calculations import CalculationEngine

calc_engine = CalculationEngine()
value, error = calc_engine.calculate('ratio', rule, data)
```

### If you were using ThresholdChecker directly:

**Old:**
```python
from rule_executor import ThresholdChecker

checker = ThresholdChecker()
passed, detail = checker.check_threshold(value, threshold, rule)
```

**New:**
```python
from validation.validators import ThresholdChecker

checker = ThresholdChecker()
passed, detail = checker.check_threshold(value, threshold, rule)
```

### If you were using StatisticalEngine directly:

**Old:**
```python
from rule_executor import StatisticalEngine

stat_engine = StatisticalEngine(data_loader, calc_engine)
findings = stat_engine.evaluate_statistical_rule(rule)
```

**New:**
```python
from validation.statistical import StatisticalEngine

stat_engine = StatisticalEngine(data_loader, calc_engine)
findings = stat_engine.evaluate_statistical_rule(rule)
```

## 🆕 New Capabilities (Advanced Usage)

### Using Individual Components

You can now use components in isolation:

```python
# Use just the column extractor
from validation.extractors import ColumnValueExtractor

extractor = ColumnValueExtractor()
value, error = extractor.get_column_value('revenue', df)

# Use just a specific calculator
from validation.calculations import RatioCalculator

calculator = RatioCalculator(extractor)
result, error = calculator.calculate(rule, data)

# Use just the IQR detector
from validation.statistical import IQRDetector

detector = IQRDetector()
bounds = detector.calculate_bounds([10, 20, 30, 100, 150])
```

### Testing Individual Validators

```python
from validation.validators import ConsistencyValidator
from validation.calculations import CalculationEngine

calc_engine = CalculationEngine()
validator = ConsistencyValidator(calc_engine, data_loader)

finding = validator.validate(
    mp_id='270126',
    rule=rule_series,
    ulb_data=df,
    create_finding_func=my_finding_creator,
    create_error_finding_func=my_error_creator
)
```

## 🔍 Debugging Changes

### Old Debugging:
- Set breakpoint in `rule_executor.py`
- Step through 1000+ line file

### New Debugging:
- Set breakpoint in specific module
- Much clearer call stack

Example stack trace (old):
```
rule_executor.py:683 execute_all_ulbs()
rule_executor.py:726 _execute_single_rule()
rule_executor.py:756 _check_threshold_rule()
rule_executor.py:164 calculate()
rule_executor.py:180 _calc_ratio()
```

Example stack trace (new):
```
rule_engine.py:55 execute_all_ulbs()
rule_engine.py:97 _execute_single_rule()
rule_engine.py:131 _check_threshold_rule()
calculation_engine.py:42 calculate()
ratio_calculator.py:14 calculate()
```

## 📊 Performance

**No performance impact** — the refactoring only reorganizes code, doesn't change algorithms.

- Execution time: Same
- Memory usage: Same
- Results: Identical

## ⚠️ Breaking Changes

### None!

The external API is 100% backward compatible. The only "breaking change" is if you were:
1. Accessing private methods (those starting with `_`) directly
2. Importing internal classes directly

In those rare cases, adjust imports as shown in "Internal API Changes" section above.

## ✅ Validation Checklist

Run these tests to confirm migration:

1. **Import test:**
   ```python
   from validation import RuleExecutor  # Should work
   ```

2. **Execution test:**
   ```python
   executor = RuleExecutor(rules_df, data_loader)
   findings = executor.execute_all_ulbs()
   # Compare findings count with old implementation
   ```

3. **Result verification:**
   ```python
   # Compare finding IDs, values, and details
   assert len(findings_new) == len(findings_old)
   ```

## 🎯 Recommended Next Steps

After migrating:

1. **Add unit tests** for individual components:
   ```python
   def test_ratio_calculator():
       extractor = ColumnValueExtractor()
       calc = RatioCalculator(extractor)
       # Test with known data
   ```

2. **Add type hints** to your data_loader if needed:
   ```python
   from typing import Optional, Dict
   
   def get_ulb_data(self, mp_id: str, table: str) -> Optional[pd.DataFrame]:
       ...
   ```

3. **Consider adding logging** to track component interactions:
   ```python
   import logging
   
   logging.basicConfig(level=logging.INFO)
   executor = RuleExecutor(rules_df, data_loader)
   ```

## 🆘 Troubleshooting

### Import Error: "No module named 'validation'"

**Solution:** Make sure the `validation/` folder is in your project directory and has `__init__.py` files.

### Import Error: "cannot import name 'RuleExecutor'"

**Solution:** Check that `validation/__init__.py` exports RuleExecutor:
```python
from .rule_engine import RuleExecutor
__all__ = ['RuleExecutor']
```

### Results differ from old implementation

**This shouldn't happen!** If it does:
1. Compare logging output
2. Check rule configuration hasn't changed
3. Verify data loader returns same data
4. File an issue with example data

## 📞 Support

If you encounter issues:
1. Check the README.md for architecture overview
2. Review the specific module's docstring
3. Compare with original `rule_executor.py` logic
4. Use `git diff` to see what changed

Remember: **No logic was changed**, only reorganized!
