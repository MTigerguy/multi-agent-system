"""
Example Usage Script - Academic File Sorter
Demonstrates how to use the core modules to classify and sort files
"""

import yaml
from pathlib import Path
from core.file_classifier import FileClassifier
from core.sorter_engine import SorterEngine
from core.history_tracker import HistoryTracker
from core.course_manager import CourseManager

def example_1_classify_single_file():
    """Example 1: Classify a single file."""
    print("\n" + "=" * 60)
    print("Example 1: Classify a Single File")
    print("=" * 60)
    
    # Load configuration
    with open('data/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    # Create classifier
    classifier = FileClassifier(config)
    
    # Test with different filenames
    test_files = [
        "DMSB711_Syllabus.pdf",
        "Strategic_Management_Reading.pdf",
        "BADM790_Assignment.docx",
        "Economics_Chapter_5.pdf",
        "GA_Research_Proposal.pdf",
        "vacation_photo.jpg"
    ]
    
    print("\nClassification Results:")
    print("-" * 60)
    
    for filename in test_files:
        file_path = Path(filename)
        result = classifier.classify_file(file_path)
        
        print(f"\nFile: {filename}")
        print(f"  Course: {result.course_name or 'Unknown'}")
        print(f"  Confidence: {result.confidence}%")
        print(f"  Method: {result.method}")
        
        if result.confidence >= 80:
            print(f"  → Would auto-sort to: {result.course_name}")
        elif result.confidence >= 50:
            print(f"  → Would ask for confirmation")
        elif result.is_academic:
            print(f"  → Would go to: Unsorted Academic")
        else:
            print(f"  → Would go to: Personal/{result.fallback_category}")


def example_2_classify_batch():
    """Example 2: Classify multiple files at once."""
    print("\n" + "=" * 60)
    print("Example 2: Batch Classification")
    print("=" * 60)
    
    with open('data/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    classifier = FileClassifier(config)
    
    # Simulate batch of files
    test_files = [
        Path("DMSB711_Week1.pdf"),
        Path("DMSB711_Week2.pdf"),
        Path("DMSB713_Reading.pdf"),
        Path("BADM790_Lecture.pdf"),
        Path("Unknown_Document.pdf")
    ]
    
    results = classifier.classify_batch(test_files)
    
    # Separate by confidence level
    high_conf = [r for r in results if r.confidence >= 80]
    medium_conf = [r for r in results if 50 <= r.confidence < 80]
    low_conf = [r for r in results if r.confidence < 50]
    
    print(f"\nBatch Results:")
    print(f"  Total files: {len(results)}")
    print(f"  High confidence (≥80%): {len(high_conf)} files (auto-sort)")
    print(f"  Medium confidence (50-79%): {len(medium_conf)} files (ask user)")
    print(f"  Low confidence (<50%): {len(low_conf)} files (unsorted)")
    
    print("\nHigh Confidence Files (Auto-Sort):")
    for r in high_conf:
        print(f"  • {r.file_path.name} → {r.course_name} ({r.confidence}%)")


def example_3_sort_files():
    """Example 3: Actually move files to course folders."""
    print("\n" + "=" * 60)
    print("Example 3: Sort Files (Demo Mode)")
    print("=" * 60)
    
    with open('data/config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    classifier = FileClassifier(config)
    sorter = SorterEngine(config)
    
    # Simulate sorting a file
    # NOTE: This won't actually move files unless they exist
    
    test_file = Path("DMSB711_Example.pdf")
    
    print(f"\nSimulating sort of: {test_file.name}")
    
    # Classify
    result = classifier.classify_file(test_file)
    print(f"  Classification: {result.course_name} ({result.confidence}%)")
    
    if result.confidence >= 80 and result.course_name:
        # Build destination path
        base_path = Path(config['academic_base']).expanduser()
        semester = config['current_semester']
        dest_folder = base_path / semester / result.course_name
        
        print(f"  Would move to: {dest_folder}")
        print(f"  Full path: {dest_folder / test_file.name}")
        
        # In real use, you would do:
        # sort_result = sorter.sort_file(test_file, dest_folder)
        # if sort_result.success:
        #     print(f"  ✓ Sorted successfully")
    else:
        print(f"  Confidence too low for auto-sort")


def example_4_history_tracking():
    """Example 4: View operation history."""
    print("\n" + "=" * 60)
    print("Example 4: History Tracking")
    print("=" * 60)
    
    tracker = HistoryTracker(Path("data/history.db"))
    
    # Get recent operations
    recent = tracker.get_recent_operations(limit=10)
    
    print(f"\nRecent Operations: {len(recent)}")
    
    if recent:
        print("\nLast 10 operations:")
        for op in recent:
            status_icon = "✓" if op['status'] == 'success' else "✗"
            print(f"  {status_icon} {op['file_name']}")
            print(f"     → {op['course_name'] or 'Unknown'} ({op['classification_confidence']}%)")
            print(f"     {op['timestamp']}")
    else:
        print("  No operations recorded yet")
    
    # Get statistics
    stats = tracker.get_statistics(days=30)
    
    print(f"\nStatistics (Last 30 Days):")
    print(f"  Total operations: {stats.get('total_operations', 0)}")
    print(f"  Successful: {stats.get('successful', 0)}")
    print(f"  Failed: {stats.get('failed', 0)}")
    print(f"  Success rate: {stats.get('success_rate', 0):.1f}%")
    
    if stats.get('by_course'):
        print(f"\n  Files by Course:")
        for course_stat in stats['by_course'][:5]:  # Top 5
            print(f"    • {course_stat['course_name']}: {course_stat['count']} files")


def example_5_course_management():
    """Example 5: Manage course configuration."""
    print("\n" + "=" * 60)
    print("Example 5: Course Management")
    print("=" * 60)
    
    manager = CourseManager(Path("data/config.yaml"))
    
    # Get current semester
    current = manager.get_current_semester()
    print(f"\nCurrent Semester: {current}")
    
    # Get active courses
    courses = manager.get_active_courses()
    print(f"\nActive Courses: {len(courses)}")
    
    for course in courses:
        print(f"\n  • {course['folder_name']}")
        print(f"     Code: {course['course_code']}")
        print(f"     Keywords: {', '.join(str(k) for k in course['keywords'][:5])}")
    
    # Get specific setting
    threshold = manager.get_setting('classification', 'auto_sort_threshold', default=80)
    print(f"\nAuto-sort threshold: {threshold}%")
    print(f"(Files with confidence ≥ {threshold}% will be sorted automatically)")


def example_6_pdf_analysis():
    """Example 6: Analyze PDF content."""
    print("\n" + "=" * 60)
    print("Example 6: PDF Content Analysis")
    print("=" * 60)
    
    from core.pdf_analyzer import PDFAnalyzer
    
    analyzer = PDFAnalyzer(max_pages=3)
    
    print("\nPDF Analyzer Configuration:")
    print(f"  Max pages to scan: {analyzer.max_pages}")
    print(f"  Max chars per page: {analyzer.max_chars_per_page}")
    
    # Simulate PDF analysis
    test_text = """
    DMSB 711 - Global Strategic Management
    Professor John Porter
    Fall 2025 Syllabus
    
    Course Description:
    This course covers strategic management in global contexts...
    """
    
    print("\nAnalyzing sample text...")
    
    # Find course codes
    codes = analyzer.find_course_codes(test_text)
    print(f"  Course codes found: {codes}")
    
    # Check if academic
    is_academic = analyzer.is_academic_document(test_text)
    print(f"  Is academic document: {is_academic}")
    
    # Find keywords
    keywords = ['strategic', 'management', 'global', 'economics']
    found = analyzer.find_keywords(test_text, keywords)
    print(f"  Keywords found: {found}")


def main():
    """Run all examples."""
    print("\n" + "=" * 60)
    print("Academic File Sorter - Usage Examples")
    print("=" * 60)
    print("\nThis script demonstrates the core functionality.")
    print("All examples are safe - they won't modify your files.")
    
    try:
        example_1_classify_single_file()
        example_2_classify_batch()
        example_3_sort_files()
        example_4_history_tracking()
        example_5_course_management()
        example_6_pdf_analysis()
        
        print("\n" + "=" * 60)
        print("Examples Complete!")
        print("=" * 60)
        print("\nTo use the agent with real files:")
        print("  1. Put files in your Downloads folder")
        print("  2. Run: python main.py")
        print("  3. Review classifications and sort")
        print("\nSee QUICKSTART.md for more details.")
        print()
        
    except Exception as e:
        print(f"\n\nError running examples: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
