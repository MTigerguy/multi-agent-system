"""
Module: main.py
Purpose: Entry point for Scribe - Academic Notes Manager
Created: 2025-01-04
Modified: 2025-01-04
Dependencies: PyQt6, core modules

Usage:
    python main.py
    
Notes:
    - Initializes logging before any other imports
    - Sets up data directories
    - Launches PyQt6 application
"""

import sys
import logging
from pathlib import Path


def setup_logging():
    """Configure logging before application starts."""
    log_dir = Path(__file__).parent / "data" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_file = log_dir / "scribe.log"
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file, encoding='utf-8'),
            logging.StreamHandler()
        ]
    )
    
    logger = logging.getLogger(__name__)
    logger.info("=" * 50)
    logger.info("Scribe - Academic Notes Manager Starting")
    logger.info("=" * 50)
    return logger


logger = setup_logging()


def check_dependencies() -> list:
    """Check if all required dependencies are installed."""
    missing = []
    
    try:
        from PyQt6.QtWidgets import QApplication
    except ImportError:
        missing.append("PyQt6")
    
    try:
        import yaml
    except ImportError:
        missing.append("PyYAML")
    
    try:
        import pypdf
    except ImportError:
        missing.append("pypdf")
    
    try:
        import pdfplumber
    except ImportError:
        logger.warning("pdfplumber not installed - some PDF features may be limited")
    
    try:
        import docx
    except ImportError:
        logger.warning("python-docx not installed - Word export unavailable")
    
    try:
        from watchdog.observers import Observer
    except ImportError:
        logger.warning("watchdog not installed - file watching will use polling")
    
    try:
        from PIL import Image
    except ImportError:
        logger.warning("Pillow not installed - icon generation unavailable")
    
    return missing


def ensure_directories():
    """Create necessary directories if they don't exist."""
    base_dir = Path(__file__).parent
    
    directories = [
        base_dir / "data",
        base_dir / "data" / "logs",
        base_dir / "data" / "notes",
        base_dir / "data" / "exports",
        base_dir / "ui" / "resources",
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)


def ensure_icon():
    """Generate icon if it doesn't exist."""
    icon_path = Path(__file__).parent / "ui" / "resources" / "scribe.ico"
    
    if not icon_path.exists():
        try:
            from create_icon import save_icons
            save_icons()
            logger.info("Generated application icon")
        except Exception as e:
            logger.warning(f"Could not generate icon: {e}")


def show_error_dialog(title: str, message: str):
    """Show error dialog to user."""
    try:
        from PyQt6.QtWidgets import QApplication, QMessageBox
        
        app = QApplication(sys.argv)
        msg_box = QMessageBox()
        msg_box.setIcon(QMessageBox.Icon.Critical)
        msg_box.setWindowTitle(title)
        msg_box.setText(message)
        msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg_box.exec()
    except Exception:
        print(f"\nERROR: {title}")
        print(message)


def main() -> int:
    """Main application entry point."""
    logger.info("Starting Scribe")
    
    try:
        # Check dependencies
        missing_deps = check_dependencies()
        if missing_deps:
            error_msg = (
                "Missing required dependencies:\n\n" +
                "\n".join(f"  - {dep}" for dep in missing_deps) +
                "\n\nPlease install: pip install -r requirements.txt"
            )
            logger.error(f"Missing dependencies: {missing_deps}")
            show_error_dialog("Missing Dependencies", error_msg)
            return 1
        
        # Ensure directories exist
        ensure_directories()
        
        # Generate icon if needed
        ensure_icon()
        
        # Import after dependency check
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtGui import QIcon
        from ui.main_window import MainWindow
        
        # Create and run application
        app = QApplication(sys.argv)
        app.setStyle('Fusion')
        app.setApplicationName("Scribe")
        app.setOrganizationName("Multi-Agent System")
        
        # Set app icon
        icon_path = Path(__file__).parent / "ui" / "resources" / "scribe.ico"
        if icon_path.exists():
            app.setWindowIcon(QIcon(str(icon_path)))
        
        # Create main window
        window = MainWindow()
        window.show()
        
        logger.info("Scribe window displayed")
        
        # Run event loop
        exit_code = app.exec()
        
        logger.info(f"Scribe exiting with code: {exit_code}")
        return exit_code
    
    except Exception as e:
        logger.critical(f"Fatal error: {e}", exc_info=True)
        error_msg = f"A fatal error occurred:\n\n{str(e)}\n\nCheck logs for details."
        show_error_dialog("Fatal Error", error_msg)
        return 1


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("Scribe interrupted by user")
        print("\nInterrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"Unhandled exception: {e}", exc_info=True)
        print(f"\nFATAL ERROR: {e}")
        sys.exit(1)
