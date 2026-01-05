"""
Module: main_window.py
Purpose: Main application window for Scribe - Academic Notes Manager
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: PyQt6, core modules

Usage:
    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

Notes:
    - Professional three-panel layout
    - Integrated file watcher for Downloads monitoring
    - Supports drag-and-drop file import
"""

import logging
import os
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QListWidget, QListWidgetItem, QTextEdit, QPlainTextEdit,
    QPushButton, QLabel, QComboBox, QLineEdit, QGroupBox,
    QMessageBox, QInputDialog, QFileDialog, QMenu, QMenuBar,
    QStatusBar, QToolBar, QFrame, QScrollArea, QSizePolicy,
    QDialog, QDialogButtonBox, QFormLayout, QCheckBox,
    QTreeWidget, QTreeWidgetItem, QHeaderView, QApplication,
    QStyleFactory
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QMimeData, QUrl, QSize
from PyQt6.QtGui import (
    QAction, QIcon, QFont, QDragEnterEvent, QDropEvent,
    QKeySequence, QTextCharFormat, QColor, QPalette, QPixmap
)

import yaml

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from core.notes_manager import NotesManager
from core.content_extractor import ContentExtractor
from core.duplicate_detector import DuplicateDetector
from core.study_guide_export import StudyGuideExporter
from core.file_watcher import FileWatcher, DetectedFile

logger = logging.getLogger(__name__)


# Professional color scheme
COLORS = {
    'primary': '#2C3E50',        # Dark blue-gray
    'secondary': '#34495E',      # Lighter blue-gray
    'accent': '#3498DB',         # Bright blue
    'success': '#27AE60',        # Green
    'warning': '#F39C12',        # Orange
    'danger': '#E74C3C',         # Red
    'background': '#ECF0F1',     # Light gray
    'surface': '#FFFFFF',        # White
    'text': '#2C3E50',           # Dark text
    'text_light': '#7F8C8D',     # Gray text
    'border': '#BDC3C7',         # Border gray
    'hover': '#E8F4FC',          # Light blue hover
}

