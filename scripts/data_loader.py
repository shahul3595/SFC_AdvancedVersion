"""
ULB Audit Framework - Data Loader Module (CORRECTED VERSION - ALL 24 FILES)
Loads and structures all CSV files for processing
"""

import pandas as pd
import os
from pathlib import Path
import logging
from typing import List, Optional

from portability_config import (
    ENTITY_ID_COLUMN,
    ENTITY_ID_FALLBACKS,
    ENTITY_NAME_COLUMN,
    ENTITY_NAME_FALLBACKS,
    DISTRICT_COLUMN,
    DISTRICT_FALLBACKS,
    REGION_COLUMN,
    REGION_FALLBACKS,
    DATA_FILE_PREFIX,
    TABLE_FILE_PATTERNS,
    ULB_MASTER_TABLE_KEY,
)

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
        table_files = TABLE_FILE_PATTERNS

        
        # Try multiple potential file naming patterns
        loaded_count = 0

        for table_name, pattern_key in table_files.items():
            loaded = False

            # Pattern will match: <DATA_FILE_PREFIX>_<ANYDATE>_<tablename>.csv
            search_pattern = f"{DATA_FILE_PREFIX}_*_{pattern_key}.csv"
            matching_files = list(self.data_folder.glob(search_pattern))

            if matching_files:
                # If multiple versions exist, choose the most recently modified file
                filepath = max(matching_files, key=os.path.getmtime)

                try:
                    df = pd.read_csv(filepath, encoding='utf-8-sig')

                    if table_name == 'p7_assets':
                        df = self._normalize_commission_year(df)

                    df = self._add_portability_aliases(df)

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
        if ULB_MASTER_TABLE_KEY in self.data:
            df_p1 = self.data[ULB_MASTER_TABLE_KEY]
            available_columns = [
                col for col in ['mp_id', 'municipality_name', 'district_name', 'region_name']
                if col in df_p1.columns
            ]
            self.ulb_list = df_p1[available_columns].to_dict('records')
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

    def _get_first_available_column(self, df: pd.DataFrame, preferred: str, fallbacks: List[str]) -> Optional[str]:
        """Return first available column from preferred + fallback candidates."""
        candidates = [preferred] + [col for col in fallbacks if col != preferred]
        for column in candidates:
            if column and column in df.columns:
                return column
        return None

    def _add_portability_aliases(self, df: pd.DataFrame) -> pd.DataFrame:
        """Add canonical aliases so legacy code can run across mp/cp/tp schemas."""
        id_column = self._get_first_available_column(df, ENTITY_ID_COLUMN, ENTITY_ID_FALLBACKS)
        if id_column and 'mp_id' not in df.columns:
            df['mp_id'] = df[id_column]

        name_column = self._get_first_available_column(df, ENTITY_NAME_COLUMN, ENTITY_NAME_FALLBACKS)
        if name_column and 'municipality_name' not in df.columns:
            df['municipality_name'] = df[name_column]

        district_column = self._get_first_available_column(df, DISTRICT_COLUMN, DISTRICT_FALLBACKS)
        if district_column and 'district_name' not in df.columns:
            df['district_name'] = df[district_column]
        elif 'district_name' not in df.columns:
            df['district_name'] = ''

        region_column = self._get_first_available_column(df, REGION_COLUMN, REGION_FALLBACKS)
        if region_column and 'region_name' not in df.columns:
            df['region_name'] = df[region_column]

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
