from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Spacer, Table, TableStyle, Paragraph, KeepTogether, HRFlowable
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from datetime import datetime

from .config import TN_BLUE, LIGHT_GRAY, BORDER_GRAY, SEVERITY_COLORS, SEVERITY_TEXT_COLORS, create_report_styles

def generate_pdf(filepath, mp_id, ulb_info, findings, data_loader, content_parser, data_handler):
    doc = SimpleDocTemplate(str(filepath), pagesize=A4, rightMargin=1.5*cm, leftMargin=1.5*cm, topMargin=2*cm, bottomMargin=2*cm)
    styles = create_report_styles()
    story = []
    
    # Header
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
        ('LINEABOVE', (0, 0), (-1, 0), 3, TN_BLUE),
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
                ('BACKGROUND', (0, 0), (-1, -1), TN_BLUE),
                ('LEFTPADDING', (0, 0), (-1, -1), 10),
                ('RIGHTPADDING', (0, 0), (-1, -1), 10),
                ('TOPPADDING', (0, 0), (-1, -1), 8),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ]))
            story.append(KeepTogether([header_table, Spacer(1, 0.3*cm)]))

            # B. Findings Cards (Flattened to prevent KeepTogether crashes)
            for f in findings_by_part[part_key]:
                processed = content_parser.build_finding_components(f)
                
                # --- OVERRIDE WITH RAW DATA IF AVAILABLE ---
                if data_loader:
                    raw_fields = data_handler.get_raw_field_values(mp_id, f, data_loader)
                    if raw_fields:
                        processed['captured_values'] = raw_fields

                # --- B.1 Finding Header ---
                rule_title = f"{processed['rule_id']} – {processed['check_label']}"
                title_para = Paragraph(rule_title, styles['FindingTitle'])
                
                severity = processed['severity'].upper()
                sev_color = SEVERITY_COLORS.get(severity, colors.grey)
                sev_text_color = SEVERITY_TEXT_COLORS.get(severity, colors.black)
                
                sev_badge_style = ParagraphStyle(
                    'SeverityBadge', parent=styles['Normal'],
                    fontSize=9, textColor=sev_text_color,
                    fontName='Helvetica-Bold', alignment=TA_CENTER
                )
                
                badge_width = max(2*cm, len(severity) * 0.18*cm)
                header_data = [[title_para, Paragraph(severity, sev_badge_style)]]
                t_header = Table(header_data, colWidths=[None, badge_width])
                t_header.setStyle(TableStyle([
                    ('BACKGROUND', (0, 0), (-1, -1), self.LIGHT_GRAY),
                    ('BACKGROUND', (1, 0), (1, 0), sev_color),
                    ('LINEBELOW', (0, 0), (-1, -1), 1, self.BORDER_GRAY),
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
                story.append(Spacer(1, 0.3*cm))
                story.append(HRFlowable(width="100%", thickness=1, color=BORDER_GRAY))
                story.append(Spacer(1, 0.4*cm))

    # 5. FOOTER
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("Generated automatically by State Finance Commission Audit System", styles['Footer']))
    
    doc.build(story)
    self.logger.info(f"[OK] Generated report: {filename}")
    return filepath

def generate_trace_pdf(filepath, mp_id, ulb_info, findings, data_loader, data_handler):
    doc = SimpleDocTemplate(str(filepath), pagesize=A4, rightMargin=1.5*cm, leftMargin=1.5*cm)
    styles = create_report_styles()
    story = []
    
    story.append(Paragraph("Questionnaire Field Trace Report", styles['ReportSubtitle']))
    story.append(Spacer(1, 0.5*cm))

    if not findings:
        story.append(Paragraph("No validation errors found.", styles['Normal']))
    else:
        # Simplistic listing for brevity
        unique_fields = []
        seen_codes = set()
        for f in findings:
            raw_fields = data_handler.get_raw_field_values(mp_id, f, data_loader)
            for rf in raw_fields:
                if rf['code'] not in seen_codes:
                    seen_codes.add(rf['code'])
                    unique_fields.append(rf)

        if unique_fields:
            field_data = [["Field Label", "Code", "Value"]]
            for data in unique_fields:
                field_data.append([data['label'], data['code'], data['value']])
            
            t_fields = Table(field_data, colWidths=[8*cm, 6*cm, 4*cm])
            t_fields.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), TN_BLUE),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
                ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ]))
            story.append(t_fields)

    doc.build(story)