STYLESHEET = f"""
QMainWindow {{
    background-color: {COLORS['background']};
}}

QWidget {{
    font-family: 'Segoe UI', Arial, sans-serif;
    font-size: 10pt;
}}

/* Panels */
QFrame#panel {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
}}

/* Headers */
QLabel#header {{
    font-size: 14pt;
    font-weight: bold;
    color: {COLORS['primary']};
    padding: 10px;
    border-bottom: 2px solid {COLORS['accent']};
}}

QLabel#subheader {{
    font-size: 11pt;
    font-weight: 600;
    color: {COLORS['secondary']};
    padding: 5px 10px;
}}

/* List widgets */
QListWidget {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 5px;
    outline: none;
}}

QListWidget::item {{
    padding: 10px;
    border-radius: 4px;
    margin: 2px 0;
}}

QListWidget::item:selected {{
    background-color: {COLORS['accent']};
    color: white;
}}

QListWidget::item:hover:!selected {{
    background-color: {COLORS['hover']};
}}

/* Tree widgets */
QTreeWidget {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 5px;
    outline: none;
}}

QTreeWidget::item {{
    padding: 8px;
    border-radius: 4px;
}}

QTreeWidget::item:selected {{
    background-color: {COLORS['accent']};
    color: white;
}}

QTreeWidget::item:hover:!selected {{
    background-color: {COLORS['hover']};
}}

QTreeWidget::indicator {{
    width: 18px;
    height: 18px;
}}

/* Buttons */
QPushButton {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 8px 16px;
    font-weight: 500;
    color: {COLORS['text']};
}}

QPushButton:hover {{
    background-color: {COLORS['hover']};
    border-color: {COLORS['accent']};
}}

QPushButton:pressed {{
    background-color: {COLORS['accent']};
    color: white;
}}

QPushButton#primary {{
    background-color: {COLORS['accent']};
    color: white;
    border: none;
    font-weight: 600;
}}

QPushButton#primary:hover {{
    background-color: #2980B9;
}}

QPushButton#success {{
    background-color: {COLORS['success']};
    color: white;
    border: none;
    font-weight: 600;
}}

QPushButton#success:hover {{
    background-color: #219A52;
}}

QPushButton#danger {{
    background-color: {COLORS['danger']};
    color: white;
    border: none;
}}

QPushButton#danger:hover {{
    background-color: #C0392B;
}}

QPushButton:disabled {{
    background-color: {COLORS['background']};
    color: {COLORS['text_light']};
    border-color: {COLORS['border']};
}}

/* Combo boxes */
QComboBox {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 8px 12px;
    min-width: 150px;
}}

QComboBox:hover {{
    border-color: {COLORS['accent']};
}}

QComboBox::drop-down {{
    border: none;
    width: 30px;
}}

QComboBox::down-arrow {{
    width: 12px;
    height: 12px;
}}

QComboBox QAbstractItemView {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    selection-background-color: {COLORS['accent']};
}}

/* Text editors */
QPlainTextEdit, QTextEdit {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 10px;
    font-family: 'Consolas', 'Courier New', monospace;
    font-size: 11pt;
    line-height: 1.5;
}}

QPlainTextEdit:focus, QTextEdit:focus {{
    border-color: {COLORS['accent']};
    border-width: 2px;
}}

/* Group boxes */
QGroupBox {{
    font-weight: 600;
    color: {COLORS['secondary']};
    border: 1px solid {COLORS['border']};
    border-radius: 8px;
    margin-top: 12px;
    padding-top: 10px;
    background-color: {COLORS['surface']};
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 15px;
    padding: 0 8px;
    background-color: {COLORS['surface']};
}}

/* Status bar */
QStatusBar {{
    background-color: {COLORS['primary']};
    color: white;
    font-size: 9pt;
}}

QStatusBar QLabel {{
    color: white;
    padding: 3px 10px;
}}

/* Menu bar */
QMenuBar {{
    background-color: {COLORS['primary']};
    color: white;
    padding: 5px;
}}

QMenuBar::item {{
    padding: 8px 15px;
    border-radius: 4px;
}}

QMenuBar::item:selected {{
    background-color: {COLORS['secondary']};
}}

QMenu {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 5px;
}}

QMenu::item {{
    padding: 8px 30px;
    border-radius: 4px;
}}

QMenu::item:selected {{
    background-color: {COLORS['hover']};
}}

/* Splitter */
QSplitter::handle {{
    background-color: {COLORS['border']};
    width: 2px;
    margin: 0 5px;
}}

QSplitter::handle:hover {{
    background-color: {COLORS['accent']};
}}

/* Scrollbars */
QScrollBar:vertical {{
    background-color: {COLORS['background']};
    width: 12px;
    border-radius: 6px;
}}

QScrollBar::handle:vertical {{
    background-color: {COLORS['border']};
    border-radius: 6px;
    min-height: 30px;
}}

QScrollBar::handle:vertical:hover {{
    background-color: {COLORS['text_light']};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}

/* Line edit */
QLineEdit {{
    background-color: {COLORS['surface']};
    border: 1px solid {COLORS['border']};
    border-radius: 6px;
    padding: 8px 12px;
}}

QLineEdit:focus {{
    border-color: {COLORS['accent']};
    border-width: 2px;
}}

/* Tooltips */
QToolTip {{
    background-color: {COLORS['primary']};
    color: white;
    border: none;
    border-radius: 4px;
    padding: 8px;
    font-size: 9pt;
}}
"""


class CourseListWidget(QListWidget):
    """Custom list widget for courses with styling."""
    
    course_selected = pyqtSignal(str, str)  # code, name
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSpacing(2)
        self.itemClicked.connect(self._on_item_clicked)
    
    def _on_item_clicked(self, item: QListWidgetItem):
        """Handle course selection."""
        code = item.data(Qt.ItemDataRole.UserRole)
        name = item.text()
        if code:
            self.course_selected.emit(code, name)


class SectionTreeWidget(QTreeWidget):
    """Tree widget for displaying and managing note sections."""
    
    section_selected = pyqtSignal(str)
    section_double_clicked = pyqtSignal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderLabels(["Sections"])
        self.header().setVisible(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)
        self.itemClicked.connect(self._on_item_clicked)
        self.itemDoubleClicked.connect(self._on_item_double_clicked)
    
    def _on_item_clicked(self, item: QTreeWidgetItem, column: int):
        section_name = item.text(0)
        self.section_selected.emit(section_name)
    
    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        section_name = item.text(0)
        self.section_double_clicked.emit(section_name)
    
    def _show_context_menu(self, position):
        item = self.itemAt(position)
        if not item:
            return
        
        menu = QMenu()
        menu.setStyleSheet(STYLESHEET)
        
        export_action = menu.addAction("📤 Export Section")
        rename_action = menu.addAction("✏️ Rename Section")
        menu.addSeparator()
        delete_action = menu.addAction("🗑️ Delete Section")
        
        action = menu.exec(self.mapToGlobal(position))
        section_name = item.text(0)
        
        if action == export_action:
            self.section_double_clicked.emit(section_name)


