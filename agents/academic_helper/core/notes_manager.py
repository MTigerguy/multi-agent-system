"""
Module: notes_manager.py
Purpose: Manages master notes files for each course - append, read, organize sections
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: pathlib, datetime, re, logging, yaml

Usage:
    from core.notes_manager import NotesManager
    
    manager = NotesManager(notes_dir="data/notes")
    manager.append_note("DMSB 711", "Strategic Analysis", "Today we covered Porter's Five Forces...")
    sections = manager.get_sections("DMSB 711")
    content = manager.get_section_content("DMSB 711", "Strategic Analysis")

Notes:
    - Each course has one master markdown file
    - Notes are organized into sections (user-defined topics)
    - Each entry within a section has a date header
    - Supports creating, reading, and exporting sections
"""

import logging
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class NoteEntry:
    """
    Represents a single note entry within a section.
    
    Attributes:
        date: Date of the entry
        label: Optional label (Lecture, Reading, Claude, etc.)
        content: The actual note content
        line_start: Starting line number in the file
        line_end: Ending line number in the file
    """
    date: datetime
    label: str
    content: str
    line_start: int = 0
    line_end: int = 0


@dataclass
class NoteSection:
    """
    Represents a section within a master notes file.
    
    Attributes:
        name: Section name/title
        entries: List of note entries in this section
        line_start: Starting line number in the file
        line_end: Ending line number in the file
    """
    name: str
    entries: List[NoteEntry] = field(default_factory=list)
    line_start: int = 0
    line_end: int = 0


@dataclass
class MasterNotes:
    """
    Represents a complete master notes file for a course.
    
    Attributes:
        course_code: Course identifier (e.g., "DMSB 711")
        course_name: Full course name
        file_path: Path to the markdown file
        sections: List of sections in the notes
        raw_content: Full raw content of the file
    """
    course_code: str
    course_name: str
    file_path: Path
    sections: List[NoteSection] = field(default_factory=list)
    raw_content: str = ""


