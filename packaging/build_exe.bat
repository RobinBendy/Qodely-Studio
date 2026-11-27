@echo off
setlocal enabledelayedexpansion

echo ==================================================
echo  Qodely Studio — Windows .exe Build (PyInstaller)
echo ==================================================

set "PROJECT_ROOT="
if exist "%~dp0..\pyproject.toml" (
    for %%I in ("%~dp0..") do set "PROJECT_ROOT=%%~fI"
) else if exist "%~dp0pyproject.toml" (
    for %%I in ("%~dp0.") do set "PROJECT_ROOT=%%~fI"
) else if exist "%CD%\pyproject.toml" (
    set "PROJECT_ROOT=%CD%"
)

if not defined PROJECT_ROOT (
    echo.
    echo [FEHLER] Der Qodely-Cheap Projektordner ^(mit pyproject.toml und src\^) wurde nicht gefunden!
    echo.
    echo Hinweis: build_exe.bat und qodely_studio.spec allein reichen zum Bauen nicht aus.
    echo Bitte lade das komplette Projekt ^(z. B. qodely-cheap-project.zip^) herunter,
    echo entpacke es in einen Ordner und starte dort "packaging\build_exe.bat".
    goto :fail
)

cd /d "%PROJECT_ROOT%"
set "QODELY_PROJECT_ROOT=%PROJECT_ROOT%"

set "SPEC_FILE="
if not "%~1"=="" (
    set "SPEC_FILE=%~1"
) else if exist "%PROJECT_ROOT%\packaging\qodely_studio.spec" (
    set "SPEC_FILE=%PROJECT_ROOT%\packaging\qodely_studio.spec"
) else if exist "C:\Users\bendy\Downloads\qodely_studio.spec" (
    set "SPEC_FILE=C:\Users\bendy\Downloads\qodely_studio.spec"
) else if exist "%~dp0qodely_studio.spec" (
    set "SPEC_FILE=%~dp0qodely_studio.spec"
)

if not defined SPEC_FILE (
    echo.
    echo [FEHLER] qodely_studio.spec wurde nicht gefunden.
    echo Erwartet unter "%PROJECT_ROOT%\packaging\qodely_studio.spec" oder "C:\Users\bendy\Downloads\qodely_studio.spec".
    goto :fail
)

echo Verwende Projekt-Ordner: %PROJECT_ROOT%
echo Verwende Spec-Datei:     %SPEC_FILE%
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [FEHLER] Python 3.11+ wurde nicht im PATH gefunden.
    echo Bitte installiere Python von https://www.python.org/downloads/windows/
    echo Wichtig: Beim Installieren den Haken "Add python.exe to PATH" setzen!
    goto :fail
)

if not exist ".venv-build\Scripts\python.exe" (
    echo [1/4] Erstelle saubere Build-Umgebung ^(.venv-build^)...
    python -m venv .venv-build
    if errorlevel 1 (
        echo [FEHLER] Konnte virtuelle Umgebung .venv-build nicht erstellen.
        goto :fail
    )
)

echo [2/4] Installiere Qodely-Cheap inkl. Desktop-UI ^(pywebview^) und PyInstaller...
call ".venv-build\Scripts\activate.bat"
if errorlevel 1 (
    echo [FEHLER] Konnte .venv-build nicht aktivieren.
    goto :fail
)
python -m pip install --upgrade pip
python -m pip install -e ".[build]"
if errorlevel 1 (
    echo [FEHLER] Installation der Abhaengigkeiten fehlgeschlagen ^(Internetverbindung / Python-Version pruefen^).
    goto :fail
)

echo [3/4] Aktualisiere Registry-Dokumentation...
python -m qodely_cheap.cli docs
if errorlevel 1 (
    echo [FEHLER] Registry-Dokumentation konnte nicht aktualisiert werden.
    goto :fail
)

echo [4/4] Baue dist\QodelyStudio.exe...
pyinstaller --clean --noconfirm --distpath "%PROJECT_ROOT%\dist" --workpath "%PROJECT_ROOT%\build" "%SPEC_FILE%"
if errorlevel 1 (
    echo [FEHLER] PyInstaller-Build fehlgeschlagen. Siehe Fehlermeldung oben.
    goto :fail
)

echo.
echo ==================================================
echo  FERTIG! Deine Anwendung liegt hier:
echo  %PROJECT_ROOT%\dist\QodelyStudio.exe
echo ==================================================
pause
exit /b 0

:fail
echo.
echo ==================================================
echo  Build abgebrochen. Siehe [FEHLER] oben.
echo ==================================================
pause
exit /b 1
