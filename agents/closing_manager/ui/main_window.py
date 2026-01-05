"""
Module: main_window.py
Purpose: Main application window for Closing Manager
Created: 2025-01-22
Modified: 2025-12-13
Dependencies: PyQt6, core.file_manager, core.ics_generator

Usage:
    from ui.main_window import MainWindow
    window = MainWindow()
    window.show()

Notes:
    - Tab-based interface with Active, Resolved, Calendar, and New Closing tabs
    - Workflow tracking with checkboxes (Printed, Signed, Scanned, Approved)
    - Auto-resolves closings when all workflow steps complete
    - Search functionality across all closing fields
    - Edit dialog for modifying closing details
    - Calendar view for closings by date
    - ICS export for Outlook integration
    - Threaded PDF processing to keep UI responsive
"""

import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QTableWidget, QTableWidgetItem, QPushButton,
    QLineEdit, QTextEdit, QLabel, QComboBox, QDateEdit, QTimeEdit,
    QFileDialog, QMessageBox, QHeaderView, QGroupBox,
    QStatusBar, QProgressBar, QSplitter, QFrame, QCheckBox,
    QToolTip, QDialog, QDialogButtonBox, QFormLayout,
    QCalendarWidget, QListWidget, QListWidgetItem, QApplication
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QDate, QTime, QTimer
from PyQt6.QtGui import QColor, QFont, QTextCharFormat, QBrush

from core.file_manager import ClosingFileManager
from core.ics_generator import ICSGenerator
from ui.offers_widget import OffersWidget

logger = logging.getLogger(__name__)


class CoverSheetEditDialog(QDialog):
    """
    Dialog for editing cover sheet fields and regenerating cover sheets.
    
    Allows manual correction of extracted loan data (borrower name, property,
    loan amount, lender, closing date) and regenerates both internal and
    client cover sheets with the corrected values.
    """
    
    def __init__(self, closing_data: Dict[str, Any], file_manager: 'ClosingFileManager', parent=None):
        super().__init__(parent)
        self.closing_data = closing_data
        self.file_manager = file_manager
        self.regenerated = False
        
        self._setup_ui()
        self._populate_fields()
    
    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        self.setWindowTitle(f"Edit Cover Sheet - {self.closing_data['file_number']}")
        self.setMinimumWidth(550)
        
        layout = QVBoxLayout(self)
        
        # Header
        header_label = QLabel(
            "Edit the fields below to correct any extraction errors.\n"
            "Both internal and client cover sheets will be regenerated."
        )
        header_label.setStyleSheet("color: #666; font-style: italic; padding: 5px;")
        header_label.setWordWrap(True)
        layout.addWidget(header_label)
        
        # Form layout
        form = QFormLayout()
        
        # File Number (read-only)
        self.label_fileNumber = QLabel(self.closing_data['file_number'])
        self.label_fileNumber.setStyleSheet("font-weight: bold;")
        form.addRow("File Number:", self.label_fileNumber)
        
        # Borrower Name
        self.lineEdit_borrowerName = QLineEdit()
        self.lineEdit_borrowerName.setPlaceholderText("e.g., JOHN DOE")
        form.addRow("Borrower Name:", self.lineEdit_borrowerName)
        
        # Property Address
        self.lineEdit_propertyAddress = QLineEdit()
        self.lineEdit_propertyAddress.setPlaceholderText("e.g., 123 MAIN ST, COLUMBIA, SC 29201")
        form.addRow("Property Address:", self.lineEdit_propertyAddress)
        
        # Loan Amount
        self.lineEdit_loanAmount = QLineEdit()
        self.lineEdit_loanAmount.setPlaceholderText("e.g., $250,000.00")
        form.addRow("Loan Amount:", self.lineEdit_loanAmount)
        
        # Lender
        self.lineEdit_lender = QLineEdit()
        self.lineEdit_lender.setPlaceholderText("e.g., SPRING EQ, LLC")
        form.addRow("Lender:", self.lineEdit_lender)
        
        # Closing Date
        self.lineEdit_closingDate = QLineEdit()
        self.lineEdit_closingDate.setPlaceholderText("e.g., 12/15/2025")
        form.addRow("Closing Date:", self.lineEdit_closingDate)
        
        layout.addLayout(form)
        
        # Status label
        self.label_status = QLabel()
        self.label_status.setWordWrap(True)
        self.label_status.setStyleSheet("padding: 10px;")
        layout.addWidget(self.label_status)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.pushButton_regenerate = QPushButton("Regenerate Cover Sheets")
        self.pushButton_regenerate.setStyleSheet(
            "QPushButton { background-color: #0078d4; color: white; padding: 10px 20px; }"
            "QPushButton:hover { background-color: #106ebe; }"
        )
        self.pushButton_regenerate.clicked.connect(self._on_regenerate)
        button_layout.addWidget(self.pushButton_regenerate)
        
        button_layout.addStretch()
        
        self.pushButton_close = QPushButton("Close")
        self.pushButton_close.clicked.connect(self.accept)
        button_layout.addWidget(self.pushButton_close)
        
        layout.addLayout(button_layout)
    
    def _populate_fields(self) -> None:
        """Populate form fields with current data."""
        self.lineEdit_borrowerName.setText(self.closing_data.get('client_name', ''))
        self.lineEdit_propertyAddress.setText(self.closing_data.get('property_address', ''))
        self.lineEdit_loanAmount.setText(self.closing_data.get('loan_amount', ''))
        self.lineEdit_lender.setText(self.closing_data.get('lender', ''))
        self.lineEdit_closingDate.setText(self.closing_data.get('closing_date', ''))
    
    def _on_regenerate(self) -> None:
        """Handle regenerate button click."""
        # Collect overrides (only non-empty fields)
        overrides = {}
        
        borrower = self.lineEdit_borrowerName.text().strip()
        if borrower:
            overrides['borrower_name'] = borrower
        
        address = self.lineEdit_propertyAddress.text().strip()
        if address:
            overrides['property_address'] = address
        
        amount = self.lineEdit_loanAmount.text().strip()
        if amount:
            overrides['loan_amount'] = amount
        
        lender = self.lineEdit_lender.text().strip()
        if lender:
            overrides['lender'] = lender
        
        date = self.lineEdit_closingDate.text().strip()
        if date:
            overrides['closing_date'] = date
        
        # Show processing state
        self.pushButton_regenerate.setEnabled(False)
        self.pushButton_regenerate.setText("Regenerating...")
        self.label_status.setText("Regenerating cover sheets...")
        self.label_status.setStyleSheet(
            "padding: 10px; background-color: #fff3cd; border-radius: 5px;"
        )
        QApplication.processEvents()
        
        try:
            # Regenerate cover sheets
            result = self.file_manager.regenerate_cover_sheets(
                self.closing_data['file_number'],
                overrides=overrides if overrides else None
            )
            
            if result['success']:
                self.regenerated = True
                paths = []
                if result.get('cover_sheet_path'):
                    paths.append("Internal cover sheet")
                if result.get('client_cover_path'):
                    paths.append("Client cover sheet")
                
                self.label_status.setText(
                    f"✓ Successfully regenerated:\n" + "\n".join(f"  • {p}" for p in paths)
                )
                self.label_status.setStyleSheet(
                    "padding: 10px; background-color: #d4edda; border-radius: 5px; color: #155724;"
                )
            else:
                self.label_status.setText(f"✗ Error: {result.get('error', 'Unknown error')}")
                self.label_status.setStyleSheet(
                    "padding: 10px; background-color: #f8d7da; border-radius: 5px; color: #721c24;"
                )
        except Exception as e:
            self.label_status.setText(f"✗ Error: {str(e)}")
            self.label_status.setStyleSheet(
                "padding: 10px; background-color: #f8d7da; border-radius: 5px; color: #721c24;"
            )
        finally:
            self.pushButton_regenerate.setEnabled(True)
            self.pushButton_regenerate.setText("Regenerate Cover Sheets")
    
    def was_regenerated(self) -> bool:
        """Return whether cover sheets were regenerated."""
        return self.regenerated


