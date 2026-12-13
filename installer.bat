@echo off
setlocal EnableExtensions
rem ============================================================
rem  Installe (ou met a jour) DF artisan (ex-BatiDevis)
rem  - dossier d'installation au choix (par defaut : celui de
rem    l'installation precedente, sinon Program Files\DF artisan)
rem  - copie le programme ; vos donnees (dossier "donnees") ne sont
rem    JAMAIS remplacees ni effacees
rem  - cree un raccourci "DF artisan" sur le Bureau
rem  Peut etre relance sans risque, par exemple pour installer une
rem  nouvelle version.
rem ============================================================
set "ECHANGE=%PUBLIC%\dfartisan_installation.tmp"

rem --- relance avec les droits administrateur (dossier dans Program Files) : dossier et utilisateur notes avant
if /i "%~1"=="/eleve" (
  set /p DEST=<"%ECHANGE%"
  for /f "usebackq skip=1 delims=" %%u in ("%ECHANGE%") do set "UTILISATEUR=%%u"
  del "%ECHANGE%" >nul 2>&1
  call :installer
  exit /b
)

rem --- Python (32 bits, celui qui sait lire Batifree) : installe s'il manque, pour ce compte
call :python
if errorlevel 1 exit /b

set "MEMO=%LOCALAPPDATA%\DF artisan\installation.txt"
set "DEFAUT=%ProgramFiles%\DF artisan"
if exist "C:\BatiDevis\app\serveur.py" set "DEFAUT=C:\BatiDevis"
if exist "%MEMO%" set /p DEFAUT=<"%MEMO%"

echo.
echo Dossier d'installation de DF artisan :
echo    %DEFAUT%
echo.
choice /c OP /n /m "O = installer dans ce dossier, P = choisir un autre dossier : "
set "DEST=%DEFAUT%"
if not errorlevel 2 goto :dossier_choisi
for /f "usebackq delims=" %%d in (`powershell -NoProfile -STA -Command "Add-Type -AssemblyName System.Windows.Forms; $f=New-Object System.Windows.Forms.FolderBrowserDialog; $f.Description='Dossier d''installation de DF artisan'; $f.SelectedPath=$env:DEFAUT; if($f.ShowDialog() -eq 'OK'){$f.SelectedPath}"`) do set "DEST=%%d"
:dossier_choisi
rem dossier Program Files choisi tel quel : on y cree le sous-dossier "DF artisan"
if /i "%DEST%"=="%ProgramFiles%" set "DEST=%ProgramFiles%\DF artisan"
if /i "%DEST%"=="%ProgramFiles(x86)%" set "DEST=%ProgramFiles(x86)%\DF artisan"
if not exist "%LOCALAPPDATA%\DF artisan" mkdir "%LOCALAPPDATA%\DF artisan" >nul 2>&1
> "%MEMO%" echo %DEST%

rem --- le dossier est-il modifiable sans droits administrateur ?
if not exist "%DEST%" mkdir "%DEST%" >nul 2>&1
copy /y nul "%DEST%\.essai_ecriture" >nul 2>&1
set "UTILISATEUR="
if not exist "%DEST%\.essai_ecriture" goto :droits_admin
del "%DEST%\.essai_ecriture" >nul 2>&1
call :installer
goto :fin

:droits_admin
echo Ce dossier demande les droits administrateur : Windows va demander l'autorisation...
> "%ECHANGE%" echo %DEST%
>> "%ECHANGE%" echo %USERDOMAIN%\%USERNAME%
rem (on attend la fin de la copie, puis raccourci et inscription dans Windows avec VOTRE compte)
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '/eleve' -Verb RunAs -Wait"
if not exist "%DEST%\app\serveur.py" (
  echo L'installation n'a pas pu se faire ^(autorisation refusee ?^).
  pause
  exit /b
)
goto :fin

:installer
echo Installation de DF artisan dans %DEST% ...
if not exist "%DEST%" mkdir "%DEST%"

