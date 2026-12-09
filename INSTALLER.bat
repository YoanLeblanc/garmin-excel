@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title Installation - Excel vers Garmin

echo.
echo  ============================================
echo     Installation de "Excel vers Garmin"
echo  ============================================
echo.

rem --- 1. Trouver Python (ou l'installer) -----------------------------------
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && python -c "import sys" >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo  Python n'est pas installé : installation automatique en cours...
    echo  ^(une fenêtre Windows peut demander une autorisation : accepte-la^)
    winget install -e --id Python.Python.3.12 --scope user --accept-source-agreements --accept-package-agreements
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
        set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
    ) else (
        echo.
        echo  [ERREUR] Python n'a pas pu être installé automatiquement.
        echo  Installe-le depuis https://www.python.org/downloads/ ^(coche "Add python.exe to PATH"^)
        echo  puis relance INSTALLER.bat.
        pause
        exit /b 1
    )
)
echo  Python trouvé.

rem --- 2. Environnement de l'appli ----------------------------------------
if not exist ".venv\Scripts\python.exe" (
    echo  Préparation de l'appli...
    %PY% -m venv .venv
    if errorlevel 1 (
        echo  [ERREUR] Impossible de préparer l'environnement Python.
        pause
        exit /b 1
    )
)
echo  Téléchargement des composants ^(1 à 2 minutes^)...
".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check --upgrade -r requirements.txt
if errorlevel 1 (
    echo  [ERREUR] Le téléchargement a échoué. Vérifie la connexion Internet et relance.
    pause
    exit /b 1
)

rem --- 3. Vérification rapide -----------------------------------------------
".venv\Scripts\python.exe" -m unittest discover -s tests >nul 2>nul
if errorlevel 1 (
    echo  [ATTENTION] Les tests internes ont échoué : préviens la personne qui t'a donné l'appli.
)

rem --- 4. Raccourci sur le Bureau -----------------------------------------
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d=[Environment]::GetFolderPath('Desktop');" ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Excel vers Garmin.lnk'));" ^
  "$s.TargetPath=(Resolve-Path '.venv\Scripts\pythonw.exe').Path;" ^
  "$s.Arguments='\"' + (Resolve-Path 'lancer.pyw').Path + '\"';" ^
  "$s.WorkingDirectory=(Get-Location).Path;" ^
  "$s.Description='Envoyer des séances Excel vers Garmin Connect';" ^
  "$s.Save()"

echo.
echo  ============================================
echo   Installation terminée !
echo   Double-clique sur "Excel vers Garmin" sur le Bureau.
echo  ============================================
echo.
pause
