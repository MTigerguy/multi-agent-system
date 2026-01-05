"""
Module: duplicate_detector.py
Purpose: Detect duplicate or near-duplicate content before appending to notes
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: difflib, re

Usage:
    from core.duplicate_detector import DuplicateDetector
    
    detector = DuplicateDetector()
    is_dup, match_info = detector.check_duplicate(new_content, existing_content)

Notes:
    - Uses fuzzy matching to detect similar content
    - Returns confidence score and matched section
    - Configurable similarity threshold
"""

import logging
import re
from difflib import SequenceMatcher
from typing import Optional, Tuple, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class DuplicateMatch:
    """
    Information about a potential duplicate match.
    
    Attributes:
        is_duplicate: Whether content is considered a duplicate
        similarity_score: Similarity percentage (0-100)
        matched_section: Name of section with matching content
        matched_date: Date of the matching entry
        matched_snippet: Preview of the matched content
        exact_match: Whether it's an exact match vs fuzzy
    """
    is_duplicate: bool
    similarity_score: float
    matched_section: Optional[str] = None
    matched_date: Optional[str] = None
    matched_snippet: Optional[str] = None
    exact_match: bool = False


class DuplicateDetector:
    """
    Detects duplicate or near-duplicate content in notes.
    
    Uses fuzzy string matching to identify when new content
    is too similar to existing content, helping prevent
    redundant note entries.
    
    Attributes:
        similarity_threshold: Minimum similarity (0-100) to consider duplicate
        min_content_length: Minimum length of content to check
    """
    
    def __init__(
        self,
        similarity_threshold: float = 80.0,
        min_content_length: int = 50
    ):
        """
        Initialize DuplicateDetector.
        
        Args:
            similarity_threshold: Percentage (0-100) above which content
                                  is considered a duplicate
            min_content_length: Minimum character count to perform checking
                               (very short content is not checked)
        
        Example:
            detector = DuplicateDetector(similarity_threshold=85)
        """
        self.similarity_threshold = similarity_threshold
        self.min_content_length = min_content_length
        
        logger.info(f"DuplicateDetector initialized with threshold: {similarity_threshold}%")
    
    def _normalize_text(self, text: str) -> str:
        """
        Normalize text for comparison.
        
        Removes extra whitespace, converts to lowercase, removes
        punctuation that might differ between versions.
        
        Args:
            text: Raw text to normalize
        
        Returns:
            Normalized text string
        """
        if not text:
            return ""
        
        # Convert to lowercase
        text = text.lower()
        
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Remove common punctuation variations
        text = re.sub(r'[\'\"''""•·]', '', text)
        
        # Remove markdown formatting
        text = re.sub(r'[#*_`]', '', text)
        
        # Remove date headers (### 2025-01-04...)
        text = re.sub(r'###\s*\d{4}-\d{2}-\d{2}[^\n]*\n?', '', text)
        
        return text.strip()
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate similarity between two text strings.
        
        Uses SequenceMatcher for fuzzy comparison.
        
        Args:
            text1: First text string
            text2: Second text string
        
        Returns:
            Similarity score as percentage (0-100)
        """
        if not text1 or not text2:
            return 0.0
        
        # Normalize both texts
        norm1 = self._normalize_text(text1)
        norm2 = self._normalize_text(text2)
        
        if not norm1 or not norm2:
            return 0.0
        
        # Calculate ratio
        matcher = SequenceMatcher(None, norm1, norm2)
        ratio = matcher.ratio()
        
        return ratio * 100
    
    def _extract_snippet(self, text: str, max_length: int = 150) -> str:
        """
        Extract a preview snippet from text.
        
        Args:
            text: Full text content
            max_length: Maximum snippet length
        
        Returns:
            Truncated preview string
        """
        if not text:
            return ""
        
        # Clean up the text first
        clean = re.sub(r'\s+', ' ', text).strip()
        
        if len(clean) <= max_length:
            return clean
        
        # Truncate at word boundary
        truncated = clean[:max_length]
        last_space = truncated.rfind(' ')
        
        if last_space > max_length * 0.7:
            truncated = truncated[:last_space]
        
        return truncated + "..."
    
    def check_duplicate(
        self,
        new_content: str,
        existing_content: str,
        section_name: Optional[str] = None
    ) -> DuplicateMatch:
        """
        Check if new content is a duplicate of existing content.
        
        Args:
            new_content: Content being added
            existing_content: Full existing content to check against
            section_name: Optional section name for context
        
        Returns:
            DuplicateMatch with detection results
        
        Example:
            result = detector.check_duplicate(
                "Porter's Five Forces analysis...",
                master_notes_content
            )
            if result.is_duplicate:
                print(f"Similar content found: {result.similarity_score}% match")
        """
        # Handle empty content
        if not new_content or not new_content.strip():
            return DuplicateMatch(
                is_duplicate=False,
                similarity_score=0.0
            )
        
        if not existing_content or not existing_content.strip():
            return DuplicateMatch(
                is_duplicate=False,
                similarity_score=0.0
            )
        
        # Skip very short content
        if len(new_content.strip()) < self.min_content_length:
            return DuplicateMatch(
                is_duplicate=False,
                similarity_score=0.0
            )
        
        # Check for exact match first
        norm_new = self._normalize_text(new_content)
        norm_existing = self._normalize_text(existing_content)
        
        if norm_new in norm_existing:
            # Find the matching section
            match_info = self._find_matching_section(new_content, existing_content)
            
            return DuplicateMatch(
                is_duplicate=True,
                similarity_score=100.0,
                matched_section=match_info.get('section'),
                matched_date=match_info.get('date'),
                matched_snippet=self._extract_snippet(new_content),
                exact_match=True
            )
        
        # Check against individual entries
        entries = self._parse_entries(existing_content)
        
        best_match = DuplicateMatch(
            is_duplicate=False,
            similarity_score=0.0
        )
        
        for entry in entries:
            similarity = self._calculate_similarity(new_content, entry['content'])
            
            if similarity > best_match.similarity_score:
                best_match = DuplicateMatch(
                    is_duplicate=similarity >= self.similarity_threshold,
                    similarity_score=similarity,
                    matched_section=entry.get('section'),
                    matched_date=entry.get('date'),
                    matched_snippet=self._extract_snippet(entry['content']),
                    exact_match=False
                )
        
        return best_match
    
    def _parse_entries(self, content: str) -> List[dict]:
        """
        Parse content into individual entries for comparison.
        
        Args:
            content: Full notes content
        
        Returns:
            List of entry dicts with content, section, date
        """
        entries = []
        current_section = None
        current_date = None
        current_content_lines = []
        
        lines = content.split('\n')
        
        for line in lines:
            # Check for section header
            section_match = re.match(r'^## (.+)$', line)
            if section_match and section_match.group(1) != "Master Notes":
                # Save previous entry
                if current_content_lines:
                    entries.append({
                        'section': current_section,
                        'date': current_date,
                        'content': '\n'.join(current_content_lines).strip()
                    })
                    current_content_lines = []
                
                current_section = section_match.group(1)
                current_date = None
                continue
            
            # Check for date header
            date_match = re.match(r'^### (\d{4}-\d{2}-\d{2})', line)
            if date_match:
                # Save previous entry
                if current_content_lines:
                    entries.append({
                        'section': current_section,
                        'date': current_date,
                        'content': '\n'.join(current_content_lines).strip()
                    })
                    current_content_lines = []
                
                current_date = date_match.group(1)
                continue
            
            # Accumulate content
            if current_section and line.strip():
                current_content_lines.append(line)
        
        # Save final entry
        if current_content_lines:
            entries.append({
                'section': current_section,
                'date': current_date,
                'content': '\n'.join(current_content_lines).strip()
            })
        
        return entries
    
    def _find_matching_section(self, new_content: str, existing_content: str) -> dict:
        """
        Find which section contains matching content.
        
        Args:
            new_content: Content being added
            existing_content: Full existing content
        
        Returns:
            Dict with section name and date if found
        """
        norm_new = self._normalize_text(new_content)
        entries = self._parse_entries(existing_content)
        
        for entry in entries:
            norm_entry = self._normalize_text(entry['content'])
            if norm_new in norm_entry or norm_entry in norm_new:
                return {
                    'section': entry.get('section'),
                    'date': entry.get('date')
                }
        
        return {}
    
    def check_duplicate_in_sections(
        self,
        new_content: str,
        sections: List[Tuple[str, str]]
    ) -> DuplicateMatch:
        """
        Check for duplicates across multiple sections.
        
        Args:
            new_content: Content being added
            sections: List of (section_name, section_content) tuples
        
        Returns:
            DuplicateMatch with best (highest similarity) result
        """
        best_match = DuplicateMatch(
            is_duplicate=False,
            similarity_score=0.0
        )
        
        for section_name, section_content in sections:
            result = self.check_duplicate(
                new_content,
                section_content,
                section_name
            )
            
            if result.similarity_score > best_match.similarity_score:
                best_match = result
                best_match.matched_section = section_name
        
        return best_match
    
    def get_similar_entries(
        self,
        new_content: str,
        existing_content: str,
        threshold: Optional[float] = None
    ) -> List[DuplicateMatch]:
        """
        Get all entries that are similar to new content.
        
        Args:
            new_content: Content to compare
            existing_content: Full existing content
            threshold: Minimum similarity to include (defaults to instance threshold)
        
        Returns:
            List of DuplicateMatch objects sorted by similarity (highest first)
        """
        threshold = threshold or self.similarity_threshold
        entries = self._parse_entries(existing_content)
        matches = []
        
        for entry in entries:
            similarity = self._calculate_similarity(new_content, entry['content'])
            
            if similarity >= threshold:
                matches.append(DuplicateMatch(
                    is_duplicate=similarity >= self.similarity_threshold,
                    similarity_score=similarity,
                    matched_section=entry.get('section'),
                    matched_date=entry.get('date'),
                    matched_snippet=self._extract_snippet(entry['content']),
                    exact_match=similarity == 100.0
                ))
        
        # Sort by similarity (highest first)
        matches.sort(key=lambda x: x.similarity_score, reverse=True)
        
        return matches
    
    def suggest_deduplication(
        self,
        content: str,
        min_similarity: float = 70.0
    ) -> List[Tuple[dict, dict, float]]:
        """
        Find potential internal duplicates within content.
        
        Useful for cleaning up existing notes by finding
        redundant entries.
        
        Args:
            content: Full notes content to analyze
            min_similarity: Minimum similarity to flag
        
        Returns:
            List of (entry1, entry2, similarity_score) tuples
        """
        entries = self._parse_entries(content)
        duplicates = []
        
        # Compare each entry against all others
        for i, entry1 in enumerate(entries):
            for entry2 in entries[i+1:]:
                similarity = self._calculate_similarity(
                    entry1['content'],
                    entry2['content']
                )
                
                if similarity >= min_similarity:
                    duplicates.append((entry1, entry2, similarity))
        
        # Sort by similarity (highest first)
        duplicates.sort(key=lambda x: x[2], reverse=True)
        
        return duplicates