robocopy "%~dp0app" "%DEST%\app" /E /NFL /NDL /NJH /NJS /NP /XD __pycache__ >nul
robocopy "%~dp0web" "%DEST%\web" /E /NFL /NDL /NJH /NJS /NP >nul
if exist "%~dp0python\python.exe" robocopy "%~dp0python" "%DEST%\python" /E /NFL /NDL /NJH /NJS /NP /XD __pycache__ >nul
robocopy "%~dp0extension-prix" "%DEST%\extension-prix" /E /NFL /NDL /NJH /NJS /NP >nul
copy /Y "%~dp0lancer.bat" "%DEST%\" >nul
copy /Y "%~dp0lancer.vbs" "%DEST%\" >nul
copy /Y "%~dp0explorer_batifree.bat" "%DEST%\" >nul
copy /Y "%~dp0README.md" "%DEST%\" >nul
if exist "%~dp0HISTORIQUE.md" copy /Y "%~dp0HISTORIQUE.md" "%DEST%\" >nul
copy /Y "%~dp0LICENCE.txt" "%DEST%\" >nul
copy /Y "%~dp0desinstaller.bat" "%DEST%\" >nul
if not exist "%DEST%\donnees" mkdir "%DEST%\donnees"
rem (anciennes versions : Tiquettes pour DF artisan n'est plus utilise)
if exist "%DEST%\tiquettes" rmdir /s /q "%DEST%\tiquettes"
if exist "%DEST%\tiquettes.nouveau" rmdir /s /q "%DEST%\tiquettes.nouveau"

rem Dossier dans Program Files : votre compte peut y ecrire (donnees, sauvegardes, mises a jour depuis le logiciel)
if defined UTILISATEUR icacls "%DEST%" /grant "%UTILISATEUR%":(OI)(CI)M /T /Q >nul

exit /b 0

:fin
rem Raccourci sur le Bureau
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Remove-Item ([Environment]::GetFolderPath('Desktop')+'\BatiDevis.lnk') -ErrorAction SilentlyContinue;" ^
  "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\DF artisan.lnk');" ^
  "$s.TargetPath='%DEST%\lancer.vbs'; $s.WorkingDirectory='%DEST%'; $s.WindowStyle=7;" ^
  "$s.IconLocation='%DEST%\app\icone.ico'; $s.Save()" >nul 2>&1

rem Menu Demarrer : dossier "DF artisan" avec le logiciel et sa desinstallation
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d=[Environment]::GetFolderPath('Programs')+'\DF artisan'; New-Item -ItemType Directory -Force -Path $d | Out-Null;" ^
  "$w=New-Object -ComObject WScript.Shell;" ^
  "$s=$w.CreateShortcut($d+'\DF artisan.lnk'); $s.TargetPath='%DEST%\lancer.vbs'; $s.WorkingDirectory='%DEST%'; $s.WindowStyle=7; $s.IconLocation='%DEST%\app\icone.ico'; $s.Save();" ^
  "$s=$w.CreateShortcut($d+'\D'+[char]0xE9+'sinstaller DF artisan.lnk'); $s.TargetPath='%DEST%\desinstaller.bat'; $s.WorkingDirectory='%DEST%'; $s.IconLocation='%SystemRoot%\System32\shell32.dll,31'; $s.Save()" >nul 2>&1

rem Inscription dans Windows (Parametres > Applications > Applications installees) : pour desinstaller
set "VERSION="
for /f "tokens=2 delims==" %%v in ('findstr /b /c:"VERSION = " "%DEST%\app\serveur.py"') do set "VERSION=%%~v"
set "VERSION=%VERSION: =%"
set "VERSION=%VERSION:"=%"
set "CLE=HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\DFartisan"
reg add "%CLE%" /v DisplayName /d "DF artisan" /f >nul
reg add "%CLE%" /v DisplayVersion /d "%VERSION%" /f >nul
reg add "%CLE%" /v Publisher /d "DF artisan" /f >nul
reg add "%CLE%" /v InstallLocation /d "%DEST%" /f >nul
reg add "%CLE%" /v DisplayIcon /d "%DEST%\app\icone.ico" /f >nul
reg add "%CLE%" /v UninstallString /d "\"%DEST%\desinstaller.bat\"" /f >nul
reg add "%CLE%" /v NoModify /t REG_DWORD /d 1 /f >nul
reg add "%CLE%" /v NoRepair /t REG_DWORD /d 1 /f >nul
set "TAILLE=30000"
if exist "%DEST%\python\python.exe" set "TAILLE=80000"
reg add "%CLE%" /v EstimatedSize /t REG_DWORD /d %TAILLE% /f >nul

echo.
echo Termine. Lancez DF artisan avec le raccourci "DF artisan" du Bureau
echo (ou %DEST%\lancer.bat).
echo Vos donnees sont dans : %DEST%\donnees
echo Pour desinstaller : Parametres de Windows ^> Applications ^> Applications installees ^> DF artisan
echo (ou %DEST%\desinstaller.bat).
echo.
pause
exit /b

rem ============================================================
rem  Python : deja la (py -3-32 ou py -3), sinon telecharge depuis
rem  python.org et installe sans question pour ce compte (32 bits,
rem  avec tkinter), puis le module pyodbc (lecture de Batifree)
rem ============================================================
:python
set "PY="
rem version autonome : Python est livre dans le dossier "python" (rien a telecharger)
if exist "%~dp0python\python.exe" exit /b 0
py -3-32 -c "import tkinter" >nul 2>&1 && set "PY=py -3-32"
if not defined PY py -3 -c "import tkinter" >nul 2>&1 && set "PY=py -3"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313-32\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python313-32\python.exe""
if defined PY goto :pyodbc
echo.
echo Python n'est pas installe : telechargement de Python 3.13 (32 bits, environ 27 Mo) depuis python.org...
set "PYINST=%TEMP%\python-3.13.17.exe"
powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; try { Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.13.17/python-3.13.17.exe' -OutFile $env:PYINST } catch { exit 1 }"
if not exist "%PYINST%" goto :python_echec
echo Installation de Python (une minute environ)...
"%PYINST%" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=1 InstallLauncherAllUsers=0 Include_test=0 Include_doc=0 Shortcuts=0
del "%PYINST%" >nul 2>&1
set "PY="%LOCALAPPDATA%\Programs\Python\Python313-32\python.exe""
if not exist "%LOCALAPPDATA%\Programs\Python\Python313-32\python.exe" goto :python_echec
:pyodbc
rem Module pour lire Batifree (environ 300 Ko ; deja installe si l'extension prix marche)
%PY% -c "import pyodbc" >nul 2>&1 && exit /b 0
echo Installation du module pyodbc (lecture des fichiers Batifree)...
%PY% -m pip install --disable-pip-version-check --find-links "%~dp0dependances" pyodbc >nul 2>&1
%PY% -c "import pyodbc" >nul 2>&1 || echo (pyodbc non installe : la reprise des donnees Batifree ne marchera pas ; le reste oui)
exit /b 0
:python_echec
echo.
echo Python n'a pas pu etre telecharge ou installe (pas d'internet ?).
echo Installez Python depuis https://www.python.org (version Windows 32 bits, case "Add python.exe to PATH" cochee),
echo puis relancez installer.bat.
echo.
pause
exit /b 1
