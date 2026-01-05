# Create Desktop Shortcut for Closing Manager
# Run this script once to create/update the shortcut

$ErrorActionPreference = "Stop"

# Paths
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$vbsPath = Join-Path $scriptDir "run_hidden.vbs"
$desktopPath = "C:\Users\mabro\OneDrive\Documents\Desktop"
$shortcutPath = Join-Path $desktopPath "Closing Manager.lnk"

Write-Host "Creating desktop shortcut for Closing Manager..." -ForegroundColor Cyan
Write-Host ""

# Check if VBS launcher exists
if (-not (Test-Path $vbsPath)) {
    Write-Host "ERROR: VBS launcher not found: $vbsPath" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

# Remove existing shortcut if present
if (Test-Path $shortcutPath) {
    Remove-Item $shortcutPath -Force
    Write-Host "Removed existing shortcut" -ForegroundColor Yellow
}

# Create the shortcut
try {
    $WshShell = New-Object -ComObject WScript.Shell
    $Shortcut = $WshShell.CreateShortcut($shortcutPath)
    
    # Set shortcut properties
    # Point to wscript.exe which runs VBS files
    $Shortcut.TargetPath = "wscript.exe"
    $Shortcut.Arguments = "`"$vbsPath`""
    $Shortcut.WorkingDirectory = $scriptDir
    $Shortcut.Description = "MAB Law Closing Manager"
    $Shortcut.WindowStyle = 1  # Normal window (VBS handles hiding)
    
    # Set icon - briefcase icon
    $iconPath = "C:\Windows\System32\shell32.dll"
    if (Test-Path $iconPath) {
        $Shortcut.IconLocation = "$iconPath,165"  # 165 = folder/document icon
    }
    
    $Shortcut.Save()
    
    Write-Host "SUCCESS! Shortcut created at:" -ForegroundColor Green
    Write-Host "  $shortcutPath" -ForegroundColor White
    Write-Host ""
    Write-Host "The shortcut launches via run_hidden.vbs (no console window)." -ForegroundColor Cyan
    
} catch {
    Write-Host "ERROR: Failed to create shortcut" -ForegroundColor Red
    Write-Host $_.Exception.Message -ForegroundColor Red
}

Write-Host ""
Read-Host "Press Enter to close"
