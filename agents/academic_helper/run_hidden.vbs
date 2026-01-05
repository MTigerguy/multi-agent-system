' Scribe - Academic Notes Manager Launcher (Hidden Console)
' This script launches the application without showing a console window
' Double-click this file or create a shortcut to it

Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

' Get the directory where this script is located
scriptPath = fso.GetParentFolderName(WScript.ScriptFullName)

' Change to the script directory (important for relative imports)
WshShell.CurrentDirectory = scriptPath

' Launch with pythonw (no console window)
' Use 0 to hide window completely, False to not wait for completion
WshShell.Run "pythonw main.py", 0, False
