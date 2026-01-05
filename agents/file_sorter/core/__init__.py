"""
Core package for Academic File Sorter Agent.

Modules:
    file_classifier: Classify files into courses
    pdf_analyzer: Extract text from PDFs
    sorter_engine: Handle file moving operations
    history_tracker: Track operations in database
    course_manager: Manage course configurations
"""

__version__ = "1.0.0"
__author__ = "Multi-Agent System Project"

from .file_classifier import FileClassifier, ClassificationResult
from .pdf_analyzer import PDFAnalyzer, extract_pdf_text
from .sorter_engine import SorterEngine, SortResult
from .history_tracker import HistoryTracker
from .course_manager import CourseManager

__all__ = [
    'FileClassifier',
    'ClassificationResult',
    'PDFAnalyzer',
    'extract_pdf_text',
    'SorterEngine',
    'SortResult',
    'HistoryTracker',
    'CourseManager'
]
