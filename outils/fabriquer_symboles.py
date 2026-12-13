"""Fabrique les fichiers des symboles du schéma (web/symboles/schema/*.svg) d'après web/js/schema_symboles.js, et ceux
des symboles du plan (web/symboles/plan/*.svg) d'après la liste SYMBOLES de web/js/plan.js.

Les fichiers .svg sont ceux que le logiciel charge (et que l'utilisateur peut copier pour les modifier) : ils passent
avant les dessins de schema_symboles.js. Après avoir changé ou ajouté un symbole dans schema_symboles.js, lancez :
    python3 outils/fabriquer_symboles.py
(avec --verifier : dit seulement si des fichiers ne sont plus à jour, sans rien écrire.)
"""

import json
import os
import subprocess
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JS = os.path.join(RACINE, "web", "js", "schema_symboles.js")
DOSSIER = os.path.join(RACINE, "web", "symboles", "schema")

MODELE = """<?xml version="1.0" encoding="UTF-8"?>
<!-- DF artisan — {nom} (symbole du schéma unifilaire, cadre 40 × 60 : le fil arrive en haut au milieu (20, 0) et repart en bas (20, 60)).
     Traits sans remplissage, couleur « currentColor » (noir à l'impression). Épaisseur : celle du programme si aucune n'est donnée. -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 60" width="80" height="120">
<g fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">{dessin}</g>
</svg>
"""


def symboles():
    code = open(JS, encoding="utf-8").read() + "\nprocess.stdout.write(JSON.stringify(SCHEMA_SYMBOLES));"
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


JS_PLAN = os.path.join(RACINE, "web", "js", "plan.js")
DOSSIER_PLAN = os.path.join(RACINE, "web", "symboles", "plan")
MODELE_PLAN = """<?xml version="1.0" encoding="UTF-8"?>
<!-- DF artisan — {nom} (symbole du plan électrique, cadre -20…20 : posé contre un mur, le bas du dessin (y = 20) est
     contre le mur). Couleur « currentColor » (celle du circuit à l'écran, noir à l'impression). -->
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-20 -20 40 40" width="120" height="120">
<g stroke="currentColor" fill="currentColor">{dessin}</g>
</svg>
"""


def symboles_plan():
    """[type, libellé, dessin] de chaque symbole du plan (sans les repères à texte, dessinés d'après leur texte)."""
    s = open(JS_PLAN, encoding="utf-8").read()
    code = s[: s.index("const COMMANDES = [")] + (
        "\nprocess.stdout.write(JSON.stringify(Object.values(SYMB).filter(x => !x.type.startsWith('rep_'))"
        ".map(x => [x.type, x.libelle, x.dessin])));"
    )
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def fichiers():
    out = {
        os.path.join(DOSSIER, cle + ".svg"): MODELE.format(nom=nom, dessin=dessin) for cle, (nom, dessin) in symboles().items()
    }
    for cle, nom, dessin in symboles_plan():
        out[os.path.join(DOSSIER_PLAN, cle + ".svg")] = MODELE_PLAN.format(nom=nom, dessin=dessin)
    return out


def main():
    verifier = "--verifier" in sys.argv
    pas_a_jour = []
    os.makedirs(DOSSIER_PLAN, exist_ok=True)
    for chemin, contenu in fichiers().items():
        cle = os.path.relpath(chemin, os.path.dirname(DOSSIER)).replace(os.sep, "/")
        ancien = open(chemin, encoding="utf-8").read() if os.path.exists(chemin) else None
        if ancien != contenu:
            pas_a_jour.append(cle)
            if not verifier:
                with open(chemin, "w", encoding="utf-8", newline="\n") as f:
                    f.write(contenu)
    if verifier:
        print("à refaire : " + ", ".join(pas_a_jour) if pas_a_jour else "symboles à jour")
        return 1 if pas_a_jour else 0
    print("écrits : " + (", ".join(pas_a_jour) or "aucun (déjà à jour)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
