# Musik-Recorder
# Copyright © by eMBeOeL 2026 – unterstützt von Vibe. Alle Rechte vorbehalten.
# Nicht autorisiertes Kopieren, Verändern oder Weiterverbreiten ist untersagt.
# Installiert eine Startmenue-Verknuepfung fuer den Musik-Recorder.
# Aufruf: install_windows.bat (Doppelklick) oder
#         powershell -ExecutionPolicy Bypass -File install_windows.ps1

$ErrorActionPreference = "Stop"

$appDir = Split-Path -Parent $PSScriptRoot
$icon = Join-Path $appDir "assets\icon.ico"
$mainPy = Join-Path $appDir "main.py"

$pythonw = $null
$venvPythonw = Join-Path $appDir "venv\Scripts\pythonw.exe"
if (Test-Path $venvPythonw) {
    $pythonw = $venvPythonw
} else {
    $cmd = Get-Command pythonw.exe -ErrorAction SilentlyContinue
    if ($cmd) { $pythonw = $cmd.Source }
}
if (-not $pythonw) {
    $pythonExe = (Get-Command python.exe -ErrorAction Stop).Source
    $pythonw = $pythonExe -replace 'python\.exe$', 'pythonw.exe'
}

$programs = [Environment]::GetFolderPath('Programs')
$lnkPath = Join-Path $programs "Musik-Recorder.lnk"

$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut($lnkPath)
$lnk.TargetPath = $pythonw
$lnk.Arguments = "`"$mainPy`""
$lnk.WorkingDirectory = $appDir
$lnk.IconLocation = "$icon,0"
$lnk.Description = "Musik-Recorder - Soundkarten-Aufnahme mit Wartemodus"
$lnk.Save()

Write-Host "Verknuepfung erstellt: $lnkPath"
Write-Host "Programm: $pythonw $mainPy"
Write-Host "Tipp: Zum Anheften an die Taskleiste Startmenue oeffnen,"
Write-Host "      Musik-Recorder suchen, Rechtsklick -> An Taskleiste anheften."
