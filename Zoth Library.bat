@echo off
rem First run sets up a private Python environment next to this file; later runs just open the app.
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" goto run
echo Setting up Zoth Library (first run only, about 200 MB)...
python -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r library\requirements.txt || goto fail
:run
start "" ".venv\Scripts\pythonw.exe" library\app.py %*
exit /b
:fail
echo Setup failed. Install Python 3 from python.org, then delete the .venv folder and try again.
pause
