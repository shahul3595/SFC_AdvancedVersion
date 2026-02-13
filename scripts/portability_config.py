"""
Central portability configuration.

Update these variables when moving the audit app to a new ULB database type.
Keep all portability-sensitive identifiers in this one file.
"""

# =========================
# CORE IDENTIFIER COLUMNS
# =========================
# Primary ID column for a ULB record (examples: mp_id, cp_id, tp_id)
ENTITY_ID_COLUMN = "mp_id"

# Fallback ID candidates auto-detected if ENTITY_ID_COLUMN is not present
ENTITY_ID_FALLBACKS = ["mp_id", "cp_id", "tp_id"]

# ULB display/name column (examples: municipality_name, corporation_name, town_panchayath_name)
ENTITY_NAME_COLUMN = "municipality_name"
ENTITY_NAME_FALLBACKS = [
    "municipality_name",
    "corporation_name",
    "town_panchayath_name",
]

# Optional geography columns (set to None if not used in your DB)
DISTRICT_COLUMN = "district_name"
DISTRICT_FALLBACKS = ["district_name"]

REGION_COLUMN = "region_name"
REGION_FALLBACKS = ["region_name"]

# =========================
# FILE NAMING PORTABILITY
# =========================
# Prefix used in CSV files: <prefix>_<date>_<table_pattern>.csv
DATA_FILE_PREFIX = "mp"

# =========================
# TABLE PATTERN MAPPING
# =========================
# Internal table key -> CSV pattern suffix
TABLE_FILE_PATTERNS = {
    # Part 1
    "p1_1_1_2": "p1_1_p1_2",
    "p1_7": "p1_7",
    "p1_8": "p1_8",
    "p1_9": "p1_9",

    # Part 2
    "p2_2_1_1_2_1_5": "p2_2_1_1_2_1_5",
    "p2_1_6_p2_2_2_4": "p2_2_1_6_p2_2_2_2_4",
    "p2_2_5": "p2_2_5",
    "p2_2_6": "p2_2_6",

    # Part 3
    "p3": "p3",

    # Part 4
    "p4": "p4",
    "p4_4_2_15_others": "p4_4_2_15_others",

    # Part 5
    "p5_5_1_2_3": "p5_5_1_2_3",
    "p5b_5_6": "p5b_5_6",

    # Part 6
    "p6_1_6": "p6_6_1",

    # Part 7
    "p7_14": "p7_14",
    "p7": "p7",

    # Part 8
    "p8": "p8",

    # Part 9
    "p9": "p9",
    "p9_9_14_2_a": "p9_9_14_2_a",
    "p9_9_14_2_b": "p9_9_14_2_b",
}

# Source table used to build the ULB master list
ULB_MASTER_TABLE_KEY = "p1_1_1_2"
