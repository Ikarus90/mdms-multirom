@echo off
rem Mesmo que MDMS.bat, mas com console (mostra mensagens de erro).
cd /d "%~dp0"
set PYTHONNOUSERSITE=1
set PYTHONDONTWRITEBYTECODE=1
"%~dp0python\python.exe" -m mdms %*
pause
