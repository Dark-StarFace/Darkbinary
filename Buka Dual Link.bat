@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if %ERRORLEVEL%==0 (
  set "PY=py -3"
) else (
  set "PY=python"
)

%PY% -c "import customtkinter" 1>nul 2>nul
if errorlevel 1 (
  echo Menginstal dependensi...
  %PY% -m pip install -r "%~dp0requirements.txt"
  if errorlevel 1 (
    echo Gagal install requirements.
    pause
    exit /b 1
  )
)

echo Menjalankan Dual Link...
echo Tip: untuk ubah ISP utama, jalankan bat ini sebagai Administrator.
%PY% "%~dp0app\main.py"
if errorlevel 1 pause
endlocal
