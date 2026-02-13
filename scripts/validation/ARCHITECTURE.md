# System Architecture Diagram

## Component Interaction Flow

```
┌─────────────────────────────────────────────────────────────────────┐
│                         RuleExecutor                                │
│                    (Main Orchestrator)                              │
│                                                                     │
│  • Loads rules                                                      │
│  • Separates statistical vs threshold rules                        │
│  • Delegates to components                                         │
│  • Aggregates findings                                             │
└────────────┬──────────────────────────────────┬────────────────────┘
             │                                  │
             │                                  │
    ┌────────▼─────────┐              ┌────────▼──────────────┐
    │ Threshold Rules  │              │ Statistical Rules     │
    │                  │              │                       │
    │ • threshold      │              │ • outlier_iqr         │
    │ • consistency    │              │ • outlier_zscore      │
    │ • completeness   │              │                       │
    │ • cross_table    │              │                       │
    └────────┬─────────┘              └────────┬──────────────┘
             │                                 │
             │                                 │
    ┌────────▼──────────────────────┐  ┌──────▼────────────────────┐
    │                               │  │ StatisticalEngine         │
    │   Validation Components       │  │                           │
    │                               │  │ Orchestrates:             │
    │  ┌─────────────────────┐      │  │ • Metric collection       │
    │  │ CalculationEngine   │      │  │ • Peer grouping           │
    │  │                     │      │  │ • Bound calculation       │
    │  │ Factory delegates:  │      │  │ • Outlier detection       │
    │  │ • RatioCalculator   │      │  └──────┬──────┬──────┬──────┘
    │  │ • PercentageCalc    │      │         │      │      │
    │  │ • SumCalculator     │      │         │      │      │
    │  │ • DifferenceCalc    │      │         │      │      │
    │  │ • CAGRCalculator    │      │         │      │      │
    │  │ • GrowthCalculator  │      │         │      │      │
    │  └──────────┬──────────┘      │  ┌──────▼──────▼──────▼──────┐
    │             │                 │  │                            │
    │  ┌──────────▼──────────┐      │  │    Sub-components         │
    │  │ ColumnValueExtractor│      │  │                            │
    │  │                     │      │  │  PeerGrouping:             │
    │  │ • clean_numeric     │      │  │  • by population           │
    │  │ • is_numeric_column │      │  │  • by district             │
    │  │ • get_column_value  │      │  │  • by grade                │
    │  └─────────────────────┘      │  │                            │
    │                               │  │  IQRDetector:              │
    │  ┌─────────────────────┐      │  │  • calculate_bounds()      │
    │  │ ThresholdChecker    │      │  │                            │
    │  │                     │      │  │  ZScoreDetector:           │
    │  │ • check_threshold   │      │  │  • calculate_bounds()      │
    │  │ • _check_between    │      │  │                            │
    │  └─────────────────────┘      │  └────────────────────────────┘
    │                               │
    │  ┌─────────────────────┐      │
    │  │ ConsistencyValidator│      │
    │  │ • validate()        │      │
    │  └─────────────────────┘      │
    │                               │
    │  ┌─────────────────────┐      │
    │  │ CompletenessValid.  │      │
    │  │ • validate()        │      │
    │  └─────────────────────┘      │
    │                               │
    │  ┌─────────────────────┐      │
    │  │ CrossTableValidator │      │
    │  │ • validate()        │      │
    │  └─────────────────────┘      │
    └───────────────────────────────┘
```

## Data Flow Example: Threshold Rule

```
User calls: executor.execute_all_ulbs()
     │
     ▼
RuleExecutor loops through threshold rules
     │
     ▼
For each ULB: _execute_single_rule(mp_id, rule)
     │
     ▼
Determines validation_type = 'threshold'
     │
     ▼
Calls: _check_threshold_rule(mp_id, rule, ulb_data)
     │
     ├──────────────────────────┐
     │                          │
     ▼                          ▼
Has calculation?           No calculation?
     │                          │
     ▼                          ▼
CalculationEngine          ColumnValueExtractor
.calculate(type,           .get_column_value(col, data)
  rule, data)                  │
     │                          │
     ▼                          │
RatioCalculator/etc             │
     │                          │
     └────────┬─────────────────┘
              ▼
       Got numeric value
              │
              ▼
       ThresholdChecker
       .check_threshold(value, threshold, rule)
              │
         ┌────┴────┐
         │         │
         ▼         ▼
      Passed    Failed
         │         │
         │         ▼
         │    Create Finding
         │         │
         └─────────┴─────────→ Return to RuleExecutor
                               │
                               ▼
                          Append to findings list
```

