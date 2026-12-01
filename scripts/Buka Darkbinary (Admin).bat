@echo off
:: Elevate Darkbinary.exe (icon UAC = Darkbinary), bukan python.exe
cd /d "%~dp0.."

set "EXE=%~dp0..\dist\Darkbinary\Darkbinary.exe"
if not exist "%EXE%" set "EXE=%~dp0..\dist_build\Darkbinary\Darkbinary.exe"
if exist "%EXE%" (
  for %%I in ("%EXE%") do set "EXEDIR=%%~dpI"
  powershell -NoProfile -Command "Start-Process -FilePath '%EXE%' -WorkingDirectory '%EXEDIR%' -Verb RunAs"
  exit /b 0
)

:: Fallback tanpa exe: elevate bat ini, lalu jalankan python (UAC mungkin icon cmd)
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)

where py >nul 2>&1
if %ERRORLEVEL%==0 (set "PY=py -3") else (set "PY=python")
echo [Darkbinary] Darkbinary.exe belum ada — UAC/dev memakai Python.
echo Bangun exe: powershell -ExecutionPolicy Bypass -File .\scripts\build_release.ps1
%PY% "%~dp0..\darkbinary_app.py"
if errorlevel 1 pause
