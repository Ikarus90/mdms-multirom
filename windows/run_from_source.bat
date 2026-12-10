@echo off
rem Roda direto do código-fonte (precisa de Python 3.10+ instalado: https://www.python.org/downloads/ ).
rem Cria um ambiente virtual na primeira vez e instala Pillow + numpy.
cd /d "%~dp0.."
if not exist .venv (
  python -m venv .venv || goto :erro
  .venv\Scripts\python -m pip install pillow numpy || goto :erro
)
set PYTHONPATH=%CD%\app
.venv\Scripts\python -m mdms %*
goto :eof
:erro
echo Falhou. Confirme que o Python esta instalado e no PATH.
pause
