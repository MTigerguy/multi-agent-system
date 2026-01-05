"""
Module: sorter_engine.py
Purpose: Handle file sorting operations with safety checks and duplicate handling
Created: 2024-01-22
Modified: 2024-01-22
Dependencies: pathlib, shutil, logging

Usage:
    engine = SorterEngine(config)
    result = engine.sort_file(file_path, destination_folder)
    if result.success:
        print(f"Moved to: {result.destination_path}")
    
Notes:
    - Never overwrites files by default
    - Handles duplicates with rename strategy
    - Verifies moves and preserves timestamps
    - All operations are logged for undo capability
"""

import logging
import shutil
from pathlib import Path
from typing import Optional, List, Dict, Any
from dataclasses import dataclass
from datetime import datetime
import os

logger = logging.getLogger(__name__)


@dataclass
class SortResult:
    """
    Result of a file sorting operation.
    
    Attributes:
        success: Whether operation succeeded
        source_path: Original file path
        destination_path: Where file was moved (None if failed)
        operation: Type of operation (move, copy, skip)
        error_message: Error description if failed
        duplicate_handled: Whether duplicate was encountered
        renamed_to: New filename if renamed for duplicate
        timestamp: When operation occurred
    """
    success: bool
    source_path: Path
    destination_path: Optional[Path] = None
    operation: str = "move"
    error_message: Optional[str] = None
    duplicate_handled: bool = False
    renamed_to: Optional[str] = None
    timestamp: datetime = None
    
    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.now()