class NotesManager:
    """
    Manages master notes files for academic courses.
    
    Handles creation, reading, appending, and exporting of course notes
    organized into sections with timestamped entries.
    
    Attributes:
        notes_dir: Directory where master notes files are stored
        courses: Dictionary mapping course codes to course info
    """
    
    # Regex patterns for parsing markdown structure
    SECTION_PATTERN = re.compile(r'^## (.+)$', re.MULTILINE)
    ENTRY_PATTERN = re.compile(r'^### (\d{4}-\d{2}-\d{2})(?:\s*-\s*(.+))?$', re.MULTILINE)
    
    def __init__(self, notes_dir: str | Path, courses: Optional[Dict[str, Dict]] = None):
        """
        Initialize NotesManager.
        
        Args:
            notes_dir: Directory path for storing master notes files
            courses: Optional dict of course configurations
                     {course_code: {name: str, folder_name: str, ...}}
        
        Example:
            manager = NotesManager(
                notes_dir="data/notes",
                courses={
                    "DMSB 711": {"name": "Global Strategic Management", "folder_name": "DMSB 711-001..."}
                }
            )
        """
        self.notes_dir = Path(notes_dir)
        self.notes_dir.mkdir(parents=True, exist_ok=True)
        self.courses = courses or {}
        
        logger.info(f"NotesManager initialized with notes_dir: {self.notes_dir}")
    
    def _get_notes_filename(self, course_code: str) -> str:
        """
        Generate the filename for a course's master notes.
        
        Args:
            course_code: Course identifier (e.g., "DMSB 711")
        
        Returns:
            Sanitized filename string
        """
        # Sanitize course code for filename
        safe_name = re.sub(r'[^\w\s-]', '', course_code).strip()
        safe_name = re.sub(r'\s+', '_', safe_name)
        return f"{safe_name}_Master_Notes.md"
    
    def _get_notes_path(self, course_code: str) -> Path:
        """
        Get the full path to a course's master notes file.
        
        Args:
            course_code: Course identifier
        
        Returns:
            Path object to the notes file
        """
        return self.notes_dir / self._get_notes_filename(course_code)
    
    def _create_master_notes_file(self, course_code: str, course_name: str) -> Path:
        """
        Create a new master notes file for a course.
        
        Args:
            course_code: Course identifier
            course_name: Full course name
        
        Returns:
            Path to the created file
        """
        file_path = self._get_notes_path(course_code)
        
        if file_path.exists():
            logger.debug(f"Master notes file already exists: {file_path}")
            return file_path
        
        # Create initial file structure
        header = f"""# {course_code} - {course_name}
## Master Notes

*Created: {datetime.now().strftime('%Y-%m-%d')}*

---

"""
        
        file_path.write_text(header, encoding='utf-8')
        logger.info(f"Created master notes file: {file_path}")
        
        return file_path
    
    def ensure_course_notes_exist(self, course_code: str, course_name: Optional[str] = None) -> Path:
        """
        Ensure a master notes file exists for a course, creating if necessary.
        
        Args:
            course_code: Course identifier
            course_name: Optional course name (uses course_code if not provided)
        
        Returns:
            Path to the notes file
        """
        file_path = self._get_notes_path(course_code)
        
        if not file_path.exists():
            name = course_name or self.courses.get(course_code, {}).get('name', course_code)
            return self._create_master_notes_file(course_code, name)
        
        return file_path
    
    def parse_master_notes(self, course_code: str) -> MasterNotes:
        """
        Parse a master notes file into structured data.
        
        Args:
            course_code: Course identifier
        
        Returns:
            MasterNotes object with parsed sections and entries
        
        Raises:
            FileNotFoundError: If notes file doesn't exist
        """
        file_path = self._get_notes_path(course_code)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Master notes file not found: {file_path}")
        
        content = file_path.read_text(encoding='utf-8')
        lines = content.split('\n')
        
        # Extract course name from header
        course_name = course_code
        if lines and lines[0].startswith('# '):
            header_match = re.match(r'^# (.+?) - (.+)$', lines[0])
            if header_match:
                course_name = header_match.group(2)
        
        master_notes = MasterNotes(
            course_code=course_code,
            course_name=course_name,
            file_path=file_path,
            raw_content=content
        )
        
        # Parse sections
        current_section: Optional[NoteSection] = None
        current_entry: Optional[NoteEntry] = None
        entry_content_lines: List[str] = []
        
        for i, line in enumerate(lines):
            line_num = i + 1  # 1-indexed
            
            # Check for section header (## Section Name)
            section_match = re.match(r'^## (.+)$', line)
            if section_match and section_match.group(1) != "Master Notes":
                # Save previous entry if exists
                if current_entry and entry_content_lines:
                    current_entry.content = '\n'.join(entry_content_lines).strip()
                    current_entry.line_end = line_num - 1
                    entry_content_lines = []
                
                # Save previous section if exists
                if current_section:
                    current_section.line_end = line_num - 1
                    master_notes.sections.append(current_section)
                
                # Start new section
                current_section = NoteSection(
                    name=section_match.group(1),
                    line_start=line_num
                )
                current_entry = None
                continue
            
            # Check for entry header (### 2025-01-04 - Label)
            entry_match = re.match(r'^### (\d{4}-\d{2}-\d{2})(?:\s*-\s*(.+))?$', line)
            if entry_match and current_section:
                # Save previous entry if exists
                if current_entry and entry_content_lines:
                    current_entry.content = '\n'.join(entry_content_lines).strip()
                    current_entry.line_end = line_num - 1
                
                # Start new entry
                entry_date = datetime.strptime(entry_match.group(1), '%Y-%m-%d')
                entry_label = entry_match.group(2) or ""
                
                current_entry = NoteEntry(
                    date=entry_date,
                    label=entry_label,
                    content="",
                    line_start=line_num
                )
                current_section.entries.append(current_entry)
                entry_content_lines = []
                continue
            
            # Accumulate content for current entry
            if current_entry:
                entry_content_lines.append(line)
        
        # Save final entry and section
        if current_entry and entry_content_lines:
            current_entry.content = '\n'.join(entry_content_lines).strip()
            current_entry.line_end = len(lines)
        
        if current_section:
            current_section.line_end = len(lines)
            master_notes.sections.append(current_section)
        
        logger.debug(f"Parsed {len(master_notes.sections)} sections from {course_code}")
        
        return master_notes
    
    def get_sections(self, course_code: str) -> List[str]:
        """
        Get list of section names for a course.
        
        Args:
            course_code: Course identifier
        
        Returns:
            List of section names
        """
        try:
            master_notes = self.parse_master_notes(course_code)
            return [section.name for section in master_notes.sections]
        except FileNotFoundError:
            return []
    
    def get_section_content(self, course_code: str, section_name: str) -> Optional[str]:
        """
        Get the full content of a specific section.
        
        Args:
            course_code: Course identifier
            section_name: Name of the section
        
        Returns:
            Section content as string, or None if not found
        """
        try:
            master_notes = self.parse_master_notes(course_code)
            
            for section in master_notes.sections:
                if section.name.lower() == section_name.lower():
                    # Reconstruct section content
                    content_parts = [f"## {section.name}\n"]
                    
                    for entry in section.entries:
                        date_str = entry.date.strftime('%Y-%m-%d')
                        if entry.label:
                            content_parts.append(f"### {date_str} - {entry.label}\n")
                        else:
                            content_parts.append(f"### {date_str}\n")
                        content_parts.append(entry.content)
                        content_parts.append("\n")
                    
                    return '\n'.join(content_parts)
            
            return None
        
        except FileNotFoundError:
            return None
    
    def section_exists(self, course_code: str, section_name: str) -> bool:
        """
        Check if a section exists in a course's notes.
        
        Args:
            course_code: Course identifier
            section_name: Section name to check
        
        Returns:
            True if section exists, False otherwise
        """
        sections = self.get_sections(course_code)
        return any(s.lower() == section_name.lower() for s in sections)
    
    def add_section(self, course_code: str, section_name: str, course_name: Optional[str] = None) -> bool:
        """
        Add a new section to a course's master notes.
        
        Args:
            course_code: Course identifier
            section_name: Name for the new section
            course_name: Optional course name for file creation
        
        Returns:
            True if section was added, False if it already exists
        """
        file_path = self.ensure_course_notes_exist(course_code, course_name)
        
        if self.section_exists(course_code, section_name):
            logger.debug(f"Section '{section_name}' already exists in {course_code}")
            return False
        
        # Append new section
        section_header = f"\n---\n\n## {section_name}\n"
        
        with open(file_path, 'a', encoding='utf-8') as f:
            f.write(section_header)
        
        logger.info(f"Added section '{section_name}' to {course_code}")
        return True
    
    def append_note(
        self,
        course_code: str,
        section_name: str,
        content: str,
        label: Optional[str] = None,
        date: Optional[datetime] = None,
        course_name: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Append a note entry to a section in the master notes.
        
        Args:
            course_code: Course identifier
            section_name: Section to append to (created if doesn't exist)
            content: Note content to append
            label: Optional label (Lecture, Reading, Claude, etc.)
            date: Optional date (defaults to today)
            course_name: Optional course name for file creation
        
        Returns:
            Tuple of (success: bool, message: str)
        
        Example:
            success, msg = manager.append_note(
                "DMSB 711",
                "Strategic Analysis",
                "Porter's Five Forces:\n1. Threat of new entrants...",
                label="Lecture Notes"
            )
        """
        if not content or not content.strip():
            return False, "Cannot append empty content"
        
        file_path = self.ensure_course_notes_exist(course_code, course_name)
        entry_date = date or datetime.now()
        
        # Ensure section exists
        if not self.section_exists(course_code, section_name):
            self.add_section(course_code, section_name, course_name)
        
        # Build entry header
        date_str = entry_date.strftime('%Y-%m-%d')
        if label:
            entry_header = f"### {date_str} - {label}\n"
        else:
            entry_header = f"### {date_str}\n"
        
        # Read current content and find section
        current_content = file_path.read_text(encoding='utf-8')
        lines = current_content.split('\n')
        
        # Find the section and its end point
        section_pattern = re.compile(rf'^## {re.escape(section_name)}$', re.IGNORECASE)
        next_section_pattern = re.compile(r'^---$|^## .+$')
        
        section_start = None
        insert_position = None
        
        for i, line in enumerate(lines):
            if section_pattern.match(line):
                section_start = i
            elif section_start is not None and next_section_pattern.match(line):
                # Found end of section
                insert_position = i
                break
        
        if section_start is None:
            return False, f"Section '{section_name}' not found"
        
        # If no next section found, append at end
        if insert_position is None:
            insert_position = len(lines)
        
        # Build the new entry
        new_entry = f"\n{entry_header}{content.strip()}\n"
        
        # Insert the entry
        lines.insert(insert_position, new_entry)
        
        # Write back
        new_content = '\n'.join(lines)
        file_path.write_text(new_content, encoding='utf-8')
        
        logger.info(f"Appended note to {course_code}/{section_name}")
        
        return True, f"Note appended to {section_name}"
    
    def get_all_content(self, course_code: str) -> Optional[str]:
        """
        Get the complete content of a course's master notes.
        
        Args:
            course_code: Course identifier
        
        Returns:
            Full file content as string, or None if file doesn't exist
        """
        file_path = self._get_notes_path(course_code)
        
        if not file_path.exists():
            return None
        
        return file_path.read_text(encoding='utf-8')
    
    def get_entries_by_date_range(
        self,
        course_code: str,
        start_date: datetime,
        end_date: datetime
    ) -> List[Tuple[str, NoteEntry]]:
        """
        Get all entries within a date range across all sections.
        
        Args:
            course_code: Course identifier
            start_date: Start of date range (inclusive)
            end_date: End of date range (inclusive)
        
        Returns:
            List of (section_name, NoteEntry) tuples
        """
        results = []
        
        try:
            master_notes = self.parse_master_notes(course_code)
            
            for section in master_notes.sections:
                for entry in section.entries:
                    if start_date <= entry.date <= end_date:
                        results.append((section.name, entry))
            
            # Sort by date
            results.sort(key=lambda x: x[1].date)
            
        except FileNotFoundError:
            pass
        
        return results
    
    def search_notes(self, course_code: str, search_term: str) -> List[Tuple[str, NoteEntry]]:
        """
        Search for a term within a course's notes.
        
        Args:
            course_code: Course identifier
            search_term: Text to search for (case-insensitive)
        
        Returns:
            List of (section_name, NoteEntry) tuples containing the term
        """
        results = []
        search_lower = search_term.lower()
        
        try:
            master_notes = self.parse_master_notes(course_code)
            
            for section in master_notes.sections:
                for entry in section.entries:
                    if search_lower in entry.content.lower():
                        results.append((section.name, entry))
        
        except FileNotFoundError:
            pass
        
        return results
    
    def get_available_courses(self) -> List[Dict[str, Any]]:
        """
        Get list of courses that have master notes files.
        
        Returns:
            List of dicts with course info: {code, name, file_path, section_count}
        """
        courses = []
        
        for file_path in self.notes_dir.glob("*_Master_Notes.md"):
            try:
                content = file_path.read_text(encoding='utf-8')
                
                # Extract course info from header
                header_match = re.match(r'^# (.+?) - (.+)$', content.split('\n')[0])
                if header_match:
                    code = header_match.group(1)
                    name = header_match.group(2)
                else:
                    code = file_path.stem.replace('_Master_Notes', '').replace('_', ' ')
                    name = code
                
                # Count sections
                section_count = len(re.findall(r'^## (?!Master Notes).+$', content, re.MULTILINE))
                
                courses.append({
                    'code': code,
                    'name': name,
                    'file_path': file_path,
                    'section_count': section_count
                })
            
            except Exception as e:
                logger.warning(f"Error reading notes file {file_path}: {e}")
        
        return courses
    
    def delete_section(self, course_code: str, section_name: str) -> Tuple[bool, str]:
        """
        Delete a section from a course's master notes.
        
        Args:
            course_code: Course identifier
            section_name: Name of section to delete
        
        Returns:
            Tuple of (success: bool, message: str)
        """
        file_path = self._get_notes_path(course_code)
        
        if not file_path.exists():
            return False, f"Notes file not found for {course_code}"
        
        content = file_path.read_text(encoding='utf-8')
        lines = content.split('\n')
        
        # Find section boundaries
        section_pattern = re.compile(rf'^## {re.escape(section_name)}$', re.IGNORECASE)
        next_section_pattern = re.compile(r'^---$')
        
        section_start = None
        section_end = None
        
        for i, line in enumerate(lines):
            if section_pattern.match(line):
                section_start = i
                # Look backward for the --- separator
                if i > 0 and lines[i-1].strip() == '':
                    section_start = i - 1
                if section_start > 0 and lines[section_start-1].strip() == '---':
                    section_start -= 1
            elif section_start is not None and next_section_pattern.match(line):
                section_end = i
                break
        
        if section_start is None:
            return False, f"Section '{section_name}' not found"
        
        if section_end is None:
            section_end = len(lines)
        
        # Remove section
        del lines[section_start:section_end]
        
        # Write back
        new_content = '\n'.join(lines)
        file_path.write_text(new_content, encoding='utf-8')
        
        logger.info(f"Deleted section '{section_name}' from {course_code}")
        
        return True, f"Section '{section_name}' deleted"
    
    def rename_section(self, course_code: str, old_name: str, new_name: str) -> Tuple[bool, str]:
        """
        Rename a section in a course's master notes.
        
        Args:
            course_code: Course identifier
            old_name: Current section name
            new_name: New section name
        
        Returns:
            Tuple of (success: bool, message: str)
        """
        file_path = self._get_notes_path(course_code)
        
        if not file_path.exists():
            return False, f"Notes file not found for {course_code}"
        
        if self.section_exists(course_code, new_name):
            return False, f"Section '{new_name}' already exists"
        
        content = file_path.read_text(encoding='utf-8')
        
        # Replace section header
        pattern = re.compile(rf'^## {re.escape(old_name)}$', re.MULTILINE | re.IGNORECASE)
        new_content, count = pattern.subn(f'## {new_name}', content)
        
        if count == 0:
            return False, f"Section '{old_name}' not found"
        
        file_path.write_text(new_content, encoding='utf-8')
        
        logger.info(f"Renamed section '{old_name}' to '{new_name}' in {course_code}")
        
        return True, f"Section renamed to '{new_name}'"
