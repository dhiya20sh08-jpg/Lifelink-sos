@echo off
REM One-click start for Windows. Run from the project folder.
if not exist venv (
    python -m venv venv
)
call venv\Scripts\activate
pip install -r requirements.txt
python app.py
