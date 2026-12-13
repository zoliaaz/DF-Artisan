@echo off
rem Ecrit rapport_batifree.txt : la liste des tables et colonnes de Batifree
rem (lecture seule, rien n'est modifie). C'est ce fichier qu'il faut m'envoyer
rem pour preparer l'import des clients, des ouvrages et des anciens devis.
cd /d "%~dp0"
py -3-32 "%~dp0app\explorer_batifree.py" %*
