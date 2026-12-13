@echo off
rem Fabrique la version autonome (avec son propre Python) : dist\DF-artisan-<version>-autonome.zip
cd /d "%~dp0.."
py -3-32 outils\preparer_autonome.py || py -3 outils\preparer_autonome.py
echo.
pause
