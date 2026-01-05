"""
Module: database.py
Purpose: SQLite database management for closing records
Created: 2025-01-22
Modified: 2025-01-22
Dependencies: sqlite3 (built-in), pathlib, logging, datetime

Usage:
    from core.database import ClosingDatabase
    
    db = ClosingDatabase("data/closings.db")
    file_number = db.create_closing("Smith", "123 Main St", "2025-02-15")
    closings = db.get_all_closings()

Notes:
    - Auto-generates file numbers in YYYY-NNN format
    - Tracks page counts for letter, legal, and other sizes
    - Maintains date_added automatically
"""

import sqlite3
import logging
from pathlib import Path
from datetime import datetime, date
from typing import Optional, List, Dict, Any, Tuple

logger = logging.getLogger(__name__)


class ClosingDatabase:
    """
    SQLite database manager for real estate closing records.
    
    Attributes:
        db_path (Path): Path to the SQLite database file
        connection (sqlite3.Connection): Active database connection
    
    Methods:
        create_closing: Create a new closing record with auto-generated file number
        get_closing: Retrieve a single closing by file number
        get_all_closings: Retrieve all closing records
        update_closing: Update an existing closing record
        update_page_counts: Update page count fields after PDF processing
        delete_closing: Remove a closing record
        get_next_file_number: Generate the next file number for current year
    """
    
    def __init__(self, db_path: str = "data/closings.db"):
        """
        Initialize database connection and create tables if needed.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection: Optional[sqlite3.Connection] = None
        self._connect()
        self._create_tables()
        logger.info(f"Database initialized at {self.db_path}")
    
    def _connect(self) -> None:
        """Establish database connection with row factory."""
        try:
            self.connection = sqlite3.connect(str(self.db_path))
            self.connection.row_factory = sqlite3.Row
            logger.debug("Database connection established")
        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            raise
    
    def _create_tables(self) -> None:
        """Create the closings table if it doesn't exist."""
        create_sql = """
        CREATE TABLE IF NOT EXISTS closings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_number TEXT UNIQUE NOT NULL,
            client_name TEXT NOT NULL,
            property_address TEXT,
            closing_date TEXT,
            status TEXT DEFAULT 'Active',
            date_added TEXT NOT NULL,
            total_pages INTEGER DEFAULT 0,
            letter_pages INTEGER DEFAULT 0,
            legal_pages INTEGER DEFAULT 0,
            other_pages INTEGER DEFAULT 0,
            notes TEXT,
            folder_path TEXT,
            -- Loan details
            lender TEXT,
            loan_amount TEXT,
            -- Scheduling fields
            signing_time TEXT,
            estimated_duration INTEGER DEFAULT 45,
            -- Workflow tracking fields
            printed_at TEXT,
            signed_at TEXT,
            scanned_at TEXT,
            approved_at TEXT,
            resolved_at TEXT
        )
        """
        try:
            with self.connection:
                self.connection.execute(create_sql)
            
            # Add columns if they don't exist (for existing databases)
            self._add_column_if_not_exists('lender', 'TEXT')
            self._add_column_if_not_exists('loan_amount', 'TEXT')
            self._add_column_if_not_exists('signing_time', 'TEXT')
            self._add_column_if_not_exists('estimated_duration', 'INTEGER DEFAULT 45')
            self._add_column_if_not_exists('printed_at', 'TEXT')
            self._add_column_if_not_exists('signed_at', 'TEXT')
            self._add_column_if_not_exists('scanned_at', 'TEXT')
            self._add_column_if_not_exists('approved_at', 'TEXT')
            self._add_column_if_not_exists('resolved_at', 'TEXT')
            
            logger.debug("Database tables verified/created")
        except sqlite3.Error as e:
            logger.error(f"Failed to create tables: {e}")
            raise
    
    def _add_column_if_not_exists(self, column_name: str, column_type: str) -> None:
        """Add a column to the closings table if it doesn't exist."""
        try:
            cursor = self.connection.execute("PRAGMA table_info(closings)")
            columns = [row[1] for row in cursor.fetchall()]
            
            if column_name not in columns:
                self.connection.execute(
                    f"ALTER TABLE closings ADD COLUMN {column_name} {column_type}"
                )
                logger.info(f"Added column {column_name} to closings table")
        except sqlite3.Error as e:
            logger.warning(f"Could not add column {column_name}: {e}")
    
    def get_next_file_number(self, year: Optional[int] = None) -> str:
        """
        Generate the next file number for the given year.
        
        Args:
            year: Year for the file number (defaults to current year)
        
        Returns:
            File number in YYYY-NNN format (e.g., "2025-001")
        
        Example:
            >>> db.get_next_file_number()
            "2025-001"
            >>> db.get_next_file_number(2024)
            "2024-015"
        """
        if year is None:
            year = datetime.now().year
        
        year_prefix = f"{year}-"
        
        query = """
        SELECT file_number FROM closings 
        WHERE file_number LIKE ? 
        ORDER BY file_number DESC LIMIT 1
        """
        
        try:
            cursor = self.connection.execute(query, (f"{year_prefix}%",))
            result = cursor.fetchone()
            
            if result:
                last_number = int(result['file_number'].split('-')[1])
                next_number = last_number + 1
            else:
                next_number = 1
            
            file_number = f"{year}-{next_number:03d}"
            logger.debug(f"Generated file number: {file_number}")
            return file_number
            
        except sqlite3.Error as e:
            logger.error(f"Failed to generate file number: {e}")
            raise
    
    def create_closing(
        self,
        client_name: str,
        property_address: str = "",
        closing_date: Optional[str] = None,
        signing_time: Optional[str] = None,
        estimated_duration: int = 45,
        status: str = "Active",
        notes: str = ""
    ) -> str:
        """
        Create a new closing record with auto-generated file number.
        
        Args:
            client_name: Name of the client (used in folder name)
            property_address: Property address for the closing
            closing_date: Scheduled closing date (YYYY-MM-DD format)
            signing_time: Scheduled signing time (HH:MM format, 24-hour)
            estimated_duration: Expected duration in minutes (default: 45)
            status: Initial status (default: "Active")
            notes: Additional notes
        
        Returns:
            Generated file number (e.g., "2025-001")
        
        Raises:
            sqlite3.Error: If database operation fails
        
        Example:
            >>> file_num = db.create_closing("Smith", "123 Main St", "2025-02-15", "14:00")
            >>> print(file_num)
            "2025-001"
        """
        file_number = self.get_next_file_number()
        date_added = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        insert_sql = """
        INSERT INTO closings (
            file_number, client_name, property_address, closing_date,
            signing_time, estimated_duration, status, date_added, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        try:
            with self.connection:
                self.connection.execute(
                    insert_sql,
                    (file_number, client_name, property_address, closing_date,
                     signing_time, estimated_duration, status, date_added, notes)
                )
            logger.info(f"Created closing: {file_number} - {client_name} @ {signing_time or 'TBD'}")
            return file_number
            
        except sqlite3.Error as e:
            logger.error(f"Failed to create closing: {e}")
            raise
    
    def get_closing(self, file_number: str) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single closing by file number.
        
        Args:
            file_number: The file number to look up
        
        Returns:
            Dictionary with closing data, or None if not found
        
        Example:
            >>> closing = db.get_closing("2025-001")
            >>> print(closing['client_name'])
            "Smith"
        """
        query = "SELECT * FROM closings WHERE file_number = ?"
        
        try:
            cursor = self.connection.execute(query, (file_number,))
            result = cursor.fetchone()
            
            if result:
                return dict(result)
            return None
            
        except sqlite3.Error as e:
            logger.error(f"Failed to get closing {file_number}: {e}")
            return None
    
    def get_all_closings(
        self,
        status_filter: Optional[str] = None,
        year_filter: Optional[int] = None,
        order_by: str = "date_added DESC"
    ) -> List[Dict[str, Any]]:
        """
        Retrieve all closing records with optional filters.
        
        Args:
            status_filter: Filter by status (e.g., "Active")
            year_filter: Filter by year in file number
            order_by: SQL ORDER BY clause (default: newest first)
        
        Returns:
            List of dictionaries containing closing data
        
        Example:
            >>> active = db.get_all_closings(status_filter="Active")
            >>> all_2025 = db.get_all_closings(year_filter=2025)
        """
        query = "SELECT * FROM closings WHERE 1=1"
        params: List[Any] = []
        
        if status_filter:
            query += " AND status = ?"
            params.append(status_filter)
        
        if year_filter:
            query += " AND file_number LIKE ?"
            params.append(f"{year_filter}-%")
        
        query += f" ORDER BY {order_by}"
        
        try:
            cursor = self.connection.execute(query, params)
            results = cursor.fetchall()
            return [dict(row) for row in results]
            
        except sqlite3.Error as e:
            logger.error(f"Failed to get closings: {e}")
            return []
    
    def update_closing(
        self,
        file_number: str,
        **kwargs
    ) -> bool:
        """
        Update an existing closing record.
        
        Args:
            file_number: The file number to update
            **kwargs: Fields to update (client_name, property_address, 
                      closing_date, status, notes, folder_path,
                      printed_at, signed_at, scanned_at, approved_at)
        
        Returns:
            True if update successful, False otherwise
        
        Example:
            >>> db.update_closing("2025-001", status="Closed", notes="Completed")
        """
        allowed_fields = {
            'client_name', 'property_address', 'closing_date', 
            'signing_time', 'estimated_duration',
            'status', 'notes', 'folder_path',
            'lender', 'loan_amount',
            'printed_at', 'signed_at', 'scanned_at', 'approved_at', 'resolved_at'
        }
        
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        
        if not updates:
            logger.warning("No valid fields to update")
            return False
        
        set_clause = ", ".join(f"{k} = ?" for k in updates.keys())
        query = f"UPDATE closings SET {set_clause} WHERE file_number = ?"
        params = list(updates.values()) + [file_number]
        
        try:
            with self.connection:
                cursor = self.connection.execute(query, params)
                if cursor.rowcount > 0:
                    logger.info(f"Updated closing {file_number}: {updates}")
                    return True
                else:
                    logger.warning(f"Closing {file_number} not found")
                    return False
                    
        except sqlite3.Error as e:
            logger.error(f"Failed to update closing {file_number}: {e}")
            return False
    
    def update_page_counts(
        self,
        file_number: str,
        total_pages: int,
        letter_pages: int,
        legal_pages: int,
        other_pages: int
    ) -> bool:
        """
        Update page count fields after PDF processing.
        
        Args:
            file_number: The file number to update
            total_pages: Total number of pages
            letter_pages: Number of letter-sized pages
            legal_pages: Number of legal-sized pages
            other_pages: Number of other-sized pages
        
        Returns:
            True if update successful, False otherwise
        
        Example:
            >>> db.update_page_counts("2025-001", 57, 45, 12, 0)
        """
        query = """
        UPDATE closings 
        SET total_pages = ?, letter_pages = ?, legal_pages = ?, other_pages = ?
        WHERE file_number = ?
        """
        
        try:
            with self.connection:
                cursor = self.connection.execute(
                    query,
                    (total_pages, letter_pages, legal_pages, other_pages, file_number)
                )
                if cursor.rowcount > 0:
                    logger.info(
                        f"Updated page counts for {file_number}: "
                        f"total={total_pages}, letter={letter_pages}, "
                        f"legal={legal_pages}, other={other_pages}"
                    )
                    return True
                return False
                
        except sqlite3.Error as e:
            logger.error(f"Failed to update page counts for {file_number}: {e}")
            return False
    
    def delete_closing(self, file_number: str) -> bool:
        """
        Delete a closing record.
        
        Args:
            file_number: The file number to delete
        
        Returns:
            True if deletion successful, False otherwise
        
        Note:
            This only deletes the database record, not the folder/files.
        
        Example:
            >>> db.delete_closing("2025-001")
        """
        query = "DELETE FROM closings WHERE file_number = ?"
        
        try:
            with self.connection:
                cursor = self.connection.execute(query, (file_number,))
                if cursor.rowcount > 0:
                    logger.info(f"Deleted closing {file_number}")
                    return True
                else:
                    logger.warning(f"Closing {file_number} not found")
                    return False
                    
        except sqlite3.Error as e:
            logger.error(f"Failed to delete closing {file_number}: {e}")
            return False
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get summary statistics for all closings.
        
        Returns:
            Dictionary with counts by status and totals
        
        Example:
            >>> stats = db.get_statistics()
            >>> print(stats['total_closings'])
            15
        """
        try:
            stats: Dict[str, Any] = {}
            
            # Total count
            cursor = self.connection.execute("SELECT COUNT(*) FROM closings")
            stats['total_closings'] = cursor.fetchone()[0]
            
            # Count by status
            cursor = self.connection.execute(
                "SELECT status, COUNT(*) as count FROM closings GROUP BY status"
            )
            stats['by_status'] = {row['status']: row['count'] for row in cursor.fetchall()}
            
            # Total pages processed
            cursor = self.connection.execute(
                "SELECT SUM(total_pages) as total, SUM(letter_pages) as letter, "
                "SUM(legal_pages) as legal, SUM(other_pages) as other FROM closings"
            )
            row = cursor.fetchone()
            stats['total_pages'] = row['total'] or 0
            stats['total_letter_pages'] = row['letter'] or 0
            stats['total_legal_pages'] = row['legal'] or 0
            stats['total_other_pages'] = row['other'] or 0
            
            return stats
            
        except sqlite3.Error as e:
            logger.error(f"Failed to get statistics: {e}")
            return {}
    
    def close(self) -> None:
        """Close the database connection."""
        if self.connection:
            self.connection.close()
            logger.debug("Database connection closed")
    
    def update_workflow_step(
        self,
        file_number: str,
        step: str,
        completed: bool
    ) -> bool:
        """
        Update a workflow step (printed, signed, scanned, approved).
        
        Args:
            file_number: The file number to update
            step: The step name ('printed', 'signed', 'scanned', 'approved')
            completed: True to mark as complete (sets timestamp), False to clear
        
        Returns:
            True if update successful, False otherwise
        """
        valid_steps = {'printed', 'signed', 'scanned', 'approved'}
        if step not in valid_steps:
            logger.warning(f"Invalid workflow step: {step}")
            return False
        
        column = f"{step}_at"
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S") if completed else None
        
        query = f"UPDATE closings SET {column} = ? WHERE file_number = ?"
        
        try:
            with self.connection:
                cursor = self.connection.execute(query, (timestamp, file_number))
                if cursor.rowcount > 0:
                    logger.info(f"Updated {step} for {file_number}: {timestamp}")
                    
                    # Check if all steps complete and auto-resolve
                    if completed and self.is_workflow_complete(file_number):
                        resolved_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                        self.update_closing(file_number, status='Resolved', resolved_at=resolved_time)
                        logger.info(f"Auto-resolved {file_number} - all workflow steps complete")
                    
                    return True
                return False
                
        except sqlite3.Error as e:
            logger.error(f"Failed to update workflow step {step} for {file_number}: {e}")
            return False
    
    def is_workflow_complete(self, file_number: str) -> bool:
        """
        Check if all workflow steps are complete for a closing.
        
        Args:
            file_number: The file number to check
        
        Returns:
            True if all steps (printed, signed, scanned, approved) are complete
        """
        query = """
        SELECT printed_at, signed_at, scanned_at, approved_at 
        FROM closings WHERE file_number = ?
        """
        
        try:
            cursor = self.connection.execute(query, (file_number,))
            result = cursor.fetchone()
            
            if result:
                return all([
                    result['printed_at'],
                    result['signed_at'],
                    result['scanned_at'],
                    result['approved_at']
                ])
            return False
            
        except sqlite3.Error as e:
            logger.error(f"Failed to check workflow for {file_number}: {e}")
            return False
    
    def get_active_closings(
        self,
        year_filter: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all active (non-resolved) closings.
        
        Args:
            year_filter: Optional year filter
        
        Returns:
            List of active closing records
        """
        query = "SELECT * FROM closings WHERE status != 'Resolved'"
        params: List[Any] = []
        
        if year_filter:
            query += " AND file_number LIKE ?"
            params.append(f"{year_filter}-%")
        
        query += " ORDER BY date_added DESC"
        
        try:
            cursor = self.connection.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get active closings: {e}")
            return []
    
    def get_resolved_closings(
        self,
        year_filter: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all resolved closings.
        
        Args:
            year_filter: Optional year filter
        
        Returns:
            List of resolved closing records
        """
        query = "SELECT * FROM closings WHERE status = 'Resolved'"
        params: List[Any] = []
        
        if year_filter:
            query += " AND file_number LIKE ?"
            params.append(f"{year_filter}-%")
        
        query += " ORDER BY approved_at DESC"
        
        try:
            cursor = self.connection.execute(query, params)
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get resolved closings: {e}")
            return []
    
    def reactivate_closing(self, file_number: str) -> bool:
        """
        Move a resolved closing back to active status.
        
        Args:
            file_number: The file number to reactivate
        
        Returns:
            True if successful
        """
        return self.update_closing(file_number, status='Active', resolved_at=None)
    
    def export_to_csv(self, csv_path: str) -> bool:
        """
        Export all closings to a CSV file.
        
        Args:
            csv_path: Path for the CSV file
        
        Returns:
            True if successful
        """
        import csv
        
        query = """
        SELECT 
            file_number,
            client_name,
            lender,
            loan_amount,
            property_address,
            date_added,
            closing_date,
            status,
            total_pages,
            printed_at,
            signed_at,
            scanned_at,
            approved_at,
            resolved_at
        FROM closings
        ORDER BY date_added DESC
        """
        
        headers = [
            'File Number',
            'Borrower',
            'Lender',
            'Loan Amount',
            'Property Address',
            'Date Created',
            'Closing Date',
            'Status',
            'Total Pages',
            'Printed',
            'Signed',
            'Scanned',
            'Approved',
            'Resolved'
        ]
        
        try:
            cursor = self.connection.execute(query)
            rows = cursor.fetchall()
            
            with open(csv_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                
                for row in rows:
                    # Format dates to just date portion if present
                    formatted_row = []
                    for i, value in enumerate(row):
                        if value and i >= 9:  # Date columns (printed_at onwards)
                            # Extract just the date part
                            formatted_row.append(str(value)[:10] if value else '')
                        else:
                            formatted_row.append(value if value is not None else '')
                    writer.writerow(formatted_row)
            
            logger.info(f"Exported {len(rows)} closings to {csv_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to export to CSV: {e}")
            return False
