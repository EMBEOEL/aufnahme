@echo off
rem Startet den Installer fuer die Startmenue-Verknuepfung.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install_windows.ps1"
pause
