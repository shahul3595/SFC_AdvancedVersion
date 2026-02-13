@echo off

REM Go to the project root (where this .bat file lives)
cd /d "%~dp0"

REM Activate the virtual environment
call venv\Scripts\activate

REM Run the Python script
python scripts\generate_full_rule_verification.py

REM Optional: keep the window open
pause
