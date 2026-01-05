"""
Module: history_tracker.py
Purpose: Track file sorting operations in SQLite database for history and undo
Created: 2024-01-22
Modified: 2024-01-22
Dependencies: sqlite3, pathlib, logging

Usage:
    tracker = HistoryTracker("data/history.db")
    tracker.log_operation(result)
    history = tracker.get_recent_operations(limit=50)
    
Notes:
    - Stores all sort operations with timestamps
    - Enables undo functionality
    - Tracks success/failure for statistics
    - Separate database per machine to avoid sync conflicts
"""

import logging
import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from contextlib import contextmanager

logger = logging.getLogger(__name__)


class HistoryTracker:
    """
    Track file sorting operations in SQLite database.
    
    Attributes:
        db_path: Path to SQLite database file
        connection: Database connection (when open)
    """
    
    def __init__(self, db_path: Path):
        """
        Initialize history tracker.
        
        Args:
            db_path: Path to SQLite database file
            
        Example:
            >>> tracker = HistoryTracker(Path("data/history.db"))
        """
        self.db_path = Path(db_path)
        self._ensure_database()
        logger.info(f"History tracker initialized: {db_path}")
    
    def _ensure_database(self):
        """Create database and tables if they don't exist."""
        # Create parent directories
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create tables
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Operations table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS operations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                    operation_type TEXT NOT NULL,
                    source_path TEXT NOT NULL,
                    destination_path TEXT,
                    file_name TEXT NOT NULL,
                    file_size INTEGER,
                    file_extension TEXT,
                    course_name TEXT,
                    course_code TEXT,
                    classification_confidence INTEGER,
                    classification_method TEXT,
                    status TEXT NOT NULL,
                    error_message TEXT,
                    duplicate_handled INTEGER DEFAULT 0,
                    renamed_to TEXT,
                    is_academic INTEGER DEFAULT 0,
                    fallback_category TEXT
                )
            """)
            
            # Learned patterns table (for learning engine)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS learned_patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    pattern TEXT NOT NULL,
                    course_name TEXT NOT NULL,
                    course_code TEXT NOT NULL,
                    occurrences INTEGER DEFAULT 1,
                    confidence INTEGER DEFAULT 50,
                    created_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                    last_used DATETIME DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(pattern, course_name)
                )
            """)
            
            # Statistics table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS statistics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date DATE NOT NULL,
                    total_files INTEGER DEFAULT 0,
                    successful_sorts INTEGER DEFAULT 0,
                    failed_sorts INTEGER DEFAULT 0,
                    auto_sorted INTEGER DEFAULT 0,
                    manual_sorted INTEGER DEFAULT 0,
                    files_by_course TEXT,
                    UNIQUE(date)
                )
            """)
            
            # Create indexes for better query performance
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_timestamp 
                ON operations(timestamp DESC)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_course 
                ON operations(course_name)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_status 
                ON operations(status)
            """)
            
            conn.commit()
            logger.debug("Database tables created/verified")
    
    @contextmanager
    def _get_connection(self):
        """
        Context manager for database connections.
        
        Yields:
            sqlite3.Connection
        """
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
        finally:
            conn.close()
    
    def log_operation(
        self,
        sort_result: Any,
        classification_result: Optional[Any] = None
    ) -> int:
        """
        Log a sorting operation to database.
        
        Args:
            sort_result: SortResult object from sorter_engine
            classification_result: ClassificationResult from file_classifier
            
        Returns:
            ID of inserted record
            
        Example:
            >>> operation_id = tracker.log_operation(sort_result, class_result)
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Extract data from results
            source_path = str(sort_result.source_path)
            file_name = sort_result.source_path.name
            file_extension = sort_result.source_path.suffix.lstrip('.')
            
            # Get file size
            file_size = None
            if sort_result.source_path.exists():
                try:
                    file_size = sort_result.source_path.stat().st_size
                except Exception as e:
                    logger.debug(f"Could not get file size: {e}")
            
            # Extract classification data
            course_name = None
            course_code = None
            confidence = 0
            method = "none"
            is_academic = 0
            fallback_category = None
            
            if classification_result:
                course_name = classification_result.course_name
                course_code = classification_result.course_code
                confidence = classification_result.confidence
                method = classification_result.method
                is_academic = 1 if classification_result.is_academic else 0
                fallback_category = classification_result.fallback_category
            
            # Insert operation
            cursor.execute("""
                INSERT INTO operations (
                    operation_type, source_path, destination_path,
                    file_name, file_size, file_extension,
                    course_name, course_code,
                    classification_confidence, classification_method,
                    status, error_message,
                    duplicate_handled, renamed_to,
                    is_academic, fallback_category
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                sort_result.operation,
                source_path,
                str(sort_result.destination_path) if sort_result.destination_path else None,
                file_name,
                file_size,
                file_extension,
                course_name,
                course_code,
                confidence,
                method,
                'success' if sort_result.success else 'failed',
                sort_result.error_message,
                1 if sort_result.duplicate_handled else 0,
                sort_result.renamed_to,
                is_academic,
                fallback_category
            ))
            
            conn.commit()
            operation_id = cursor.lastrowid
            
            logger.info(f"Logged operation ID {operation_id}: {file_name}")
            
            # Update daily statistics
            self._update_statistics(conn, sort_result, classification_result)
            
            return operation_id
    
    def _update_statistics(
        self,
        conn: sqlite3.Connection,
        sort_result: Any,
        classification_result: Optional[Any]
    ):
        """Update daily statistics."""
        today = datetime.now().date()
        cursor = conn.cursor()
        
        # Get or create today's stats
        cursor.execute("""
            INSERT OR IGNORE INTO statistics (date, files_by_course)
            VALUES (?, '{}')
        """, (today,))
        
        # Update counters
        if sort_result.success:
            cursor.execute("""
                UPDATE statistics
                SET total_files = total_files + 1,
                    successful_sorts = successful_sorts + 1
                WHERE date = ?
            """, (today,))
        else:
            cursor.execute("""
                UPDATE statistics
                SET total_files = total_files + 1,
                    failed_sorts = failed_sorts + 1
                WHERE date = ?
            """, (today,))
        
        conn.commit()
    
    def get_recent_operations(
        self,
        limit: int = 50,
        days: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        Get recent sorting operations.
        
        Args:
            limit: Maximum number of operations to return
            days: Only get operations from last N days
            
        Returns:
            List of operation dictionaries
            
        Example:
            >>> recent = tracker.get_recent_operations(limit=20, days=7)
            >>> for op in recent:
            ...     print(f"{op['file_name']} -> {op['course_name']}")
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            query = "SELECT * FROM operations"
            params = []
            
            if days:
                cutoff = datetime.now() - timedelta(days=days)
                query += " WHERE timestamp >= ?"
                params.append(cutoff)
            
            query += " ORDER BY timestamp DESC LIMIT ?"
            params.append(limit)
            
            cursor.execute(query, params)
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_operations_by_course(
        self,
        course_name: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get operations for a specific course.
        
        Args:
            course_name: Name of course
            limit: Maximum number to return
            
        Returns:
            List of operation dictionaries
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM operations
                WHERE course_name = ?
                ORDER BY timestamp DESC
                LIMIT ?
            """, (course_name, limit))
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def get_statistics(self, days: int = 30) -> Dict[str, Any]:
        """
        Get sorting statistics for last N days.
        
        Args:
            days: Number of days to include
            
        Returns:
            Dictionary with statistics
            
        Example:
            >>> stats = tracker.get_statistics(days=7)
            >>> print(f"Total files: {stats['total_files']}")
            >>> print(f"Success rate: {stats['success_rate']}%")
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cutoff = datetime.now() - timedelta(days=days)
            
            cursor.execute("""
                SELECT
                    COUNT(*) as total_operations,
                    SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) as successful,
                    SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed,
                    COUNT(DISTINCT course_name) as unique_courses,
                    AVG(classification_confidence) as avg_confidence
                FROM operations
                WHERE timestamp >= ?
            """, (cutoff,))
            
            row = cursor.fetchone()
            
            stats = dict(row)
            
            # Calculate success rate
            if stats['total_operations'] > 0:
                stats['success_rate'] = (stats['successful'] / stats['total_operations']) * 100
            else:
                stats['success_rate'] = 0
            
            # Get course breakdown
            cursor.execute("""
                SELECT course_name, COUNT(*) as count
                FROM operations
                WHERE timestamp >= ? AND course_name IS NOT NULL
                GROUP BY course_name
                ORDER BY count DESC
            """, (cutoff,))
            
            stats['by_course'] = [dict(row) for row in cursor.fetchall()]
            
            return stats
    
    def can_undo_operation(self, operation_id: int) -> bool:
        """
        Check if operation can be undone.
        
        Args:
            operation_id: ID of operation
            
        Returns:
            True if operation can be undone
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT destination_path, status
                FROM operations
                WHERE id = ?
            """, (operation_id,))
            
            row = cursor.fetchone()
            
            if not row:
                return False
            
            # Can undo if successful and destination still exists
            if row['status'] == 'success' and row['destination_path']:
                dest_path = Path(row['destination_path'])
                return dest_path.exists()
            
            return False
    
    def mark_operation_undone(self, operation_id: int):
        """
        Mark an operation as undone.
        
        Args:
            operation_id: ID of operation
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                UPDATE operations
                SET status = 'undone'
                WHERE id = ?
            """, (operation_id,))
            
            conn.commit()
            logger.info(f"Marked operation {operation_id} as undone")
    
    def learn_pattern(
        self,
        pattern: str,
        course_name: str,
        course_code: str
    ):
        """
        Learn a filename pattern for a course.
        
        Args:
            pattern: Filename pattern
            course_name: Course name
            course_code: Course code
            
        Example:
            >>> tracker.learn_pattern("Week*_Reading", "DMSB 711", "Strategic Mgmt")
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Check if pattern exists
            cursor.execute("""
                SELECT id, occurrences FROM learned_patterns
                WHERE pattern = ? AND course_name = ?
            """, (pattern, course_name))
            
            row = cursor.fetchone()
            
            if row:
                # Increment occurrences
                new_occurrences = row['occurrences'] + 1
                new_confidence = min(50 + (new_occurrences * 10), 95)
                
                cursor.execute("""
                    UPDATE learned_patterns
                    SET occurrences = ?,
                        confidence = ?,
                        last_used = CURRENT_TIMESTAMP
                    WHERE id = ?
                """, (new_occurrences, new_confidence, row['id']))
            else:
                # Insert new pattern
                cursor.execute("""
                    INSERT INTO learned_patterns
                    (pattern, course_name, course_code, occurrences, confidence)
                    VALUES (?, ?, ?, 1, 50)
                """, (pattern, course_name, course_code))
            
            conn.commit()
            logger.info(f"Learned pattern: {pattern} -> {course_name}")
    
    def get_learned_patterns(self) -> List[Dict[str, Any]]:
        """
        Get all learned patterns.
        
        Returns:
            List of pattern dictionaries
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cursor.execute("""
                SELECT * FROM learned_patterns
                ORDER BY confidence DESC, occurrences DESC
            """)
            
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
    
    def clear_old_history(self, days: int = 365):
        """
        Clear history older than N days.
        
        Args:
            days: Keep history newer than this many days
            
        Returns:
            Number of records deleted
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            cutoff = datetime.now() - timedelta(days=days)
            
            cursor.execute("""
                DELETE FROM operations
                WHERE timestamp < ?
            """, (cutoff,))
            
            deleted = cursor.rowcount
            conn.commit()
            
            logger.info(f"Cleared {deleted} old history records")
            return deleted


def test_history():
    """Test function for history tracker."""
    from dataclasses import dataclass
    from datetime import datetime
    
    # Mock SortResult
    @dataclass
    class MockSortResult:
        success: bool
        source_path: Path
        destination_path: Path
        operation: str = "move"
        error_message: Optional[str] = None
        duplicate_handled: bool = False
        renamed_to: Optional[str] = None
        timestamp: datetime = None
    
    # Create test database
    test_db = Path("test_history.db")
    tracker = HistoryTracker(test_db)
    
    # Log test operation
    result = MockSortResult(
        success=True,
        source_path=Path("test.pdf"),
        destination_path=Path("dest/test.pdf")
    )
    
    op_id = tracker.log_operation(result)
    print(f"Logged operation ID: {op_id}")
    
    # Get recent operations
    recent = tracker.get_recent_operations(limit=10)
    print(f"Recent operations: {len(recent)}")
    
    # Get statistics
    stats = tracker.get_statistics()
    print(f"Statistics: {stats}")
    
    # Cleanup
    test_db.unlink()
    print("Test complete")


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    test_history()
