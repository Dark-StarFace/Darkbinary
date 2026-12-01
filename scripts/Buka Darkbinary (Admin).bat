@echo off
:: Minta elevasi Administrator lalu buka Darkbinary
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

cd /d "%~dp0.."
if exist "%~dp0..\dist\Darkbinary\Darkbinary.exe" (
  start "" "%~dp0..\dist\Darkbinary\Darkbinary.exe"
  exit /b 0
)

where py >nul 2>&1
if %ERRORLEVEL%==0 (set "PY=py -3") else (set "PY=python")
%PY% "%~dp0..\darkbinary_app.py"
if errorlevel 1 pause
