import re
import pandas as pd
from .data_handler import DataHandler

class ContentParser:
    def __init__(self, data_handler: DataHandler):
        self.dh = data_handler

    def build_finding_components(self, finding: dict) -> dict:
        """Parses the finding dictionary and regex-extracts values."""
        check_label = str(finding.get('description', '')).strip()
        detail = str(finding.get('detail', '')).strip()
        check_type = str(finding.get('check_type', '')).lower().strip()
        
        finding_text = "This check did not meet the expected condition."
        why_text = "This value is outside the acceptable range defined for this data item."
        
        captured_values = [] 
        metric_data = None

        primary_col_code = finding.get('column_1')
        ref_col_code = finding.get('column_2')
        
        def get_labels(col_entry):
            if pd.isna(col_entry) or str(col_entry).strip() == '':
                return []
            return [self.dh.get_field_label(c.strip()) for c in str(col_entry).split(',') if c.strip()]

        primary_labels = get_labels(primary_col_code)
        ref_labels = get_labels(ref_col_code)
        
        primary_label = primary_labels[0] if primary_labels else "Primary Field"
        ref_label = ref_labels[0] if ref_labels else "Reference Field"

        # --- LOGIC PARSING ---
        if detail.startswith('Unable to evaluate:'):
            reason = detail.replace('Unable to evaluate:', '').strip()
            finding_text = f"The check could not be evaluated because {reason}."
            why_text = "This check could not be evaluated due to missing or invalid data."
            
        elif check_type in {'outlier_iqr', 'outlier_zscore'}:
            match = re.search(r'Value\s+(?P<value>-?\d+(\.\d+)?)\s+is\s+(?P<position>below lower bound|above upper bound)\s+(?P<bound>-?\d+(\.\d+)?)', detail)
            if match:
                val = self.dh.format_number(match.group('value'))
                bound = self.dh.format_number(match.group('bound'))
                pos = match.group('position')
                finding_text = f"Value is {val}, which is {pos} (Limit: {bound})."
                why_text = "Statistically unusual compared with similar municipalities."
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {'rule': check_label, 'result': val, 'expected': f"{'< ' if 'below' in pos else '> '} {bound}"}
            else:
                finding_text = "Value appears statistically unusual."

        elif detail.startswith('Cross-table mismatch:'):
            match = re.search(r"primary column '.*?'\s*=\s*(?P<primary>-?\d+(\.\d+)?),\s*reference column '.*?'\s*=\s*(?P<reference>-?\d+(\.\d+)?)", detail)
            if match:
                p_val = self.dh.format_number(match.group('primary'))
                r_val = self.dh.format_number(match.group('reference'))
                finding_text = f"Primary value ({p_val}) does not match Reference value ({r_val})."
                captured_values.append({'label': primary_label, 'value': p_val})
                captured_values.append({'label': ref_label, 'value': r_val})
                metric_data = {'rule': 'Equality Check', 'result': f"{p_val} != {r_val}", 'expected': "Values should match"}

        elif detail.startswith('Consistency:'):
            comp = detail.replace('Consistency:', '').strip()
            match = re.search(r'(?P<value>-?\d+(\.\d+)?)\s*(?P<op>!=|==|>=|<=|>|<)\s*(?P<other>-?\d+(\.\d+)?)', comp)
            if match:
                val = self.dh.format_number(match.group('value'))
                other = self.dh.format_number(match.group('other'))
                op = match.group('op')
                captured_values.append({'label': primary_label, 'value': val})
                if ref_label and ref_label != 'Calculated Field':
                    captured_values.append({'label': ref_label, 'value': other})
                metric_data = {'rule': check_label, 'result': val, 'expected': f"{op} {other}"}
                finding_text = f"Value {val} violates condition: {op} {other}"

        else:
            # Fallback regex parsing (Range, Comparison)
            range_match = re.search(r'(?P<value>-?\d+(\.\d+)?)\s+not in range\s+\[(?P<lower>-?\d+(\.\d+)?),\s*(?P<upper>-?\d+(\.\d+)?)\]', detail)
            comp_match = re.search(r'(?P<value>-?\d+(\.\d+)?)\s+not\s+(?P<op>!=|==|>=|<=|>|<)\s+(?P<threshold>-?\d+(\.\d+)?)', detail)
            
            if range_match:
                val = self.dh.format_number(range_match.group('value'))
                lower = self.dh.format_number(range_match.group('lower'))
                upper = self.dh.format_number(range_match.group('upper'))
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {'rule': check_label, 'result': val, 'expected': f"{lower} to {upper}"}
                finding_text = f"Value {val} is outside expected range."
            elif comp_match:
                val = self.dh.format_number(comp_match.group('value'))
                thresh = self.dh.format_number(comp_match.group('threshold'))
                op = comp_match.group('op')
                captured_values.append({'label': primary_label, 'value': val})
                metric_data = {'rule': check_label, 'result': val, 'expected': f"{op} {thresh}"}
                finding_text = f"Value {val} failed condition {op} {thresh}"
            else:
                finding_text = detail
                captured_values.append({'label': primary_label, 'value': 'See Details'})

        fields_lines = []
        if primary_labels: fields_lines.append(f"Primary Field: {', '.join(primary_labels)}")
        if ref_labels: fields_lines.append(f"Reference Field: {', '.join(ref_labels)}")
        if primary_col_code:
            first_col = str(primary_col_code).split(',')[0].strip()
            section = self.dh.column_map.get(first_col, {}).get('section', '')
            if section: fields_lines.append(f"Section: {section}")

        return {
            'check_label': check_label,
            'finding_text': finding_text,
            'why_text': why_text,
            'captured_values': captured_values,
            'metric_data': metric_data,
            'part_no': finding.get('part_no', 'General'),
            'rule_id': finding.get('rule_id', ''),
            'severity': finding.get('severity', 'Medium'),
            'fields_lines': fields_lines
        }