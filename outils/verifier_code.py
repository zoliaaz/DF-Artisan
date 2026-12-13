"""Vérification du code de DF artisan (pour les développeurs ; le logiciel n'en a pas besoin).

    python outils/verifier_code.py            # tout vérifier
    python outils/verifier_code.py --corriger # remettre aussi en forme (black, prettier)

Ce qui est vérifié (chaque outil est sauté, avec un message, s'il n'est pas installé) :
  - Python, avec ruff (réglages dans pyproject.toml) : noms inconnus, imports et variables inutiles, erreurs
    probables. Les parties du serveur (app/parties/) partagent un seul espace de noms : elles sont aussi assemblées
    dans l'ordre de app/serveur.py, pour voir les noms définis dans une partie et utilisés dans une autre.
  - JavaScript, avec ESLint (outils/eslint.config.mjs) : les fichiers de web/ chargés par index.html sont assemblés
    dans l'ordre (ils partagent leurs variables globales) ; les messages renvoient au bon fichier et à la bonne ligne.
  - Mise en forme : black (Python) et prettier (JavaScript), réglages dans pyproject.toml et .prettierrc.json.
  - Les tests automatiques : python tests/lancer.py.
Installation des outils : pip install ruff black ; npm install -g eslint prettier
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORRIGER = "--corriger" in sys.argv
problemes = 0


def titre(t):
    print("\n=== " + t)


def lancer(cmd, **k):
    return subprocess.run(cmd, cwd=RACINE, capture_output=True, text=True, encoding="utf-8", errors="replace", **k)


def outil(nom):
    chemin = shutil.which(nom)
    if not chemin:
        print("  (%s n'est pas installé : vérification sautée)" % nom)
    return chemin


def assembler(fichiers, sortie, separateur=""):
    """Assemble des fichiers en un seul ; renvoie la carte [(fichier, première ligne - 1)] pour retrouver l'origine."""
    carte, n, morceaux = [], 0, []
    for f in fichiers:
        with open(os.path.join(RACINE, f), encoding="utf-8") as e:
            t = e.read()
        if not t.endswith("\n"):
            t += "\n"
        t = separateur + t
        carte.append((f, n + separateur.count("\n")))
        morceaux.append(t)
        n += t.count("\n")
    with open(sortie, "w", encoding="utf-8") as s:
        s.write("".join(morceaux))
    return carte


def origine(carte, ligne):
    f, debut = ([c for c in carte if c[1] < ligne] or carte[:1])[-1]
    return "%s:%d" % (f, ligne - debut)


def verifier_python():
    global problemes
    titre("Python (ruff)")
    if not outil("ruff"):
        return
    r = lancer(["ruff", "check", "--output-format", "concise", "."])
    if r.returncode:
        problemes += 1
        print(r.stdout.strip())
    else:
        print("  rien à signaler")
    # le serveur en un seul morceau (parties dans l'ordre de app/serveur.py)
    src = open(os.path.join(RACINE, "app", "serveur.py"), encoding="utf-8").read()
    bloc = src[src.index("PARTIES = [") :]
    parties = ["app/parties/" + p for p in re.findall(r'"(\d\d_\w+\.py)"', bloc[: bloc.index("]")])]
    with tempfile.TemporaryDirectory() as d:
        tout = os.path.join(d, "serveur_assemble.py")
        carte = assembler(["app/serveur.py"] + parties, tout)
        r = lancer(["ruff", "check", "--isolated", "--select", "F401,F811,F821,F841", "--output-format", "concise", tout])
        lignes = []
        for l in r.stdout.splitlines():
            m = re.match(r".*serveur_assemble\.py:(\d+):\d+: (.*)", l)
            # (main est défini dans la dernière partie, appelée par serveur.py)
            if m and "`main`" not in m.group(2):
                lignes.append("  " + origine(carte, int(m.group(1))) + ": " + m.group(2))
        titre("Serveur assemblé (noms entre les parties)")
        if lignes:
            problemes += 1
            print("\n".join(lignes))
        else:
            print("  rien à signaler")


def verifier_js():
    global problemes
    titre("JavaScript (ESLint, fichiers de index.html assemblés)")
    if not outil("eslint"):
        return
    html = open(os.path.join(RACINE, "web", "index.html"), encoding="utf-8").read()
    fichiers = ["web/" + f.split("?")[0] for f in re.findall(r'<script[^>]*src="([^"]+\.js[^"]*)"', html) if "vendor/" not in f]
    with tempfile.TemporaryDirectory(
        dir=os.path.join(RACINE, "outils")
    ) as d:  # (dans le projet : ESLint ignore les fichiers hors de son dossier)
        tout = os.path.join(d, "interface.js")
        carte = assembler(fichiers, tout, ";\n")
        r = lancer(
            ["eslint", "--no-config-lookup", "-c", os.path.join(RACINE, "outils", "eslint.config.mjs"), "-f", "json", tout]
        )
        try:
            messages = json.loads(r.stdout)[0]["messages"]
        except (ValueError, IndexError):
            print(r.stdout + r.stderr)
            problemes += 1
            return
        # (volontaire : réaffecter une valeur à elle-même relance l'affichage d'un cadre ou d'une zone)
        messages = [m for m in messages if m.get("ruleId") != "no-self-assign"]
        for m in messages:
            print("  %s: [%s] %s" % (origine(carte, m.get("line", 1)), m.get("ruleId"), m["message"]))
        if messages:
            problemes += 1
        else:
            print("  rien à signaler")


def verifier_forme():
    global problemes
    titre("Mise en forme (black, prettier)" + (" : correction" if CORRIGER else ""))
    if outil("black"):
        r = lancer(["black", "-q"] + ([] if CORRIGER else ["--check"]) + ["app", "tests", "outils", "extension-prix"])
        if r.returncode:
            problemes += 1
            print("  black : fichiers à remettre en forme (python outils/verifier_code.py --corriger)\n" + r.stderr.strip())
        else:
            print("  Python : en forme")
    prettier = outil("prettier")
    if prettier:
        r = lancer(
            [
                prettier,
                "--write" if CORRIGER else "--check",
                "web/**/*.js",
                "plans-web/*.js",
                "schemas-web/*.js",
                "extension-prix/*.js",
                "outils/*.mjs",
            ]
        )
        if r.returncode:
            problemes += 1
            print(
                "  prettier : fichiers à remettre en forme (python outils/verifier_code.py --corriger)\n"
                + (r.stdout + r.stderr).strip()
            )
        else:
            print("  JavaScript : en forme")


def tests():
    global problemes
    titre("Tests automatiques")
    r = lancer([sys.executable, os.path.join("tests", "lancer.py")])
    print("  " + ((r.stdout + r.stderr).strip().splitlines() or ["?"])[-1])
    if r.returncode:
        print((r.stdout + r.stderr).rstrip())
        problemes += 1


if __name__ == "__main__":
    verifier_python()
    verifier_js()
    verifier_forme()
    if "--sans-tests" not in sys.argv:
        tests()
    print("\n" + ("Tout est en ordre." if not problemes else "%d point(s) à revoir." % problemes))
    sys.exit(1 if problemes else 0)
