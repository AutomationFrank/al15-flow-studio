@echo off
rem AL15 Flow Studio aus dem Quellcode starten (Python 3.8+ mit tkinter, keine weiteren Pakete)
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py -3
for %%f in (AL15FlowStudio_*.py) do (
    %PY% "%%f" %*
    goto :eof
)
echo AL15FlowStudio_*.py nicht gefunden.
pause