class NotesEditorWidget(QWidget):
    """Widget for editing and viewing notes."""
    
    note_saved = pyqtSignal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._setup_ui()
        self._current_course = None
        self._current_section = None
    
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)
        
        # Header
        self.label_course = QLabel("Select a course to begin")
        self.label_course.setObjectName("header")
        layout.addWidget(self.label_course)
        
        # Controls row
        controls = QHBoxLayout()
        controls.setSpacing(15)
        
        # Section selector
        section_group = QHBoxLayout()
        section_label = QLabel("Section:")
        section_label.setStyleSheet(f"font-weight: 600; color: {COLORS['secondary']};")
        section_group.addWidget(section_label)
        
        self.combo_section = QComboBox()
        self.combo_section.setMinimumWidth(200)
        self.combo_section.currentTextChanged.connect(self._on_section_changed)
        section_group.addWidget(self.combo_section)
        
        self.btn_new_section = QPushButton("+ New")
        self.btn_new_section.setObjectName("primary")
        self.btn_new_section.clicked.connect(self._create_new_section)
        self.btn_new_section.setFixedWidth(80)
        section_group.addWidget(self.btn_new_section)
        
        controls.addLayout(section_group)
        controls.addStretch()
        
        # Label selector
        label_group = QHBoxLayout()
        label_label = QLabel("Type:")
        label_label.setStyleSheet(f"font-weight: 600; color: {COLORS['secondary']};")
        label_group.addWidget(label_label)
        
        self.combo_label = QComboBox()
        self.combo_label.addItems([
            "📝 Lecture Notes",
            "📖 Reading Notes",
            "🤖 Claude Summary",
            "💬 Discussion Notes",
            "📋 Assignment",
            "📊 Quiz/Exam",
            "🎯 Project",
            "✍️ Handwritten Scan",
            "📎 Other"
        ])
        self.combo_label.setMinimumWidth(180)
        label_group.addWidget(self.combo_label)
        
        controls.addLayout(label_group)
        
        layout.addLayout(controls)
        
        # Notes editor
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlaceholderText(
            "Enter your notes here...\n\n"
            "✨ Type or paste content directly\n"
            "📁 Drag and drop PDF/Word files to import\n"
            "💾 Content will be appended to the selected section"
        )
        self.text_edit.setAcceptDrops(True)
        layout.addWidget(self.text_edit, stretch=1)
        
        # Button bar
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)
        
        self.btn_import_file = QPushButton("📂 Import File")
        self.btn_import_file.clicked.connect(self._import_file)
        button_layout.addWidget(self.btn_import_file)
        
        button_layout.addStretch()
        
        self.btn_clear = QPushButton("Clear")
        self.btn_clear.clicked.connect(self.text_edit.clear)
        button_layout.addWidget(self.btn_clear)
        
        self.btn_add_to_notes = QPushButton("✓ Add to Notes")
        self.btn_add_to_notes.setObjectName("success")
        self.btn_add_to_notes.setMinimumWidth(140)
        self.btn_add_to_notes.clicked.connect(self._add_to_notes)
        button_layout.addWidget(self.btn_add_to_notes)
        
        layout.addLayout(button_layout)
        
        # References
        self.notes_manager: Optional[NotesManager] = None
        self.content_extractor: Optional[ContentExtractor] = None
        self.duplicate_detector: Optional[DuplicateDetector] = None
    
    def set_course(self, course_code: str, course_name: str, sections: List[str]):
        self._current_course = course_code
        self.label_course.setText(f"{course_code} — {course_name}")
        
        self.combo_section.blockSignals(True)
        self.combo_section.clear()
        self.combo_section.addItems(sections)
        self.combo_section.blockSignals(False)
        
        if sections:
            self._current_section = sections[0]
    
    def _on_section_changed(self, section_name: str):
        self._current_section = section_name
    
    def _create_new_section(self):
        if not self._current_course:
            QMessageBox.warning(self, "No Course", "Please select a course first.")
            return
        
        name, ok = QInputDialog.getText(
            self, "New Section",
            "Enter section name:",
            QLineEdit.EchoMode.Normal
        )
        
        if ok and name:
            if self.notes_manager:
                self.notes_manager.add_section(self._current_course, name)
                self.combo_section.addItem(name)
                self.combo_section.setCurrentText(name)
                self._current_section = name
    
    def _import_file(self):
        if not self._current_course:
            QMessageBox.warning(self, "No Course", "Please select a course first.")
            return
        
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import File",
            "",
            "Documents (*.pdf *.docx *.doc *.txt *.md);;All Files (*)"
        )
        
        if file_path:
            self._process_file(Path(file_path))
    
    def _process_file(self, file_path: Path):
        if not self.content_extractor:
            return
        
        result = self.content_extractor.extract_text(file_path)
        
        if result.success:
            header = f"[Imported from: {file_path.name}]\n\n"
            current = self.text_edit.toPlainText()
            if current:
                current += "\n\n---\n\n"
            self.text_edit.setPlainText(current + header + result.content)
        else:
            QMessageBox.warning(self, "Import Failed", f"Could not extract content:\n{result.error}")
    
    def _add_to_notes(self):
        if not self._current_course:
            QMessageBox.warning(self, "No Course", "Please select a course first.")
            return
        
        if not self._current_section:
            QMessageBox.warning(self, "No Section", "Please select or create a section.")
            return
        
        content = self.text_edit.toPlainText().strip()
        if not content:
            QMessageBox.warning(self, "No Content", "Please enter some content first.")
            return
        
        if not self.notes_manager:
            return
        
        # Check for duplicates
        if self.duplicate_detector:
            existing = self.notes_manager.get_all_content(self._current_course)
            if existing:
                match = self.duplicate_detector.check_duplicate(content, existing)
                
                if match.is_duplicate:
                    response = QMessageBox.question(
                        self,
                        "⚠️ Possible Duplicate",
                        f"This content appears similar to existing notes:\n\n"
                        f"📁 Section: {match.matched_section or 'Unknown'}\n"
                        f"📅 Date: {match.matched_date or 'Unknown'}\n"
                        f"📊 Similarity: {match.similarity_score:.0f}%\n\n"
                        f"Preview: {match.matched_snippet}\n\n"
                        f"Add anyway?",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No
                    )
                    
                    if response != QMessageBox.StandardButton.Yes:
                        return
        
        # Get label (remove emoji prefix)
        label = self.combo_label.currentText().split(' ', 1)[-1]
        
        success, message = self.notes_manager.append_note(
            self._current_course,
            self._current_section,
            content,
            label=label
        )
        
        if success:
            self.text_edit.clear()
            self.note_saved.emit()
        else:
            QMessageBox.warning(self, "Error", f"Failed to add note:\n{message}")
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
    
    def dropEvent(self, event: QDropEvent):
        for url in event.mimeData().urls():
            file_path = Path(url.toLocalFile())
            if file_path.is_file():
                self._process_file(file_path)


