"""
Completeness Validator - Validates data completeness
"""

import pandas as pd
from typing import Optional, Dict, Any


class CompletenessValidator:
    """Validates that required data is present and non-zero"""
    
    def __init__(self):
        pass
    
    def validate(self, mp_id: str, rule: pd.Series, ulb_data: pd.DataFrame,
                 create_finding_func) -> Optional[Dict[str, Any]]:
        """
        Check completeness rule
        
        Args:
            mp_id: Municipality ID
            rule: Rule configuration
            ulb_data: ULB data DataFrame
            create_finding_func: Function to create findings
            
        Returns:
            Finding dict if incomplete, None otherwise
        """
        col_spec = rule['column_1']
        if pd.isna(col_spec):
            return None
        
        col_spec = str(col_spec).strip()
        cols = [c.strip() for c in col_spec.split(',')] if ',' in col_spec else [col_spec]
        
        missing_cols = []
        for col in cols:
            if col not in ulb_data.columns:
                missing_cols.append(col)
            else:
                col_values = ulb_data[col]
                if col_values.isna().all() or (col_values == 0).all():
                    missing_cols.append(col)
        
        if missing_cols:
            return create_finding_func(mp_id, rule, f"Missing/zero: {', '.join(missing_cols)}")
        return None
