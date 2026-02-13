import logging
from datetime import datetime
from pathlib import Path

# Relative imports to the other modules in this package
from .config import ReportConfig
from .data_utils import DataIntelligence
from .pdf_generator import PDFGenerator
from .excel_generator import ExcelGenerator

class ReportGenerator:
    """
    Main entry point for the Report Generation package.
    
    This class orchestrates the specialized sub-components (Config, Data, PDF, Excel)
    to maintain backward compatibility with the original merged class structure.
    """
    
    def __init__(self, output_folder):
        # --- CORE ENGINE: Timestamped Folder Logic ---
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.output_folder = Path(output_folder) / f"Audit_{timestamp}"
        self.output_folder.mkdir(parents=True, exist_ok=True)
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(f"Reports will be saved to: {self.output_folder}")
        
        # --- Initialize Sub-Components ---
        # 1. Configuration (Styles & Colors)
        self.config = ReportConfig()
        
        # 2. Data Intelligence (Parsing, Metadata, Formatting)
        self.data_intel = DataIntelligence()
        
        # 3. PDF Generator (Standard & Field Trace)
        self.pdf_gen = PDFGenerator(self.output_folder, self.config, self.data_intel)
        
        # 4. Excel Generator (Individual & Master Dashboards)
        self.excel_gen = ExcelGenerator(self.output_folder, self.data_intel)

    # =========================================================================
    #  DELEGATION METHODS (Public API)
    # =========================================================================

    def generate_ulb_report(self, mp_id, ulb_info, findings, data_loader=None):
        """Delegates to PDFGenerator"""
        return self.pdf_gen.generate_ulb_report(mp_id, ulb_info, findings, data_loader)

    def generate_field_trace_report(self, mp_id, ulb_info, findings, data_loader=None):
        """Delegates to PDFGenerator"""
        return self.pdf_gen.generate_field_trace_report(mp_id, ulb_info, findings, data_loader)

    def generate_ulb_excel_report(self, mp_id, ulb_info, findings):
        """Delegates to ExcelGenerator"""
        return self.excel_gen.generate_ulb_excel_report(mp_id, ulb_info, findings)

    def generate_master_dashboard(self, all_findings, data_loader):
        """Delegates to ExcelGenerator"""
        return self.excel_gen.generate_master_dashboard(all_findings, data_loader)

    def generate_master_tabular_report(self, all_findings, data_loader):
        """Delegates to ExcelGenerator"""
        return self.excel_gen.generate_master_tabular_report(all_findings, data_loader)