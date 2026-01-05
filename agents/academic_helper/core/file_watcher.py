"""
Module: file_watcher.py
Purpose: Monitor Downloads folder for new academic files
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: watchdog, pathlib, threading

Usage:
    from core.file_watcher import FileWatcher
    
    watcher = FileWatcher(
        watch_dir="C:/Users/User/Downloads",
        on_new_file=my_callback
    )
    watcher.start()

Notes:
    - Uses watchdog library for cross-platform file monitoring
    - Emits signals for new files detected
    - Filters by academic file extensions
    - Ignores temporary/incomplete downloads
"""

import logging
import os
import time
import threading
from pathlib import Path
from typing import Optional, Callable, List, Set
from dataclasses import dataclass, field
from datetime import datetime

logger = logging.getLogger(__name__)

# Try to import watchdog
WATCHDOG_AVAILABLE = False
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler, FileCreatedEvent, FileModifiedEvent
    WATCHDOG_AVAILABLE = True
except ImportError:
    logger.warning("watchdog not installed - file watching will use polling fallback")


@dataclass
class DetectedFile:
    """
    Information about a detected file.
    
    Attributes:
        path: Full path to the file
        filename: Just the filename
        extension: File extension (lowercase, without dot)
        size: File size in bytes
        detected_at: When the file was detected
        is_complete: Whether download appears complete
    """
    path: Path
    filename: str
    extension: str
    size: int
    detected_at: datetime
    is_complete: bool = True


