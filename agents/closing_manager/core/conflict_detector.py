"""
Module: conflict_detector.py
Purpose: Detect scheduling conflicts between signing appointments
Created: 2025-12-14
Modified: 2025-12-14
Dependencies: datetime, logging, core.route_calculator

Usage:
    from core.conflict_detector import ConflictDetector
    
    detector = ConflictDetector(db, config)
    conflicts = detector.check_conflicts(
        date="2025-12-15",
        time="14:00",
        address="123 Main St, Lexington, SC"
    )
    
    if conflicts:
        for c in conflicts:
            print(c['message'])

Notes:
    - Checks for time overlaps considering drive time
    - Uses configurable signing duration and buffer
    - Returns detailed conflict information for UI display
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, TYPE_CHECKING

from core.route_calculator import RouteCalculator

if TYPE_CHECKING:
    from core.database import ClosingDatabase

logger = logging.getLogger(__name__)


class ConflictDetector:
    """
    Detects scheduling conflicts for signing appointments.
    
    Considers signing duration, buffer time, and drive time
    between locations to determine if appointments are feasible.
    
    Attributes:
        db: ClosingDatabase instance
        route_calc: RouteCalculator instance
        signing_duration: Minutes per signing (default 45)
        buffer_minutes: Buffer between appointments (default 15)
        home_base: Home/office address for first/last checks
    
    Methods:
        check_conflicts: Check if a new appointment conflicts with existing
        get_day_schedule: Get all appointments for a date with gaps
    """
    
    def __init__(
        self,
        db: 'ClosingDatabase',
        config: Dict[str, Any]
    ):
        """
        Initialize conflict detector.
        
        Args:
            db: ClosingDatabase instance
            config: Configuration dictionary with route_planning section
        """
        self.db = db
        
        # Get route planning config
        route_config = config.get('route_planning', {})
        
        self.signing_duration = route_config.get('signing_duration_minutes', 45)
        self.buffer_minutes = route_config.get('buffer_minutes', 15)
        self.home_base = route_config.get('home_base', '')
        
        api_key = route_config.get('openrouteservice_api_key', '')
        self.route_calc = RouteCalculator(api_key)
        
        logger.info(
            f"ConflictDetector initialized: {self.signing_duration}min signing, "
            f"{self.buffer_minutes}min buffer"
        )
    
    def check_conflicts(
        self,
        closing_date: str,
        signing_time: str,
        property_address: str,
        exclude_file_number: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Check if a proposed appointment conflicts with existing ones.
        
        Args:
            closing_date: Date in YYYY-MM-DD format
            signing_time: Time in HH:MM format (24-hour)
            property_address: Address of the new signing
            exclude_file_number: File number to exclude (for editing existing)
        
        Returns:
            List of conflict dictionaries, empty if no conflicts.
            Each conflict contains:
                - type: 'overlap' | 'tight' | 'warning'
                - severity: 'error' | 'warning'
                - message: Human-readable description
                - conflicting_closing: The conflicting closing data
                - details: Additional info (drive times, etc.)
        
        Example:
            >>> conflicts = detector.check_conflicts("2025-12-15", "14:00", "123 Main St")
            >>> if conflicts:
            ...     print(conflicts[0]['message'])
        """
        conflicts = []
        
        if not signing_time or not property_address:
            return conflicts
        
        # Get all closings for this date
        same_day = self._get_closings_for_date(closing_date, exclude_file_number)
        
        if not same_day:
            return conflicts
        
        # Parse the proposed time
        try:
            new_hour, new_minute = map(int, signing_time.split(':'))
            new_start = timedelta(hours=new_hour, minutes=new_minute)
            new_end = new_start + timedelta(minutes=self.signing_duration)
        except ValueError:
            logger.warning(f"Invalid signing time format: {signing_time}")
            return conflicts
        
        # Check against each existing appointment
        for closing in same_day:
            existing_time = closing.get('signing_time', '')
            existing_address = closing.get('property_address', '')
            
            if not existing_time:
                continue
            
            try:
                ex_hour, ex_minute = map(int, existing_time.split(':'))
                ex_start = timedelta(hours=ex_hour, minutes=ex_minute)
                ex_end = ex_start + timedelta(minutes=self.signing_duration)
            except ValueError:
                continue
            
            # Get drive time between locations
            drive_result = self.route_calc.get_drive_time(
                existing_address,
                property_address
            )
            
            drive_minutes = drive_result.get('duration_minutes', 30)  # Default 30 if failed
            drive_source = drive_result.get('source', 'estimate')
            
            # Total transition time: signing + buffer + drive
            transition_time = timedelta(
                minutes=self.signing_duration + self.buffer_minutes + drive_minutes
            )
            
            # Check for conflicts
            conflict = self._analyze_conflict(
                new_start=new_start,
                new_end=new_end,
                ex_start=ex_start,
                ex_end=ex_end,
                drive_minutes=drive_minutes,
                drive_source=drive_source,
                closing=closing,
                new_address=property_address
            )
            
            if conflict:
                conflicts.append(conflict)
        
        return conflicts
    
    def _analyze_conflict(
        self,
        new_start: timedelta,
        new_end: timedelta,
        ex_start: timedelta,
        ex_end: timedelta,
        drive_minutes: int,
        drive_source: str,
        closing: Dict[str, Any],
        new_address: str
    ) -> Optional[Dict[str, Any]]:
        """
        Analyze potential conflict between two appointments.
        
        Returns conflict dict if there's an issue, None if OK.
        """
        file_number = closing['file_number']
        client = closing['client_name']
        ex_address = closing.get('property_address', 'Unknown location')
        
        # Format times for messages
        def format_time(td: timedelta) -> str:
            total_minutes = int(td.total_seconds() / 60)
            hours = total_minutes // 60
            minutes = total_minutes % 60
            period = 'AM' if hours < 12 else 'PM'
            display_hour = hours if hours <= 12 else hours - 12
            if display_hour == 0:
                display_hour = 12
            return f"{display_hour}:{minutes:02d} {period}"
        
        new_start_str = format_time(new_start)
        ex_start_str = format_time(ex_start)
        
        buffer_td = timedelta(minutes=self.buffer_minutes)
        drive_td = timedelta(minutes=drive_minutes)
        
        # Determine relationship
        approx = "~" if drive_source == 'estimate' else ""
        
        # Case 1: Direct time overlap (same time or overlapping windows)
        if new_start < ex_end and new_end > ex_start:
            return {
                'type': 'overlap',
                'severity': 'error',
                'message': (
                    f"⛔ TIME OVERLAP with {file_number} ({client})\n"
                    f"Existing: {ex_start_str} at {ex_address}\n"
                    f"Both appointments overlap in time."
                ),
                'conflicting_closing': closing,
                'details': {
                    'existing_time': ex_start_str,
                    'existing_address': ex_address,
                    'drive_minutes': drive_minutes,
                    'drive_source': drive_source
                }
            }
        
        # Case 2: New appointment is AFTER existing - can we get there in time?
        if new_start >= ex_end:
            # When would we be ready to leave the existing appointment?
            ready_to_leave = ex_start + timedelta(minutes=self.signing_duration) + buffer_td
            arrival_time = ready_to_leave + drive_td
            
            if arrival_time > new_start:
                late_by = int((arrival_time - new_start).total_seconds() / 60)
                arrival_str = format_time(arrival_time)
                
                return {
                    'type': 'tight',
                    'severity': 'error',
                    'message': (
                        f"⚠️ CONFLICT with {file_number} ({client})\n"
                        f"Existing: {ex_start_str} at {ex_address}\n"
                        f"After {self.signing_duration}min signing + {self.buffer_minutes}min buffer + "
                        f"{approx}{drive_minutes}min drive,\n"
                        f"you'd arrive at {arrival_str} — {late_by} min late."
                    ),
                    'conflicting_closing': closing,
                    'details': {
                        'existing_time': ex_start_str,
                        'existing_address': ex_address,
                        'drive_minutes': drive_minutes,
                        'drive_source': drive_source,
                        'late_by_minutes': late_by,
                        'arrival_time': arrival_str
                    }
                }
            else:
                # It works, but check if it's tight (less than 10 min buffer)
                gap = int((new_start - arrival_time).total_seconds() / 60)
                if gap < 10:
                    arrival_str = format_time(arrival_time)
                    return {
                        'type': 'tight',
                        'severity': 'warning',
                        'message': (
                            f"⏱️ TIGHT SCHEDULE with {file_number} ({client})\n"
                            f"Existing: {ex_start_str} at {ex_address}\n"
                            f"You'd arrive with only {gap} min to spare. "
                            f"Consider allowing more buffer."
                        ),
                        'conflicting_closing': closing,
                        'details': {
                            'existing_time': ex_start_str,
                            'existing_address': ex_address,
                            'drive_minutes': drive_minutes,
                            'gap_minutes': gap
                        }
                    }
        
        # Case 3: New appointment is BEFORE existing - can we get to the existing on time?
        if new_start < ex_start:
            # When would we be ready to leave the NEW appointment?
            ready_to_leave = new_start + timedelta(minutes=self.signing_duration) + buffer_td
            arrival_time = ready_to_leave + drive_td
            
            if arrival_time > ex_start:
                late_by = int((arrival_time - ex_start).total_seconds() / 60)
                arrival_str = format_time(arrival_time)
                
                return {
                    'type': 'tight',
                    'severity': 'error',
                    'message': (
                        f"⚠️ CONFLICT - You'd be late to {file_number} ({client})\n"
                        f"Existing: {ex_start_str} at {ex_address}\n"
                        f"After this new signing + {self.buffer_minutes}min buffer + "
                        f"{approx}{drive_minutes}min drive,\n"
                        f"you'd arrive at {arrival_str} — {late_by} min late."
                    ),
                    'conflicting_closing': closing,
                    'details': {
                        'existing_time': ex_start_str,
                        'existing_address': ex_address,
                        'drive_minutes': drive_minutes,
                        'drive_source': drive_source,
                        'late_by_minutes': late_by
                    }
                }
            else:
                # Check if tight
                gap = int((ex_start - arrival_time).total_seconds() / 60)
                if gap < 10:
                    return {
                        'type': 'tight',
                        'severity': 'warning',
                        'message': (
                            f"⏱️ TIGHT SCHEDULE - Close to {file_number} ({client})\n"
                            f"Existing: {ex_start_str} at {ex_address}\n"
                            f"You'd arrive with only {gap} min to spare."
                        ),
                        'conflicting_closing': closing,
                        'details': {
                            'existing_time': ex_start_str,
                            'existing_address': ex_address,
                            'drive_minutes': drive_minutes,
                            'gap_minutes': gap
                        }
                    }
        
        return None
    
    def _get_closings_for_date(
        self,
        closing_date: str,
        exclude_file_number: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Get all closings scheduled for a specific date.
        
        Args:
            closing_date: Date in YYYY-MM-DD format
            exclude_file_number: Optional file number to exclude
        
        Returns:
            List of closing dictionaries
        """
        query = """
        SELECT * FROM closings 
        WHERE closing_date = ? AND status != 'Resolved'
        ORDER BY signing_time ASC
        """
        
        try:
            cursor = self.db.connection.execute(query, (closing_date,))
            results = [dict(row) for row in cursor.fetchall()]
            
            if exclude_file_number:
                results = [r for r in results if r['file_number'] != exclude_file_number]
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to get closings for {closing_date}: {e}")
            return []
    
    def get_day_schedule(
        self,
        closing_date: str,
        include_home: bool = True
    ) -> Dict[str, Any]:
        """
        Get a complete day schedule with drive times and gaps.
        
        Args:
            closing_date: Date in YYYY-MM-DD format
            include_home: Include drive from/to home base
        
        Returns:
            Dictionary with:
                - appointments: List of appointments with drive times
                - total_drive_minutes: Sum of all drive times
                - first_departure: When to leave home
                - last_return: When you'd get home
                - warnings: Any scheduling concerns
        """
        closings = self._get_closings_for_date(closing_date)
        
        result = {
            'appointments': [],
            'total_drive_minutes': 0,
            'first_departure': None,
            'last_return': None,
            'warnings': []
        }
        
        if not closings:
            return result
        
        # Sort by signing time
        closings_with_time = [c for c in closings if c.get('signing_time')]
        closings_with_time.sort(key=lambda x: x['signing_time'])
        
        previous_address = self.home_base if include_home else None
        
        for closing in closings_with_time:
            appointment = {
                'closing': closing,
                'drive_from_previous': None,
                'drive_minutes': 0
            }
            
            current_address = closing.get('property_address', '')
            
            if previous_address and current_address:
                drive_result = self.route_calc.get_drive_time(
                    previous_address,
                    current_address
                )
                
                if drive_result['success']:
                    appointment['drive_from_previous'] = previous_address
                    appointment['drive_minutes'] = drive_result['duration_minutes']
                    result['total_drive_minutes'] += drive_result['duration_minutes']
            
            result['appointments'].append(appointment)
            previous_address = current_address
        
        # Calculate drive home from last appointment
        if include_home and previous_address and self.home_base:
            drive_home = self.route_calc.get_drive_time(
                previous_address,
                self.home_base
            )
            
            if drive_home['success']:
                result['total_drive_minutes'] += drive_home['duration_minutes']
                
                # Calculate return time
                last_closing = closings_with_time[-1]
                last_time = last_closing.get('signing_time', '')
                if last_time:
                    try:
                        hour, minute = map(int, last_time.split(':'))
                        finish_time = timedelta(
                            hours=hour,
                            minutes=minute + self.signing_duration
                        )
                        return_time = finish_time + timedelta(
                            minutes=drive_home['duration_minutes']
                        )
                        
                        total_minutes = int(return_time.total_seconds() / 60)
                        return_hour = total_minutes // 60
                        return_min = total_minutes % 60
                        period = 'AM' if return_hour < 12 else 'PM'
                        display_hour = return_hour if return_hour <= 12 else return_hour - 12
                        if display_hour == 0:
                            display_hour = 12
                        
                        result['last_return'] = f"{display_hour}:{return_min:02d} {period}"
                    except ValueError:
                        pass
        
        return result
