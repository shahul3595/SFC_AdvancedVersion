"""
ULB Audit Framework - Data Loader Module (CORRECTED VERSION - ALL 24 FILES)
Loads and structures all CSV files for processing
"""

import pandas as pd
import os
from pathlib import Path
import logging

class DataLoader:
    """Loads ULB data from CSV files"""
    
    def __init__(self, data_folder):
        self.data_folder = Path(data_folder)
        self.data = {}
        self.ulb_list = []
        self.logger = logging.getLogger(__name__)
        
    def load_all_data(self):
        """Load all CSV files and organize by table name"""
        self.logger.info("Loading data from CSV files...")
        
        # ALL 24 Expected table files based on your complete dataset
        table_files = {
            # Part 1
            'p1_1_1_2': 'p1_1_p1_2',
            'p1_7': 'p1_7',
            'p1_8': 'p1_8',
            'p1_9': 'p1_9',

            # Part 2
            'p2_2_1_1_2_1_5': 'p2_2_1_1_2_1_5',
            'p2_1_6_p2_2_2_4': 'p2_2_1_6_p2_2_2_2_4',
            'p2_2_5': 'p2_2_5',
            'p2_2_6': 'p2_2_6',

            # Part 3
            'p3': 'p3',

            # Part 4
            'p4': 'p4',
            'p4_4_2_15_others': 'p4_4_2_15_others',

            # Part 5
            'p5_5_1_2_3': 'p5_5_1_2_3',
            'p5b_5_6': 'p5b_5_6',

            # Part 6
            'p6_1_6': 'p6_6_1',

            # Part 7
            'p7_14': 'p7_14',
            'p7': 'p7',

            # Part 8
            'p8': 'p8',

            # Part 9
            'p9': 'p9',
            'p9_9_14_2_a': 'p9_9_14_2_a',
            'p9_9_14_2_b': 'p9_9_14_2_b',
        }

        
        # Try multiple potential file naming patterns
        loaded_count = 0

        for table_name, pattern_key in table_files.items():
            loaded = False

            # Pattern will match: mp_<ANYDATE>_<tablename>.csv
            search_pattern = f"mp_*_{pattern_key}.csv"
            matching_files = list(self.data_folder.glob(search_pattern))

            if matching_files:
                # If multiple versions exist, choose the most recently modified file
                filepath = max(matching_files, key=os.path.getmtime)

                try:
                    df = pd.read_csv(filepath, encoding='utf-8-sig')

                    if table_name == 'p7_assets':
                        df = self._normalize_commission_year(df)

                    self.data[table_name] = df
                    self.logger.info(
                        f"  [OK] Loaded {table_name} from {filepath.name}: "
                        f"{len(df)} rows, {len(df.columns)} columns"
                    )
                    loaded = True
                    loaded_count += 1

                except Exception as e:
                    self.logger.warning(f"  [Critical] Failed to load {filepath.name}: {str(e)}")

            if not loaded:
                self.logger.warning(
                    f"  [WARNING] No file found matching pattern {search_pattern}"
                )

        
        self.logger.info(f"\n[OK] Successfully loaded {loaded_count} out of {len(table_files)} expected files")
        
        # Extract ULB list from Part 1
        if 'p1_1_1_2' in self.data: # Use the key defined in table_files
            df_p1 = self.data['p1_1_1_2']
            self.ulb_list = df_p1[['mp_id', 'municipality_name', 'district_name']].to_dict('records')
            self.logger.info(f"[OK] Found {len(self.ulb_list)} ULBs")
        else:
            self.logger.error("[Critical] Part 1 data not found - cannot extract ULB list")
        
        return self.data

    def _normalize_commission_year(self, df: pd.DataFrame) -> pd.DataFrame:
        """Normalize commission year values for Part 7 assets."""
        if 'p7_comm_year' not in df.columns:
            return df

        year_series = df['p7_comm_year'].astype(str).str.strip()
        year_series = year_series.replace(r'(?i)^before\s*1990$', '1989', regex=True)
        year_series = year_series.replace(r'(?i)^before1990$', '1989', regex=True)
        year_series = year_series.replace('', pd.NA)
        df['p7_comm_year'] = pd.to_numeric(year_series, errors='coerce')
        return df
    
    def get_ulb_data(self, mp_id, table_name):
        """Get data for specific ULB and table"""
        if table_name not in self.data:
            return None
        
        df = self.data[table_name]
        if 'mp_id' not in df.columns:
            return df  # Return full table if no mp_id column
        
        ulb_data = df[df['mp_id'] == mp_id].copy()
        return ulb_data if not ulb_data.empty else None
    
    def get_ulb_info(self, mp_id):
        """Get basic info for a ULB"""
        for ulb in self.ulb_list:
            if ulb['mp_id'] == mp_id:
                return ulb
        return None
    
    def get_all_ulb_ids(self):
        """Get list of all ULB IDs"""
        return [ulb['mp_id'] for ulb in self.ulb_list]