class FileWatcher:
    """
    Monitors a directory for new files.
    
    Watches for new academic files in a specified directory (typically Downloads)
    and notifies via callback when files are detected.
    
    Attributes:
        watch_dir: Directory to monitor
        on_new_file: Callback function for new files
        extensions: Set of file extensions to watch for
        ignore_patterns: Patterns to ignore (temp files, etc.)
        is_running: Whether watcher is currently active
    """
    
    # Default academic file extensions
    DEFAULT_EXTENSIONS = {
        '.pdf', '.docx', '.doc', '.xlsx', '.xls',
        '.pptx', '.ppt', '.txt', '.md', '.csv',
        '.jpg', '.jpeg', '.png', '.gif'
    }
    
    # Patterns indicating incomplete downloads
    INCOMPLETE_PATTERNS = {
        '.crdownload',  # Chrome
        '.part',        # Firefox
        '.tmp',
        '.temp',
        '~$'            # Office temp files (prefix)
    }
    
    def __init__(
        self,
        watch_dir: str | Path,
        on_new_file: Optional[Callable[[DetectedFile], None]] = None,
        extensions: Optional[Set[str]] = None,
        ignore_patterns: Optional[Set[str]] = None,
        stability_delay: float = 2.0
    ):
        """
        Initialize FileWatcher.
        
        Args:
            watch_dir: Directory path to monitor
            on_new_file: Callback function called when new file detected
            extensions: Set of extensions to watch (default: academic files)
            ignore_patterns: Patterns to ignore
            stability_delay: Seconds to wait before confirming file is complete
        
        Example:
            def handle_file(file: DetectedFile):
                print(f"New file: {file.filename}")
            
            watcher = FileWatcher(
                watch_dir="C:/Users/User/Downloads",
                on_new_file=handle_file
            )
        """
        self.watch_dir = Path(watch_dir)
        self.on_new_file = on_new_file
        self.extensions = extensions or self.DEFAULT_EXTENSIONS
        self.ignore_patterns = ignore_patterns or self.INCOMPLETE_PATTERNS
        self.stability_delay = stability_delay
        
        self.is_running = False
        self._observer = None
        self._poll_thread = None
        self._stop_event = threading.Event()
        
        # Track seen files to avoid duplicates
        self._seen_files: Set[str] = set()
        self._pending_files: dict = {}  # path -> (size, timestamp)
        
        # Initialize seen files with current directory contents
        self._init_seen_files()
        
        logger.info(f"FileWatcher initialized for: {self.watch_dir}")
    
    def _init_seen_files(self):
        """Initialize the set of already-existing files."""
        try:
            for file_path in self.watch_dir.iterdir():
                if file_path.is_file():
                    self._seen_files.add(str(file_path))
        except Exception as e:
            logger.warning(f"Error initializing seen files: {e}")
    
    def _is_valid_file(self, file_path: Path) -> bool:
        """
        Check if a file should be tracked.
        
        Args:
            file_path: Path to check
        
        Returns:
            True if file matches criteria
        """
        if not file_path.is_file():
            return False
        
        filename = file_path.name.lower()
        ext = file_path.suffix.lower()
        
        # Check ignore patterns
        for pattern in self.ignore_patterns:
            if pattern in filename or filename.startswith(pattern.lstrip('.')):
                return False
        
        # Check extension
        if self.extensions and ext not in self.extensions:
            return False
        
        return True
    
    def _check_file_complete(self, file_path: Path) -> bool:
        """
        Check if a file download is complete.
        
        Waits briefly and checks if file size is stable.
        
        Args:
            file_path: Path to check
        
        Returns:
            True if file appears complete
        """
        try:
            if not file_path.exists():
                return False
            
            initial_size = file_path.stat().st_size
            time.sleep(0.5)
            
            if not file_path.exists():
                return False
            
            current_size = file_path.stat().st_size
            
            # File is complete if size is stable and non-zero
            return current_size > 0 and current_size == initial_size
        
        except Exception:
            return False
    
    def _handle_new_file(self, file_path: Path):
        """
        Handle a newly detected file.
        
        Args:
            file_path: Path to the new file
        """
        str_path = str(file_path)
        
        # Skip if already seen
        if str_path in self._seen_files:
            return
        
        # Validate file
        if not self._is_valid_file(file_path):
            return
        
        # Check if file is complete (for downloads)
        if not self._check_file_complete(file_path):
            # Add to pending for later check
            try:
                size = file_path.stat().st_size
                self._pending_files[str_path] = (size, time.time())
            except Exception:
                pass
            return
        
        # Mark as seen
        self._seen_files.add(str_path)
        
        # Create detection info
        try:
            stat = file_path.stat()
            detected = DetectedFile(
                path=file_path,
                filename=file_path.name,
                extension=file_path.suffix.lower().lstrip('.'),
                size=stat.st_size,
                detected_at=datetime.now(),
                is_complete=True
            )
            
            logger.info(f"New file detected: {file_path.name}")
            
            # Call callback
            if self.on_new_file:
                self.on_new_file(detected)
        
        except Exception as e:
            logger.error(f"Error handling new file {file_path}: {e}")
    
    def _check_pending_files(self):
        """Check pending files for completion."""
        now = time.time()
        completed = []
        
        for str_path, (prev_size, timestamp) in list(self._pending_files.items()):
            # Skip if not enough time has passed
            if now - timestamp < self.stability_delay:
                continue
            
            file_path = Path(str_path)
            
            try:
                if not file_path.exists():
                    completed.append(str_path)
                    continue
                
                current_size = file_path.stat().st_size
                
                # Size stable = download complete
                if current_size == prev_size and current_size > 0:
                    completed.append(str_path)
                    self._handle_new_file(file_path)
                else:
                    # Update size and timestamp for next check
                    self._pending_files[str_path] = (current_size, now)
            
            except Exception:
                completed.append(str_path)
        
        # Remove completed from pending
        for str_path in completed:
            self._pending_files.pop(str_path, None)
    
    def start(self):
        """
        Start watching the directory.
        
        Uses watchdog if available, otherwise falls back to polling.
        """
        if self.is_running:
            logger.warning("FileWatcher already running")
            return
        
        if not self.watch_dir.exists():
            logger.error(f"Watch directory does not exist: {self.watch_dir}")
            return
        
        self._stop_event.clear()
        self.is_running = True
        
        if WATCHDOG_AVAILABLE:
            self._start_watchdog()
        else:
            self._start_polling()
        
        logger.info("FileWatcher started")
    
    def _start_watchdog(self):
        """Start using watchdog library."""
        class Handler(FileSystemEventHandler):
            def __init__(self, watcher: 'FileWatcher'):
                self.watcher = watcher
            
            def on_created(self, event):
                if not event.is_directory:
                    # Delay slightly to allow file to finish writing
                    threading.Timer(
                        self.watcher.stability_delay,
                        self.watcher._handle_new_file,
                        args=[Path(event.src_path)]
                    ).start()
            
            def on_modified(self, event):
                if not event.is_directory:
                    str_path = event.src_path
                    # Check if this is a pending file becoming complete
                    if str_path in self.watcher._pending_files:
                        self.watcher._check_pending_files()
        
        self._observer = Observer()
        self._observer.schedule(Handler(self), str(self.watch_dir), recursive=False)
        self._observer.start()
        
        # Also start a background thread for pending file checks
        def check_pending_loop():
            while not self._stop_event.is_set():
                self._check_pending_files()
                time.sleep(1)
        
        self._poll_thread = threading.Thread(target=check_pending_loop, daemon=True)
        self._poll_thread.start()
    
    def _start_polling(self):
        """Start using polling fallback."""
        def poll_loop():
            while not self._stop_event.is_set():
                try:
                    # Check for new files
                    for file_path in self.watch_dir.iterdir():
                        if file_path.is_file():
                            str_path = str(file_path)
                            if str_path not in self._seen_files:
                                self._handle_new_file(file_path)
                    
                    # Check pending files
                    self._check_pending_files()
                
                except Exception as e:
                    logger.error(f"Polling error: {e}")
                
                # Poll every 2 seconds
                self._stop_event.wait(2)
        
        self._poll_thread = threading.Thread(target=poll_loop, daemon=True)
        self._poll_thread.start()
    
    def stop(self):
        """Stop watching the directory."""
        if not self.is_running:
            return
        
        self._stop_event.set()
        
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)
            self._observer = None
        
        if self._poll_thread:
            self._poll_thread.join(timeout=5)
            self._poll_thread = None
        
        self.is_running = False
        logger.info("FileWatcher stopped")
    
    def get_current_files(self) -> List[DetectedFile]:
        """
        Get list of current files in watch directory.
        
        Returns:
            List of DetectedFile objects for existing files
        """
        files = []
        
        try:
            for file_path in self.watch_dir.iterdir():
                if self._is_valid_file(file_path):
                    try:
                        stat = file_path.stat()
                        files.append(DetectedFile(
                            path=file_path,
                            filename=file_path.name,
                            extension=file_path.suffix.lower().lstrip('.'),
                            size=stat.st_size,
                            detected_at=datetime.fromtimestamp(stat.st_mtime),
                            is_complete=True
                        ))
                    except Exception:
                        pass
        
        except Exception as e:
            logger.error(f"Error listing files: {e}")
        
        # Sort by modified time (newest first)
        files.sort(key=lambda f: f.detected_at, reverse=True)
        
        return files
    
    def clear_seen(self):
        """Clear the seen files set (will re-detect existing files)."""
        self._seen_files.clear()
        self._pending_files.clear()
        logger.info("Cleared seen files list")
    
    def add_to_seen(self, file_path: Path | str):
        """
        Add a file to the seen set (won't be detected again).
        
        Args:
            file_path: Path to mark as seen
        """
        self._seen_files.add(str(file_path))
    
    def set_extensions(self, extensions: Set[str]):
        """
        Update the set of watched extensions.
        
        Args:
            extensions: New set of extensions (e.g., {'.pdf', '.docx'})
        """
        self.extensions = extensions
        logger.info(f"Updated watched extensions: {extensions}")


class FileWatcherSignals:
    """
    Signal emitter for PyQt integration.
    
    Wraps FileWatcher callbacks into Qt signals for thread-safe UI updates.
    """
    
    def __init__(self):
        """Initialize signal holders."""
        self._new_file_callbacks: List[Callable] = []
    
    def connect_new_file(self, callback: Callable[[DetectedFile], None]):
        """
        Connect a callback to the new file signal.
        
        Args:
            callback: Function to call when new file detected
        """
        self._new_file_callbacks.append(callback)
    
    def emit_new_file(self, detected_file: DetectedFile):
        """
        Emit the new file signal.
        
        Args:
            detected_file: DetectedFile object to emit
        """
        for callback in self._new_file_callbacks:
            try:
                callback(detected_file)
            except Exception as e:
                logger.error(f"Error in new file callback: {e}")
