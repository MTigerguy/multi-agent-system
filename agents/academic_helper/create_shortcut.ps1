# Create Desktop Shortcut for Scribe
# Run this script once to create/update the shortcut

$ErrorActionPreference = "Stop"

# Paths
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$vbsPath = Join-Path $scriptDir "run_hidden.vbs"
$desktopPath = "C:\Users\mabro\OneDrive\Documents\Desktop"
$shortcutPath = Join-Path $desktopPath "Scribe.lnk"
$iconPath = Join-Path $scriptDir "ui\resources\scribe.ico"

Write-Host "Creating desktop shortcut for Scribe..." -ForegroundColor Cyan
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
    $Shortcut.Description = "Scribe - Academic Notes Manager"
    $Shortcut.WindowStyle = 1  # Normal window (VBS handles hiding)
    
    # Set custom icon if available, otherwise use shell32 notepad icon
    if (Test-Path $iconPath) {
        $Shortcut.IconLocation = "$iconPath,0"
        Write-Host "Using custom Scribe icon" -ForegroundColor Cyan
    } else {
        $fallbackIcon = "C:\Windows\System32\shell32.dll"
        $Shortcut.IconLocation = "$fallbackIcon,70"
        Write-Host "Custom icon not found, using default" -ForegroundColor Yellow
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
