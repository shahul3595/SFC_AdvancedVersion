"""
Rule Engine - Main orchestration engine for validation framework
Lightweight orchestrator that delegates to specialized modules
"""

import pandas as pd
import logging
from typing import Dict, Any, Optional, List, Set

from .calculations.calculation_engine import CalculationEngine
from .validators.threshold_checker import ThresholdChecker
from .validators.consistency_validator import ConsistencyValidator
from .validators.completeness_validator import CompletenessValidator
from .validators.cross_table_validator import CrossTableValidator
from .statistical.statistical_engine import StatisticalEngine
from .validators.row_consistency_validator import RowConsistencyValidator



class RuleExecutor:
    """Main rule execution engine with Phase 4 statistical support"""
    
    def __init__(self, rules_df: pd.DataFrame, data_loader):
        """
        Initialize the rule executor with all necessary components
        
        Args:
            rules_df: DataFrame containing validation rules
            data_loader: DataLoader instance for accessing ULB data
        """
        self.rules_df = rules_df
        self.data_loader = data_loader
        self.logger = logging.getLogger(__name__)
        self.logged_errors: Set[str] = set()
        self.calc_engine = CalculationEngine()
        self.consistency_validator = ConsistencyValidator(self.calc_engine, data_loader)
        
        # Initialize components
        
        self.threshold_checker = ThresholdChecker()
        
        # Initialize validators
        self.consistency_validator = ConsistencyValidator(self.calc_engine, data_loader)
        self.completeness_validator = CompletenessValidator()
        self.cross_table_validator = CrossTableValidator(self.calc_engine, data_loader)
        self.row_consistency_validator = RowConsistencyValidator()
        
        # Initialize statistical engine
        self.statistical_engine = StatisticalEngine(data_loader, self.calc_engine)
    
    def _log_unique_error(self, error_key: str, message: str):
        """Log error only once per unique key"""
        if error_key not in self.logged_errors:
            self.logger.warning(message)
            self.logged_errors.add(error_key)
    
    def execute_all_ulbs(self) -> List[Dict[str, Any]]:
        """Execute all enabled rules across all ULBs"""
        all_findings = []
        enabled_rules = self.rules_df[self.rules_df['enabled'] == True]
        
        self.logger.info(f"\nExecuting {len(enabled_rules)} enabled rules...")
        
        # Separate statistical and threshold rules
        statistical_rules = enabled_rules[
            enabled_rules['validation_type'].isin(['outlier_iqr', 'outlier_zscore'])
        ]
        threshold_rules = enabled_rules[
            ~enabled_rules['validation_type'].isin(['outlier_iqr', 'outlier_zscore'])
        ]
        
        # Execute threshold/cross-table rules (existing logic)
        if len(threshold_rules) > 0:
            self.logger.info(f"\n[1/2] Executing {len(threshold_rules)} threshold/cross-table rules...")
            for _, rule in threshold_rules.iterrows():
                findings = self._execute_threshold_rule_all_ulbs(rule)
                all_findings.extend(findings)
        
        # Execute statistical rules (new Phase 4 logic)
        if len(statistical_rules) > 0:
            self.logger.info(f"\n[2/2] Executing {len(statistical_rules)} statistical rules...")
            for _, rule in statistical_rules.iterrows():
                findings = self.statistical_engine.evaluate_statistical_rule(rule)
                all_findings.extend(findings)
        
        self.logger.info(f"\n[OK] Total findings across all rules: {len(all_findings)}")
        return all_findings
    
    def _execute_threshold_rule_all_ulbs(self, rule: pd.Series) -> List[Dict[str, Any]]:
        """Execute a threshold/cross-table rule across all ULBs"""
        findings = []
        
        for mp_id in self.data_loader.get_all_ulb_ids():
             # 2. Update Collection Logic to handle Lists
            result = self._execute_single_rule(mp_id, rule)
            if result:
                if isinstance(result, list):
                    findings.extend(result)
                else:
                    findings.append(result)
        return findings
    
    def _execute_single_rule(self, mp_id: str, rule: pd.Series) -> Optional[Dict[str, Any]]:
        """Execute a single rule for a single ULB (threshold/cross-table)"""
        val_type = str(rule.get('validation_type', '')).strip().lower()
        primary_table = rule.get('primary_table')
        if pd.isna(primary_table):
            return None
        
        # Extract table name
        if str(primary_table).startswith('mp_'):
            parts = str(primary_table).split('_')
            if len(parts) > 2:
                primary_table = '_'.join(parts[2:])
        
        ulb_data = self.data_loader.get_ulb_data(mp_id, primary_table)
        if ulb_data is None or ulb_data.empty:
            return None
        
        validation_type = str(rule['validation_type']).lower().strip()
        
        
        is_row_rule = (
            str(rule.get('row_level', '')).strip().lower() == 'yes' or 
            val_type == 'row_level'
        )

        if is_row_rule:
            return self.row_consistency_validator.validate(
                mp_id, rule, ulb_data, self._create_finding
            )
        
        # Delegate to appropriate validator
        if validation_type == 'threshold':
            return self._check_threshold_rule(mp_id, rule, ulb_data)
        elif validation_type == 'consistency':
            return self.consistency_validator.validate(
                mp_id, rule, ulb_data, 
                self._create_finding, self._create_error_finding
            )
        elif validation_type == 'completeness':
            return self.completeness_validator.validate(
                mp_id, rule, ulb_data, self._create_finding
            )
        elif validation_type == 'cross_table':
            return self.cross_table_validator.validate(
                mp_id, rule, ulb_data,
                self._create_finding, self._create_error_finding
            )
        elif validation_type == 'percentage':
            return self._check_threshold_rule(mp_id, rule, ulb_data)
        return None
    
    def _check_threshold_rule(self, mp_id: str, rule: pd.Series, ulb_data: pd.DataFrame) -> Optional[Dict[str, Any]]:
        """Check threshold validation rule"""
        calc_type = rule.get('calculation_type')
        
        if pd.notna(calc_type) and str(calc_type).lower().strip() != 'none':
            value, error_msg = self.calc_engine.calculate(calc_type, rule, ulb_data)
            value_source = f"{calc_type} calculation"
            if error_msg and self._is_multi_part_rule(rule):
                retry_value, retry_error = self._calculate_with_reference_data(mp_id, rule, ulb_data)
                if retry_error is None:
                    value, error_msg = retry_value, None
                    value_source = f"{calc_type} calculation (multi-part)"
                else:
                    error_msg = retry_error
            if error_msg:
                if "denominator cannot be zero" in error_msg.lower() or "base value cannot be zero" in error_msg.lower():
                    # Not applicable case (e.g., denominator population/staff is zero)
                    return None
                if "non-numeric" in error_msg.lower() or "text/categorical" in error_msg.lower():
                    error_key = f"{rule['checkpoint_id']}:non_numeric"
                    self._log_unique_error(error_key, f"Rule {rule['checkpoint_id']} skipped (non-numeric data in {rule['column_1']})")
                    return None
                return self._create_error_finding(mp_id, rule, error_msg)
        else:
            value, error_msg = self.calc_engine._get_column_value(rule['column_1'], ulb_data)
            value_source = f"column {rule['column_1']}"
            if error_msg:
                if "non-numeric" in error_msg.lower() or "text/categorical" in error_msg.lower():
                    error_key = f"{rule['checkpoint_id']}:non_numeric"
                    self._log_unique_error(error_key, f"Rule {rule['checkpoint_id']} skipped (non-numeric data in {rule['column_1']})")
                    return None
                return self._create_error_finding(mp_id, rule, error_msg)
        
        threshold_spec = rule.get('threshold')
        if pd.isna(threshold_spec):
            return None

        value = self._normalize_year_value(rule, value)
        
        passed, detail = self.threshold_checker.check_threshold(value, threshold_spec, rule)
        if not passed:
            return self._create_finding(mp_id, rule, f"{value_source}: {detail}", value)
        return None

    def _normalize_year_value(self, rule: pd.Series, value: Optional[float]) -> Optional[float]:
        """Normalize Excel serial dates into year when rule is year-like."""
        if value is None:
            return None

        col1 = str(rule.get('column_1', '')).lower()
        desc = str(rule.get('description', '')).lower()
        if ('year' in col1 or 'year' in desc) and 30000 <= value <= 60000:
            excel_epoch = pd.Timestamp('1899-12-30')
            return float((excel_epoch + pd.to_timedelta(value, unit='D')).year)
        return value

    def _is_multi_part_rule(self, rule: pd.Series) -> bool:
        """Check if rule requires multi-part data"""
        return str(rule.get('multi_part', '')).strip().lower() == 'yes'

    def _calculate_with_reference_data(self, mp_id: str, rule: pd.Series, ulb_data: pd.DataFrame) -> tuple[Optional[float], Optional[str]]:
        """Retry calculations for multi-part rules using reference_table data."""
        ref_table = rule.get('reference_table')
        if pd.isna(ref_table):
            return None, "Reference table is missing"

        if str(ref_table).startswith('mp_'):
            parts = str(ref_table).split('_')
            if len(parts) > 2:
                ref_table = '_'.join(parts[2:])

        ref_data = self.data_loader.get_ulb_data(mp_id, ref_table)
        if ref_data is None or ref_data.empty:
            return None, "Reference table data not found"

        calc_type = str(rule.get('calculation_type', '')).strip().lower()
        val1, err1 = self.calc_engine._get_column_value(rule['column_1'], ulb_data)
        if err1:
            return None, f"Numerator: {err1}"

        val2, err2 = self.calc_engine._get_column_value(rule['column_2'], ref_data)
        if err2:
            return None, f"Denominator: {err2}"

        if calc_type == 'ratio':
            if val2 == 0:
                return None, "Denominator cannot be zero"
            return val1 / val2, None
        if calc_type in ['percentage', 'percentage_of']:
            if val2 == 0:
                return None, "Base value cannot be zero"
            return (val1 / val2) * 100, None
        if calc_type == 'difference':
            return val1 - val2, None

        return None, f"Unsupported multi-part calculation type: {calc_type}"
    
    def _create_finding(self, mp_id: str, rule: pd.Series, detail: str, value: Optional[float] = None) -> Dict[str, Any]:
        """Create a finding dictionary"""
        ulb_info = self.data_loader.get_ulb_info(mp_id)
        severity = str(rule['severity']).capitalize() if pd.notna(rule.get('severity')) else 'Medium'
        
        return {
            'mp_id': mp_id,
            'ulb_name': ulb_info['municipality_name'] if ulb_info else f'ID{mp_id}',
            'district': ulb_info['district_name'] if ulb_info else '',
            'rule_id': rule['checkpoint_id'],
            'part_no': str(rule.get('part', '')),
            'severity': severity,
            'check_type': rule['validation_type'],
            'description': rule['description'],
            'detail': detail,
            'column_1': rule.get('column_1'),
            'column_2': rule.get('column_2'),
            'primary_table': rule.get('primary_table'),
            'reference_table': rule.get('reference_table'),
            'operator': rule.get('operator'),
            'threshold': rule.get('threshold')
        }
    
    def _create_error_finding(self, mp_id: str, rule: pd.Series, error_msg: str) -> Dict[str, Any]:
        """Create an error finding dictionary"""
        ulb_info = self.data_loader.get_ulb_info(mp_id)
        return {
            'mp_id': mp_id,
            'ulb_name': ulb_info['municipality_name'] if ulb_info else f'ID{mp_id}',
            'district': ulb_info['district_name'] if ulb_info else '',
            'rule_id': rule['checkpoint_id'],
            'part_no': str(rule.get('part', '')),
            'severity': 'Medium',
            'check_type': rule['validation_type'],
            'description': rule['description'],
            'detail': f"Unable to evaluate: {error_msg}",
            'column_1': rule.get('column_1'),
            'column_2': rule.get('column_2'),
            'primary_table': rule.get('primary_table'),
            'reference_table': rule.get('reference_table'),
            'operator': rule.get('operator'),
            'threshold': rule.get('threshold')
        }
