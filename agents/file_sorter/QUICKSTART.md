# Quick Start Guide - Academic File Sorter

## Installation (5 minutes)

### Step 1: Copy Files
Copy the entire `file_sorter` folder to:
```
C:\Users\mabro\OneDrive\Documents\Agentdev\agents\file_sorter\
```

### Step 2: Install Python Dependencies
Open Command Prompt and run:
```bash
cd "C:\Users\mabro\OneDrive\Documents\Agentdev\agents\file_sorter"
pip install -r file_sorter_requirements.txt
```

### Step 3: Verify Installation
Run this to test:
```bash
python main.py
```

You should see a message saying the configuration is loaded successfully!

## First Use

### Understanding Your Setup

Your courses are already configured in `data/config.yaml`:

```
Fall 2 2025/
├── BADM 790-002 Dougs Bullshit
├── DMSB 711-001 Global Strategic Management  
├── DMSB 713-001 Global Economics
├── DMSB 717-002 Mgmt Acct in the Global Envr
├── GA Research
└── IMBA Program & Admin
```

The agent will:
1. Watch your `C:\Users\mabro\Downloads` folder
2. Classify files based on filename keywords
3. Move them to the appropriate course folder
4. Put uncertain files in "Fall 2 2025\Unsorted Academic\"

### Testing the Classifier

To test classification without moving files:

```bash
python -c "from core.file_classifier import FileClassifier; import yaml; config = yaml.safe_load(open('data/config.yaml')); c = FileClassifier(config); from pathlib import Path; print(c.classify_file(Path('Downloads/DMSB711_test.pdf')))"
```

## Usage Examples

### Example 1: Files That Auto-Sort (High Confidence)

These filenames will automatically sort to the right course:

```
DMSB711_Syllabus.pdf           → DMSB 711 (95%)
BADM790_Assignment1.docx       → BADM 790 (95%)
dmsb-713-reading-week3.pdf     → DMSB 713 (90%)
GA_Research_Proposal.docx      → GA Research (90%)
IMBA_Registration_Form.pdf     → IMBA Program & Admin (85%)
```

### Example 2: Files Needing Confirmation (Medium Confidence)

These will ask for your confirmation:

```
Strategic_Management_Case.pdf   → DMSB 711? (70%)
Economics_Paper.pdf             → DMSB 713? (65%)
Accounting_Notes.docx           → DMSB 717? (60%)
```

### Example 3: Files Going to Unsorted

These go to "Unsorted Academic" folder:

```
Chapter_5_Notes.pdf             → Unsorted (no course detected)
Assignment.docx                 → Unsorted (ambiguous)
Reading.pdf                     → Unsorted (not specific enough)
```

## Improving Classification

### Add Keywords to Courses

Edit `data/config.yaml` to add more keywords:

```yaml
- folder_name: "DMSB 711-001 Global Strategic Management"
  keywords:
    - dmsb
    - "711"
    - strategic
    - strategy
    # Add these:
    - porter          # Professor name
    - competitive     # Topic
    - industry        # Topic
```

### Using Better Filenames

When downloading files, use "Save As" and include the course code:

**Good:**
- `DMSB711_Porter_Reading.pdf`
- `BADM790_Week3_Assignment.docx`
- `DMSB713_Economics_Chapter5.pdf`

**Bad:**
- `Reading.pdf`
- `Assignment1.docx`  
- `Document.pdf`

## Common Operations

### Sorting Files

```python
# In Python console or script
from pathlib import Path
import yaml
from core.file_classifier import FileClassifier
from core.sorter_engine import SorterEngine

# Load config
with open('data/config.yaml') as f:
    config = yaml.safe_load(f)

# Initialize
classifier = FileClassifier(config)
sorter = SorterEngine(config)

# Classify a file
result = classifier.classify_file(Path("Downloads/test.pdf"))
print(f"Course: {result.course_name}, Confidence: {result.confidence}%")

# Sort if high confidence
if result.confidence >= 80:
    dest = Path(config['academic_base']) / config['current_semester'] / result.course_name
    sort_result = sorter.sort_file(result.file_path, dest)
    if sort_result.success:
        print(f"Sorted to: {sort_result.destination_path}")
```

### Viewing History

```python
from core.history_tracker import HistoryTracker
from pathlib import Path

tracker = HistoryTracker(Path("data/history.db"))

# Recent operations
recent = tracker.get_recent_operations(limit=10)
for op in recent:
    print(f"{op['file_name']} → {op['course_name']} ({op['status']})")

# Statistics
stats = tracker.get_statistics(days=7)
print(f"Files sorted this week: {stats['total_operations']}")
print(f"Success rate: {stats['success_rate']:.1f}%")
```

## Troubleshooting

### Problem: "Module not found" errors
**Solution:** Make sure you're in the right directory and installed requirements:
```bash
cd "C:\Users\mabro\OneDrive\Documents\Agentdev\agents\file_sorter"
pip install -r file_sorter_requirements.txt
```

### Problem: Files going to wrong course
**Solution:** 
1. Check the keywords in `data/config.yaml`
2. Add more specific keywords for that course
3. Use course codes in filenames

### Problem: PDFs not being analyzed
**Solution:**
Check that PDF libraries are installed:
```bash
pip install PyPDF2 pdfplumber
```

### Problem: "Config file not found"
**Solution:**
Make sure `data/config.yaml` exists. If not, copy:
```bash
copy data\config.yaml.template data\config.yaml
```

## Multi-Device Setup

### First Computer (Setup)
1. Install and configure as above
2. Config syncs via OneDrive automatically

### Second Computer
1. Wait for OneDrive to sync the files
2. Install Python dependencies only:
   ```bash
   pip install -r file_sorter_requirements.txt
   ```
3. Run `python main.py`
4. Uses the same configuration!

**Note:** History database is separate per computer (this is intentional to avoid sync conflicts)

## Next Steps

1. **Run the agent**: `python main.py`
2. **Add some test files** to your Downloads with course codes in the name
3. **Scan and sort** to see how it works
4. **Review results** in your course folders
5. **Check "Unsorted Academic"** folder for files that couldn't be classified
6. **Add keywords** to improve future classifications

## Configuration Locations

- **Config File**: `data/config.yaml`
- **History Database**: `data/history.db` (created on first run)
- **Log Files**: `data/logs/file_sorter.log`
- **Your Courses**: `C:\Users\mabro\OneDrive\Documents\Fall 2 2025\`

## Adjusting Settings

### Change Confidence Threshold
In `data/config.yaml`:
```yaml
classification:
  auto_sort_threshold: 80  # Lower = more automatic sorting
```

### Disable PDF Content Analysis
If PDFs are causing issues:
```yaml
classification:
  content_analysis_enabled: false
```

### Change Downloads Folder
```yaml
source_folder: "C:\\Users\\mabro\\Downloads"  # Or another folder
```

## Getting Help

1. Check the log file: `data/logs/file_sorter.log`
2. Read the full README.md
3. Test individual modules to isolate issues
4. Check that all files from Downloads are accessible (not locked/in use)

## Success Checklist

- ✓ Python 3.11.9 installed
- ✓ Dependencies installed (`pip install -r file_sorter_requirements.txt`)
- ✓ Config file exists at `data/config.yaml`
- ✓ Course folders exist in OneDrive/Documents/Fall 2 2025
- ✓ Can run `python main.py` without errors
- ✓ Downloads folder contains some test files
- ✓ Course keywords are configured

**You're ready to start sorting!**
