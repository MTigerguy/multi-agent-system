"""
Module: csv_exporter.py
Purpose: Auto-updating CSV export for closing records
Created: 2025-12-13
Modified: 2025-12-13
Dependencies: csv, pathlib, logging

Usage:
    from core.csv_exporter import CSVExporter
    
    exporter = CSVExporter(db, "C:/path/to/closings")
    exporter.export()  # Creates/updates closings_log.csv

Notes:
    - Creates closings_log.csv in the closings folder
    - Call export() after any database change to keep CSV current
    - CSV includes all key fields and workflow timestamps
"""

import csv
import logging
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.database import ClosingDatabase

logger = logging.getLogger(__name__)


class CSVExporter:
    """
    Handles automatic CSV export of closing records.
    
    Creates and maintains a closings_log.csv file that stays
    synchronized with the database.
    
    Attributes:
        db: ClosingDatabase instance
        csv_path: Path to the CSV file
    
    Methods:
        export: Export all closings to CSV (overwrites existing)
    """
    
    # CSV column configuration
    HEADERS = [
        'File Number',
        'Borrower',
        'Lender',
        'Loan Amount',
        'Property Address',
        'Date Created',
        'Closing Date',
        'Signing Time',
        'Status',
        'Total Pages',
        'Printed',
        'Signed',
        'Scanned',
        'Approved',
        'Resolved'
    ]
    
    # Database columns in same order as headers
    DB_COLUMNS = [
        'file_number',
        'client_name',
        'lender',
        'loan_amount',
        'property_address',
        'date_added',
        'closing_date',
        'signing_time',
        'status',
        'total_pages',
        'printed_at',
        'signed_at',
        'scanned_at',
        'approved_at',
        'resolved_at'
    ]
    
    def __init__(self, db: 'ClosingDatabase', closings_folder: str):
        """
        Initialize CSV exporter.
        
        Args:
            db: ClosingDatabase instance
            closings_folder: Path to closings folder (CSV will be created here)
        """
        self.db = db
        self.closings_folder = Path(closings_folder)
        self.csv_path = self.closings_folder / "closings_log.csv"
        
        logger.debug(f"CSVExporter initialized: {self.csv_path}")
    
    def export(self) -> bool:
        """
        Export all closings to CSV file.
        
        Overwrites existing file with current database contents.
        Call this after any database modification to keep CSV current.
        
        Returns:
            True if export successful, False otherwise
        """
        try:
            # Build query for all columns we need
            columns = ", ".join(self.DB_COLUMNS)
            query = f"SELECT {columns} FROM closings ORDER BY file_number ASC"
            
            cursor = self.db.connection.execute(query)
            rows = cursor.fetchall()
            
            # Ensure folder exists
            self.closings_folder.mkdir(parents=True, exist_ok=True)
            
            with open(self.csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(self.HEADERS)
                
                for row in rows:
                    formatted_row = self._format_row(row)
                    writer.writerow(formatted_row)
            
            logger.info(f"CSV exported: {len(rows)} closings to {self.csv_path}")
            return True
            
        except Exception as e:
            logger.error(f"CSV export failed: {e}")
            return False
    
    def _format_row(self, row) -> list:
        """
        Format a database row for CSV output.
        
        Args:
            row: Database row (sqlite3.Row or tuple)
        
        Returns:
            List of formatted values
        """
        formatted = []
        
        for i, value in enumerate(row):
            col_name = self.DB_COLUMNS[i]
            
            if value is None:
                formatted.append('')
            elif col_name == 'status':
                # Normalize status to Active or Resolved only
                formatted.append('Resolved' if value == 'Resolved' else 'Active')
            elif col_name == 'date_added':
                # Format: MM/DD/YYYY
                formatted.append(self._format_date(str(value)[:10]))
            elif col_name == 'closing_date':
                # Format: MM/DD/YYYY
                formatted.append(self._format_date(value) if value else '')
            elif col_name == 'signing_time':
                # Format: h:mm AM/PM
                formatted.append(self._format_time(value) if value else '')
            elif col_name in ('printed_at', 'signed_at', 'scanned_at', 'approved_at', 'resolved_at'):
                # Format: MM/DD/YYYY
                formatted.append(self._format_date(str(value)[:10]) if value else '')
            else:
                formatted.append(str(value))
        
        return formatted
    
    def _format_date(self, date_str: str) -> str:
        """
        Convert YYYY-MM-DD to MM/DD/YYYY format.
        
        Args:
            date_str: Date string in YYYY-MM-DD format
        
        Returns:
            Date string in MM/DD/YYYY format
        """
        if not date_str or len(date_str) < 10:
            return ''
        
        try:
            # Parse YYYY-MM-DD
            parts = date_str[:10].split('-')
            if len(parts) == 3:
                year, month, day = parts
                return f"{month}/{day}/{year}"
        except Exception:
            pass
        
        return date_str
    
    def _format_time(self, time_str: str) -> str:
        """
        Convert HH:MM (24hr) to h:mm AM/PM format.
        
        Args:
            time_str: Time string in HH:MM format
        
        Returns:
            Time string in h:mm AM/PM format
        """
        if not time_str:
            return ''
        
        try:
            parts = time_str.split(':')
            if len(parts) >= 2:
                hour = int(parts[0])
                minute = int(parts[1])
                period = 'AM' if hour < 12 else 'PM'
                display_hour = hour if hour <= 12 else hour - 12
                if display_hour == 0:
                    display_hour = 12
                return f"{display_hour}:{minute:02d} {period}"
        except Exception:
            pass
        
        return time_str
    
    def get_csv_path(self) -> str:
        """Return the path to the CSV file."""
        return str(self.csv_path)
