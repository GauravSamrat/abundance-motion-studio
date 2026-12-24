@echo off
cd /d "%~dp0"
start "" "custom_clips\02_copper_current\.venv\Scripts\pythonw.exe" "scripts\studio_app.py" "projects\electronics_ep02.json"
