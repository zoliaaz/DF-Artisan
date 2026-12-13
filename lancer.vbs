' DF artisan : lance lancer.bat sans fenetre (raccourci du Bureau)
Set sh = CreateObject("WScript.Shell")
dossier = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
sh.CurrentDirectory = dossier
sh.Run """" & dossier & "\lancer.bat""", 0, False