class MainWindow(QMainWindow):
    """
    Main application window for Scribe - Academic Notes Manager.
    """
    
    def __init__(self):
        super().__init__()
        
        self._config = self._load_config()
        self._init_core_modules()
        self._setup_ui()
        self._setup_menus()
        self._setup_file_watcher()
        self._load_courses()
        self._set_icon()
        
        logger.info("Scribe MainWindow initialized")
    
    def _load_config(self) -> dict:
        config_path = Path(__file__).parent.parent / "data" / "config.yaml"
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            return config
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}
    
    def _init_core_modules(self):
        data_dir = Path(__file__).parent.parent / "data"
        
        notes_dir = data_dir / "notes"
        self.notes_manager = NotesManager(notes_dir)
        
        self.content_extractor = ContentExtractor()
        
        dup_config = self._config.get('duplicate_detection', {})
        self.duplicate_detector = DuplicateDetector(
            similarity_threshold=dup_config.get('similarity_threshold', 80),
            min_content_length=dup_config.get('min_content_length', 50)
        )
        
        export_dir = data_dir / "exports"
        self.exporter = StudyGuideExporter(export_dir, self.notes_manager)
        
        self.file_watcher: Optional[FileWatcher] = None
        self.courses: Dict[str, Dict] = {}
    
    def _set_icon(self):
        """Set application icon."""
        icon_path = Path(__file__).parent / "resources" / "scribe.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
        else:
            # Try data folder
            icon_path = Path(__file__).parent.parent / "data" / "scribe.ico"
            if icon_path.exists():
                self.setWindowIcon(QIcon(str(icon_path)))
    
    def _setup_ui(self):
        self.setWindowTitle("Scribe — Academic Notes Manager")
        self.setStyleSheet(STYLESHEET)
        
        ui_config = self._config.get('ui', {})
        width = ui_config.get('window_width', 1200)
        height = ui_config.get('window_height', 800)
        self.resize(width, height)
        
        central = QWidget()
        self.setCentralWidget(central)
        
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Left panel
        left_panel = self._create_course_panel()
        left_panel.setObjectName("panel")
        splitter.addWidget(left_panel)
        
        # Center panel
        center_frame = QFrame()
        center_frame.setObjectName("panel")
        center_layout = QVBoxLayout(center_frame)
        center_layout.setContentsMargins(0, 0, 0, 0)
        
        self.notes_editor = NotesEditorWidget()
        self.notes_editor.notes_manager = self.notes_manager
        self.notes_editor.content_extractor = self.content_extractor
        self.notes_editor.duplicate_detector = self.duplicate_detector
        self.notes_editor.note_saved.connect(self._on_note_saved)
        center_layout.addWidget(self.notes_editor)
        
        splitter.addWidget(center_frame)
        
        # Right panel
        right_panel = self._create_section_panel()
        right_panel.setObjectName("panel")
        splitter.addWidget(right_panel)
        
        splitter.setSizes([250, 600, 350])
        
        main_layout.addWidget(splitter)
        
        # Status bar
        self.statusBar().showMessage("Ready")
        
        self.watcher_label = QLabel("📁 Watcher: Off")
        self.statusBar().addPermanentWidget(self.watcher_label)
    
    def _create_course_panel(self) -> QFrame:
        panel = QFrame()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # Header
        header = QLabel("📚 Courses")
        header.setObjectName("header")
        layout.addWidget(header)
        
        # Course list
        self.course_list = CourseListWidget()
        self.course_list.course_selected.connect(self._on_course_selected)
        layout.addWidget(self.course_list)
        
        # Watcher controls
        watcher_group = QGroupBox("Downloads Watcher")
        watcher_layout = QVBoxLayout(watcher_group)
        watcher_layout.setSpacing(8)
        
        self.btn_toggle_watcher = QPushButton("👁️ Start Watching")
        self.btn_toggle_watcher.setCheckable(True)
        self.btn_toggle_watcher.clicked.connect(self._toggle_file_watcher)
        watcher_layout.addWidget(self.btn_toggle_watcher)
        
        self.label_new_files = QLabel("New files: 0")
        self.label_new_files.setStyleSheet(f"color: {COLORS['text_light']};")
        watcher_layout.addWidget(self.label_new_files)
        
        self.btn_check_downloads = QPushButton("🔍 Check Now")
        self.btn_check_downloads.clicked.connect(self._check_downloads)
        watcher_layout.addWidget(self.btn_check_downloads)
        
        layout.addWidget(watcher_group)
        
        return panel
    
    def _create_section_panel(self) -> QFrame:
        panel = QFrame()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)
        
        # Header
        header = QLabel("📑 Sections")
        header.setObjectName("header")
        layout.addWidget(header)
        
        # Section tree
        self.section_tree = SectionTreeWidget()
        self.section_tree.section_selected.connect(self._on_section_selected)
        self.section_tree.section_double_clicked.connect(self._export_section)
        layout.addWidget(self.section_tree)
        
        # Export group
        export_group = QGroupBox("Export Study Guide")
        export_layout = QVBoxLayout(export_group)
        export_layout.setSpacing(8)
        
        format_layout = QHBoxLayout()
        format_layout.addWidget(QLabel("Format:"))
        self.combo_export_format = QComboBox()
        self.combo_export_format.addItems(["📄 Markdown", "📝 Word Document"])
        format_layout.addWidget(self.combo_export_format)
        export_layout.addLayout(format_layout)
        
        self.btn_export_selected = QPushButton("📤 Export Selected")
        self.btn_export_selected.setObjectName("primary")
        self.btn_export_selected.clicked.connect(self._export_selected_sections)
        export_layout.addWidget(self.btn_export_selected)
        
        self.btn_export_all = QPushButton("📦 Export All")
        self.btn_export_all.clicked.connect(self._export_all)
        export_layout.addWidget(self.btn_export_all)
        
        layout.addWidget(export_group)
        
        # View button
        self.btn_view_notes = QPushButton("📖 Open Full Notes")
        self.btn_view_notes.clicked.connect(self._view_full_notes)
        layout.addWidget(self.btn_view_notes)
        
        return panel
    
    def _setup_menus(self):
        menubar = self.menuBar()
        
        # File menu
        file_menu = menubar.addMenu("File")
        
        import_action = QAction("📂 Import File...", self)
        import_action.setShortcut(QKeySequence.StandardKey.Open)
        import_action.triggered.connect(self.notes_editor._import_file)
        file_menu.addAction(import_action)
        
        file_menu.addSeparator()
        
        exit_action = QAction("Exit", self)
        exit_action.setShortcut(QKeySequence.StandardKey.Quit)
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # Notes menu
        notes_menu = menubar.addMenu("Notes")
        
        new_section_action = QAction("➕ New Section...", self)
        new_section_action.setShortcut("Ctrl+Shift+N")
        new_section_action.triggered.connect(self.notes_editor._create_new_section)
        notes_menu.addAction(new_section_action)
        
        notes_menu.addSeparator()
        
        add_note_action = QAction("✓ Add Note", self)
        add_note_action.setShortcut("Ctrl+Return")
        add_note_action.triggered.connect(self.notes_editor._add_to_notes)
        notes_menu.addAction(add_note_action)
        
        # Export menu
        export_menu = menubar.addMenu("Export")
        
        export_selected_action = QAction("📤 Export Selected...", self)
        export_selected_action.triggered.connect(self._export_selected_sections)
        export_menu.addAction(export_selected_action)
        
        export_all_action = QAction("📦 Export All...", self)
        export_all_action.triggered.connect(self._export_all)
        export_menu.addAction(export_all_action)
        
        # Help menu
        help_menu = menubar.addMenu("Help")
        
        about_action = QAction("About Scribe", self)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)
    
    def _setup_file_watcher(self):
        watcher_config = self._config.get('file_watcher', {})
        
        watch_dir = watcher_config.get('watch_directory', '')
        watch_dir = os.path.expandvars(watch_dir)
        
        if watch_dir and Path(watch_dir).exists():
            extensions = set(watcher_config.get('extensions', []))
            
            self.file_watcher = FileWatcher(
                watch_dir=watch_dir,
                on_new_file=self._on_new_file_detected,
                extensions=extensions,
                stability_delay=watcher_config.get('stability_delay', 2.0)
            )
    
    def _load_courses(self):
        file_sorter_config = self._config.get('file_sorter_config', '')
        config_path = Path(__file__).parent.parent / file_sorter_config
        
        if config_path.exists():
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    sorter_config = yaml.safe_load(f)
                
                current_semester = sorter_config.get('current_semester', '')
                
                for semester in sorter_config.get('semesters', []):
                    if semester.get('name') == current_semester:
                        for course in semester.get('courses', []):
                            if course.get('enabled', True):
                                code = course.get('course_code', '')
                                name = course.get('folder_name', '').split(' ', 2)[-1] if ' ' in course.get('folder_name', '') else course.get('folder_name', '')
                                
                                self.courses[code] = {
                                    'name': name,
                                    'folder_name': course.get('folder_name', ''),
                                    'professor': course.get('professor', '')
                                }
            except Exception as e:
                logger.error(f"Failed to load file_sorter config: {e}")
        
        for course in self._config.get('additional_courses', []):
            if course.get('enabled', True):
                code = course.get('code', '')
                self.courses[code] = {
                    'name': course.get('name', ''),
                    'folder_name': course.get('folder_name', '')
                }
        
        self.course_list.clear()
        for code, info in self.courses.items():
            item = QListWidgetItem(f"{code} — {info['name']}")
            item.setData(Qt.ItemDataRole.UserRole, code)
            self.course_list.addItem(item)
        
        if self.course_list.count() > 0:
            self.course_list.setCurrentRow(0)
            item = self.course_list.item(0)
            code = item.data(Qt.ItemDataRole.UserRole)
            self._on_course_selected(code, item.text())
    
    def _on_course_selected(self, course_code: str, display_name: str):
        course_info = self.courses.get(course_code, {})
        course_name = course_info.get('name', course_code)
        
        self.notes_manager.ensure_course_notes_exist(course_code, course_name)
        
        sections = self.notes_manager.get_sections(course_code)
        
        if not sections:
            default_sections = self._config.get('notes', {}).get('default_sections', [])
            for section in default_sections:
                self.notes_manager.add_section(course_code, section, course_name)
            sections = default_sections
        
        self.notes_editor.set_course(course_code, course_name, sections)
        self._update_section_tree(course_code, sections)
        
        self._current_course = course_code
        self.statusBar().showMessage(f"✓ Selected: {course_code}", 3000)
    
    def _update_section_tree(self, course_code: str, sections: List[str]):
        self.section_tree.clear()
        
        for section_name in sections:
            item = QTreeWidgetItem([f"📁 {section_name}"])
            item.setData(0, Qt.ItemDataRole.UserRole, section_name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            self.section_tree.addTopLevelItem(item)
    
    def _on_section_selected(self, section_name: str):
        # Remove emoji prefix if present
        clean_name = section_name.replace("📁 ", "")
        self.notes_editor.combo_section.setCurrentText(clean_name)
    
    def _on_note_saved(self):
        self.statusBar().showMessage("✓ Note added successfully", 3000)
        
        if hasattr(self, '_current_course'):
            sections = self.notes_manager.get_sections(self._current_course)
            self._update_section_tree(self._current_course, sections)
    
    def _toggle_file_watcher(self):
        if not self.file_watcher:
            QMessageBox.warning(self, "Watcher Unavailable", "File watcher could not be initialized.\nCheck Downloads path in config.")
            self.btn_toggle_watcher.setChecked(False)
            return
        
        if self.file_watcher.is_running:
            self.file_watcher.stop()
            self.btn_toggle_watcher.setText("👁️ Start Watching")
            self.btn_toggle_watcher.setChecked(False)
            self.watcher_label.setText("📁 Watcher: Off")
            self.statusBar().showMessage("File watcher stopped", 3000)
        else:
            self.file_watcher.start()
            self.btn_toggle_watcher.setText("⏹️ Stop Watching")
            self.btn_toggle_watcher.setChecked(True)
            self.watcher_label.setText("👁️ Watcher: Active")
            self.statusBar().showMessage("File watcher started", 3000)
    
    def _on_new_file_detected(self, detected: DetectedFile):
        logger.info(f"New file detected: {detected.filename}")
        self.label_new_files.setText(f"New files: 1")
        self._show_file_notification(detected)
    
    def _show_file_notification(self, detected: DetectedFile):
        msg = QMessageBox(self)
        msg.setWindowTitle("📁 New File Detected")
        msg.setText(f"New file in Downloads:\n{detected.filename}")
        msg.setInformativeText("What would you like to do?")
        msg.setStyleSheet(STYLESHEET)
        
        btn_add = msg.addButton("Add to Notes", QMessageBox.ButtonRole.ActionRole)
        btn_ignore = msg.addButton("Ignore", QMessageBox.ButtonRole.RejectRole)
        
        msg.exec()
        
        if msg.clickedButton() == btn_add:
            self._add_file_to_notes(detected)
        
        self.label_new_files.setText("New files: 0")
    
    def _add_file_to_notes(self, detected: DetectedFile):
        result = self.content_extractor.extract_text(detected.path)
        
        if result.success:
            header = f"[Imported from: {detected.filename}]\n\n"
            self.notes_editor.text_edit.setPlainText(header + result.content)
            self.statusBar().showMessage(f"✓ Imported: {detected.filename}", 3000)
        else:
            QMessageBox.warning(self, "Import Failed", f"Could not extract content:\n{result.error}")
    
    def _check_downloads(self):
        if not self.file_watcher:
            return
        
        files = self.file_watcher.get_current_files()
        
        if not files:
            QMessageBox.information(self, "Downloads", "No new academic files found in Downloads.")
            return
        
        file_names = [f.filename for f in files[:10]]
        msg = "Recent files in Downloads:\n\n" + "\n".join(f"• {f}" for f in file_names)
        
        if len(files) > 10:
            msg += f"\n\n...and {len(files) - 10} more"
        
        QMessageBox.information(self, "Downloads", msg)
    
    def _export_section(self, section_name: str):
        if not hasattr(self, '_current_course'):
            return
        
        # Clean section name
        clean_name = section_name.replace("📁 ", "")
        
        title, ok = QInputDialog.getText(
            self, "Export Section",
            "Enter export title:",
            QLineEdit.EchoMode.Normal,
            f"{clean_name} Export"
        )
        
        if ok and title:
            format = "docx" if "Word" in self.combo_export_format.currentText() else "md"
            
            result = self.exporter.export_sections(
                self._current_course,
                [clean_name],
                title,
                format=format
            )
            
            if result.success:
                self.statusBar().showMessage(f"✓ Exported: {result.file_path.name}", 5000)
                if self._config.get('export', {}).get('open_after_export', True):
                    os.startfile(result.file_path)
            else:
                QMessageBox.warning(self, "Export Failed", f"Export failed:\n{result.error}")
    
    def _export_selected_sections(self):
        if not hasattr(self, '_current_course'):
            QMessageBox.warning(self, "No Course", "Please select a course first.")
            return
        
        selected = []
        for i in range(self.section_tree.topLevelItemCount()):
            item = self.section_tree.topLevelItem(i)
            if item.checkState(0) == Qt.CheckState.Checked:
                section_name = item.data(0, Qt.ItemDataRole.UserRole) or item.text(0).replace("📁 ", "")
                selected.append(section_name)
        
        if not selected:
            QMessageBox.warning(self, "No Selection", "Please check the sections you want to export.")
            return
        
        title, ok = QInputDialog.getText(
            self, "Export Sections",
            "Enter export title:",
            QLineEdit.EchoMode.Normal,
            "Study Guide"
        )
        
        if ok and title:
            format = "docx" if "Word" in self.combo_export_format.currentText() else "md"
            
            result = self.exporter.export_sections(
                self._current_course,
                selected,
                title,
                format=format
            )
            
            if result.success:
                self.statusBar().showMessage(f"✓ Exported: {result.file_path.name}", 5000)
                if self._config.get('export', {}).get('open_after_export', True):
                    os.startfile(result.file_path)
            else:
                QMessageBox.warning(self, "Export Failed", f"Export failed:\n{result.error}")
    
    def _export_all(self):
        if not hasattr(self, '_current_course'):
            QMessageBox.warning(self, "No Course", "Please select a course first.")
            return
        
        title, ok = QInputDialog.getText(
            self, "Export All",
            "Enter export title:",
            QLineEdit.EchoMode.Normal,
            f"{self._current_course} Complete Notes"
        )
        
        if ok and title:
            format = "docx" if "Word" in self.combo_export_format.currentText() else "md"
            
            result = self.exporter.export_all(
                self._current_course,
                title,
                format=format
            )
            
            if result.success:
                self.statusBar().showMessage(f"✓ Exported: {result.file_path.name}", 5000)
                if self._config.get('export', {}).get('open_after_export', True):
                    os.startfile(result.file_path)
            else:
                QMessageBox.warning(self, "Export Failed", f"Export failed:\n{result.error}")
    
    def _view_full_notes(self):
        if not hasattr(self, '_current_course'):
            QMessageBox.warning(self, "No Course", "Please select a course first.")
            return
        
        file_path = self.notes_manager._get_notes_path(self._current_course)
        
        if file_path.exists():
            os.startfile(file_path)
        else:
            QMessageBox.warning(self, "No Notes", "No notes file found for this course.")
    
    def _show_about(self):
        QMessageBox.about(
            self,
            "About Scribe",
            "<h2>✒️ Scribe</h2>"
            "<p><b>Academic Notes Manager</b></p>"
            "<p>Version 1.0.0</p>"
            "<hr>"
            "<p>Consolidate your academic notes into organized master files:</p>"
            "<ul>"
            "<li>📝 One file per course</li>"
            "<li>📁 Section-based organization</li>"
            "<li>📥 Import from PDFs & Word docs</li>"
            "<li>📤 Export study guides</li>"
            "<li>🔍 Duplicate detection</li>"
            "</ul>"
            "<hr>"
            "<p><small>Part of the Multi-Agent System project</small></p>"
        )
    
    def closeEvent(self, event):
        if self.file_watcher and self.file_watcher.is_running:
            self.file_watcher.stop()
        logger.info("Scribe closed")
        event.accept()
