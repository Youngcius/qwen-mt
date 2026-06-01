@echo off
setlocal

set "SCRIPT_PATH=%~dp0translator.py"

if not exist "%SCRIPT_PATH%" (
    echo Could not find translator.py next to this launcher.
    exit /b 1
)

if exist "%USERPROFILE%\miniconda3\python.exe" (
    "%USERPROFILE%\miniconda3\python.exe" "%SCRIPT_PATH%" %*
    exit /b %errorlevel%
)

if exist "%LocalAppData%\Programs\Python\Python313\python.exe" (
    "%LocalAppData%\Programs\Python\Python313\python.exe" "%SCRIPT_PATH%" %*
    exit /b %errorlevel%
)

if exist "%LocalAppData%\Programs\Python\Python312\python.exe" (
    "%LocalAppData%\Programs\Python\Python312\python.exe" "%SCRIPT_PATH%" %*
    exit /b %errorlevel%
)

if exist "%LocalAppData%\Programs\Python\Python311\python.exe" (
    "%LocalAppData%\Programs\Python\Python311\python.exe" "%SCRIPT_PATH%" %*
    exit /b %errorlevel%
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%SCRIPT_PATH%" %*
    exit /b %errorlevel%
)

where python >nul 2>nul
if %errorlevel%==0 (
    python "%SCRIPT_PATH%" %*
    exit /b %errorlevel%
)

echo Could not find a usable Python interpreter.
echo Checked Miniconda, common Windows Python installs, py, and python.
exit /b 1
