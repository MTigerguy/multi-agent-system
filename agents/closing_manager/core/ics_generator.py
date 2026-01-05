"""
Module: ics_generator.py
Purpose: Generate ICS calendar files for closing appointments
Created: 2025-12-13
Modified: 2025-12-13
Dependencies: datetime, pathlib, uuid

Usage:
    from core.ics_generator import ICSGenerator
    
    generator = ICSGenerator()
    ics_path = generator.create_closing_event(
        file_number="2025-001",
        client_name="Smith",
        property_address="123 Main St",
        closing_date="2025-01-15",
        output_path="closing.ics"
    )

Notes:
    - Creates ICS files compatible with Outlook, Google Calendar, Apple Calendar
    - Events are created as all-day events by default
    - Can optionally specify a specific time
"""

import logging
import subprocess
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional
from uuid import uuid4

logger = logging.getLogger(__name__)


class ICSGenerator:
    """
    Generates ICS (iCalendar) files for closing appointments.
    
    Creates calendar events that can be imported into Outlook,
    Google Calendar, Apple Calendar, and other calendar applications.
    
    Methods:
        create_closing_event: Generate an ICS file for a closing
        open_ics_file: Open the ICS file with default application
    """
    
    def __init__(self):
        """Initialize ICS generator."""
        pass
    
    def create_closing_event(
        self,
        file_number: str,
        client_name: str,
        property_address: str = "",
        closing_date: str = "",
        closing_time: Optional[str] = None,
        duration_hours: int = 2,
        output_path: Optional[str] = None,
        lender: str = "",
        loan_amount: str = "",
        notes: str = ""
    ) -> Optional[str]:
        """
        Create an ICS file for a closing appointment.
        
        Args:
            file_number: The closing file number
            client_name: Client/borrower name
            property_address: Property address (used as location)
            closing_date: Date in YYYY-MM-DD format
            closing_time: Optional time in HH:MM format (24-hour)
            duration_hours: Duration of appointment in hours
            output_path: Path for the ICS file (auto-generated if not provided)
            lender: Lender name for description
            loan_amount: Loan amount for description
            notes: Additional notes
        
        Returns:
            Path to the created ICS file, or None if failed
        """
        if not closing_date:
            logger.warning("No closing date provided for ICS generation")
            return None
        
        try:
            # Parse the date
            date_parts = closing_date.split('-')
            if len(date_parts) != 3:
                logger.error(f"Invalid date format: {closing_date}")
                return None
            
            year, month, day = int(date_parts[0]), int(date_parts[1]), int(date_parts[2])
            
            # Generate output path if not provided
            if not output_path:
                output_path = f"{file_number}_{client_name}_Closing.ics"
            
            # Build event details
            summary = f"Closing: {file_number} - {client_name}"
            location = property_address if property_address else ""
            
            # Build description
            desc_parts = [f"File Number: {file_number}", f"Client: {client_name}"]
            if property_address:
                desc_parts.append(f"Property: {property_address}")
            if lender:
                desc_parts.append(f"Lender: {lender}")
            if loan_amount:
                desc_parts.append(f"Loan Amount: {loan_amount}")
            if notes:
                desc_parts.append(f"Notes: {notes}")
            description = "\\n".join(desc_parts)
            
            # Generate unique ID
            uid = f"{uuid4()}@closingmanager"
            
            # Current timestamp for DTSTAMP
            now = datetime.utcnow()
            dtstamp = now.strftime("%Y%m%dT%H%M%SZ")
            
            if closing_time:
                # Timed event
                try:
                    time_parts = closing_time.split(':')
                    hour, minute = int(time_parts[0]), int(time_parts[1])
                    start_dt = datetime(year, month, day, hour, minute)
                    end_dt = start_dt + timedelta(hours=duration_hours)
                    
                    dtstart = start_dt.strftime("%Y%m%dT%H%M%S")
                    dtend = end_dt.strftime("%Y%m%dT%H%M%S")
                    
                    ics_content = self._build_timed_event(
                        uid, dtstamp, dtstart, dtend, summary, location, description
                    )
                except Exception as e:
                    logger.warning(f"Could not parse time, using all-day event: {e}")
                    ics_content = self._build_allday_event(
                        uid, dtstamp, year, month, day, summary, location, description
                    )
            else:
                # All-day event
                ics_content = self._build_allday_event(
                    uid, dtstamp, year, month, day, summary, location, description
                )
            
            # Write the file
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(ics_content)
            
            logger.info(f"Created ICS file: {output_path}")
            return output_path
            
        except Exception as e:
            logger.error(f"Failed to create ICS file: {e}")
            return None
    
    def _build_allday_event(
        self,
        uid: str,
        dtstamp: str,
        year: int,
        month: int,
        day: int,
        summary: str,
        location: str,
        description: str
    ) -> str:
        """Build ICS content for an all-day event."""
        dtstart = f"{year:04d}{month:02d}{day:02d}"
        dtend = f"{year:04d}{month:02d}{day + 1:02d}"  # All-day events end next day
        
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Closing Manager//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART;VALUE=DATE:{dtstart}",
            f"DTEND;VALUE=DATE:{dtend}",
            f"SUMMARY:{summary}",
        ]
        
        if location:
            lines.append(f"LOCATION:{location}")
        
        if description:
            lines.append(f"DESCRIPTION:{description}")
        
        # Add reminder (1 day before)
        lines.extend([
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            "DESCRIPTION:Closing tomorrow",
            "TRIGGER:-P1D",
            "END:VALARM",
            "END:VEVENT",
            "END:VCALENDAR"
        ])
        
        return "\r\n".join(lines)
    
    def _build_timed_event(
        self,
        uid: str,
        dtstamp: str,
        dtstart: str,
        dtend: str,
        summary: str,
        location: str,
        description: str
    ) -> str:
        """Build ICS content for a timed event."""
        lines = [
            "BEGIN:VCALENDAR",
            "VERSION:2.0",
            "PRODID:-//Closing Manager//EN",
            "CALSCALE:GREGORIAN",
            "METHOD:PUBLISH",
            "BEGIN:VEVENT",
            f"UID:{uid}",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART:{dtstart}",
            f"DTEND:{dtend}",
            f"SUMMARY:{summary}",
        ]
        
        if location:
            lines.append(f"LOCATION:{location}")
        
        if description:
            lines.append(f"DESCRIPTION:{description}")
        
        # Add reminder (1 hour before)
        lines.extend([
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            "DESCRIPTION:Closing in 1 hour",
            "TRIGGER:-PT1H",
            "END:VALARM",
            "END:VEVENT",
            "END:VCALENDAR"
        ])
        
        return "\r\n".join(lines)
    
    def open_ics_file(self, ics_path: str) -> bool:
        """
        Open an ICS file with the default application (usually Outlook).
        
        Args:
            ics_path: Path to the ICS file
        
        Returns:
            True if opened successfully
        """
        try:
            if os.name == 'nt':  # Windows
                os.startfile(ics_path)
            else:
                subprocess.run(['xdg-open', ics_path], check=True)
            
            logger.info(f"Opened ICS file: {ics_path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to open ICS file: {e}")
            return False
