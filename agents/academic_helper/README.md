# ✒️ Scribe

**Academic Notes Manager** — Consolidate your scattered notes into organized master files.

Part of the Multi-Agent System project.

---

## ✨ Key Features

### 📝 Master Notes System
- **One file per course** — No more hunting through dozens of files
- **Section-based organization** — Organize by topic, week, or exam prep
- **Date-stamped entries** — Every addition is automatically timestamped
- **Multiple labels** — Tag entries as Lecture, Reading, Claude Summary, etc.

### 📥 Content Import
- **Drag-and-drop** — Drop PDF or Word files directly into the editor
- **Text extraction** — Automatically extracts text from PDFs and DOCX files
- **Paste anything** — Paste Claude outputs, web content, or typed notes

### 🔍 Duplicate Detection
- **Fuzzy matching** — Warns if you're adding similar content
- **Configurable threshold** — Adjust sensitivity to your preference
- **Force add option** — Override warnings when needed

### 📁 Downloads Watcher
- **Monitor Downloads folder** — Automatically detects new academic files
- **One-click import** — Add content to notes directly from notification
- **Filters by type** — Only tracks PDF, DOCX, and other academic formats

### 📤 Study Guide Export
- **Export sections** — Select specific sections for study guides
- **Markdown or Word** — Choose your preferred format
- **Date range export** — Export notes from specific time periods

---

## 🚀 Installation

1. **Install dependencies**:
   ```bash
   cd agents/academic_helper
   pip install -r requirements.txt
   ```

2. **Create desktop shortcut** (optional):
   ```bash
   python create_shortcut.py
   ```

3. **Run Scribe**:
   ```bash
   python main.py
   ```
   Or double-click the desktop shortcut.

---

## 📖 Usage

### Quick Start

1. **Select a course** from the left panel
2. **Choose or create a section** (e.g., "Week 1", "Exam Prep")
3. **Enter notes** in the editor or drag-and-drop a file
4. **Click "Add to Notes"** to append to your master notes

### Workflow Example

**During Class:**
1. Open Scribe
2. Select course → Select "Lecture Notes" section
3. Type or paste notes as class progresses
4. Click "Add to Notes" at natural breaks

**After Class:**
1. Drop downloaded handouts onto the editor
2. Content is extracted automatically
3. Add any annotations
4. Append to appropriate section

**Exam Prep:**
1. Check sections in the right panel
2. Click "Export Selected"
3. Open generated study guide

---

## ⌨️ Keyboard Shortcuts

| Action | Shortcut |
|--------|----------|
| Add Note | `Ctrl+Return` |
| New Section | `Ctrl+Shift+N` |
| Import File | `Ctrl+O` |

---

## 📁 File Structure

```
academic_helper/
├── core/
│   ├── notes_manager.py      # Master notes operations
│   ├── content_extractor.py  # PDF/DOCX text extraction
│   ├── duplicate_detector.py # Similarity checking
│   ├── file_watcher.py       # Downloads monitoring
│   └── study_guide_export.py # Export functionality
├── ui/
│   ├── main_window.py        # PyQt6 interface
│   └── resources/
│       └── scribe.ico        # Application icon
├── data/
│   ├── config.yaml           # Configuration
│   ├── notes/                # Master notes files
│   ├── exports/              # Generated study guides
│   └── logs/                 # Application logs
├── main.py                   # Entry point
├── create_icon.py            # Icon generator
├── create_shortcut.py        # Desktop shortcut creator
├── requirements.txt          # Dependencies
└── README.md                 # This file
```

---

## ⚙️ Configuration

Edit `data/config.yaml` to customize:

- **Watch directory** — Where to monitor for new files
- **Default sections** — Sections created for new courses
- **Duplicate threshold** — Sensitivity for duplicate detection
- **Export format** — Default to Markdown or Word

---

## 🔧 Troubleshooting

**PDF extraction not working**
- Install `pdfplumber`: `pip install pdfplumber`
- Some scanned PDFs may not have extractable text

**Word export unavailable**
- Install `python-docx`: `pip install python-docx`

**File watcher not detecting files**
- Check Downloads path in config
- Install `watchdog`: `pip install watchdog`

**Icon not showing**
- Run `python create_icon.py` to regenerate

---

## 📋 Master Notes Format

Notes are stored as Markdown files:

```markdown
# DMSB 711 - Global Strategic Management
## Master Notes

---

## Strategic Analysis
### 2025-01-04 - Lecture Notes
Porter's Five Forces discussion...

### 2025-01-06 - Reading Notes
Additional concepts from textbook...

---

## Case Studies
### 2025-01-08 - Indigo MEP Case
Key takeaways...
```

---

<p align="center">
  <b>✒️ Scribe</b> — Write once, find always.
</p>
