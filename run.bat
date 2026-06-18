@echo off
setlocal EnableDelayedExpansion

set "KIT_ROOT=%~dp0"
set "PYTHON=%KIT_ROOT%python\python.exe"
set "SCRIPTS=%KIT_ROOT%kit\scripts"
set "DATA_DIR=%KIT_ROOT%data"
set "OUTPUT_DIR=%KIT_ROOT%reports"

if not exist "%PYTHON%" (
    echo ERROR: Portable Python not found at %PYTHON%
    echo Run build_kit.ps1 first to create the portable environment.
    pause
    exit /b 1
)

set "PYTHONPATH=%KIT_ROOT%kit;%SCRIPTS%;%PYTHONPATH%"
set "PYTHONUNBUFFERED=1"
set "PYTHONIOENCODING=utf-8"

if "%~1"=="--smoke" (
    echo NIDS smoke test starting...
    "%PYTHON%" "%SCRIPTS%\onsite_validate.py" --smoke --output "%OUTPUT_DIR%"
    set "EXIT_CODE=!ERRORLEVEL!"
    echo.
    echo Finished with exit code !EXIT_CODE!
    pause
    exit /b !EXIT_CODE!
)

if "%~1"=="--help" (
    "%PYTHON%" "%SCRIPTS%\onsite_validate.py" --help
    pause
    exit /b 0
)

set "EXTRA_ARGS=%*"
if "%EXTRA_ARGS%"=="" set "EXTRA_ARGS=--data-dir "%DATA_DIR%" --output "%OUTPUT_DIR%" --tier auto"

echo NIDS validation starting...
"%PYTHON%" "%SCRIPTS%\onsite_validate.py" %EXTRA_ARGS%
set "EXIT_CODE=!ERRORLEVEL!"
echo.
echo Finished with exit code !EXIT_CODE!
pause
exit /b !EXIT_CODE!
