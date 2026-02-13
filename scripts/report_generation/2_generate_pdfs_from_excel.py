import pandas as pd
import os
import glob
import logging
import re
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm, inch
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph, KeepTogether, PageBreak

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
        
        # --- Cover Page Styles ---
        styles.add(ParagraphStyle(
            'CoverTitle', parent=styles['Heading1'], 
            fontSize=26, textColor=colors.HexColor('#1e4c8c'), 
            alignment=1, spaceAfter=20, fontName='Helvetica-Bold', leading=30
        ))
        
        styles.add(ParagraphStyle(
            'CoverBody', parent=styles['Normal'],
            fontSize=12, textColor=colors.HexColor('#333333'),
            alignment=1, spaceBefore=20, spaceAfter=20, leading=18,
            fontName='Helvetica'
        ))
        
        styles.add(ParagraphStyle(
            'CoverLabel', parent=styles['Normal'], 
            fontSize=11, textColor=colors.HexColor('#666666'), 
            alignment=1, spaceAfter=4
        ))
        
        styles.add(ParagraphStyle(
            'CoverValue', parent=styles['Normal'], 
            fontSize=14, textColor=colors.HexColor('#333333'), 
            alignment=1, spaceAfter=15, fontName='Helvetica-Bold'
        ))

        # --- Content Styles ---
        styles.add(ParagraphStyle(
            'PartHeader', parent=styles['Heading2'], 
            fontSize=16, textColor=colors.white, backColor=colors.HexColor('#1e4c8c'), 
            spaceBefore=0, spaceAfter=15, leftIndent=10, leading=24, 
            fontName='Helvetica-Bold', borderPadding=10
        ))
        
        styles.add(ParagraphStyle(
            'SectionLabel', parent=styles['Normal'], 
            fontSize=9, textColor=colors.HexColor('#888888'), textTransform='uppercase'
            
        ))
        
        styles.add(ParagraphStyle(
            'FieldLabel', parent=styles['Normal'], 
            fontSize=11, textColor=colors.HexColor('#555555'), leading=14
        ))
        
        styles.add(ParagraphStyle(
            'FieldValue', parent=styles['Normal'], 
            fontSize=13, textColor=colors.HexColor('#333333'), 
            fontName='Helvetica-Bold', leading=16
        ))
        
        styles.add(ParagraphStyle(
            'LocationText', parent=styles['Normal'], 
            fontSize=8, textColor=colors.HexColor('#1e4c8c'), 
            alignment=2, fontName='Helvetica-Oblique'
        )) 
        
        # Modified to handle error description
        styles.add(ParagraphStyle(
            'SuspectedError', parent=styles['Normal'], 
            fontSize=8, textColor=colors.black, # Reddish color for error
            fontName='Helvetica-BoldOblique', leading=11
        ))
        return styles

    def _format_indian_number(self, val):
        """Formats numbers in Indian system (Lakhs/Crores)"""
        if pd.isna(val) or str(val).strip() == 'nan': return "-"
        
        val_str = str(val).strip()
        try:
            float_val = float(val_str)
            
            # Separate decimal part
            if float_val.is_integer():
                main_val = str(int(float_val))
                decimal_part = ""
            else:
                main_val = str(int(float_val))
                # Handle edge case where float might be 0.05
                decimal_part = f"{float_val:.2f}".split('.')[1]
                decimal_part = f".{decimal_part}"

            # Indian Comma Logic
            if len(main_val) > 3:
                last_three = main_val[-3:]
                remaining = main_val[:-3]
                # Regex to group by 2
                import re
                formatted_remaining = ",".join(re.findall(r'\d{1,2}(?=(?:\d{2})*$)', remaining))
                final_str = f"{formatted_remaining},{last_three}"
            else:
                final_str = main_val
            
            return final_str + decimal_part
            
        except:
            return val_str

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
        
        # =========================================================
        # 1. COVER PAGE
        # =========================================================
        
        story.append(Spacer(1, 1.5*inch))
        
        story.append(Paragraph("DATA ENTRY ERROR REPORT", self.styles['CoverTitle']))
        story.append(Spacer(1, 0.2*inch))
        
        # --- Metadata Block ---
        story.append(Paragraph("MUNICIPALITY", self.styles['CoverLabel']))
        story.append(Paragraph(str(ulb_name), self.styles['CoverValue']))
        
        story.append(Paragraph("DISTRICT", self.styles['CoverLabel']))
        story.append(Paragraph(str(district), self.styles['CoverValue']))
        
        story.append(Paragraph("ULB ID", self.styles['CoverLabel']))
        story.append(Paragraph(str(ulb_id), self.styles['CoverValue']))
        
        story.append(Paragraph("REPORT DATE", self.styles['CoverLabel']))
        story.append(Paragraph(datetime.now().strftime('%d-%b-%Y'), self.styles['CoverValue']))
        
        story.append(Spacer(1, 0.5*inch))
        
        # --- Required Instruction Text ---
        instruction_text = (
            "The following datapoints are <b>found to be inconsistent</b>, "
            "based on the data validation checks. Requesting you to <b>recheck</b> all "
            "those datapoints and <b>rectify</b> the same through the online "
            "questionnaire portal - <b>latest by 16th Feb 2026</b>."
        )
        story.append(Paragraph(instruction_text, self.styles['CoverBody']))
        
        story.append(PageBreak())
        
        # =========================================================
        # 2. DATA CONTENT
        # =========================================================
        
        data['Part_Sort'] = pd.to_numeric(data['Part'], errors='coerce').fillna(99)
        data = data.sort_values('Part_Sort')
        
        for part, part_data in data.groupby('Part'):
            
            # New Page for every Part
            story.append(Paragraph(f"PART {part}", self.styles['PartHeader']))
            story.append(Spacer(1, 0.2*cm))
            
            for _, row in part_data.iterrows():
                story.extend(self._create_finding_block(row))
            
            story.append(PageBreak())

        doc.build(story)

    def _create_finding_block(self, row):
        flowables = []
        payload = str(row['Raw Data Payload'])
        
        # Parse payload
        data_items = []
        if '||' in payload:
            parts = payload.split('||')
            for p in parts:
                components = p.split('::')
                if len(components) >= 4:
                    lbl, val, loc, sec = components[0], components[1], components[2], components[3]
                    data_items.append({'lbl': lbl, 'val': val, 'loc': loc, 'sec': sec})
                elif len(components) == 2:
                    lbl, val = components
                    data_items.append({'lbl': lbl, 'val': val, 'loc': '', 'sec': ''})
                else:
                    data_items.append({'lbl': 'Value', 'val': p, 'loc': '', 'sec': ''})
        else:
            components = payload.split('::')
            if len(components) >= 4:
                lbl, val, loc, sec = components[0], components[1], components[2], components[3]
                data_items.append({'lbl': lbl, 'val': val, 'loc': loc, 'sec': sec})
            else:
                data_items.append({'lbl': 'Value Entered', 'val': payload, 'loc': '', 'sec': ''})

        # Build Table
        table_rows = []
        for item in data_items:
            # Use Indian Format
            fmt_val = self._format_indian_number(item['val'])
            
            if item['sec'] and item['sec'].lower() != 'nan':
                table_rows.append([Paragraph(item['sec'], self.styles['SectionLabel'])])
            
            table_rows.append([Paragraph(item['lbl'], self.styles['FieldLabel'])])
            table_rows.append([Paragraph(fmt_val, self.styles['FieldValue'])])
            
            if item['loc'] and item['loc'].lower() != 'nan':
                loc_text = f"📍 {item['loc']}"
                table_rows.append([Paragraph(loc_text, self.styles['LocationText'])])
            
            table_rows.append([Spacer(1, 0.2*cm)])

        t_data = Table(table_rows, colWidths=[17*cm])
        t_data.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,-1), self.BG_LIGHT),
            ('BOX', (0,0), (-1,-1), 0.5, self.BORDER_GRAY),
            ('LEFTPADDING', (0,0), (-1,-1), 12),
            ('RIGHTPADDING', (0,0), (-1,-1), 12),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        
        # --- MODIFIED: Footnote (Removed Reason, Kept Suspect Error) ---
        footnote_text = f"<b>Suspected Error:</b> [{row['Rule ID']}] {row['Description']}"
        
        t_foot = Table([[Paragraph(footnote_text, self.styles['SuspectedError'])]], colWidths=[17*cm])
        t_foot.setStyle(TableStyle([('LEFTPADDING', (0,0), (-1,-1), 12), ('TOPPADDING', (0,0), (-1,-1), 2)]))
        
        # Keep together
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