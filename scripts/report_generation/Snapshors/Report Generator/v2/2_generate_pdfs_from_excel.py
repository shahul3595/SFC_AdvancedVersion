import pandas as pd
import os
import glob
import logging
import re
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph, KeepTogether, HRFlowable

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class PDFPublisher:
    def __init__(self, excel_path, output_folder):
        self.df = pd.read_excel(excel_path)
        self.output_folder = output_folder
        self.styles = self._create_styles()
        self.TN_BLUE = colors.HexColor('#1e4c8c')
        self.BG_LIGHT = colors.HexColor('#f8f9fa')
        self.BORDER_GRAY = colors.HexColor('#d1d1d1')

    def _create_styles(self):
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=22, textColor=colors.HexColor('#1e4c8c'), alignment=1, spaceAfter=20, fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle('PartHeader', parent=styles['Heading2'], fontSize=14, textColor=colors.white, backColor=colors.HexColor('#1e4c8c'), spaceBefore=15, spaceAfter=10, leftIndent=5, leading=20, fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle('FieldLabel', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#666666')))
        styles.add(ParagraphStyle('FieldValue', parent=styles['Normal'], fontSize=13, textColor=colors.HexColor('#333333'), fontName='Helvetica-Bold', leading=16))
        styles.add(ParagraphStyle('FootnoteDetail', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#666666'), fontName='Helvetica-Oblique'))
        return styles

    def _format_number(self, val):
        """Formats numbers with commas and removes trailing zeros"""
        if pd.isna(val): return "-"
        val_str = str(val).strip()
        
        # Try converting to float
        try:
            float_val = float(val_str)
            
            # If it's effectively an integer (e.g. 796895.0), treat as int
            if float_val.is_integer():
                return f"{int(float_val):,}" # Standard comma formatting
            else:
                return f"{float_val:,.2f}" # Keep 2 decimals
        except:
            return val_str # Return original string if not a number

    def _clean_reason(self, text, show_technical):
        """Removes threshold logic if show_technical is FALSE"""
        if show_technical: return text
        
        # Remove patterns like [300.0, 35000.0] or >= 10.0
        cleaned = re.sub(r'\[.*?\]', '', str(text)) # Remove brackets
        cleaned = re.sub(r'(>=|<=|!=|==|>|<)\s*-?\d+(\.\d+)?', '', cleaned) # Remove operators
        cleaned = cleaned.replace("not in range", "is outside expected range")
        cleaned = cleaned.replace("failed condition", "is unusual")
        return cleaned.strip()

    def generate(self):
        df_clean = self.df[self.df['Include in PDF'] == True].copy()
        ulb_groups = df_clean.groupby('ULB ID')
        
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        pdf_folder = os.path.join(self.output_folder, f"Final_PDF_Reports_{timestamp}")
        os.makedirs(pdf_folder, exist_ok=True)
        
        count = 0
        for ulb_id, data in ulb_groups:
            ulb_name = data.iloc[0]['Municipality']
            district = data.iloc[0]['District']
            filename = f"{ulb_name}_{ulb_id}_Error_Report.pdf"
            self._create_pdf(os.path.join(pdf_folder, filename), ulb_name, district, ulb_id, data)
            count += 1
        logger.info(f"✅ Generated {count} PDF reports in: {pdf_folder}")

    def _create_pdf(self, filepath, ulb_name, district, ulb_id, data):
        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=1.5*cm, leftMargin=1.5*cm, topMargin=1.5*cm, bottomMargin=1.5*cm)
        story = []
        
        story.append(Paragraph("Data Entry Error Report", self.styles['ReportTitle']))
        
        meta_data = [
            ["Municipality:", ulb_name],
            ["District:", district],
            ["ULB ID:", str(ulb_id)],
            ["Date:", datetime.now().strftime('%d-%b-%Y')]
        ]
        t_meta = Table(meta_data, colWidths=[3.5*cm, 10*cm], hAlign='LEFT')
        t_meta.setStyle(TableStyle([('FONT', (0,0), (0,-1), 'Helvetica-Bold', 10),('TEXTCOLOR', (0,0), (0,-1), self.TN_BLUE)]))
        story.append(t_meta)
        story.append(Spacer(1, 1*cm))
        
        data['Part_Sort'] = pd.to_numeric(data['Part'], errors='coerce').fillna(99)
        data = data.sort_values('Part_Sort')
        
        for part, part_data in data.groupby('Part'):
            # -------------------------------------------------------------
            # LOGIC: Create the Part Header
            # -------------------------------------------------------------
            part_header = Paragraph(f"PART {part}", self.styles['PartHeader'])
            
            # We must verify if there are items to attach to this header
            if len(part_data) > 0:
                first_row = part_data.iloc[0]
                first_finding_flowables = self._create_finding_block(first_row)
                
                # BONDING: Glue Header + First Finding together so Header is never orphan
                header_block = [part_header] + first_finding_flowables
                story.append(KeepTogether(header_block))
                
                # Process remaining rows normally
                for i in range(1, len(part_data)):
                    story.extend(self._create_finding_block(part_data.iloc[i]))
            else:
                story.append(part_header)

        doc.build(story)

    def _create_finding_block(self, row):
        """Creates the visual block for a single error finding"""
        flowables = []
        
        # 1. Parse Payload
        payload = str(row['Raw Data Payload'])
        data_items = []
        if '||' in payload or '::' in payload:
            parts = payload.split('||')
            for p in parts:
                if '::' in p:
                    lbl, val = p.split('::', 1)
                    # APPLY FORMATTING HERE
                    fmt_val = self._format_number(val.strip())
                    data_items.append((lbl.strip(), fmt_val))
                else:
                    data_items.append(("Value", p.strip()))
        else:
            data_items.append(("Value Entered", payload))

        # 2. Build Data Table (Card Style)
        table_rows = []
        for label, value in data_items:
            table_rows.append([Paragraph(label, self.styles['FieldLabel'])])
            table_rows.append([Paragraph(value, self.styles['FieldValue'])])
            table_rows.append([Spacer(1, 0.15*cm)])

        t_data = Table(table_rows, colWidths=[17*cm])
        t_data.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), self.BG_LIGHT),
            ('BOX', (0,0), (-1,-1), 0.5, self.BORDER_GRAY), # Add border around box
            ('LEFTPADDING', (0,0), (-1,-1), 12),
            ('RIGHTPADDING', (0,0), (-1,-1), 12),
            ('TOPPADDING', (0,0), (-1,-1), 4),
            ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ]))
        
        # 3. Build Footnote
        # Check if user wants technical logic hidden
        show_tech = str(row.get('Show Technical Logic', 'FALSE')).upper() == 'TRUE'
        
        sys_reason = self._clean_reason(row['System Reason'], show_tech)
        reason = sys_reason
        
        # Auditor Comment overrides everything
        if pd.notna(row['Auditor Comment']) and str(row['Auditor Comment']).strip():
            reason = str(row['Auditor Comment'])
        
        footnote_text = f"<b>Suspected Error:</b> [{row['Rule ID']}] {row['Description']} <br/> <b>Reason:</b> {reason}"
        t_foot = Table([[Paragraph(footnote_text, self.styles['FootnoteDetail'])]], colWidths=[17*cm])
        t_foot.setStyle(TableStyle([
            ('LEFTPADDING', (0,0), (-1,-1), 12), 
            ('TOPPADDING', (0,0), (-1,-1), 2)
        ]))
        
        # Combine into one atomic block
        flowables.append(KeepTogether([t_data, t_foot, Spacer(1, 0.6*cm)]))
        return flowables

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    OUTPUT_DIR = os.path.join(BASE_DIR, 'Rule_Validation_Excels')
    
    list_of_files = glob.glob(os.path.join(OUTPUT_DIR, 'Draft_Audit_Findings_*.xlsx'))
    if list_of_files:
        latest_file = max(list_of_files, key=os.path.getctime)
        print(f"Processing: {latest_file}")
        publisher = PDFPublisher(latest_file, OUTPUT_DIR)
        publisher.generate()
    else:
        print("No Draft Excel found!")