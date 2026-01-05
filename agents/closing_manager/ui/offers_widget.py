"""
Module: offers_widget.py
Purpose: Offers tab widget for checking availability and tracking signing offers
Created: 2025-12-14
Modified: 2025-12-14
Dependencies: PyQt6, core.offer_parser, core.availability_checker, core.offer_database

Usage:
    from ui.offers_widget import OffersWidget
    widget = OffersWidget(file_manager)

Notes:
    - Paste email text to parse CloseWise offers
    - Check availability against existing schedule
    - Track offers for trend analysis
"""

import logging
from typing import Optional, Dict, Any, List
from datetime import datetime

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QTabWidget, QTableWidget, QTableWidgetItem, QPushButton,
    QLineEdit, QTextEdit, QLabel, QComboBox, QDateEdit, QTimeEdit,
    QMessageBox, QHeaderView, QGroupBox, QSplitter, QFrame,
    QDialog, QDialogButtonBox, QFormLayout
)
from PyQt6.QtCore import Qt, QDate, QTime, pyqtSignal
from PyQt6.QtGui import QColor, QFont

from core.offer_parser import OfferParser
from core.availability_checker import AvailabilityChecker
from core.offer_database import OfferDatabase

logger = logging.getLogger(__name__)


class DeclineOfferDialog(QDialog):
    """Dialog for declining an offer with a reason."""
    
    def __init__(self, offer_data: Dict[str, Any], parent=None):
        super().__init__(parent)
        self.offer_data = offer_data
        self.result_data: Optional[Dict[str, Any]] = None
        
        self._setup_ui()
    
    def _setup_ui(self) -> None:
        """Set up the dialog UI."""
        self.setWindowTitle("Decline Offer")
        self.setMinimumWidth(400)
        
        layout = QVBoxLayout(self)
        
        # Offer info
        info_label = QLabel(
            f"<b>Date:</b> {self.offer_data.get('signing_date', 'Unknown')}<br>"
            f"<b>Location:</b> {self.offer_data.get('location', 'Unknown')}<br>"
            f"<b>Fee:</b> {self.offer_data.get('fee_display', 'Unknown')}"
        )
        layout.addWidget(info_label)
        
        # Reason dropdown
        form = QFormLayout()
        self.comboBox_reason = QComboBox()
        for reason in OfferDatabase.DECLINE_REASONS:
            self.comboBox_reason.addItem(reason)
        form.addRow("Reason:", self.comboBox_reason)
        
        # Notes
        self.textEdit_notes = QTextEdit()
        self.textEdit_notes.setMaximumHeight(80)
        self.textEdit_notes.setPlaceholderText("Optional notes...")
        form.addRow("Notes:", self.textEdit_notes)
        
        layout.addLayout(form)
        
        # Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._on_accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)
    
    def _on_accept(self) -> None:
        """Handle accept."""
        self.result_data = {
            'reason': self.comboBox_reason.currentText(),
            'notes': self.textEdit_notes.toPlainText().strip()
        }
        self.accept()
    
    def get_result(self) -> Optional[Dict[str, Any]]:
        """Get the result data."""
        return self.result_data


