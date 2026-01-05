"""
Module: cover_sheet_generator.py
Purpose: Generate PDF cover sheets for closing packets (internal and client versions)
Created: 2025-12-13
Modified: 2025-01-04
Dependencies: reportlab

Usage:
    from core.cover_sheet_generator import CoverSheetGenerator
    from core.document_extractor import DocumentExtractor
    
    # Extract data
    extractor = DocumentExtractor()
    result = extractor.extract_loan_data("closing_packet.pdf")
    
    # Generate internal cover sheet (with confidence scores, page splits)
    generator = CoverSheetGenerator()
    generator.create_cover_sheet(result, "internal_cover.pdf")
    
    # Generate client cover sheet (clean, professional)
    generator.create_client_cover_sheet(result, "client_cover.pdf")
    
    # Generate with manual overrides
    overrides = {'borrower_name': 'John Smith', 'loan_amount': '$250,000.00'}
    generator.create_cover_sheet(result, "cover.pdf", overrides=overrides)

Notes:
    - Internal version shows confidence indicators and page split details
    - Client version is clean and professional for client folders
    - Overrides allow manual correction of any extracted field
"""

import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, Any
from dataclasses import dataclass

from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.lib.colors import HexColor, black, gray, white
from reportlab.pdfgen import canvas

# Import the ExtractionResult type
try:
    from core.document_extractor import ExtractionResult
except ImportError:
    from document_extractor import ExtractionResult

logger = logging.getLogger(__name__)


@dataclass
class CoverSheetData:
    """
    Container for cover sheet field values.
    
    Used to merge extracted data with manual overrides.
    
    Attributes:
        borrower_name: Borrower/client name
        property_address: Property address
        loan_amount: Loan amount (formatted with $)
        lender: Lender name
        closing_date: Closing/signing date
    """
    borrower_name: Optional[str] = None
    property_address: Optional[str] = None
    loan_amount: Optional[str] = None
    lender: Optional[str] = None
    closing_date: Optional[str] = None
    
    @classmethod
    def from_extraction(
        cls,
        result: ExtractionResult,
        overrides: Optional[Dict[str, str]] = None
    ) -> 'CoverSheetData':
        """
        Create CoverSheetData from extraction result with optional overrides.
        
        Args:
            result: ExtractionResult from DocumentExtractor
            overrides: Optional dict of field overrides
        
        Returns:
            CoverSheetData instance with merged values
        """
        overrides = overrides or {}
        
        return cls(
            borrower_name=overrides.get('borrower_name') or result.borrower_name,
            property_address=overrides.get('property_address') or result.property_address,
            loan_amount=overrides.get('loan_amount') or result.loan_amount,
            lender=overrides.get('lender') or result.lender,
            closing_date=overrides.get('closing_date') or result.closing_date
        )


