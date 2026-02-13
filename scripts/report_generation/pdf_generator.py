import logging
from datetime import datetime
from typing import List, Dict, Any
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, 
    Spacer, 
    Table, 
    TableStyle, 
    Paragraph, 
    KeepTogether,
    HRFlowable
)

# Local imports (assuming relative import within the package)
from .config import ReportConfig
from .data_utils import DataIntelligence

class PDFGenerator:
    """
    Generates PDF reports (Standard & Field Trace) using ReportLab.
    """
    
    def __init__(self, output_folder, config: ReportConfig, data_intel: DataIntelligence):
        self.output_folder = output_folder
        self.config = config
        self.data_intel = data_intel
        self.logger = logging.getLogger(__name__)

    def generate_ulb_report(self, mp_id, ulb_info, findings, data_loader=None):
        """Generate Standard PDF report - FLATTENED VERSION (No Card Wrapper)"""
        ulb_name = str(ulb_info.get('municipality_name') or ulb_info.get('ulb_name') or 'ULB')
        filename = f"Audit_Report_{ulb_name.replace(' ', '_')}_ID{mp_id}.pdf"
        filepath = self.output_folder / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1.5*cm,
            leftMargin=1.5*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        styles = self.config.create_styles()
        story = []
        
        # 1. HEADER
        story.append(Paragraph("Tamil Nadu State Finance Commission", styles['ReportTitle']))
        story.append(Paragraph("ULB Questionnaire – Data Re-Verification Report", styles['ReportSubtitle']))
        story.append(Spacer(1, 0.3*cm))
        
        # 2. METADATA TABLE
        meta_data_content = [
            ["Municipality Name", ulb_info.get('municipality_name', 'N/A')],
            ["District Name", ulb_info.get('district_name', 'N/A')],
            ["ULB ID", str(mp_id)],
            ["Report Date", datetime.now().strftime('%d-%b-%Y')]
        ]
        
        t_meta = Table(meta_data_content, colWidths=[4.5*cm, None])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e9ecef')),
            ('BACKGROUND', (1, 0), (1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
            ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#495057')),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 0.4*cm))
        
        # 3. INTRO BOX
        intro_text = (
            "<b>Audit Summary:</b> This report highlights questionnaire values that appear "
            "inconsistent or unusual. Please verify the data entered in the original form. "
            "Below each issue, the system explains why the value was flagged based on "
            "standard municipal norms."
        )
        t_intro = Table([[Paragraph(intro_text, styles['IntroBox'])]], colWidths=[None])
        t_intro.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e3f2fd')),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LINEABOVE', (0, 0), (-1, 0), 3, self.config.TN_BLUE),
        ]))
        story.append(t_intro)
        story.append(Spacer(1, 0.5*cm))
        
        # 4. FINDINGS LOOP
        if not findings:
            story.append(Paragraph("No inconsistencies found. Data verification passed.", styles['Normal']))
        else:
            # Sort findings by part
            findings_by_part = {}
            for f in findings:
                part = str(f.get('part_no', '99'))
                if part not in findings_by_part: findings_by_part[part] = []
                findings_by_part[part].append(f)
            
            part_map = {
                '1': 'PART I – DEMOGRAPHICS AND GEOGRAPHY',
                '2': 'PART II – HUMAN RESOURCES',
                '3': 'PART III – ACCOUNTS',
                '4': 'PART IV – TAXATION AND DCB',
                '5': 'PART V – LIABILITIES',
                '6': 'PART VI – CAPITAL WORKS',
                '7': 'PART VII – ASSETS',
                '8': 'PART VIII – SERVICE LEVELS',
                '9': 'PART IX – FUTURE NEEDS'
            }
            
            def get_part_sort(k):
                try: return int(k.split(',')[0]) 
                except: return 99

            for part_key in sorted(findings_by_part.keys(), key=get_part_sort):
                # A. Part Header
                part_name = part_map.get(part_key, f"PART {part_key} – GENERAL")
                header_table = Table([[Paragraph(part_name, styles['PartHeader'])]], colWidths=[None])
                header_table.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), self.config.TN_BLUE),
                    ('LEFTPADDING', (0, 0), (-1, -1), 10),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                    ('TOPPADDING', (0, 0), (-1, -1), 8),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                ]))
                story.append(KeepTogether([header_table, Spacer(1, 0.3*cm)]))

                # B. Findings Cards (Flattened to prevent KeepTogether crashes)
                for f in findings_by_part[part_key]:
                    processed = self.data_intel.build_finding_components(f)
                    
                    # --- OVERRIDE WITH RAW DATA IF AVAILABLE ---
                    if data_loader:
                        raw_fields = self.data_intel.get_raw_field_values(mp_id, f, data_loader)
                        if raw_fields:
                            processed['captured_values'] = raw_fields

                    # --- B.1 Finding Header ---
                    rule_title = f"{processed['rule_id']} – {processed['check_label']}"
                    title_para = Paragraph(rule_title, styles['FindingTitle'])
                    
                    severity = processed['severity'].upper()
                    sev_color = self.config.SEVERITY_COLORS.get(severity, colors.grey)
                    sev_text_color = self.config.SEVERITY_TEXT_COLORS.get(severity, colors.black)
                    
                    sev_badge_style = ParagraphStyle(
                        'SeverityBadge', parent=styles['Normal'],
                        fontSize=9, textColor=sev_text_color,
                        fontName='Helvetica-Bold', alignment=TA_CENTER
                    )
                    
                    badge_width = max(2*cm, len(severity) * 0.18*cm)
                    header_data = [[title_para, Paragraph(severity, sev_badge_style)]]
                    t_header = Table(header_data, colWidths=[None, badge_width])
                    t_header.setStyle(TableStyle([
                        ('BACKGROUND', (0, 0), (-1, -1), self.config.LIGHT_GRAY),
                        ('BACKGROUND', (1, 0), (1, 0), sev_color),
                        ('LINEBELOW', (0, 0), (-1, -1), 1, self.config.BORDER_GRAY),
                        ('LEFTPADDING', (0, 0), (0, 0), 8),
                        ('RIGHTPADDING', (1, 0), (1, 0), 8),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                    ]))
                    story.append(t_header)
                    story.append(Spacer(1, 0.2*cm))
                    
                    # --- B.2 Data Table ---
                    if processed['captured_values']:
                        table_data = [["Field Name", "Value Entered"]]
                        for item in processed['captured_values']:
                            table_data.append([item['label'], str(item['value'])])
                            
                        t_data = Table(table_data, colWidths=[9*cm, 6*cm])
                        t_data.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f3f5')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#495057')),
                            ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                            ('FONT', (0, 1), (-1, -1), 'Courier', 9),
                            ('TEXTCOLOR', (0, 1), (-1, -1), colors.HexColor('#212529')),
                            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor('#dee2e6')),
                            ('LINEBELOW', (0, 1), (-1, -1), 0.5, colors.HexColor('#eeeeee')),
                            ('LEFTPADDING', (0, 0), (-1, -1), 6),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('ALIGN', (0, 0), (0, -1), 'LEFT'),
                            ('ALIGN', (1, 0), (1, -1), 'LEFT'),
                        ]))
                        story.append(t_data)
                        story.append(Spacer(1, 0.25*cm))
                    
                    # --- B.3 Metric Table ---
                    if processed['metric_data']:
                        m = processed['metric_data']
                        t_metric_data = [
                            ["Calculated Metric / Rule", "Result", "Expected"],
                            [m['rule'], str(m['result']), str(m['expected'])]
                        ]
                        t_metric = Table(t_metric_data, colWidths=[7*cm, 4*cm, 4*cm])
                        t_metric.setStyle(TableStyle([
                            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f3f5')),
                            ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#495057')),
                            ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                            ('FONT', (0, 1), (-1, 1), 'Courier', 9),
                            ('TEXTCOLOR', (0, 1), (-1, 1), colors.HexColor('#212529')),
                            ('LINEBELOW', (0, 0), (-1, 0), 1.5, colors.HexColor('#dee2e6')),
                            ('LEFTPADDING', (0, 0), (-1, -1), 6),
                            ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                            ('TOPPADDING', (0, 0), (-1, -1), 6),
                            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
                        ]))
                        story.append(t_metric)
                        story.append(Spacer(1, 0.25*cm))
                    
                    # --- B.4 Note Text ---
                    full_note = f"{processed['finding_text']} {processed['why_text']}"
                    story.append(Paragraph(full_note, styles['NoteText']))
                    
                    # --- B.5 Separator (Replaces Card Wrapper) ---
                    # --- Wrap finding content inside bordered card ---
                    card_content = []

                    card_content.append(t_header)
                    card_content.append(Spacer(1, 0.2*cm))

                    if processed['captured_values']:
                        card_content.append(t_data)
                        card_content.append(Spacer(1, 0.25*cm))

                    if processed['metric_data']:
                        card_content.append(t_metric)
                        card_content.append(Spacer(1, 0.25*cm))

                    card_content.append(Paragraph(full_note, styles['NoteText']))
                    card_content.append(Spacer(1, 0.2*cm))

                    card_table = Table([[card_content]], colWidths=[None])
                    card_table.setStyle(TableStyle([
                        ('BOX', (0, 0), (-1, -1), 1, self.config.BORDER_GRAY),
                        ('BACKGROUND', (0, 0), (-1, -1), colors.white),
                        ('LEFTPADDING', (0, 0), (-1, -1), 10),
                        ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                        ('TOPPADDING', (0, 0), (-1, -1), 8),
                        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
                    ]))

                    story.append(card_table)
                    story.append(Spacer(1, 0.4*cm))


        # 5. FOOTER
        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph("Generated automatically by State Finance Commission Audit System", styles['Footer']))
        
        doc.build(story)
        self.logger.info(f"[OK] Generated report: {filename}")
        return filepath

    def generate_field_trace_report(self, mp_id: str, ulb_info: Dict[str, Any], findings: List[Dict[str, Any]], data_loader: Any):
        """
        Generate Field Trace Report showing ONLY the original fields and values entered
        for failed validations, plus a summary of the calculated metrics.
        """
        ulb_name = str(ulb_info.get('municipality_name') or ulb_info.get('ulb_name') or 'ULB')
        filename = f"Field_Trace_Report_{ulb_name.replace(' ', '_')}_ID{mp_id}.pdf"
        filepath = self.output_folder / filename
        
        doc = SimpleDocTemplate(
            str(filepath),
            pagesize=A4,
            rightMargin=1.5*cm,
            leftMargin=1.5*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        styles = self.config.create_styles()
        story = []
        
        # 1. HEADER
        story.append(Paragraph("Tamil Nadu State Finance Commission", styles['ReportTitle']))
        story.append(Paragraph("Questionnaire Field Trace Report", styles['ReportSubtitle']))
        story.append(Spacer(1, 0.3*cm))
        
        # 2. METADATA
        meta_data_content = [
            ["Municipality Name", ulb_info.get('municipality_name', 'N/A')],
            ["District Name", ulb_info.get('district_name', 'N/A')],
            ["ULB ID", str(mp_id)],
            ["Report Date", datetime.now().strftime('%d-%b-%Y')]
        ]
        
        t_meta = Table(meta_data_content, colWidths=[4.5*cm, None])
        t_meta.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#e9ecef')),
            ('BACKGROUND', (1, 0), (1, -1), colors.white),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
            ('FONT', (0, 0), (0, -1), 'Helvetica-Bold', 10),
            ('FONT', (1, 0), (1, -1), 'Helvetica', 10),
            ('TEXTCOLOR', (0, 0), (0, -1), colors.HexColor('#495057')),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ]))
        story.append(t_meta)
        story.append(Spacer(1, 0.4*cm))
        
        # 3. INTRO
        intro_text = (
            "<b>Usage Guide:</b> This report lists the specific database fields and user-entered values "
            "that contributed to validation failures. Use this document to pinpoint exactly which "
            "entries in the questionnaire need to be reviewed or corrected."
        )
        t_intro = Table([[Paragraph(intro_text, styles['IntroBox'])]], colWidths=[None])
        t_intro.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), colors.HexColor('#e3f2fd')),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 10),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
            ('LINEABOVE', (0, 0), (-1, 0), 3, self.config.TN_BLUE),
        ]))
        story.append(t_intro)
        story.append(Spacer(1, 0.5*cm))
        
        if not findings:
            story.append(Paragraph("No validation errors found.", styles['Normal']))
            doc.build(story)
            return filepath

        # Group findings by Part
        findings_by_part = {}
        for f in findings:
            part = str(f.get('part_no', '99'))
            if part not in findings_by_part: findings_by_part[part] = []
            findings_by_part[part].append(f)
        
        part_map = {
            '1': 'PART I – DEMOGRAPHICS AND GEOGRAPHY',
            '2': 'PART II – HUMAN RESOURCES',
            '3': 'PART III – ACCOUNTS',
            '4': 'PART IV – TAXATION AND DCB',
            '5': 'PART V – LIABILITIES',
            '6': 'PART VI – CAPITAL WORKS',
            '7': 'PART VII – ASSETS',
            '8': 'PART VIII – SERVICE LEVELS',
            '9': 'PART IX – FUTURE NEEDS'
        }
        
        def get_part_sort(k):
            try: return int(k.split(',')[0]) 
            except: return 99

        for part_key in sorted(findings_by_part.keys(), key=get_part_sort):
            part_findings = findings_by_part[part_key]
            
            # --- PART HEADER ---
            part_name = part_map.get(part_key, f"PART {part_key} – GENERAL")
            header_table = Table([[Paragraph(part_name, styles['PartHeader'])]], colWidths=[None])
            header_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), self.config.TN_BLUE),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(KeepTogether([header_table, Spacer(1, 0.1*cm)]))
            
            # --- SECTION 1: FIELDS INVOLVED ---
            story.append(Paragraph("1. Fields Involved in Failed Checks", styles['TraceHeader']))
            
            # Deduplicate fields for this part
            unique_fields = []
            seen_codes = set()
            
            for f in part_findings:
                raw_fields = self.data_intel.get_raw_field_values(mp_id, f, data_loader)
                for rf in raw_fields:
                    if rf['code'] not in seen_codes:
                        seen_codes.add(rf['code'])
                        unique_fields.append(rf)

            # Build Fields Table
            if unique_fields:
                field_data = [["Field Label", "DB Column Code", "Value Entered"]]
                for data in unique_fields:
                    field_data.append([
                        Paragraph(data['label'], styles['Normal']),
                        Paragraph(data['code'], styles['Normal']),
                        data['value']
                    ])
                
                t_fields = Table(field_data, colWidths=[8*cm, 6*cm, 4*cm])
                t_fields.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f3f5')),
                    ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#495057')),
                    ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                    ('FONT', (0, 1), (-1, -1), 'Helvetica', 9),
                    ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                    ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                    ('LEFTPADDING', (0, 0), (-1, -1), 6),
                    ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                    ('TOPPADDING', (0, 0), (-1, -1), 6),
                    ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
                ]))
                story.append(t_fields)
            else:
                story.append(Paragraph("No specific fields identified.", styles['Normal']))
            
            story.append(Spacer(1, 0.3*cm))
            
            # --- SECTION 2: METRICS SUMMARY ---
            story.append(Paragraph("2. Problematic Calculated Metrics (Summary)", styles['TraceHeader']))
            
            metric_data_table = [["Rule ID", "Metric Description", "Calculated Result"]]
            for f in part_findings:
                processed = self.data_intel.build_finding_components(f)
                result = "See Details"
                if processed.get('metric_data'):
                     result = str(processed['metric_data']['result'])
                
                metric_data_table.append([
                    f.get('rule_id', ''),
                    Paragraph(f.get('description', ''), styles['Normal']),
                    result
                ])
                
            t_metrics = Table(metric_data_table, colWidths=[3*cm, 11*cm, 4*cm])
            t_metrics.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#fff3cd')), # Yellowish header for warning
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.HexColor('#856404')),
                ('FONT', (0, 0), (-1, 0), 'Helvetica-Bold', 10),
                ('FONT', (0, 1), (-1, -1), 'Helvetica', 9),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.HexColor('#dee2e6')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('LEFTPADDING', (0, 0), (-1, -1), 6),
                ('RIGHTPADDING', (0, 0), (-1, -1), 6),
                ('TOPPADDING', (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ]))
            story.append(t_metrics)
            story.append(Spacer(1, 0.6*cm))

        story.append(Spacer(1, 0.5*cm))
        story.append(Paragraph("Generated automatically by State Finance Commission Audit System", styles['Footer']))
        
        doc.build(story)
        self.logger.info(f"[OK] Generated Field Trace report: {filename}")
        return filepath