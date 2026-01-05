"""
Module: content_extractor.py
Purpose: Extract text content from various file formats (Word, PDF, images)
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: pypdf, python-docx, pdfplumber, PIL

Usage:
    from core.content_extractor import ContentExtractor
    
    extractor = ContentExtractor()
    text = extractor.extract_text("document.pdf")
    text = extractor.extract_text("notes.docx")

Notes:
    - Supports PDF, DOCX, DOC, TXT, MD files
    - Images are returned as paths for embedding in notes
    - Falls back gracefully if extraction libraries are missing
"""

import logging
import re
from pathlib import Path
from typing import Optional, Tuple, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class FileType(Enum):
    """Supported file types for extraction."""
    PDF = "pdf"
    DOCX = "docx"
    DOC = "doc"
    TXT = "txt"
    MARKDOWN = "md"
    IMAGE = "image"
    UNSUPPORTED = "unsupported"


@dataclass
class ExtractionResult:
    """
    Result of content extraction.
    
    Attributes:
        success: Whether extraction succeeded
        content: Extracted text content
        file_type: Type of file that was processed
        error: Error message if extraction failed
        metadata: Additional metadata (page count, etc.)
    """
    success: bool
    content: str
    file_type: FileType
    error: Optional[str] = None
    metadata: Optional[dict] = None


