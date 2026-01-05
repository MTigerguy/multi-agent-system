"""
Test script for Note document extraction.
Run from the closing_manager directory.

Usage:
    python test_note_extraction.py path/to/note.pdf
    
    Or with no arguments to use a test file.
"""

import sys
import logging
from pathlib import Path

# Setup logging to see what's happening
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Add the project root to path
sys.path.insert(0, str(Path(__file__).parent))

from core.document_extractor import DocumentExtractor


def test_note_extraction(pdf_path: str) -> None:
    """
    Test Note extraction on a PDF file.
    
    Args:
        pdf_path: Path to the PDF file to test
    """
    print("\n" + "=" * 60)
    print("NOTE DOCUMENT EXTRACTION TEST")
    print("=" * 60)
    
    pdf_path = Path(pdf_path)
    
    if not pdf_path.exists():
        print(f"\n❌ ERROR: File not found: {pdf_path}")
        return
    
    print(f"\n📄 Testing file: {pdf_path.name}")
    print(f"   Full path: {pdf_path}")
    
    # Initialize extractor
    extractor = DocumentExtractor(chunk_size=10)
    
    # First do a quick scan
    print("\n--- QUICK SCAN ---")
    scan_result = extractor.quick_scan(str(pdf_path))
    print(f"Total pages: {scan_result['total_pages']}")
    print(f"Has Closing Disclosure: {scan_result['has_closing_disclosure']} (page {scan_result['cd_page']})")
    print(f"Has Note: {scan_result['has_note']} (page {scan_result['note_page']})")
    print(f"Has URLA: {scan_result['has_urla']} (page {scan_result['urla_page']})")
    
    # Now do full extraction
    print("\n--- FULL EXTRACTION ---")
    result = extractor.extract_loan_data(str(pdf_path))
    
    print(f"\nSuccess: {result.success}")
    print(f"Document Type: {result.document_type}")
    print(f"Document Page: {result.document_page}")
    
    print("\n--- EXTRACTED FIELDS ---")
    
    fields = [
        ('Borrower Name', result.borrower_name, result.confidence.get('borrower_name', 0)),
        ('Property Address', result.property_address, result.confidence.get('property_address', 0)),
        ('Loan Amount', result.loan_amount, result.confidence.get('loan_amount', 0)),
        ('Lender', result.lender, result.confidence.get('lender', 0)),
        ('Closing Date', result.closing_date, result.confidence.get('closing_date', 0)),
    ]
    
    for field_name, value, confidence in fields:
        if value:
            status = "✅"
        else:
            status = "❌"
        print(f"{status} {field_name}: {value or 'NOT FOUND'} (confidence: {confidence}%)")
    
    # Show raw text sample for debugging
    if result.raw_text:
        print("\n--- RAW TEXT SAMPLE (first 300 chars) ---")
        print(result.raw_text[:300])
    
    print("\n" + "=" * 60)
    print("TEST COMPLETE")
    print("=" * 60)


def main():
    """Main entry point."""
    if len(sys.argv) > 1:
        # Use provided PDF path
        pdf_path = sys.argv[1]
    else:
        # Default test path - user should update this
        print("\nNo PDF path provided.")
        print("Usage: python test_note_extraction.py path/to/note.pdf")
        print("\nEnter the path to a Note PDF to test:")
        pdf_path = input("> ").strip().strip('"')
        
        if not pdf_path:
            print("No path provided. Exiting.")
            return
    
    test_note_extraction(pdf_path)


if __name__ == "__main__":
    main()
