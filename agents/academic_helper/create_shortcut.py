"""
Module: create_shortcut.py
Purpose: Create desktop shortcut for Scribe
Created: 2025-01-04

Run this once to create the desktop shortcut.
"""

import os
import sys
from pathlib import Path


def create_desktop_shortcut():
    """Create a desktop shortcut for Scribe using VBScript."""
    
    # Get paths
    app_dir = Path(__file__).parent
    main_py = app_dir / "main.py"
    icon_path = app_dir / "ui" / "resources" / "scribe.ico"
    
    # Fallback icon path
    if not icon_path.exists():
        icon_path = app_dir / "data" / "scribe.ico"
    
    # Get desktop path
    desktop = Path(os.path.expandvars("%USERPROFILE%")) / "Desktop"
    shortcut_path = desktop / "Scribe.lnk"
    
    # Get Python executable
    python_exe = sys.executable
    
    # VBScript to create shortcut
    vbs_content = f'''
Set WshShell = WScript.CreateObject("WScript.Shell")
Set shortcut = WshShell.CreateShortcut("{shortcut_path}")
shortcut.TargetPath = "{python_exe}"
shortcut.Arguments = """{main_py}"""
shortcut.WorkingDirectory = "{app_dir}"
shortcut.IconLocation = "{icon_path}"
shortcut.Description = "Scribe - Academic Notes Manager"
shortcut.Save
WScript.Echo "Shortcut created successfully!"
'''
    
    # Write and execute VBScript
    vbs_path = app_dir / "data" / "create_shortcut.vbs"
    vbs_path.write_text(vbs_content, encoding='utf-8')
    
    # Run VBScript
    os.system(f'cscript //nologo "{vbs_path}"')
    
    # Clean up
    vbs_path.unlink()
    
    print(f"\n✓ Desktop shortcut created: {shortcut_path}")
    print(f"  Target: {python_exe}")
    print(f"  Icon: {icon_path}")
    
    return shortcut_path


def create_batch_launcher():
    """Create a batch file launcher as alternative."""
    
    app_dir = Path(__file__).parent
    main_py = app_dir / "main.py"
    
    batch_content = f'''@echo off
cd /d "{app_dir}"
pythonw "{main_py}"
'''
    
    batch_path = app_dir / "Scribe.bat"
    batch_path.write_text(batch_content, encoding='utf-8')
    
    print(f"✓ Batch launcher created: {batch_path}")
    
    return batch_path


if __name__ == "__main__":
    print("=" * 50)
    print("Scribe - Desktop Shortcut Creator")
    print("=" * 50)
    
    # First, ensure icon exists
    try:
        from create_icon import save_icons
        print("\nGenerating icon...")
        save_icons()
    except Exception as e:
        print(f"Note: Could not generate icon: {e}")
        print("The shortcut will use a default icon.")
    
    # Create shortcut
    print("\nCreating desktop shortcut...")
    try:
        create_desktop_shortcut()
    except Exception as e:
        print(f"Error creating shortcut: {e}")
        print("Creating batch launcher as alternative...")
        create_batch_launcher()
    
    print("\n" + "=" * 50)
    print("Done! You can now launch Scribe from your desktop.")
    print("=" * 50)
