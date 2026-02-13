"""
Peer Grouping - Groups ULBs based on various criteria
"""

import os
import pandas as pd
import re
import logging
from typing import Dict, List, Optional


class PeerGrouping:
    """Handles grouping of ULBs for peer comparison in statistical analysis"""

    def __init__(self, data_loader):
        """
        Args:
            data_loader: DataLoader instance for accessing ULB data
        """
        self.data_loader = data_loader
        self.logger = logging.getLogger(__name__)
        self.grouping_config = self._load_grouping_config()

    # ============================================================
    # CONFIG LOADER
    # ============================================================

    def _load_grouping_config(self) -> Dict[str, Dict[str, str]]:
        """Load peer grouping configuration from CSV"""

        # Go up 3 levels to reach project root
        project_root = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "../../../")
        )

        config_path = os.path.join(project_root, "config", "peer_grouping_config.csv")

        self.logger.info(f"Looking for peer grouping config at: {config_path}")

        if not os.path.exists(config_path):
            self.logger.error(f"peer_grouping_config.csv not found at {config_path}")
            return {}

        df = pd.read_csv(config_path)

        config = {}
        for _, row in df.iterrows():
            peer_type = str(row["peer_type"]).strip().lower()
            config[peer_type] = {
                "table": str(row["table_name"]).strip(),
                "column": str(row["column_name"]).strip(),
            }

        self.logger.info("[OK] Peer grouping config loaded successfully")

        return config


    # ============================================================
    # PUBLIC METHOD
    # ============================================================

    def group_ulbs_by_peer_criteria(self, rule: pd.Series) -> Dict[str, List[str]]:
        """
        Group ULBs based on peer_group_by setting
        """
        peer_group_by = str(rule.get("peer_group_by", "none")).lower().strip()

        if peer_group_by == "population_size":
            return self._group_by_population(rule)
        elif peer_group_by == "district":
            return self._group_by_district()
        elif peer_group_by == "municipality_grade":
            return self._group_by_municipality_grade()
        else:
            all_ulb_ids = self.data_loader.get_all_ulb_ids()
            return {"statewide": all_ulb_ids}

    # ============================================================
    # GROUPING METHODS
    # ============================================================

    def _get_table_and_column(self, peer_type: str):
        """Fetch table and column from config"""
        config = self.grouping_config.get(peer_type.lower())
        if not config:
            self.logger.error(f"Grouping config missing for '{peer_type}'")
            return None, None

        table_name = config["table"]
        column_name = config["column"]

        if table_name not in self.data_loader.data:
            self.logger.error(f"Table '{table_name}' not found in data_loader")
            return None, None

        df = self.data_loader.data[table_name]

        if column_name not in df.columns:
            self.logger.error(f"Column '{column_name}' not found in table '{table_name}'")
            return None, None

        return df, column_name

    # -------------------------------
    # Population Grouping
    # -------------------------------

    def _group_by_population(self, rule: pd.Series) -> Dict[str, List[str]]:
        """Group ULBs by population range"""

        pop_min = rule.get("peer_population_min")
        pop_max = rule.get("peer_population_max")

        if pd.isna(pop_min) or pd.isna(pop_max):
            self.logger.warning(
                f"Population bounds missing for rule {rule.get('checkpoint_id')}, using statewide"
            )
            return {"statewide": self.data_loader.get_all_ulb_ids()}

        df, pop_col = self._get_table_and_column("population_size")
        if df is None:
            return {}

        pop_min = float(pop_min)
        pop_max = float(pop_max)

        df_filtered = df[
            (pd.to_numeric(df[pop_col], errors="coerce") >= pop_min)
            & (pd.to_numeric(df[pop_col], errors="coerce") <= pop_max)
        ]

        ulb_ids = df_filtered["mp_id"].tolist()
        group_name = f"pop_{int(pop_min/1000)}k-{int(pop_max/1000)}k"

        return {group_name: ulb_ids}

    # -------------------------------
    # District Grouping
    # -------------------------------

    def _group_by_district(self) -> Dict[str, List[str]]:
        """Group ULBs by district"""

        df, district_col = self._get_table_and_column("district")
        if df is None:
            return {}

        groups = {}
        for district in df[district_col].dropna().unique():
            ulb_ids = df[df[district_col] == district]["mp_id"].tolist()
            groups[str(district)] = ulb_ids

        return groups

    # -------------------------------
    # Municipality Grade Grouping
    # -------------------------------

    def _group_by_municipality_grade(self) -> Dict[str, List[str]]:
        """Group ULBs by municipality grade"""

        df, grade_col = self._get_table_and_column("municipality_grade")
        if df is None:
            return {}

        groups = {}
        for grade in df[grade_col].dropna().unique():
            grade_str = str(grade).strip()
            ulb_ids = df[df[grade_col] == grade]["mp_id"].tolist()
            groups[grade_str] = ulb_ids

        return groups

    # ============================================================
    # OPTIONAL HELPER (KEPT FROM ORIGINAL)
    # ============================================================

    def extract_municipality_grade(self, ulb_name: str) -> Optional[str]:
        """Extract municipality grade from ULB name (fallback utility)"""
        if pd.isna(ulb_name):
            return None

        ulb_name = str(ulb_name).upper()

        match = re.search(r"GRADE\s+([IVX]+)", ulb_name)
        if match:
            return f"Grade {match.group(1)}"

        match = re.search(r"(SELECTION|SPECIAL)\s+GRADE", ulb_name)
        if match:
            return f"{match.group(1).capitalize()} Grade"

        if "CORPORATION" in ulb_name:
            return "Municipal Corporation"

        if "MUNICIPALITY" in ulb_name:
            return "Municipality (Unclassified)"

        return None