class EditClosingDialog(QDialog):
    """
    Dialog for editing closing details.
    
    Allows modification of client name, property address, closing date,
    lender, loan amount, status, and notes.
    """
    
    def __init__(self, closing_data: Dict[str, Any], status_options: List[str], file_manager: Optional['ClosingFileManager'] = None, parent=None):
        super().__init__(parent)
        self.closing_data = closing_data
        self.status_options = status_options
        self.file_manager = file_manager
        self.result_data: Optional[Dict[str, Any]] = None
        
        self._setup_ui()
        self._populate_fields()
    
    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        self.setWindowTitle(f"Edit Closing - {self.closing_data['file_number']}")
        self.setMinimumWidth(500)
        
        layout = QVBoxLayout(self)
        
        # Form layout
        form = QFormLayout()
        
        # File Number (read-only)
        self.label_fileNumber = QLabel(self.closing_data['file_number'])
        self.label_fileNumber.setStyleSheet("font-weight: bold;")
        form.addRow("File Number:", self.label_fileNumber)
        
        # Client Name
        self.lineEdit_clientName = QLineEdit()
        form.addRow("Client Name:*", self.lineEdit_clientName)
        
        # Property Address
        self.lineEdit_propertyAddress = QLineEdit()
        form.addRow("Property Address:", self.lineEdit_propertyAddress)
        
        # Closing Date
        self.dateEdit_closingDate = QDateEdit()
        self.dateEdit_closingDate.setCalendarPopup(True)
        self.dateEdit_closingDate.setDisplayFormat("yyyy-MM-dd")
        form.addRow("Closing Date:", self.dateEdit_closingDate)
        
        # Signing Time
        self.timeEdit_signingTime = QTimeEdit()
        self.timeEdit_signingTime.setDisplayFormat("h:mm AP")
        self.timeEdit_signingTime.setTime(QTime(12, 0))  # Default noon
        form.addRow("Signing Time:", self.timeEdit_signingTime)
        
        # Lender
        self.lineEdit_lender = QLineEdit()
        form.addRow("Lender:", self.lineEdit_lender)
        
        # Loan Amount
        self.lineEdit_loanAmount = QLineEdit()
        form.addRow("Loan Amount:", self.lineEdit_loanAmount)
        
        # Status
        self.comboBox_status = QComboBox()
        for status in self.status_options:
            self.comboBox_status.addItem(status)
        form.addRow("Status:", self.comboBox_status)
        
        # Notes
        self.textEdit_notes = QTextEdit()
        self.textEdit_notes.setMaximumHeight(100)
        form.addRow("Notes:", self.textEdit_notes)
        
        layout.addLayout(form)
        
        # Info section
        info_label = QLabel(
            f"Created: {self.closing_data.get('date_added', '')[:10]} | "
            f"Pages: {self.closing_data.get('total_pages', 0)}"
        )
        info_label.setStyleSheet("color: #666; font-style: italic;")
        layout.addWidget(info_label)
        
        # Cover Sheet button
        if self.file_manager:
            self.pushButton_coverSheet = QPushButton("📄 Edit Cover Sheet...")
            self.pushButton_coverSheet.setToolTip("Edit and regenerate cover sheets with corrected data")
            self.pushButton_coverSheet.clicked.connect(self._on_edit_cover_sheet)
            layout.addWidget(self.pushButton_coverSheet)
        
        # Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_save)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def _populate_fields(self) -> None:
        """Populate form fields with current data."""
        self.lineEdit_clientName.setText(self.closing_data.get('client_name', ''))
        self.lineEdit_propertyAddress.setText(self.closing_data.get('property_address', ''))
        self.lineEdit_lender.setText(self.closing_data.get('lender', ''))
        self.lineEdit_loanAmount.setText(self.closing_data.get('loan_amount', ''))
        self.textEdit_notes.setText(self.closing_data.get('notes', ''))
        
        # Set closing date
        closing_date = self.closing_data.get('closing_date', '')
        if closing_date:
            try:
                parts = closing_date.split('-')
                if len(parts) == 3:
                    self.dateEdit_closingDate.setDate(
                        QDate(int(parts[0]), int(parts[1]), int(parts[2]))
                    )
            except Exception:
                self.dateEdit_closingDate.setDate(QDate.currentDate())
        else:
            self.dateEdit_closingDate.setDate(QDate.currentDate())
        
        # Set signing time
        signing_time = self.closing_data.get('signing_time', '')
        if signing_time:
            try:
                parts = signing_time.split(':')
                if len(parts) >= 2:
                    self.timeEdit_signingTime.setTime(
                        QTime(int(parts[0]), int(parts[1]))
                    )
            except Exception:
                self.timeEdit_signingTime.setTime(QTime(12, 0))
        else:
            self.timeEdit_signingTime.setTime(QTime(12, 0))
        
        # Set status
        current_status = self.closing_data.get('status', 'Active')
        index = self.comboBox_status.findText(current_status)
        if index >= 0:
            self.comboBox_status.setCurrentIndex(index)
    
    def _on_save(self) -> None:
        """Handle save button click."""
        client_name = self.lineEdit_clientName.text().strip()
        
        if not client_name:
            QMessageBox.warning(self, "Validation Error", "Client name is required.")
            return
        
        self.result_data = {
            'client_name': client_name,
            'property_address': self.lineEdit_propertyAddress.text().strip(),
            'closing_date': self.dateEdit_closingDate.date().toString("yyyy-MM-dd"),
            'signing_time': self.timeEdit_signingTime.time().toString("HH:mm"),
            'lender': self.lineEdit_lender.text().strip(),
            'loan_amount': self.lineEdit_loanAmount.text().strip(),
            'status': self.comboBox_status.currentText(),
            'notes': self.textEdit_notes.toPlainText().strip()
        }
        
        self.accept()
    
    def _on_edit_cover_sheet(self) -> None:
        """Open the cover sheet edit dialog."""
        if not self.file_manager:
            return
        
        # Use current form values for the cover sheet dialog
        current_data = {
            'file_number': self.closing_data['file_number'],
            'client_name': self.lineEdit_clientName.text().strip(),
            'property_address': self.lineEdit_propertyAddress.text().strip(),
            'loan_amount': self.lineEdit_loanAmount.text().strip(),
            'lender': self.lineEdit_lender.text().strip(),
            'closing_date': self.dateEdit_closingDate.date().toString("yyyy-MM-dd"),
            'folder_path': self.closing_data.get('folder_path', ''),
            'total_pages': self.closing_data.get('total_pages', 0),
            'letter_pages': self.closing_data.get('letter_pages', 0),
            'legal_pages': self.closing_data.get('legal_pages', 0),
            'other_pages': self.closing_data.get('other_pages', 0),
        }
        
        dialog = CoverSheetEditDialog(current_data, self.file_manager, self)
        dialog.exec()
    
    def get_updated_data(self) -> Optional[Dict[str, Any]]:
        """Return the updated data if saved, None otherwise."""
        return self.result_data


class ConflictWarningDialog(QDialog):
    """
    Dialog to display scheduling conflicts and let user decide.
    
    Shows conflict details and offers options to proceed anyway or cancel.
    """
    
    def __init__(self, conflicts: List[Dict[str, Any]], parent=None):
        super().__init__(parent)
        self.conflicts = conflicts
        self.proceed = False
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        self.setWindowTitle("⚠️ Scheduling Conflict Detected")
        self.setMinimumWidth(500)
        self.setMinimumHeight(300)
        
        layout = QVBoxLayout(self)
        
        # Header
        header = QLabel("The following scheduling conflicts were detected:")
        header.setFont(QFont("", 11, QFont.Weight.Bold))
        header.setStyleSheet("color: #cc6600;")
        layout.addWidget(header)
        
        # Conflicts list
        conflicts_text = QTextEdit()
        conflicts_text.setReadOnly(True)
        conflicts_text.setStyleSheet(
            "QTextEdit { background-color: #fff9e6; border: 1px solid #cc6600; "
            "padding: 10px; font-family: Consolas, monospace; }"
        )
        
        # Build conflict messages
        messages = []
        for i, conflict in enumerate(self.conflicts, 1):
            severity_icon = "🔴" if conflict['severity'] == 'error' else "🟡"
            messages.append(f"{severity_icon} Conflict #{i}\n{conflict['message']}\n")
        
        conflicts_text.setText("\n".join(messages))
        layout.addWidget(conflicts_text)
        
        # Warning note
        note = QLabel(
            "You may still proceed, but you risk being late or missing an appointment."
        )
        note.setStyleSheet("color: #666; font-style: italic; padding: 5px;")
        note.setWordWrap(True)
        layout.addWidget(note)
        
        # Buttons
        button_layout = QHBoxLayout()
        
        self.btn_cancel = QPushButton("Cancel - Don't Add")
        self.btn_cancel.setStyleSheet(
            "QPushButton { background-color: #28a745; color: white; padding: 10px 20px; }"
            "QPushButton:hover { background-color: #218838; }"
        )
        self.btn_cancel.clicked.connect(self.reject)
        button_layout.addWidget(self.btn_cancel)
        
        button_layout.addStretch()
        
        self.btn_proceed = QPushButton("Proceed Anyway")
        self.btn_proceed.setStyleSheet(
            "QPushButton { background-color: #dc3545; color: white; padding: 10px 20px; }"
            "QPushButton:hover { background-color: #c82333; }"
        )
        self.btn_proceed.clicked.connect(self._on_proceed)
        button_layout.addWidget(self.btn_proceed)
        
        layout.addLayout(button_layout)
    
    def _on_proceed(self) -> None:
        """Handle proceed button click."""
        self.proceed = True
        self.accept()
    
    def should_proceed(self) -> bool:
        """Return whether user chose to proceed."""
        return self.proceed


class WorkflowCheckBox(QCheckBox):
    """
    Custom checkbox for workflow steps with timestamp tracking.
    
    Signals:
        workflow_changed: Emitted with (file_number, step, checked)
    """
    workflow_changed = pyqtSignal(str, str, bool)
    
    def __init__(self, file_number: str, step: str, timestamp: Optional[str] = None):
        super().__init__()
        self.file_number = file_number
        self.step = step
        self.timestamp = timestamp
        
        if timestamp:
            self.setChecked(True)
            self.setToolTip(f"Completed: {timestamp}")
        
        self.stateChanged.connect(self._on_state_changed)
    
    def _on_state_changed(self, state: int) -> None:
        """Handle checkbox state change."""
        checked = state == Qt.CheckState.Checked.value
        self.workflow_changed.emit(self.file_number, self.step, checked)