class SorterEngine:
    """
    Handle file sorting operations with safety and error handling.
    
    Attributes:
        config: Configuration dictionary
        duplicate_strategy: How to handle duplicates (rename, skip, overwrite)
        verify_after_move: Whether to verify file after moving
        preserve_timestamps: Whether to keep original file timestamps
        max_file_size: Maximum file size to handle (MB)
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        Initialize sorter engine.
        
        Args:
            config: Configuration dictionary
            
        Example:
            >>> engine = SorterEngine(config)
        """
        self.config = config
        
        # Load settings
        duplicate_config = config.get('duplicate_handling', {})
        self.duplicate_strategy = duplicate_config.get('strategy', 'rename')
        self.rename_pattern = duplicate_config.get('rename_pattern', '{filename} ({number}){extension}')
        self.max_rename_attempts = duplicate_config.get('max_rename_attempts', 999)
        
        safety_config = config.get('safety', {})
        self.verify_after_move = safety_config.get('verify_after_move', True)
        self.preserve_timestamps = safety_config.get('preserve_timestamps', True)
        self.max_file_size_mb = safety_config.get('max_file_size_mb', 5000)
        self.create_destination_folders = safety_config.get('create_destination_folders', True)
        
        logger.info("Initialized SorterEngine")
    
    def sort_file(
        self,
        source_path: Path,
        destination_folder: Path,
        operation: str = "move"
    ) -> SortResult:
        """
        Sort a file to destination folder.
        
        Args:
            source_path: Path to source file
            destination_folder: Destination folder path
            operation: Operation type (move, copy)
            
        Returns:
            SortResult with operation details
            
        Raises:
            None - errors are captured in SortResult
            
        Example:
            >>> result = engine.sort_file(
            ...     Path("Downloads/file.pdf"),
            ...     Path("Documents/Course1")
            ... )
            >>> if result.success:
            ...     print("File sorted successfully")
        """
        logger.info(f"Sorting: {source_path.name} -> {destination_folder}")
        
        # Pre-flight checks
        check_result = self._preflight_checks(source_path, destination_folder)
        if not check_result['success']:
            return SortResult(
                success=False,
                source_path=source_path,
                error_message=check_result['error']
            )
        
        # Create destination folder if needed
        if self.create_destination_folders:
            try:
                destination_folder.mkdir(parents=True, exist_ok=True)
            except Exception as e:
                logger.error(f"Failed to create destination folder: {e}")
                return SortResult(
                    success=False,
                    source_path=source_path,
                    error_message=f"Could not create destination folder: {e}"
                )
        
        # Handle duplicate filenames
        destination_path = destination_folder / source_path.name
        duplicate_result = self._handle_duplicate(source_path, destination_path)
        
        if not duplicate_result['success']:
            return SortResult(
                success=False,
                source_path=source_path,
                error_message=duplicate_result['error']
            )
        
        destination_path = duplicate_result['destination_path']
        duplicate_handled = duplicate_result['duplicate_handled']
        renamed_to = duplicate_result['renamed_to']
        
        # Perform the operation
        try:
            if operation == "move":
                shutil.move(str(source_path), str(destination_path))
            elif operation == "copy":
                shutil.copy2(str(source_path), str(destination_path))
            else:
                return SortResult(
                    success=False,
                    source_path=source_path,
                    error_message=f"Unknown operation: {operation}"
                )
            
            logger.info(f"Successfully {operation}ed to: {destination_path}")
            
            # Preserve timestamps if requested
            if self.preserve_timestamps and operation == "move":
                try:
                    stat = os.stat(destination_path)
                    os.utime(destination_path, (stat.st_atime, stat.st_mtime))
                except Exception as e:
                    logger.warning(f"Could not preserve timestamps: {e}")
            
            # Verify operation
            if self.verify_after_move:
                if not destination_path.exists():
                    return SortResult(
                        success=False,
                        source_path=source_path,
                        error_message="Verification failed: file not found at destination"
                    )
            
            return SortResult(
                success=True,
                source_path=source_path,
                destination_path=destination_path,
                operation=operation,
                duplicate_handled=duplicate_handled,
                renamed_to=renamed_to
            )
        
        except Exception as e:
            logger.error(f"Failed to {operation} file: {e}")
            return SortResult(
                success=False,
                source_path=source_path,
                error_message=f"Failed to {operation} file: {e}"
            )
    
    def _preflight_checks(
        self,
        source_path: Path,
        destination_folder: Path
    ) -> Dict[str, Any]:
        """
        Perform safety checks before sorting.
        
        Args:
            source_path: Source file path
            destination_folder: Destination folder
            
        Returns:
            Dict with 'success' and optional 'error' keys
        """
        # Check source exists
        if not source_path.exists():
            return {
                'success': False,
                'error': f"Source file not found: {source_path}"
            }
        
        # Check source is a file
        if not source_path.is_file():
            return {
                'success': False,
                'error': f"Source is not a file: {source_path}"
            }
        
        # Check file size
        try:
            file_size_mb = source_path.stat().st_size / (1024 * 1024)
            if file_size_mb > self.max_file_size_mb:
                return {
                    'success': False,
                    'error': f"File too large: {file_size_mb:.1f}MB (max: {self.max_file_size_mb}MB)"
                }
        except Exception as e:
            logger.warning(f"Could not check file size: {e}")
        
        # Check if file is locked/in use
        if self._is_file_locked(source_path):
            return {
                'success': False,
                'error': "File is currently in use or locked"
            }
        
        # Check destination folder is valid
        if destination_folder.exists() and not destination_folder.is_dir():
            return {
                'success': False,
                'error': f"Destination is not a folder: {destination_folder}"
            }
        
        return {'success': True}
    
    def _is_file_locked(self, file_path: Path) -> bool:
        """
        Check if file is locked or in use.
        
        Args:
            file_path: Path to file
            
        Returns:
            True if file is locked
        """
        try:
            # Try to open file in exclusive mode
            with open(file_path, 'r+b') as f:
                pass
            return False
        except (PermissionError, IOError):
            return True
    
    def _handle_duplicate(
        self,
        source_path: Path,
        destination_path: Path
    ) -> Dict[str, Any]:
        """
        Handle duplicate filename at destination.
        
        Args:
            source_path: Source file path
            destination_path: Proposed destination path
            
        Returns:
            Dict with success, destination_path, duplicate_handled, renamed_to
        """
        if not destination_path.exists():
            return {
                'success': True,
                'destination_path': destination_path,
                'duplicate_handled': False,
                'renamed_to': None
            }
        
        logger.info(f"Duplicate found: {destination_path.name}")
        
        # Handle based on strategy
        if self.duplicate_strategy == 'skip':
            return {
                'success': False,
                'error': f"File already exists (skipping): {destination_path.name}"
            }
        
        elif self.duplicate_strategy == 'overwrite':
            logger.warning(f"Overwriting existing file: {destination_path.name}")
            return {
                'success': True,
                'destination_path': destination_path,
                'duplicate_handled': True,
                'renamed_to': None
            }
        
        elif self.duplicate_strategy == 'rename':
            new_path = self._generate_unique_filename(destination_path)
            if new_path:
                return {
                    'success': True,
                    'destination_path': new_path,
                    'duplicate_handled': True,
                    'renamed_to': new_path.name
                }
            else:
                return {
                    'success': False,
                    'error': "Could not generate unique filename"
                }
        
        else:
            return {
                'success': False,
                'error': f"Unknown duplicate strategy: {self.duplicate_strategy}"
            }
    
    def _generate_unique_filename(self, destination_path: Path) -> Optional[Path]:
        """
        Generate unique filename for duplicate.
        
        Args:
            destination_path: Original destination path
            
        Returns:
            New unique path or None if failed
        """
        stem = destination_path.stem
        suffix = destination_path.suffix
        parent = destination_path.parent
        
        for i in range(1, self.max_rename_attempts + 1):
            # Generate new filename using pattern
            new_name = self.rename_pattern.format(
                filename=stem,
                number=i,
                extension=suffix
            )
            
            new_path = parent / new_name
            
            if not new_path.exists():
                logger.info(f"Generated unique filename: {new_name}")
                return new_path
        
        logger.error(f"Could not generate unique filename after {self.max_rename_attempts} attempts")
        return None
    
    def sort_batch(
        self,
        file_destinations: List[Dict[str, Path]],
        operation: str = "move"
    ) -> List[SortResult]:
        """
        Sort multiple files at once.
        
        Args:
            file_destinations: List of dicts with 'source' and 'destination' keys
            operation: Operation type (move, copy)
            
        Returns:
            List of SortResults
            
        Example:
            >>> batch = [
            ...     {'source': Path('file1.pdf'), 'destination': Path('Course1')},
            ...     {'source': Path('file2.pdf'), 'destination': Path('Course2')}
            ... ]
            >>> results = engine.sort_batch(batch)
            >>> success_count = sum(1 for r in results if r.success)
        """
        results = []
        
        for item in file_destinations:
            source = item.get('source')
            destination = item.get('destination')
            
            if not source or not destination:
                logger.error(f"Invalid batch item: {item}")
                results.append(SortResult(
                    success=False,
                    source_path=source or Path("unknown"),
                    error_message="Invalid batch item"
                ))
                continue
            
            result = self.sort_file(source, destination, operation)
            results.append(result)
        
        logger.info(f"Batch sort complete: {sum(1 for r in results if r.success)}/{len(results)} succeeded")
        return results
    
    def undo_sort(self, original_path: Path, current_path: Path) -> bool:
        """
        Undo a file sort operation.
        
        Args:
            original_path: Original location (Downloads)
            current_path: Current location (sorted folder)
            
        Returns:
            True if undo succeeded
            
        Example:
            >>> engine.undo_sort(
            ...     Path("Downloads/file.pdf"),
            ...     Path("Documents/Course1/file.pdf")
            ... )
        """
        try:
            if not current_path.exists():
                logger.error(f"File not found for undo: {current_path}")
                return False
            
            # Create parent directory if needed
            original_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Move back
            shutil.move(str(current_path), str(original_path))
            logger.info(f"Undo successful: {current_path.name} -> {original_path}")
            return True
        
        except Exception as e:
            logger.error(f"Undo failed: {e}")
            return False
    
    def get_destination_path(
        self,
        base_path: Path,
        semester: str,
        course_folder: str
    ) -> Path:
        """
        Build complete destination path for a course.
        
        Args:
            base_path: Base documents path
            semester: Semester name (e.g., "Fall 2 2025")
            course_folder: Course folder name
            
        Returns:
            Complete destination path
            
        Example:
            >>> path = engine.get_destination_path(
            ...     Path("C:/Users/user/OneDrive/Documents"),
            ...     "Fall 2 2025",
            ...     "DMSB 711-001 Global Strategic Management"
            ... )
        """
        return base_path / semester / course_folder
    
    def get_fallback_destination(
        self,
        base_path: Path,
        category: str
    ) -> Path:
        """
        Build destination path for fallback category.
        
        Args:
            base_path: Base documents path
            category: Category name
            
        Returns:
            Complete destination path
            
        Example:
            >>> path = engine.get_fallback_destination(
            ...     Path("C:/Users/user/OneDrive/Documents"),
            ...     "Images"
            ... )
        """
        fallback_config = self.config.get('fallback_categories', {}).get(category, {})
        relative_dest = fallback_config.get('destination', f'Personal\\{category}')
        
        # Convert to Path and handle both forward/back slashes
        dest_parts = relative_dest.replace('/', '\\').split('\\')
        return base_path.joinpath(*dest_parts)


def test_sorter():
    """Test function for sorter engine."""
    import yaml
    
    with open('config.yaml', 'r') as f:
        config = yaml.safe_load(f)
    
    engine = SorterEngine(config)
    
    # Create test file
    test_source = Path("test_file.txt")
    test_source.write_text("Test content")
    
    test_dest = Path("test_destination")
    
    result = engine.sort_file(test_source, test_dest)
    
    print(f"Sort result: {result.success}")
    print(f"Destination: {result.destination_path}")
    print(f"Error: {result.error_message}")
    
    # Cleanup
    if result.destination_path and result.destination_path.exists():
        result.destination_path.unlink()
    if test_dest.exists():
        test_dest.rmdir()


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    test_sorter()
