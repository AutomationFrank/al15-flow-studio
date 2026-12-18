@echo off
rem Release bauen: Handbuch-PDFs, EXE (PyInstaller) und dist\AL15-Flow-Studio-v<Version>.zip
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py -3
%PY% -m pip install -r requirements-build.txt || goto :err
%PY% tools\make_release.py || goto :err
echo.
echo Fertig: ZIP liegt in dist\
pause
goto :eof
:err
echo.
echo Fehler beim Bauen.
pause
exit /b 1
