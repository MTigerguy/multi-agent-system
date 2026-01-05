"""
Module: pdf_analyzer.py
Purpose: Extract text from PDF files to identify course codes and keywords
Created: 2024-01-22
Modified: 2024-01-22
Dependencies: PyPDF2, pdfplumber, logging

Usage:
    analyzer = PDFAnalyzer(max_pages=3)
    text = analyzer.extract_text("document.pdf")
    
Notes:
    - Uses PyPDF2 as primary method, pdfplumber as fallback
    - Limits extraction to first N pages for performance
    - Handles encrypted and corrupted PDFs gracefully
"""

import logging
from pathlib import Path
from typing import Optional, List
import re

try:
    import PyPDF2
    PYPDF2_AVAILABLE = True
except ImportError:
    PYPDF2_AVAILABLE = False

try:
    import pdfplumber
    PDFPLUMBER_AVAILABLE = True
except ImportError:
    PDFPLUMBER_AVAILABLE = False

logger = logging.getLogger(__name__)


class PDFAnalyzer:
    """
    Extract and analyze text content from PDF files.
    
    Attributes:
        max_pages: Maximum number of pages to scan
        max_chars_per_page: Maximum characters to extract per page
        encoding: Text encoding to use
    """
    
    def __init__(
        self,
        max_pages: int = 3,
        max_chars_per_page: int = 2000,
        encoding: str = "utf-8"
    ):
        """
        Initialize PDF analyzer.
        
        Args:
            max_pages: Maximum pages to scan (default: 3)
            max_chars_per_page: Max chars per page (default: 2000)
            encoding: Text encoding (default: utf-8)
        """
        self.max_pages = max_pages
        self.max_chars_per_page = max_chars_per_page
        self.encoding = encoding
        
        if not PYPDF2_AVAILABLE and not PDFPLUMBER_AVAILABLE:
            logger.warning("No PDF libraries available. PDF analysis disabled.")
    
    def extract_text(self, pdf_path: Path) -> Optional[str]:
        """
        Extract text from PDF file using available methods.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted text or None if extraction fails
            
        Raises:
            None - errors are logged and None is returned
            
        Example:
            >>> analyzer = PDFAnalyzer()
            >>> text = analyzer.extract_text(Path("syllabus.pdf"))
            >>> if text:
            ...     print(f"Extracted {len(text)} characters")
        """
        if not pdf_path.exists():
            logger.error(f"PDF file not found: {pdf_path}")
            return None
        
        if not pdf_path.suffix.lower() == '.pdf':
            logger.warning(f"File is not a PDF: {pdf_path}")
            return None
        
        # Try PyPDF2 first (faster)
        if PYPDF2_AVAILABLE:
            text = self._extract_with_pypdf2(pdf_path)
            if text:
                return text
        
        # Fallback to pdfplumber (more reliable)
        if PDFPLUMBER_AVAILABLE:
            text = self._extract_with_pdfplumber(pdf_path)
            if text:
                return text
        
        logger.warning(f"Could not extract text from: {pdf_path}")
        return None
    
    def _extract_with_pypdf2(self, pdf_path: Path) -> Optional[str]:
        """
        Extract text using PyPDF2 library.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted text or None
        """
        try:
            with open(pdf_path, 'rb') as file:
                reader = PyPDF2.PdfReader(file)
                
                # Check if PDF is encrypted
                if reader.is_encrypted:
                    try:
                        reader.decrypt('')
                    except Exception as e:
                        logger.warning(f"Could not decrypt PDF {pdf_path}: {e}")
                        return None
                
                # Extract text from first N pages
                text_parts = []
                pages_to_scan = min(self.max_pages, len(reader.pages))
                
                for page_num in range(pages_to_scan):
                    try:
                        page = reader.pages[page_num]
                        page_text = page.extract_text()
                        
                        if page_text:
                            # Limit characters per page
                            truncated = page_text[:self.max_chars_per_page]
                            text_parts.append(truncated)
                    
                    except Exception as e:
                        logger.debug(f"Error extracting page {page_num}: {e}")
                        continue
                
                if text_parts:
                    full_text = '\n'.join(text_parts)
                    logger.debug(f"PyPDF2 extracted {len(full_text)} chars from {pdf_path.name}")
                    return full_text
                
        except Exception as e:
            logger.debug(f"PyPDF2 extraction failed for {pdf_path}: {e}")
        
        return None
    
    def _extract_with_pdfplumber(self, pdf_path: Path) -> Optional[str]:
        """
        Extract text using pdfplumber library (fallback method).
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Extracted text or None
        """
        try:
            with pdfplumber.open(pdf_path) as pdf:
                text_parts = []
                pages_to_scan = min(self.max_pages, len(pdf.pages))
                
                for page_num in range(pages_to_scan):
                    try:
                        page = pdf.pages[page_num]
                        page_text = page.extract_text()
                        
                        if page_text:
                            truncated = page_text[:self.max_chars_per_page]
                            text_parts.append(truncated)
                    
                    except Exception as e:
                        logger.debug(f"Error extracting page {page_num}: {e}")
                        continue
                
                if text_parts:
                    full_text = '\n'.join(text_parts)
                    logger.debug(f"pdfplumber extracted {len(full_text)} chars from {pdf_path.name}")
                    return full_text
        
        except Exception as e:
            logger.debug(f"pdfplumber extraction failed for {pdf_path}: {e}")
        
        return None
    
    def find_course_codes(self, text: str) -> List[str]:
        """
        Find course codes in extracted text.
        
        Args:
            text: Extracted PDF text
            
        Returns:
            List of found course codes
            
        Example:
            >>> analyzer = PDFAnalyzer()
            >>> codes = analyzer.find_course_codes("DMSB 711 - Strategic Management")
            >>> print(codes)
            ['DMSB 711', 'DMSB-711']
        """
        if not text:
            return []
        
        course_codes = []
        
        # Common patterns for course codes
        patterns = [
            r'\b([A-Z]{2,5})\s*(\d{3})\b',  # DMSB 711, BADM 790
            r'\b([A-Z]{2,5})-(\d{3})\b',    # DMSB-711
            r'\b([A-Z]{2,5})(\d{3})\b',     # DMSB711
        ]
        
        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                if len(match.groups()) == 2:
                    dept = match.group(1).upper()
                    number = match.group(2)
                    
                    # Add various formats
                    course_codes.append(f"{dept} {number}")
                    course_codes.append(f"{dept}-{number}")
                    course_codes.append(f"{dept}{number}")
        
        # Remove duplicates while preserving order
        seen = set()
        unique_codes = []
        for code in course_codes:
            if code.lower() not in seen:
                seen.add(code.lower())
                unique_codes.append(code)
        
        logger.debug(f"Found course codes: {unique_codes}")
        return unique_codes
    
    def find_keywords(self, text: str, keywords: List[str]) -> List[str]:
        """
        Find specific keywords in extracted text.
        
        Args:
            text: Extracted PDF text
            keywords: List of keywords to search for
            
        Returns:
            List of found keywords (original case from keyword list)
            
        Example:
            >>> analyzer = PDFAnalyzer()
            >>> found = analyzer.find_keywords(text, ["economics", "strategic"])
            >>> print(found)
            ['economics', 'strategic']
        """
        if not text or not keywords:
            return []
        
        text_lower = text.lower()
        found_keywords = []
        
        for keyword in keywords:
            keyword_lower = str(keyword).lower()
            
            # Use word boundaries for better matching
            pattern = r'\b' + re.escape(keyword_lower) + r'\b'
            
            if re.search(pattern, text_lower):
                found_keywords.append(keyword)
        
        logger.debug(f"Found keywords: {found_keywords}")
        return found_keywords
    
    def is_academic_document(self, text: str) -> bool:
        """
        Determine if document appears to be academic content.
        
        Args:
            text: Extracted PDF text
            
        Returns:
            True if document appears academic
            
        Example:
            >>> analyzer = PDFAnalyzer()
            >>> is_academic = analyzer.is_academic_document(extracted_text)
        """
        if not text:
            return False
        
        text_lower = text.lower()
        
        # Academic indicators
        academic_terms = [
            'syllabus', 'assignment', 'homework', 'lecture',
            'course', 'professor', 'instructor', 'semester',
            'exam', 'quiz', 'midterm', 'final', 'grade',
            'reading', 'textbook', 'chapter', 'week',
            'learning objectives', 'course description',
            'office hours', 'teaching assistant'
        ]
        
        # Count how many academic terms appear
        matches = sum(1 for term in academic_terms if term in text_lower)
        
        # If 3+ academic terms found, likely academic
        is_academic = matches >= 3
        
        logger.debug(f"Academic indicator count: {matches}, Is academic: {is_academic}")
        return is_academic


# Convenience function for quick text extraction
def extract_pdf_text(pdf_path: Path, max_pages: int = 3) -> Optional[str]:
    """
    Quick function to extract text from a PDF.
    
    Args:
        pdf_path: Path to PDF file
        max_pages: Maximum pages to scan
        
    Returns:
        Extracted text or None
        
    Example:
        >>> text = extract_pdf_text(Path("document.pdf"))
        >>> if text:
        ...     print("Successfully extracted text")
    """
    analyzer = PDFAnalyzer(max_pages=max_pages)
    return analyzer.extract_text(pdf_path)
