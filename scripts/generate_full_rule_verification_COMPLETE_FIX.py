import pandas as pd
import os
import sys
import logging
import numpy as np
from pathlib import Path

# Add parent directory to path to import engine modules
sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from data_loader import DataLoader
from validation import CalculationEngine, ThresholdChecker, StatisticalEngine

# Setup Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class RuleVerifier:
    def __init__(self, data_folder, rules_file):
        self.loader = DataLoader(data_folder)
        self.loader.load_all_data()
        
        self.rules_df = pd.read_csv(rules_file)
        # Filter only enabled rules
        if 'enabled' in self.rules_df.columns:
            self.rules_df = self.rules_df[self.rules_df['enabled'] == True]
        
        self.calc_engine = CalculationEngine()
        self.threshold_checker = ThresholdChecker()
        self.stat_engine = StatisticalEngine(self.loader, self.calc_engine)
        
        # Get all ULBs
        self.ulb_list = self.loader.ulb_list
        self.all_mp_ids = [ulb['mp_id'] for ulb in self.ulb_list]
        
        # Load column metadata
        meta_path = os.path.join(data_folder, 'UsefulForMapping', 'column_metadata.csv')
        self.column_meta = {}
        if os.path.exists(meta_path):
            meta_df = pd.read_csv(meta_path)
            self.column_meta = dict(zip(meta_df['Database Column'], meta_df['Description']))

    def _clean_table_name(self, table_name):
        """Matches the logic in RuleExecutor to map CSV table names to DataLoader keys"""
        if pd.isna(table_name):
            return None
        table_name = str(table_name).strip()
        if table_name.startswith('mp_'):
            parts = table_name.split('_')
            if len(parts) > 2:
                return '_'.join(parts[2:])
        return table_name

    def _get_ulb_details(self, mp_id):
        info = self.loader.get_ulb_info(mp_id)
        if info:
            return info.get('municipality_name', 'Unknown'), info.get('district_name', 'Unknown')
        return 'Unknown', 'Unknown'
        
    def _friendly_name(self, col):
        if pd.isna(col):
            return ""
        col = str(col).strip()
        return self.column_meta.get(col, col)

    def _fetch_data(self, mp_id, rule):
        """
        Fetch primary and optional reference data with proper multi-part merging.
        FIXED: Now handles column duplication and sector filtering.
        """
        primary_table = self._clean_table_name(rule.get('primary_table'))
        ref_table = self._clean_table_name(rule.get('reference_table'))
        
        if not primary_table:
            return None, None
            
        primary_df = self.loader.get_ulb_data(mp_id, primary_table)
        
        if primary_df is None or primary_df.empty:
            return None, None
        
        # NEW: Apply sector filter if specified
        sector_filter = rule.get('sector_filter')
        if pd.notna(sector_filter):
            sector_filter = str(sector_filter).strip()
            # Check if this is Part 6 or Part 7
            if 'p6_subsector_key' in primary_df.columns:
                logger.debug(f"Filtering Part 6 to sector: {sector_filter}")
                primary_df = primary_df[primary_df['p6_subsector_key'] == sector_filter].copy()
            elif 'p7_subsector_key' in primary_df.columns:
                logger.debug(f"Filtering Part 7 to sector: {sector_filter}")
                primary_df = primary_df[primary_df['p7_subsector_key'] == sector_filter].copy()
            
            if primary_df.empty:
                logger.debug(f"No data found for sector {sector_filter}")
                return None, None
        
        # Handle multi-part/reference data merge
        if str(rule.get('multi_part', '')).lower() == 'yes' and ref_table:
            ref_df = self.loader.get_ulb_data(mp_id, ref_table)
            
            if ref_df is None or ref_df.empty:
                return primary_df, None
            
            # Check if both have mp_id column for merging
            if 'mp_id' in primary_df.columns and 'mp_id' in ref_df.columns:
                # CASE 1: Both single row → Horizontal concat (avoid duplicate mp_id)
                if len(primary_df) == 1 and len(ref_df) == 1:
                    # Remove duplicate columns to avoid conflicts
                    ref_cols = [c for c in ref_df.columns if c not in primary_df.columns or c == 'mp_id']
                    ref_unique = [c for c in ref_cols if c != 'mp_id']
                    
                    merged = pd.concat([
                        primary_df.reset_index(drop=True), 
                        ref_df[ref_unique].reset_index(drop=True)
                    ], axis=1)
                    return merged, None
                
                # CASE 2: One or both multi-row → Standard merge
                else:
                    merged = pd.merge(primary_df, ref_df, on='mp_id', how='left', suffixes=('', '_ref'))
                    return merged, None
            else:
                # Can't merge without mp_id
                return primary_df, ref_df
        
        return primary_df, None

    def process_threshold_rule(self, rule):
        results = []
        col1 = rule.get('column_1')
        col2 = rule.get('column_2')
        calc_type = str(rule.get('calculation_type', 'none')).lower()
        operator = rule.get('operator')
        threshold = rule.get('threshold')

        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            data, _ = self._fetch_data(mp_id, rule)
            
            row = {
                'mp_id': mp_id, 
                'ULB Name': ulb_name, 
                'District': district,
                'Column 1': self._friendly_name(col1),
                'Column 2': self._friendly_name(col2)
            }

            if data is None or data.empty:
                row.update({'Status': 'Skipped (No Data)', 'Pass/Fail': 'N/A'})
                results.append(row)
                continue

            # Get Raw Values
            val1, err1 = self.calc_engine._get_column_value(col1, data)
            val2, err2 = self.calc_engine._get_column_value(col2, data) if pd.notna(col2) else (None, None)
            
            row['Val 1 (Raw)'] = val1
            row['Val 2 (Raw)'] = val2

            # Calculate
            try:
                if calc_type == 'none' or calc_type == '':
                    calc_val, calc_err = self.calc_engine._get_column_value(col1, data)
                else:
                    calc_val, calc_err = self.calc_engine.calculate(calc_type, rule, data)

                row['Calculated Value'] = calc_val
                
                if calc_err:
                    row['Status'] = f"Calc Error: {calc_err}"
                    row['Pass/Fail'] = "Error"
                else:
                    passed, detail = self.threshold_checker.check_threshold(calc_val, threshold, rule)
                    row['Operator'] = operator
                    row['Threshold'] = threshold
                    row['Pass/Fail'] = 0 if passed else 1
                    row['Detail'] = detail
            except Exception as e:
                row['Status'] = f"Exception: {str(e)}"
                row['Pass/Fail'] = "Error"

            results.append(row)
        return pd.DataFrame(results)

    def process_cross_table_rule(self, rule):
        """
        FIXED: Now uses _fetch_data() which properly handles multi-part merging
        """
        results = []
        col1 = rule.get('column_1')
        col2 = rule.get('column_2')
        operator = rule.get('operator')
        
        # Keep table names for display
        primary_tbl_name = self._clean_table_name(rule.get('primary_table'))
        ref_tbl_name = self._clean_table_name(rule.get('reference_table'))

        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            
            # ✅ FIX: Use _fetch_data which handles multi-part merging
            merged_data, _ = self._fetch_data(mp_id, rule)

            row = {
                'mp_id': mp_id, 
                'ULB Name': ulb_name,
                'District': district,
                'Primary Table': primary_tbl_name,
                'Ref Table': ref_tbl_name,
                'Col 1': self._friendly_name(col1),
                'Col 2': self._friendly_name(col2)
            }

            if merged_data is None or merged_data.empty:
                row['Status'] = 'Skipped (Missing Data)'
                row['Pass/Fail'] = 'N/A'
                results.append(row)
                continue

            # Extract values from merged data
            val1, err1 = self.calc_engine._get_column_value(col1, merged_data)
            val2, err2 = self.calc_engine._get_column_value(col2, merged_data)

            row['Val 1'] = val1
            row['Val 2'] = val2

            if err1:
                row['Status'] = f"Col1 Error: {err1}"
                row['Pass/Fail'] = 'Error'
                results.append(row)
                continue
            
            if err2:
                row['Status'] = f"Col2 Error: {err2}"
                row['Pass/Fail'] = 'Error'
                results.append(row)
                continue

            # Apply comparison
            try:
                passed = False
                detail = ""
                
                if operator in ['=', '==']:
                    tolerance = max(abs(val2) * 0.01, 0.01)
                    passed = abs(val1 - val2) <= tolerance
                    detail = f"{val1:.2f} {'=' if passed else '!='} {val2:.2f}"
                elif operator == '>=':
                    passed = val1 >= val2
                    detail = f"{val1:.2f} {'>=' if passed else '<'} {val2:.2f}"
                elif operator == '<=':
                    passed = val1 <= val2
                    detail = f"{val1:.2f} {'<=' if passed else '>'} {val2:.2f}"
                elif operator == '>':
                    passed = val1 > val2
                    detail = f"{val1:.2f} {'>' if passed else '<='} {val2:.2f}"
                elif operator == '<':
                    passed = val1 < val2
                    detail = f"{val1:.2f} {'<' if passed else '>='} {val2:.2f}"
                
                row['Operator'] = operator
                row['Pass/Fail'] = 0 if passed else 1
                row['Detail'] = detail
                
            except Exception as e:
                row['Status'] = f"Comparison Error: {str(e)}"
                row['Pass/Fail'] = 'Error'
            
            results.append(row)
        
        return pd.DataFrame(results)

    def process_consistency_rule(self, rule):
        """
        NEW METHOD: Process consistency rules (e.g., col1 >= col2, col1 = col2)
        """
        results = []
        col1 = rule.get('column_1')
        col2 = rule.get('column_2')
        col3 = rule.get('column_3')
        operator = rule.get('operator')
        calc_type = str(rule.get('calculation_type', 'none')).lower()

        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            data, _ = self._fetch_data(mp_id, rule)
            
            row = {
                'mp_id': mp_id, 
                'ULB Name': ulb_name, 
                'District': district,
                'Column 1': self._friendly_name(col1),
                'Column 2': self._friendly_name(col2),
                'Column 3': self._friendly_name(col3) if pd.notna(col3) else ''
            }

            if data is None or data.empty:
                row.update({'Status': 'Skipped (No Data)', 'Pass/Fail': 'N/A'})
                results.append(row)
                continue

            # Handle 3-column difference calculation
            if calc_type == 'difference' and pd.notna(col3):
                expected_val, err1 = self.calc_engine._get_column_value(col1, data)
                minuend, err2 = self.calc_engine._get_column_value(col2, data)
                subtrahend, err3 = self.calc_engine._get_column_value(col3, data)
                
                if err1 or err2 or err3:
                    row['Status'] = f"Error: {err1 or err2 or err3}"
                    row['Pass/Fail'] = 'Error'
                    results.append(row)
                    continue
                
                val1 = expected_val
                val2 = minuend - subtrahend
                row['Val 1 (Expected)'] = val1
                row['Val 2 (Calculated)'] = val2
            else:
                # Standard comparison
                val1, err1 = self.calc_engine._get_column_value(col1, data)
                val2, err2 = self.calc_engine._get_column_value(col2, data)
                
                if err1 or err2:
                    row['Status'] = f"Error: {err1 or err2}"
                    row['Pass/Fail'] = 'Error'
                    results.append(row)
                    continue
                
                row['Val 1'] = val1
                row['Val 2'] = val2

            # Apply operator
            try:
                passed = False
                detail = ""
                
                if operator in ['=', '==']:
                    tolerance = max(abs(val2) * 0.01, 0.01)
                    passed = abs(val1 - val2) <= tolerance
                    detail = f"{val1:.2f} {'=' if passed else '!='} {val2:.2f}"
                elif operator == '>=':
                    passed = val1 >= val2
                    detail = f"{val1:.2f} {'>=' if passed else '<'} {val2:.2f}"
                elif operator == '<=':
                    passed = val1 <= val2
                    detail = f"{val1:.2f} {'<=' if passed else '>'} {val2:.2f}"
                elif operator == '>':
                    passed = val1 > val2
                    detail = f"{val1:.2f} {'>' if passed else '<='} {val2:.2f}"
                elif operator == '<':
                    passed = val1 < val2
                    detail = f"{val1:.2f} {'<' if passed else '>='} {val2:.2f}"
                elif operator == '!=':
                    passed = val1 != val2
                    detail = f"{val1:.2f} {'!=' if passed else '=='} {val2:.2f}"
                
                row['Operator'] = operator
                row['Pass/Fail'] = 0 if passed else 1
                row['Detail'] = detail
                
            except Exception as e:
                row['Status'] = f"Exception: {str(e)}"
                row['Pass/Fail'] = 'Error'

            results.append(row)
        
        return pd.DataFrame(results)

    def process_row_level_rule(self, rule):
        """
        NEW METHOD: Process row-level validation for multi-row tables (Part 6, Part 7).
        Validates each row (sector) individually.
        """
        results = []
        col1 = rule.get('column_1')
        col2 = rule.get('column_2')
        operator = rule.get('operator')
        primary_table = self._clean_table_name(rule.get('primary_table'))
        
        # Determine sector key column
        if 'p6' in primary_table.lower():
            sector_key_col = 'p6_subsector_key'
        elif 'p7' in primary_table.lower():
            sector_key_col = 'p7_subsector_key'
        else:
            logger.warning(f"Row-level validation requires Part 6 or 7, got: {primary_table}")
            return pd.DataFrame()

        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            data = self.loader.get_ulb_data(mp_id, primary_table)
            
            if data is None or data.empty:
                row = {
                    'mp_id': mp_id,
                    'ULB Name': ulb_name,
                    'District': district,
                    'Sector': 'N/A',
                    'Status': 'No Data',
                    'Pass/Fail': 'N/A'
                }
                results.append(row)
                continue
            
            if sector_key_col not in data.columns:
                logger.warning(f"Sector key '{sector_key_col}' not found in {primary_table}")
                continue
            
            # Validate each row individually
            for idx, sector_row in data.iterrows():
                sector_key = sector_row.get(sector_key_col, 'Unknown')
                row_df = pd.DataFrame([sector_row])
                
                # Get values (support_sum=False for single row)
                val1, err1 = self.calc_engine._get_column_value(col1, row_df, support_sum=False)
                val2, err2 = self.calc_engine._get_column_value(col2, row_df, support_sum=False)
                
                result_row = {
                    'mp_id': mp_id,
                    'ULB Name': ulb_name,
                    'District': district,
                    'Sector': sector_key,
                    'Column 1': self._friendly_name(col1),
                    'Column 2': self._friendly_name(col2),
                    'Val 1': val1,
                    'Val 2': val2
                }
                
                if err1 or err2:
                    result_row['Status'] = f"Error: {err1 or err2}"
                    result_row['Pass/Fail'] = 'Error'
                    results.append(result_row)
                    continue
                
                # Skip if both are zero (no activity)
                if (val1 is None or val1 == 0) and (val2 is None or val2 == 0):
                    result_row['Status'] = 'Skipped (No Activity)'
                    result_row['Pass/Fail'] = 'N/A'
                    results.append(result_row)
                    continue
                
                # Apply operator
                try:
                    if operator == '>':
                        if val1 > 0:
                            passed = val2 > 0
                            detail = f"Exp: {val1:.2f}, Units: {val2:.2f}"
                        else:
                            passed = True
                            detail = "No expenditure"
                    elif operator in ['=', '==']:
                        tolerance = max(abs(val2) * 0.01, 0.01)
                        passed = abs(val1 - val2) <= tolerance
                        detail = f"{val1:.2f} {'=' if passed else '!='} {val2:.2f}"
                    elif operator == '>=':
                        passed = val1 >= val2
                        detail = f"{val1:.2f} vs {val2:.2f}"
                    elif operator == '<=':
                        passed = val1 <= val2
                        detail = f"{val1:.2f} vs {val2:.2f}"
                    else:
                        detail = f"Unsupported operator: {operator}"
                        passed = False
                    
                    result_row['Operator'] = operator
                    result_row['Pass/Fail'] = 0 if passed else 1
                    result_row['Detail'] = detail
                    
                except Exception as e:
                    result_row['Status'] = f"Validation Error: {str(e)}"
                    result_row['Pass/Fail'] = 'Error'
                
                results.append(result_row)
        
        return pd.DataFrame(results)

    def process_statistical_rule(self, rule):
        results = []
        
        metrics = self.stat_engine.collect_metrics_for_rule(rule)
        peer_groups = self.stat_engine.group_ulbs_by_peer_criteria(rule)
        val_type = str(rule.get('validation_type')).lower()
        
        for group_name, ulb_ids in peer_groups.items():
            group_values = [metrics.get(uid) for uid in ulb_ids if metrics.get(uid) is not None]
            
            bounds = None
            if len(group_values) >= 3:
                if val_type == 'outlier_iqr':
                    mult = float(rule.get('iqr_multiplier', 1.5))
                    bounds = self.stat_engine.calculate_iqr_bounds(group_values, mult)
                elif val_type == 'outlier_zscore':
                    limit = float(rule.get('stddev_limit', 2.0))
                    bounds = self.stat_engine.calculate_zscore_bounds(group_values, limit)

            for mp_id in ulb_ids:
                ulb_name, district = self._get_ulb_details(mp_id)
                val = metrics.get(mp_id)
                
                row = {
                    'mp_id': mp_id,
                    'ULB Name': ulb_name,
                    'District': district,
                    'Peer Group': group_name,
                    'Metric Value': val,
                    'Method': val_type
                }
                
                if bounds:
                    row['Lower Bound'] = bounds['lower_bound']
                    row['Upper Bound'] = bounds['upper_bound']
                    row['Group Mean/Med'] = bounds.get('mean', bounds.get('q1'))
                    
                    if val is not None:
                        is_outlier = (val < bounds['lower_bound']) or (val > bounds['upper_bound'])
                        row['Pass/Fail'] = 1 if is_outlier else 0
                        row['Detail'] = "Outlier" if is_outlier else "Normal"
                    else:
                        row['Pass/Fail'] = "N/A"
                        row['Detail'] = "No Data"
                else:
                    row['Detail'] = "Insufficient Data for Group"
                    row['Pass/Fail'] = "N/A"
                
                results.append(row)
                
        return pd.DataFrame(results)
    
    def process_completeness_rule(self, rule):
        results = []
        col_str = rule.get('column_1')
        cols = [c.strip() for c in col_str.split(',')] if ',' in str(col_str) else [str(col_str)]
        
        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            data, _ = self._fetch_data(mp_id, rule)
            
            friendly_cols = ", ".join([self._friendly_name(c.strip()) for c in col_str.split(',')])
            row = {
                'mp_id': mp_id, 
                'ULB Name': ulb_name, 
                'District': district,
                'Cols Checked': friendly_cols
            }
            
            if data is None or data.empty:
                row['Pass/Fail'] = 'N/A'
                row['Detail'] = 'No data'
                results.append(row)
                continue
                
            missing = []
            for c in cols:
                if c not in data.columns:
                    missing.append(f"{c} (Not Found)")
                elif data[c].isna().all() or (pd.to_numeric(data[c], errors='coerce').sum() == 0):
                    missing.append(c)
            
            row['Missing/Zero Cols'] = ", ".join(missing) if missing else "None"
            row['Pass/Fail'] = 1 if missing else 0
            row['Detail'] = f"Missing: {len(missing)}/{len(cols)}" if missing else "Complete"
            
            results.append(row)
        return pd.DataFrame(results)

    def generate_excel(self, output_file=None):
        logger.info(f"Starting verification for {len(self.rules_df)} rules...")

        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_folder = os.path.join(base_dir, "Rule_Validation_Excels")
        os.makedirs(output_folder, exist_ok=True)

        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_file = os.path.join(output_folder, f"rule_validation_report_{timestamp}.xlsx")

        logger.info(f"Saving report to: {output_file}")
        
        with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
            for idx, rule in self.rules_df.iterrows():
                chk_id = str(rule['checkpoint_id'])
                v_type = str(rule['validation_type']).lower().strip()
                desc = rule.get('description', 'No Desc')
                
                logger.info(f"Processing {chk_id}: {desc} ({v_type})")
                
                df_res = pd.DataFrame()
                
                try:
                    if v_type == 'threshold' or v_type == 'percentage':
                        df_res = self.process_threshold_rule(rule)
                    elif v_type == 'cross_table':
                        df_res = self.process_cross_table_rule(rule)
                    elif v_type == 'consistency':
                        df_res = self.process_consistency_rule(rule)
                    elif v_type == 'row_level':
                        df_res = self.process_row_level_rule(rule)
                    elif v_type in ['outlier_iqr', 'outlier_zscore']:
                        df_res = self.process_statistical_rule(rule)
                    elif v_type == 'completeness':
                        df_res = self.process_completeness_rule(rule)
                    else:
                        logger.warning(f"Unknown validation type: {v_type}")
                        continue
                        
                    # Write to Excel
                    sheet_name = "".join(x for x in chk_id if x.isalnum() or x in ['-','_'])[:31]
                    
                    # Add rule metadata at top
                    meta = pd.DataFrame([
                        ['Rule ID', chk_id],
                        ['Description', desc],
                        ['Type', v_type],
                        ['Formula', f"{rule.get('column_1')} {rule.get('operator')} {rule.get('column_2')}"]
                    ])
                    meta.to_excel(writer, sheet_name=sheet_name, index=False, header=False, startrow=0)
                    
                    # Write data
                    if not df_res.empty:
                        fails = df_res[df_res['Pass/Fail'] == 1]
                        passes = df_res[df_res['Pass/Fail'] == 0]

                        start_row = 5

                        # Write Failures first
                        if not fails.empty:
                            fails.to_excel(writer, sheet_name=sheet_name, index=False, startrow=start_row)
                            start_row += len(fails) + 3
                        else:
                            pd.DataFrame(["No Failures"]).to_excel(writer, sheet_name=sheet_name, index=False, startrow=start_row)
                            start_row += 3

                        # Write Passed section
                        if not passes.empty:
                            passes.to_excel(writer, sheet_name=sheet_name, index=False, startrow=start_row)
                    else:
                        pd.DataFrame(["No Results Computed"]).to_excel(writer, sheet_name=sheet_name, startrow=5)

                except Exception as e:
                    logger.error(f"Failed to process {chk_id}: {str(e)}", exc_info=True)
                    continue
        
        logger.info(f"✅ Verification completed. File saved: {output_file}")
        return output_file


if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    RULES_FILE = os.path.join(BASE_DIR, 'config', 'ValidationRules_v1_Corrected.csv')
    
    verifier = RuleVerifier(DATA_DIR, RULES_FILE)
    verifier.generate_excel()
