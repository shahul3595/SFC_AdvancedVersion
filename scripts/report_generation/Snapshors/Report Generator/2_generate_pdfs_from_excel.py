import pandas as pd
import os
import glob
import logging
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

    def _create_styles(self):
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=22, textColor=colors.HexColor('#1e4c8c'), alignment=1, spaceAfter=20, fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle('PartHeader', parent=styles['Heading2'], fontSize=14, textColor=colors.white, backColor=colors.HexColor('#1e4c8c'), spaceBefore=15, spaceAfter=10, leftIndent=5, leading=20, fontName='Helvetica-Bold'))
        
        # Styles for the Big Table
        styles.add(ParagraphStyle('FieldLabel', parent=styles['Normal'], fontSize=10, textColor=colors.HexColor('#666666')))
        styles.add(ParagraphStyle('FieldValue', parent=styles['Normal'], fontSize=13, textColor=colors.HexColor('#333333'), fontName='Helvetica-Bold', leading=16))
        
        # Style for the Footnote
        styles.add(ParagraphStyle('FootnoteDetail', parent=styles['Normal'], fontSize=9, textColor=colors.HexColor('#666666'), fontName='Helvetica-Oblique'))
        return styles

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
            filepath = os.path.join(pdf_folder, filename)
            
            self._create_pdf(filepath, ulb_name, district, ulb_id, data)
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
            story.append(Paragraph(f"PART {part}", self.styles['PartHeader']))
            
            for _, row in part_data.iterrows():
                # -----------------------------------------------------
                # 1. Parse "Raw Data Payload" (e.g. "Pop::50 || Area::10")
                # -----------------------------------------------------
                payload = str(row['Raw Data Payload'])
                data_items = []
                
                if '||' in payload or '::' in payload:
                    # Split by || then by ::
                    parts = payload.split('||')
                    for p in parts:
                        if '::' in p:
                            lbl, val = p.split('::', 1)
                            data_items.append((lbl.strip(), val.strip()))
                        else:
                            data_items.append(("Value", p.strip()))
                else:
                    # Fallback if format is weird
                    data_items.append(("Value Entered", payload))

                # -----------------------------------------------------
                # 2. Construct the PROMINENT Data Table
                # -----------------------------------------------------
                table_rows = []
                for label, value in data_items:
                    table_rows.append([Paragraph(label, self.styles['FieldLabel'])])
                    table_rows.append([Paragraph(value, self.styles['FieldValue'])])
                    table_rows.append([Spacer(1, 0.15*cm)]) # Spacing between fields

                t_data = Table(table_rows, colWidths=[17*cm])
                t_data.setStyle(TableStyle([
                    ('BACKGROUND', (0,0), (-1,-1), self.BG_LIGHT),
                    ('LEFTPADDING', (0,0), (-1,-1), 12),
                    ('RIGHTPADDING', (0,0), (-1,-1), 12),
                    ('TOPPADDING', (0,0), (-1,-1), 2),
                    ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                ]))
                
                # -----------------------------------------------------
                # 3. Construct the FOOTNOTE (Reason)
                # -----------------------------------------------------
                reason = row['System Logic']
                if pd.notna(row['Auditor Comment']) and str(row['Auditor Comment']).strip():
                    reason = str(row['Auditor Comment'])
                
                footnote_text = f"<b>Suspected Error:</b> [{row['Rule ID']}] {row['Metric Description']} <br/> <b>Why:</b> {reason}"
                t_foot = Table([[Paragraph(footnote_text, self.styles['FootnoteDetail'])]], colWidths=[17*cm])
                t_foot.setStyle(TableStyle([
                    ('LEFTPADDING', (0,0), (-1,-1), 12), 
                    ('LINEABOVE', (0,0), (-1,0), 0.5, colors.HexColor('#e0e0e0')),
                    ('TOPPADDING', (0,0), (-1,-1), 6)
                ]))
                
                # Group them together so they don't break across pages
                story.append(KeepTogether([t_data, t_foot, Spacer(1, 0.6*cm)]))
        
        doc.build(story)

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    OUTPUT_DIR = os.path.join(BASE_DIR, 'Rule_Validation_Excels')
    
    list_of_files = glob.glob(os.path.join(OUTPUT_DIR, 'Draft_Audit_Findings_*.xlsx'))
    if not list_of_files:
        print("No Draft Excel found!")
    else:
        latest_file = max(list_of_files, key=os.path.getctime)
        print(f"Processing: {latest_file}")
        publisher = PDFPublisher(latest_file, OUTPUT_DIR)
        publisher.generate()