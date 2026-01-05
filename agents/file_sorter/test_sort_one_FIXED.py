"""
Sort ONE test file with proper path expansion
FIXED VERSION - Handles environment variables correctly
"""

from pathlib import Path
import yaml
import os
from core.file_classifier import FileClassifier
from core.sorter_engine import SorterEngine
from core.history_tracker import HistoryTracker

# Load config
with open('data/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# IMPORTANT: Expand environment variables in paths
def expand_path(path_str):
    """Expand environment variables like %USERPROFILE% in path strings."""
    if path_str:
        expanded = os.path.expandvars(path_str)
        return Path(expanded)
    return Path(path_str)

# Initialize
classifier = FileClassifier(config)
sorter = SorterEngine(config)
tracker = HistoryTracker(Path('data/history.db'))

# Test file
test_file = Path.home() / "Downloads" / "DMSB711_TestFile.txt"

if not test_file.exists():
    print(f"\n❌ Test file not found: {test_file}")
    print("\nCreate it with:")
    print('  cd C:\\Users\\mabro\\Downloads')
    print('  echo This is a test > DMSB711_TestFile.txt')
    print()
else:
    print(f"\n{'='*70}")
    print("SINGLE FILE SORT TEST (FIXED PATH EXPANSION)")
    print(f"{'='*70}\n")
    print(f"📄 File: {test_file.name}")
    print(f"   Location: {test_file}")
    
    # Classify
    result = classifier.classify_file(test_file)
    print(f"\n📊 Classification:")
    print(f"   Course: {result.course_name}")
    print(f"   Confidence: {result.confidence}%")
    print(f"   Method: {result.method}")
    
    if result.confidence >= 80 and result.course_name:
        # Build destination with proper path expansion
        base_path_str = config['academic_base']
        base_path = expand_path(base_path_str)  # ✅ This expands %USERPROFILE%
        
        semester = config['current_semester']
        dest_folder = base_path / semester / result.course_name
        
        print(f"\n📁 Destination:")
        print(f"   Base: {base_path}")
        print(f"   Semester: {semester}")
        print(f"   Course: {result.course_name}")
        print(f"   Full path: {dest_folder}")
        
        # Verify the destination looks correct
        if "%USERPROFILE%" in str(dest_folder) or "%userprofile%" in str(dest_folder).lower():
            print(f"\n❌ ERROR: Path still contains environment variable!")
            print(f"   The config needs to be fixed.")
            print(f"\n💡 Fix: Edit data/config.yaml line 10:")
            print(f"   Change: academic_base: \"%USERPROFILE%\\\\OneDrive\\\\Documents\"")
            print(f"   To:     academic_base: \"C:\\\\Users\\\\mabro\\\\OneDrive\\\\Documents\"")
        else:
            # Ask for confirmation
            print(f"\n{'='*70}")
            confirm = input("🤔 Move this test file? (yes/no): ")
            
            if confirm.lower() in ['yes', 'y']:
                # Sort the file
                sort_result = sorter.sort_file(test_file, dest_folder)
                
                if sort_result.success:
                    print(f"\n✅ SUCCESS!")
                    print(f"   Moved from: {test_file}")
                    print(f"   Moved to: {sort_result.destination_path}")
                    
                    # Verify it went to the right place
                    if sort_result.destination_path.exists():
                        print(f"   ✓ File verified at destination")
                    
                    # Log to history
                    op_id = tracker.log_operation(sort_result, result)
                    print(f"   Logged as operation #{op_id}")
                    
                    print(f"\n💡 Check the file here:")
                    print(f"   {sort_result.destination_path}")
                else:
                    print(f"\n❌ FAILED: {sort_result.error_message}")
            else:
                print("\n⏸️  Cancelled - file not moved")
    else:
        print(f"\n⚠️  Confidence too low for auto-sort ({result.confidence}%)")
    
    print(f"\n{'='*70}\n")
