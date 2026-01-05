# Academic File Sorter Agent

**Version:** 1.0.0  
**Purpose:** Automatically organize academic downloads into course folders with intelligent classification

## Overview

The Academic File Sorter Agent helps graduate students organize downloaded files (syllabi, readings, assignments, etc.) into appropriate course folders automatically. It uses intelligent filename analysis and PDF content extraction to determine which course a file belongs to.

### Key Features

- **Smart Classification**: Detects course from filename keywords and PDF content
- **Confidence Scoring**: Shows confidence level for each classification (0-100%)
- **Multi-Device Support**: Works across multiple computers via OneDrive sync
- **Undo Capability**: Full history tracking with ability to undo operations
- **Fallback Sorting**: Non-academic files sorted into personal categories
- **Batch Operations**: Sort multiple files at once
- **Learning Engine**: Learns from your corrections to improve over time

## Installation

### Prerequisites

- Windows 11
- Python 3.11.9
- OneDrive account (for multi-device sync)

### Step 1: Clone or Extract Files

Extract the agent to your desired location:
```
C:\Users\mabro\OneDrive\Documents\Agentdev\agents\file_sorter\
```

### Step 2: Install Dependencies

Open Command Prompt or PowerShell and navigate to the file_sorter directory:

```bash
cd "C:\Users\mabro\OneDrive\Documents\Agentdev\agents\file_sorter"
pip install -r requirements.txt --break-system-packages
```

### Step 3: Initial Configuration

1. Copy `config_template.yaml` to `data/config.yaml`
2. Edit `data/config.yaml` to match your course folders
3. Verify paths point to your OneDrive Documents location

```yaml
# Key settings to verify:
source_folder: "%USERPROFILE%\\Downloads"
academic_base: "%USERPROFILE%\\OneDrive\\Documents"
current_semester: "Fall 2 2025"
```

### Step 4: Create Data Directories

The agent will create these automatically on first run, but you can create them manually:

```
file_sorter/
└── data/
    ├── logs/
    └── config.yaml
```

## Usage

### Running the Application

```bash
python main.py
```

### First Run

On first run, the application will:
1. Create necessary directories and database
2. Show your configured courses
3. Ask for confirmation before sorting any files

### Main Workflow

1. **Scan Downloads**: Click "Scan Source" to find files in your Downloads folder
2. **Review Classifications**: See which course each file will go to with confidence scores
3. **Select Files**: Check/uncheck files you want to sort
4. **Sort Files**: Click "Sort Selected" or "Sort All"
5. **Review Results**: See summary of sorted files and any that went to "Unsorted Academic"

### Classification Confidence Levels

- **95-100%**: Exact course code match in filename
- **80-94%**: High confidence (auto-sorts by default)
- **50-79%**: Medium confidence (asks for confirmation)
- **0-49%**: Low confidence (sent to Unsorted Academic folder)

### Example Filenames That Auto-Sort

```
DMSB711_Week3_Reading.pdf           → DMSB 711 (99%)
Strategic_Management_Case.pdf       → DMSB 711 (75% - asks confirmation)
BADM790_Assignment1.docx            → BADM 790 (99%)
Economics_Chapter5.pdf              → DMSB 713 (70% - asks confirmation)
```

## Configuration

### Your Course Folders

The agent is pre-configured with your courses:

```
C:\Users\mabro\OneDrive\Documents\Fall 2 2025\
├── BADM 790-002 Dougs Bullshit
├── DMSB 711-001 Global Strategic Management
├── DMSB 713-001 Global Economics
├── DMSB 717-002 Mgmt Acct in the Global Envr
├── GA Research
└── IMBA Program & Admin
```

### Adding Keywords

To improve classification, add keywords to courses in `data/config.yaml`:

```yaml
courses:
  - folder_name: "DMSB 711-001 Global Strategic Management"
    keywords:
      - dmsb
      - "711"
      - strategic
      - strategy
      - porter        # Add professor names
      - competition   # Add topic keywords
```

### Adjusting Confidence Threshold

In `data/config.yaml`:

```yaml
classification:
  auto_sort_threshold: 80  # Lower = more auto-sorting, Higher = more confirmation
```

### Adding a New Semester

When starting a new semester:

1. Open Settings
2. Click "Add Semester"
3. Enter semester name (e.g., "Spring 2025")
4. Add your new courses
5. Set as current semester

## Multi-Device Setup

### On First Computer

