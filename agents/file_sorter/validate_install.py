"""
Validation Test Script for Academic File Sorter
Run this to verify installation and configuration
"""

import sys
from pathlib import Path

def print_header(text):
    """Print formatted header."""
    print("\n" + "=" * 60)
    print(f"  {text}")
    print("=" * 60)

def print_status(test_name, passed, message=""):
    """Print test status."""
    status = "✓ PASS" if passed else "✗ FAIL"
    print(f"{status:8} {test_name:30} {message}")

def main():
    """Run validation tests."""
    print_header("Academic File Sorter - Validation Tests")
    
    all_passed = True
    
    # Test 1: Python Version
    print("\n[Test 1] Python Version")
    version = sys.version_info
    is_valid = version.major == 3 and version.minor >= 11
    print_status("Python 3.11+", is_valid, f"Found: {version.major}.{version.minor}.{version.micro}")
    all_passed = all_passed and is_valid
    
    # Test 2: Required Directories
    print("\n[Test 2] Directory Structure")
    required_dirs = [
        Path("core"),
        Path("data"),
        Path("data/logs")
    ]
    for dir_path in required_dirs:
        exists = dir_path.exists() and dir_path.is_dir()
        print_status(f"Directory: {dir_path}", exists)
        all_passed = all_passed and exists
    
    # Test 3: Core Files
    print("\n[Test 3] Core Module Files")
    core_files = [
        "core/__init__.py",
        "core/file_classifier.py",
        "core/pdf_analyzer.py",
        "core/sorter_engine.py",
        "core/history_tracker.py",
        "core/course_manager.py"
    ]
    for file_path in core_files:
        path = Path(file_path)
        exists = path.exists() and path.is_file()
        print_status(f"File: {path.name}", exists)
        all_passed = all_passed and exists
    
    # Test 4: Configuration
    print("\n[Test 4] Configuration File")
    config_path = Path("data/config.yaml")
    config_exists = config_path.exists()
    print_status("Config file exists", config_exists, str(config_path))
    all_passed = all_passed and config_exists
    
    if config_exists:
        try:
            import yaml
            with open(config_path, 'r') as f:
                config = yaml.safe_load(f)
            
            has_semester = 'current_semester' in config
            print_status("Has current_semester", has_semester)
            all_passed = all_passed and has_semester
            
            has_semesters = 'semesters' in config and len(config.get('semesters', [])) > 0
            print_status("Has semester definitions", has_semesters)
            all_passed = all_passed and has_semesters
            
            if has_semesters:
                semester = config['semesters'][0]
                course_count = len(semester.get('courses', []))
                print_status("Courses configured", course_count > 0, f"Found: {course_count} courses")
                all_passed = all_passed and (course_count > 0)
        except Exception as e:
            print_status("Config parsing", False, str(e))
            all_passed = False
    
    # Test 5: Python Dependencies
    print("\n[Test 5] Python Dependencies")
    dependencies = {
        'PyQt6': 'PyQt6.QtWidgets',
        'PyYAML': 'yaml',
        'PyPDF2': 'PyPDF2',
        'pdfplumber': 'pdfplumber',
        'fuzzywuzzy': 'fuzzywuzzy'
    }
    
    for name, import_name in dependencies.items():
        try:
            __import__(import_name)
            print_status(name, True, "Installed")
        except ImportError:
            print_status(name, False, "NOT INSTALLED")
            all_passed = False
    
    # Test 6: Core Module Imports
    print("\n[Test 6] Core Module Imports")
    
    try:
        from core.file_classifier import FileClassifier
        print_status("FileClassifier", True)
    except Exception as e:
        print_status("FileClassifier", False, str(e))
        all_passed = False
    
    try:
        from core.pdf_analyzer import PDFAnalyzer
        print_status("PDFAnalyzer", True)
    except Exception as e:
        print_status("PDFAnalyzer", False, str(e))
        all_passed = False
    
    try:
        from core.sorter_engine import SorterEngine
        print_status("SorterEngine", True)
    except Exception as e:
        print_status("SorterEngine", False, str(e))
        all_passed = False
    
    try:
        from core.history_tracker import HistoryTracker
        print_status("HistoryTracker", True)
    except Exception as e:
        print_status("HistoryTracker", False, str(e))
        all_passed = False
    
    try:
        from core.course_manager import CourseManager
        print_status("CourseManager", True)
    except Exception as e:
        print_status("CourseManager", False, str(e))
        all_passed = False
    
    # Test 7: Quick Functional Test
    print("\n[Test 7] Functional Test")
    
    try:
        import yaml
        from core.file_classifier import FileClassifier
        #from pathlib import Path
        
        with open('data/config.yaml', 'r') as f:
            config = yaml.safe_load(f)
        
        classifier = FileClassifier(config)
        
        # Test classification of a dummy file
        test_file = Path("test_DMSB711_file.pdf")
        result = classifier.classify_file(test_file)
        
        functional = result is not None
        print_status("Classifier works", functional, f"Confidence: {result.confidence}%")
        
        if result.course_name:
            print(f"           Course detected: {result.course_name}")
    
    except Exception as e:
        print_status("Functional test", False, str(e))
        all_passed = False
    
    # Final Summary
    print_header("Validation Summary")
    
    if all_passed:
        print("\n✓ ALL TESTS PASSED!")
        print("\nThe Academic File Sorter is properly installed and configured.")
        print("\nNext steps:")
        print("  1. Review your configuration: data/config.yaml")
        print("  2. Run the application: python main.py")
        print("  3. See QUICKSTART.md for usage examples")
    else:
        print("\n✗ SOME TESTS FAILED")
        print("\nPlease address the failed tests above.")
        print("\nCommon fixes:")
        print("  - Install dependencies: pip install -r requirements.txt")
        print("  - Check file paths and directory structure")
        print("  - Verify config.yaml exists in data/ folder")
    
    print()
    return 0 if all_passed else 1

if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
