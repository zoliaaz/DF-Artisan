"""Fabrique la version AUTONOME de DF artisan : un zip qui contient son propre Python
(dossier « python »), à installer sur un PC où Python n'est pas installé.

À lancer sous Windows avec un Python 3 32 bits (celui qui lit Batifree), depuis le dossier du projet :
    py -3-32 outils\\preparer_autonome.py
ou en double-cliquant sur outils\\preparer_autonome.bat. Résultat : dist\\DF-artisan-<version>-autonome.zip
(GitHub le fait aussi tout seul à chaque version publiée : .github/workflows/autonome.yml).

Linux : python3 outils/preparer_autonome.py --python <dossier d'un Python « autonome »>
(un Python de python-build-standalone, déplaçable ; celui du système ne l'est pas).
Résultat : dist/DF-artisan-<version>-autonome-linux.tar.gz (GitHub le fait aussi).

Le Python du PC est recopié tel quel (sans ses tests, sa documentation ni ses modules ajoutés),
puis le module pyodbc y est ajouté. Rien n'est installé ni modifié sur le PC.
"""

import os
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORTIE = os.path.join(RACINE, "dist")
NOM = "DF artisan"
# dossiers du Python recopié qui ne servent pas à DF artisan
SANS_PY = {
    "doc",
    "tools",
    "include",
    "libs",
    "scripts",
    "test",
    "tests",
    "idlelib",
    "turtledemo",
    "ensurepip",
    "site-packages",
    "__pycache__",
    "lib2to3",
    "venv",
}
# ce qui n'est pas le programme
SANS_PROJET = {
    "donnees",
    "dist",
    "tests",
    "outils",
    ".github",
    ".git",
    "grammalecte",
    "grammalecte.nouveau",
    "tiquettes",
    "tiquettes.nouveau",
    "presentation",
    "__pycache__",
    "python",
}
FICHIERS_EXCLUS = {"emplacement_donnees.txt", "port.txt"}
FICHIERS_WINDOWS = {"installer.bat", "lancer.bat", "lancer.vbs", "desinstaller.bat", "explorer_batifree.bat"}


def version():
    texte = open(os.path.join(RACINE, "app", "serveur.py"), encoding="utf-8").read()
    return re.search(r'^VERSION = "([^"]+)"', texte, re.M).group(1)


def copier(src, dst, exclus, fichiers_exclus=()):
    def ignorer(dossier, noms):
        return [
            n
            for n in noms
            if n.lower() in exclus or n in fichiers_exclus or (os.path.isdir(os.path.join(dossier, n)) and n.lower() in exclus)
        ]

    shutil.copytree(src, dst, ignore=ignorer)


def linux(python):
    """Version autonome Linux : le Python déplaçable donné (python-build-standalone), sans pyodbc (Batifree = Windows)."""
    exe = os.path.join(python, "bin", "python3")
    if not os.path.isfile(exe):
        sys.exit("Python introuvable : %s" % exe)
    v = version()
    travail = os.path.join(SORTIE, "autonome-linux")
    shutil.rmtree(travail, ignore_errors=True)
    dossier = os.path.join(travail, NOM)
    print("Copie du programme…")
    copier(RACINE, dossier, SANS_PROJET, FICHIERS_EXCLUS | FICHIERS_WINDOWS)
    print("Copie de Python (%s)…" % python)
    copier(python, os.path.join(dossier, "python"), SANS_PY | {"share"}, ())
    subprocess.check_call(
        [os.path.join(dossier, "python", "bin", "python3"), "-c", "import sqlite3, ssl, json; print('Python autonome : OK')"]
    )
    sortie = os.path.join(SORTIE, "DF-artisan-%s-autonome-linux.tar.gz" % v)
    print("Création de %s…" % sortie)
    with tarfile.open(sortie, "w:gz", compresslevel=9) as t:  # (garde les droits d'exécution)
        t.add(dossier, NOM, filter=lambda i: None if "__pycache__" in i.name else i)
    shutil.rmtree(travail, ignore_errors=True)
    print("Terminé : %s (%.0f Mo)" % (sortie, os.path.getsize(sortie) / 1e6))


def main():
    if "--python" in sys.argv:
        return linux(os.path.abspath(sys.argv[sys.argv.index("--python") + 1]))
    if os.name != "nt":
        sys.exit("Sous Linux : python3 outils/preparer_autonome.py --python <dossier d'un Python autonome>.")
    if sys.maxsize > 2**32:
        print("Attention : ce Python est en 64 bits ; la reprise des fichiers Batifree demande un Python 32 bits (py -3-32).")
    try:
        import tkinter  # noqa: F401  (fenêtres de choix de fichier)
    except ImportError:
        sys.exit("Ce Python n'a pas tkinter : installez Python depuis python.org (installateur complet).")
    v = version()
    travail = os.path.join(SORTIE, "autonome")
    shutil.rmtree(travail, ignore_errors=True)
    dossier = os.path.join(travail, NOM)
    print("Copie du programme…")
    copier(RACINE, dossier, SANS_PROJET, FICHIERS_EXCLUS | {"installer.sh", "lancer.sh", "desinstaller.sh"})
    print("Copie de Python (%s)…" % sys.base_prefix)
    copier(sys.base_prefix, os.path.join(dossier, "python"), SANS_PY)
    print("Ajout du module pyodbc…")
    subprocess.check_call(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--no-warn-script-location",
            "--target",
            os.path.join(dossier, "python", "Lib", "site-packages"),
            "pyodbc",
        ]
    )
    # vérification : le Python recopié démarre et trouve ce qu'il faut
    subprocess.check_call(
        [
            os.path.join(dossier, "python", "python.exe"),
            "-c",
            "import sqlite3, tkinter, ssl, json, pyodbc; print('Python autonome : OK')",
        ]
    )
    zip_ = os.path.join(SORTIE, "DF-artisan-%s-autonome.zip" % v)
    print("Création de %s…" % zip_)
    with zipfile.ZipFile(zip_, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, dossiers, fichiers in os.walk(travail):
            dossiers[:] = [d for d in dossiers if d != "__pycache__"]
            for f in fichiers:
                chemin = os.path.join(base, f)
                z.write(chemin, os.path.relpath(chemin, travail))
    shutil.rmtree(travail, ignore_errors=True)
    print("Terminé : %s (%.0f Mo)" % (zip_, os.path.getsize(zip_) / 1e6))


if __name__ == "__main__":
    main()
