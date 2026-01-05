"""
Module: core/__init__.py
Purpose: Core module initialization for Academic Helper Agent
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: None

Usage:
    from core import NotesManager, ContentExtractor, DuplicateDetector

Notes:
    Core business logic modules - no UI dependencies
"""

from .notes_manager import NotesManager
from .content_extractor import ContentExtractor
from .duplicate_detector import DuplicateDetector
from .study_guide_export import StudyGuideExporter

__all__ = [
    'NotesManager',
    'ContentExtractor', 
    'DuplicateDetector',
    'StudyGuideExporter'
]
