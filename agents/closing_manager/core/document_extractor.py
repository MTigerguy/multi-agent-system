"""
Module: document_extractor.py
Purpose: Extract key data from loan documents (URLA, Closing Disclosure, Note)
Created: 2025-01-22
Modified: 2025-12-13
Dependencies: pdfplumber, pypdf, re, logging

Usage:
    from core.document_extractor import DocumentExtractor
    
    extractor = DocumentExtractor()
    result = extractor.extract_loan_data("closing_packet.pdf")
    
    if result['success']:
        print(f"Borrower: {result['borrower_name']}")
        print(f"Property: {result['property_address']}")
        print(f"Loan Amount: {result['loan_amount']}")
        print(f"Lender: {result['lender']}")
        print(f"Closing Date: {result['closing_date']}")

Notes:
    - Scans PDF in chunks (default 10 pages) to find key documents
    - Priority: Closing Disclosure > Note > URLA
    - Returns confidence scores for each extracted field
    - Fields may be None if not found
"""

import logging
import re
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field

import pdfplumber
from pypdf import PdfReader

logger = logging.getLogger(__name__)


# Words that should NOT appear in a valid borrower name
INVALID_NAME_WORDS = {
    'TO', 'FROM', 'SELLER', 'BUYER', 'BORROWER', 'LENDER',
    'THE', 'AND', 'FOR', 'PAID', 'CREDIT', 'DEBIT',
    'TOTAL', 'AMOUNT', 'BALANCE', 'PAYMENT', 'CLOSING',
    'LOAN', 'PROPERTY', 'TRANSACTION', 'INFORMATION',
    'BANK', 'LLC', 'INC', 'CORP', 'COMPANY', 'TRUST',
    'SERVICES', 'MORTGAGE', 'TITLE', 'ESCROW', 'CASH',
    'PAYOFF', 'PAYOFFS', 'PAYMENTS', 'OTHER', 'COSTS'
}


@dataclass
class ExtractionResult:
    """
    Container for extracted loan data.
    
    Attributes:
        success: Whether extraction found any data
        document_type: Type of document found (Closing Disclosure, Note, URLA, None)
        document_page: Page number where document was found
        borrower_name: Extracted borrower name
        property_address: Extracted property address
        loan_amount: Extracted loan amount (as string with $)
        lender: Extracted lender name
        closing_date: Extracted closing/signing date
        confidence: Dict of confidence scores (0-100) per field
        raw_text: First few hundred chars of matched document (for debugging)
    """
    success: bool = False
    document_type: Optional[str] = None
    document_page: Optional[int] = None
    borrower_name: Optional[str] = None
    property_address: Optional[str] = None
    loan_amount: Optional[str] = None
    lender: Optional[str] = None
    closing_date: Optional[str] = None
    confidence: Dict[str, int] = field(default_factory=dict)
    raw_text: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            'success': self.success,
            'document_type': self.document_type,
            'document_page': self.document_page,
            'borrower_name': self.borrower_name,
            'property_address': self.property_address,
            'loan_amount': self.loan_amount,
            'lender': self.lender,
            'closing_date': self.closing_date,
            'confidence': self.confidence,
            'raw_text': self.raw_text
        }