class OffersWidget(QWidget):
    """
    Widget for the Offers tab.
    
    Features:
        - Paste and parse CloseWise emails
        - Check availability against schedule
        - Track offer decisions
        - View offer trends
    
    Signals:
        offer_accepted: Emitted when an offer is accepted (with offer data)
    """
    
    offer_accepted = pyqtSignal(dict)
    
    def __init__(self, file_manager, parent=None):
        super().__init__(parent)
        self.file_manager = file_manager
        self.parser = OfferParser()
        self.availability_checker = AvailabilityChecker(
            file_manager.db,
            file_manager.config
        )
        self.offer_db = OfferDatabase(file_manager.db.connection)
        
        # Current parsed offer
        self._current_offer: Optional[Dict[str, Any]] = None
        self._current_availability: Optional[Dict[str, Any]] = None
        self._current_offer_id: Optional[int] = None
        
        self._setup_ui()
        self._connect_signals()
        self._load_offer_history()
        
        logger.info("OffersWidget initialized")
    
    def _setup_ui(self) -> None:
        """Set up the user interface."""
        layout = QVBoxLayout(self)
        
        # Create sub-tabs
        self.sub_tabs = QTabWidget()
        layout.addWidget(self.sub_tabs)
        
        # Check Availability tab
        self._create_check_tab()
        
        # Offer History tab
        self._create_history_tab()
        
        # Trends tab
        self._create_trends_tab()
    
    def _create_check_tab(self) -> None:
        """Create the Check Availability sub-tab."""
        tab = QWidget()
        layout = QHBoxLayout(tab)
        
        # Left side: Email input
        input_group = QGroupBox("Paste Email Text")
        input_layout = QVBoxLayout(input_group)
        
        self.textEdit_email = QTextEdit()
        self.textEdit_email.setPlaceholderText(
            "Paste the CloseWise offer email text here...\n\n"
            "The email should contain:\n"
            "- DATE & TIME\n"
            "- LOCATION\n"
            "- PRODUCT TYPE\n"
            "- FEE"
        )
        self.textEdit_email.setMinimumHeight(200)
        self.textEdit_email.setStyleSheet("QTextEdit { font-size: 12pt; }")
        input_layout.addWidget(self.textEdit_email)
        
        # Parse button
        self.pushButton_parse = QPushButton("📧 Parse Email")
        self.pushButton_parse.setStyleSheet(
            "QPushButton { background-color: #0078d4; color: white; padding: 12px; font-weight: bold; font-size: 13pt; }"
            "QPushButton:hover { background-color: #106ebe; }"
        )
        input_layout.addWidget(self.pushButton_parse)
        
        # Extracted data display
        self.groupBox_extracted = QGroupBox("Extracted Information")
        self.groupBox_extracted.setStyleSheet("QGroupBox { font-size: 12pt; font-weight: bold; }")
        extracted_layout = QFormLayout(self.groupBox_extracted)
        
        label_style = "QLabel { font-size: 12pt; }"
        
        self.label_date = QLabel("-")
        self.label_date.setStyleSheet(label_style)
        extracted_layout.addRow("Date:", self.label_date)
        
        self.label_time = QLabel("-")
        self.label_time.setStyleSheet(label_style)
        extracted_layout.addRow("Time:", self.label_time)
        
        self.label_location = QLabel("-")
        self.label_location.setStyleSheet(label_style)
        extracted_layout.addRow("Location:", self.label_location)
        
        self.label_product = QLabel("-")
        self.label_product.setStyleSheet(label_style)
        extracted_layout.addRow("Product:", self.label_product)
        
        self.label_fee = QLabel("-")
        self.label_fee.setStyleSheet(label_style)
        extracted_layout.addRow("Fee:", self.label_fee)
        
        self.label_scanbacks = QLabel("-")
        self.label_scanbacks.setStyleSheet(label_style)
        extracted_layout.addRow("Scanbacks:", self.label_scanbacks)
        
        input_layout.addWidget(self.groupBox_extracted)
        
        # Check availability button
        self.pushButton_check = QPushButton("🔍 Check Availability")
        self.pushButton_check.setEnabled(False)
        self.pushButton_check.setStyleSheet(
            "QPushButton { background-color: #28a745; color: white; padding: 12px; font-weight: bold; font-size: 13pt; }"
            "QPushButton:hover { background-color: #218838; }"
            "QPushButton:disabled { background-color: #cccccc; }"
        )
        input_layout.addWidget(self.pushButton_check)
        
        input_layout.addStretch()
        layout.addWidget(input_group)
        
        # Right side: Results
        results_group = QGroupBox("Availability Analysis")
        results_layout = QVBoxLayout(results_group)
        
        # Status banner
        self.label_status = QLabel()
        self.label_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.label_status.setFont(QFont("", 16, QFont.Weight.Bold))
        self.label_status.setMinimumHeight(60)
        self.label_status.setStyleSheet(
            "QLabel { padding: 15px; border-radius: 5px; background-color: #f0f0f0; font-size: 16pt; }"
        )
        self.label_status.setText("Paste an email and click 'Parse Email' to begin")
        results_layout.addWidget(self.label_status)
        
        # Detailed analysis
        self.textEdit_analysis = QTextEdit()
        self.textEdit_analysis.setReadOnly(True)
        self.textEdit_analysis.setStyleSheet(
            "QTextEdit { font-family: Consolas, monospace; font-size: 12pt; }"
        )
        self.textEdit_analysis.setPlaceholderText("Availability analysis will appear here...")
        results_layout.addWidget(self.textEdit_analysis)
        
        # Decision buttons
        decision_layout = QHBoxLayout()
        
        self.pushButton_accept = QPushButton("✅ Accept Offer")
        self.pushButton_accept.setEnabled(False)
        self.pushButton_accept.setStyleSheet(
            "QPushButton { background-color: #28a745; color: white; padding: 15px 25px; font-weight: bold; font-size: 13pt; }"
            "QPushButton:hover { background-color: #218838; }"
            "QPushButton:disabled { background-color: #cccccc; }"
        )
        decision_layout.addWidget(self.pushButton_accept)
        
        self.pushButton_decline = QPushButton("❌ Decline Offer")
        self.pushButton_decline.setEnabled(False)
        self.pushButton_decline.setStyleSheet(
            "QPushButton { background-color: #dc3545; color: white; padding: 15px 25px; font-weight: bold; font-size: 13pt; }"
            "QPushButton:hover { background-color: #c82333; }"
            "QPushButton:disabled { background-color: #cccccc; }"
        )
        decision_layout.addWidget(self.pushButton_decline)
        
        results_layout.addLayout(decision_layout)
        
        # Clear button
        self.pushButton_clear = QPushButton("Clear")
        self.pushButton_clear.clicked.connect(self._clear_form)
        results_layout.addWidget(self.pushButton_clear)
        
        layout.addWidget(results_group)
        
        self.sub_tabs.addTab(tab, "Check Availability")
    
    def _create_history_tab(self) -> None:
        """Create the Offer History sub-tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Header
        header_layout = QHBoxLayout()
        
        title = QLabel("Offer History")
        title.setFont(QFont("", 14, QFont.Weight.Bold))
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        # Filter
        header_layout.addWidget(QLabel("Status:"))
        self.comboBox_historyFilter = QComboBox()
        self.comboBox_historyFilter.addItem("All", None)
        for status in OfferDatabase.STATUSES:
            self.comboBox_historyFilter.addItem(status, status)
        header_layout.addWidget(self.comboBox_historyFilter)
        
        self.pushButton_refreshHistory = QPushButton("Refresh")
        header_layout.addWidget(self.pushButton_refreshHistory)
        
        layout.addLayout(header_layout)
        
        # Table
        self.tableWidget_history = QTableWidget()
        self.tableWidget_history.setColumnCount(8)
        self.tableWidget_history.setHorizontalHeaderLabels([
            "Date", "Time", "Location", "Product", "Fee", "Status", "Reason", "Received"
        ])
        
        header = self.tableWidget_history.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(5, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(6, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(7, QHeaderView.ResizeMode.ResizeToContents)
        
        self.tableWidget_history.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tableWidget_history.setAlternatingRowColors(True)
        
        layout.addWidget(self.tableWidget_history)
        
        # Stats
        self.label_historyStats = QLabel()
        self.label_historyStats.setStyleSheet("color: #666;")
        layout.addWidget(self.label_historyStats)
        
        self.sub_tabs.addTab(tab, "Offer History")
    
    def _create_trends_tab(self) -> None:
        """Create the Trends sub-tab."""
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        # Title
        title = QLabel("Offer Trends & Statistics")
        title.setFont(QFont("", 14, QFont.Weight.Bold))
        layout.addWidget(title)
        
        # Stats display
        self.textEdit_trends = QTextEdit()
        self.textEdit_trends.setReadOnly(True)
        self.textEdit_trends.setStyleSheet(
            "QTextEdit { font-family: Consolas, monospace; font-size: 12pt; }"
        )
        layout.addWidget(self.textEdit_trends)
        
        # Refresh button
        self.pushButton_refreshTrends = QPushButton("Refresh Trends")
        self.pushButton_refreshTrends.clicked.connect(self._load_trends)
        layout.addWidget(self.pushButton_refreshTrends)
        
        self.sub_tabs.addTab(tab, "Trends")
    
    def _connect_signals(self) -> None:
        """Connect UI signals to slots."""
        self.pushButton_parse.clicked.connect(self._parse_email)
        self.pushButton_check.clicked.connect(self._check_availability)
        self.pushButton_accept.clicked.connect(self._accept_offer)
        self.pushButton_decline.clicked.connect(self._decline_offer)
        
        self.comboBox_historyFilter.currentIndexChanged.connect(self._load_offer_history)
        self.pushButton_refreshHistory.clicked.connect(self._load_offer_history)
        
        # Load trends when tab is selected
        self.sub_tabs.currentChanged.connect(self._on_tab_changed)
    
    def _on_tab_changed(self, index: int) -> None:
        """Handle sub-tab change."""
        if index == 2:  # Trends tab
            self._load_trends()
    
    def _parse_email(self) -> None:
        """Parse the pasted email text."""
        email_text = self.textEdit_email.toPlainText().strip()
        
        if not email_text:
            QMessageBox.warning(self, "Error", "Please paste email text first.")
            return
        
        result = self.parser.parse_email(email_text)
        
        if result['success']:
            self._current_offer = result
            self._display_extracted_data(result)
            self.pushButton_check.setEnabled(True)
            
            self.label_status.setText("✓ Email parsed successfully - Click 'Check Availability'")
            self.label_status.setStyleSheet(
                "QLabel { padding: 15px; border-radius: 5px; "
                "background-color: #e6ffe6; color: #006600; }"
            )
        else:
            self._current_offer = None
            self.pushButton_check.setEnabled(False)
            
            self.label_status.setText(f"✗ Parse failed: {result.get('error', 'Unknown error')}")
            self.label_status.setStyleSheet(
                "QLabel { padding: 15px; border-radius: 5px; "
                "background-color: #ffe6e6; color: #cc0000; }"
            )
    
    def _display_extracted_data(self, data: Dict[str, Any]) -> None:
        """Display extracted offer data."""
        self.label_date.setText(data.get('signing_date', '-'))
        
        if data.get('time_tbd'):
            self.label_time.setText("TBD")
            self.label_time.setStyleSheet("color: #cc6600; font-weight: bold;")
        else:
            time = data.get('signing_time', '-')
            if time and time != '-':
                # Convert to 12hr format
                try:
                    hour, minute = map(int, time.split(':'))
                    period = 'AM' if hour < 12 else 'PM'
                    display_hour = hour if hour <= 12 else hour - 12
                    if display_hour == 0:
                        display_hour = 12
                    time = f"{display_hour}:{minute:02d} {period}"
                except:
                    pass
            self.label_time.setText(time)
            self.label_time.setStyleSheet("")
        
        self.label_location.setText(data.get('location', '-'))
        self.label_product.setText(data.get('product_type', '-'))
        self.label_fee.setText(data.get('fee_display', '-'))
        self.label_fee.setStyleSheet("color: #006600; font-weight: bold;")
        self.label_scanbacks.setText("Yes" if data.get('scanbacks') else "No")
    
    def _check_availability(self) -> None:
        """Check availability for the parsed offer."""
        if not self._current_offer:
            return
        
        # Save offer to database
        offer_id = self.offer_db.save_offer({
            'signing_date': self._current_offer.get('signing_date'),
            'signing_time': self._current_offer.get('signing_time'),
            'time_tbd': self._current_offer.get('time_tbd', False),
            'location': self._current_offer.get('location'),
            'city': self._current_offer.get('city'),
            'state': self._current_offer.get('state', 'SC'),
            'zip_code': self._current_offer.get('zip_code'),
            'product_type': self._current_offer.get('product_type'),
            'fee': self._current_offer.get('fee'),
            'scanbacks': self._current_offer.get('scanbacks', False),
            'source': self._current_offer.get('source', 'CloseWise'),
            'raw_email': self._current_offer.get('raw_text', '')
        })
        self._current_offer_id = offer_id
        
        # Check availability
        result = self.availability_checker.check_availability(
            signing_date=self._current_offer.get('signing_date'),
            signing_time=self._current_offer.get('signing_time'),
            location=self._current_offer.get('location'),
            zip_code=self._current_offer.get('zip_code')
        )
        
        self._current_availability = result
        
        # Update status banner
        status = result.get('status', 'UNKNOWN')
        
        if status == 'AVAILABLE' or status == 'OPEN_DAY':
            self.label_status.setText("✅ AVAILABLE")
            self.label_status.setStyleSheet(
                "QLabel { padding: 15px; border-radius: 5px; "
                "background-color: #d4edda; color: #155724; font-size: 18px; }"
            )
        elif status == 'TIGHT':
            self.label_status.setText("⏱️ TIGHT SCHEDULE")
            self.label_status.setStyleSheet(
                "QLabel { padding: 15px; border-radius: 5px; "
                "background-color: #fff3cd; color: #856404; font-size: 18px; }"
            )
        elif status == 'CONFLICT':
            self.label_status.setText("⛔ CONFLICT")
            self.label_status.setStyleSheet(
                "QLabel { padding: 15px; border-radius: 5px; "
                "background-color: #f8d7da; color: #721c24; font-size: 18px; }"
            )
        
        # Show detailed analysis
        self.textEdit_analysis.setText(result.get('analysis', ''))
        
        # Enable decision buttons
        self.pushButton_accept.setEnabled(True)
        self.pushButton_decline.setEnabled(True)
    
    def _accept_offer(self) -> None:
        """Accept the current offer."""
        if not self._current_offer_id:
            return
        
        reply = QMessageBox.question(
            self,
            "Accept Offer",
            "Mark this offer as accepted?\n\n"
            "Note: You'll still need to confirm in CloseWise.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.offer_db.update_offer_status(
                self._current_offer_id,
                'Accepted'
            )
            
            QMessageBox.information(
                self,
                "Offer Accepted",
                "Offer marked as accepted.\n\n"
                "Don't forget to confirm in CloseWise!"
            )
            
            # Emit signal for potential further action
            self.offer_accepted.emit(self._current_offer)
            
            self._clear_form()
            self._load_offer_history()
    
    def _decline_offer(self) -> None:
        """Decline the current offer."""
        if not self._current_offer_id:
            return
        
        dialog = DeclineOfferDialog(self._current_offer, self)
        
        if dialog.exec() == QDialog.DialogCode.Accepted:
            result = dialog.get_result()
            if result:
                self.offer_db.update_offer_status(
                    self._current_offer_id,
                    'Declined',
                    decline_reason=result['reason'],
                    notes=result['notes']
                )
                
                self._clear_form()
                self._load_offer_history()
    
    def _clear_form(self) -> None:
        """Clear the check form."""
        self.textEdit_email.clear()
        self.label_date.setText("-")
        self.label_time.setText("-")
        self.label_time.setStyleSheet("")
        self.label_location.setText("-")
        self.label_product.setText("-")
        self.label_fee.setText("-")
        self.label_fee.setStyleSheet("")
        self.label_scanbacks.setText("-")
        
        self.label_status.setText("Paste an email and click 'Parse Email' to begin")
        self.label_status.setStyleSheet(
            "QLabel { padding: 15px; border-radius: 5px; background-color: #f0f0f0; }"
        )
        
        self.textEdit_analysis.clear()
        
        self.pushButton_check.setEnabled(False)
        self.pushButton_accept.setEnabled(False)
        self.pushButton_decline.setEnabled(False)
        
        self._current_offer = None
        self._current_availability = None
        self._current_offer_id = None
    
    def _load_offer_history(self) -> None:
        """Load offer history into the table."""
        status_filter = self.comboBox_historyFilter.currentData()
        
        if status_filter:
            offers = self.offer_db.get_offers_by_status(status_filter)
        else:
            offers = self.offer_db.get_all_offers(limit=100)
        
        self.tableWidget_history.setRowCount(len(offers))
        
        for row, offer in enumerate(offers):
            # Date
            self.tableWidget_history.setItem(
                row, 0, QTableWidgetItem(offer.get('signing_date', ''))
            )
            
            # Time
            time = offer.get('signing_time', '')
            if offer.get('time_tbd'):
                time = "TBD"
            elif time:
                try:
                    hour, minute = map(int, time.split(':'))
                    period = 'AM' if hour < 12 else 'PM'
                    display_hour = hour if hour <= 12 else hour - 12
                    if display_hour == 0:
                        display_hour = 12
                    time = f"{display_hour}:{minute:02d} {period}"
                except:
                    pass
            self.tableWidget_history.setItem(row, 1, QTableWidgetItem(time))
            
            # Location
            self.tableWidget_history.setItem(
                row, 2, QTableWidgetItem(offer.get('location', ''))
            )
            
            # Product
            self.tableWidget_history.setItem(
                row, 3, QTableWidgetItem(offer.get('product_type', ''))
            )
            
            # Fee
            fee = offer.get('fee')
            fee_text = f"${fee:,.0f}" if fee else ''
            self.tableWidget_history.setItem(row, 4, QTableWidgetItem(fee_text))
            
            # Status
            status = offer.get('status', '')
            status_item = QTableWidgetItem(status)
            if status == 'Accepted':
                status_item.setBackground(QColor(200, 255, 200))
            elif status == 'Declined':
                status_item.setBackground(QColor(255, 200, 200))
            elif status == 'Pending':
                status_item.setBackground(QColor(255, 255, 200))
            self.tableWidget_history.setItem(row, 5, status_item)
            
            # Reason
            self.tableWidget_history.setItem(
                row, 6, QTableWidgetItem(offer.get('decline_reason', ''))
            )
            
            # Received
            received = offer.get('received_at', '')[:16] if offer.get('received_at') else ''
            self.tableWidget_history.setItem(row, 7, QTableWidgetItem(received))
        
        # Update stats
        self.label_historyStats.setText(f"Showing {len(offers)} offer(s)")
    
    def _load_trends(self) -> None:
        """Load and display offer trends."""
        trends = self.offer_db.get_offer_trends()
        fee_by_location = self.offer_db.get_fee_by_location()
        
        lines = []
        lines.append("=" * 60)
        lines.append("                    OFFER STATISTICS")
        lines.append("=" * 60)
        lines.append("")
        
        # Overview
        lines.append("📊 OVERVIEW")
        lines.append("-" * 40)
        lines.append(f"  Total Offers Tracked: {trends.get('total_offers', 0)}")
        lines.append(f"  Average Fee: ${trends.get('avg_fee', 0):,.2f}")
        lines.append(f"  Acceptance Rate: {trends.get('acceptance_rate', 0):.1f}%")
        lines.append("")
        
        # By status
        by_status = trends.get('by_status', {})
        if by_status:
            lines.append("📋 BY STATUS")
            lines.append("-" * 40)
            for status, count in by_status.items():
                lines.append(f"  {status}: {count}")
            lines.append("")
        
        # By location
        by_location = trends.get('by_location', {})
        if by_location:
            lines.append("📍 TOP LOCATIONS")
            lines.append("-" * 40)
            for loc, count in list(by_location.items())[:10]:
                avg_fee = fee_by_location.get(loc, 0)
                fee_str = f" (avg ${avg_fee:,.0f})" if avg_fee else ""
                lines.append(f"  {loc}: {count} offers{fee_str}")
            lines.append("")
        
        # By decline reason
        by_reason = trends.get('by_decline_reason', {})
        if by_reason:
            lines.append("❌ DECLINE REASONS")
            lines.append("-" * 40)
            for reason, count in by_reason.items():
                lines.append(f"  {reason}: {count}")
            lines.append("")
        
        # By month
        by_month = trends.get('by_month', {})
        if by_month:
            lines.append("📅 OFFERS BY MONTH")
            lines.append("-" * 40)
            for month, count in list(by_month.items())[:6]:
                lines.append(f"  {month}: {count}")
            lines.append("")
        
        lines.append("=" * 60)
        
        self.textEdit_trends.setText("\n".join(lines))