class ContentExtractor:
    """
    Extracts text content from various document formats.
    
    Supports PDF, Word documents, text files, and markdown.
    Handles images by returning reference paths for embedding.
    
    Attributes:
        image_extensions: Set of recognized image file extensions
        text_extensions: Set of recognized text file extensions
    """
    
    IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.tiff', '.tif'}
    TEXT_EXTENSIONS = {'.txt', '.md', '.markdown', '.text'}
    
    def __init__(self):
        """Initialize ContentExtractor and check available libraries."""
        self._check_dependencies()
    
    def _check_dependencies(self) -> dict:
        """
        Check which extraction libraries are available.
        
        Returns:
            Dict of library availability: {library_name: bool}
        """
        self.available_libs = {
            'pypdf': False,
            'pdfplumber': False,
            'docx': False,
        }
        
        try:
            import pypdf
            self.available_libs['pypdf'] = True
        except ImportError:
            logger.warning("pypdf not installed - PDF extraction may be limited")
        
        try:
            import pdfplumber
            self.available_libs['pdfplumber'] = True
        except ImportError:
            logger.warning("pdfplumber not installed - PDF table extraction unavailable")
        
        try:
            import docx
            self.available_libs['docx'] = True
        except ImportError:
            logger.warning("python-docx not installed - DOCX extraction unavailable")
        
        return self.available_libs
    
    def get_file_type(self, file_path: Path | str) -> FileType:
        """
        Determine the file type from extension.
        
        Args:
            file_path: Path to the file
        
        Returns:
            FileType enum value
        """
        path = Path(file_path)
        ext = path.suffix.lower()
        
        if ext == '.pdf':
            return FileType.PDF
        elif ext == '.docx':
            return FileType.DOCX
        elif ext == '.doc':
            return FileType.DOC
        elif ext in self.TEXT_EXTENSIONS:
            return FileType.TXT if ext == '.txt' else FileType.MARKDOWN
        elif ext in self.IMAGE_EXTENSIONS:
            return FileType.IMAGE
        else:
            return FileType.UNSUPPORTED
    
    def extract_text(self, file_path: Path | str) -> ExtractionResult:
        """
        Extract text from a file based on its type.
        
        Args:
            file_path: Path to the file to extract from
        
        Returns:
            ExtractionResult with extracted content or error
        
        Example:
            result = extractor.extract_text("lecture_notes.pdf")
            if result.success:
                print(result.content)
            else:
                print(f"Error: {result.error}")
        """
        path = Path(file_path)
        
        if not path.exists():
            return ExtractionResult(
                success=False,
                content="",
                file_type=FileType.UNSUPPORTED,
                error=f"File not found: {path}"
            )
        
        file_type = self.get_file_type(path)
        
        extraction_methods = {
            FileType.PDF: self._extract_from_pdf,
            FileType.DOCX: self._extract_from_docx,
            FileType.DOC: self._extract_from_doc,
            FileType.TXT: self._extract_from_text,
            FileType.MARKDOWN: self._extract_from_text,
            FileType.IMAGE: self._handle_image,
        }
        
        method = extraction_methods.get(file_type)
        
        if method is None:
            return ExtractionResult(
                success=False,
                content="",
                file_type=file_type,
                error=f"Unsupported file type: {path.suffix}"
            )
        
        try:
            return method(path)
        except Exception as e:
            logger.error(f"Extraction failed for {path}: {e}")
            return ExtractionResult(
                success=False,
                content="",
                file_type=file_type,
                error=str(e)
            )
    
    def _extract_from_pdf(self, file_path: Path) -> ExtractionResult:
        """
        Extract text from a PDF file.
        
        Uses pdfplumber for better table handling, falls back to pypdf.
        
        Args:
            file_path: Path to PDF file
        
        Returns:
            ExtractionResult with extracted text
        """
        text_parts = []
        page_count = 0
        
        # Try pdfplumber first (better for tables)
        if self.available_libs['pdfplumber']:
            try:
                import pdfplumber
                
                with pdfplumber.open(file_path) as pdf:
                    page_count = len(pdf.pages)
                    
                    for page in pdf.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text_parts.append(page_text)
                
                if text_parts:
                    return ExtractionResult(
                        success=True,
                        content='\n\n'.join(text_parts),
                        file_type=FileType.PDF,
                        metadata={'page_count': page_count, 'method': 'pdfplumber'}
                    )
            
            except Exception as e:
                logger.debug(f"pdfplumber failed, trying pypdf: {e}")
        
        # Fall back to pypdf
        if self.available_libs['pypdf']:
            try:
                import pypdf
                
                with open(file_path, 'rb') as f:
                    reader = pypdf.PdfReader(f)
                    page_count = len(reader.pages)
                    
                    for page in reader.pages:
                        page_text = page.extract_text()
                        if page_text:
                            text_parts.append(page_text)
                
                if text_parts:
                    return ExtractionResult(
                        success=True,
                        content='\n\n'.join(text_parts),
                        file_type=FileType.PDF,
                        metadata={'page_count': page_count, 'method': 'pypdf'}
                    )
            
            except Exception as e:
                logger.error(f"pypdf extraction failed: {e}")
                return ExtractionResult(
                    success=False,
                    content="",
                    file_type=FileType.PDF,
                    error=f"PDF extraction failed: {e}"
                )
        
        return ExtractionResult(
            success=False,
            content="",
            file_type=FileType.PDF,
            error="No PDF extraction library available. Install pypdf or pdfplumber."
        )
    
    def _extract_from_docx(self, file_path: Path) -> ExtractionResult:
        """
        Extract text from a Word DOCX file.
        
        Args:
            file_path: Path to DOCX file
        
        Returns:
            ExtractionResult with extracted text
        """
        if not self.available_libs['docx']:
            return ExtractionResult(
                success=False,
                content="",
                file_type=FileType.DOCX,
                error="python-docx not installed. Run: pip install python-docx"
            )
        
        try:
            import docx
            
            doc = docx.Document(file_path)
            text_parts = []
            
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)
            
            # Also extract text from tables
            for table in doc.tables:
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        text_parts.append(' | '.join(row_text))
            
            return ExtractionResult(
                success=True,
                content='\n\n'.join(text_parts),
                file_type=FileType.DOCX,
                metadata={'paragraph_count': len(doc.paragraphs), 'table_count': len(doc.tables)}
            )
        
        except Exception as e:
            logger.error(f"DOCX extraction failed: {e}")
            return ExtractionResult(
                success=False,
                content="",
                file_type=FileType.DOCX,
                error=f"DOCX extraction failed: {e}"
            )
    
    def _extract_from_doc(self, file_path: Path) -> ExtractionResult:
        """
        Handle old .doc format files.
        
        Args:
            file_path: Path to DOC file
        
        Returns:
            ExtractionResult with error (old format not supported)
        """
        return ExtractionResult(
            success=False,
            content="",
            file_type=FileType.DOC,
            error="Old .doc format not directly supported. Please convert to .docx or save as PDF."
        )
    
    def _extract_from_text(self, file_path: Path) -> ExtractionResult:
        """
        Extract text from plain text or markdown files.
        
        Args:
            file_path: Path to text file
        
        Returns:
            ExtractionResult with file contents
        """
        try:
            # Try UTF-8 first, then fall back to other encodings
            encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']
            
            content = None
            used_encoding = None
            
            for encoding in encodings:
                try:
                    content = file_path.read_text(encoding=encoding)
                    used_encoding = encoding
                    break
                except UnicodeDecodeError:
                    continue
            
            if content is None:
                return ExtractionResult(
                    success=False,
                    content="",
                    file_type=FileType.TXT,
                    error="Could not decode file with any supported encoding"
                )
            
            return ExtractionResult(
                success=True,
                content=content,
                file_type=FileType.TXT if file_path.suffix == '.txt' else FileType.MARKDOWN,
                metadata={'encoding': used_encoding, 'char_count': len(content)}
            )
        
        except Exception as e:
            return ExtractionResult(
                success=False,
                content="",
                file_type=FileType.TXT,
                error=f"Text extraction failed: {e}"
            )
    
    def _handle_image(self, file_path: Path) -> ExtractionResult:
        """
        Handle image files by returning a markdown reference.
        
        Images are not OCR'd but returned as references for embedding.
        
        Args:
            file_path: Path to image file
        
        Returns:
            ExtractionResult with markdown image reference
        """
        # Return a markdown image reference
        # The actual image can be copied to notes folder if needed
        markdown_ref = f"![Image: {file_path.name}]({file_path.absolute()})"
        
        return ExtractionResult(
            success=True,
            content=markdown_ref,
            file_type=FileType.IMAGE,
            metadata={
                'original_path': str(file_path.absolute()),
                'filename': file_path.name,
                'is_image_reference': True
            }
        )
    
    def extract_preview(self, file_path: Path | str, max_chars: int = 500) -> str:
        """
        Extract a preview/snippet of content for display.
        
        Args:
            file_path: Path to file
            max_chars: Maximum characters to return
        
        Returns:
            Preview string (truncated if necessary)
        """
        result = self.extract_text(file_path)
        
        if not result.success:
            return f"[Could not preview: {result.error}]"
        
        content = result.content.strip()
        
        if len(content) <= max_chars:
            return content
        
        # Truncate at word boundary
        truncated = content[:max_chars]
        last_space = truncated.rfind(' ')
        
        if last_space > max_chars * 0.8:
            truncated = truncated[:last_space]
        
        return truncated + "..."
    
    def get_supported_extensions(self) -> List[str]:
        """
        Get list of supported file extensions.
        
        Returns:
            List of extension strings (e.g., ['.pdf', '.docx', ...])
        """
        extensions = ['.pdf', '.docx', '.txt', '.md', '.markdown']
        extensions.extend(self.IMAGE_EXTENSIONS)
        return extensions
    
    def is_supported(self, file_path: Path | str) -> bool:
        """
        Check if a file type is supported for extraction.
        
        Args:
            file_path: Path to check
        
        Returns:
            True if file type is supported
        """
        return self.get_file_type(file_path) != FileType.UNSUPPORTED
    
    def clean_extracted_text(self, text: str) -> str:
        """
        Clean up extracted text by removing artifacts.
        
        Args:
            text: Raw extracted text
        
        Returns:
            Cleaned text
        """
        if not text:
            return ""
        
        # Remove excessive whitespace
        text = re.sub(r'\n{3,}', '\n\n', text)
        text = re.sub(r' {2,}', ' ', text)
        
        # Remove common PDF artifacts
        text = re.sub(r'\f', '\n', text)  # Form feeds
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', '', text)  # Control characters
        
        # Clean up hyphenation at line breaks (common in PDFs)
        text = re.sub(r'-\n(\w)', r'\1', text)
        
        return text.strip()
