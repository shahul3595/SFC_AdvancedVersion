"""
Statistical Engine - Orchestrates statistical outlier detection across ULBs
"""

import pandas as pd
import logging
from typing import Dict, Any, Optional, List
from ..grouping.peer_grouping import PeerGrouping
from .iqr_detector import IQRDetector
from .zscore_detector import ZScoreDetector


class StatisticalEngine:
    """Handles statistical outlier detection and peer comparison (Phase 4)"""
    
    def __init__(self, data_loader, calc_engine):
        """
        Args:
            data_loader: DataLoader instance
            calc_engine: CalculationEngine instance
        """
        self.data_loader = data_loader
        self.calc_engine = calc_engine
        self.logger = logging.getLogger(__name__)
        
        # Initialize sub-components
        self.peer_grouping = PeerGrouping(data_loader)
        self.iqr_detector = IQRDetector()
        self.zscore_detector = ZScoreDetector()
    
    # Public API methods that delegate to PeerGrouping (for backward compatibility)
    def extract_municipality_grade(self, ulb_name: str) -> Optional[str]:
        """Extract municipality grade from ULB name"""
        return self.peer_grouping.extract_municipality_grade(ulb_name)
    
    def group_ulbs_by_peer_criteria(self, rule: pd.Series) -> Dict[str, List[str]]:
        """Group ULBs based on peer_group_by setting"""
        return self.peer_grouping.group_ulbs_by_peer_criteria(rule)
    
    # IQR and Z-score calculation methods (for backward compatibility)
    def calculate_iqr_bounds(self, values: List[float], multiplier: float = 1.5) -> Optional[Dict[str, float]]:
        """Calculate IQR-based outlier bounds"""
        return self.iqr_detector.calculate_bounds(values, multiplier)
    
    def calculate_zscore_bounds(self, values: List[float], stddev_limit: float = 2.0) -> Optional[Dict[str, float]]:
        """Calculate Z-score based outlier bounds"""
        return self.zscore_detector.calculate_bounds(values, stddev_limit)
    
    def collect_metrics_for_rule(self, rule: pd.Series) -> Dict[str, Optional[float]]:
        """Collect metric values across all ULBs for a statistical rule"""
        metrics = {}
        
        for mp_id in self.data_loader.get_all_ulb_ids():
            ulb_data = self._get_ulb_data_for_rule(mp_id, rule)
            if ulb_data is None or ulb_data.empty:
                metrics[mp_id] = None
                continue
            
            # Calculate metric
            metric_value = self._calculate_metric(rule, ulb_data, mp_id)
            metrics[mp_id] = metric_value
        
        return metrics
    
    def _get_ulb_data_for_rule(self, mp_id: str, rule: pd.Series) -> Optional[pd.DataFrame]:
        """Get ULB data considering multi-part rules"""
        primary_table = rule.get('primary_table')
        if pd.isna(primary_table):
            return None
        
        # Extract table name from full name (e.g., mp_270126_p1_1_1_2 -> p1_1_1_2)
        if str(primary_table).startswith('mp_'):
            parts = str(primary_table).split('_')
            if len(parts) > 2:
                primary_table = '_'.join(parts[2:])
        
        return self.data_loader.get_ulb_data(mp_id, primary_table)
    
    def _calculate_metric(self, rule: pd.Series, ulb_data: pd.DataFrame, mp_id: str) -> Optional[float]:
        """Calculate metric value for a ULB"""
        calc_type = rule.get('calculation_type')
        
        # Handle multi-part rules (need to fetch reference data)
        if str(rule.get('multi_part', 'No')).lower() == 'yes':
            ulb_data = self._merge_multi_part_data(mp_id, rule, ulb_data)
            if ulb_data is None:
                return None
        
        if pd.notna(calc_type) and str(calc_type).lower().strip() != 'none':
            value, error_msg = self.calc_engine.calculate(calc_type, rule, ulb_data)
            if error_msg:
                return None
            return value
        else:
            # Direct column value
            value, error_msg = self.calc_engine._get_column_value(rule['column_1'], ulb_data)
            if error_msg:
                return None
            return value
    
    def _merge_multi_part_data(self, mp_id: str, rule: pd.Series, primary_data: pd.DataFrame) -> Optional[pd.DataFrame]:
        """Merge data from multiple parts for calculation"""
        ref_part = rule.get('reference_part')
        ref_table = rule.get('reference_table')
        
        if pd.isna(ref_table):
            return primary_data
        
        # Extract table name
        if str(ref_table).startswith('mp_'):
            parts = str(ref_table).split('_')
            if len(parts) > 2:
                ref_table = '_'.join(parts[2:])
        
        ref_data = self.data_loader.get_ulb_data(mp_id, ref_table)
        if ref_data is None or ref_data.empty:
            return None
        
        # Merge on mp_id if both have it, otherwise assume single-row tables
        if 'mp_id' in primary_data.columns and 'mp_id' in ref_data.columns:
            merged = pd.merge(primary_data, ref_data, on='mp_id', how='left', suffixes=('', '_ref'))
        else:
            # For single-row tables, just concatenate columns
            merged = pd.concat([primary_data.reset_index(drop=True), ref_data.reset_index(drop=True)], axis=1)
        
        return merged
    
    def evaluate_statistical_rule(self, rule: pd.Series) -> List[Dict[str, Any]]:
        """Evaluate a statistical rule across all ULBs"""
        self.logger.info(f"  Evaluating statistical rule: {rule['checkpoint_id']} - {rule['description']}")
        
        # Collect metrics
        all_metrics = self.collect_metrics_for_rule(rule)
        
        # Group ULBs using the public method (delegates to PeerGrouping)
        peer_groups = self.group_ulbs_by_peer_criteria(rule)
        
        if not peer_groups:
            self.logger.warning(f"  No peer groups found for rule {rule['checkpoint_id']}")
            return []
        
        findings = []
        validation_type = str(rule['validation_type']).lower().strip()
        
        for group_name, ulb_ids in peer_groups.items():
            # Get metrics for this group
            group_metrics = {uid: all_metrics.get(uid) for uid in ulb_ids if all_metrics.get(uid) is not None}
            
            if len(group_metrics) < 3:
                self.logger.warning(f"  Insufficient data for group '{group_name}' ({len(group_metrics)} ULBs), skipping")
                continue
            
            # Calculate bounds using appropriate detector (via public methods)
            if validation_type == 'outlier_iqr':
                multiplier = float(rule.get('iqr_multiplier', 1.5))
                bounds = self.calculate_iqr_bounds(list(group_metrics.values()), multiplier)
            elif validation_type == 'outlier_zscore':
                stddev_limit = float(rule.get('stddev_limit', 2.0))
                bounds = self.calculate_zscore_bounds(list(group_metrics.values()), stddev_limit)
            else:
                self.logger.error(f"  Unknown statistical validation type: {validation_type}")
                continue
            
            if bounds is None:
                self.logger.warning(f"  Could not calculate bounds for group '{group_name}'")
                continue
            
            # Evaluate each ULB in the group
            for mp_id in ulb_ids:
                metric_value = all_metrics.get(mp_id)
                if metric_value is None:
                    continue
                
                # Check if outlier
                is_outlier = (metric_value < bounds['lower_bound']) or (metric_value > bounds['upper_bound'])
                
                if is_outlier:
                    finding = self._create_statistical_finding(
                        mp_id, rule, metric_value, bounds, group_name, validation_type
                    )
                    findings.append(finding)
        
        self.logger.info(f"  [OK] Found {len(findings)} statistical outliers")
        return findings
    
    def _create_statistical_finding(self, mp_id: str, rule: pd.Series, value: float, 
                                    bounds: Dict, group_name: str, validation_type: str) -> Dict[str, Any]:
        """Create a finding for statistical outlier"""
        ulb_info = self.data_loader.get_ulb_info(mp_id)
        severity = str(rule['severity']).capitalize() if pd.notna(rule.get('severity')) else 'Medium'
        
        # Determine if above or below bounds
        if value < bounds['lower_bound']:
            position = "below lower bound"
            bound_value = bounds['lower_bound']
        else:
            position = "above upper bound"
            bound_value = bounds['upper_bound']
        
        # Create detailed message based on method
        if validation_type == 'outlier_iqr':
            detail = (f"Value {value:.2f} is {position} {bound_value:.2f} "
                     f"(IQR method, multiplier={bounds['multiplier']}, "
                     f"Q1={bounds['q1']:.2f}, Q3={bounds['q3']:.2f}, IQR={bounds['iqr']:.2f}, "
                     f"peer group: {group_name}, N={bounds['n']})")
        else:  # zscore
            z_score = (value - bounds['mean']) / bounds['std'] if bounds['std'] > 0 else 0
            detail = (f"Value {value:.2f} is {position} {bound_value:.2f} "
                     f"(Z-score method, z={z_score:.2f}, limit={bounds['stddev_limit']}, "
                     f"mean={bounds['mean']:.2f}, std={bounds['std']:.2f}, "
                     f"peer group: {group_name}, N={bounds['n']})")
        
        # Add statistical context if available
        if pd.notna(rule.get('statistical_context')):
            detail += f" | Context: {rule['statistical_context']}"
        
        return {
            'mp_id': mp_id,
            'ulb_name': ulb_info['municipality_name'] if ulb_info else f'ID{mp_id}',
            'district': ulb_info['district_name'] if ulb_info else '',
            'rule_id': rule['checkpoint_id'],
            'part_no': str(rule.get('part', '')),
            'severity': severity,
            'check_type': validation_type,
            'description': rule['description'],
            'detail': detail
        }