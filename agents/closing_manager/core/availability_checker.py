"""
Module: availability_checker.py
Purpose: Check availability for signing offers based on existing schedule
Created: 2025-12-14
Modified: 2025-12-14
Dependencies: logging, datetime, typing, core.database, core.conflict_detector

Usage:
    from core.availability_checker import AvailabilityChecker
    
    checker = AvailabilityChecker(db, config)
    result = checker.check_availability(
        signing_date="2025-12-15",
        signing_time="14:00",  # or None for TBD
        location="Aiken, SC 29803"
    )
    
    print(result['available'])  # True/False
    print(result['summary'])    # Human-readable summary

Notes:
    - Integrates with existing conflict detector
    - Handles TBD times by showing gaps and distances
    - Uses rough distance estimates for city-level locations
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from core.database import ClosingDatabase

logger = logging.getLogger(__name__)


# Approximate drive times from Columbia (29201) to various locations
# These are rough estimates in minutes
DRIVE_TIME_ESTIMATES = {
    # Columbia area
    '29201': 10, '29202': 10, '29203': 15, '29204': 15, '29205': 15,
    '29206': 15, '29207': 20, '29208': 10, '29209': 15, '29210': 15,
    '29211': 10, '29212': 20, '29223': 20, '29225': 15, '29226': 15,
    '29227': 20, '29228': 25, '29229': 25, '29230': 15,
    
    # Lexington County
    '29033': 25,  # Cayce
    '29053': 30,  # Gaston
    '29054': 35,  # Gilbert
    '29063': 25,  # Irmo
    '29070': 30,  # Leesville
    '29071': 20,  # Lexington
    '29072': 25,  # Lexington
    '29073': 30,  # Lexington
    '29169': 20,  # West Columbia
    '29170': 20,  # West Columbia
    '29171': 20,  # West Columbia
    '29172': 25,  # West Columbia
    
    # Richland County (outside Columbia)
    '29016': 30,  # Blythewood
    '29036': 35,  # Chapin
    '29044': 25,  # Eastover
    '29045': 30,  # Elgin
    '29061': 20,  # Hopkins
    '29078': 35,  # Lugoff
    
    # Aiken County
    '29801': 55,  # Aiken
    '29802': 55,  # Aiken
    '29803': 55,  # Aiken
    '29804': 55,  # Aiken
    '29805': 55,  # Aiken
    '29841': 70,  # North Augusta
    '29842': 70,  # Beech Island
    '29851': 65,  # Warrenville
    '29860': 60,  # North Augusta
    
    # Newberry County
    '29108': 45,  # Newberry
    '29127': 50,  # Prosperity
    '29129': 55,  # Silverstreet
    
    # Fairfield County
    '29065': 50,  # Jenkinsville
    '29180': 40,  # Winnsboro
    
    # Kershaw County
    '29020': 45,  # Camden
    '29058': 55,  # Heath Springs
    
    # Orangeburg County
    '29115': 50,  # Orangeburg
    '29117': 50,  # Orangeburg
    '29118': 50,  # Orangeburg
    
    # Sumter County
    '29150': 55,  # Sumter
    '29153': 55,  # Sumter
    '29154': 55,  # Sumter
}

# Default for unknown zips (assume moderate distance)
DEFAULT_DRIVE_TIME = 45


class AvailabilityChecker:
    """
    Check availability for signing offers against existing schedule.
    
    Provides detailed analysis including:
    - Direct conflict detection
    - Distance calculations
    - Gap analysis for TBD times
    - Suggested time slots
    
    Attributes:
        db: ClosingDatabase instance
        config: Application configuration
        signing_duration: Minutes per signing
        buffer_minutes: Buffer between appointments
        home_base: Home address for calculations
    
    Methods:
        check_availability: Full availability check
        get_drive_time_estimate: Get rough drive time between locations
        analyze_day_schedule: Analyze a day's schedule with gaps
    """
    
    def __init__(self, db: 'ClosingDatabase', config: Dict[str, Any]):
        """
        Initialize availability checker.
        
        Args:
            db: ClosingDatabase instance
            config: Configuration dictionary
        """
        self.db = db
        self.config = config
        
        route_config = config.get('route_planning', {})
        self.signing_duration = route_config.get('signing_duration_minutes', 45)
        self.buffer_minutes = route_config.get('buffer_minutes', 15)
        self.home_base = route_config.get('home_base', '')
        self.home_zip = self._extract_zip(self.home_base)
        
        logger.info(f"AvailabilityChecker initialized (home zip: {self.home_zip})")
    
    def _extract_zip(self, address: str) -> Optional[str]:
        """Extract ZIP code from an address string."""
        if not address:
            return None
        
        import re
        match = re.search(r'(\d{5})(?:-\d{4})?', address)
        return match.group(1) if match else None
    
    def get_drive_time_estimate(
        self,
        from_location: str,
        to_location: str
    ) -> Dict[str, Any]:
        """
        Get rough drive time estimate between two locations.
        
        Uses ZIP code lookup table for fast estimates.
        
        Args:
            from_location: Starting location (address or ZIP)
            to_location: Destination location (address or ZIP)
        
        Returns:
            Dictionary with:
                - minutes: Estimated drive time
                - source: 'estimate' (always for this method)
                - from_zip: Source ZIP code
                - to_zip: Destination ZIP code
        """
        from_zip = self._extract_zip(from_location)
        to_zip = self._extract_zip(to_location)
        
        result = {
            'minutes': DEFAULT_DRIVE_TIME,
            'source': 'estimate',
            'from_zip': from_zip,
            'to_zip': to_zip
        }
        
        if not from_zip or not to_zip:
            return result
        
        # Same ZIP = short drive
        if from_zip == to_zip:
            result['minutes'] = 10
            return result
        
        # Get estimates from home base
        from_home = DRIVE_TIME_ESTIMATES.get(from_zip, DEFAULT_DRIVE_TIME)
        to_home = DRIVE_TIME_ESTIMATES.get(to_zip, DEFAULT_DRIVE_TIME)
        
        # Rough estimate: difference in distances from home
        # This is a simplification but works for the midlands area
        if from_zip == self.home_zip:
            result['minutes'] = to_home
        elif to_zip == self.home_zip:
            result['minutes'] = from_home
        else:
            # Estimate based on relative positions
            # If both are same direction from home, shorter
            # If opposite directions, add them
            result['minutes'] = max(15, abs(to_home - from_home) + 15)
        
        return result
    
    def check_availability(
        self,
        signing_date: str,
        signing_time: Optional[str],
        location: str,
        zip_code: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Check if a signing offer can be accepted.
        
        Args:
            signing_date: Date in YYYY-MM-DD format
            signing_time: Time in HH:MM format (24hr) or None if TBD
            location: Location string (City, ST ZIP)
            zip_code: Optional explicit ZIP code
        
        Returns:
            Dictionary with:
                - available: bool - Overall availability
                - status: 'AVAILABLE' | 'CONFLICT' | 'TIGHT' | 'OPEN_DAY'
                - summary: str - Human-readable summary
                - existing_appointments: List of appointments that day
                - conflicts: List of specific conflicts
                - suggested_times: List of suggested time slots (for TBD)
                - drive_from_home: Minutes from home base
                - analysis: Detailed analysis text
        """
        result = {
            'available': True,
            'status': 'AVAILABLE',
            'summary': '',
            'existing_appointments': [],
            'conflicts': [],
            'suggested_times': [],
            'drive_from_home': None,
            'analysis': ''
        }
        
        # Extract ZIP from location if not provided
        if not zip_code:
            zip_code = self._extract_zip(location)
        
        # Calculate drive time from home
        if self.home_base and zip_code:
            drive_info = self.get_drive_time_estimate(self.home_base, location)
            result['drive_from_home'] = drive_info['minutes']
        
        # Get existing appointments for this date
        existing = self._get_appointments_for_date(signing_date)
        result['existing_appointments'] = existing
        
        # If no existing appointments
        if not existing:
            result['status'] = 'OPEN_DAY'
            result['summary'] = (
                f"✅ Day is open! No existing appointments on {signing_date}.\n"
                f"Drive from home: ~{result['drive_from_home']} min"
            )
            result['analysis'] = self._build_open_day_analysis(
                signing_date, location, result['drive_from_home']
            )
            return result
        
        # If time is TBD, analyze gaps
        if not signing_time:
            return self._analyze_tbd_availability(
                result, signing_date, location, zip_code, existing
            )
        
        # If specific time given, check for conflicts
        return self._analyze_specific_time(
            result, signing_date, signing_time, location, zip_code, existing
        )
    
    def _get_appointments_for_date(self, date: str) -> List[Dict[str, Any]]:
        """Get all non-resolved appointments for a specific date."""
        query = """
        SELECT * FROM closings 
        WHERE closing_date = ? AND status != 'Resolved'
        ORDER BY signing_time ASC
        """
        
        try:
            cursor = self.db.connection.execute(query, (date,))
            results = [dict(row) for row in cursor.fetchall()]
            
            # Sort by signing time, putting None/empty at end
            results.sort(key=lambda x: x.get('signing_time') or 'ZZ:ZZ')
            
            return results
            
        except Exception as e:
            logger.error(f"Failed to get appointments for {date}: {e}")
            return []
    
    def _analyze_tbd_availability(
        self,
        result: Dict[str, Any],
        signing_date: str,
        location: str,
        zip_code: str,
        existing: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze availability when time is TBD."""
        result['status'] = 'OPEN_DAY'  # Will update if issues found
        
        analysis_lines = []
        analysis_lines.append(f"📅 SCHEDULE FOR {signing_date}")
        analysis_lines.append("=" * 50)
        analysis_lines.append("")
        
        # Build appointment list with distances to new location
        appointments_with_info = []
        
        for appt in existing:
            appt_time = appt.get('signing_time', '')
            appt_address = appt.get('property_address', '')
            appt_zip = self._extract_zip(appt_address)
            
            # Calculate distance to new offer location
            if appt_zip and zip_code:
                drive_to_offer = self.get_drive_time_estimate(appt_address, location)
                distance_to_offer = drive_to_offer['minutes']
            else:
                distance_to_offer = DEFAULT_DRIVE_TIME
            
            appointments_with_info.append({
                **appt,
                'distance_to_offer': distance_to_offer
            })
            
            # Format time for display
            if appt_time:
                time_display = self._format_time_12hr(appt_time)
            else:
                time_display = "Time TBD"
            
            analysis_lines.append(
                f"📍 {time_display} - {appt['file_number']} ({appt['client_name']})"
            )
            analysis_lines.append(f"   📍 {appt.get('property_address', 'No address')}")
            analysis_lines.append(f"   🚗 ~{distance_to_offer} min to {location}")
            analysis_lines.append("")
        
        result['existing_appointments'] = appointments_with_info
        
        # Find gaps and suggested times
        suggested_times = self._find_available_gaps(
            existing, location, zip_code, signing_date
        )
        result['suggested_times'] = suggested_times
        
        analysis_lines.append("=" * 50)
        analysis_lines.append("")
        analysis_lines.append(f"🆕 NEW OFFER: {location}")
        analysis_lines.append(f"   🚗 ~{result['drive_from_home']} min from home")
        analysis_lines.append("")
        
        if suggested_times:
            analysis_lines.append("✅ AVAILABLE TIME SLOTS:")
            for slot in suggested_times:
                analysis_lines.append(f"   • {slot['time_display']} - {slot['note']}")
            result['available'] = True
            result['summary'] = f"✅ Can fit this job! {len(suggested_times)} time slot(s) available."
        else:
            analysis_lines.append("⚠️ No clear time slots available - schedule is tight")
            result['available'] = False
            result['status'] = 'TIGHT'
            result['summary'] = "⚠️ Schedule is tight - may be difficult to fit this job."
        
        result['analysis'] = "\n".join(analysis_lines)
        return result
    
    def _analyze_specific_time(
        self,
        result: Dict[str, Any],
        signing_date: str,
        signing_time: str,
        location: str,
        zip_code: str,
        existing: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Analyze availability for a specific time."""
        time_display = self._format_time_12hr(signing_time)
        
        analysis_lines = []
        analysis_lines.append(f"📅 AVAILABILITY CHECK: {signing_date} @ {time_display}")
        analysis_lines.append(f"📍 Location: {location}")
        analysis_lines.append("=" * 50)
        analysis_lines.append("")
        
        # Parse the proposed time
        try:
            hour, minute = map(int, signing_time.split(':'))
            proposed_start = timedelta(hours=hour, minutes=minute)
            proposed_end = proposed_start + timedelta(minutes=self.signing_duration)
        except ValueError:
            result['available'] = False
            result['status'] = 'CONFLICT'
            result['summary'] = f"Invalid time format: {signing_time}"
            return result
        
        # Check each existing appointment
        conflicts = []
        
        for appt in existing:
            appt_time = appt.get('signing_time', '')
            appt_address = appt.get('property_address', '')
            
            if not appt_time:
                continue
            
            try:
                appt_hour, appt_minute = map(int, appt_time.split(':'))
                appt_start = timedelta(hours=appt_hour, minutes=appt_minute)
                appt_end = appt_start + timedelta(minutes=self.signing_duration)
            except ValueError:
                continue
            
            # Calculate drive time
            drive_info = self.get_drive_time_estimate(appt_address, location)
            drive_minutes = drive_info['minutes']
            
            # Check for overlap
            conflict = self._check_time_conflict(
                proposed_start, proposed_end,
                appt_start, appt_end,
                drive_minutes, appt, location
            )
            
            if conflict:
                conflicts.append(conflict)
            
            # Add to analysis
            appt_time_display = self._format_time_12hr(appt_time)
            status_icon = "⛔" if conflict else "✅"
            
            analysis_lines.append(
                f"{status_icon} {appt_time_display} - {appt['file_number']} ({appt['client_name']})"
            )
            analysis_lines.append(f"   📍 {appt_address}")
            analysis_lines.append(f"   🚗 ~{drive_minutes} min to new location")
            
            if conflict:
                analysis_lines.append(f"   ⚠️ {conflict['reason']}")
            
            analysis_lines.append("")
        
        result['conflicts'] = conflicts
        
        analysis_lines.append("=" * 50)
        
        if conflicts:
            # Find most severe conflict
            has_error = any(c['severity'] == 'error' for c in conflicts)
            
            if has_error:
                result['available'] = False
                result['status'] = 'CONFLICT'
                result['summary'] = f"⛔ CONFLICT: {conflicts[0]['reason']}"
            else:
                result['available'] = True
                result['status'] = 'TIGHT'
                result['summary'] = f"⏱️ TIGHT SCHEDULE: {conflicts[0]['reason']}"
        else:
            result['available'] = True
            result['status'] = 'AVAILABLE'
            result['summary'] = f"✅ AVAILABLE: {time_display} works with your schedule!"
        
        analysis_lines.append("")
        analysis_lines.append(result['summary'])
        
        result['analysis'] = "\n".join(analysis_lines)
        return result
    
    def _check_time_conflict(
        self,
        new_start: timedelta,
        new_end: timedelta,
        appt_start: timedelta,
        appt_end: timedelta,
        drive_minutes: int,
        appt: Dict[str, Any],
        new_location: str
    ) -> Optional[Dict[str, Any]]:
        """Check for conflict between two time slots."""
        buffer = timedelta(minutes=self.buffer_minutes)
        drive_time = timedelta(minutes=drive_minutes)
        
        # Direct overlap
        if new_start < appt_end and new_end > appt_start:
            return {
                'type': 'overlap',
                'severity': 'error',
                'reason': f"Time overlaps with {appt['file_number']}",
                'appointment': appt
            }
        
        # Check if new is AFTER existing - can we get there?
        if new_start >= appt_end:
            ready_to_leave = appt_start + timedelta(minutes=self.signing_duration) + buffer
            arrival = ready_to_leave + drive_time
            
            if arrival > new_start:
                late_by = int((arrival - new_start).total_seconds() / 60)
                return {
                    'type': 'late',
                    'severity': 'error',
                    'reason': f"Would arrive {late_by} min late (need drive time from {appt['file_number']})",
                    'appointment': appt,
                    'late_by_minutes': late_by
                }
            else:
                gap = int((new_start - arrival).total_seconds() / 60)
                if gap < 10:
                    return {
                        'type': 'tight',
                        'severity': 'warning',
                        'reason': f"Only {gap} min buffer after {appt['file_number']}",
                        'appointment': appt,
                        'gap_minutes': gap
                    }
        
        # Check if new is BEFORE existing - can we make the existing?
        if new_start < appt_start:
            ready_to_leave = new_start + timedelta(minutes=self.signing_duration) + buffer
            arrival = ready_to_leave + drive_time
            
            if arrival > appt_start:
                late_by = int((arrival - appt_start).total_seconds() / 60)
                return {
                    'type': 'late',
                    'severity': 'error',
                    'reason': f"Would be {late_by} min late to {appt['file_number']}",
                    'appointment': appt,
                    'late_by_minutes': late_by
                }
            else:
                gap = int((appt_start - arrival).total_seconds() / 60)
                if gap < 10:
                    return {
                        'type': 'tight',
                        'severity': 'warning',
                        'reason': f"Only {gap} min buffer before {appt['file_number']}",
                        'appointment': appt,
                        'gap_minutes': gap
                    }
        
        return None
    
    def _find_available_gaps(
        self,
        existing: List[Dict[str, Any]],
        location: str,
        zip_code: str,
        date: str
    ) -> List[Dict[str, Any]]:
        """Find available time gaps in the schedule."""
        suggested = []
        
        # Define working hours
        work_start = timedelta(hours=8)   # 8 AM
        work_end = timedelta(hours=18)    # 6 PM
        
        # Get appointments with times, sorted
        timed_appts = [a for a in existing if a.get('signing_time')]
        timed_appts.sort(key=lambda x: x['signing_time'])
        
        if not timed_appts:
            # No timed appointments - whole day is open
            suggested.append({
                'time': '09:00',
                'time_display': '9:00 AM',
                'note': 'Morning slot - day is open'
            })
            suggested.append({
                'time': '14:00',
                'time_display': '2:00 PM',
                'note': 'Afternoon slot - day is open'
            })
            return suggested
        
        buffer = timedelta(minutes=self.buffer_minutes)
        signing = timedelta(minutes=self.signing_duration)
        
        # Check before first appointment
        first_appt = timed_appts[0]
        first_time = first_appt['signing_time']
        first_hour, first_min = map(int, first_time.split(':'))
        first_start = timedelta(hours=first_hour, minutes=first_min)
        
        # Drive time from new location to first appointment
        first_drive = self.get_drive_time_estimate(location, first_appt.get('property_address', ''))
        first_drive_td = timedelta(minutes=first_drive['minutes'])
        
        # Can we fit a signing before first appointment?
        # Need: signing + buffer + drive to first
        needed_before = signing + buffer + first_drive_td
        available_before = first_start - work_start
        
        if available_before >= needed_before:
            # Calculate latest possible start time
            latest_start = first_start - needed_before
            suggest_time = max(work_start, latest_start - timedelta(minutes=30))
            
            hours = int(suggest_time.total_seconds() // 3600)
            mins = int((suggest_time.total_seconds() % 3600) // 60)
            
            suggested.append({
                'time': f'{hours:02d}:{mins:02d}',
                'time_display': self._format_time_12hr(f'{hours:02d}:{mins:02d}'),
                'note': f'Before {self._format_time_12hr(first_time)} appointment'
            })
        
        # Check gaps between appointments
        for i in range(len(timed_appts) - 1):
            curr_appt = timed_appts[i]
            next_appt = timed_appts[i + 1]
            
            curr_time = curr_appt['signing_time']
            next_time = next_appt['signing_time']
            
            curr_hour, curr_min = map(int, curr_time.split(':'))
            next_hour, next_min = map(int, next_time.split(':'))
            
            curr_end = timedelta(hours=curr_hour, minutes=curr_min) + signing
            next_start = timedelta(hours=next_hour, minutes=next_min)
            
            # Drive from current to new location
            drive_from_curr = self.get_drive_time_estimate(
                curr_appt.get('property_address', ''), location
            )
            # Drive from new location to next
            drive_to_next = self.get_drive_time_estimate(
                location, next_appt.get('property_address', '')
            )
            
            # Time needed: buffer + drive from curr + signing + buffer + drive to next
            needed = (
                buffer + 
                timedelta(minutes=drive_from_curr['minutes']) + 
                signing + 
                buffer + 
                timedelta(minutes=drive_to_next['minutes'])
            )
            
            gap = next_start - curr_end
            
            if gap >= needed:
                # Calculate optimal start time
                optimal_start = curr_end + buffer + timedelta(minutes=drive_from_curr['minutes'])
                
                hours = int(optimal_start.total_seconds() // 3600)
                mins = int((optimal_start.total_seconds() % 3600) // 60)
                
                # Round to nearest 15 min
                mins = ((mins + 7) // 15) * 15
                if mins == 60:
                    hours += 1
                    mins = 0
                
                suggested.append({
                    'time': f'{hours:02d}:{mins:02d}',
                    'time_display': self._format_time_12hr(f'{hours:02d}:{mins:02d}'),
                    'note': f'Gap between {self._format_time_12hr(curr_time)} and {self._format_time_12hr(next_time)}'
                })
        
        # Check after last appointment
        last_appt = timed_appts[-1]
        last_time = last_appt['signing_time']
        last_hour, last_min = map(int, last_time.split(':'))
        last_end = timedelta(hours=last_hour, minutes=last_min) + signing
        
        # Drive time from last appointment to new location
        last_drive = self.get_drive_time_estimate(last_appt.get('property_address', ''), location)
        last_drive_td = timedelta(minutes=last_drive['minutes'])
        
        # Time needed after last: buffer + drive + signing
        needed_after = buffer + last_drive_td + signing
        available_after = work_end - last_end
        
        if available_after >= needed_after:
            optimal_start = last_end + buffer + last_drive_td
            
            hours = int(optimal_start.total_seconds() // 3600)
            mins = int((optimal_start.total_seconds() % 3600) // 60)
            
            # Round to nearest 15 min
            mins = ((mins + 7) // 15) * 15
            if mins == 60:
                hours += 1
                mins = 0
            
            if hours < 18:  # Before 6 PM
                suggested.append({
                    'time': f'{hours:02d}:{mins:02d}',
                    'time_display': self._format_time_12hr(f'{hours:02d}:{mins:02d}'),
                    'note': f'After {self._format_time_12hr(last_time)} appointment'
                })
        
        return suggested
    
    def _format_time_12hr(self, time_24hr: str) -> str:
        """Convert 24-hour time to 12-hour format."""
        try:
            hour, minute = map(int, time_24hr.split(':'))
            period = 'AM' if hour < 12 else 'PM'
            display_hour = hour if hour <= 12 else hour - 12
            if display_hour == 0:
                display_hour = 12
            return f"{display_hour}:{minute:02d} {period}"
        except:
            return time_24hr
    
    def _build_open_day_analysis(
        self,
        date: str,
        location: str,
        drive_from_home: int
    ) -> str:
        """Build analysis text for an open day."""
        lines = []
        lines.append(f"📅 AVAILABILITY CHECK: {date}")
        lines.append(f"📍 Location: {location}")
        lines.append("=" * 50)
        lines.append("")
        lines.append("✅ No existing appointments this day!")
        lines.append("")
        lines.append(f"🏠 Drive from home: ~{drive_from_home} min")
        lines.append(f"🏠 Drive back home: ~{drive_from_home} min")
        lines.append(f"📝 Total travel: ~{drive_from_home * 2} min round trip")
        lines.append("")
        lines.append("You're free to accept any time that works!")
        
        return "\n".join(lines)
