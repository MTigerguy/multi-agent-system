"""
Batch sort high-confidence files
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

# Get Downloads
downloads = Path.home() / "Downloads"

# Scan for high-confidence files
files = [f for f in downloads.iterdir() if f.is_file() and not f.name.startswith('.')]
high_conf = []

print("\n" + "="*70)
print("BATCH SORTER - High Confidence Files Only")
print("="*70 + "\n")

print("Scanning Downloads folder...")
for file_path in files:
    result = classifier.classify_file(file_path)
    if result.confidence >= 80 and result.course_name:
        high_conf.append((file_path, result))

if not high_conf:
    print("\n✅ No high-confidence files found!")
    print("   Either Downloads is empty or files need better names.\n")
else:
    print(f"\nFound {len(high_conf)} files ready to auto-sort:\n")
    print("-"*70)
    
    for i, (file_path, result) in enumerate(high_conf[:20], 1):  # Show first 20
        print(f"{i:2}. {file_path.name}")
        print(f"    → {result.course_name} ({result.confidence}%)")
    
    if len(high_conf) > 20:
        print(f"    ... and {len(high_conf) - 20} more")
    
    print("-"*70)
    
    # Ask for confirmation
    print(f"\n🤔 Sort these {len(high_conf)} files?")
    print("   This will move them from Downloads to their course folders.")
    confirm = input("\nProceed? (yes/no): ")
    
    if confirm.lower() in ['yes', 'y']:
        print("\n" + "="*70)
        print("SORTING FILES...")
        print("="*70 + "\n")
        
        success_count = 0
        fail_count = 0
        
        for file_path, result in high_conf:
            # Build destination
            base_path = Path(config['academic_base'])
            semester = config['current_semester']
            dest_folder = base_path / semester / result.course_name
            
            # Sort the file
            sort_result = sorter.sort_file(file_path, dest_folder)
            
            if sort_result.success:
                print(f"✅ {file_path.name}")
                print(f"   → {sort_result.destination_path}")
                
                # Log to history
                tracker.log_operation(sort_result, result)
                success_count += 1
            else:
                print(f"❌ {file_path.name}")
                print(f"   Error: {sort_result.error_message}")
                fail_count += 1
        
        # Summary
        print("\n" + "="*70)
        print("BATCH SORT COMPLETE")
        print("="*70)
        print(f"  ✅ Successfully sorted: {success_count}")
        print(f"  ❌ Failed: {fail_count}")
        print(f"  📊 Total processed: {len(high_conf)}")
        print("="*70 + "\n")
        
        if success_count > 0:
            print("💡 Check your course folders to verify files are there!")
            print("   View history with: python view_history.py\n")
    else:
        print("\n⏸️  Cancelled - no files moved\n")