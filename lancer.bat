@echo off
rem ============================================================
rem  DF artisan : double-cliquez ici pour lancer le logiciel.
rem  DF artisan tourne sans fenetre (icone pres de l'heure) ; il
rem  s'arrete avec le bouton Quitter ou en fermant son onglet.
rem ============================================================
cd /d "%~dp0"

rem 1) version autonome : Python livre avec DF artisan (dossier "python")
if exist "%~dp0python\pythonw.exe" (
  set "PYW="%~dp0python\pythonw.exe""
  goto :demarrer
)
rem 2) Python installe sur le PC, 32 bits de preference (il lit Batifree)
rem pyw = Python sans fenetre noire : DF artisan tourne en arriere-plan (icone pres de l'heure)
set "PY=py -3-32"
set "PYW=pyw -3-32"
py -3-32 -c "import sys" >nul 2>&1 || (set "PY=py -3" & set "PYW=pyw -3")
%PY% -c "import sys" >nul 2>&1 && goto :py_ok
rem 3) Python installe a l'instant par installer.bat (le PATH n'est pas encore a jour)
if exist "%LOCALAPPDATA%\Programs\Python\Python313-32\pythonw.exe" (
  set "PYW="%LOCALAPPDATA%\Programs\Python\Python313-32\pythonw.exe""
  goto :demarrer
)
start "DF artisan" cmd /c "echo Python est introuvable. Relancez installer.bat (il l'installe) ou installez-le depuis python.org. & pause"
exit /b
:py_ok
where pyw >nul 2>&1 || set "PYW=%PY%"
:demarrer

rem DF artisan ouvre lui-meme sa page : dans sa propre fenetre (Edge, mode application) si c'est
rem coche dans Parametres > General, sinon dans Firefox ; deja lance : il ouvre seulement la page
start "" %PYW% "%~dp0app\serveur.py"
