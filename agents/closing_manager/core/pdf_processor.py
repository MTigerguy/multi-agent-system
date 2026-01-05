"""
Module: pdf_processor.py
Purpose: PDF page size detection and splitting for closing packets
Created: 2025-01-22
Modified: 2025-01-22
Dependencies: pypdf, reportlab, pathlib, logging

Usage:
    from core.pdf_processor import PDFProcessor
    
    processor = PDFProcessor()
    result = processor.split_by_page_size("closing_packet.pdf", "output_folder")
    print(f"Letter pages: {result['letter_count']}")
    print(f"Legal pages: {result['legal_count']}")

Notes:
    - Letter size: 8.5" x 11" (612 x 792 points)
    - Legal size: 8.5" x 14" (612 x 1008 points)
    - Tolerance of 10 points handles scanned document variations
    - Separator pages are inserted in letter packet to indicate legal page breaks
"""

import logging
import io
import shutil
from pathlib import Path
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from enum import Enum

from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch

logger = logging.getLogger(__name__)


class PageSize(Enum):
    """Page size classifications."""
    LETTER = "Letter"
    LEGAL = "Legal"
    OTHER = "Other"


@dataclass
class PageSizeConfig:
    """
    Configuration for page size detection.
    
    Attributes:
        width: Expected width in points
        height: Expected height in points
        tolerance: Acceptable variation in points
    """
    width: float
    height: float
    tolerance: float = 10.0
    
    def matches(self, page_width: float, page_height: float) -> bool:
        """
        Check if given dimensions match this page size.
        
        Args:
            page_width: Width of page in points
            page_height: Height of page in points
        
        Returns:
            True if dimensions match within tolerance
        """
        # Check both orientations (portrait and landscape)
        portrait_match = (
            abs(page_width - self.width) <= self.tolerance and
            abs(page_height - self.height) <= self.tolerance
        )
        landscape_match = (
            abs(page_width - self.height) <= self.tolerance and
            abs(page_height - self.width) <= self.tolerance
        )
        return portrait_match or landscape_match