class ExtractionThread(QThread):
    """Background thread for extracting loan data from PDFs."""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    
    def __init__(self, pdf_path: str):
        super().__init__()
        self.pdf_path = pdf_path
    
    def run(self):
        file_manager = None
        try:
            file_manager = ClosingFileManager()
            result = file_manager.extract_loan_data(self.pdf_path)
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            if file_manager:
                file_manager.close()


class ProcessingThread(QThread):
    """Background thread for PDF processing."""
    finished = pyqtSignal(dict)
    error = pyqtSignal(str)
    progress = pyqtSignal(str)
    
    def __init__(
        self,
        pdf_path: str,
        client_name: str,
        property_address: str,
        closing_date: Optional[str],
        signing_time: Optional[str],
        status: str,
        notes: str
    ):
        super().__init__()
        self.pdf_path = pdf_path
        self.client_name = client_name
        self.property_address = property_address
        self.closing_date = closing_date
        self.signing_time = signing_time
        self.status = status
        self.notes = notes
    
    def run(self):
        file_manager = None
        try:
            self.progress.emit("Initializing...")
            file_manager = ClosingFileManager()
            
            self.progress.emit("Creating closing record...")
            result = file_manager.process_new_closing(
                pdf_path=self.pdf_path,
                client_name=self.client_name,
                property_address=self.property_address,
                closing_date=self.closing_date,
                signing_time=self.signing_time,
                status=self.status,
                notes=self.notes
            )
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))
        finally:
            if file_manager:
                file_manager.close()


