"""
View sorting history and statistics
"""

from pathlib import Path
from core.history_tracker import HistoryTracker

tracker = HistoryTracker(Path('data/history.db'))

print("\n" + "="*70)
print("SORTING HISTORY")
print("="*70)

# Get recent operations
recent = tracker.get_recent_operations(limit=50)

if recent:
    print(f"\nShowing last {len(recent)} operations:\n")
    
    for op in recent:
        status = "✅" if op['status'] == 'success' else "❌"
        print(f"{status} Operation #{op['id']}")
        print(f"   File: {op['file_name']}")
        print(f"   Course: {op['course_name'] or 'Unknown'}")
        print(f"   Confidence: {op['classification_confidence']}%")
        print(f"   Time: {op['timestamp']}")
        if op['destination_path']:
            print(f"   Location: {op['destination_path']}")
        print()
else:
    print("\n📭 No operations recorded yet")
    print("   Sort some files first!\n")

# Statistics
stats = tracker.get_statistics(days=30)

print("="*70)
print("STATISTICS (Last 30 Days)")
print("="*70)
print(f"  Total operations: {stats.get('total_operations', 0)}")
print(f"  Successful: {stats.get('successful', 0)}")
print(f"  Failed: {stats.get('failed', 0)}")

if stats.get('total_operations', 0) > 0:
    print(f"  Success rate: {stats.get('success_rate', 0):.1f}%")
    print(f"  Average confidence: {stats.get('avg_confidence', 0):.1f}%")

# By course
if stats.get('by_course'):
    print(f"\n  Files by Course:")
    for course_stat in stats['by_course']:
        print(f"    • {course_stat['course_name']}: {course_stat['count']} files")

print("="*70 + "\n")