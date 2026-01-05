"""
Module: offer_database.py
Purpose: Database operations for signing offers tracking
Created: 2025-12-14
Modified: 2025-12-14
Dependencies: sqlite3, logging, datetime

Usage:
    from core.offer_database import OfferDatabase
    
    offer_db = OfferDatabase(db_connection)
    offer_id = offer_db.save_offer(offer_data)
    offers = offer_db.get_offers_by_status('Pending')
    trends = offer_db.get_offer_trends()

Notes:
    - Uses same database file as closings
    - Tracks offer status: Pending, Accepted, Declined, Expired
    - Supports trend analysis and reporting
"""

import sqlite3
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)


class OfferDatabase:
    """
    Database manager for signing offer records.
    
    Extends the closings database to track incoming offers
    for trend analysis and availability checking.
    
    Attributes:
        connection: SQLite database connection (shared with ClosingDatabase)
    
    Methods:
        save_offer: Create or update an offer record
        get_offer: Retrieve a single offer by ID
        get_offers_by_status: Get offers filtered by status
        update_offer_status: Update offer status
        get_offer_trends: Get statistics and trends
        get_recent_offers: Get recent offers
    """
    
    # Valid offer statuses
    STATUSES = ['Pending', 'Accepted', 'Declined', 'Expired', 'Conflict']
    
    # Decline reasons
    DECLINE_REASONS = [
        'Schedule conflict',
        'Too far',
        'Fee too low',
        'Already booked',
        'Personal',
        'Other'
    ]
    
    def __init__(self, connection: sqlite3.Connection):
        """
        Initialize offer database with existing connection.
        
        Args:
            connection: SQLite connection from ClosingDatabase
        """
        self.connection = connection
        self._create_offers_table()
        logger.info("OfferDatabase initialized")
    
    def _create_offers_table(self) -> None:
        """Create the offers table if it doesn't exist."""
        create_sql = """
        CREATE TABLE IF NOT EXISTS offers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            
            -- When received/checked
            received_at TEXT NOT NULL,
            
            -- Offer details
            signing_date TEXT NOT NULL,
            signing_time TEXT,
            time_tbd INTEGER DEFAULT 0,
            location TEXT,
            city TEXT,
            state TEXT DEFAULT 'SC',
            zip_code TEXT,
            
            -- Job details
            product_type TEXT,
            fee REAL,
            scanbacks INTEGER DEFAULT 0,
            
            -- Source
            source TEXT DEFAULT 'CloseWise',
            
            -- Decision
            status TEXT DEFAULT 'Pending',
            decided_at TEXT,
            decline_reason TEXT,
            
            -- Linked closing (if accepted)
            closing_file_number TEXT,
            
            -- Notes
            notes TEXT,
            
            -- Raw email for reference
            raw_email TEXT
        )
        """
        
        try:
            with self.connection:
                self.connection.execute(create_sql)
            logger.debug("Offers table verified/created")
        except sqlite3.Error as e:
            logger.error(f"Failed to create offers table: {e}")
            raise
    
    def save_offer(self, offer_data: Dict[str, Any]) -> int:
        """
        Save a new offer to the database.
        
        Args:
            offer_data: Dictionary with offer details:
                - signing_date: Date in YYYY-MM-DD format (required)
                - signing_time: Time in HH:MM format or None
                - time_tbd: Boolean
                - location: Full location string
                - city: City name
                - state: State code
                - zip_code: ZIP code
                - product_type: Product type string
                - fee: Float amount
                - scanbacks: Boolean
                - source: Source name
                - raw_email: Original email text
        
        Returns:
            ID of the created offer
        
        Example:
            >>> offer_id = offer_db.save_offer({
            ...     'signing_date': '2025-12-15',
            ...     'signing_time': '14:00',
            ...     'location': 'Aiken, SC 29803',
            ...     'fee': 200.0
            ... })
        """
        received_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        insert_sql = """
        INSERT INTO offers (
            received_at, signing_date, signing_time, time_tbd,
            location, city, state, zip_code,
            product_type, fee, scanbacks, source, raw_email
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        
        try:
            with self.connection:
                cursor = self.connection.execute(insert_sql, (
                    received_at,
                    offer_data.get('signing_date'),
                    offer_data.get('signing_time'),
                    1 if offer_data.get('time_tbd') else 0,
                    offer_data.get('location'),
                    offer_data.get('city'),
                    offer_data.get('state', 'SC'),
                    offer_data.get('zip_code'),
                    offer_data.get('product_type'),
                    offer_data.get('fee'),
                    1 if offer_data.get('scanbacks') else 0,
                    offer_data.get('source', 'CloseWise'),
                    offer_data.get('raw_email', '')
                ))
                
                offer_id = cursor.lastrowid
                logger.info(f"Saved offer {offer_id}: {offer_data.get('location')} on {offer_data.get('signing_date')}")
                return offer_id
                
        except sqlite3.Error as e:
            logger.error(f"Failed to save offer: {e}")
            raise
    
    def get_offer(self, offer_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieve a single offer by ID.
        
        Args:
            offer_id: Offer ID
        
        Returns:
            Dictionary with offer data, or None if not found
        """
        query = "SELECT * FROM offers WHERE id = ?"
        
        try:
            cursor = self.connection.execute(query, (offer_id,))
            result = cursor.fetchone()
            
            if result:
                return dict(result)
            return None
            
        except sqlite3.Error as e:
            logger.error(f"Failed to get offer {offer_id}: {e}")
            return None
    
    def get_offers_by_status(
        self,
        status: str,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get offers filtered by status.
        
        Args:
            status: Status to filter by ('Pending', 'Accepted', 'Declined', 'Expired')
            limit: Maximum number of results
        
        Returns:
            List of offer dictionaries
        """
        query = """
        SELECT * FROM offers 
        WHERE status = ?
        ORDER BY signing_date DESC, signing_time DESC
        LIMIT ?
        """
        
        try:
            cursor = self.connection.execute(query, (status, limit))
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get offers by status {status}: {e}")
            return []
    
    def get_recent_offers(self, days: int = 30) -> List[Dict[str, Any]]:
        """
        Get recent offers.
        
        Args:
            days: Number of days to look back
        
        Returns:
            List of offer dictionaries
        """
        cutoff = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
        
        query = """
        SELECT * FROM offers 
        WHERE received_at >= ?
        ORDER BY received_at DESC
        """
        
        try:
            cursor = self.connection.execute(query, (cutoff,))
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get recent offers: {e}")
            return []
    
    def get_all_offers(
        self,
        limit: int = 500,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Get all offers with pagination.
        
        Args:
            limit: Maximum number of results
            offset: Number of records to skip
        
        Returns:
            List of offer dictionaries
        """
        query = """
        SELECT * FROM offers 
        ORDER BY received_at DESC
        LIMIT ? OFFSET ?
        """
        
        try:
            cursor = self.connection.execute(query, (limit, offset))
            return [dict(row) for row in cursor.fetchall()]
        except sqlite3.Error as e:
            logger.error(f"Failed to get all offers: {e}")
            return []
    
    def update_offer_status(
        self,
        offer_id: int,
        status: str,
        decline_reason: Optional[str] = None,
        closing_file_number: Optional[str] = None,
        notes: Optional[str] = None
    ) -> bool:
        """
        Update offer status.
        
        Args:
            offer_id: Offer ID to update
            status: New status
            decline_reason: Reason if declining
            closing_file_number: Linked closing if accepted
            notes: Additional notes
        
        Returns:
            True if successful
        """
        decided_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        query = """
        UPDATE offers SET 
            status = ?,
            decided_at = ?,
            decline_reason = ?,
            closing_file_number = ?,
            notes = COALESCE(?, notes)
        WHERE id = ?
        """
        
        try:
            with self.connection:
                cursor = self.connection.execute(query, (
                    status,
                    decided_at,
                    decline_reason,
                    closing_file_number,
                    notes,
                    offer_id
                ))
                
                if cursor.rowcount > 0:
                    logger.info(f"Updated offer {offer_id} status to {status}")
                    return True
                return False
                
        except sqlite3.Error as e:
            logger.error(f"Failed to update offer {offer_id}: {e}")
            return False
    
    def delete_offer(self, offer_id: int) -> bool:
        """
        Delete an offer.
        
        Args:
            offer_id: Offer ID to delete
        
        Returns:
            True if successful
        """
        query = "DELETE FROM offers WHERE id = ?"
        
        try:
            with self.connection:
                cursor = self.connection.execute(query, (offer_id,))
                
                if cursor.rowcount > 0:
                    logger.info(f"Deleted offer {offer_id}")
                    return True
                return False
                
        except sqlite3.Error as e:
            logger.error(f"Failed to delete offer {offer_id}: {e}")
            return False
    
    def get_offer_trends(self) -> Dict[str, Any]:
        """
        Get offer statistics and trends.
        
        Returns:
            Dictionary with:
                - total_offers: Total count
                - by_status: Count by status
                - by_month: Count by month
                - by_location: Count by city
                - avg_fee: Average fee
                - acceptance_rate: Percentage accepted
                - by_decline_reason: Count by decline reason
        """
        trends = {
            'total_offers': 0,
            'by_status': {},
            'by_month': {},
            'by_location': {},
            'avg_fee': 0,
            'acceptance_rate': 0,
            'by_decline_reason': {}
        }
        
        try:
            # Total count
            cursor = self.connection.execute("SELECT COUNT(*) FROM offers")
            trends['total_offers'] = cursor.fetchone()[0]
            
            if trends['total_offers'] == 0:
                return trends
            
            # By status
            cursor = self.connection.execute(
                "SELECT status, COUNT(*) as count FROM offers GROUP BY status"
            )
            trends['by_status'] = {row['status']: row['count'] for row in cursor.fetchall()}
            
            # By month
            cursor = self.connection.execute("""
                SELECT strftime('%Y-%m', signing_date) as month, COUNT(*) as count 
                FROM offers 
                GROUP BY month 
                ORDER BY month DESC
                LIMIT 12
            """)
            trends['by_month'] = {row['month']: row['count'] for row in cursor.fetchall()}
            
            # By city
            cursor = self.connection.execute("""
                SELECT city, COUNT(*) as count 
                FROM offers 
                WHERE city IS NOT NULL
                GROUP BY city 
                ORDER BY count DESC
                LIMIT 10
            """)
            trends['by_location'] = {row['city']: row['count'] for row in cursor.fetchall()}
            
            # Average fee
            cursor = self.connection.execute(
                "SELECT AVG(fee) FROM offers WHERE fee IS NOT NULL"
            )
            avg = cursor.fetchone()[0]
            trends['avg_fee'] = round(avg, 2) if avg else 0
            
            # Acceptance rate
            accepted = trends['by_status'].get('Accepted', 0)
            decided = accepted + trends['by_status'].get('Declined', 0)
            if decided > 0:
                trends['acceptance_rate'] = round((accepted / decided) * 100, 1)
            
            # By decline reason
            cursor = self.connection.execute("""
                SELECT decline_reason, COUNT(*) as count 
                FROM offers 
                WHERE decline_reason IS NOT NULL
                GROUP BY decline_reason 
                ORDER BY count DESC
            """)
            trends['by_decline_reason'] = {
                row['decline_reason']: row['count'] 
                for row in cursor.fetchall()
            }
            
            return trends
            
        except sqlite3.Error as e:
            logger.error(f"Failed to get offer trends: {e}")
            return trends
    
    def get_fee_by_location(self) -> Dict[str, float]:
        """
        Get average fee by location.
        
        Returns:
            Dictionary of city -> average fee
        """
        query = """
        SELECT city, AVG(fee) as avg_fee, COUNT(*) as count
        FROM offers 
        WHERE city IS NOT NULL AND fee IS NOT NULL
        GROUP BY city
        HAVING count >= 2
        ORDER BY avg_fee DESC
        """
        
        try:
            cursor = self.connection.execute(query)
            return {
                row['city']: round(row['avg_fee'], 2) 
                for row in cursor.fetchall()
            }
        except sqlite3.Error as e:
            logger.error(f"Failed to get fee by location: {e}")
            return {}
