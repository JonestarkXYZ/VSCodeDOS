@ECHO OFF
REM Entrada anterior conservada; delega en Python compartido.
py -3 "%~dp0windows\build.py" %*
EXIT /B %ERRORLEVEL%
