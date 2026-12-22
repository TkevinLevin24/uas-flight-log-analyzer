@echo off
cd /d "%~dp0"
python -m uas_analyzer demo
if errorlevel 1 goto failure
python -m uas_analyzer analyze data/demo_flights.csv --out output --label "Synthetic demo"
if errorlevel 1 goto failure
start "" "%~dp0output\dashboard.html"
exit /b 0
:failure
echo Could not generate the demo. Check that Python 3.10+ is installed.
pause
exit /b 1
