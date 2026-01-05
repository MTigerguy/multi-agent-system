"""
Module: offer_parser.py
Purpose: Parse CloseWise signing offer emails to extract job details
Created: 2025-12-14
Modified: 2025-12-14
Dependencies: re, datetime, logging

Usage:
    from core.offer_parser import OfferParser
    
    parser = OfferParser()
    result = parser.parse_email(email_text)
    
    if result['success']:
        print(f"Date: {result['signing_date']}")
        print(f"Time: {result['signing_time']}")
        print(f"Location: {result['location']}")

Notes:
    - Designed for CloseWise email format
    - Handles "TBD" times gracefully
    - Extracts: date, time, location (city + zip), product type, fee, scanbacks
"""

import re
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class OfferParser:
    """
    Parser for CloseWise signing offer emails.
    
    Extracts structured data from the standardized email format
    used by CloseWise for signing job offers.
    
    Attributes:
        None
    
    Methods:
        parse_email: Parse email text and return extracted fields
        parse_subject: Parse email subject line for quick info
    """
    
    def __init__(self):
        """Initialize the offer parser."""
        logger.info("OfferParser initialized")
    
    def parse_email(self, email_text: str) -> Dict[str, Any]:
        """
        Parse CloseWise offer email text and extract job details.
        
        Args:
            email_text: Raw email text (can be pasted from email client)
        
        Returns:
            Dictionary with:
                - success: bool - Whether parsing succeeded
                - signing_date: str - Date in YYYY-MM-DD format
                - signing_time: str - Time in HH:MM format (24hr) or None if TBD
                - time_tbd: bool - True if time is TBD
                - location: str - City, State ZIP
                - city: str - Just the city name
                - state: str - State abbreviation
                - zip_code: str - ZIP code
                - product_type: str - e.g., "Mobile Refinance"
                - fee: float - Dollar amount
                - fee_display: str - Formatted fee (e.g., "$200")
                - scanbacks: bool - Whether scanbacks are required
                - source: str - "CloseWise" or "Unknown"
                - raw_text: str - Original email text
                - error: str - Error message if parsing failed
        
        Example:
            >>> parser = OfferParser()
            >>> result = parser.parse_email(email_text)
            >>> print(result['location'])
            "Aiken, SC 29803"
        """
        result = {
            'success': False,
            'signing_date': None,
            'signing_time': None,
            'time_tbd': False,
            'location': None,
            'city': None,
            'state': None,
            'zip_code': None,
            'product_type': None,
            'fee': None,
            'fee_display': None,
            'scanbacks': False,
            'source': 'Unknown',
            'raw_text': email_text,
            'error': None
        }
        
        if not email_text or not email_text.strip():
            result['error'] = "Empty email text"
            return result
        
        # Check if this is a CloseWise email
        if 'CloseWise' in email_text or 'closewise' in email_text.lower():
            result['source'] = 'CloseWise'
        
        try:
            # Extract Date & Time
            date_time = self._extract_date_time(email_text)
            if date_time:
                result['signing_date'] = date_time['date']
                result['signing_time'] = date_time['time']
                result['time_tbd'] = date_time['tbd']
            
            # Extract Location
            location = self._extract_location(email_text)
            if location:
                result['location'] = location['full']
                result['city'] = location['city']
                result['state'] = location['state']
                result['zip_code'] = location['zip']
            
            # Extract Product Type
            result['product_type'] = self._extract_product_type(email_text)
            
            # Extract Fee
            fee = self._extract_fee(email_text)
            if fee:
                result['fee'] = fee['amount']
                result['fee_display'] = fee['display']
            
            # Extract Scanbacks
            result['scanbacks'] = self._extract_scanbacks(email_text)
            
            # Determine success - need at least date and location
            if result['signing_date'] and result['location']:
                result['success'] = True
            else:
                missing = []
                if not result['signing_date']:
                    missing.append('date')
                if not result['location']:
                    missing.append('location')
                result['error'] = f"Could not extract: {', '.join(missing)}"
            
            logger.info(
                f"Parsed offer: {result['signing_date']} @ {result['signing_time'] or 'TBD'} "
                f"in {result['location']} - ${result['fee']}"
            )
            
        except Exception as e:
            logger.error(f"Error parsing email: {e}")
            result['error'] = str(e)
        
        return result
    
    def _extract_date_time(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Extract date and time from email text.
        
        Looks for patterns like:
            - "12/13/2025 at 03:00 PM"
            - "12/15/2025 at TBD"
            - "DATE & TIME\n12/13/2025 at 03:00 PM"
        """
        result = {'date': None, 'time': None, 'tbd': False}
        
        # Pattern for date with optional time
        # Matches: MM/DD/YYYY at HH:MM AM/PM or MM/DD/YYYY at TBD
        pattern = r'(\d{1,2}/\d{1,2}/\d{4})\s+at\s+(\d{1,2}:\d{2}\s*[AP]M|TBD)'
        
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            date_str = match.group(1)
            time_str = match.group(2).strip().upper()
            
            # Parse date
            try:
                date_obj = datetime.strptime(date_str, "%m/%d/%Y")
                result['date'] = date_obj.strftime("%Y-%m-%d")
            except ValueError:
                logger.warning(f"Could not parse date: {date_str}")
                return None
            
            # Parse time
            if time_str == 'TBD':
                result['time'] = None
                result['tbd'] = True
            else:
                try:
                    # Normalize time string
                    time_str = time_str.replace(' ', '')
                    time_obj = datetime.strptime(time_str, "%I:%M%p")
                    result['time'] = time_obj.strftime("%H:%M")
                except ValueError:
                    logger.warning(f"Could not parse time: {time_str}")
                    result['time'] = None
                    result['tbd'] = True
            
            return result
        
        return None
    
    def _extract_location(self, text: str) -> Optional[Dict[str, str]]:
        """
        Extract location from email text.
        
        Looks for patterns like:
            - "LOCATION\nAiken, SC 29803"
            - "Columbia, SC 29229"
        """
        result = {'full': None, 'city': None, 'state': None, 'zip': None}
        
        # Pattern for City, ST ZIPCODE
        # Handles multi-word cities
        pattern = r'LOCATION\s*\n?\s*([A-Za-z\s]+),\s*([A-Z]{2})\s+(\d{5}(?:-\d{4})?)'
        
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            city = match.group(1).strip()
            state = match.group(2).upper()
            zip_code = match.group(3)
            
            result['city'] = city
            result['state'] = state
            result['zip'] = zip_code
            result['full'] = f"{city}, {state} {zip_code}"
            
            return result
        
        # Fallback pattern without "LOCATION" label
        pattern2 = r'([A-Za-z\s]+),\s*SC\s+(\d{5})'
        match2 = re.search(pattern2, text)
        if match2:
            city = match2.group(1).strip()
            zip_code = match2.group(2)
            
            result['city'] = city
            result['state'] = 'SC'
            result['zip'] = zip_code
            result['full'] = f"{city}, SC {zip_code}"
            
            return result
        
        return None
    
    def _extract_product_type(self, text: str) -> Optional[str]:
        """
        Extract product type from email text.
        
        Looks for patterns like:
            - "PRODUCT TYPE\nMobile Refinance"
        """
        pattern = r'PRODUCT\s*TYPE\s*\n?\s*([^\n]+)'
        match = re.search(pattern, text, re.IGNORECASE)
        
        if match:
            return match.group(1).strip()
        
        return None
    
    def _extract_fee(self, text: str) -> Optional[Dict[str, Any]]:
        """
        Extract fee amount from email text.
        
        Looks for patterns like:
            - "FEE\n$200"
            - "$200"
        """
        result = {'amount': None, 'display': None}
        
        # Pattern for FEE section
        pattern = r'FEE\s*\n?\s*\$?([\d,]+(?:\.\d{2})?)'
        match = re.search(pattern, text, re.IGNORECASE)
        
        if match:
            amount_str = match.group(1).replace(',', '')
            try:
                amount = float(amount_str)
                result['amount'] = amount
                result['display'] = f"${amount:,.0f}" if amount == int(amount) else f"${amount:,.2f}"
                return result
            except ValueError:
                pass
        
        # Fallback - look for any dollar amount
        pattern2 = r'\$(\d+(?:,\d{3})*(?:\.\d{2})?)'
        matches = re.findall(pattern2, text)
        if matches:
            # Take the last match (usually the fee)
            amount_str = matches[-1].replace(',', '')
            try:
                amount = float(amount_str)
                result['amount'] = amount
                result['display'] = f"${amount:,.0f}" if amount == int(amount) else f"${amount:,.2f}"
                return result
            except ValueError:
                pass
        
        return None
    
    def _extract_scanbacks(self, text: str) -> bool:
        """
        Check if scanbacks are required.
        
        Looks for patterns like:
            - "SCANBACKS\nYes"
            - "Scanbacks: Yes"
        """
        pattern = r'SCANBACKS?\s*\n?\s*[-:]?\s*(Yes|No|Required)'
        match = re.search(pattern, text, re.IGNORECASE)
        
        if match:
            return match.group(1).lower() in ('yes', 'required')
        
        # Check for "Upload to CloseWise" which implies scanbacks
        if 'Upload to CloseWise' in text:
            return True
        
        return False
    
    def parse_subject(self, subject: str) -> Dict[str, Any]:
        """
        Parse email subject line for quick info extraction.
        
        Args:
            subject: Email subject line
        
        Returns:
            Dictionary with location and date if found
        
        Example:
            >>> parser.parse_subject("New Signing Offer ~ Aiken, SC 12/13/2025 at 03:00 PM")
        """
        result = {
            'success': False,
            'location': None,
            'date': None,
            'time': None
        }
        
        # Pattern: "~ City, SC MM/DD/YYYY at TIME"
        pattern = r'~\s*([A-Za-z\s]+),\s*SC\s+(\d{1,2}/\d{1,2}/\d{4})\s+at\s+(\d{1,2}:\d{2}\s*[AP]M|TBD)'
        match = re.search(pattern, subject, re.IGNORECASE)
        
        if match:
            result['location'] = match.group(1).strip()
            result['date'] = match.group(2)
            result['time'] = match.group(3)
            result['success'] = True
        
        return result
