@ECHO OFF
REM Entrada anterior conservada; prepara y usa el Python local del proyecto.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0windows\run_python.ps1" "%~dp0windows\build.py" %*
EXIT /B %ERRORLEVEL%