class CoverSheetGenerator:
    """
    Generate professional PDF cover sheets for closing packets.
    
    Creates two types of cover sheets:
    - Internal: Shows confidence scores, extraction details, page splits
    - Client: Clean professional version suitable for client folders
    
    Attributes:
        page_width: PDF page width in points
        page_height: PDF page height in points
        margin: Page margin in inches
    
    Methods:
        create_cover_sheet: Generate internal cover sheet with full details
        create_client_cover_sheet: Generate clean client-facing cover sheet
    """
    
    # Color scheme
    PRIMARY_COLOR = HexColor("#1a365d")      # Dark blue
    SECONDARY_COLOR = HexColor("#2c5282")    # Medium blue
    ACCENT_COLOR = HexColor("#3182ce")       # Light blue
    LIGHT_BG = HexColor("#f7fafc")           # Light gray background
    BORDER_COLOR = HexColor("#e2e8f0")       # Border gray
    SUCCESS_COLOR = HexColor("#38a169")      # Green for high confidence
    WARNING_COLOR = HexColor("#d69e2e")      # Yellow for medium confidence
    ERROR_COLOR = HexColor("#e53e3e")        # Red for low confidence
    
    def __init__(self):
        """Initialize the cover sheet generator."""
        self.page_width, self.page_height = letter
        self.margin = 0.75 * inch
        self.content_width = self.page_width - (2 * self.margin)
        logger.debug("CoverSheetGenerator initialized")
    
    # =========================================================================
    # CLIENT COVER SHEET (Clean, Professional)
    # =========================================================================
    
    def create_client_cover_sheet(
        self,
        extraction_result: ExtractionResult,
        output_path: str,
        title: str = "Closing Summary",
        file_number: Optional[str] = None,
        overrides: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Create a clean, client-facing cover sheet PDF.
        
        This version is suitable for inclusion in client folders:
        - No confidence indicators
        - No extraction details
        - No page split information
        - Clean, professional layout
        
        Args:
            extraction_result: ExtractionResult from DocumentExtractor
            output_path: Path for output PDF file
            title: Title to display at top of cover sheet
            file_number: Optional file/case number to display
            overrides: Optional dict of field overrides to correct extracted values
        
        Returns:
            True if PDF created successfully, False otherwise
        
        Example:
            generator.create_client_cover_sheet(
                result,
                "client_cover.pdf",
                title="MAB Law - Closing Summary",
                file_number="2025-006",
                overrides={'borrower_name': 'JOHN DOE'}
            )
        """
        output_path = Path(output_path)
        
        try:
            # Merge extraction with overrides
            data = CoverSheetData.from_extraction(extraction_result, overrides)
            
            c = canvas.Canvas(str(output_path), pagesize=letter)
            
            # Current Y position (start from top)
            y = self.page_height - self.margin
            
            # Draw header
            y = self._draw_client_header(c, y, title, file_number)
            
            # Draw loan details (clean version)
            y = self._draw_client_loan_details(c, y, data)
            
            # Draw notes section
            y = self._draw_notes_section(c, y)
            
            # Save PDF
            c.save()
            
            logger.info(f"Client cover sheet created: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create client cover sheet: {e}")
            return False
    
    def _draw_client_header(
        self,
        c: canvas.Canvas,
        y: float,
        title: str,
        file_number: Optional[str]
    ) -> float:
        """Draw the header section for client cover sheet."""
        # Title
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 24)
        c.drawString(self.margin, y - 24, title)
        
        # File number (if provided)
        if file_number:
            c.setFont("Helvetica", 12)
            c.setFillColor(self.SECONDARY_COLOR)
            c.drawRightString(
                self.page_width - self.margin,
                y - 24,
                f"File #: {file_number}"
            )
        
        # Horizontal line
        y -= 45
        c.setStrokeColor(self.PRIMARY_COLOR)
        c.setLineWidth(2)
        c.line(self.margin, y, self.page_width - self.margin, y)
        
        return y - 30
    
    def _draw_client_loan_details(
        self,
        c: canvas.Canvas,
        y: float,
        data: CoverSheetData
    ) -> float:
        """Draw the loan details section for client cover sheet (no confidence)."""
        # Section title
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(self.margin, y, "LOAN DETAILS")
        y -= 25
        
        # Details box background
        box_height = 180
        c.setFillColor(self.LIGHT_BG)
        c.setStrokeColor(self.BORDER_COLOR)
        c.setLineWidth(1)
        c.roundRect(
            self.margin, y - box_height,
            self.content_width, box_height,
            10, fill=1, stroke=1
        )
        
        # Content padding
        content_x = self.margin + 20
        content_y = y - 30
        
        # Define fields to display
        fields = [
            ("Borrower", data.borrower_name),
            ("Property", data.property_address),
            ("Loan Amount", data.loan_amount),
            ("Lender", data.lender),
            ("Closing Date", data.closing_date),
        ]
        
        for label, value in fields:
            content_y = self._draw_client_field_row(c, content_x, content_y, label, value)
        
        return y - box_height - 30
    
    def _draw_client_field_row(
        self,
        c: canvas.Canvas,
        x: float,
        y: float,
        label: str,
        value: Optional[str]
    ) -> float:
        """Draw a single field row for client cover sheet (no confidence indicator)."""
        # Label
        c.setFillColor(self.SECONDARY_COLOR)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(x, y, f"{label}:")
        
        # Value
        value_x = x + 110
        c.setFillColor(black)
        c.setFont("Helvetica", 11)
        
        display_value = value if value else "—"
        if not value:
            c.setFillColor(gray)
        
        # Truncate long values
        max_chars = 55
        if len(display_value) > max_chars:
            display_value = display_value[:max_chars] + "..."
        
        c.drawString(value_x, y, display_value)
        
        return y - 28
    
    # =========================================================================
    # INTERNAL COVER SHEET (With Confidence, Splits, Details)
    # =========================================================================
    
    def create_cover_sheet(
        self,
        extraction_result: ExtractionResult,
        output_path: str,
        title: str = "Closing Summary",
        file_number: Optional[str] = None,
        split_details: Optional[Dict[str, int]] = None,
        overrides: Optional[Dict[str, str]] = None
    ) -> bool:
        """
        Create an internal cover sheet PDF with full details.
        
        This version includes:
        - Confidence indicators for each field
        - Page split information
        - Full extraction details
        
        Args:
            extraction_result: ExtractionResult from DocumentExtractor
            output_path: Path for output PDF file
            title: Title to display at top of cover sheet
            file_number: Optional file/case number to display
            split_details: Optional dict with page counts:
                - total_pages: Total pages in packet
                - letter_pages: Letter-sized pages
                - legal_pages: Legal-sized pages
                - other_pages: Other-sized pages
            overrides: Optional dict of field overrides to correct extracted values
        
        Returns:
            True if PDF created successfully, False otherwise
        
        Example:
            generator.create_cover_sheet(
                result,
                "internal_cover.pdf",
                title="MAB Law - Closing Summary",
                file_number="2025-006",
                split_details={'total_pages': 121, 'letter_pages': 98, ...},
                overrides={'borrower_name': 'JOHN DOE'}
            )
        """
        output_path = Path(output_path)
        
        try:
            # Merge extraction with overrides
            data = CoverSheetData.from_extraction(extraction_result, overrides)
            
            c = canvas.Canvas(str(output_path), pagesize=letter)
            
            # Current Y position (start from top)
            y = self.page_height - self.margin
            
            # Draw header
            y = self._draw_header(c, y, title, file_number)
            
            # Draw main content box with confidence
            y = self._draw_loan_details(c, y, extraction_result, data)
            
            # Draw split details if provided
            if split_details:
                y = self._draw_split_details(c, y, split_details)
            
            # Draw notes section
            y = self._draw_notes_section(c, y)
            
            # Save PDF
            c.save()
            
            logger.info(f"Cover sheet created: {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to create cover sheet: {e}")
            return False
    
    def _draw_header(
        self,
        c: canvas.Canvas,
        y: float,
        title: str,
        file_number: Optional[str]
    ) -> float:
        """Draw the header section."""
        # Title
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 24)
        c.drawString(self.margin, y - 24, title)
        
        # File number (if provided)
        if file_number:
            c.setFont("Helvetica", 12)
            c.setFillColor(self.SECONDARY_COLOR)
            c.drawRightString(
                self.page_width - self.margin,
                y - 24,
                f"File #: {file_number}"
            )
        
        # Subtitle with date
        y -= 40
        c.setFont("Helvetica", 10)
        c.setFillColor(gray)
        generated_date = datetime.now().strftime("%B %d, %Y at %I:%M %p")
        c.drawString(self.margin, y, f"Generated: {generated_date}")
        
        # Horizontal line
        y -= 15
        c.setStrokeColor(self.BORDER_COLOR)
        c.setLineWidth(2)
        c.line(self.margin, y, self.page_width - self.margin, y)
        
        return y - 20
    
    def _draw_loan_details(
        self,
        c: canvas.Canvas,
        y: float,
        result: ExtractionResult,
        data: CoverSheetData
    ) -> float:
        """Draw the main loan details section with confidence indicators."""
        # Section title
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(self.margin, y, "LOAN DETAILS")
        y -= 25
        
        # Details box background
        box_height = 200
        c.setFillColor(self.LIGHT_BG)
        c.setStrokeColor(self.BORDER_COLOR)
        c.setLineWidth(1)
        c.roundRect(
            self.margin, y - box_height,
            self.content_width, box_height,
            10, fill=1, stroke=1
        )
        
        # Content padding
        content_x = self.margin + 20
        content_y = y - 25
        
        # Define fields to display (using merged data but original confidence)
        fields = [
            ("Borrower Name", data.borrower_name, result.confidence.get('borrower_name', 0)),
            ("Property Address", data.property_address, result.confidence.get('property_address', 0)),
            ("Loan Amount", data.loan_amount, result.confidence.get('loan_amount', 0)),
            ("Lender", data.lender, result.confidence.get('lender', 0)),
            ("Closing Date", data.closing_date, result.confidence.get('closing_date', 0)),
        ]
        
        for label, value, confidence in fields:
            content_y = self._draw_field_row(c, content_x, content_y, label, value, confidence)
        
        return y - box_height - 20
    
    def _draw_field_row(
        self,
        c: canvas.Canvas,
        x: float,
        y: float,
        label: str,
        value: Optional[str],
        confidence: int
    ) -> float:
        """Draw a single field row with label, value, and confidence indicator."""
        # Label
        c.setFillColor(self.SECONDARY_COLOR)
        c.setFont("Helvetica-Bold", 11)
        c.drawString(x, y, f"{label}:")
        
        # Value
        value_x = x + 130
        c.setFillColor(black)
        c.setFont("Helvetica", 11)
        
        display_value = value if value else "Not extracted"
        if not value:
            c.setFillColor(gray)
            display_value = "— Not extracted —"
        
        # Truncate long values
        max_chars = 45
        if len(display_value) > max_chars:
            display_value = display_value[:max_chars] + "..."
        
        c.drawString(value_x, y, display_value)
        
        # Confidence indicator (small colored circle)
        indicator_x = self.page_width - self.margin - 40
        
        if confidence >= 90:
            color = self.SUCCESS_COLOR
        elif confidence >= 70:
            color = self.WARNING_COLOR
        elif confidence > 0:
            color = self.ERROR_COLOR
        else:
            color = gray
        
        c.setFillColor(color)
        c.circle(indicator_x, y + 3, 5, fill=1, stroke=0)
        
        # Confidence percentage
        c.setFillColor(gray)
        c.setFont("Helvetica", 9)
        if confidence > 0:
            c.drawString(indicator_x + 10, y, f"{confidence}%")
        
        return y - 32
    
    def _draw_split_details(
        self,
        c: canvas.Canvas,
        y: float,
        split_details: Dict[str, int]
    ) -> float:
        """Draw the PDF split details section."""
        # Section title
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 14)
        c.drawString(self.margin, y, "DOCUMENT SUMMARY")
        y -= 25
        
        # Details box
        box_height = 70
        c.setFillColor(self.LIGHT_BG)
        c.setStrokeColor(self.BORDER_COLOR)
        c.setLineWidth(1)
        c.roundRect(
            self.margin, y - box_height,
            self.content_width, box_height,
            10, fill=1, stroke=1
        )
        
        # Get values
        total = split_details.get('total_pages', 0)
        letter_pages = split_details.get('letter_pages', 0)
        legal_pages = split_details.get('legal_pages', 0)
        other_pages = split_details.get('other_pages', 0)
        
        # Draw page counts in a row
        content_y = y - 35
        box_width = (self.content_width - 40) / 4
        start_x = self.margin + 20
        
        # Total Pages
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 24)
        c.drawCentredString(start_x + box_width/2, content_y, str(total))
        c.setFont("Helvetica", 10)
        c.setFillColor(gray)
        c.drawCentredString(start_x + box_width/2, content_y - 18, "Total Pages")
        
        # Letter Pages
        start_x += box_width
        c.setFillColor(self.SUCCESS_COLOR)
        c.setFont("Helvetica-Bold", 24)
        c.drawCentredString(start_x + box_width/2, content_y, str(letter_pages))
        c.setFont("Helvetica", 10)
        c.setFillColor(gray)
        c.drawCentredString(start_x + box_width/2, content_y - 18, "Letter")
        
        # Legal Pages
        start_x += box_width
        c.setFillColor(self.WARNING_COLOR)
        c.setFont("Helvetica-Bold", 24)
        c.drawCentredString(start_x + box_width/2, content_y, str(legal_pages))
        c.setFont("Helvetica", 10)
        c.setFillColor(gray)
        c.drawCentredString(start_x + box_width/2, content_y - 18, "Legal")
        
        # Other Pages
        start_x += box_width
        c.setFillColor(self.ERROR_COLOR if other_pages > 0 else gray)
        c.setFont("Helvetica-Bold", 24)
        c.drawCentredString(start_x + box_width/2, content_y, str(other_pages))
        c.setFont("Helvetica", 10)
        c.setFillColor(gray)
        c.drawCentredString(start_x + box_width/2, content_y - 18, "Other")
        
        return y - box_height - 20
    
    def _draw_notes_section(self, c: canvas.Canvas, y: float) -> float:
        """Draw the notes section with lines for writing."""
        # Section title
        c.setFillColor(self.PRIMARY_COLOR)
        c.setFont("Helvetica-Bold", 12)
        c.drawString(self.margin, y, "NOTES")
        y -= 15
        
        # Calculate remaining space for notes
        bottom_margin = self.margin + 20
        box_height = y - bottom_margin
        
        # Notes box
        c.setFillColor(white)
        c.setStrokeColor(self.BORDER_COLOR)
        c.roundRect(
            self.margin, y - box_height,
            self.content_width, box_height,
            8, fill=1, stroke=1
        )
        
        # Draw lines for writing
        c.setStrokeColor(HexColor("#e2e8f0"))
        c.setLineWidth(0.5)
        line_y = y - 25
        while line_y > y - box_height + 15:
            c.line(
                self.margin + 10, line_y,
                self.page_width - self.margin - 10, line_y
            )
            line_y -= 20
        
        return y - box_height - 20


def generate_cover_sheet_from_pdf(
    pdf_path: str,
    output_path: Optional[str] = None,
    title: str = "Closing Summary",
    file_number: Optional[str] = None,
    client_version: bool = False,
    overrides: Optional[Dict[str, str]] = None
) -> Optional[str]:
    """
    Convenience function to extract data and generate cover sheet in one step.
    
    Args:
        pdf_path: Path to the closing packet PDF
        output_path: Path for output cover sheet (default: same folder as input)
        title: Title for cover sheet
        file_number: Optional file number to display
        client_version: If True, generate client-facing version (no confidence/splits)
        overrides: Optional dict of field overrides to correct extracted values
    
    Returns:
        Path to generated cover sheet, or None if failed
    
    Example:
        # Internal version
        cover_path = generate_cover_sheet_from_pdf(
            "closing_packet.pdf",
            title="MAB Law - Closing Summary",
            file_number="2025-006"
        )
        
        # Client version with corrections
        cover_path = generate_cover_sheet_from_pdf(
            "closing_packet.pdf",
            client_version=True,
            overrides={'borrower_name': 'JOHN DOE'}
        )
    """
    try:
        from core.document_extractor import DocumentExtractor
    except ImportError:
        from document_extractor import DocumentExtractor
    
    pdf_path = Path(pdf_path)
    
    if not pdf_path.exists():
        logger.error(f"PDF not found: {pdf_path}")
        return None
    
    # Default output path
    if output_path is None:
        suffix = "_ClientCover.pdf" if client_version else "_CoverSheet.pdf"
        output_path = pdf_path.parent / f"{pdf_path.stem}{suffix}"
    
    # Extract data
    extractor = DocumentExtractor()
    result = extractor.extract_loan_data(str(pdf_path))
    
    if not result.success:
        logger.warning(f"Extraction failed or incomplete for {pdf_path.name}")
        # Still generate cover sheet to show what was found
    
    # Generate cover sheet
    generator = CoverSheetGenerator()
    
    if client_version:
        success = generator.create_client_cover_sheet(
            result,
            str(output_path),
            title=title,
            file_number=file_number,
            overrides=overrides
        )
    else:
        success = generator.create_cover_sheet(
            result,
            str(output_path),
            title=title,
            file_number=file_number,
            overrides=overrides
        )
    
    if success:
        return str(output_path)
    return None


if __name__ == "__main__":
    # Test with command line argument
    import sys
    
    if len(sys.argv) > 1:
        pdf_path = sys.argv[1]
        file_num = sys.argv[2] if len(sys.argv) > 2 else None
        client_flag = "--client" in sys.argv
        
        result = generate_cover_sheet_from_pdf(
            pdf_path,
            title="MAB Law - Closing Summary",
            file_number=file_num,
            client_version=client_flag
        )
        
        if result:
            print(f"✅ Cover sheet created: {result}")
        else:
            print("❌ Failed to create cover sheet")
    else:
        print("Usage: python cover_sheet_generator.py <pdf_path> [file_number] [--client]")
