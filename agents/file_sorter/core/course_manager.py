"""
Module: course_manager.py
Purpose: Manage course configurations, semesters, and keyword updates
Created: 2024-01-22
Modified: 2024-01-22
Dependencies: yaml, pathlib, logging

Usage:
    manager = CourseManager(config_path)
    courses = manager.get_active_courses()
    manager.add_course("Fall 2 2025", course_data)
    
Notes:
    - Handles loading and saving course configurations
    - Manages multiple semesters
    - Validates course data
"""

import logging
import yaml
from pathlib import Path
from typing import List, Dict, Any, Optional
from datetime import datetime
import os

logger = logging.getLogger(__name__)


class CourseManager:
    """
    Manage course configurations and semesters.
    
    Attributes:
        config_path: Path to configuration YAML file
        config: Loaded configuration dictionary
    """
    
    def __init__(self, config_path: Path):
        """
        Initialize course manager.
        
        Args:
            config_path: Path to config.yaml file
            
        Example:
            >>> manager = CourseManager(Path("data/config.yaml"))
        """
        self.config_path = Path(config_path)
        self.config = self._load_config()
        logger.info(f"CourseManager initialized with config: {config_path}")
    
    def _load_config(self) -> Dict[str, Any]:
        """
        Load configuration from YAML file.
        
        Returns:
            Configuration dictionary
        """
        if not self.config_path.exists():
            logger.error(f"Config file not found: {self.config_path}")
            return {}
        
        try:
            with open(self.config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            
            # Expand environment variables in paths
            config = self._expand_paths(config)
            
            logger.info(f"Config loaded successfully from {self.config_path}")
            return config
        
        except Exception as e:
            logger.error(f"Failed to load config: {e}")
            return {}
    
    def _expand_paths(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Expand environment variables in path configurations.
        
        Args:
            config: Configuration dictionary
            
        Returns:
            Config with expanded paths
        """
        path_keys = ['source_folder', 'academic_base', 'personal_base']
        
        for key in path_keys:
            if key in config and config[key]:
                config[key] = os.path.expandvars(config[key])
        
        return config
    
    def save_config(self) -> bool:
        """
        Save current configuration to file.
        
        Returns:
            True if save succeeded
            
        Example:
            >>> manager.add_course(...)
            >>> manager.save_config()
        """
        try:
            # Create backup of existing config
            if self.config_path.exists():
                backup_path = self.config_path.with_suffix('.yaml.bak')
                import shutil
                shutil.copy2(self.config_path, backup_path)
                logger.debug(f"Created config backup: {backup_path}")
            
            # Write new config
            with open(self.config_path, 'w', encoding='utf-8') as f:
                yaml.safe_dump(self.config, f, default_flow_style=False, sort_keys=False)
            
            logger.info("Configuration saved successfully")
            return True
        
        except Exception as e:
            logger.error(f"Failed to save config: {e}")
            return False
    
    def get_current_semester(self) -> Optional[str]:
        """
        Get currently active semester name.
        
        Returns:
            Semester name or None
        """
        return self.config.get('current_semester')
    
    def set_current_semester(self, semester_name: str) -> bool:
        """
        Set active semester.
        
        Args:
            semester_name: Name of semester to activate
            
        Returns:
            True if semester exists and was set
        """
        semesters = self.config.get('semesters', [])
        
        for semester in semesters:
            if semester.get('name') == semester_name:
                self.config['current_semester'] = semester_name
                logger.info(f"Set current semester to: {semester_name}")
                return True
        
        logger.error(f"Semester not found: {semester_name}")
        return False
    
    def get_active_courses(self) -> List[Dict[str, Any]]:
        """
        Get courses from current semester that are enabled.
        
        Returns:
            List of course dictionaries
            
        Example:
            >>> courses = manager.get_active_courses()
            >>> for course in courses:
            ...     print(course['folder_name'])
        """
        current_semester = self.get_current_semester()
        if not current_semester:
            logger.warning("No current semester set")
            return []
        
        semesters = self.config.get('semesters', [])
        
        for semester in semesters:
            if semester.get('name') == current_semester:
                courses = semester.get('courses', [])
                # Return only enabled courses
                return [c for c in courses if c.get('enabled', True)]
        
        return []
    
    def get_all_semesters(self) -> List[Dict[str, Any]]:
        """
        Get all configured semesters.
        
        Returns:
            List of semester dictionaries
        """
        return self.config.get('semesters', [])
    
    def add_semester(
        self,
        name: str,
        path: str,
        start_date: str = "",
        end_date: str = ""
    ) -> bool:
        """
        Add a new semester.
        
        Args:
            name: Semester name (e.g., "Spring 2025")
            path: Folder path within documents
            start_date: Start date (YYYY-MM-DD)
            end_date: End date (YYYY-MM-DD)
            
        Returns:
            True if added successfully
            
        Example:
            >>> manager.add_semester("Spring 2025", "Spring 2025")
        """
        semesters = self.config.get('semesters', [])
        
        # Check if semester already exists
        for semester in semesters:
            if semester.get('name') == name:
                logger.warning(f"Semester already exists: {name}")
                return False
        
        # Add new semester
        new_semester = {
            'name': name,
            'path': path,
            'start_date': start_date,
            'end_date': end_date,
            'courses': []
        }
        
        semesters.append(new_semester)
        self.config['semesters'] = semesters
        
        logger.info(f"Added semester: {name}")
        return True
    
    def add_course(
        self,
        semester_name: str,
        course_data: Dict[str, Any]
    ) -> bool:
        """
        Add a course to a semester.
        
        Args:
            semester_name: Name of semester
            course_data: Dictionary with course information
            
        Returns:
            True if added successfully
            
        Example:
            >>> course = {
            ...     'folder_name': 'DMSB 711 - Strategic Management',
            ...     'course_code': 'DMSB 711',
            ...     'keywords': ['dmsb', '711', 'strategic'],
            ...     'enabled': True
            ... }
            >>> manager.add_course("Fall 2 2025", course)
        """
        semesters = self.config.get('semesters', [])
        
        for semester in semesters:
            if semester.get('name') == semester_name:
                # Validate required fields
                required = ['folder_name', 'course_code', 'keywords']
                for field in required:
                    if field not in course_data:
                        logger.error(f"Missing required field: {field}")
                        return False
                
                # Add default values
                if 'enabled' not in course_data:
                    course_data['enabled'] = True
                if 'priority' not in course_data:
                    course_data['priority'] = 1
                if 'professor' not in course_data:
                    course_data['professor'] = ""
                if 'section' not in course_data:
                    course_data['section'] = ""
                
                # Add course
                courses = semester.get('courses', [])
                courses.append(course_data)
                semester['courses'] = courses
                
                logger.info(f"Added course: {course_data['folder_name']}")
                return True
        
        logger.error(f"Semester not found: {semester_name}")
        return False
    
    def update_course(
        self,
        semester_name: str,
        course_code: str,
        updated_data: Dict[str, Any]
    ) -> bool:
        """
        Update an existing course.
        
        Args:
            semester_name: Name of semester
            course_code: Course code to identify course
            updated_data: Dictionary with fields to update
            
        Returns:
            True if updated successfully
        """
        semesters = self.config.get('semesters', [])
        
        for semester in semesters:
            if semester.get('name') == semester_name:
                courses = semester.get('courses', [])
                
                for i, course in enumerate(courses):
                    if course.get('course_code') == course_code:
                        # Update fields
                        courses[i].update(updated_data)
                        logger.info(f"Updated course: {course_code}")
                        return True
                
                logger.error(f"Course not found: {course_code}")
                return False
        
        logger.error(f"Semester not found: {semester_name}")
        return False
    
    def remove_course(self, semester_name: str, course_code: str) -> bool:
        """
        Remove a course from a semester.
        
        Args:
            semester_name: Name of semester
            course_code: Course code to identify course
            
        Returns:
            True if removed successfully
        """
        semesters = self.config.get('semesters', [])
        
        for semester in semesters:
            if semester.get('name') == semester_name:
                courses = semester.get('courses', [])
                
                for i, course in enumerate(courses):
                    if course.get('course_code') == course_code:
                        courses.pop(i)
                        logger.info(f"Removed course: {course_code}")
                        return True
                
                logger.error(f"Course not found: {course_code}")
                return False
        
        logger.error(f"Semester not found: {semester_name}")
        return False
    
    def get_config(self) -> Dict[str, Any]:
        """
        Get entire configuration dictionary.
        
        Returns:
            Configuration dictionary
        """
        return self.config
    
    def get_setting(self, *keys: str, default: Any = None) -> Any:
        """
        Get a specific configuration setting.
        
        Args:
            *keys: Nested keys to traverse (e.g., 'classification', 'auto_sort_threshold')
            default: Default value if key not found
            
        Returns:
            Configuration value or default
            
        Example:
            >>> threshold = manager.get_setting('classification', 'auto_sort_threshold', default=80)
        """
        value = self.config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default
        
        return value
    
    def set_setting(self, value: Any, *keys: str) -> bool:
        """
        Set a specific configuration setting.
        
        Args:
            value: Value to set
            *keys: Nested keys to traverse
            
        Returns:
            True if set successfully
            
        Example:
            >>> manager.set_setting(85, 'classification', 'auto_sort_threshold')
        """
        if not keys:
            return False
        
        # Navigate to parent of target key
        target = self.config
        for key in keys[:-1]:
            if key not in target:
                target[key] = {}
            target = target[key]
        
        # Set value
        target[keys[-1]] = value
        logger.debug(f"Set config: {'.'.join(keys)} = {value}")
        return True


def test_course_manager():
    """Test function for course manager."""
    # Create test config
    test_config = Path("test_config.yaml")
    
    config_data = {
        'version': '1.0.0',
        'current_semester': 'Fall 2025',
        'semesters': [
            {
                'name': 'Fall 2025',
                'path': 'Fall 2025',
                'courses': [
                    {
                        'folder_name': 'TEST 101 - Test Course',
                        'course_code': 'TEST 101',
                        'keywords': ['test', '101'],
                        'enabled': True
                    }
                ]
            }
        ]
    }
    
    with open(test_config, 'w') as f:
        yaml.safe_dump(config_data, f)
    
    # Test manager
    manager = CourseManager(test_config)
    
    print(f"Current semester: {manager.get_current_semester()}")
    
    courses = manager.get_active_courses()
    print(f"Active courses: {len(courses)}")
    
    # Add course
    new_course = {
        'folder_name': 'TEST 102 - Another Test',
        'course_code': 'TEST 102',
        'keywords': ['test', '102']
    }
    
    manager.add_course('Fall 2025', new_course)
    manager.save_config()
    
    # Cleanup
    test_config.unlink()
    backup = test_config.with_suffix('.yaml.bak')
    if backup.exists():
        backup.unlink()
    
    print("Test complete")


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    test_course_manager()
