"""
Scan your Downloads folder and classify files
"""

from pathlib import Path
import yaml
from core.file_classifier import FileClassifier

# Load config
with open('data/config.yaml', 'r') as f:
    config = yaml.safe_load(f)

# Create classifier
classifier = FileClassifier(config)

# Get Downloads folder
downloads = Path.home() / "Downloads"
print(f"\n{'='*70}")
print(f"SCANNING: {downloads}")
print(f"{'='*70}\n")

# Get all files
files = [f for f in downloads.iterdir() if f.is_file() and not f.name.startswith('.')]

if not files:
    print("No files found in Downloads!")
else:
    print(f"Found {len(files)} files\n")
    
    # Categorize by confidence
    high_conf = []
    medium_conf = []
    low_conf = []
    
    for file_path in files:
        result = classifier.classify_file(file_path)
        
        if result.confidence >= 80:
            high_conf.append((file_path.name, result))
        elif result.confidence >= 50:
            medium_conf.append((file_path.name, result))
        else:
            low_conf.append((file_path.name, result))
    
    # Show results
    print(f"✅ HIGH CONFIDENCE (Auto-Sort Ready): {len(high_conf)} files")
    print("-"*70)
    for name, result in high_conf[:15]:  # Show first 15
        print(f"  📄 {name}")
        print(f"     → {result.course_name} ({result.confidence}%)\n")
    
    if len(high_conf) > 15:
        print(f"  ... and {len(high_conf) - 15} more\n")
    
    print(f"\n❓ MEDIUM CONFIDENCE (Will Ask First): {len(medium_conf)} files")
    print("-"*70)
    for name, result in medium_conf[:10]:
        print(f"  📄 {name}")
        print(f"     → {result.course_name or 'Unknown'} ({result.confidence}%)\n")
    
    if len(medium_conf) > 10:
        print(f"  ... and {len(medium_conf) - 10} more\n")
    
    print(f"\n⚠️ LOW CONFIDENCE (Needs Review): {len(low_conf)} files")
    print("-"*70)
    for name, result in low_conf[:10]:
        if result.is_academic:
            dest = "Unsorted Academic"
        else:
            dest = f"Personal/{result.fallback_category}"
        print(f"  📄 {name}")
        print(f"     → {dest}\n")
    
    if len(low_conf) > 10:
        print(f"  ... and {len(low_conf) - 10} more\n")
    
    # Summary
    print(f"\n{'='*70}")
    print("SUMMARY")
    print(f"{'='*70}")
    print(f"  Total files: {len(files)}")
    print(f"  Ready to auto-sort: {len(high_conf)}")
    print(f"  Need confirmation: {len(medium_conf)}")
    print(f"  Need review: {len(low_conf)}")
    print(f"{'='*70}\n")