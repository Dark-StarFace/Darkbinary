@echo off
setlocal
cd /d "%~dp0.."

where py >nul 2>&1
if %ERRORLEVEL%==0 (set "PY=py -3") else (set "PY=python")

if exist "%~dp0..\dist\Darkbinary\Darkbinary.exe" (
  start "" "%~dp0..\dist\Darkbinary\Darkbinary.exe"
  exit /b 0
)

%PY% -c "import customtkinter" 1>nul 2>nul
if errorlevel 1 (
  echo Menginstal dependensi...
  %PY% -m pip install -r "%~dp0..\requirements.txt"
)

echo Menjalankan Darkbinary (dev)...
%PY% "%~dp0..\darkbinary_app.py"
if errorlevel 1 pause
endlocal
