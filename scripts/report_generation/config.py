import logging
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT, TA_JUSTIFY
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch, cm, mm

class ReportConfig:
    """
    Central configuration for Visual Styles and Colors.
    Extracts the visual logic from the original ReportGenerator.
    """
    def __init__(self):
        # --- VISUAL STYLING: Color Palette ---
        self.TN_BLUE = colors.HexColor('#1e4c8c')
        self.LIGHT_GRAY = colors.HexColor('#f8f9fa')
        self.BORDER_GRAY = colors.HexColor('#e0e0e0')
        self.TEXT_DARK = colors.HexColor('#333333')
        self.TEXT_LIGHT = colors.HexColor('#666666')
        
        # Severity Colors
        self.SEVERITY_COLORS = {
            'CRITICAL': colors.HexColor('#dc3545'),  # Red
            'HIGH': colors.HexColor('#fd7e14'),      # Orange
            'MEDIUM': colors.HexColor('#ffc107'),    # Yellow
            'LOW': colors.HexColor('#28a745')        # Green
        }
        
        # Text colors for badges (Black for yellow background, white for others)
        self.SEVERITY_TEXT_COLORS = {
            'CRITICAL': colors.white,
            'HIGH': colors.white,
            'MEDIUM': colors.HexColor('#333333'),
            'LOW': colors.white
        }

    def create_styles(self):
        """Create paragraph styles for the report"""
        styles = getSampleStyleSheet()
        
        styles.add(ParagraphStyle(
            name='ReportTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=self.TN_BLUE,
            spaceAfter=10,
            alignment=TA_CENTER,
            fontName='Helvetica-Bold'
        ))
        
        styles.add(ParagraphStyle(
            name='ReportSubtitle',
            parent=styles['Heading2'],
            fontSize=18,
            textColor=colors.HexColor('#546e7a'),
            spaceAfter=0,
            alignment=TA_CENTER,
            fontName='Helvetica'
        ))
        
        styles.add(ParagraphStyle(
            name='PartHeader',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.white,
            backColor=self.TN_BLUE,
            spaceAfter=6,
            spaceBefore=12,
            leftIndent=10,
            fontName='Helvetica-Bold',
            keepWithNext=True
        ))
        
        styles.add(ParagraphStyle(
            name='FindingTitle',
            parent=styles['Normal'],
            fontSize=11,
            textColor=self.TEXT_DARK,
            fontName='Helvetica-Bold',
            keepWithNext=True
        ))
        
        styles.add(ParagraphStyle(
            name='NoteText',
            parent=styles['Normal'],
            fontSize=10,
            textColor=self.TEXT_LIGHT,
            fontName='Helvetica-Oblique',
            leftIndent=0,
            rightIndent=0,
            spaceBefore=8,
            spaceAfter=0
        ))
        
        styles.add(ParagraphStyle(
            name='IntroBox',
            parent=styles['Normal'],
            fontSize=11,
            textColor=colors.HexColor('#0c5460'),
            leftIndent=10,
            rightIndent=10,
            spaceBefore=6,
            spaceAfter=6
        ))

        styles.add(ParagraphStyle(
            name='Footer',
            parent=styles['Normal'],
            fontSize=9,
            textColor=colors.HexColor('#adb5bd'),
            alignment=TA_CENTER
        ))

        # Styles for Field Trace Report
        styles.add(ParagraphStyle(
            name='TraceHeader',
            parent=styles['Heading3'],
            fontSize=12,
            textColor=self.TN_BLUE,
            spaceBefore=10,
            spaceAfter=5,
            fontName='Helvetica-Bold'
        ))
        
        return styles