class DocumentExtractor:
    """
    Extract key loan data from PDF closing packets.
    
    Scans through large PDFs to find Closing Disclosure, Note, or URLA documents,
    then extracts borrower name, property address, loan amount, lender,
    and closing date.
    
    Attributes:
        chunk_size: Number of pages to scan at once (default 10)
    
    Methods:
        extract_loan_data: Main extraction method
        find_document: Locate key document in PDF
        extract_from_closing_disclosure: Extract from CD
        extract_from_note: Extract from promissory Note
        extract_from_urla: Extract from URLA
    """
    
    # Document identifier patterns
    # Note: Must be specific to avoid false positives (e.g., consent forms, closing worksheets)
    # The actual Closing Disclosure has very specific text that doesn't appear elsewhere
    CLOSING_DISCLOSURE_MARKERS = [
        "This form is a statement of final loan terms",
        "Compare this document to your Loan Estimate",
        "Projected Payments",  # Unique CD section header
    ]
    
    # Note (promissory note) markers - appears at beginning of document
    NOTE_MARKERS = [
        "BORROWER'S PROMISE TO PAY",
        "NOTE",  # Title at top
        "I promise to pay U.S.",
        "In return for a loan that I have received"
    ]
    
    URLA_MARKERS = [
        "Uniform Residential Loan Application",
        "Freddie Mac Form 65",
        "Fannie Mae Form 1003"
    ]
    
    def __init__(self, chunk_size: int = 10):
        """
        Initialize document extractor.
        
        Args:
            chunk_size: Number of pages to process at once when scanning
        """
        self.chunk_size = chunk_size
        logger.debug(f"DocumentExtractor initialized with chunk_size={chunk_size}")
    
    def extract_loan_data(self, pdf_path: str) -> ExtractionResult:
        """
        Extract key loan data from a PDF closing packet.
        
        Scans the PDF in chunks to find a Closing Disclosure, Note, or URLA,
        then extracts the key fields.
        
        Note: This works best with text-based PDFs. Scanned/image PDFs
        will require OCR which is not currently implemented.
        
        Args:
            pdf_path: Path to the PDF file
        
        Returns:
            ExtractionResult with extracted data and confidence scores
        """
        pdf_path = Path(pdf_path)
        result = ExtractionResult()
        
        if not pdf_path.exists():
            logger.error(f"PDF not found: {pdf_path}")
            return result
        
        try:
            # First check if PDF has extractable text
            reader = PdfReader(str(pdf_path))
            total_text_len = 0
            for i in range(min(5, len(reader.pages))):
                page_text = reader.pages[i].extract_text() or ""
                total_text_len += len(page_text)
            
            if total_text_len < 100:
                # PDF is likely scanned/image-based
                logger.warning(
                    f"PDF appears to be scanned/image-based (text length: {total_text_len}). "
                    f"Auto-extraction requires text-based PDFs or OCR."
                )
                result.raw_text = "SCANNED_PDF_NO_TEXT"
                return result
            
            # Find the key document
            doc_info = self._find_document(pdf_path)
            
            if not doc_info:
                logger.info(f"No Closing Disclosure, Note, or URLA found in {pdf_path.name}")
                return result
            
            doc_type, start_page = doc_info
            result.document_type = doc_type
            result.document_page = start_page
            
            logger.info(f"Found {doc_type} starting at page {start_page}")
            
            # Extract based on document type
            with pdfplumber.open(str(pdf_path)) as pdf:
                if doc_type == "Closing Disclosure":
                    # CD is typically 5 pages, but we mainly need page 1
                    end_page = min(start_page + 5, len(pdf.pages))
                    pages_text = self._extract_pages_text(pdf, start_page, end_page)
                    self._extract_from_closing_disclosure(pages_text, result)
                
                elif doc_type == "Note":
                    # Note is typically 3 pages
                    end_page = min(start_page + 3, len(pdf.pages))
                    pages_text = self._extract_pages_text(pdf, start_page, end_page)
                    self._extract_from_note(pages_text, result)
                    
                elif doc_type == "URLA":
                    # URLA is typically 9 pages, page 1 has most info
                    end_page = min(start_page + 9, len(pdf.pages))
                    pages_text = self._extract_pages_text(pdf, start_page, end_page)
                    self._extract_from_urla(pages_text, result)
            
            # Determine overall success
            result.success = any([
                result.borrower_name,
                result.property_address,
                result.loan_amount,
                result.lender,
                result.closing_date
            ])
            
            if result.borrower_name:
                logger.info(f"Extraction complete: borrower={result.borrower_name}")
            
            return result
            
        except Exception as e:
            logger.error(f"Failed to extract from {pdf_path}: {e}")
            return result
    
    def _find_document(self, pdf_path: Path) -> Optional[Tuple[str, int]]:
        """
        Find Closing Disclosure, Note, or URLA in the PDF.
        
        Scans in chunks, prioritizing Closing Disclosure > Note > URLA.
        
        Args:
            pdf_path: Path to PDF file
        
        Returns:
            Tuple of (document_type, page_number) or None
        """
        try:
            reader = PdfReader(str(pdf_path))
            total_pages = len(reader.pages)
            
            logger.debug(f"Scanning {total_pages} pages for key documents")
            
            cd_location = None
            note_location = None
            urla_location = None
            
            # Scan in chunks
            for chunk_start in range(0, total_pages, self.chunk_size):
                chunk_end = min(chunk_start + self.chunk_size, total_pages)
                
                for page_num in range(chunk_start, chunk_end):
                    try:
                        page = reader.pages[page_num]
                        text = page.extract_text() or ""
                        text_upper = text.upper()
                        
                        # Check for Closing Disclosure (highest priority)
                        if cd_location is None:
                            for marker in self.CLOSING_DISCLOSURE_MARKERS:
                                if marker.upper() in text_upper:
                                    cd_location = page_num
                                    logger.debug(f"Found Closing Disclosure marker at page {page_num + 1}")
                                    break
                        
                        # Check for Note (second priority)
                        # Must match multiple markers to avoid false positives
                        if note_location is None:
                            note_score = 0
                            for marker in self.NOTE_MARKERS:
                                if marker.upper() in text_upper:
                                    note_score += 1
                            # Require at least 2 markers for confident Note detection
                            if note_score >= 2:
                                note_location = page_num
                                logger.debug(f"Found Note markers at page {page_num + 1} (score: {note_score})")
                        
                        # Check for URLA (lowest priority)
                        if urla_location is None:
                            for marker in self.URLA_MARKERS:
                                if marker.upper() in text_upper:
                                    urla_location = page_num
                                    logger.debug(f"Found URLA marker at page {page_num + 1}")
                                    break
                        
                        # If we found CD, we can stop (it's preferred)
                        if cd_location is not None:
                            return ("Closing Disclosure", cd_location)
                            
                    except Exception as e:
                        logger.warning(f"Error reading page {page_num}: {e}")
                        continue
                
                # Early exit if we found CD
                if cd_location is not None:
                    return ("Closing Disclosure", cd_location)
            
            # Return Note if found (but no CD)
            if note_location is not None:
                return ("Note", note_location)
            
            # Return URLA if found (but no CD or Note)
            if urla_location is not None:
                return ("URLA", urla_location)
            
            return None
            
        except Exception as e:
            logger.error(f"Error scanning PDF: {e}")
            return None
    
    def _extract_pages_text(
        self,
        pdf: pdfplumber.PDF,
        start_page: int,
        end_page: int
    ) -> str:
        """
        Extract text from a range of pages.
        
        Args:
            pdf: Open pdfplumber PDF object
            start_page: Start page (0-indexed)
            end_page: End page (exclusive)
        
        Returns:
            Combined text from all pages
        """
        text_parts = []
        for i in range(start_page, end_page):
            if i < len(pdf.pages):
                page_text = pdf.pages[i].extract_text() or ""
                text_parts.append(f"--- PAGE {i + 1} ---\n{page_text}")
        
        return "\n".join(text_parts)
    
    def _extract_from_closing_disclosure(
        self,
        text: str,
        result: ExtractionResult
    ) -> None:
        """
        Extract data from Closing Disclosure text.
        
        Args:
            text: Combined text from CD pages
            result: ExtractionResult to populate
        """
        result.raw_text = text[:500] if text else None
        
        # === BORROWER NAME ===
        # Look for name in Transaction Information section near top of page 1
        # The CD has a structured header with Borrower name near "Transaction Information"
        
        # CD format: "Borrower JUDITH HOFFMAN HOLLIDAY Loan Term" or "Borrower NAME\n1218 STREET"
        # Name is between "Borrower" and "Loan Term" or before address
        borrower_patterns = [
            # Name before "Loan Term" (most specific)
            r'Borrower\s+([A-Z][A-Z]+(?:\s+[A-Z])?(?:\s+[A-Z]+)+)\s+Loan\s+Term',
            # Name before street number on same line
            r'Borrower\s+([A-Z][A-Z]+(?:\s+[A-Z])?(?:\s+[A-Z]+)+)\s+\d+\s+[A-Z]',
            # Generic: Borrower followed by 2-4 capitalized words
            r'Borrower\s+([A-Z][A-Z]+(?:\s+[A-Z])?\s+[A-Z][A-Z]+(?:\s+[A-Z]+)?)',
        ]
        
        for pattern in borrower_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                name = self._clean_name(match.group(1))
                if self._is_valid_person_name(name):
                    result.borrower_name = name
                    result.confidence['borrower_name'] = 95
                    break
        
        # === PROPERTY ADDRESS ===
        # CD format: "Property 1218 CEDAR TERRACE" then "COLUMBIA, SC 29209" on separate line
        # Need to find street, then look for city/state/zip nearby
        
        street_match = re.search(
            r'Property\s+(\d+\s+[A-Z][A-Z\s]+(?:LOOP|ST|STREET|AVE|AVENUE|RD|ROAD|DR|DRIVE|LN|LANE|CT|COURT|WAY|BLVD|CIRCLE|CIR|PL|PLACE|TERRACE|TER))',
            text,
            re.IGNORECASE
        )
        
        if street_match:
            street = street_match.group(1).strip()
            # Look for city, state zip pattern nearby (within next 200 chars)
            remaining = text[street_match.end():street_match.end() + 200]
            city_state_match = re.search(
                r'([A-Z][A-Z]+)[,\s]+([A-Z]{2})\s+(\d{5}(?:-\d{4})?)',
                remaining
            )
            if city_state_match:
                city = city_state_match.group(1)
                state = city_state_match.group(2)
                zipcode = city_state_match.group(3)
                result.property_address = f"{street}, {city}, {state} {zipcode}"
                result.confidence['property_address'] = 95
            else:
                result.property_address = street
                result.confidence['property_address'] = 80
        
        # === LOAN AMOUNT ===
        # Look for "Loan Amount" followed by dollar amount
        loan_match = re.search(
            r'Loan\s+Amount\s+\$?([\d,]+(?:\.\d{2})?)',
            text,
            re.IGNORECASE
        )
        
        if loan_match:
            amount = loan_match.group(1).replace(',', '')
            try:
                result.loan_amount = f"${float(amount):,.2f}"
                result.confidence['loan_amount'] = 95
            except ValueError:
                pass
        
        # === LENDER ===
        # CD format: "Lender LOANDEPOT.COM, LLC\nSettlement Agent" - stop at newline or Settlement
        lender_patterns = [
            # Stop before Settlement (non-greedy)
            r'Lender\s+([A-Z][A-Z0-9\.,\s]+?(?:LLC|INC|CORP|BANK))\s*(?:\n|Settlement)',
            # Just capture up to LLC/INC/CORP/BANK
            r'Lender\s+([A-Z][A-Z0-9\.,\s]+?(?:LLC|INC|CORP|BANK))',
        ]
        
        for pattern in lender_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                lender = match.group(1).strip().rstrip(',')
                if lender and len(lender) > 2:
                    result.lender = lender
                    result.confidence['lender'] = 92
                    break
        
        # === CLOSING DATE ===
        # Look for "Closing Date" followed by date
        date_patterns = [
            r'Closing\s+Date\s+(\d{1,2}/\d{1,2}/\d{4})',
            r'Date\s+Issued\s+(\d{1,2}/\d{1,2}/\d{4})',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                result.closing_date = match.group(1)
                result.confidence['closing_date'] = 95
                break
    
    def _extract_from_note(self, text: str, result: ExtractionResult) -> None:
        """
        Extract data from promissory Note text.
        
        The Note document structure (based on sample):
        - Header: NOTE, Loan #, MIN number
        - Date at top left: DECEMBER 15, 2025
        - Property Address: 1218 CEDAR TERRACE, COLUMBIA, SC 29209 [Property Address]
        - Section 1: BORROWER'S PROMISE TO PAY - contains loan amount and lender
        - Last page: Signature block with "- BORROWER - NAME"
        
        Args:
            text: Combined text from Note pages
            result: ExtractionResult to populate
        """
        result.raw_text = text[:500] if text else None
        
        # === BORROWER NAME ===
        # Primary: Look for signature block "- BORROWER - NAME" pattern (last page)
        # Format: "- BORROWER - JUDITH HOFFMAN HOLLIDAY"
        borrower_patterns = [
            # Signature block format
            r'-\s*BORROWER\s*-\s*([A-Z][A-Z]+(?:\s+[A-Z]\.?)?\s+(?:[A-Z]+\s+)?[A-Z][A-Z]+)',
            # Alternative: BORROWER followed by name
            r'BORROWER[:\s]+([A-Z][A-Z]+(?:\s+[A-Z]\.?)?\s+(?:[A-Z]+\s+)?[A-Z][A-Z]+)',
        ]
        
        for pattern in borrower_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                name = self._clean_name(match.group(1))
                if self._is_valid_person_name(name):
                    result.borrower_name = name
                    result.confidence['borrower_name'] = 95
                    break
        
        # === PROPERTY ADDRESS ===
        # Note format: "1218 CEDAR TERRACE, COLUMBIA, SC 29209" followed by "[Property Address]"
        property_patterns = [
            # Full address before [Property Address] label
            r'(\d+\s+[A-Z][A-Z\s]+(?:LOOP|ST|STREET|AVE|AVENUE|RD|ROAD|DR|DRIVE|LN|LANE|CT|COURT|WAY|BLVD|CIRCLE|CIR|PL|PLACE|TERRACE|TER)[,\s]+[A-Z]+[,\s]+[A-Z]{2}\s+\d{5}(?:-\d{4})?)\s*\[Property\s*Address\]',
            # Address with Property Address label (more flexible)
            r'(\d+\s+[A-Z][A-Z\s,]+[A-Z]{2}\s+\d{5}(?:-\d{4})?)\s*\[Property',
            # Just street address
            r'(\d+\s+[A-Z][A-Z\s]+(?:LOOP|ST|STREET|AVE|AVENUE|RD|ROAD|DR|DRIVE|LN|LANE|CT|COURT|WAY|BLVD|TERRACE|TER)[,\s]+[A-Z]+[,\s]+[A-Z]{2}\s+\d{5})',
        ]
        
        for pattern in property_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                addr = self._clean_address(match.group(1))
                if addr and len(addr) > 10:
                    result.property_address = addr
                    result.confidence['property_address'] = 92
                    break
        
        # === LOAN AMOUNT ===
        # Note format: "I promise to pay U.S. $65,000.00" in BORROWER'S PROMISE TO PAY section
        loan_patterns = [
            # "I promise to pay U.S. $XX,XXX.XX"
            r'promise\s+to\s+pay\s+U\.?S\.?\s+\$?([\d,]+(?:\.\d{2})?)',
            # Parenthetical amount like "(this amount is called"
            r'\$([\d,]+(?:\.\d{2})?)\s*\(this\s+amount\s+is\s+called',
            # Generic "Principal" amount
            r'Principal["\']?,?\s*\)?,?\s*plus\s+interest.*?\$([\d,]+(?:\.\d{2})?)',
            # Fallback: any prominent dollar amount
            r'\$([\d]{2,3},[\d]{3}(?:\.\d{2})?)',
        ]
        
        for pattern in loan_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                amount = match.group(1).replace(',', '')
                try:
                    result.loan_amount = f"${float(amount):,.2f}"
                    result.confidence['loan_amount'] = 95
                    break
                except ValueError:
                    continue
        
        # === LENDER ===
        # Note format: "The Lender is LOANDEPOT.COM, LLC"
        lender_patterns = [
            # "The Lender is COMPANY, LLC." - stop at period or next sentence
            r'The\s+Lender\s+is\s+([A-Z][A-Z0-9\.]+(?:\s*,\s*)?(?:LLC|INC|CORP|BANK))\.?',
            # "Lender" followed by company name
            r'Lender[:\s]+([A-Z][A-Z0-9\.\s,]+?(?:LLC|INC|CORP|BANK))',
            # Footer pattern: "COMPANY, LLC (NMLS"
            r'([A-Z][A-Z0-9\.\s,]+?(?:LLC|INC|CORP))\s*\(NMLS',
        ]
        
        for pattern in lender_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                lender = match.group(1).strip()
                # Remove trailing periods and clean up
                lender = lender.rstrip('.')
                lender = re.sub(r'\s+', ' ', lender).strip()
                if lender and len(lender) > 2:
                    result.lender = lender
                    result.confidence['lender'] = 92
                    break
        
        # === CLOSING DATE ===
        # Note format: "DECEMBER 15, 2025" at top left, or "[Date]" label
        # Also look for date in MM/DD/YYYY format
        date_patterns = [
            # Written month format: "DECEMBER 15, 2025"
            r'(JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER)\s+(\d{1,2}),?\s+(\d{4})',
            # Date near [Date] label
            r'(\d{1,2}/\d{1,2}/\d{4})\s*\[Date\]',
            # Standard date format
            r'(\d{1,2}/\d{1,2}/\d{4})',
        ]
        
        for pattern in date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                if len(match.groups()) == 3:
                    # Written month format - convert to MM/DD/YYYY
                    month_names = {
                        'JANUARY': '01', 'FEBRUARY': '02', 'MARCH': '03', 'APRIL': '04',
                        'MAY': '05', 'JUNE': '06', 'JULY': '07', 'AUGUST': '08',
                        'SEPTEMBER': '09', 'OCTOBER': '10', 'NOVEMBER': '11', 'DECEMBER': '12'
                    }
                    month = month_names.get(match.group(1).upper(), '01')
                    day = match.group(2).zfill(2)
                    year = match.group(3)
                    result.closing_date = f"{month}/{day}/{year}"
                else:
                    result.closing_date = match.group(1)
                result.confidence['closing_date'] = 90
                break
    
    def _extract_from_urla(self, text: str, result: ExtractionResult) -> None:
        """
        Extract data from URLA text.
        
        Args:
            text: Combined text from URLA pages
            result: ExtractionResult to populate
        """
        result.raw_text = text[:500] if text else None
        
        # === BORROWER NAME ===
        # URLA has "Name (First, Middle, Last, Suffix)" followed by the name
        name_match = re.search(
            r'Name\s*\(First,\s*Middle,\s*Last,\s*Suffix\)\s*([A-Z][A-Z]+(?:\s+[A-Z]\.?)?\s+[A-Z][A-Z]+)',
            text,
            re.IGNORECASE
        )
        
        if name_match:
            name = self._clean_name(name_match.group(1))
            if self._is_valid_person_name(name):
                result.borrower_name = name
                result.confidence['borrower_name'] = 90
        
        # === PROPERTY ADDRESS ===
        # Try to build address from Street, City, State, ZIP fields
        street_match = re.search(r'Street\s+(\d+\s+[A-Z][A-Z\s]+?)(?:\s+Unit|\s+City|State|$)', text, re.IGNORECASE)
        city_match = re.search(r'City\s+([A-Z][A-Z]+)', text, re.IGNORECASE)
        state_match = re.search(r'State\s+([A-Z]{2})', text, re.IGNORECASE)
        zip_match = re.search(r'ZIP\s+(\d{5}(?:-\d{4})?)', text, re.IGNORECASE)
        
        if street_match:
            parts = [self._clean_address(street_match.group(1))]
            if city_match:
                parts.append(city_match.group(1))
            if state_match:
                parts.append(state_match.group(1))
            if zip_match:
                parts.append(zip_match.group(1))
            
            if len(parts) >= 2:
                result.property_address = ", ".join(parts)
                result.confidence['property_address'] = 80
        
        # === LOAN AMOUNT ===
        loan_match = re.search(
            r'Loan\s+Amount\s*\$?\s*([\d,]+(?:\.\d{2})?)',
            text,
            re.IGNORECASE
        )
        
        if loan_match:
            amount = loan_match.group(1).replace(',', '')
            try:
                result.loan_amount = f"${float(amount):,.2f}"
                result.confidence['loan_amount'] = 85
            except ValueError:
                pass
        
        # === LENDER ===
        lender_match = re.search(
            r'Loan\s+Originator\s+Organization\s+Name\s+([A-Z][A-Z0-9\s,\.]+)',
            text,
            re.IGNORECASE
        )
        
        if lender_match:
            lender = self._clean_name(lender_match.group(1))
            if lender and len(lender) > 2:
                result.lender = lender
                result.confidence['lender'] = 80
        
        # === DATE ===
        date_match = re.search(r'Date\s*\(mm/dd/yyyy\)\s*(\d{1,2}/\d{1,2}/\d{4})', text)
        if date_match:
            result.closing_date = date_match.group(1)
            result.confidence['closing_date'] = 80
    
    def _clean_name(self, name: str) -> str:
        """
        Clean extracted name string.
        
        Args:
            name: Raw extracted name
        
        Returns:
            Cleaned name
        """
        if not name:
            return ""
        
        # Remove extra whitespace
        name = " ".join(name.split())
        
        # Remove common trailing artifacts
        name = re.sub(
            r'\s+(Social|Date|SSN|Security|Street|City|Phone|Address|ZIP|State|\d+).*$',
            '',
            name,
            flags=re.IGNORECASE
        )
        
        # Remove leading transaction words
        name = re.sub(r'^(TO|FROM|THE|AND|FOR)\s+', '', name, flags=re.IGNORECASE)
        
        # Remove trailing transaction words
        name = re.sub(
            r'\s+(TO|FROM|THE|AND|FOR|SELLER|BUYER|BORROWER|LENDER)$',
            '',
            name,
            flags=re.IGNORECASE
        )
        
        # Limit length
        if len(name) > 50:
            name = name[:50]
        
        return name.strip()
    
    def _is_valid_person_name(self, name: str) -> bool:
        """
        Check if extracted text looks like a valid person name.
        
        Args:
            name: Potential name string
        
        Returns:
            True if it looks like a valid name
        """
        if not name or len(name) < 4:
            return False
        
        # Must have at least 2 words (first and last name)
        words = name.split()
        if len(words) < 2:
            return False
        
        name_words_upper = set(word.upper() for word in words)
        
        # If ANY word is in the invalid list, reject
        if name_words_upper.intersection(INVALID_NAME_WORDS):
            return False
        
        # First word should start with a letter
        if not words[0][0].isalpha():
            return False
        
        return True
    
    def _clean_address(self, address: str) -> str:
        """
        Clean extracted address string.
        
        Args:
            address: Raw extracted address
        
        Returns:
            Cleaned address
        """
        if not address:
            return ""
        
        # Remove extra whitespace
        address = " ".join(address.split())
        
        # Remove common trailing artifacts
        address = re.sub(
            r'\s+(Unit #|How Long|Housing|Loan|Country).*$',
            '',
            address,
            flags=re.IGNORECASE
        )
        
        # Limit length
        if len(address) > 100:
            address = address[:100]
        
        return address.strip()
    
    def quick_scan(self, pdf_path: str, max_pages: int = 20) -> Dict[str, Any]:
        """
        Quick scan to check if document contains key loan documents.
        
        Faster than full extraction, useful for validation.
        
        Args:
            pdf_path: Path to PDF
            max_pages: Maximum pages to scan
        
        Returns:
            Dict with has_cd, has_note, has_urla, total_pages
        """
        pdf_path = Path(pdf_path)
        result = {
            'has_closing_disclosure': False,
            'has_note': False,
            'has_urla': False,
            'total_pages': 0,
            'cd_page': None,
            'note_page': None,
            'urla_page': None
        }
        
        if not pdf_path.exists():
            return result
        
        try:
            reader = PdfReader(str(pdf_path))
            result['total_pages'] = len(reader.pages)
            
            pages_to_scan = min(max_pages, len(reader.pages))
            
            for i in range(pages_to_scan):
                text = reader.pages[i].extract_text() or ""
                text_upper = text.upper()
                
                if not result['has_closing_disclosure']:
                    # Must match actual CD content, not just the words "Closing Disclosure"
                    if "THIS FORM IS A STATEMENT OF FINAL LOAN TERMS" in text_upper:
                        result['has_closing_disclosure'] = True
                        result['cd_page'] = i + 1
                    elif "COMPARE THIS DOCUMENT TO YOUR LOAN ESTIMATE" in text_upper:
                        result['has_closing_disclosure'] = True
                        result['cd_page'] = i + 1
                    elif "PROJECTED PAYMENTS" in text_upper and "CLOSING DISCLOSURE" in text_upper:
                        result['has_closing_disclosure'] = True
                        result['cd_page'] = i + 1
                
                if not result['has_note']:
                    # Check for Note markers (need at least 2 for confidence)
                    note_score = 0
                    if "BORROWER'S PROMISE TO PAY" in text_upper:
                        note_score += 1
                    if "I PROMISE TO PAY U.S." in text_upper:
                        note_score += 1
                    if "IN RETURN FOR A LOAN" in text_upper:
                        note_score += 1
                    if note_score >= 2:
                        result['has_note'] = True
                        result['note_page'] = i + 1
                
                if not result['has_urla']:
                    if "UNIFORM RESIDENTIAL LOAN APPLICATION" in text_upper:
                        result['has_urla'] = True
                        result['urla_page'] = i + 1
                
                if result['has_closing_disclosure'] and result['has_note'] and result['has_urla']:
                    break
            
            return result
            
        except Exception as e:
            logger.error(f"Quick scan failed: {e}")
            return result
