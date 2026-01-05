"""
Module: main.py
Purpose: Entry point for Closing Manager application
Created: 2025-01-22
Modified: 2025-01-22
Dependencies: PyQt6, ui.main_window

Usage:
    python main.py
    
    Or create a shortcut to this file for desktop launch.

Notes:
    - Sets up logging before any other imports
    - Uses Fusion style for consistent Windows appearance
    - Handles uncaught exceptions gracefully
"""

import sys
import logging
from pathlib import Path
from datetime import datetime

# Ensure data directory exists for logs
data_dir = Path(__file__).parent / "data"
data_dir.mkdir(exist_ok=True)

# Set up logging before other imports
log_file = data_dir / "closing_manager.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


def exception_hook(exc_type, exc_value, exc_traceback):
    """Handle uncaught exceptions."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_traceback)
        return
    
    logger.critical(
        "Uncaught exception",
        exc_info=(exc_type, exc_value, exc_traceback)
    )


def main():
    """Application entry point."""
    logger.info("=" * 50)
    logger.info(f"Closing Manager starting at {datetime.now()}")
    logger.info("=" * 50)
    
    # Set up exception hook
    sys.excepthook = exception_hook
    
    try:
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QFont
        from PyQt6.QtCore import Qt
        from ui.main_window import MainWindow
        
        # Create application
        app = QApplication(sys.argv)
        app.setStyle('Fusion')
        app.setApplicationName("Closing Manager")
        app.setOrganizationName("MAB Law")
        
        # Set larger application-wide font
        font = QFont()
        font.setPointSize(11)  # Larger base font size
        app.setFont(font)
        
        # Create and show main window
        window = MainWindow()
        window.show()
        
        logger.info("Application window displayed")
        
        # Run event loop
        exit_code = app.exec()
        
        logger.info(f"Application exiting with code {exit_code}")
        sys.exit(exit_code)
        
    except ImportError as e:
        logger.critical(f"Failed to import required module: {e}")
        logger.critical("Please install dependencies: pip install -r requirements.txt")
        
        # Show error dialog if possible
        try:
            from PyQt6.QtWidgets import QApplication, QMessageBox
            app = QApplication(sys.argv)
            QMessageBox.critical(
                None,
                "Import Error",
                f"Failed to import required module:\n\n{e}\n\n"
                "Please run: pip install -r requirements.txt"
            )
        except:
            print(f"ERROR: {e}")
            print("Please run: pip install -r requirements.txt")
        
        sys.exit(1)
        
    except Exception as e:
        logger.critical(f"Failed to start application: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
