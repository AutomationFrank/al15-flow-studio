@echo off
rem Selbsttest ohne Geraet und ohne Oberflaeche (Node.js optional fuer die JavaScript-Stufen)
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py -3
for %%f in (AL15FlowStudio_*.py) do (
    %PY% "%%f" --selftest %*
    goto :done
)
echo AL15FlowStudio_*.py nicht gefunden.
:done
pause
