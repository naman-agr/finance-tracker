@echo off
rem For Windows. Double-click to open the app. The first time, it also installs what the app needs.
setlocal
cd /d "%~dp0"
set "URL=http://localhost:8765"

rem Already running? Just show it.
curl -s -m 2 %URL%/_stcore/health >nul 2>&1
if not errorlevel 1 (
  start "" %URL%
  exit /b 0
)

if exist ".venv\Scripts\python.exe" goto packages

call :find_python
if defined PY goto set_up
echo This app needs Python, a free program that isn't on this computer yet.
choice /c YN /m "Install it now"
if errorlevel 2 goto no_python
winget install --exact --id Python.Python.3.13 --source winget --scope user
call :find_python
if not defined PY goto no_python

:set_up
echo Setting up for the first time. This takes a few minutes...
%PY% -m venv .venv
if errorlevel 1 goto failed

:packages
rem Install packages the first time, and again whenever requirements.txt changes.
if not exist .venv\installed.txt goto install
fc /b requirements.txt .venv\installed.txt >nul 2>&1
if not errorlevel 1 goto run

:install
echo Installing what the app needs...
.venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
copy /y requirements.txt .venv\installed.txt >nul

:run
echo Finance Tracker is open in your browser. Close this window to quit it.
.venv\Scripts\python.exe -m streamlit run app.py
if errorlevel 1 goto failed
exit /b 0

:find_python
set "PY="
for %%V in (3.13 3.12 3.14 3.11 3.10) do call :try_python %%V
if defined PY exit /b 0
set "LOCAL_PY=%LocalAppData%\Programs\Python\Python313\python.exe"
if exist "%LOCAL_PY%" set PY="%LOCAL_PY%"
exit /b 0

:try_python
if defined PY exit /b 0
py -%1 -c "import venv, ensurepip" >nul 2>&1
if not errorlevel 1 set "PY=py -%1"
exit /b 0

:no_python
echo.
echo Install Python 3.13 from https://www.python.org/downloads/ and then open this again.
pause
exit /b 1

:failed
echo.
echo Something went wrong. The message above says what. Check your internet connection and try again.
pause
exit /b 1
