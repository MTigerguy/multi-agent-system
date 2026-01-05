"""
Module: route_calculator.py
Purpose: Calculate drive times between addresses using OpenRouteService API
Created: 2025-12-14
Modified: 2025-12-14
Dependencies: requests, math, logging

Usage:
    from core.route_calculator import RouteCalculator
    
    calc = RouteCalculator(api_key="your_key")
    result = calc.get_drive_time(
        "2110 Pickens St, Columbia, SC",
        "123 Main St, Lexington, SC"
    )
    print(f"Drive time: {result['duration_minutes']} min")

Notes:
    - Uses OpenRouteService for accurate drive times
    - Falls back to straight-line estimation if API unavailable
    - Caches geocoded addresses to minimize API calls
"""

import logging
import math
from typing import Dict, Any, Optional, Tuple
from functools import lru_cache

import requests

logger = logging.getLogger(__name__)


class RouteCalculator:
    """
    Calculates drive times between addresses.
    
    Uses OpenRouteService API for accurate routing, with fallback
    to straight-line distance estimation when API unavailable.
    
    Attributes:
        api_key: OpenRouteService API key
        has_api: Whether valid API key is configured
    
    Methods:
        get_drive_time: Calculate drive time between two addresses
        geocode_address: Convert address to coordinates
    """
    
    # API endpoints
    ORS_GEOCODE_URL = "https://api.openrouteservice.org/geocode/search"
    ORS_DIRECTIONS_URL = "https://api.openrouteservice.org/v2/directions/driving-car"
    
    # Fallback estimation constants
    EARTH_RADIUS_MILES = 3959
    ROAD_FACTOR = 1.4  # Roads are ~40% longer than straight line
    AVERAGE_SPEED_MPH = 35  # Conservative for SC Midlands mix of roads
    
    def __init__(self, api_key: str = ""):
        """
        Initialize route calculator.
        
        Args:
            api_key: OpenRouteService API key (empty = use fallback estimation)
        """
        self.api_key = api_key.strip()
        self.has_api = bool(self.api_key)
        
        if self.has_api:
            logger.info("RouteCalculator initialized with OpenRouteService API")
        else:
            logger.warning("RouteCalculator using fallback estimation (no API key)")
    
    def get_drive_time(
        self,
        origin: str,
        destination: str
    ) -> Dict[str, Any]:
        """
        Calculate drive time between two addresses.
        
        Args:
            origin: Starting address
            destination: Ending address
        
        Returns:
            Dictionary with:
                - success: bool
                - duration_minutes: int (estimated drive time)
                - distance_miles: float
                - source: 'api' or 'estimate'
                - error: str (if failed)
        
        Example:
            >>> result = calc.get_drive_time("Columbia, SC", "Lexington, SC")
            >>> print(f"{result['duration_minutes']} min, {result['distance_miles']:.1f} mi")
        """
        result = {
            'success': False,
            'duration_minutes': 0,
            'distance_miles': 0.0,
            'source': 'unknown',
            'error': None
        }
        
        # Try API first if available
        if self.has_api:
            api_result = self._get_drive_time_api(origin, destination)
            if api_result['success']:
                return api_result
            else:
                logger.warning(f"API failed, falling back to estimation: {api_result['error']}")
        
        # Fallback to estimation
        return self._get_drive_time_estimate(origin, destination)
    
    def _get_drive_time_api(
        self,
        origin: str,
        destination: str
    ) -> Dict[str, Any]:
        """
        Get drive time using OpenRouteService API.
        
        Args:
            origin: Starting address
            destination: Ending address
        
        Returns:
            Result dictionary
        """
        result = {
            'success': False,
            'duration_minutes': 0,
            'distance_miles': 0.0,
            'source': 'api',
            'error': None
        }
        
        try:
            # Geocode both addresses
            origin_coords = self._geocode_address_api(origin)
            if not origin_coords:
                result['error'] = f"Could not geocode origin: {origin}"
                return result
            
            dest_coords = self._geocode_address_api(destination)
            if not dest_coords:
                result['error'] = f"Could not geocode destination: {destination}"
                return result
            
            # Get directions
            headers = {
                'Authorization': self.api_key,
                'Content-Type': 'application/json'
            }
            
            body = {
                'coordinates': [
                    [origin_coords[1], origin_coords[0]],  # lon, lat
                    [dest_coords[1], dest_coords[0]]
                ]
            }
            
            response = requests.post(
                self.ORS_DIRECTIONS_URL,
                headers=headers,
                json=body,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                route = data['routes'][0]['summary']
                
                # Duration is in seconds, distance in meters
                result['duration_minutes'] = round(route['duration'] / 60)
                result['distance_miles'] = round(route['distance'] / 1609.34, 1)
                result['success'] = True
                
                logger.debug(
                    f"Route: {origin} → {destination}: "
                    f"{result['duration_minutes']} min, {result['distance_miles']} mi"
                )
            else:
                result['error'] = f"API error: {response.status_code}"
                logger.warning(f"ORS directions failed: {response.status_code} - {response.text}")
                
        except requests.exceptions.Timeout:
            result['error'] = "API timeout"
            logger.warning("ORS API timeout")
        except requests.exceptions.ConnectionError:
            result['error'] = "No internet connection"
            logger.warning("No internet connection for ORS API")
        except Exception as e:
            result['error'] = str(e)
            logger.error(f"ORS API error: {e}")
        
        return result
    
    @lru_cache(maxsize=100)
    def _geocode_address_api(self, address: str) -> Optional[Tuple[float, float]]:
        """
        Convert address to coordinates using OpenRouteService.
        
        Args:
            address: Street address
        
        Returns:
            Tuple of (latitude, longitude) or None if failed
        """
        try:
            # Add South Carolina focus for better results
            search_text = address
            if 'SC' in address.upper() or 'SOUTH CAROLINA' in address.upper():
                # Already has state, good
                pass
            else:
                # Add SC if not present
                search_text = f"{address}, SC"
            
            params = {
                'api_key': self.api_key,
                'text': search_text,
                'boundary.country': 'US',
                # Focus on South Carolina area (roughly centered on Columbia)
                'focus.point.lon': -81.0,
                'focus.point.lat': 34.0,
                'size': 1
            }
            
            response = requests.get(
                self.ORS_GEOCODE_URL,
                params=params,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data['features']:
                    coords = data['features'][0]['geometry']['coordinates']
                    # Log the found location for debugging
                    props = data['features'][0].get('properties', {})
                    label = props.get('label', 'Unknown')
                    logger.debug(f"Geocoded '{address}' -> {label}")
                    # Returns [lon, lat], we want (lat, lon)
                    return (coords[1], coords[0])
            
            logger.warning(f"Geocode failed for: {address}")
            return None
            
        except Exception as e:
            logger.error(f"Geocode error for {address}: {e}")
            return None
    
    def _get_drive_time_estimate(
        self,
        origin: str,
        destination: str
    ) -> Dict[str, Any]:
        """
        Estimate drive time using straight-line distance.
        
        This is a fallback when API is unavailable. Uses Nominatim
        for geocoding (free, no API key needed) and estimates based
        on average driving speed.
        
        Args:
            origin: Starting address
            destination: Ending address
        
        Returns:
            Result dictionary with 'source': 'estimate'
        """
        result = {
            'success': False,
            'duration_minutes': 0,
            'distance_miles': 0.0,
            'source': 'estimate',
            'error': None
        }
        
        try:
            # Use Nominatim (free geocoding)
            origin_coords = self._geocode_nominatim(origin)
            if not origin_coords:
                result['error'] = f"Could not locate: {origin}"
                return result
            
            dest_coords = self._geocode_nominatim(destination)
            if not dest_coords:
                result['error'] = f"Could not locate: {destination}"
                return result
            
            # Calculate straight-line distance
            straight_line_miles = self._haversine_distance(
                origin_coords[0], origin_coords[1],
                dest_coords[0], dest_coords[1]
            )
            
            # Estimate road distance and time
            road_miles = straight_line_miles * self.ROAD_FACTOR
            duration_minutes = (road_miles / self.AVERAGE_SPEED_MPH) * 60
            
            result['distance_miles'] = round(road_miles, 1)
            result['duration_minutes'] = round(duration_minutes)
            result['success'] = True
            
            logger.debug(
                f"Estimated: {origin} → {destination}: "
                f"~{result['duration_minutes']} min, ~{result['distance_miles']} mi"
            )
            
        except Exception as e:
            result['error'] = str(e)
            logger.error(f"Estimation error: {e}")
        
        return result
    
    @lru_cache(maxsize=100)
    def _geocode_nominatim(self, address: str) -> Optional[Tuple[float, float]]:
        """
        Geocode address using free Nominatim service.
        
        Args:
            address: Street address
        
        Returns:
            Tuple of (latitude, longitude) or None
        """
        try:
            params = {
                'q': address,
                'format': 'json',
                'limit': 1,
                'countrycodes': 'us'
            }
            
            headers = {
                'User-Agent': 'ClosingManager/1.0'
            }
            
            response = requests.get(
                'https://nominatim.openstreetmap.org/search',
                params=params,
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data:
                    return (float(data[0]['lat']), float(data[0]['lon']))
            
            return None
            
        except Exception as e:
            logger.error(f"Nominatim error for {address}: {e}")
            return None
    
    def _haversine_distance(
        self,
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        """
        Calculate straight-line distance between two coordinates.
        
        Uses Haversine formula for great-circle distance.
        
        Args:
            lat1, lon1: First point coordinates
            lat2, lon2: Second point coordinates
        
        Returns:
            Distance in miles
        """
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)
        
        a = (math.sin(delta_lat / 2) ** 2 +
             math.cos(lat1_rad) * math.cos(lat2_rad) *
             math.sin(delta_lon / 2) ** 2)
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return self.EARTH_RADIUS_MILES * c
    
    def clear_cache(self) -> None:
        """Clear geocoding caches."""
        self._geocode_address_api.cache_clear()
        self._geocode_nominatim.cache_clear()
        logger.debug("Geocoding cache cleared")