## Data Flow Example: Statistical Rule (IQR)

```
User calls: executor.execute_all_ulbs()
     │
     ▼
RuleExecutor loops through statistical rules
     │
     ▼
Calls: StatisticalEngine.evaluate_statistical_rule(rule)
     │
     ▼
StatisticalEngine.collect_metrics_for_rule(rule)
     │
     ├─────── For each ULB ───────┐
     │                            │
     ▼                            ▼
Load ULB data              Calculate metric
     │                      using CalculationEngine
     │                            │
     └──────────┬─────────────────┘
                │
                ▼
     Metrics: {mp_id: value, ...}
                │
                ▼
     PeerGrouping.group_ulbs_by_peer_criteria(rule)
                │
         ┌──────┼──────┐
         │      │      │
         ▼      ▼      ▼
    by pop  by dist  by grade
         │      │      │
         └──────┼──────┘
                │
                ▼
     Groups: {group_name: [mp_ids], ...}
                │
                ▼
     For each peer group:
         │
         ▼
     IQRDetector.calculate_bounds(group_values, multiplier)
         │
         ▼
     Bounds: {q1, q3, iqr, lower_bound, upper_bound}
         │
         ▼
     For each ULB in group:
         │
         ▼
     Is value outside bounds?
         │
     ┌───┴───┐
     │       │
     ▼       ▼
    Yes      No
     │       │
     ▼       └──→ Skip
Create Finding
     │
     ▼
Return all findings to RuleExecutor
```

## Module Dependency Graph

```
RuleExecutor (rule_engine.py)
    │
    ├───→ CalculationEngine (calculations/)
    │         └───→ All Calculator classes
    │                 └───→ ColumnValueExtractor (extractors/)
    │
    ├───→ ThresholdChecker (validators/)
    │
    ├───→ ConsistencyValidator (validators/)
    │         ├───→ CalculationEngine
    │         └───→ DataLoader (external)
    │
    ├───→ CompletenessValidator (validators/)
    │
    ├───→ CrossTableValidator (validators/)
    │         ├───→ CalculationEngine
    │         └───→ DataLoader (external)
    │
    └───→ StatisticalEngine (statistical/)
              ├───→ PeerGrouping (grouping/)
              │         └───→ DataLoader (external)
              ├───→ IQRDetector (statistical/)
              ├───→ ZScoreDetector (statistical/)
              └───→ CalculationEngine
```

## Key Design Decisions

1. **Separation of Concerns**: Each module has one responsibility
2. **Dependency Injection**: Components receive dependencies in constructor
3. **Factory Pattern**: CalculationEngine selects appropriate calculator
4. **Strategy Pattern**: Each calculator implements BaseCalculator interface
5. **Single Entry Point**: RuleExecutor is the only public API
6. **No Circular Dependencies**: Clean dependency tree (top to bottom)

## Comparison: Before vs After

### Before (Monolithic):
```
┌─────────────────────────────────────────┐
│         rule_executor.py                │
│                                         │
│  • CalculationEngine class              │
│  • ThresholdChecker class               │
│  • StatisticalEngine class              │
│  • RuleExecutor class                   │
│  • All calculation methods              │
│  • All validation methods               │
│  • All statistical methods              │
│  • All grouping methods                 │
│                                         │
│  Total: 1032 lines in 1 file            │
└─────────────────────────────────────────┘
```

### After (Modular):
```
validation/
│
├── rule_engine.py (260 lines)
├── calculations/
│   ├── calculation_engine.py (70 lines)
│   ├── base_calculator.py (30 lines)
│   ├── ratio_calculator.py (20 lines)
│   ├── percentage_calculator.py (20 lines)
│   ├── sum_calculator.py (25 lines)
│   ├── difference_calculator.py (20 lines)
│   ├── cagr_calculator.py (30 lines)
│   └── growth_calculator.py (25 lines)
├── extractors/
│   └── column_value_extractor.py (140 lines)
├── validators/
│   ├── threshold_checker.py (80 lines)
│   ├── consistency_validator.py (100 lines)
│   ├── completeness_validator.py (50 lines)
│   └── cross_table_validator.py (90 lines)
├── statistical/
│   ├── statistical_engine.py (200 lines)
│   ├── iqr_detector.py (40 lines)
│   └── zscore_detector.py (45 lines)
└── grouping/
    └── peer_grouping.py (155 lines)

Total: ~1400 lines across 19 focused files
```

**Benefits:**
- Each file is under 300 lines
- Clear separation of concerns
- Easy to locate specific functionality
- Testable in isolation
- Extensible without touching existing code
