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
        """Fetch primary and optional reference data"""
        primary_table = self._clean_table_name(rule.get('primary_table'))
        ref_table = self._clean_table_name(rule.get('reference_table'))
        
        if not primary_table:
            return None, None
            
        primary_df = self.loader.get_ulb_data(mp_id, primary_table)
        
        # Handle multi-part/reference data merge
        if str(rule.get('multi_part', '')).lower() == 'yes' and ref_table:
            ref_df = self.loader.get_ulb_data(mp_id, ref_table)
            if ref_df is None or ref_df.empty:
                return primary_df, None
            
            # Simple merge logic mirroring StatisticalEngine._merge_multi_part_data
            if primary_df is not None and 'mp_id' in primary_df.columns and 'mp_id' in ref_df.columns:
                 # Check for duplicates before merge to prevent explosion
                if len(primary_df) == 1 and len(ref_df) == 1:
                    # Cartesian join for single row summaries
                    merged = pd.concat([primary_df.reset_index(drop=True), ref_df.reset_index(drop=True)], axis=1)
                    # Remove duplicate columns if any (suffixes handled by concat usually)
                    return merged, None
                else:
                    # Standard merge
                    merged = pd.merge(primary_df, ref_df, on='mp_id', how='left', suffixes=('', '_ref'))
                    return merged, None
            else:
                 return primary_df, ref_df # Return separately if merge hard
        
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
                # If no calculation type, just take column_1 value
                if calc_type == 'none' or calc_type == '':
                    calc_val, calc_err = self.calc_engine._get_column_value(col1, data)
                else:
                    calc_val, calc_err = self.calc_engine.calculate(calc_type, rule, data)

                row['Calculated Value'] = calc_val
                
                if calc_err:
                    row['Status'] = f"Calc Error: {calc_err}"
                    row['Pass/Fail'] = "Error"
                else:
                    # Check Threshold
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
        results = []
        col1 = rule.get('column_1')
        col2 = rule.get('column_2')
        operator = rule.get('operator')
        
        primary_tbl_name = self._clean_table_name(rule.get('primary_table'))
        ref_tbl_name = self._clean_table_name(rule.get('reference_table'))

        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            
            p_data = self.loader.get_ulb_data(mp_id, primary_tbl_name)
            r_data = self.loader.get_ulb_data(mp_id, ref_tbl_name)

            row = {
                'mp_id': mp_id, 'ULB Name': ulb_name,
                'Primary Table': primary_tbl_name,
                'Ref Table': ref_tbl_name,
                'Col 1': self._friendly_name(col1),
                'Col 2': self._friendly_name(col2)
            }


            if p_data is None or p_data.empty or r_data is None or r_data.empty:
                row['Status'] = 'Skipped (Missing Data)'
                row['Pass/Fail'] = 'N/A'
                results.append(row)
                continue

            val1, err1 = self.calc_engine._get_column_value(col1, p_data)
            val2, err2 = self.calc_engine._get_column_value(col2, r_data)
            
            row['Primary Value'] = val1
            row['Ref Value'] = val2

            if err1 or err2:
                row['Status'] = f"Data Error: {err1 or ''} {err2 or ''}"
                row['Pass/Fail'] = 'Error'
            else:
                # Perform basic comparison logic manually to verify
                passed = True
                detail = "Match"
                
                try:
                    if operator in ['=', '==']:
                        # Tolerance for floats
                        if abs(val1 - val2) > 0.01: passed = False
                    elif operator == '>': passed = val1 > val2
                    elif operator == '<': passed = val1 < val2
                    elif operator == '>=': passed = val1 >= val2
                    elif operator == '<=': passed = val1 <= val2
                    elif operator == '!=': passed = val1 != val2
                    
                    # Special check: Ratio logic if calculation_type is ratio in a cross table
                    calc_type = str(rule.get('calculation_type', 'none')).lower()
                    if calc_type == 'ratio':
                        if val2 != 0:
                            ratio = val1 / val2
                            passed, detail = self.threshold_checker.check_threshold(ratio, rule.get('threshold'), rule)
                            row['Calculated Ratio'] = ratio
                        else:
                            passed = False
                            detail = "Div by Zero"

                    if not passed and detail == "Match":
                        detail = f"{val1} {operator} {val2} Failed"
                except:
                    passed = False
                    detail = "Comparison Error"

                row['Operator'] = operator
                row['Pass/Fail'] = 0 if passed else 1
                row['Detail'] = detail

            results.append(row)
        return pd.DataFrame(results)

    def process_consistency_rule(self, rule):
        results = []
        col1 = rule.get('column_1')
        col2 = rule.get('column_2')
        operator = rule.get('operator')
        
        for mp_id in self.all_mp_ids:
            ulb_name, district = self._get_ulb_details(mp_id)
            data, _ = self._fetch_data(mp_id, rule)
            
            row = {'mp_id': mp_id, 'ULB Name': ulb_name, 'Col 1': self._friendly_name(col1), 'Col 2': self._friendly_name(col2)}
            
            if data is None or data.empty:
                row['Status'] = 'No Data'
                results.append(row)
                continue

            val1, _ = self.calc_engine._get_column_value(col1, data)
            val2, _ = self.calc_engine._get_column_value(col2, data)
            
            # Handle 3-column difference checks (defined in rule_executor._check_consistency_rule)
            calc_type = str(rule.get('calculation_type', '')).lower()
            if calc_type == 'difference' and pd.notna(rule.get('column_3')):
                col3 = rule.get('column_3')
                val3, _ = self.calc_engine._get_column_value(col3, data)
                row['Col 3'] = col3
                row['Val 3'] = val3
                if val2 is not None and val3 is not None:
                    val2 = val2 - val3 # Adjust logic as per engine
                    row['adjusted_val2 (col2-col3)'] = val2
            
            row['Val 1'] = val1
            row['Val 2'] = val2
            row['Operator'] = operator

            if val1 is None or val2 is None:
                 row['Pass/Fail'] = 'Error (Nulls)'
            else:
                passed = True
                if operator in ['=', '==']: passed = abs(val1 - val2) < 0.01
                elif operator == '<=': passed = val1 <= val2
                elif operator == '>=': passed = val1 >= val2
                elif operator == '<': passed = val1 < val2
                elif operator == '>': passed = val1 > val2
                elif operator == '!=': passed = val1 != val2
                
                row['Pass/Fail'] = 0 if passed else 1
            
            results.append(row)
        return pd.DataFrame(results)

    def process_statistical_rule(self, rule):
        # The StatisticalEngine calculates bounds based on peer groups.
        # We want to show the metric, the bounds, and the result for ALL ULBs.
        
        results = []
        
        # 1. Collect Metrics (using engine logic)
        metrics = self.stat_engine.collect_metrics_for_rule(rule)
        
        # 2. Get Peer Groups
        peer_groups = self.stat_engine.group_ulbs_by_peer_criteria(rule)
        
        # 3. Process by group to determine bounds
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

            # Record result for every ULB in this group
            for mp_id in ulb_ids:
                ulb_name, district = self._get_ulb_details(mp_id)
                val = metrics.get(mp_id)
                
                row = {
                    'mp_id': mp_id,
                    'ULB Name': ulb_name,
                    'Peer Group': group_name,
                    'Metric Value': val,
                    'Method': val_type
                }
                
                if bounds:
                    row['Lower Bound'] = bounds['lower_bound']
                    row['Upper Bound'] = bounds['upper_bound']
                    row['Group Mean/Med'] = bounds.get('mean', bounds.get('q1')) # approximate context
                    
                    if val is not None:
                        is_outlier = (val < bounds['lower_bound']) or (val > bounds['upper_bound'])
                        row['Pass/Fail'] = 1 if is_outlier else 0 # 1 = Outlier (Fail)
                        row['Detail'] = "Outlier" if is_outlier else "Normal"
                    else:
                        row['Pass/Fail'] = "N/A"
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
            row = {'mp_id': mp_id, 'ULB Name': ulb_name, 'Cols Checked': friendly_cols}

            
            if data is None or data.empty:
                row['Pass/Fail'] = 'N/A'
                results.append(row)
                continue
                
            missing = []
            for c in cols:
                if c not in data.columns:
                    missing.append(f"{c} (Not Found)")
                elif data[c].isna().all() or (pd.to_numeric(data[c], errors='coerce').sum() == 0):
                    missing.append(c)
            
            row['Missing/Zero Cols'] = ", ".join(missing)
            row['Pass/Fail'] = 1 if missing else 0
            
            results.append(row)
        return pd.DataFrame(results)

    def generate_excel(self, output_file=None):
        logger.info(f"Starting verification for {len(self.rules_df)} rules...")

        # 📁 Build output folder path (Project/Rule_Validation_Excels)
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        output_folder = os.path.join(base_dir, "Rule_Validation_Excels")
        os.makedirs(output_folder, exist_ok=True)

        # 🕒 Timestamped filename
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
                    logger.error(f"Failed to process {chk_id}: {str(e)}")
                    continue
        
        logger.info(f"Verification completed. File saved: {output_file}")


if __name__ == "__main__":
    # Define paths
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    RULES_FILE = os.path.join(BASE_DIR, 'config', 'ValidationRules_v1_Corrected.csv')
    
    verifier = RuleVerifier(DATA_DIR, RULES_FILE)
    verifier.generate_excel(os.path.join(BASE_DIR, 'rule_verification_full.xlsx'))