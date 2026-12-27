@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
where py >nul 2>&1
if not errorlevel 1 (
    py -3.12 -c "import sys" >nul 2>&1
    if not errorlevel 1 (
        py -3.12 scripts\run_local.py %*
    ) else (
        py -3 scripts\run_local.py %*
    )
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo Install Python 3.12 and Node.js 24, then open this file again.
        pause
        exit /b 1
    )
    python scripts\run_local.py %*
)
set POLKA_EXIT=%ERRORLEVEL%
if not "%POLKA_EXIT%"=="0" (
    echo.
    echo Startup failed. Read the message above. Your data was not deleted.
)
pause
exit /b %POLKA_EXIT%