class MainWindow(QMainWindow):
    """
    Main application window for Closing Manager.
    
    Features:
        - Active tab with workflow checkboxes and search
        - Resolved tab for completed closings with search
        - Calendar tab for date-based view
        - New Closing form with auto-extraction and ICS export
        - Edit dialog for modifying closing details
        - PDF page size splitting
    """
    
    def __init__(self):
        super().__init__()
        self.file_manager = ClosingFileManager()
        self.ics_generator = ICSGenerator()
        self.processing_thread: Optional[ProcessingThread] = None
        self.extraction_thread: Optional[ExtractionThread] = None
        
        # Store last created closing for ICS export
        self._last_created_closing: Optional[Dict[str, Any]] = None
        
        # Search debounce timers
        self.active_search_timer = QTimer()
        self.active_search_timer.setSingleShot(True)
        self.active_search_timer.timeout.connect(self._load_active_closings)
        
        self.resolved_search_timer = QTimer()
        self.resolved_search_timer.setSingleShot(True)
        self.resolved_search_timer.timeout.connect(self._load_resolved_closings)
        
        # Cache for all closings (for search filtering)
        self._all_active_closings: List[Dict[str, Any]] = []
        self._all_resolved_closings: List[Dict[str, Any]] = []
        self._all_closings_for_calendar: List[Dict[str, Any]] = []
        
        self._setup_ui()
        self._connect_signals()
        self._load_data()
        
        logger.info("MainWindow initialized")
    
    def _setup_ui(self) -> None:
        """Set up the user interface."""
        self.setWindowTitle("Closing Manager")
        self.setMinimumSize(1400, 800)
        
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        
        # Create tab widget
        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)
        
        # Create tabs
        self._create_active_tab()
        self._create_resolved_tab()
        self._create_calendar_tab()
        self._create_offers_tab()
        self._create_new_closing_tab()
        
        # Status bar
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        
        self.progressBar = QProgressBar()
        self.progressBar.setVisible(False)
        self.statusBar.addPermanentWidget(self.progressBar)
        
        self._update_status_bar()
    
    def _create_active_tab(self) -> None:
        """Create the active closings tab with workflow tracking."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Header row 1: Title and filters
        header_layout = QHBoxLayout()
        
        title_label = QLabel("Active Closings")
        title_label.setFont(QFont("", 14, QFont.Weight.Bold))
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        
        # Year filter
        header_layout.addWidget(QLabel("Year:"))
        self.comboBox_activeYear = QComboBox()
        self.comboBox_activeYear.addItem("All", None)
        current_year = datetime.now().year
        for year in range(current_year, current_year - 5, -1):
            self.comboBox_activeYear.addItem(str(year), year)
        header_layout.addWidget(self.comboBox_activeYear)
        
        self.pushButton_refreshActive = QPushButton("Refresh")
        header_layout.addWidget(self.pushButton_refreshActive)
        
        layout.addLayout(header_layout)
        
        # Header row 2: Search bar
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self.lineEdit_activeSearch = QLineEdit()
        self.lineEdit_activeSearch.setPlaceholderText("Search by file #, client, address, lender...")
        self.lineEdit_activeSearch.setClearButtonEnabled(True)
        search_layout.addWidget(self.lineEdit_activeSearch)
        layout.addLayout(search_layout)
        
        # Active closings table
        self.tableWidget_active = QTableWidget()
        self.tableWidget_active.setColumnCount(13)
        self.tableWidget_active.setHorizontalHeaderLabels([
            "File #", "Client", "Property Address", "Closing Date",
            "Pages", "Printed", "Signed", "Scanned", "Approved",
            "Date Added", "Status", "", ""
        ])
        
        header = self.tableWidget_active.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(10, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(11, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(12, QHeaderView.ResizeMode.Fixed)
        self.tableWidget_active.setColumnWidth(11, 50)
        self.tableWidget_active.setColumnWidth(12, 50)
        
        self.tableWidget_active.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tableWidget_active.setAlternatingRowColors(True)
        self.tableWidget_active.setSortingEnabled(False)
        
        layout.addWidget(self.tableWidget_active)
        
        # Statistics
        stats_layout = QHBoxLayout()
        self.label_activeStats = QLabel()
        self.label_activeStats.setStyleSheet("color: #666;")
        stats_layout.addWidget(self.label_activeStats)
        stats_layout.addStretch()
        layout.addLayout(stats_layout)
        
        self.tabs.addTab(tab, "Active")
    
    def _create_resolved_tab(self) -> None:
        """Create the resolved closings tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Header row 1: Title and filters
        header_layout = QHBoxLayout()
        
        title_label = QLabel("Resolved Closings")
        title_label.setFont(QFont("", 14, QFont.Weight.Bold))
        header_layout.addWidget(title_label)
        
        header_layout.addStretch()
        
        # Year filter
        header_layout.addWidget(QLabel("Year:"))
        self.comboBox_resolvedYear = QComboBox()
        self.comboBox_resolvedYear.addItem("All", None)
        current_year = datetime.now().year
        for year in range(current_year, current_year - 5, -1):
            self.comboBox_resolvedYear.addItem(str(year), year)
        header_layout.addWidget(self.comboBox_resolvedYear)
        
        self.pushButton_refreshResolved = QPushButton("Refresh")
        header_layout.addWidget(self.pushButton_refreshResolved)
        
        layout.addLayout(header_layout)
        
        # Header row 2: Search bar
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self.lineEdit_resolvedSearch = QLineEdit()
        self.lineEdit_resolvedSearch.setPlaceholderText("Search by file #, client, address, lender...")
        self.lineEdit_resolvedSearch.setClearButtonEnabled(True)
        search_layout.addWidget(self.lineEdit_resolvedSearch)
        layout.addLayout(search_layout)
        
        # Resolved closings table
        self.tableWidget_resolved = QTableWidget()
        self.tableWidget_resolved.setColumnCount(11)
        self.tableWidget_resolved.setHorizontalHeaderLabels([
            "File #", "Client", "Property Address", "Closing Date",
            "Pages", "Printed", "Signed", "Scanned", "Approved", "", ""
        ])
        
        header = self.tableWidget_resolved.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(8, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(9, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(10, QHeaderView.ResizeMode.Fixed)
        self.tableWidget_resolved.setColumnWidth(9, 50)
        self.tableWidget_resolved.setColumnWidth(10, 80)
        
        self.tableWidget_resolved.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tableWidget_resolved.setAlternatingRowColors(True)
        
        layout.addWidget(self.tableWidget_resolved)
        
        # Statistics
        stats_layout = QHBoxLayout()
        self.label_resolvedStats = QLabel()
        self.label_resolvedStats.setStyleSheet("color: #666;")
        stats_layout.addWidget(self.label_resolvedStats)
        stats_layout.addStretch()
        layout.addLayout(stats_layout)
        
        self.tabs.addTab(tab, "Resolved")
    
    def _create_calendar_tab(self) -> None:
        """Create the calendar view tab with day schedule."""
        tab = QWidget()
        layout = QHBoxLayout(tab)
        
        # Left side: Calendar
        calendar_group = QGroupBox("Select Date")
        calendar_layout = QVBoxLayout(calendar_group)
        
        self.calendarWidget = QCalendarWidget()
        self.calendarWidget.setGridVisible(True)
        self.calendarWidget.setMinimumWidth(350)
        calendar_layout.addWidget(self.calendarWidget)
        
        # Refresh button
        self.pushButton_refreshCalendar = QPushButton("Refresh Calendar")
        calendar_layout.addWidget(self.pushButton_refreshCalendar)
        
        # Legend
        legend_label = QLabel(
            "<b>Legend:</b><br>"
            "🔵 Blue = Has closing scheduled"
        )
        legend_label.setStyleSheet("color: #666; padding: 10px;")
        calendar_layout.addWidget(legend_label)
        
        calendar_layout.addStretch()
        layout.addWidget(calendar_group)
        
        # Middle: Closings list
        details_group = QGroupBox("Closings for Selected Date")
        details_layout = QVBoxLayout(details_group)
        
        self.label_selectedDate = QLabel()
        self.label_selectedDate.setFont(QFont("", 12, QFont.Weight.Bold))
        details_layout.addWidget(self.label_selectedDate)
        
        self.listWidget_calendarClosings = QListWidget()
        self.listWidget_calendarClosings.setAlternatingRowColors(True)
        details_layout.addWidget(self.listWidget_calendarClosings)
        
        # Action buttons
        btn_layout = QHBoxLayout()
        
        self.pushButton_calendarOpen = QPushButton("Open Folder")
        self.pushButton_calendarOpen.setEnabled(False)
        btn_layout.addWidget(self.pushButton_calendarOpen)
        
        self.pushButton_calendarEdit = QPushButton("Edit")
        self.pushButton_calendarEdit.setEnabled(False)
        btn_layout.addWidget(self.pushButton_calendarEdit)
        
        self.pushButton_calendarExportICS = QPushButton("Export to Outlook")
        self.pushButton_calendarExportICS.setEnabled(False)
        btn_layout.addWidget(self.pushButton_calendarExportICS)
        
        details_layout.addLayout(btn_layout)
        
        layout.addWidget(details_group, stretch=1)
        
        # Right side: Day Schedule with drive times
        schedule_group = QGroupBox("Day Schedule")
        schedule_layout = QVBoxLayout(schedule_group)
        
        # Calculate schedule button
        self.pushButton_calcSchedule = QPushButton("🚗 Calculate Drive Times")
        self.pushButton_calcSchedule.setStyleSheet(
            "QPushButton { background-color: #0078d4; color: white; padding: 8px; }"
            "QPushButton:hover { background-color: #106ebe; }"
        )
        schedule_layout.addWidget(self.pushButton_calcSchedule)
        
        # Schedule display
        self.textEdit_daySchedule = QTextEdit()
        self.textEdit_daySchedule.setReadOnly(True)
        self.textEdit_daySchedule.setStyleSheet(
            "QTextEdit { font-family: Consolas, monospace; font-size: 12pt; }"
        )
        self.textEdit_daySchedule.setPlaceholderText(
            "Click 'Calculate Drive Times' to see your day's schedule with travel times between appointments."
        )
        schedule_layout.addWidget(self.textEdit_daySchedule)
        
        # Summary label
        self.label_scheduleSummary = QLabel()
        self.label_scheduleSummary.setStyleSheet("color: #666; padding: 5px;")
        self.label_scheduleSummary.setWordWrap(True)
        schedule_layout.addWidget(self.label_scheduleSummary)
        
        layout.addWidget(schedule_group, stretch=1)
        
        self.tabs.addTab(tab, "Calendar")
    
    def _create_offers_tab(self) -> None:
        """Create the offers/availability checking tab."""
        self.offers_widget = OffersWidget(self.file_manager, self)
        self.tabs.addTab(self.offers_widget, "Offers")
    
    def _create_new_closing_tab(self) -> None:
        """Create the new closing form tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        
        # Left side: Form
        form_group = QGroupBox("New Closing")
        form_layout = QGridLayout(form_group)
        
        # PDF Selection
        form_layout.addWidget(QLabel("PDF File:"), 0, 0)
        pdf_layout = QHBoxLayout()
        self.lineEdit_pdfPath = QLineEdit()
        self.lineEdit_pdfPath.setReadOnly(True)
        self.lineEdit_pdfPath.setPlaceholderText("Select a PDF file...")
        pdf_layout.addWidget(self.lineEdit_pdfPath)
        
        self.pushButton_browsePdf = QPushButton("Browse...")
        pdf_layout.addWidget(self.pushButton_browsePdf)
        form_layout.addLayout(pdf_layout, 0, 1)
        
        # Client Name
        form_layout.addWidget(QLabel("Client Name:*"), 1, 0)
        self.lineEdit_clientName = QLineEdit()
        self.lineEdit_clientName.setPlaceholderText("e.g., Smith")
        form_layout.addWidget(self.lineEdit_clientName, 1, 1)
        
        # Property Address
        form_layout.addWidget(QLabel("Property Address:"), 2, 0)
        self.lineEdit_propertyAddress = QLineEdit()
        self.lineEdit_propertyAddress.setPlaceholderText("e.g., 123 Main St, Columbia SC")
        form_layout.addWidget(self.lineEdit_propertyAddress, 2, 1)
        
        # Closing Date
        form_layout.addWidget(QLabel("Closing Date:"), 3, 0)
        self.dateEdit_closingDate = QDateEdit()
        self.dateEdit_closingDate.setCalendarPopup(True)
        self.dateEdit_closingDate.setDate(QDate.currentDate())
        self.dateEdit_closingDate.setDisplayFormat("yyyy-MM-dd")
        form_layout.addWidget(self.dateEdit_closingDate, 3, 1)
        
        # Signing Time
        form_layout.addWidget(QLabel("Signing Time:"), 4, 0)
        self.timeEdit_signingTime = QTimeEdit()
        self.timeEdit_signingTime.setDisplayFormat("h:mm AP")
        self.timeEdit_signingTime.setTime(QTime(12, 0))  # Default noon
        form_layout.addWidget(self.timeEdit_signingTime, 4, 1)
        
        # Lender
        form_layout.addWidget(QLabel("Lender:"), 5, 0)
        self.lineEdit_lender = QLineEdit()
        self.lineEdit_lender.setPlaceholderText("e.g., Spring EQ, LLC")
        form_layout.addWidget(self.lineEdit_lender, 5, 1)
        
        # Loan Amount
        form_layout.addWidget(QLabel("Loan Amount:"), 6, 0)
        self.lineEdit_loanAmount = QLineEdit()
        self.lineEdit_loanAmount.setPlaceholderText("e.g., $51,200.00")
        form_layout.addWidget(self.lineEdit_loanAmount, 6, 1)
        
        # Status
        form_layout.addWidget(QLabel("Status:"), 7, 0)
        self.comboBox_status = QComboBox()
        for status in self.file_manager.get_status_options():
            self.comboBox_status.addItem(status)
        form_layout.addWidget(self.comboBox_status, 7, 1)
        
        # Notes
        form_layout.addWidget(QLabel("Notes:"), 8, 0, Qt.AlignmentFlag.AlignTop)
        self.textEdit_notes = QTextEdit()
        self.textEdit_notes.setMaximumHeight(100)
        form_layout.addWidget(self.textEdit_notes, 8, 1)
        
        # Extraction status
        self.label_extraction = QLabel()
        self.label_extraction.setWordWrap(True)
        self.label_extraction.setStyleSheet(
            "QLabel { padding: 5px; border-radius: 3px; color: #666; font-style: italic; }"
        )
        form_layout.addWidget(self.label_extraction, 9, 0, 1, 2)
        
        # Process button
        self.pushButton_process = QPushButton("Process Closing")
        self.pushButton_process.setEnabled(False)
        self.pushButton_process.setMinimumHeight(40)
        font = self.pushButton_process.font()
        font.setBold(True)
        self.pushButton_process.setFont(font)
        form_layout.addWidget(self.pushButton_process, 10, 0, 1, 2)
        
        # Result display
        self.label_result = QLabel()
        self.label_result.setWordWrap(True)
        self.label_result.setStyleSheet("QLabel { padding: 10px; border-radius: 5px; }")
        form_layout.addWidget(self.label_result, 11, 0, 1, 2)
        
        # Export to Outlook button (hidden until closing created)
        self.pushButton_exportOutlook = QPushButton("📅 Add to Outlook Calendar")
        self.pushButton_exportOutlook.setVisible(False)
        self.pushButton_exportOutlook.setStyleSheet(
            "QPushButton { background-color: #0078d4; color: white; padding: 8px; }"
            "QPushButton:hover { background-color: #106ebe; }"
        )
        form_layout.addWidget(self.pushButton_exportOutlook, 12, 0, 1, 2)
        
        form_layout.setRowStretch(13, 1)
        splitter.addWidget(form_group)
        
        # Right side: Recent downloads
        downloads_group = QGroupBox("Recent Downloads")
        downloads_layout = QVBoxLayout(downloads_group)
        
        self.tableWidget_downloads = QTableWidget()
        self.tableWidget_downloads.setColumnCount(3)
        self.tableWidget_downloads.setHorizontalHeaderLabels(["Filename", "Size", "Modified"])
        
        header = self.tableWidget_downloads.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        
        self.tableWidget_downloads.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tableWidget_downloads.setAlternatingRowColors(True)
        
        downloads_layout.addWidget(self.tableWidget_downloads)
        
        self.pushButton_refreshDownloads = QPushButton("Refresh")
        downloads_layout.addWidget(self.pushButton_refreshDownloads)
        
        splitter.addWidget(downloads_group)
        splitter.setSizes([500, 400])
        
        layout.addWidget(splitter)
        self.tabs.addTab(tab, "New Closing")
    
    def _connect_signals(self) -> None:
        """Connect UI signals to slots."""
        # Active tab
        self.pushButton_refreshActive.clicked.connect(self._refresh_active_closings)
        self.comboBox_activeYear.currentIndexChanged.connect(self._refresh_active_closings)
        self.tableWidget_active.doubleClicked.connect(self._on_active_double_click)
        self.lineEdit_activeSearch.textChanged.connect(self._on_active_search_changed)
        
        # Resolved tab
        self.pushButton_refreshResolved.clicked.connect(self._refresh_resolved_closings)
        self.comboBox_resolvedYear.currentIndexChanged.connect(self._refresh_resolved_closings)
        self.tableWidget_resolved.doubleClicked.connect(self._on_resolved_double_click)
        self.lineEdit_resolvedSearch.textChanged.connect(self._on_resolved_search_changed)
        
        # Calendar tab
        self.calendarWidget.selectionChanged.connect(self._on_calendar_date_selected)
        self.pushButton_refreshCalendar.clicked.connect(self._refresh_calendar)
        self.listWidget_calendarClosings.itemSelectionChanged.connect(self._on_calendar_closing_selected)
        self.listWidget_calendarClosings.itemDoubleClicked.connect(self._on_calendar_closing_double_clicked)
        self.pushButton_calendarOpen.clicked.connect(self._on_calendar_open_folder)
        self.pushButton_calendarEdit.clicked.connect(self._on_calendar_edit)
        self.pushButton_calendarExportICS.clicked.connect(self._on_calendar_export_ics)
        self.pushButton_calcSchedule.clicked.connect(self._calculate_day_schedule)
        
        # New Closing tab
        self.pushButton_browsePdf.clicked.connect(self._browse_pdf)
        self.pushButton_process.clicked.connect(self._process_closing)
        self.pushButton_refreshDownloads.clicked.connect(self._load_downloads)
        self.tableWidget_downloads.doubleClicked.connect(self._select_download)
        self.lineEdit_clientName.textChanged.connect(self._validate_form)
        self.lineEdit_pdfPath.textChanged.connect(self._validate_form)
        self.pushButton_exportOutlook.clicked.connect(self._export_last_closing_to_outlook)
    
    def _load_data(self) -> None:
        """Load initial data into the UI."""
        self._refresh_active_closings()
        self._refresh_resolved_closings()
        self._refresh_calendar()
        self._load_downloads()
        self._on_calendar_date_selected()
    
    def _on_active_search_changed(self) -> None:
        """Handle search text change with debounce."""
        self.active_search_timer.start(300)
    
    def _on_resolved_search_changed(self) -> None:
        """Handle search text change with debounce."""
        self.resolved_search_timer.start(300)
    
    def _refresh_active_closings(self) -> None:
        """Refresh active closings from database."""
        year_filter = self.comboBox_activeYear.currentData()
        self._all_active_closings = self.file_manager.get_active_closings(year_filter)
        self._load_active_closings()
    
    def _refresh_resolved_closings(self) -> None:
        """Refresh resolved closings from database."""
        year_filter = self.comboBox_resolvedYear.currentData()
        self._all_resolved_closings = self.file_manager.get_resolved_closings(year_filter)
        self._load_resolved_closings()
    
    def _refresh_calendar(self) -> None:
        """Refresh calendar data and highlights."""
        # Get all closings for calendar highlighting
        self._all_closings_for_calendar = self.file_manager.get_all_closings()
        self._highlight_calendar_dates()
        self._on_calendar_date_selected()
    
    def _highlight_calendar_dates(self) -> None:
        """Highlight dates that have closings."""
        # Reset all date formats
        self.calendarWidget.setDateTextFormat(QDate(), QTextCharFormat())
        
        # Create highlight format
        highlight_format = QTextCharFormat()
        highlight_format.setBackground(QBrush(QColor(100, 149, 237)))  # Cornflower blue
        highlight_format.setForeground(QBrush(QColor(255, 255, 255)))  # White text
        
        # Highlight dates with closings
        for closing in self._all_closings_for_calendar:
            closing_date = closing.get('closing_date', '')
            if closing_date:
                try:
                    parts = closing_date.split('-')
                    if len(parts) == 3:
                        qdate = QDate(int(parts[0]), int(parts[1]), int(parts[2]))
                        self.calendarWidget.setDateTextFormat(qdate, highlight_format)
                except Exception:
                    pass
    
    def _on_calendar_date_selected(self) -> None:
        """Handle calendar date selection."""
        selected_date = self.calendarWidget.selectedDate()
        date_str = selected_date.toString("yyyy-MM-dd")
        display_date = selected_date.toString("dddd, MMMM d, yyyy")
        
        self.label_selectedDate.setText(display_date)
        
        # Find closings for this date
        self.listWidget_calendarClosings.clear()
        
        for closing in self._all_closings_for_calendar:
            if closing.get('closing_date') == date_str:
                item = QListWidgetItem()
                status_icon = "✅" if closing.get('status') == 'Resolved' else "📋"
                signing_time = closing.get('signing_time', '')
                if signing_time:
                    try:
                        hour, minute = map(int, signing_time.split(':'))
                        period = 'AM' if hour < 12 else 'PM'
                        display_hour = hour if hour <= 12 else hour - 12
                        if display_hour == 0:
                            display_hour = 12
                        time_display = f" @ {display_hour}:{minute:02d} {period}"
                    except:
                        time_display = f" @ {signing_time}"
                else:
                    time_display = ""
                item.setText(
                    f"{status_icon} {closing['file_number']} - {closing['client_name']}{time_display}\n"
                    f"    {closing.get('property_address', 'No address')}"
                )
                item.setData(Qt.ItemDataRole.UserRole, closing)
                self.listWidget_calendarClosings.addItem(item)
        
        # Update button states
        has_closings = self.listWidget_calendarClosings.count() > 0
        if not has_closings:
            self.pushButton_calendarOpen.setEnabled(False)
            self.pushButton_calendarEdit.setEnabled(False)
            self.pushButton_calendarExportICS.setEnabled(False)
    
    def _on_calendar_closing_selected(self) -> None:
        """Handle selection of a closing in the calendar list."""
        selected = self.listWidget_calendarClosings.selectedItems()
        has_selection = len(selected) > 0
        
        self.pushButton_calendarOpen.setEnabled(has_selection)
        self.pushButton_calendarEdit.setEnabled(has_selection)
        self.pushButton_calendarExportICS.setEnabled(has_selection)
    
    def _on_calendar_closing_double_clicked(self, item: QListWidgetItem) -> None:
        """Handle double-click on calendar closing."""
        closing = item.data(Qt.ItemDataRole.UserRole)
        if closing and closing.get('folder_path'):
            self.file_manager.open_folder(closing['folder_path'])
    
    def _on_calendar_open_folder(self) -> None:
        """Open folder for selected calendar closing."""
        selected = self.listWidget_calendarClosings.selectedItems()
        if selected:
            closing = selected[0].data(Qt.ItemDataRole.UserRole)
            if closing and closing.get('folder_path'):
                self.file_manager.open_folder(closing['folder_path'])
    
    def _on_calendar_edit(self) -> None:
        """Edit selected calendar closing."""
        selected = self.listWidget_calendarClosings.selectedItems()
        if selected:
            closing = selected[0].data(Qt.ItemDataRole.UserRole)
            if closing:
                self._edit_closing(closing['file_number'])
    
    def _on_calendar_export_ics(self) -> None:
        """Export selected calendar closing to ICS."""
        selected = self.listWidget_calendarClosings.selectedItems()
        if selected:
            closing = selected[0].data(Qt.ItemDataRole.UserRole)
            if closing:
                self._export_closing_to_ics(closing)
    
    def _export_closing_to_ics(self, closing: Dict[str, Any]) -> None:
        """Export a closing to an ICS file."""
        # Get save location
        default_name = f"{closing['file_number']}_{closing['client_name']}_Closing.ics"
        
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Calendar Event",
            default_name,
            "iCalendar Files (*.ics)"
        )
        
        if file_path:
            ics_path = self.ics_generator.create_closing_event(
                file_number=closing['file_number'],
                client_name=closing['client_name'],
                property_address=closing.get('property_address', ''),
                closing_date=closing.get('closing_date', ''),
                lender=closing.get('lender', ''),
                loan_amount=closing.get('loan_amount', ''),
                notes=closing.get('notes', ''),
                output_path=file_path
            )
            
            if ics_path:
                reply = QMessageBox.question(
                    self,
                    "ICS Created",
                    f"Calendar event saved to:\n{ics_path}\n\nOpen in Outlook now?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
                )
                
                if reply == QMessageBox.StandardButton.Yes:
                    self.ics_generator.open_ics_file(ics_path)
            else:
                QMessageBox.warning(self, "Error", "Failed to create ICS file")
    
    def _calculate_day_schedule(self) -> None:
        """Calculate and display the day's schedule with drive times."""
        selected_date = self.calendarWidget.selectedDate()
        date_str = selected_date.toString("yyyy-MM-dd")
        display_date = selected_date.toString("dddd, MMMM d, yyyy")
        
        # Show loading state
        self.textEdit_daySchedule.setText("Calculating drive times...")
        self.label_scheduleSummary.setText("")
        self.pushButton_calcSchedule.setEnabled(False)
        QApplication.processEvents()  # Update UI
        
        try:
            # Get schedule from file manager
            schedule = self.file_manager.get_day_schedule(date_str)
            
            appointments = schedule.get('appointments', [])
            
            if not appointments:
                self.textEdit_daySchedule.setText(
                    f"No appointments scheduled for {display_date}."
                )
                self.label_scheduleSummary.setText("")
                return
            
            # Build schedule display
            lines = []
            lines.append(f"📅 SCHEDULE FOR {display_date.upper()}")
            lines.append("=" * 50)
            lines.append("")
            
            # Get home base from config
            home_base = self.file_manager.config.get('route_planning', {}).get('home_base', '')
            signing_duration = self.file_manager.config.get('route_planning', {}).get('signing_duration_minutes', 45)
            
            total_drive_time = 0
            previous_end_time = None
            
            for i, appt in enumerate(appointments):
                closing = appt['closing']
                drive_minutes = appt.get('drive_minutes', 0)
                drive_from = appt.get('drive_from_previous', '')
                
                signing_time = closing.get('signing_time', '')
                client = closing.get('client_name', 'Unknown')
                address = closing.get('property_address', 'No address')
                file_num = closing.get('file_number', '')
                
                # Format time
                if signing_time:
                    try:
                        hour, minute = map(int, signing_time.split(':'))
                        period = 'AM' if hour < 12 else 'PM'
                        display_hour = hour if hour <= 12 else hour - 12
                        if display_hour == 0:
                            display_hour = 12
                        time_str = f"{display_hour}:{minute:02d} {period}"
                        
                        # Calculate end time
                        end_minutes = hour * 60 + minute + signing_duration
                        end_hour = end_minutes // 60
                        end_min = end_minutes % 60
                        end_period = 'AM' if end_hour < 12 else 'PM'
                        end_display_hour = end_hour if end_hour <= 12 else end_hour - 12
                        if end_display_hour == 0:
                            end_display_hour = 12
                        end_str = f"{end_display_hour}:{end_min:02d} {end_period}"
                    except:
                        time_str = signing_time
                        end_str = "?"
                else:
                    time_str = "Time not set"
                    end_str = "?"
                
                # Show drive time from previous location
                if drive_from and drive_minutes > 0:
                    total_drive_time += drive_minutes
                    if i == 0 and home_base:
                        lines.append(f"🏠 Leave from: {home_base}")
                    lines.append(f"   🚗 Drive: ~{drive_minutes} min")
                    lines.append("")
                
                # Show appointment
                lines.append(f"📍 {time_str} - {end_str}")
                lines.append(f"   {file_num} - {client}")
                lines.append(f"   {address}")
                lines.append("")
            
            # Show drive home
            if appointments and home_base:
                last_address = appointments[-1]['closing'].get('property_address', '')
                if last_address:
                    # Calculate drive home (this is already included in schedule)
                    drive_home = schedule.get('total_drive_minutes', 0) - total_drive_time
                    if drive_home > 0:
                        lines.append(f"   🚗 Drive home: ~{drive_home} min")
                        lines.append(f"🏠 Arrive home: ~{schedule.get('last_return', 'Unknown')}")
                        total_drive_time = schedule.get('total_drive_minutes', 0)
            
            lines.append("")
            lines.append("=" * 50)
            
            self.textEdit_daySchedule.setText("\n".join(lines))
            
            # Summary
            num_appts = len(appointments)
            total_signing = num_appts * signing_duration
            summary = (
                f"{num_appts} appointment(s) | "
                f"~{total_signing} min signing | "
                f"~{total_drive_time} min driving"
            )
            self.label_scheduleSummary.setText(summary)
            
        except Exception as e:
            logger.error(f"Failed to calculate day schedule: {e}")
            self.textEdit_daySchedule.setText(f"Error calculating schedule: {e}")
            self.label_scheduleSummary.setText("")
        finally:
            self.pushButton_calcSchedule.setEnabled(True)
    
    def _export_last_closing_to_outlook(self) -> None:
        """Export the last created closing to Outlook."""
        if self._last_created_closing:
            self._export_closing_to_ics(self._last_created_closing)
    
    def _filter_closings(self, closings: List[Dict[str, Any]], search_text: str) -> List[Dict[str, Any]]:
        """Filter closings based on search text."""
        if not search_text:
            return closings
        
        search_lower = search_text.lower()
        filtered = []
        
        for closing in closings:
            searchable = ' '.join([
                str(closing.get('file_number', '')),
                str(closing.get('client_name', '')),
                str(closing.get('property_address', '')),
                str(closing.get('lender', '')),
                str(closing.get('loan_amount', ''))
            ]).lower()
            
            if search_lower in searchable:
                filtered.append(closing)
        
        return filtered
    
    def _load_active_closings(self) -> None:
        """Load active closings into the table with search filter."""
        search_text = self.lineEdit_activeSearch.text().strip()
        closings = self._filter_closings(self._all_active_closings, search_text)
        
        self.tableWidget_active.setRowCount(len(closings))
        
        for row, closing in enumerate(closings):
            self._populate_active_row(row, closing)
        
        self._update_active_statistics(closings)
        logger.debug(f"Loaded {len(closings)} active closings")
    
    def _populate_active_row(self, row: int, closing: Dict[str, Any]) -> None:
        """Populate a single row in the active closings table."""
        file_number = closing['file_number']
        
        # File Number
        item = QTableWidgetItem(file_number)
        item.setData(Qt.ItemDataRole.UserRole, closing)
        self.tableWidget_active.setItem(row, 0, item)
        
        # Client Name
        self.tableWidget_active.setItem(row, 1, QTableWidgetItem(closing['client_name']))
        
        # Property Address
        self.tableWidget_active.setItem(row, 2, QTableWidgetItem(closing.get('property_address', '')))
        
        # Closing Date + Time
        closing_date = closing.get('closing_date', '')
        signing_time = closing.get('signing_time', '')
        if signing_time:
            # Convert 24hr to 12hr format for display
            try:
                hour, minute = map(int, signing_time.split(':'))
                period = 'AM' if hour < 12 else 'PM'
                display_hour = hour if hour <= 12 else hour - 12
                if display_hour == 0:
                    display_hour = 12
                time_display = f"{display_hour}:{minute:02d} {period}"
                date_time_text = f"{closing_date} @ {time_display}"
            except:
                date_time_text = f"{closing_date} @ {signing_time}"
        else:
            date_time_text = closing_date
        self.tableWidget_active.setItem(row, 3, QTableWidgetItem(date_time_text))
        
        # Pages
        total = closing.get('total_pages', 0)
        letter = closing.get('letter_pages', 0)
        legal = closing.get('legal_pages', 0)
        pages_text = f"{total} ({letter}L/{legal}Lg)"
        pages_item = QTableWidgetItem(pages_text)
        pages_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tableWidget_active.setItem(row, 4, pages_item)
        
        # Workflow checkboxes
        steps = ['printed', 'signed', 'scanned', 'approved']
        for col, step in enumerate(steps, start=5):
            timestamp = closing.get(f'{step}_at')
            checkbox = WorkflowCheckBox(file_number, step, timestamp)
            checkbox.workflow_changed.connect(self._on_workflow_changed)
            
            widget = QWidget()
            layout = QHBoxLayout(widget)
            layout.addWidget(checkbox)
            layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.setContentsMargins(0, 0, 0, 0)
            self.tableWidget_active.setCellWidget(row, col, widget)
        
        # Date Added
        date_added = closing.get('date_added', '')[:10]
        self.tableWidget_active.setItem(row, 9, QTableWidgetItem(date_added))
        
        # Status
        status = closing.get('status', '')
        status_item = QTableWidgetItem(status)
        if status == 'Active':
            status_item.setBackground(QColor(200, 230, 255))
        elif status == 'Pending Docs':
            status_item.setBackground(QColor(255, 255, 200))
        elif status == 'Scheduled':
            status_item.setBackground(QColor(200, 255, 200))
        self.tableWidget_active.setItem(row, 10, status_item)
        
        # Edit button
        edit_btn = QPushButton("✎")
        edit_btn.setMaximumWidth(40)
        edit_btn.setToolTip("Edit closing details")
        edit_btn.clicked.connect(lambda checked, fn=file_number: self._edit_closing(fn))
        
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.addWidget(edit_btn)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(2, 2, 2, 2)
        self.tableWidget_active.setCellWidget(row, 11, widget)
        
        # Open Folder button
        open_btn = QPushButton("📁")
        open_btn.setMaximumWidth(40)
        open_btn.setToolTip("Open folder")
        open_btn.clicked.connect(lambda checked, fn=file_number: self._open_folder(fn))
        
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.addWidget(open_btn)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(2, 2, 2, 2)
        self.tableWidget_active.setCellWidget(row, 12, widget)
    
    def _load_resolved_closings(self) -> None:
        """Load resolved closings into the table with search filter."""
        search_text = self.lineEdit_resolvedSearch.text().strip()
        closings = self._filter_closings(self._all_resolved_closings, search_text)
        
        self.tableWidget_resolved.setRowCount(len(closings))
        
        for row, closing in enumerate(closings):
            self._populate_resolved_row(row, closing)
        
        self._update_resolved_statistics(closings)
        logger.debug(f"Loaded {len(closings)} resolved closings")
    
    def _populate_resolved_row(self, row: int, closing: Dict[str, Any]) -> None:
        """Populate a single row in the resolved closings table."""
        file_number = closing['file_number']
        
        # File Number
        item = QTableWidgetItem(file_number)
        item.setData(Qt.ItemDataRole.UserRole, closing)
        self.tableWidget_resolved.setItem(row, 0, item)
        
        # Client Name
        self.tableWidget_resolved.setItem(row, 1, QTableWidgetItem(closing['client_name']))
        
        # Property Address
        self.tableWidget_resolved.setItem(row, 2, QTableWidgetItem(closing.get('property_address', '')))
        
        # Closing Date
        self.tableWidget_resolved.setItem(row, 3, QTableWidgetItem(closing.get('closing_date', '')))
        
        # Pages
        total = closing.get('total_pages', 0)
        pages_item = QTableWidgetItem(str(total))
        pages_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tableWidget_resolved.setItem(row, 4, pages_item)
        
        # Workflow timestamps
        steps = ['printed', 'signed', 'scanned', 'approved']
        for col, step in enumerate(steps, start=5):
            timestamp = closing.get(f'{step}_at', '')
            display = timestamp[:10] if timestamp else ''
            item = QTableWidgetItem(display)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if timestamp:
                item.setToolTip(f"Completed: {timestamp}")
                item.setBackground(QColor(200, 255, 200))
            self.tableWidget_resolved.setItem(row, col, item)
        
        # Edit button
        edit_btn = QPushButton("✎")
        edit_btn.setMaximumWidth(40)
        edit_btn.setToolTip("Edit closing details")
        edit_btn.clicked.connect(lambda checked, fn=file_number: self._edit_closing(fn))
        
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.addWidget(edit_btn)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(2, 2, 2, 2)
        self.tableWidget_resolved.setCellWidget(row, 9, widget)
        
        # Reactivate button
        reactivate_btn = QPushButton("↩")
        reactivate_btn.setMaximumWidth(40)
        reactivate_btn.setToolTip("Reactivate closing")
        reactivate_btn.clicked.connect(lambda checked, fn=file_number: self._reactivate_closing(fn))
        
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.addWidget(reactivate_btn)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setContentsMargins(2, 2, 2, 2)
        self.tableWidget_resolved.setCellWidget(row, 10, widget)
    
    def _edit_closing(self, file_number: str) -> None:
        """Open edit dialog for a closing."""
        closing = self.file_manager.get_closing(file_number)
        if not closing:
            QMessageBox.warning(self, "Error", f"Could not find closing {file_number}")
            return
        
        dialog = EditClosingDialog(
            closing,
            self.file_manager.get_status_options(),
            self.file_manager,
            self
        )
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_data = dialog.get_updated_data()
            if updated_data:
                # Check for conflicts if date/time/address changed
                new_date = updated_data.get('closing_date', '')
                new_time = updated_data.get('signing_time', '')
                new_address = updated_data.get('property_address', '')
                
                old_date = closing.get('closing_date', '')
                old_time = closing.get('signing_time', '')
                old_address = closing.get('property_address', '')
                
                # Only check if something relevant changed
                if (new_date != old_date or new_time != old_time or new_address != old_address):
                    if new_address and new_time:
                        conflicts = self.file_manager.check_conflicts(
                            closing_date=new_date,
                            signing_time=new_time,
                            property_address=new_address,
                            exclude_file_number=file_number  # Don't conflict with itself
                        )
                        
                        if conflicts:
                            conflict_dialog = ConflictWarningDialog(conflicts, self)
                            conflict_dialog.exec()
                            
                            if not conflict_dialog.should_proceed():
                                self.statusBar.showMessage("Edit cancelled due to conflict", 3000)
                                return
                
                success = self.file_manager.update_closing(file_number, **updated_data)
                if success:
                    self._refresh_active_closings()
                    self._refresh_resolved_closings()
                    self._refresh_calendar()
                    self.statusBar.showMessage(f"Updated {file_number}", 3000)
                else:
                    QMessageBox.warning(self, "Error", "Failed to update closing")
    
    def _on_workflow_changed(self, file_number: str, step: str, checked: bool) -> None:
        """Handle workflow checkbox change."""
        success = self.file_manager.update_workflow_step(file_number, step, checked)
        
        if success:
            logger.info(f"Workflow updated: {file_number} {step} = {checked}")
            
            if checked and self.file_manager.is_workflow_complete(file_number):
                QMessageBox.information(
                    self,
                    "Closing Resolved",
                    f"{file_number} has been moved to Resolved.\n\n"
                    "All workflow steps are complete."
                )
                self._refresh_active_closings()
                self._refresh_resolved_closings()
                self._refresh_calendar()
        else:
            QMessageBox.warning(self, "Error", f"Failed to update {step} for {file_number}")
            self._refresh_active_closings()
    
    def _reactivate_closing(self, file_number: str) -> None:
        """Move a resolved closing back to active."""
        reply = QMessageBox.question(
            self,
            "Reactivate Closing",
            f"Move {file_number} back to Active?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            if self.file_manager.reactivate_closing(file_number):
                self._refresh_active_closings()
                self._refresh_resolved_closings()
                self._refresh_calendar()
            else:
                QMessageBox.warning(self, "Error", "Failed to reactivate closing")
    
    def _open_folder(self, file_number: str) -> None:
        """Open the folder for a closing."""
        closing = self.file_manager.get_closing(file_number)
        if closing and closing.get('folder_path'):
            self.file_manager.open_folder(closing['folder_path'])
        else:
            QMessageBox.warning(self, "Error", "Folder path not found")
    
    def _on_active_double_click(self) -> None:
        """Handle double-click on active closings table."""
        selected = self.tableWidget_active.selectedItems()
        if selected:
            row = selected[0].row()
            closing = self.tableWidget_active.item(row, 0).data(Qt.ItemDataRole.UserRole)
            if closing and closing.get('folder_path'):
                self.file_manager.open_folder(closing['folder_path'])
    
    def _on_resolved_double_click(self) -> None:
        """Handle double-click on resolved closings table."""
        selected = self.tableWidget_resolved.selectedItems()
        if selected:
            row = selected[0].row()
            closing = self.tableWidget_resolved.item(row, 0).data(Qt.ItemDataRole.UserRole)
            if closing and closing.get('folder_path'):
                self.file_manager.open_folder(closing['folder_path'])
    
    def _update_active_statistics(self, closings: list) -> None:
        """Update active closings statistics."""
        total = len(closings)
        total_pages = sum(c.get('total_pages', 0) for c in closings)
        
        fully_printed = sum(1 for c in closings if c.get('printed_at'))
        fully_signed = sum(1 for c in closings if c.get('signed_at'))
        
        self.label_activeStats.setText(
            f"Showing: {total} | Pages: {total_pages:,} | "
            f"Printed: {fully_printed}/{total} | Signed: {fully_signed}/{total}"
        )
    
    def _update_resolved_statistics(self, closings: list) -> None:
        """Update resolved closings statistics."""
        total = len(closings)
        total_pages = sum(c.get('total_pages', 0) for c in closings)
        self.label_resolvedStats.setText(f"Showing: {total} | Pages: {total_pages:,}")
    
    def _load_downloads(self) -> None:
        """Load recent PDFs from downloads folder."""
        downloads = self.file_manager.get_recent_downloads()
        
        self.tableWidget_downloads.setRowCount(len(downloads))
        
        for row, download in enumerate(downloads):
            item = QTableWidgetItem(download['name'])
            item.setData(Qt.ItemDataRole.UserRole, download['path'])
            self.tableWidget_downloads.setItem(row, 0, item)
            
            size_mb = download['size'] / (1024 * 1024)
            size_text = f"{size_mb:.1f} MB" if size_mb >= 1 else f"{download['size'] / 1024:.0f} KB"
            self.tableWidget_downloads.setItem(row, 1, QTableWidgetItem(size_text))
            
            modified = download['modified'].strftime("%Y-%m-%d %H:%M")
            self.tableWidget_downloads.setItem(row, 2, QTableWidgetItem(modified))
    
    def _browse_pdf(self) -> None:
        """Open file dialog to select PDF."""
        downloads_path = str(self.file_manager.downloads_folder)
        
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select Closing Packet PDF", downloads_path, "PDF Files (*.pdf)"
        )
        
        if file_path:
            self.lineEdit_pdfPath.setText(file_path)
            self._start_extraction(file_path)
    
    def _select_download(self) -> None:
        """Select a PDF from the downloads table."""
        selected = self.tableWidget_downloads.selectedItems()
        if selected:
            row = selected[0].row()
            path = self.tableWidget_downloads.item(row, 0).data(Qt.ItemDataRole.UserRole)
            self.lineEdit_pdfPath.setText(path)
            self._start_extraction(path)
    
    def _start_extraction(self, pdf_path: str) -> None:
        """Start background extraction of loan data."""
        self.label_extraction.setText("Extracting loan data...")
        self.label_extraction.setStyleSheet(
            "QLabel { padding: 5px; border-radius: 3px; color: #0066cc; "
            "background-color: #e6f2ff; font-style: italic; }"
        )
        
        self.extraction_thread = ExtractionThread(pdf_path)
        self.extraction_thread.finished.connect(self._on_extraction_finished)
        self.extraction_thread.error.connect(self._on_extraction_error)
        self.extraction_thread.start()
    
    def _on_extraction_finished(self, result: dict) -> None:
        """Handle extraction completion."""
        if result.get('raw_text') == 'SCANNED_PDF_NO_TEXT':
            self.label_extraction.setText(
                "PDF appears to be scanned/image-based - please enter details manually"
            )
            self.label_extraction.setStyleSheet(
                "QLabel { padding: 5px; border-radius: 3px; color: #996600; "
                "background-color: #fff9e6; font-style: italic; }"
            )
            return
        
        if result.get('success'):
            fields_filled = []
            
            if result.get('borrower_name'):
                self.lineEdit_clientName.setText(result['borrower_name'])
                conf = result.get('confidence', {}).get('borrower_name', 0)
                fields_filled.append(f"Borrower ({conf}%)")
            
            if result.get('property_address'):
                self.lineEdit_propertyAddress.setText(result['property_address'])
                conf = result.get('confidence', {}).get('property_address', 0)
                fields_filled.append(f"Address ({conf}%)")
            
            if result.get('lender'):
                self.lineEdit_lender.setText(result['lender'])
                conf = result.get('confidence', {}).get('lender', 0)
                fields_filled.append(f"Lender ({conf}%)")
            
            if result.get('loan_amount'):
                self.lineEdit_loanAmount.setText(result['loan_amount'])
                conf = result.get('confidence', {}).get('loan_amount', 0)
                fields_filled.append(f"Amount ({conf}%)")
            
            if result.get('closing_date'):
                try:
                    date_str = result['closing_date']
                    parts = date_str.split('/')
                    if len(parts) == 3:
                        month, day, year = int(parts[0]), int(parts[1]), int(parts[2])
                        self.dateEdit_closingDate.setDate(QDate(year, month, day))
                        conf = result.get('confidence', {}).get('closing_date', 0)
                        fields_filled.append(f"Date ({conf}%)")
                except Exception as e:
                    logger.warning(f"Could not parse date: {e}")
            
            doc_type = result.get('document_type', 'document')
            self.label_extraction.setText(
                f"✓ Found {doc_type} - Extracted: {', '.join(fields_filled)}"
            )
            self.label_extraction.setStyleSheet(
                "QLabel { padding: 5px; border-radius: 3px; color: #006600; "
                "background-color: #e6ffe6; font-style: normal; }"
            )
        else:
            self.label_extraction.setText(
                "No Closing Disclosure or Note found - please enter details manually"
            )
            self.label_extraction.setStyleSheet(
                "QLabel { padding: 5px; border-radius: 3px; color: #666; "
                "background-color: #f0f0f0; font-style: italic; }"
            )
    
    def _on_extraction_error(self, error: str) -> None:
        """Handle extraction error."""
        self.label_extraction.setText(f"Extraction failed: {error}")
        self.label_extraction.setStyleSheet(
            "QLabel { padding: 5px; border-radius: 3px; color: #cc0000; "
            "background-color: #ffe6e6; font-style: normal; }"
        )
    
    def _validate_form(self) -> None:
        """Validate the new closing form."""
        pdf_path = self.lineEdit_pdfPath.text().strip()
        client_name = self.lineEdit_clientName.text().strip()
        is_valid = bool(pdf_path) and bool(client_name)
        self.pushButton_process.setEnabled(is_valid)
    
    def _process_closing(self) -> None:
        """Process a new closing."""
        pdf_path = self.lineEdit_pdfPath.text().strip()
        client_name = self.lineEdit_clientName.text().strip()
        property_address = self.lineEdit_propertyAddress.text().strip()
        closing_date = self.dateEdit_closingDate.date().toString("yyyy-MM-dd")
        signing_time = self.timeEdit_signingTime.time().toString("HH:mm")
        status = self.comboBox_status.currentText()
        notes = self.textEdit_notes.toPlainText().strip()
        
        # Check for scheduling conflicts BEFORE processing
        if property_address and signing_time:
            self.statusBar.showMessage("Checking for scheduling conflicts...")
            conflicts = self.file_manager.check_conflicts(
                closing_date=closing_date,
                signing_time=signing_time,
                property_address=property_address
            )
            
            if conflicts:
                dialog = ConflictWarningDialog(conflicts, self)
                dialog.exec()
                
                if not dialog.should_proceed():
                    self.statusBar.showMessage("Cancelled due to scheduling conflict", 3000)
                    return
                else:
                    logger.info("User chose to proceed despite conflicts")
        
        # Store form data for ICS export later
        self._pending_closing_data = {
            'client_name': client_name,
            'property_address': property_address,
            'closing_date': closing_date,
            'signing_time': signing_time,
            'lender': self.lineEdit_lender.text().strip(),
            'loan_amount': self.lineEdit_loanAmount.text().strip(),
            'notes': notes
        }
        
        self._set_form_enabled(False)
        self.progressBar.setVisible(True)
        self.progressBar.setRange(0, 0)
        self.label_result.setText("Processing...")
        self.label_result.setStyleSheet(
            "QLabel { background-color: #fff3cd; padding: 10px; border-radius: 5px; }"
        )
        self.pushButton_exportOutlook.setVisible(False)
        
        self.processing_thread = ProcessingThread(
            pdf_path, client_name, property_address, closing_date, signing_time, status, notes
        )
        self.processing_thread.finished.connect(self._on_processing_finished)
        self.processing_thread.error.connect(self._on_processing_error)
        self.processing_thread.progress.connect(self._on_processing_progress)
        self.processing_thread.start()
    
    def _on_processing_finished(self, result: dict) -> None:
        """Handle processing completion."""
        self._set_form_enabled(True)
        self.progressBar.setVisible(False)
        
        if result['success']:
            separator_info = ""
            if result.get('separator_count', 0) > 0:
                separator_info = f" (+{result['separator_count']} separators)"
            
            self.label_result.setText(
                f"✓ Created {result['file_number']}\n\n"
                f"Total Pages: {result['total_pages']}\n"
                f"Letter: {result['letter_pages']}{separator_info} | "
                f"Legal: {result['legal_pages']} | "
                f"Other: {result['other_pages']}\n\n"
                f"Folder: {result['folder_path']}"
            )
            self.label_result.setStyleSheet(
                "QLabel { background-color: #d4edda; padding: 10px; border-radius: 5px; }"
            )
            
            # Store last created closing for ICS export
            self._last_created_closing = {
                'file_number': result['file_number'],
                'folder_path': result['folder_path'],
                **self._pending_closing_data
            }
            
            # Show export button
            self.pushButton_exportOutlook.setVisible(True)
            
            # Clear form
            self.lineEdit_pdfPath.clear()
            self.lineEdit_clientName.clear()
            self.lineEdit_propertyAddress.clear()
            self.lineEdit_lender.clear()
            self.lineEdit_loanAmount.clear()
            self.textEdit_notes.clear()
            self.label_extraction.clear()
            
            # Refresh views
            self._refresh_active_closings()
            self._refresh_calendar()
            
            reply = QMessageBox.question(
                self, "Success",
                f"Created {result['file_number']}.\n\nOpen folder?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.Yes:
                self.file_manager.open_folder(result['folder_path'])
        else:
            self.label_result.setText(f"✗ Error: {result.get('error', 'Unknown error')}")
            self.label_result.setStyleSheet(
                "QLabel { background-color: #f8d7da; padding: 10px; border-radius: 5px; }"
            )
    
    def _on_processing_error(self, error: str) -> None:
        """Handle processing error."""
        self._set_form_enabled(True)
        self.progressBar.setVisible(False)
        
        self.label_result.setText(f"✗ Error: {error}")
        self.label_result.setStyleSheet(
            "QLabel { background-color: #f8d7da; padding: 10px; border-radius: 5px; }"
        )
        QMessageBox.critical(self, "Error", f"Processing failed:\n\n{error}")
    
    def _on_processing_progress(self, message: str) -> None:
        """Handle progress update."""
        self.statusBar.showMessage(message)
    
    def _set_form_enabled(self, enabled: bool) -> None:
        """Enable or disable form controls."""
        self.pushButton_browsePdf.setEnabled(enabled)
        self.lineEdit_clientName.setEnabled(enabled)
        self.lineEdit_propertyAddress.setEnabled(enabled)
        self.dateEdit_closingDate.setEnabled(enabled)
        self.timeEdit_signingTime.setEnabled(enabled)
        self.lineEdit_lender.setEnabled(enabled)
        self.lineEdit_loanAmount.setEnabled(enabled)
        self.comboBox_status.setEnabled(enabled)
        self.textEdit_notes.setEnabled(enabled)
        self.pushButton_process.setEnabled(enabled)
        self.tableWidget_downloads.setEnabled(enabled)
    
    def _update_status_bar(self) -> None:
        """Update the status bar."""
        self.statusBar.showMessage(f"Closings: {self.file_manager.closings_folder}")
    
    def closeEvent(self, event) -> None:
        """Handle window close."""
        self.file_manager.close()
        logger.info("Application closed")
        event.accept()