1. Install and configure as above
2. Config file is stored in: `C:\Users\mabro\OneDrive\Documents\Agentdev\agents\file_sorter\data\`
3. This will sync via OneDrive

### On Second Computer

1. Wait for OneDrive to sync
2. Install Python and dependencies
3. Run the application - it will use the synced config
4. Note: History database is separate per machine to avoid conflicts

## Understanding the UI

### Main Window

- **Source Section**: Shows your Downloads folder and file count
- **File List**: All detected files with classifications
  - ✓ icon = High confidence (will auto-sort)
  - ? icon = Medium confidence (needs confirmation)
  - ⚠ icon = Low confidence or no match
- **Confidence %**: How sure the agent is about classification
- **Status Bar**: Last operation and current status

### Settings Dialog

- **Courses Tab**: Manage course list and keywords
- **General Tab**: Adjust paths and thresholds
- **Advanced Tab**: PDF analysis and learning settings

### History Viewer

- View all past operations
- Undo individual operations
- See statistics and patterns
- Filter by course or date

## Troubleshooting

### Files Going to "Unsorted Academic"

**Cause**: Filename doesn't contain recognizable course keywords  
**Solution**: 
1. Review the file in History
2. Manually move to correct course
3. Agent will learn this pattern
4. Or add more keywords to course config

### PDFs Not Sorting Correctly

**Cause**: PDF text extraction failed or no course code in content  
**Solution**:
1. Ensure PDF is not encrypted or image-only
2. Add more keywords to course
3. Use more descriptive filenames when downloading

### Duplicate File Names

**Default Behavior**: Renames new file to `filename (1).pdf`  
**Change Behavior**: In config.yaml, set:
```yaml
duplicate_handling:
  strategy: "skip"      # Don't move if duplicate exists
  # OR
  strategy: "overwrite" # Replace existing (not recommended)
```

### OneDrive Sync Conflicts

The agent is designed to avoid sync conflicts:
- History database is local-only (not synced)
- Config file can be synced safely
- Sorted files sync normally via OneDrive

## File Structure

```
file_sorter/
├── core/
│   ├── file_classifier.py       # Classification engine
│   ├── pdf_analyzer.py          # PDF text extraction
│   ├── sorter_engine.py         # File moving operations
│   ├── history_tracker.py       # Operation logging
│   └── course_manager.py        # Course configuration
├── ui/
│   ├── main_window.py           # Main application window
│   ├── settings_dialog.py       # Settings interface
│   └── history_viewer.py        # History browser
├── data/
│   ├── config.yaml              # Your configuration
│   ├── history.db               # Operation database (local)
│   └── logs/                    # Application logs
├── main.py                      # Application entry point
├── requirements.txt             # Python dependencies
└── README.md                    # This file
```

## Keyboard Shortcuts

- `Ctrl+R`: Refresh/Scan Downloads
- `Ctrl+S`: Sort Selected Files
- `Ctrl+A`: Sort All Files
- `Ctrl+,`: Open Settings
- `Ctrl+H`: Open History
- `Ctrl+Q`: Quit Application

## Tips for Best Results

1. **Use Descriptive Downloads**: When downloading, use "Save As" to include course code in filename
2. **Regular Sorting**: Sort files at least weekly to keep Downloads clean
3. **Review Low Confidence**: Check files in "Unsorted Academic" folder weekly
4. **Add Keywords**: When you correct a classification, add those keywords to the course
5. **Batch Operations**: Select multiple similar files and sort together

## Advanced Features

### Learning Engine

The agent learns from your corrections:
- When you manually move a file, it learns the pattern
- After 2 confirmations, it will auto-sort similar files
- View learned patterns in History → Patterns tab

### PDF Content Analysis

Automatically extracts text from PDFs to find:
- Course codes (DMSB 711, BADM 790)
- Professor names
- Syllabus headers
- Assignment titles

Disable in config if causing performance issues:
```yaml
classification:
  content_analysis_enabled: false
```

### Statistics

View sorting statistics:
- Files sorted per course
- Success rate
- Average confidence scores
- Common file types

Access via History → Statistics tab

## Known Limitations

1. **Image-Only PDFs**: Cannot extract text from scanned documents
2. **Encrypted PDFs**: Cannot analyze password-protected files
3. **Very Large Files**: Files over 5GB are skipped by default (configurable)
4. **Network Drives**: Sorting to/from network drives may be slower

## Support and Feedback

For issues or suggestions:
1. Check the log file: `data/logs/file_sorter.log`
2. Review History for failed operations
3. Verify configuration in `data/config.yaml`

## Version History

**1.0.0** (2024-01-22)
- Initial release
- Smart course classification
- PDF content analysis
- History tracking and undo
- Multi-device support via OneDrive
- Learning engine

## License

This is a personal project for academic use.

## Credits

Built as part of the Multi-Agent System project.
Developed for IMBA graduate students to organize course materials efficiently.
