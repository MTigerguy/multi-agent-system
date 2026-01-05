"""
Sort ONE test file to verify everything works
"""

from pathlib import Path
import yaml
from core.file_classifier import FileClassifier
from core.sorter_engine import SorterEngine
from core.history_tracker import HistoryTracker

# Load config
with open('data/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# Initialize
classifier = FileClassifier(config)
sorter = SorterEngine(config)
tracker = HistoryTracker(Path('data/history.db'))

# Test file
test_file = Path.home() / "Downloads" / "DMSB711_TestFile.txt"

if not test_file.exists():
    print(f"\n❌ Test file not found: {test_file}")
    print("\nCreate it with:")
    print('  cd Downloads')
    print('  echo This is a test > DMSB711_TestFile.txt')
else:
    print(f"\n{'='*70}")
    print("SINGLE FILE SORT TEST")
    print(f"{'='*70}\n")
    print(f"📄 File: {test_file.name}")
    
    # Classify
    result = classifier.classify_file(test_file)
    print(f"\n📊 Classification:")
    print(f"   Course: {result.course_name}")
    print(f"   Confidence: {result.confidence}%")
    print(f"   Method: {result.method}")
    
    if result.confidence >= 80 and result.course_name:
        # Build destination
        base_path = Path(config['academic_base']).expanduser()
        semester = config['current_semester']
        dest_folder = base_path / semester / result.course_name
        
        print(f"\n📁 Destination:")
        print(f"   {dest_folder}")
        
        # Ask for confirmation
        print(f"\n{'='*70}")
        confirm = input("🤔 Move this test file? (yes/no): ")
        
        if confirm.lower() in ['yes', 'y']:
            # Sort the file
            sort_result = sorter.sort_file(test_file, dest_folder)
            
            if sort_result.success:
                print(f"\n✅ SUCCESS!")
                print(f"   Moved to: {sort_result.destination_path}")
                
                # Log to history
                op_id = tracker.log_operation(sort_result, result)
                print(f"   Logged as operation #{op_id}")
                
                print(f"\n💡 To undo this operation:")
                print(f"   1. The file is now at: {sort_result.destination_path}")
                print(f"   2. You can manually move it back to Downloads")
                print(f"   3. Or use the history system (coming in full GUI)")
            else:
                print(f"\n❌ FAILED: {sort_result.error_message}")
        else:
            print("\n⏸️  Cancelled - file not moved")
    else:
        print(f"\n⚠️  Confidence too low for auto-sort ({result.confidence}%)")
    
    print(f"\n{'='*70}\n")