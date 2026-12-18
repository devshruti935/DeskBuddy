@echo off
"%~dp0runtime\pythonw.exe" "%~dp0launch_desktop_buddy.py" %*
exit /b %errorlevel%
