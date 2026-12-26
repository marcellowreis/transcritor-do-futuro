@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
  start "" pyw "Transcritor do Futuro.pyw"
) else (
  start "" pythonw "Transcritor do Futuro.pyw"
)
