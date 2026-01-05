"""
Module: study_guide_export.py
Purpose: Export portions of master notes for study guides and review materials
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: pathlib, datetime, docx (optional)

Usage:
    from core.study_guide_export import StudyGuideExporter
    
    exporter = StudyGuideExporter(output_dir="data/exports")
    path = exporter.export_sections("DMSB 711", ["Week 1", "Exam Prep"], "Midterm Review")

Notes:
    - Exports to Markdown or Word format
    - Supports exporting specific sections or date ranges
    - Can include all content or summaries only
"""

import logging
import re
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class ExportResult:
    """
    Result of an export operation.
    
    Attributes:
        success: Whether export succeeded
        file_path: Path to exported file
        format: File format (md or docx)
        section_count: Number of sections exported
        entry_count: Number of entries exported
        error: Error message if failed
    """
    success: bool
    file_path: Optional[Path]
    format: str
    section_count: int = 0
    entry_count: int = 0
    error: Optional[str] = None


class StudyGuideExporter:
    """
    Exports notes content for study guides and review materials.
    
    Supports exporting to Markdown or Word formats, with options
    for selecting specific sections, date ranges, or entire courses.
    
    Attributes:
        output_dir: Directory for exported files
        notes_manager: Reference to NotesManager for accessing content
    """
    
    def __init__(self, output_dir: str | Path, notes_manager=None):
        """
        Initialize StudyGuideExporter.
        
        Args:
            output_dir: Directory path for exported files
            notes_manager: Optional NotesManager instance
        
        Example:
            exporter = StudyGuideExporter(
                output_dir="data/exports",
                notes_manager=manager
            )
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.notes_manager = notes_manager
        
        # Check for docx support
        self._docx_available = False
        try:
            import docx
            self._docx_available = True
        except ImportError:
            logger.info("python-docx not installed - Word export unavailable")
    
    def _generate_filename(self, course_code: str, title: str, format: str) -> str:
        """
        Generate a filename for the export.
        
        Args:
            course_code: Course identifier
            title: Export title/description
            format: File format (md or docx)
        
        Returns:
            Sanitized filename string
        """
        # Create timestamp
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Sanitize title
        safe_title = re.sub(r'[^\w\s-]', '', title).strip()
        safe_title = re.sub(r'\s+', '_', safe_title)
        
        # Sanitize course code
        safe_course = re.sub(r'[^\w\s-]', '', course_code).strip()
        safe_course = re.sub(r'\s+', '_', safe_course)
        
        return f"{safe_course}_{safe_title}_{timestamp}.{format}"
    
    def _build_markdown_content(
        self,
        course_code: str,
        course_name: str,
        title: str,
        sections_content: List[Dict[str, Any]],
        include_header: bool = True
    ) -> str:
        """
        Build markdown content for export.
        
        Args:
            course_code: Course identifier
            course_name: Full course name
            title: Export title
            sections_content: List of section dicts with name and content
            include_header: Whether to include document header
        
        Returns:
            Formatted markdown string
        """
        parts = []
        
        if include_header:
            parts.append(f"# {title}")
            parts.append(f"**Course:** {course_code} - {course_name}")
            parts.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M')}")
            parts.append("")
            parts.append("---")
            parts.append("")
        
        for section in sections_content:
            parts.append(f"## {section['name']}")
            parts.append("")
            parts.append(section['content'])
            parts.append("")
            parts.append("---")
            parts.append("")
        
        return '\n'.join(parts)
    
    def export_to_markdown(
        self,
        course_code: str,
        course_name: str,
        title: str,
        sections_content: List[Dict[str, Any]]
    ) -> ExportResult:
        """
        Export content to a Markdown file.
        
        Args:
            course_code: Course identifier
            course_name: Full course name
            title: Export title/filename base
            sections_content: List of section dicts with name and content
        
        Returns:
            ExportResult with file path or error
        
        Example:
            result = exporter.export_to_markdown(
                "DMSB 711",
                "Global Strategic Management",
                "Midterm Review",
                [{"name": "Porter's Framework", "content": "..."}]
            )
        """
        try:
            filename = self._generate_filename(course_code, title, "md")
            file_path = self.output_dir / filename
            
            content = self._build_markdown_content(
                course_code,
                course_name,
                title,
                sections_content
            )
            
            file_path.write_text(content, encoding='utf-8')
            
            logger.info(f"Exported study guide to: {file_path}")
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="md",
                section_count=len(sections_content),
                entry_count=sum(
                    section['content'].count('### ') 
                    for section in sections_content
                )
            )
        
        except Exception as e:
            logger.error(f"Markdown export failed: {e}")
            return ExportResult(
                success=False,
                file_path=None,
                format="md",
                error=str(e)
            )
    
    def export_to_word(
        self,
        course_code: str,
        course_name: str,
        title: str,
        sections_content: List[Dict[str, Any]]
    ) -> ExportResult:
        """
        Export content to a Word document.
        
        Args:
            course_code: Course identifier
            course_name: Full course name
            title: Export title
            sections_content: List of section dicts with name and content
        
        Returns:
            ExportResult with file path or error
        """
        if not self._docx_available:
            return ExportResult(
                success=False,
                file_path=None,
                format="docx",
                error="python-docx not installed. Run: pip install python-docx"
            )
        
        try:
            import docx
            from docx.shared import Pt, Inches
            from docx.enum.text import WD_ALIGN_PARAGRAPH
            
            doc = docx.Document()
            
            # Title
            title_para = doc.add_heading(title, level=0)
            title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            
            # Course info
            info_para = doc.add_paragraph()
            info_para.add_run(f"Course: ").bold = True
            info_para.add_run(f"{course_code} - {course_name}")
            
            date_para = doc.add_paragraph()
            date_para.add_run(f"Generated: ").bold = True
            date_para.add_run(datetime.now().strftime('%Y-%m-%d %H:%M'))
            
            doc.add_paragraph()  # Spacing
            
            # Process each section
            for section in sections_content:
                # Section heading
                doc.add_heading(section['name'], level=1)
                
                # Parse content - convert markdown to Word formatting
                content_lines = section['content'].split('\n')
                current_para = None
                
                for line in content_lines:
                    # Skip empty lines
                    if not line.strip():
                        current_para = None
                        continue
                    
                    # Date headers become sub-headings
                    date_match = re.match(r'^### (\d{4}-\d{2}-\d{2})(?:\s*-\s*(.+))?$', line)
                    if date_match:
                        date_str = date_match.group(1)
                        label = date_match.group(2) or ""
                        heading_text = f"{date_str}"
                        if label:
                            heading_text += f" - {label}"
                        doc.add_heading(heading_text, level=2)
                        current_para = None
                        continue
                    
                    # Bullet points
                    if line.strip().startswith('- ') or line.strip().startswith('* '):
                        bullet_text = line.strip()[2:]
                        doc.add_paragraph(bullet_text, style='List Bullet')
                        current_para = None
                        continue
                    
                    # Numbered lists
                    num_match = re.match(r'^(\d+)\.\s+(.+)$', line.strip())
                    if num_match:
                        doc.add_paragraph(num_match.group(2), style='List Number')
                        current_para = None
                        continue
                    
                    # Regular paragraph
                    if current_para is None:
                        current_para = doc.add_paragraph()
                    else:
                        current_para.add_run(' ')
                    
                    # Handle bold text
                    parts = re.split(r'(\*\*[^*]+\*\*)', line)
                    for part in parts:
                        if part.startswith('**') and part.endswith('**'):
                            run = current_para.add_run(part[2:-2])
                            run.bold = True
                        else:
                            current_para.add_run(part)
                
                # Page break between sections (optional)
                # doc.add_page_break()
            
            # Save document
            filename = self._generate_filename(course_code, title, "docx")
            file_path = self.output_dir / filename
            doc.save(file_path)
            
            logger.info(f"Exported study guide to: {file_path}")
            
            return ExportResult(
                success=True,
                file_path=file_path,
                format="docx",
                section_count=len(sections_content)
            )
        
        except Exception as e:
            logger.error(f"Word export failed: {e}")
            return ExportResult(
                success=False,
                file_path=None,
                format="docx",
                error=str(e)
            )
    
    def export_sections(
        self,
        course_code: str,
        section_names: List[str],
        title: str,
        format: str = "md",
        course_name: Optional[str] = None
    ) -> ExportResult:
        """
        Export specific sections from master notes.
        
        Args:
            course_code: Course identifier
            section_names: List of section names to export
            title: Title for the export
            format: Output format ("md" or "docx")
            course_name: Optional course name
        
        Returns:
            ExportResult with file path or error
        
        Example:
            result = exporter.export_sections(
                "DMSB 711",
                ["Porter's Framework", "SWOT Analysis"],
                "Strategy Review",
                format="docx"
            )
        """
        if not self.notes_manager:
            return ExportResult(
                success=False,
                file_path=None,
                format=format,
                error="NotesManager not provided"
            )
        
        # Get course name if not provided
        if not course_name:
            course_name = course_code
            try:
                master_notes = self.notes_manager.parse_master_notes(course_code)
                course_name = master_notes.course_name
            except FileNotFoundError:
                pass
        
        # Collect section content
        sections_content = []
        
        for section_name in section_names:
            content = self.notes_manager.get_section_content(course_code, section_name)
            if content:
                # Remove the section header as we'll add it in export
                content = re.sub(r'^## .+\n', '', content)
                sections_content.append({
                    'name': section_name,
                    'content': content.strip()
                })
        
        if not sections_content:
            return ExportResult(
                success=False,
                file_path=None,
                format=format,
                error="No content found for specified sections"
            )
        
        # Export in requested format
        if format.lower() == "docx":
            return self.export_to_word(course_code, course_name, title, sections_content)
        else:
            return self.export_to_markdown(course_code, course_name, title, sections_content)
    
    def export_all(
        self,
        course_code: str,
        title: str,
        format: str = "md",
        course_name: Optional[str] = None
    ) -> ExportResult:
        """
        Export all content from a course's master notes.
        
        Args:
            course_code: Course identifier
            title: Title for the export
            format: Output format ("md" or "docx")
            course_name: Optional course name
        
        Returns:
            ExportResult with file path or error
        """
        if not self.notes_manager:
            return ExportResult(
                success=False,
                file_path=None,
                format=format,
                error="NotesManager not provided"
            )
        
        # Get all sections
        section_names = self.notes_manager.get_sections(course_code)
        
        if not section_names:
            return ExportResult(
                success=False,
                file_path=None,
                format=format,
                error="No sections found in course notes"
            )
        
        return self.export_sections(
            course_code,
            section_names,
            title,
            format,
            course_name
        )
    
    def export_by_date_range(
        self,
        course_code: str,
        start_date: datetime,
        end_date: datetime,
        title: str,
        format: str = "md",
        course_name: Optional[str] = None
    ) -> ExportResult:
        """
        Export entries within a date range.
        
        Args:
            course_code: Course identifier
            start_date: Start of date range
            end_date: End of date range
            title: Title for the export
            format: Output format
            course_name: Optional course name
        
        Returns:
            ExportResult with file path or error
        """
        if not self.notes_manager:
            return ExportResult(
                success=False,
                file_path=None,
                format=format,
                error="NotesManager not provided"
            )
        
        # Get entries in date range
        entries = self.notes_manager.get_entries_by_date_range(
            course_code, start_date, end_date
        )
        
        if not entries:
            return ExportResult(
                success=False,
                file_path=None,
                format=format,
                error=f"No entries found between {start_date.date()} and {end_date.date()}"
            )
        
        # Get course name if not provided
        if not course_name:
            course_name = course_code
            try:
                master_notes = self.notes_manager.parse_master_notes(course_code)
                course_name = master_notes.course_name
            except FileNotFoundError:
                pass
        
        # Group entries by section
        sections_dict = {}
        for section_name, entry in entries:
            if section_name not in sections_dict:
                sections_dict[section_name] = []
            
            date_str = entry.date.strftime('%Y-%m-%d')
            entry_content = f"### {date_str}"
            if entry.label:
                entry_content += f" - {entry.label}"
            entry_content += f"\n{entry.content}"
            
            sections_dict[section_name].append(entry_content)
        
        # Build sections content
        sections_content = [
            {
                'name': section_name,
                'content': '\n\n'.join(entries_list)
            }
            for section_name, entries_list in sections_dict.items()
        ]
        
        # Export
        if format.lower() == "docx":
            return self.export_to_word(course_code, course_name, title, sections_content)
        else:
            return self.export_to_markdown(course_code, course_name, title, sections_content)
    
    def get_export_history(self, course_code: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get list of previously exported files.
        
        Args:
            course_code: Optional filter by course
        
        Returns:
            List of export info dicts
        """
        exports = []
        
        for file_path in self.output_dir.iterdir():
            if file_path.is_file() and file_path.suffix in ['.md', '.docx']:
                # Parse filename to extract info
                name = file_path.stem
                parts = name.split('_')
                
                export_info = {
                    'file_path': file_path,
                    'filename': file_path.name,
                    'format': file_path.suffix[1:],
                    'modified': datetime.fromtimestamp(file_path.stat().st_mtime),
                    'size_kb': file_path.stat().st_size / 1024
                }
                
                # Try to extract course code from filename
                if len(parts) >= 2:
                    export_info['course_code'] = parts[0].replace('_', ' ')
                
                # Filter by course if specified
                if course_code:
                    if export_info.get('course_code', '').lower() != course_code.lower().replace(' ', '_'):
                        continue
                
                exports.append(export_info)
        
        # Sort by modified date (newest first)
        exports.sort(key=lambda x: x['modified'], reverse=True)
        
        return exports
