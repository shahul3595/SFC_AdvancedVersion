import logging
from datetime import datetime
from pathlib import Path

from .data_handler import DataHandler
from .content_parser import ContentParser
from .pdf_writer import generate_pdf, generate_trace_pdf
from .excel_writer import write_ulb_excel, write_master_dashboard

class ReportGenerator:
    """Generates audit reports in timestamped folders with modern visual layout"""
    
    def __init__(self, output_folder):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.output_folder = Path(output_folder) / f"Audit_{timestamp}"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Reports will be saved to: {self.output_folder}")
        
        # Initialize Helper Modules
        self.data_handler = DataHandler()
        self.content_parser = ContentParser(self.data_handler)
        
        # Expose column map if needed by external scripts (backward compat)
        self.column_map = self.data_handler.column_map

    def generate_ulb_report(self, mp_id, ulb_info, findings, data_loader=None):
        filename = f"Audit_Report_{ulb_info['municipality_name'].replace(' ', '_')}_ID{mp_id}.pdf"
        filepath = self.output_folder / filename
        
        generate_pdf(filepath, mp_id, ulb_info, findings, data_loader, self.content_parser, self.data_handler)
        self.logger.info(f"[OK] Generated report: {filename}")
        return filepath

    def generate_field_trace_report(self, mp_id, ulb_info, findings, data_loader):
        filename = f"Field_Trace_Report_{ulb_info['municipality_name'].replace(' ', '_')}_ID{mp_id}.pdf"
        filepath = self.output_folder / filename
        
        generate_trace_pdf(filepath, mp_id, ulb_info, findings, data_loader, self.data_handler)
        self.logger.info(f"[OK] Generated Field Trace report: {filename}")
        return filepath

    def generate_ulb_excel_report(self, mp_id, ulb_info, findings):
        filename = f"Audit_Report_{ulb_info['municipality_name'].replace(' ', '_')}_ID{mp_id}.xlsx"
        filepath = self.output_folder / filename
        
        write_ulb_excel(filepath, mp_id, ulb_info, findings, self.content_parser)
        self.logger.info(f"[OK] Generated Excel report: {filename}")
        return filepath
    
    def generate_master_dashboard(self, all_findings, data_loader):
        filepath = self.output_folder / f"Master_Audit_Dashboard.xlsx"
        write_master_dashboard(filepath, all_findings, data_loader)
        self.logger.info(f"[OK] Generated master dashboard: {filepath.name}")
        return filepath
    
    # You can add generate_master_tabular_report here similarly if needed