"""
Module: file_manager.py
Purpose: File and folder management for closing documents
Created: 2025-01-22
Modified: 2025-01-22
Dependencies: pathlib, logging, yaml, core.database, core.pdf_processor

Usage:
    from core.file_manager import ClosingFileManager
    
    manager = ClosingFileManager()
    result = manager.process_new_closing(
        pdf_path="downloads/packet.pdf",
        client_name="Smith",
        property_address="123 Main St"
    )

Notes:
    - Creates folder structure: Closings/{file_number}_{client_name}/
    - Splits PDF by page size automatically
    - Updates database with page counts
"""

import logging
import shutil
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

import yaml

from core.database import ClosingDatabase
from core.pdf_processor import PDFProcessor
from core.document_extractor import DocumentExtractor, ExtractionResult
from core.cover_sheet_generator import CoverSheetGenerator
from core.csv_exporter import CSVExporter
from core.conflict_detector import ConflictDetector

logger = logging.getLogger(__name__)


class ClosingFileManager:
    """
    Manages file operations for real estate closings.
    
    Handles folder creation, PDF processing, and coordination
    between the filesystem and database.
    
    Attributes:
        config (dict): Configuration loaded from YAML
        closings_folder (Path): Root folder for all closings
        downloads_folder (Path): Folder to watch for new PDFs
        db (ClosingDatabase): Database connection
        pdf_processor (PDFProcessor): PDF splitting processor
    
    Methods:
        process_new_closing: Full workflow for new closing
        get_folder_path: Generate folder path for a closing
        open_folder: Open folder in Windows Explorer
        get_recent_downloads: List recent PDFs in downloads folder
    """
    
    def __init__(self, config_path: str = "config.yaml"):
        """
        Initialize file manager with configuration.
        
        Args:
            config_path: Path to YAML configuration file
        """
        self.config = self._load_config(config_path)
        
        self.closings_folder = Path(self.config['paths']['closings_folder'])
        self.downloads_folder = Path(self.config['paths']['downloads_folder'])
        
        # Ensure closings folder exists
        self.closings_folder.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.db = ClosingDatabase()
        
        # Get tolerances from config
        page_sizes = self.config.get('page_sizes', {})
        letter_tolerance = page_sizes.get('letter', {}).get('tolerance', 10)
        legal_tolerance = page_sizes.get('legal', {}).get('tolerance', 10)
        
        self.pdf_processor = PDFProcessor(
            letter_tolerance=letter_tolerance,
            legal_tolerance=legal_tolerance
        )
        
        # Document extractor for auto-populating form fields
        self.document_extractor = DocumentExtractor()
        
        # Cover sheet generator
        self.cover_sheet_generator = CoverSheetGenerator()
        
        # CSV exporter for auto-updating log
        self.csv_exporter = CSVExporter(self.db, str(self.closings_folder))
        
        # Conflict detector for scheduling
        self.conflict_detector = ConflictDetector(self.db, self.config)
        
        # Initial CSV export to ensure file exists
        self.csv_exporter.export()
        
        logger.info(f"ClosingFileManager initialized")
        logger.info(f"Closings folder: {self.closings_folder}")
        logger.info(f"Downloads folder: {self.downloads_folder}")
    
    def _load_config(self, config_path: str) -> dict:
        """
        Load configuration from YAML file.
        
        Args:
            config_path: Path to configuration file
        
        Returns:
            Configuration dictionary
        """
        config_path = Path(config_path)
        
        if not config_path.exists():
            logger.warning(f"Config file not found: {config_path}, using defaults")
            return {
                'paths': {
                    'closings_folder': str(Path.home() / 'Documents' / 'Closings'),
                    'downloads_folder': str(Path.home() / 'Downloads')
                },
                'page_sizes': {
                    'letter': {'tolerance': 10},
                    'legal': {'tolerance': 10}
                }
            }
        
        try:
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            logger.debug(f"Configuration loaded from {config_path}")
            return config
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            raise
    
    def get_folder_name(self, file_number: str, client_name: str) -> str:
        """
        Generate folder name for a closing.
        
        Args:
            file_number: The file number (e.g., "2025-001")
            client_name: Client name
        
        Returns:
            Folder name (e.g., "2025-001_Smith")
        """
        # Clean client name for filesystem
        clean_name = "".join(
            c if c.isalnum() or c in (' ', '-', '_') else '_' 
            for c in client_name
        ).strip().replace(' ', '_')
        
        return f"{file_number}_{clean_name}"
    
    def get_folder_path(self, file_number: str, client_name: str) -> Path:
        """
        Get the full path for a closing's folder.
        
        Args:
            file_number: The file number
            client_name: Client name
        
        Returns:
            Full path to the closing folder
        """
        folder_name = self.get_folder_name(file_number, client_name)
        return self.closings_folder / folder_name
    
    def process_new_closing(
        self,
        pdf_path: str,
        client_name: str,
        property_address: str = "",
        closing_date: Optional[str] = None,
        signing_time: Optional[str] = None,
        status: str = "Active",
        notes: str = ""
    ) -> Dict[str, Any]:
        """
        Process a new closing: create record, folder, and split PDF.
        
        This is the main workflow method that:
        1. Creates a database record with new file number
        2. Creates the folder structure
        3. Splits the PDF by page size
        4. Updates the database with page counts
        
        Args:
            pdf_path: Path to the source PDF
            client_name: Name of the client
            property_address: Property address
            closing_date: Scheduled closing date (YYYY-MM-DD)
            signing_time: Scheduled signing time (HH:MM format, 24-hour)
            status: Initial status
            notes: Additional notes
        
        Returns:
            Dictionary with results:
                - success: Boolean
                - file_number: Generated file number
                - folder_path: Path to created folder
                - total_pages: Total pages in PDF
                - letter_pages: Letter-sized pages
                - legal_pages: Legal-sized pages
                - other_pages: Other-sized pages
                - files_created: List of created files
                - error: Error message if failed
        
        Example:
            >>> result = manager.process_new_closing(
            ...     "downloads/packet.pdf",
            ...     "Smith",
            ...     "123 Main St, Columbia SC",
            ...     "2025-02-15",
            ...     "14:00"
            ... )
            >>> if result['success']:
            ...     print(f"Created {result['file_number']}")
        """
        result = {
            'success': False,
            'file_number': None,
            'folder_path': None,
            'total_pages': 0,
            'letter_pages': 0,
            'legal_pages': 0,
            'other_pages': 0,
            'separator_count': 0,
            'files_created': [],
            'error': None
        }
        
        pdf_path = Path(pdf_path)
        
        # Validate PDF exists
        if not pdf_path.exists():
            result['error'] = f"PDF file not found: {pdf_path}"
            logger.error(result['error'])
            return result
        
        if not pdf_path.suffix.lower() == '.pdf':
            result['error'] = f"File is not a PDF: {pdf_path}"
            logger.error(result['error'])
            return result
        
        try:
            # Step 1: Create database record
            file_number = self.db.create_closing(
                client_name=client_name,
                property_address=property_address,
                closing_date=closing_date,
                signing_time=signing_time,
                status=status,
                notes=notes
            )
            result['file_number'] = file_number
            logger.info(f"Created closing record: {file_number}")
            
            # Step 2: Create folder
            folder_path = self.get_folder_path(file_number, client_name)
            folder_path.mkdir(parents=True, exist_ok=True)
            result['folder_path'] = str(folder_path)
            logger.info(f"Created folder: {folder_path}")
            
            # Update database with folder path
            self.db.update_closing(file_number, folder_path=str(folder_path))
            
            # Step 3: Split PDF by page size
            base_filename = self.get_folder_name(file_number, client_name)
            split_result = self.pdf_processor.split_by_page_size(
                str(pdf_path),
                str(folder_path),
                base_filename
            )
            
            result['total_pages'] = split_result['total_pages']
            result['letter_pages'] = split_result['letter_count']
            result['legal_pages'] = split_result['legal_count']
            result['other_pages'] = split_result['other_count']
            result['separator_count'] = split_result.get('separator_count', 0)
            result['files_created'] = split_result['files_created']
            
            # Step 4: Update database with page counts
            self.db.update_page_counts(
                file_number,
                split_result['total_pages'],
                split_result['letter_count'],
                split_result['legal_count'],
                split_result['other_count']
            )
            
            # Step 5: Generate cover sheets (internal + client)
            try:
                extraction_result = self.document_extractor.extract_loan_data(str(pdf_path))
                
                # Prepare split details for internal cover sheet
                split_details = {
                    'total_pages': split_result['total_pages'],
                    'letter_pages': split_result['letter_count'],
                    'legal_pages': split_result['legal_count'],
                    'other_pages': split_result['other_count']
                }
                
                # Internal cover sheet (with confidence, splits)
                cover_sheet_path = folder_path / f"{base_filename}_CoverSheet.pdf"
                cover_success = self.cover_sheet_generator.create_cover_sheet(
                    extraction_result,
                    str(cover_sheet_path),
                    title="MAB Law - Closing Summary",
                    file_number=file_number,
                    split_details=split_details
                )
                
                if cover_success:
                    result['files_created'].append(str(cover_sheet_path))
                    result['cover_sheet_path'] = str(cover_sheet_path)
                    logger.info(f"Created internal cover sheet: {cover_sheet_path}")
                
                # Client cover sheet (clean, professional)
                client_cover_path = folder_path / f"{base_filename}_ClientCover.pdf"
                client_success = self.cover_sheet_generator.create_client_cover_sheet(
                    extraction_result,
                    str(client_cover_path),
                    title="MAB Law - Closing Summary",
                    file_number=file_number
                )
                
                if client_success:
                    result['files_created'].append(str(client_cover_path))
                    result['client_cover_path'] = str(client_cover_path)
                    logger.info(f"Created client cover sheet: {client_cover_path}")
                
                # Store lender and loan amount from extraction
                if extraction_result.lender or extraction_result.loan_amount:
                    self.db.update_closing(
                        file_number,
                        lender=extraction_result.lender,
                        loan_amount=extraction_result.loan_amount
                    )
                    
            except Exception as e:
                logger.warning(f"Cover sheet generation failed: {e}")
                # Don't fail the whole process if cover sheet fails
            
            result['success'] = True
            logger.info(
                f"Successfully processed closing {file_number}: "
                f"{result['total_pages']} pages split"
            )
            
            # Update CSV log
            self.csv_exporter.export()
            
            return result
            
        except Exception as e:
            result['error'] = str(e)
            logger.error(f"Failed to process closing: {e}")
            
            # Cleanup on failure
            if result['file_number']:
                self.db.delete_closing(result['file_number'])
                if result['folder_path'] and Path(result['folder_path']).exists():
                    shutil.rmtree(result['folder_path'])
            
            return result
    
    def get_recent_downloads(
        self,
        limit: int = 20,
        extension: str = ".pdf"
    ) -> List[Dict[str, Any]]:
        """
        Get recent PDF files from downloads folder.
        
        Args:
            limit: Maximum number of files to return
            extension: File extension to filter (default: .pdf)
        
        Returns:
            List of dictionaries with file info:
                - path: Full path to file
                - name: Filename
                - size: File size in bytes
                - modified: Last modified datetime
        
        Example:
            >>> downloads = manager.get_recent_downloads()
            >>> for d in downloads:
            ...     print(f"{d['name']} - {d['modified']}")
        """
        if not self.downloads_folder.exists():
            logger.warning(f"Downloads folder not found: {self.downloads_folder}")
            return []
        
        try:
            files = []
            for f in self.downloads_folder.glob(f"*{extension}"):
                if f.is_file():
                    stat = f.stat()
                    files.append({
                        'path': str(f),
                        'name': f.name,
                        'size': stat.st_size,
                        'modified': datetime.fromtimestamp(stat.st_mtime)
                    })
            
            # Sort by modified time, newest first
            files.sort(key=lambda x: x['modified'], reverse=True)
            
            return files[:limit]
            
        except Exception as e:
            logger.error(f"Failed to list downloads: {e}")
            return []
    
    def open_folder(self, folder_path: str) -> bool:
        """
        Open a folder in Windows Explorer.
        
        Args:
            folder_path: Path to the folder
        
        Returns:
            True if successful, False otherwise
        """
        import subprocess
        
        folder_path = Path(folder_path)
        
        if not folder_path.exists():
            logger.error(f"Folder not found: {folder_path}")
            return False
        
        try:
            subprocess.Popen(f'explorer "{folder_path}"')
            logger.debug(f"Opened folder: {folder_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to open folder: {e}")
            return False
    
    def get_closing(self, file_number: str) -> Optional[Dict[str, Any]]:
        """
        Get a single closing by file number.
        
        Args:
            file_number: The file number to look up
        
        Returns:
            Closing record or None
        """
        return self.db.get_closing(file_number)
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get summary statistics.
        
        Returns:
            Statistics dictionary
        """
        return self.db.get_statistics()
    
    def get_status_options(self) -> List[str]:
        """
        Get available status options from config.
        
        Returns:
            List of status strings
        """
        return self.config.get('statuses', [
            'Active', 'Pending Docs', 'Scheduled', 'Closed', 'Cancelled'
        ])
    
    def extract_loan_data(self, pdf_path: str) -> Dict[str, Any]:
        """
        Extract key loan data from a PDF closing packet.
        
        Uses DocumentExtractor to find and parse Closing Disclosure
        or URLA documents within the PDF.
        
        Args:
            pdf_path: Path to the PDF file
        
        Returns:
            Dictionary with extracted fields:
                - success: Whether extraction found data
                - borrower_name: Borrower/client name
                - property_address: Property address
                - loan_amount: Loan amount (formatted)
                - lender: Lender name
                - closing_date: Closing/signing date
                - document_type: Type of document found
                - confidence: Dict of confidence scores per field
        
        Example:
            >>> data = manager.extract_loan_data("packet.pdf")
            >>> if data['success']:
            ...     print(f"Borrower: {data['borrower_name']}")
        """
        try:
            result = self.document_extractor.extract_loan_data(pdf_path)
            return result.to_dict()
        except Exception as e:
            logger.error(f"Failed to extract loan data: {e}")
            return {
                'success': False,
                'borrower_name': None,
                'property_address': None,
                'loan_amount': None,
                'lender': None,
                'closing_date': None,
                'document_type': None,
                'confidence': {}
            }
    
    def regenerate_cover_sheets(
        self,
        file_number: str,
        overrides: Optional[Dict[str, str]] = None
    ) -> Dict[str, Any]:
        """
        Regenerate cover sheets for an existing closing with optional overrides.
        
        Use this to update cover sheets with corrected information that
        wasn't extracted properly or needs to be manually entered.
        
        Args:
            file_number: The file number of the closing
            overrides: Optional dict of field corrections:
                - borrower_name: Corrected borrower name
                - property_address: Corrected property address
                - loan_amount: Corrected loan amount
                - lender: Corrected lender name
                - closing_date: Corrected closing date
        
        Returns:
            Dictionary with results:
                - success: Boolean
                - cover_sheet_path: Path to internal cover sheet
                - client_cover_path: Path to client cover sheet
                - error: Error message if failed
        
        Example:
            >>> result = manager.regenerate_cover_sheets(
            ...     "2025-006",
            ...     overrides={
            ...         'borrower_name': 'JOHN DOE',
            ...         'loan_amount': '$250,000.00'
            ...     }
            ... )
        """
        result = {
            'success': False,
            'cover_sheet_path': None,
            'client_cover_path': None,
            'error': None
        }
        
        try:
            # Get closing record
            closing = self.db.get_closing(file_number)
            if not closing:
                result['error'] = f"Closing not found: {file_number}"
                return result
            
            folder_path = Path(closing.get('folder_path', ''))
            if not folder_path.exists():
                result['error'] = f"Folder not found: {folder_path}"
                return result
            
            # Find the original PDF
            original_pdf = None
            for pdf in folder_path.glob("*_Original.pdf"):
                original_pdf = pdf
                break
            
            # Extract data from original PDF if available
            if original_pdf and original_pdf.exists():
                extraction_result = self.document_extractor.extract_loan_data(str(original_pdf))
            else:
                # Create a minimal extraction result from database
                from core.document_extractor import ExtractionResult
                extraction_result = ExtractionResult(
                    success=True,
                    borrower_name=closing.get('client_name'),
                    property_address=closing.get('property_address'),
                    loan_amount=closing.get('loan_amount'),
                    lender=closing.get('lender'),
                    closing_date=closing.get('closing_date')
                )
            
            # Prepare split details from database
            split_details = {
                'total_pages': closing.get('total_pages', 0),
                'letter_pages': closing.get('letter_pages', 0),
                'legal_pages': closing.get('legal_pages', 0),
                'other_pages': closing.get('other_pages', 0)
            }
            
            # Generate filename base
            clean_name = "".join(
                c if c.isalnum() or c in (' ', '-', '_') else '_'
                for c in closing.get('client_name', 'Unknown')
            ).strip().replace(' ', '_')
            base_filename = f"{file_number}_{clean_name}"
            
            # Internal cover sheet
            cover_sheet_path = folder_path / f"{base_filename}_CoverSheet.pdf"
            cover_success = self.cover_sheet_generator.create_cover_sheet(
                extraction_result,
                str(cover_sheet_path),
                title="MAB Law - Closing Summary",
                file_number=file_number,
                split_details=split_details,
                overrides=overrides
            )
            
            if cover_success:
                result['cover_sheet_path'] = str(cover_sheet_path)
                logger.info(f"Regenerated internal cover sheet: {cover_sheet_path}")
            
            # Client cover sheet
            client_cover_path = folder_path / f"{base_filename}_ClientCover.pdf"
            client_success = self.cover_sheet_generator.create_client_cover_sheet(
                extraction_result,
                str(client_cover_path),
                title="MAB Law - Closing Summary",
                file_number=file_number,
                overrides=overrides
            )
            
            if client_success:
                result['client_cover_path'] = str(client_cover_path)
                logger.info(f"Regenerated client cover sheet: {client_cover_path}")
            
            result['success'] = cover_success or client_success
            
            # Update database with overrides if provided
            if overrides:
                db_updates = {}
                if 'borrower_name' in overrides:
                    db_updates['client_name'] = overrides['borrower_name']
                if 'property_address' in overrides:
                    db_updates['property_address'] = overrides['property_address']
                if 'loan_amount' in overrides:
                    db_updates['loan_amount'] = overrides['loan_amount']
                if 'lender' in overrides:
                    db_updates['lender'] = overrides['lender']
                if 'closing_date' in overrides:
                    db_updates['closing_date'] = overrides['closing_date']
                
                if db_updates:
                    self.db.update_closing(file_number, **db_updates)
                    self.csv_exporter.export()
            
            return result
            
        except Exception as e:
            result['error'] = str(e)
            logger.error(f"Failed to regenerate cover sheets: {e}")
            return result
    
    def close(self) -> None:
        """Clean up resources."""
        self.db.close()
    
    def update_workflow_step(
        self,
        file_number: str,
        step: str,
        completed: bool
    ) -> bool:
        """
        Update a workflow step for a closing.
        
        Args:
            file_number: The file number to update
            step: Step name ('printed', 'signed', 'scanned', 'approved')
            completed: True to mark complete, False to clear
        
        Returns:
            True if successful
        """
        result = self.db.update_workflow_step(file_number, step, completed)
        if result:
            self.csv_exporter.export()
        return result
    
    def get_active_closings(self, year_filter: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get all active (non-resolved) closings."""
        return self.db.get_active_closings(year_filter)
    
    def get_resolved_closings(self, year_filter: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get all resolved closings."""
        return self.db.get_resolved_closings(year_filter)
    
    def get_all_closings(self, year_filter: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get all closings (active and resolved)."""
        return self.db.get_all_closings(year_filter=year_filter)
    
    def reactivate_closing(self, file_number: str) -> bool:
        """Move a resolved closing back to active."""
        result = self.db.reactivate_closing(file_number)
        if result:
            self.csv_exporter.export()
        return result
    
    def is_workflow_complete(self, file_number: str) -> bool:
        """Check if all workflow steps are complete."""
        return self.db.is_workflow_complete(file_number)
    
    def update_closing(self, file_number: str, **kwargs) -> bool:
        """
        Update a closing record.
        
        Args:
            file_number: The file number to update
            **kwargs: Fields to update (client_name, property_address,
                      closing_date, lender, loan_amount, status, notes)
        
        Returns:
            True if successful
        """
        result = self.db.update_closing(file_number, **kwargs)
        if result:
            self.csv_exporter.export()
        return result
    
    def get_csv_path(self) -> str:
        """Get the path to the CSV log file."""
        return self.csv_exporter.get_csv_path()
    
    def check_conflicts(
        self,
        closing_date: str,
        signing_time: str,
        property_address: str,
        exclude_file_number: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Check for scheduling conflicts with existing appointments.
        
        Args:
            closing_date: Date in YYYY-MM-DD format
            signing_time: Time in HH:MM format (24-hour)
            property_address: Address of the signing
            exclude_file_number: File number to exclude (when editing)
        
        Returns:
            List of conflict dictionaries (empty if no conflicts)
        """
        return self.conflict_detector.check_conflicts(
            closing_date=closing_date,
            signing_time=signing_time,
            property_address=property_address,
            exclude_file_number=exclude_file_number
        )
    
    def get_day_schedule(self, closing_date: str) -> Dict[str, Any]:
        """
        Get complete schedule for a day with drive times.
        
        Args:
            closing_date: Date in YYYY-MM-DD format
        
        Returns:
            Schedule dictionary with appointments and drive times
        """
        return self.conflict_detector.get_day_schedule(closing_date)
