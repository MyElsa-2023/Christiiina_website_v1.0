@echo off
setlocal
chcp 65001 >nul
set "ROOT=%~dp0"
set "PYEXE="

if exist "%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" set "PYEXE=%USERPROFILE%\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
if defined PYEXE goto run_bundled

where py >nul 2>nul
if not errorlevel 1 goto run_py

where python >nul 2>nul
if not errorlevel 1 goto run_python

echo Python 3.9+ was not found. Install Python or run this from DeepSeek Harness.
pause
exit /b 1

:run_bundled
"%PYEXE%" "%ROOT%site.py" preview --port 4173 --open
goto end

:run_py
py -3 "%ROOT%site.py" preview --port 4173 --open
goto end

:run_python
python "%ROOT%site.py" preview --port 4173 --open

:end
if errorlevel 1 pause
