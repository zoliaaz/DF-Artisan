@echo off
setlocal EnableExtensions
rem ============================================================
rem  Desinstalle DF artisan (aussi lance par Windows : Parametres >
rem  Applications > Applications installees > DF artisan)
rem  Vos donnees (dossier "donnees") sont gardees, sauf si vous
rem  demandez de les effacer. Python installe sur le PC n'est pas
rem  enleve (il peut servir a autre chose).
rem ============================================================
rem (aucun chemin entre guillemets n'est passe en parametre : cmd enleverait des guillemets
rem  et Windows repondrait "La syntaxe du nom de fichier... est incorrecte" ; le dossier
rem  est note dans un fichier a la place)
set "ECHANGE=%PUBLIC%\dfartisan_desinstallation.tmp"
rem --- relance avec les droits administrateur : dossier et choix notes avant
rem (pas de blocs entre parentheses autour des chemins : Program Files (x86) les casserait)
if /i not "%~1"=="/eleve" goto :pas_eleve
set /p DEST=<"%ECHANGE%"
for /f "usebackq skip=1 delims=" %%x in ("%ECHANGE%") do set "DONNEES=%%x"
del "%ECHANGE%" >nul 2>&1
goto :effacer
:pas_eleve
rem --- on travaille depuis une copie dans %TEMP% (ce fichier est dans le dossier a effacer)
if /i "%~1"=="/copie" goto :copie
copy /y "%~f0" "%TEMP%\dfartisan_desinstaller.bat" >nul
> "%TEMP%\dfartisan_desinstaller.txt" echo %~dp0
start "Desinstallation de DF artisan" cmd /c ""%TEMP%\dfartisan_desinstaller.bat" /copie"
exit /b
:copie
set /p DEST=<"%TEMP%\dfartisan_desinstaller.txt"
del "%TEMP%\dfartisan_desinstaller.txt" >nul 2>&1
if "%DEST:~-1%"=="\" set "DEST=%DEST:~0,-1%"

echo.
echo Desinstallation de DF artisan
echo    dossier : %DEST%
echo.
if not exist "%DEST%\app\serveur.py" (
  echo DF artisan n'est pas installe dans ce dossier.
  pause
  exit /b
)
choice /c ON /n /m "Desinstaller DF artisan ? (O = oui, N = non) : "
if errorlevel 2 exit /b
set "DONNEES=garder"
echo.
echo Vos devis, factures, clients... sont dans : %DEST%\donnees
choice /c GE /n /m "G = les GARDER (conseille), E = les EFFACER definitivement : "
if errorlevel 2 set "DONNEES=effacer"

rem --- arreter DF artisan s'il tourne (le Python qui execute serveur.py de ce dossier)
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like '*serveur.py*' -and $_.CommandLine -like ('*' + $env:DEST + '*') } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1
timeout /t 2 /nobreak >nul

rem --- dossier dans Program Files : droits administrateur
copy /y nul "%DEST%\.essai_ecriture" >nul 2>&1
if not exist "%DEST%\.essai_ecriture" goto :admin
del "%DEST%\.essai_ecriture" >nul 2>&1
call :effacer
goto :apres
:admin
echo Windows va demander l'autorisation d'effacer le dossier...
> "%ECHANGE%" echo %DEST%
>> "%ECHANGE%" echo %DONNEES%
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '/eleve' -Verb RunAs -Wait"
del "%ECHANGE%" >nul 2>&1
:apres

rem --- raccourcis (Bureau, menu Demarrer), memo de l'installateur, inscription dans Windows (compte de l'utilisateur)
powershell -NoProfile -Command "Remove-Item ([Environment]::GetFolderPath('Desktop')+'\DF artisan.lnk') -ErrorAction SilentlyContinue" >nul 2>&1
powershell -NoProfile -Command "Remove-Item ([Environment]::GetFolderPath('Programs')+'\DF artisan') -Recurse -Force -ErrorAction SilentlyContinue" >nul 2>&1
rmdir /s /q "%LOCALAPPDATA%\DF artisan" >nul 2>&1
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\DFartisan" /f >nul 2>&1

echo.
if exist "%DEST%\app" echo Certains fichiers n'ont pas pu etre effaces : fermez DF artisan puis relancez la desinstallation.
if not exist "%DEST%\app" echo DF artisan est desinstalle.
if not exist "%DEST%\app" if "%DONNEES%"=="garder" echo Vos donnees sont toujours dans : "%DEST%\donnees"
echo.
pause
(goto) 2>nul & del "%~f0"

:effacer
for %%d in (app web python extension-prix grammalecte grammalecte.nouveau tiquettes tiquettes.nouveau) do if exist "%DEST%\%%d" rmdir /s /q "%DEST%\%%d"
for %%f in (lancer.bat lancer.vbs explorer_batifree.bat installer.bat tester.bat README.md HISTORIQUE.md LICENCE.txt port.txt desinstaller.bat) do if exist "%DEST%\%%f" del /f /q "%DEST%\%%f"
if "%DONNEES%"=="effacer" (
  if exist "%DEST%\donnees" rmdir /s /q "%DEST%\donnees"
  del /f /q "%DEST%\emplacement_donnees.txt" >nul 2>&1
)
rem dossier vide : on l'enleve aussi
rmdir "%DEST%" >nul 2>&1
exit /b
