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
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class PDFPublisher:
    def __init__(self, excel_path, output_folder):
        self.df = pd.read_excel(excel_path)
        self.output_folder = output_folder
        
        # --- 1. Define Colors FIRST ---
        self.TN_BLUE = colors.HexColor('#1e4c8c')      # Primary Brand Color
        self.ACCENT_RED = colors.HexColor('#c0392b')   # Error Highlight Color
        self.BG_LIGHT = colors.HexColor('#f9fbfc')     # Card Background
        self.BG_HEADER = colors.HexColor('#ecf0f1')    # Card Header Background
        self.BORDER_GRAY = colors.HexColor('#bdc3c7')
        
        # --- 2. Create Styles SECOND (now that colors exist) ---
        self.styles = self._create_styles()

    def _create_styles(self):
        styles = getSampleStyleSheet()
        
        # Report Headers
        styles.add(ParagraphStyle('ReportTitle', parent=styles['Heading1'], fontSize=24, textColor=self.TN_BLUE, alignment=TA_CENTER, spaceAfter=5, fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle('ReportSubTitle', parent=styles['Normal'], fontSize=10, textColor=colors.gray, alignment=TA_CENTER, spaceAfter=20))
        
        # Section Headers (Part 1, Part 2...)
        styles.add(ParagraphStyle('PartHeader', parent=styles['Heading2'], fontSize=14, textColor=colors.white, backColor=self.TN_BLUE, alignment=TA_CENTER, leading=24, spaceBefore=0, spaceAfter=0, fontName='Helvetica-Bold'))
        
        # Card Styles
        styles.add(ParagraphStyle('CardTitle', parent=styles['Normal'], fontSize=11, textColor=self.TN_BLUE, fontName='Helvetica-Bold', leading=14))
        styles.add(ParagraphStyle('FieldLabel', parent=styles['Normal'], fontSize=9, textColor=colors.gray, alignment=TA_RIGHT))
        styles.add(ParagraphStyle('FieldValue', parent=styles['Normal'], fontSize=10, textColor=colors.black, fontName='Helvetica-Bold', alignment=TA_LEFT))
        styles.add(ParagraphStyle('ReasonLabel', parent=styles['Normal'], fontSize=9, textColor=self.ACCENT_RED, fontName='Helvetica-Bold'))
        styles.add(ParagraphStyle('ReasonText', parent=styles['Normal'], fontSize=9, textColor=colors.black, fontName='Helvetica'))
        
        return styles

    def _format_number(self, val):
        if pd.isna(val): return "-"
        val_str = str(val).strip()
        try:
            float_val = float(val_str)
            if float_val.is_integer():
                return f"{int(float_val):,}"
            else:
                return f"{float_val:,.2f}"
        except:
            return val_str

    def _clean_reason(self, text, show_technical):
        if show_technical: return text
        cleaned = re.sub(r'\[.*?\]', '', str(text))
        cleaned = re.sub(r'(>=|<=|!=|==|>|<)\s*-?\d+(\.\d+)?', '', cleaned)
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
            # Safe access to metadata
            ulb_name = data.iloc[0]['Municipality'] if 'Municipality' in data.columns else "Unknown ULB"
            district = data.iloc[0]['District'] if 'District' in data.columns else "Unknown District"
            
            filename = f"{ulb_name}_{ulb_id}_Error_Report.pdf"
            # Sanitize filename
            filename = re.sub(r'[<>:"/\\|?*]', '', filename)
            
            self._create_pdf(os.path.join(pdf_folder, filename), ulb_name, district, ulb_id, data)
            count += 1
        logger.info(f"✅ Generated {count} PDF reports in: {pdf_folder}")

    def _create_pdf(self, filepath, ulb_name, district, ulb_id, data):
        doc = SimpleDocTemplate(filepath, pagesize=A4, rightMargin=1.0*cm, leftMargin=1.0*cm, topMargin=1.0*cm, bottomMargin=1.0*cm)
        story = []
        
        # 1. Header
        story.append(Paragraph("Data Quality Audit Report", self.styles['ReportTitle']))
        story.append(Paragraph(f"Generated on {datetime.now().strftime('%d-%b-%Y')}", self.styles['ReportSubTitle']))
        story.append(HRFlowable(width="100%", thickness=1, color=self.TN_BLUE, spaceAfter=15))
        
        # 2. Metadata Block (Using str() to fix float error)
        meta_data = [
            [Paragraph("<b>Municipality</b>", self.styles['FieldLabel']), Paragraph(str(ulb_name), self.styles['FieldValue'])],
            [Paragraph("<b>District</b>", self.styles['FieldLabel']), Paragraph(str(district), self.styles['FieldValue'])],
            [Paragraph("<b>ULB ID</b>", self.styles['FieldLabel']), Paragraph(str(ulb_id), self.styles['FieldValue'])],
        ]
        
        t_meta = Table(meta_data, colWidths=[4*cm, 12*cm], hAlign='LEFT')
        t_meta.setStyle(TableStyle([
            ('LINEBELOW', (0,0), (-1,-2), 0.5, colors.HexColor('#e0e0e0')),
            ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
            ('TOPPADDING', (0,0), (-1,-1), 6),
            ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 1*cm))
        
        # 3. Process Data
        data['Part_Sort'] = pd.to_numeric(data['Part'], errors='coerce').fillna(99)
        data = data.sort_values('Part_Sort')
        
        for part, part_data in data.groupby('Part'):
            # Part Header
            part_header = Table([[Paragraph(f"PART {part}", self.styles['PartHeader'])]], colWidths=[19*cm])
            part_header.setStyle(TableStyle([
                ('BACKGROUND', (0,0), (-1,-1), self.TN_BLUE),
                ('TOPPADDING', (0,0), (-1,-1), 8),
                ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ]))
            
            if len(part_data) > 0:
                first_row = part_data.iloc[0]
                first_card = self._create_finding_card(first_row)
                
                # Glue Header + First Card
                story.append(KeepTogether([part_header, Spacer(1, 0.2*cm)] + first_card))
                
                # Remaining Cards
                for i in range(1, len(part_data)):
                    story.extend(self._create_finding_card(part_data.iloc[i]))
            else:
                story.append(part_header)
            
            story.append(Spacer(1, 0.5*cm))

        doc.build(story)

    def _create_finding_card(self, row):
        """Creates the visually appealing Card"""
        flowables = []
        
        # --- A. Parse Payload ---
        payload = str(row['Raw Data Payload'])
        data_rows = []
        
        if '||' in payload or '::' in payload:
            parts = payload.split('||')
            for p in parts:
                if '::' in p:
                    lbl, val = p.split('::', 1)
                    fmt_val = self._format_number(val.strip())
                    data_rows.append([
                        Paragraph(lbl.strip(), self.styles['FieldLabel']),
                        Paragraph(fmt_val, self.styles['FieldValue'])
                    ])
                else:
                    data_rows.append([
                        Paragraph("Value", self.styles['FieldLabel']),
                        Paragraph(p.strip(), self.styles['FieldValue'])
                    ])
        else:
            data_rows.append([
                Paragraph("Input Value", self.styles['FieldLabel']),
                Paragraph(payload, self.styles['FieldValue'])
            ])

        # --- B. Prepare Text Content ---
        rule_desc = str(row['Description'])
        rule_id = str(row['Rule ID'])
        rule_text = f"<b>[{rule_id}]</b> {rule_desc}"
        
        show_tech = str(row.get('Show Technical Logic', 'FALSE')).upper() == 'TRUE'
        sys_reason = self._clean_reason(row['System Reason'], show_tech)
        
        if pd.notna(row['Auditor Comment']) and str(row['Auditor Comment']).strip():
            reason_txt = str(row['Auditor Comment'])
        else:
            reason_txt = sys_reason

        # --- C. Build The Card Table Structure ---
        # Structure:
        # Row 0: Header (Colspan 2)
        # Row 1..N: Data Rows
        # Row N+1: Reason (Colspan 2)
        
        card_content = []
        
        # 1. Header Row
        card_content.append([Paragraph(rule_text, self.styles['CardTitle']), ''])
        
        # 2. Data Rows
        card_content.extend(data_rows)
        
        # 3. Footer Row
        reason_block = [
            Paragraph("Diagnosis / Reason:", self.styles['ReasonLabel']),
            Paragraph(reason_txt, self.styles['ReasonText'])
        ]
        card_content.append([reason_block, '']) 
        
        # --- D. Styling ---
        num_data_rows = len(data_rows)
        total_rows = len(card_content)
        
        # Widths: Label Column, Value Column
        t_card = Table(card_content, colWidths=[7*cm, 12*cm])
        
        style_cmds = [
            # Global Background
            ('BACKGROUND', (0,0), (-1,-1), self.BG_LIGHT),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            
            # Left Red Accent Bar (Thick line on left border of first column)
            ('LINEBEFORE', (0,0), (0,-1), 4, self.ACCENT_RED),
            
            # Header Row
            ('SPAN', (0,0), (1,0)), # Merge across
            ('BACKGROUND', (0,0), (-1,0), self.BG_HEADER),
            ('TOPPADDING', (0,0), (-1,0), 8),
            ('BOTTOMPADDING', (0,0), (-1,0), 8),
            ('LEFTPADDING', (0,0), (-1,0), 12),
            
            # Data Rows
            ('LEFTPADDING', (0,1), (-1, num_data_rows), 12),
            ('RIGHTPADDING', (0,1), (-1, num_data_rows), 5),
            ('TOPPADDING', (0,1), (-1, num_data_rows), 4),
            ('BOTTOMPADDING', (0,1), (-1, num_data_rows), 4),
            # White separator lines between data rows
            ('LINEBELOW', (0,1), (-1, num_data_rows-1), 0.5, colors.white), 
            
            # Footer Row
            ('SPAN', (0, total_rows-1), (1, total_rows-1)), # Merge across
            ('TOPPADDING', (0, total_rows-1), (-1, total_rows-1), 8),
            ('BOTTOMPADDING', (0, total_rows-1), (-1, total_rows-1), 8),
            ('LEFTPADDING', (0, total_rows-1), (-1, total_rows-1), 12),
            ('LINEABOVE', (0, total_rows-1), (-1, total_rows-1), 1, colors.white), # Separator
        ]
        
        t_card.setStyle(TableStyle(style_cmds))
        
        flowables.append(t_card)
        flowables.append(Spacer(1, 0.4*cm))
        
        return [KeepTogether(flowables)]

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