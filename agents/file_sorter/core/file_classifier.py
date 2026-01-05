"""
Module: file_classifier.py
Purpose: Classify files into academic courses based on filename and content analysis
Created: 2024-01-22
Modified: 2024-01-22
Dependencies: fuzzywuzzy, pdf_analyzer, logging

Usage:
    classifier = FileClassifier(config)
    result = classifier.classify_file(Path("DMSB711_reading.pdf"))
    print(f"Course: {result.course_name}, Confidence: {result.confidence}%")
    
Notes:
    - Uses fuzzy matching for flexible keyword detection
    - Analyzes PDF content when filename matching is insufficient
    - Returns confidence score for each classification
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
import re

try:
    from fuzzywuzzy import fuzz
    FUZZY_AVAILABLE = True
except ImportError:
    FUZZY_AVAILABLE = False
    logging.warning("fuzzywuzzy not available. Fuzzy matching disabled.")

from .pdf_analyzer import PDFAnalyzer

logger = logging.getLogger(__name__)


@dataclass
class ClassificationResult:
    """
    Result of file classification.
    
    Attributes:
        file_path: Path to the classified file
        course_name: Name of matched course (None if no match)
        course_code: Course code (None if no match)
        confidence: Confidence score 0-100
        method: How file was classified (filename, content, fallback)
        matches: All potential matches with scores
        is_academic: Whether file appears to be academic content
        fallback_category: Category if using fallback sorting
    """
    file_path: Path
    course_name: Optional[str] = None
    course_code: Optional[str] = None
    confidence: int = 0
    method: str = "none"
    matches: List[Dict[str, Any]] = None
    is_academic: bool = False
    fallback_category: Optional[str] = None
    
    def __post_init__(self):
        if self.matches is None:
            self.matches = []


class FileClassifier:
    """
    Classify files into courses based on filenames and content.
    
    Attributes:
        config: Configuration dictionary
        pdf_analyzer: PDFAnalyzer instance for content analysis
        courses: List of course definitions
        academic_indicators: Keywords that suggest academic content
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize file classifier.
        
        Args:
            config: Configuration dictionary with courses and settings
            
        Example:
            >>> config = load_config("config.yaml")
            >>> classifier = FileClassifier(config)
        """
        self.config = config
        self.pdf_analyzer = PDFAnalyzer(
            max_pages=config.get('classification', {}).get('pdf_analysis', {}).get('max_pages_to_scan', 3),
            max_chars_per_page=config.get('classification', {}).get('pdf_analysis', {}).get('max_chars_per_page', 2000)
        )
        
        # Get current semester's courses
        self.courses = self._load_courses()
        self.academic_indicators = config.get('classification', {}).get('academic_indicators', [])
        
        # Classification settings
        self.auto_sort_threshold = config.get('classification', {}).get('auto_sort_threshold', 80)
        self.fuzzy_threshold = config.get('classification', {}).get('fuzzy_threshold', 85)
        self.case_sensitive = config.get('classification', {}).get('case_sensitive', False)
        self.content_analysis_enabled = config.get('classification', {}).get('content_analysis_enabled', True)
        self.fuzzy_matching_enabled = config.get('classification', {}).get('fuzzy_matching_enabled', True)
        
        logger.info(f"Initialized classifier with {len(self.courses)} courses")
    
    def _load_courses(self) -> List[Dict[str, Any]]:
        """
        Load courses from current semester.
        
        Returns:
            List of enabled course dictionaries
        """
        current_semester = self.config.get('current_semester', '')
        semesters = self.config.get('semesters', [])
        
        for semester in semesters:
            if semester.get('name') == current_semester:
                courses = semester.get('courses', [])
                # Only return enabled courses
                return [c for c in courses if c.get('enabled', True)]
        
        logger.warning(f"No courses found for semester: {current_semester}")
        return []
    
    def classify_file(self, file_path: Path) -> ClassificationResult:
        """
        Classify a file into a course or category.
        
        Args:
            file_path: Path to file to classify
            
        Returns:
            ClassificationResult with course and confidence
            
        Example:
            >>> result = classifier.classify_file(Path("DMSB711_syllabus.pdf"))
            >>> if result.confidence >= 80:
            ...     print(f"Auto-sort to {result.course_name}")
            ... else:
            ...     print("Needs manual review")
        """
        logger.info(f"Classifying file: {file_path.name}")
        
        # Step 1: Try filename-based classification
        result = self._classify_by_filename(file_path)
        
        # Step 2: If low confidence and PDF, try content analysis
        if result.confidence < self.auto_sort_threshold and file_path.suffix.lower() == '.pdf':
            if self.content_analysis_enabled:
                content_result = self._classify_by_content(file_path)
                # Use content result if better
                if content_result.confidence > result.confidence:
                    result = content_result
        
        # Step 3: If still low confidence, check if appears academic
        if result.confidence < self.auto_sort_threshold:
            result.is_academic = self._is_academic_file(file_path, result)
        
        # Step 4: If not academic, assign fallback category
        if result.confidence == 0:
            result.fallback_category = self._get_fallback_category(file_path)
        
        logger.info(f"Classification result: {result.course_name or result.fallback_category}, "
                   f"Confidence: {result.confidence}%, Method: {result.method}")
        
        return result
    
    def _classify_by_filename(self, file_path: Path) -> ClassificationResult:
        """
        Classify file based on filename analysis.
        
        Args:
            file_path: Path to file
            
        Returns:
            ClassificationResult from filename analysis
        """
        filename = file_path.stem  # Filename without extension
        if not self.case_sensitive:
            filename = filename.lower()
        
        matches = []
        
        for course in self.courses:
            score = self._calculate_filename_score(filename, course)
            
            if score > 0:
                matches.append({
                    'course_name': course['folder_name'],
                    'course_code': course['course_code'],
                    'score': score,
                    'keywords_matched': []  # Could track which keywords matched
                })
        
        # Sort by score descending
        matches.sort(key=lambda x: x['score'], reverse=True)
        
        # Create result
        result = ClassificationResult(
            file_path=file_path,
            method="filename",
            matches=matches
        )
        
        if matches:
            best_match = matches[0]
            result.course_name = best_match['course_name']
            result.course_code = best_match['course_code']
            result.confidence = min(best_match['score'], 100)
        
        return result
    
    def _calculate_filename_score(self, filename: str, course: Dict[str, Any]) -> int:
        """
        Calculate match score between filename and course.
        
        Args:
            filename: Normalized filename
            course: Course dictionary
            
        Returns:
            Score from 0-100
        """
        score = 0
        keywords = course.get('keywords', [])
        
        if not keywords:
            return 0
        
        # Exact course code match = high score
        course_code = course.get('course_code', '').lower() if not self.case_sensitive else course.get('course_code', '')
        course_code_variations = [
            course_code,
            course_code.replace(' ', ''),
            course_code.replace(' ', '-'),
            course_code.replace(' ', '_')
        ]
        
        for variation in course_code_variations:
            if variation and variation in filename:
                score += 50
                break
        
        # Keyword matching
        matched_keywords = 0
        for keyword in keywords:
            keyword_str = str(keyword)
            if not self.case_sensitive:
                keyword_str = keyword_str.lower()
            
            # Exact match
            if re.search(r'\b' + re.escape(keyword_str) + r'\b', filename):
                matched_keywords += 1
                score += 15
            
            # Fuzzy match (if enabled)
            elif self.fuzzy_matching_enabled and FUZZY_AVAILABLE:
                # Only fuzzy match longer keywords (3+ chars)
                if len(keyword_str) >= 3:
                    ratio = fuzz.partial_ratio(keyword_str, filename)
                    if ratio >= self.fuzzy_threshold:
                        matched_keywords += 1
                        score += 10
        
        # Bonus for multiple keyword matches
        if matched_keywords >= 2:
            score += 10
        
        return min(score, 100)
    
    def _classify_by_content(self, file_path: Path) -> ClassificationResult:
        """
        Classify PDF file by analyzing content.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            ClassificationResult from content analysis
        """
        logger.debug(f"Analyzing content of: {file_path.name}")
        
        # Extract text
        text = self.pdf_analyzer.extract_text(file_path)
        
        result = ClassificationResult(
            file_path=file_path,
            method="content"
        )
        
        if not text:
            logger.debug("No text extracted from PDF")
            return result
        
        # Find course codes in text
        found_codes = self.pdf_analyzer.find_course_codes(text)
        
        matches = []
        
        for course in self.courses:
            score = self._calculate_content_score(text, found_codes, course)
            
            if score > 0:
                matches.append({
                    'course_name': course['folder_name'],
                    'course_code': course['course_code'],
                    'score': score
                })
        
        matches.sort(key=lambda x: x['score'], reverse=True)
        
        result.matches = matches
        
        if matches:
            best_match = matches[0]
            result.course_name = best_match['course_name']
            result.course_code = best_match['course_code']
            result.confidence = min(best_match['score'], 100)
        
        return result
    
    def _calculate_content_score(self, text: str, found_codes: List[str], course: Dict[str, Any]) -> int:
        """
        Calculate match score between PDF content and course.
        
        Args:
            text: Extracted PDF text
            found_codes: List of course codes found in text
            course: Course dictionary
            
        Returns:
            Score from 0-100
        """
        score = 0
        
        # Check if course code appears in found codes
        course_code = course.get('course_code', '')
        for found_code in found_codes:
            if course_code.lower() in found_code.lower() or found_code.lower() in course_code.lower():
                score += 60
                break
        
        # Check for keywords in content
        keywords = course.get('keywords', [])
        found_keywords = self.pdf_analyzer.find_keywords(text, keywords)
        
        # Score based on number of keywords found
        if found_keywords:
            keyword_score = min(len(found_keywords) * 10, 40)
            score += keyword_score
        
        return min(score, 100)
    
    def _is_academic_file(self, file_path: Path, result: ClassificationResult) -> bool:
        """
        Determine if file appears to be academic content.
        
        Args:
            file_path: Path to file
            result: Current classification result
            
        Returns:
            True if file appears academic
        """
        # Check filename for academic indicators
        filename_lower = file_path.stem.lower()
        
        for indicator in self.academic_indicators:
            if indicator.lower() in filename_lower:
                return True
        
        # If PDF, check content
        if file_path.suffix.lower() == '.pdf' and self.content_analysis_enabled:
            text = self.pdf_analyzer.extract_text(file_path)
            if text:
                return self.pdf_analyzer.is_academic_document(text)
        
        return False
    
    def _get_fallback_category(self, file_path: Path) -> Optional[str]:
        """
        Get fallback category for non-academic file.
        
        Args:
            file_path: Path to file
            
        Returns:
            Category name or None
        """
        extension = file_path.suffix.lower().lstrip('.')
        fallback_categories = self.config.get('fallback_categories', {})
        
        for category_name, category_info in fallback_categories.items():
            if not category_info.get('enabled', True):
                continue
            
            extensions = category_info.get('extensions', [])
            
            # Check if extension matches
            if extension in [ext.lower() for ext in extensions]:
                return category_name
            
            # Check "Other" category (empty extensions list)
            if not extensions and category_name.lower() == 'other':
                return category_name
        
        return "Other"
    
    def classify_batch(self, file_paths: List[Path]) -> List[ClassificationResult]:
        """
        Classify multiple files at once.
        
        Args:
            file_paths: List of file paths to classify
            
        Returns:
            List of ClassificationResults
            
        Example:
            >>> files = list(Path("Downloads").glob("*"))
            >>> results = classifier.classify_batch(files)
            >>> high_conf = [r for r in results if r.confidence >= 80]
        """
        results = []
        
        for file_path in file_paths:
            try:
                result = self.classify_file(file_path)
                results.append(result)
            except Exception as e:
                logger.error(f"Error classifying {file_path}: {e}")
                # Create error result
                error_result = ClassificationResult(
                    file_path=file_path,
                    method="error"
                )
                results.append(error_result)
        
        logger.info(f"Classified {len(results)} files")
        return results
    
    def get_course_list(self) -> List[Dict[str, str]]:
        """
        Get list of available courses.
        
        Returns:
            List of course info dictionaries
            
        Example:
            >>> courses = classifier.get_course_list()
            >>> for course in courses:
            ...     print(f"{course['code']}: {course['name']}")
        """
        return [
            {
                'name': course['folder_name'],
                'code': course['course_code'],
                'keywords': ', '.join(str(k) for k in course.get('keywords', [])[:5])
            }
            for course in self.courses
        ]


def test_classifier():
    """
    Test function for classifier (for development/debugging).
    """
    import yaml
    
    # Load config
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    classifier = FileClassifier(config)
    
    # Test files
    test_files = [
        Path("DMSB711_Week3_Reading.pdf"),
        Path("Strategic_Management_Case.pdf"),
        Path("vacation_photo.jpg"),
        Path("BADM790_Assignment1.docx")
    ]
    
    for test_file in test_files:
        result = classifier.classify_file(test_file)
        print(f"\nFile: {test_file.name}")
        print(f"  Course: {result.course_name}")
        print(f"  Confidence: {result.confidence}%")
        print(f"  Method: {result.method}")


if __name__ == "__main__":
    # Setup logging for testing
    logging.basicConfig(level=logging.DEBUG)
    test_classifier()
