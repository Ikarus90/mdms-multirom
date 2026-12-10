@echo off
rem Linha de comando:  mdms-cli.bat -o saida.bin jogo1.bin jogo2.bin --cover 1=capa.png
set PYTHONNOUSERSITE=1
set PYTHONDONTWRITEBYTECODE=1
"%~dp0python\python.exe" -m mdms cli %*
