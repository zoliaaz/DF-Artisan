"""Génère API.md (documentation de l'API de DF artisan) en lisant les @route de app/parties/*.py.

    python tests/doc_api.py        (réécrit API.md à la racine du projet)

Pour chaque route : méthode, chemin, description (docstring de la fonction, ou commentaire juste au-dessus),
champs lus dans le corps JSON (corps.get("x") / corps["x"]) et dans l'adresse (q.get("x")).
Le test test_fichiers.test_doc_api_a_jour vérifie que le fichier est à jour.
"""

import ast
import os
import re

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
PARTIES = os.path.join(RACINE, "app", "parties")
SORTIE = os.path.join(RACINE, "API.md")

ENTETE = """# API de DF artisan

> Fichier généré par `python tests/doc_api.py` à partir du code (`app/parties/*.py`) : ne pas le modifier à la main.

DF artisan est un petit serveur web local : l'interface (navigateur) parle au serveur Python par cette API JSON.
Elle sert à l'interface elle-même ; elle peut aussi servir à des scripts personnels ou à l'extension de navigateur,
mais **elle n'est pas figée** : elle évolue avec le logiciel.

## Règles communes

- Adresse : `http://127.0.0.1:<port>` (port affiché au lancement, 8765 par défaut, noté dans `port.txt`).
  Le serveur n'écoute que sur ce PC (127.0.0.1) et refuse les requêtes dont l'en-tête `Host` n'est pas `localhost` ou `127.0.0.1`.
- Données envoyées et reçues en JSON (UTF-8). Les champs du corps sont listés pour chaque route quand le code les lit
  directement ; les fiches complètes (devis, client…) ont les mêmes champs que ce que renvoie la lecture.
- Toute requête autre que `GET` doit porter l'en-tête **`X-BatiDevis: 1`** (protection contre les pages web
  extérieures qui voudraient écrire dans DF artisan) ; sinon : `403`.
- Si DF artisan est protégé par mot de passe : `401` avec `{"verrou": true}` tant qu'on n'est pas connecté
  (`POST /api/securite/connexion`, cookie `dfa_session`).
- Erreurs : code `400` (ou autre) et `{"erreur": "message lisible"}`.
- `{id}` dans un chemin : identifiant numérique.

"""


def _texte(n):
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


def _chemin(motif):
    m = motif
    m = re.sub(r"\(\\d\+\)", "{id}", m)
    m = re.sub(r"\(\?P<(\w+)>[^)]*\)", r"{\1}", m)
    m = re.sub(r"\(\[\^/\]\+\)", "{valeur}", m)
    m = re.sub(r"\((\w+(\|\w+)+)\)", r"{\1}", m)
    m = m.replace("\\.", ".").replace("\\-", "-").replace("/?", "/")
    return m


def _champs(fn, nom):
    vus = []
    for n in ast.walk(fn):
        cle = None
        if (
            isinstance(n, ast.Call)
            and isinstance(n.func, ast.Attribute)
            and n.func.attr == "get"
            and isinstance(n.func.value, ast.Name)
            and n.func.value.id == nom
            and n.args
        ):
            cle = _texte(n.args[0])
        elif isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == nom:
            cle = _texte(n.slice)
        if cle and cle not in vus:
            vus.append(cle)
    return vus


def _commentaire_avant(lignes, num):
    """lignes de commentaire juste au-dessus du décorateur (num : n° de ligne 1-based du décorateur)"""
    out = []
    i = num - 2
    while i >= 0 and lignes[i].strip().startswith("#"):
        out.insert(0, lignes[i].strip().lstrip("#").strip())
        i -= 1
    return " ".join(out)


def routes_du_fichier(chemin):
    src = open(chemin, encoding="utf-8").read()
    lignes = src.splitlines()
    arbre = ast.parse(src)
    out = []
    for fn in arbre.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        for d in fn.decorator_list:
            if isinstance(d, ast.Call) and getattr(d.func, "id", "") == "route" and len(d.args) >= 2:
                methode, motif = _texte(d.args[0]), _texte(d.args[1])
                if not methode or not motif:
                    continue
                doc = ast.get_docstring(fn) or _commentaire_avant(lignes, d.lineno) or ""
                # commentaire en tête du corps de la fonction, faute de mieux
                if not doc:
                    j = fn.body[0].lineno - 2
                    while j > fn.lineno - 1 and lignes[j].strip().startswith("#"):
                        j -= 1
                    k = j + 1
                    com = []
                    while k < len(lignes) and lignes[k].strip().startswith("#"):
                        com.append(lignes[k].strip().lstrip("#").strip())
                        k += 1
                    doc = " ".join(com)
                out.append((methode, _chemin(motif), " ".join(doc.split()), _champs(fn, "corps"), _champs(fn, "q")))
    module = ast.get_docstring(arbre) or ""
    return module.strip().splitlines()[0] if module.strip() else "", out


def generer():
    parts = [ENTETE]
    total = 0
    for f in sorted(os.listdir(PARTIES)):
        if not f.endswith(".py"):
            continue
        titre_mod, routes = routes_du_fichier(os.path.join(PARTIES, f))
        if not routes:
            continue
        nom = re.sub(r"^\d+_", "", f[:-3]).replace("_", " ").capitalize()
        parts.append("## %s\n\n" % nom)
        parts.append("`app/parties/%s`%s\n\n" % (f, (" — " + titre_mod) if titre_mod else ""))
        for methode, chemin, doc, corps, q in routes:
            total += 1
            parts.append("### `%s %s`\n\n" % (methode, chemin))
            if not doc:  # pas de description dans le code : déduite de la méthode et du chemin
                ressource = [x for x in chemin.split("/") if x and x != "api" and not x.startswith("{")]
                res = (ressource[-1] if ressource else "").replace("-", " ")
                avec_id = chemin.rstrip("/").endswith("}")
                doc = (
                    "_"
                    + {
                        "GET": ("Lit l'élément (%s)" if avec_id else "Liste ou lit : %s"),
                        "POST": "Crée ou lance : %s",
                        "PUT": "Modifie l'élément (%s)",
                        "DELETE": "Supprime l'élément (%s)",
                    }.get(methode, "%s")
                    % res
                    + "._"
                )
            parts.append(doc + "\n\n")
            if q:
                parts.append("- Paramètres d'adresse : " + ", ".join("`%s`" % x for x in q) + "\n")
            if corps:
                parts.append("- Champs du corps : " + ", ".join("`%s`" % x for x in corps) + "\n")
            if q or corps:
                parts.append("\n")
    parts.insert(1, "%d routes.\n\n" % total)
    return "".join(parts).rstrip() + "\n"


if __name__ == "__main__":
    with open(SORTIE, "w", encoding="utf-8", newline="\n") as s:
        s.write(generer())
    print("API.md écrit.")
