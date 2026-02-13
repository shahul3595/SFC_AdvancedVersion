"""
Column Value Extractor - Handles column value extraction and numeric cleaning
"""

import pandas as pd
from typing import Optional, Tuple


class ColumnValueExtractor:
    """Handles extraction and cleaning of numeric values from DataFrame columns"""
    
    def __init__(self):
        pass
    
    def clean_numeric(self, value):
        """Convert messy numeric strings into proper floats safely"""
        if pd.isna(value):
            return None
        
        # Convert to string and strip spaces
        value = str(value).strip()
        
        # Remove commas (1,23,456 → 123456)
        value = value.replace(",", "")
        
        # Remove hidden non-breaking spaces
        value = value.replace("\u00A0", "")
        
        try:
            return float(value)
        except:
            return None
    
    def is_numeric_column(self, col_spec: str, data: pd.DataFrame) -> bool:
        """Check if a column contains numeric data"""
        if pd.isna(col_spec):
            return False
        
        col_spec = str(col_spec).strip()
        
        # Try as constant first
        try:
            float(col_spec)
            return True
        except:
            pass
        
        # Check if column exists
        if col_spec not in data.columns:
            return False
        
        # Check column data type
        col_data = data[col_spec]
        
        # If already numeric type, return True
        if pd.api.types.is_numeric_dtype(col_data):
            return True
        
        # Try to see if values can be converted to numeric
        non_null_values = col_data.dropna()
        if len(non_null_values) == 0:
            return False
        
        sample_value = non_null_values.iloc[0]
        try:
            float(sample_value)
            return True
        except (ValueError, TypeError):
            return False
    
    def get_column_value(self, col_spec: str, data: pd.DataFrame, support_sum: bool = True) -> Tuple[Optional[float], Optional[str]]:
        """Extract numeric value from column specification"""
        if pd.isna(col_spec):
            return None, "Column specification is missing"
        
        col_spec = str(col_spec).strip()
        
        # Try as constant first
        try:
            return float(col_spec), None
        except:
            pass
        
        # Handle comma-separated columns
        if ',' in col_spec:
            cols = [c.strip() for c in col_spec.split(',')]
            total = 0
            found_any = False
            missing_cols = []
            non_numeric_cols = []
            
            for col in cols:
                if col not in data.columns:
                    missing_cols.append(col)
                    continue
                
                if not self.is_numeric_column(col, data):
                    non_numeric_cols.append(col)
                    continue
                
                if support_sum:
                    cleaned_values = [self.clean_numeric(x) for x in data[col]]
                    cleaned_values = [v for v in cleaned_values if v is not None]
                    
                    if cleaned_values:
                        total += sum(cleaned_values)
                        found_any = True

                else:
                    val = pd.to_numeric(data[col].iloc[0], errors='coerce')
                    if pd.notna(val):
                        total += float(val)
                        found_any = True
            
            if non_numeric_cols:
                return None, f"Non-numeric columns: {', '.join(non_numeric_cols)} (contains text/categorical data)"
            if missing_cols:
                return None, f"Missing columns: {', '.join(missing_cols)}"
            if not found_any:
                return None, f"All columns have null values"
            return total, None
        
        # Single column
        if col_spec not in data.columns:
            return None, f"Column '{col_spec}' not found"
        
        if not self.is_numeric_column(col_spec, data):
            return None, f"Column '{col_spec}' contains non-numeric data (text/categorical)"
        
        if support_sum and len(data) > 1:
            col_sum = pd.to_numeric(data[col_spec], errors='coerce').sum()
            if pd.notna(col_sum):
                return float(col_sum), None
            return None, f"Column '{col_spec}' has only null values"
        else:
            raw_val = data[col_spec].iloc[0]
            val = self.clean_numeric(raw_val)

            if val is not None:
                return float(val), None
            return None, f"Column '{col_spec}' has non-numeric or null value"
