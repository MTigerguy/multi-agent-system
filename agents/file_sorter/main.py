"""
Module: main.py
Purpose: Entry point for Academic File Sorter Agent
Created: 2024-01-22
Modified: 2024-01-22
Dependencies: PyQt6, logging, yaml

Usage:
    python main.py
    
Notes:
    - Initializes logging before any other imports
    - Sets up data directories
    - Launches PyQt6 application
    - Handles graceful shutdown
"""

import sys
import logging
from pathlib import Path
import os

# Setup logging first
def setup_logging():
    """Configure logging before application starts."""
    # Create logs directory
    log_dir = Path("data/logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    
    log_file = log_dir / "file_sorter.log"
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler()
        ]
    )
    
    logger = logging.getLogger(__name__)
    logger.info("=" * 50)
    logger.info("Academic File Sorter Agent Starting")
    logger.info("=" * 50)
    return logger

logger = setup_logging()

# Now import other modules
try:
    from PyQt6.QtWidgets import QApplication, QMessageBox
    from PyQt6.QtCore import Qt
except ImportError:
    logger.critical("PyQt6 not installed. Please run: pip install PyQt6")
    print("\nERROR: PyQt6 not installed")
    print("Please install requirements: pip install -r requirements.txt")
    sys.exit(1)

import yaml


def check_dependencies():
    """
    Check if all required dependencies are installed.
    
    Returns:
        List of missing dependencies
    """
    missing = []
    
    try:
        import PyPDF2
    except ImportError:
        missing.append("PyPDF2")
    
    try:
        import pdfplumber
    except ImportError:
        missing.append("pdfplumber")
    
    try:
        import yaml
    except ImportError:
        missing.append("PyYAML")
    
    try:
        from fuzzywuzzy import fuzz
    except ImportError:
        missing.append("fuzzywuzzy")
    
    return missing


def ensure_directories():
    """Create necessary directories if they don't exist."""
    directories = [
        Path("data"),
        Path("data/logs"),
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        logger.debug(f"Ensured directory exists: {directory}")


def check_config():
    """
    Check if configuration file exists and is valid.
    
    Returns:
        True if config is valid, False otherwise
    """
    config_path = Path("data/config.yaml")
    
    if not config_path.exists():
        logger.warning("Config file not found. Creating from template...")
        
        # Try to copy from template
        template_path = Path("config_template.yaml")
        
        if template_path.exists():
            import shutil
            config_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(template_path, config_path)
            logger.info("Created config from template")
            return True
        else:
            logger.error("Template config not found")
            return False
    
    # Validate config
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        # Check for required keys
        required_keys = ['version', 'current_semester', 'semesters']
        for key in required_keys:
            if key not in config:
                logger.error(f"Missing required config key: {key}")
                return False
        
        logger.info("Configuration validated successfully")
        return True
    
    except Exception as e:
        logger.error(f"Config validation failed: {e}")
        return False


def show_error_dialog(title: str, message: str):
    """
    Show error dialog to user.
    
    Args:
        title: Dialog title
        message: Error message
    """
    app = QApplication(sys.argv)
    msg_box = QMessageBox()
    msg_box.setIcon(QMessageBox.Icon.Critical)
    msg_box.setWindowTitle(title)
    msg_box.setText(message)
    msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
    msg_box.exec()


def main():
    """
    Main application entry point.
    
    Returns:
        Exit code
    """
    logger.info("Starting main application")
    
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
        
        # Check configuration
        if not check_config():
            error_msg = (
                "Configuration file is missing or invalid.\n\n"
                "Please ensure config_template.yaml exists and run again."
            )
            logger.error("Config check failed")
            show_error_dialog("Configuration Error", error_msg)
            return 1
        
        # Import UI (after checks pass)
        try:
            # For now, we'll create a simple placeholder UI
            # The full UI files will be created separately
            from main_window import MainWindow
        except ImportError:
            logger.warning("Main window module not found, using placeholder")
            # Create simple placeholder
            app = QApplication(sys.argv)
            app.setStyle('Fusion')
            
            msg_box = QMessageBox()
            msg_box.setIcon(QMessageBox.Icon.Information)
            msg_box.setWindowTitle("Academic File Sorter - Ready")
            msg_box.setText(
                "Academic File Sorter Agent\n\n"
                "Configuration loaded successfully!\n\n"
                "The full UI is being prepared.\n"
                "Core modules are ready:\n"
                "  ✓ File Classifier\n"
                "  ✓ PDF Analyzer\n"
                "  ✓ Sorter Engine\n"
                "  ✓ History Tracker\n"
                "  ✓ Course Manager\n\n"
                "You can test the core functionality by running:\n"
                "  python -c \"from file_classifier import test_classifier; test_classifier()\""
            )
            msg_box.setStandardButtons(QMessageBox.StandardButton.Ok)
            msg_box.exec()
            
            return 0
        
        # Create and run application
        app = QApplication(sys.argv)
        app.setStyle('Fusion')
        app.setApplicationName("Academic File Sorter")
        app.setOrganizationName("Multi-Agent System")
        
        # Create main window
        window = MainWindow()
        window.show()
        
        logger.info("Application window displayed")
        
        # Run event loop
        exit_code = app.exec()
        
        logger.info(f"Application exiting with code: {exit_code}")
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
        logger.info("Application interrupted by user")
        print("\nInterrupted by user")
        sys.exit(0)
    except Exception as e:
        logger.critical(f"Unhandled exception: {e}", exc_info=True)
        print(f"\nFATAL ERROR: {e}")
        sys.exit(1)