class PDFProcessor:
    """
    Process PDFs for real estate closing packets.
    
    Splits PDFs by page size (letter, legal, other) to facilitate
    printing with different paper trays. Adds separator pages to the
    letter packet indicating where legal pages occur.
    
    Attributes:
        letter_config (PageSizeConfig): Letter size detection config
        legal_config (PageSizeConfig): Legal size detection config
    
    Methods:
        analyze_pdf: Get page size breakdown without splitting
        split_by_page_size: Split PDF into separate files by page size
        get_page_dimensions: Get dimensions of a specific page
        create_separator_page: Generate a separator page PDF
    """
    
    def __init__(
        self,
        letter_tolerance: float = 10.0,
        legal_tolerance: float = 10.0
    ):
        """
        Initialize PDF processor with page size configurations.
        
        Args:
            letter_tolerance: Point tolerance for letter detection
            legal_tolerance: Point tolerance for legal detection
        """
        # Standard page sizes in points (72 points = 1 inch)
        self.letter_config = PageSizeConfig(
            width=612.0,   # 8.5 inches
            height=792.0,  # 11 inches
            tolerance=letter_tolerance
        )
        self.legal_config = PageSizeConfig(
            width=612.0,    # 8.5 inches
            height=1008.0,  # 14 inches
            tolerance=legal_tolerance
        )
        logger.debug("PDFProcessor initialized")
    
    def get_page_dimensions(self, page) -> Tuple[float, float]:
        """
        Get the dimensions of a PDF page.
        
        Args:
            page: A pypdf Page object
        
        Returns:
            Tuple of (width, height) in points
        """
        mediabox = page.mediabox
        width = float(mediabox.width)
        height = float(mediabox.height)
        return width, height
    
    def classify_page(self, page) -> PageSize:
        """
        Classify a page by its size.
        
        Args:
            page: A pypdf Page object
        
        Returns:
            PageSize enum value (LETTER, LEGAL, or OTHER)
        """
        width, height = self.get_page_dimensions(page)
        
        if self.letter_config.matches(width, height):
            return PageSize.LETTER
        elif self.legal_config.matches(width, height):
            return PageSize.LEGAL
        else:
            return PageSize.OTHER
    
    def create_separator_page(self, legal_page_count: int) -> bytes:
        """
        Create a separator page with diagonal slash and page count.
        
        The separator page is letter-sized and contains:
        - A diagonal line from top-left to bottom-right
        - The number of legal pages at the bottom center
        
        Args:
            legal_page_count: Number of legal pages that follow
        
        Returns:
            PDF content as bytes
        
        Example:
            >>> pdf_bytes = processor.create_separator_page(5)
            >>> # Creates a page with slash and "5" at bottom
        """
        buffer = io.BytesIO()
        
        # Create letter-sized page
        width, height = letter  # 612 x 792 points
        c = canvas.Canvas(buffer, pagesize=letter)
        
        # Draw diagonal slash from top-left to bottom-right
        # Add some margin so it doesn't touch the very edge
        margin = 0.5 * inch
        c.setStrokeColorRGB(0.3, 0.3, 0.3)  # Dark gray
        c.setLineWidth(3)
        c.line(margin, height - margin, width - margin, margin)
        
        # Draw the legal page count at the bottom center
        c.setFont("Helvetica-Bold", 48)
        c.setFillColorRGB(0.2, 0.2, 0.2)  # Dark gray
        
        # Center the number
        count_text = str(legal_page_count)
        text_width = c.stringWidth(count_text, "Helvetica-Bold", 48)
        x_pos = (width - text_width) / 2
        y_pos = 1 * inch  # 1 inch from bottom
        
        c.drawString(x_pos, y_pos, count_text)
        
        # Add small label below the number
        c.setFont("Helvetica", 12)
        c.setFillColorRGB(0.5, 0.5, 0.5)  # Medium gray
        label = "LEGAL PAGES"
        label_width = c.stringWidth(label, "Helvetica", 12)
        c.drawString((width - label_width) / 2, y_pos - 20, label)
        
        c.save()
        
        buffer.seek(0)
        return buffer.getvalue()
    
    def analyze_pdf(self, pdf_path: str) -> Dict[str, Any]:
        """
        Analyze a PDF and return page size breakdown.
        
        Args:
            pdf_path: Path to the PDF file
        
        Returns:
            Dictionary with analysis results:
                - total_pages: Total number of pages
                - letter_count: Number of letter-sized pages
                - legal_count: Number of legal-sized pages
                - other_count: Number of other-sized pages
                - page_details: List of (page_num, size, width, height) tuples
                - page_sequence: List of PageSize values in order
        
        Raises:
            FileNotFoundError: If PDF file doesn't exist
            Exception: If PDF cannot be read
        """
        pdf_path = Path(pdf_path)
        
        if not pdf_path.exists():
            logger.error(f"PDF file not found: {pdf_path}")
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        try:
            reader = PdfReader(str(pdf_path))
            
            result = {
                'total_pages': len(reader.pages),
                'letter_count': 0,
                'legal_count': 0,
                'other_count': 0,
                'page_details': [],
                'page_sequence': []
            }
            
            for i, page in enumerate(reader.pages):
                page_size = self.classify_page(page)
                width, height = self.get_page_dimensions(page)
                
                result['page_details'].append({
                    'page_num': i + 1,
                    'size': page_size.value,
                    'width': width,
                    'height': height
                })
                result['page_sequence'].append(page_size)
                
                if page_size == PageSize.LETTER:
                    result['letter_count'] += 1
                elif page_size == PageSize.LEGAL:
                    result['legal_count'] += 1
                else:
                    result['other_count'] += 1
            
            logger.info(
                f"Analyzed {pdf_path.name}: {result['total_pages']} pages "
                f"(Letter: {result['letter_count']}, Legal: {result['legal_count']}, "
                f"Other: {result['other_count']})"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to analyze PDF {pdf_path}: {e}")
            raise
    
    def _find_legal_runs(self, page_sequence: List[PageSize]) -> List[Tuple[int, int]]:
        """
        Find runs of legal pages in the sequence.
        
        Args:
            page_sequence: List of PageSize values
        
        Returns:
            List of (start_index, count) tuples for each run of legal pages
        """
        runs = []
        i = 0
        
        while i < len(page_sequence):
            if page_sequence[i] == PageSize.LEGAL:
                # Found start of a legal run
                start = i
                count = 0
                while i < len(page_sequence) and page_sequence[i] == PageSize.LEGAL:
                    count += 1
                    i += 1
                runs.append((start, count))
            else:
                i += 1
        
        return runs
    
    def split_by_page_size(
        self,
        pdf_path: str,
        output_folder: str,
        base_filename: str
    ) -> Dict[str, Any]:
        """
        Split a PDF into separate files by page size.
        
        Creates up to three output files:
        - {base_filename}_Letter.pdf (with separator pages for legal sections)
        - {base_filename}_Legal.pdf (if any legal pages)
        - {base_filename}_Other.pdf (if any other pages)
        
        Also copies the original to {base_filename}_Original.pdf
        
        The letter file includes separator pages that show where legal
        pages occur and how many there are.
        
        Args:
            pdf_path: Path to the source PDF
            output_folder: Directory for output files
            base_filename: Base name for output files (e.g., "2025-001_Smith")
        
        Returns:
            Dictionary with results:
                - success: Boolean indicating success
                - total_pages: Total pages processed
                - letter_count: Pages in letter file (excluding separators)
                - legal_count: Pages in legal file
                - other_count: Pages in other file
                - separator_count: Number of separator pages added
                - files_created: List of created file paths
                - original_path: Path to original copy
        
        Raises:
            FileNotFoundError: If source PDF doesn't exist
            Exception: If processing fails
        """
        pdf_path = Path(pdf_path)
        output_folder = Path(output_folder)
        
        if not pdf_path.exists():
            logger.error(f"PDF file not found: {pdf_path}")
            raise FileNotFoundError(f"PDF file not found: {pdf_path}")
        
        # Create output folder if needed
        output_folder.mkdir(parents=True, exist_ok=True)
        
        result = {
            'success': False,
            'total_pages': 0,
            'letter_count': 0,
            'legal_count': 0,
            'other_count': 0,
            'separator_count': 0,
            'files_created': [],
            'original_path': None
        }
        
        try:
            reader = PdfReader(str(pdf_path))
            result['total_pages'] = len(reader.pages)
            
            # First pass: classify all pages
            page_sequence = []
            for page in reader.pages:
                page_sequence.append(self.classify_page(page))
            
            # Find runs of legal pages
            legal_runs = self._find_legal_runs(page_sequence)
            logger.debug(f"Found {len(legal_runs)} legal page runs: {legal_runs}")
            
            # Create writers for each size
            letter_writer = PdfWriter()
            legal_writer = PdfWriter()
            other_writer = PdfWriter()
            
            # Track which legal runs we've passed
            legal_run_index = 0
            
            # Process pages in order
            for i, page in enumerate(reader.pages):
                page_size = page_sequence[i]
                
                if page_size == PageSize.LETTER:
                    # Check if we need to insert a separator before this letter page
                    # (i.e., we just finished a legal run)
                    while legal_run_index < len(legal_runs):
                        run_start, run_count = legal_runs[legal_run_index]
                        
                        # If this legal run ends before current page, insert separator
                        if run_start + run_count == i:
                            # We just finished this legal run, but the separator
                            # should have been inserted BEFORE the legal run
                            # So we skip it here
                            legal_run_index += 1
                        elif run_start > i:
                            # This run hasn't started yet
                            break
                        else:
                            legal_run_index += 1
                    
                    letter_writer.add_page(page)
                    result['letter_count'] += 1
                    
                    # Check if next page starts a legal run - insert separator
                    if i + 1 < len(page_sequence) and page_sequence[i + 1] == PageSize.LEGAL:
                        # Find how many legal pages follow
                        legal_count = 0
                        j = i + 1
                        while j < len(page_sequence) and page_sequence[j] == PageSize.LEGAL:
                            legal_count += 1
                            j += 1
                        
                        # Create and add separator page
                        separator_bytes = self.create_separator_page(legal_count)
                        separator_reader = PdfReader(io.BytesIO(separator_bytes))
                        letter_writer.add_page(separator_reader.pages[0])
                        result['separator_count'] += 1
                        logger.debug(f"Added separator page for {legal_count} legal pages after page {i+1}")
                        
                elif page_size == PageSize.LEGAL:
                    legal_writer.add_page(page)
                    result['legal_count'] += 1
                else:
                    other_writer.add_page(page)
                    result['other_count'] += 1
            
            # Save original
            original_path = output_folder / f"{base_filename}_Original.pdf"
            shutil.copy2(pdf_path, original_path)
            result['original_path'] = str(original_path)
            result['files_created'].append(str(original_path))
            logger.info(f"Copied original to {original_path}")
            
            # Save letter pages (with separators)
            if result['letter_count'] > 0 or result['separator_count'] > 0:
                letter_path = output_folder / f"{base_filename}_Letter.pdf"
                with open(letter_path, 'wb') as f:
                    letter_writer.write(f)
                result['files_created'].append(str(letter_path))
                logger.info(
                    f"Created {letter_path} ({result['letter_count']} pages + "
                    f"{result['separator_count']} separators)"
                )
            
            # Save legal pages
            if result['legal_count'] > 0:
                legal_path = output_folder / f"{base_filename}_Legal.pdf"
                with open(legal_path, 'wb') as f:
                    legal_writer.write(f)
                result['files_created'].append(str(legal_path))
                logger.info(f"Created {legal_path} ({result['legal_count']} pages)")
            
            # Save other pages
            if result['other_count'] > 0:
                other_path = output_folder / f"{base_filename}_Other.pdf"
                with open(other_path, 'wb') as f:
                    other_writer.write(f)
                result['files_created'].append(str(other_path))
                logger.info(f"Created {other_path} ({result['other_count']} pages)")
            
            result['success'] = True
            logger.info(
                f"Split complete: {result['total_pages']} pages -> "
                f"Letter: {result['letter_count']} (+{result['separator_count']} separators), "
                f"Legal: {result['legal_count']}, Other: {result['other_count']}"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to split PDF {pdf_path}: {e}")
            raise
    
    def get_size_summary(self, pdf_path: str) -> str:
        """
        Get a human-readable summary of page sizes in a PDF.
        
        Args:
            pdf_path: Path to the PDF file
        
        Returns:
            Formatted string summary
        
        Example:
            >>> print(processor.get_size_summary("closing.pdf"))
            "57 pages: 45 Letter, 12 Legal, 0 Other"
        """
        try:
            analysis = self.analyze_pdf(pdf_path)
            return (
                f"{analysis['total_pages']} pages: "
                f"{analysis['letter_count']} Letter, "
                f"{analysis['legal_count']} Legal, "
                f"{analysis['other_count']} Other"
            )
        except Exception as e:
            return f"Error analyzing PDF: {e}"
