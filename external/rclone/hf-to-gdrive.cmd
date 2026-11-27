@echo off
setlocal
set "PY=C:\Python314\python.exe"
if not exist "%PY%" set "PY=python"
"%PY%" -X utf8 -u "%~dp0hf_to_gdrive.py" %*
