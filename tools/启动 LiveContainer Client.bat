@echo off
setlocal
where pyw >nul 2>nul
if not errorlevel 1 (
  pyw -3 "%~dp0LiveContainerClient.py"
  exit /b
)
where pythonw >nul 2>nul
if not errorlevel 1 (
  pythonw "%~dp0LiveContainerClient.py"
  exit /b
)
echo Python 3 with Tkinter was not found.
echo Install Python from python.org and enable Tcl/Tk support.
pause
