@echo off
rem Abre o MDMS sem janela de console. Se nada abrir, use MDMS-console.bat para ver os erros.
cd /d "%~dp0"
set PYTHONNOUSERSITE=1
set PYTHONDONTWRITEBYTECODE=1
start "" "%~dp0python\pythonw.exe" -m mdms %*
