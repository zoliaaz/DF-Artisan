# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.
"""Symboles du schéma unifilaire, pictogrammes des étiquettes et symboles du plan, en fichiers .svg : ceux du logiciel
(web/symboles/schema, web/symboles/pictos, web/symboles/plan), remplacés par ceux de l'utilisateur du même nom, rangés avec ses
données (dossier « symboles » : gardés aux mises à jour). Un pictogramme d'un nouveau nom s'ajoute à la liste."""

SYMBOLES_GENRES = ("schema", "pictos", "plan")
SYMBOLE_TAILLE_MAX = 200_000


def dossier_symboles_perso():
    return os.path.join(db.DOSSIER_DONNEES, "symboles")


def _lire_symboles(dossier):
    out = {}
    if not os.path.isdir(dossier):
        return out
    for nom in sorted(os.listdir(dossier)):
        cle, ext = os.path.splitext(nom)
        if ext.lower() != ".svg" or not re.fullmatch(r"[A-Za-z0-9_\-]{1,40}", cle):
            continue
        chemin = os.path.join(dossier, nom)
        try:
            if os.path.getsize(chemin) > SYMBOLE_TAILLE_MAX:
                continue
            with open(chemin, encoding="utf-8", errors="replace") as f:
                out[cle] = f.read()
        except OSError:
            continue
    return out


@route("GET", r"/api/symboles")
def r_symboles(c, corps, q):
    """Les fichiers .svg des symboles : ceux du logiciel, puis ceux de l'utilisateur (qui l'emportent)."""
    out = {"perso": {}}
    for g in SYMBOLES_GENRES:
        out[g] = _lire_symboles(os.path.join(WEB, "symboles", g))
        perso = _lire_symboles(os.path.join(dossier_symboles_perso(), g))
        out[g].update(perso)
        out["perso"][g] = sorted(perso)
    return out


LISEZ_MOI_SYMBOLES = """Vos symboles pour DF artisan
=============================

Déposez ici des fichiers .svg pour remplacer les dessins du logiciel (ce dossier est gardé aux mises à jour) :

- dossier « schema » : les symboles du schéma unifilaire (disjoncteur.svg, inter_differentiel.svg, contacteur.svg…),
  cadre 40 x 60 : le fil arrive en haut au milieu (20, 0) et repart en bas (20, 60) ;
- dossier « pictos » : les pictogrammes des étiquettes (prise.svg, lumiere.svg, four.svg…), cadre 24 x 24.
  Un fichier d'un nouveau nom (ex. spa.svg) ajoute un pictogramme.
- dossier « plan » : les symboles du plan électrique (prise.svg, inter.svg, dcl.svg…), cadre 40 x 40 : le mur est en
  bas (le symbole posé contre un mur a son bas contre le mur). Un nouveau symbole s'ajoute par ⚙ Options > Symboles
  de la liste (« Mes symboles »), pas par ce dossier.

Le nom du fichier = le nom du symbole. Les modèles du logiciel sont dans le dossier du logiciel,
web\\symboles\\schema, web\\symboles\\pictos et web\\symboles\\plan : copiez-en un ici, modifiez-le (Inkscape…), enregistrez.
Le noir est remplacé par la couleur du programme ; un autre cadre (viewBox) est mis à l'échelle.
Pour revenir au dessin du logiciel : supprimez le fichier. Puis Ctrl+F5 dans DF artisan.
"""


@route("POST", r"/api/symboles/ouvrir")
def r_symboles_ouvrir(c, corps, q):
    """Crée le dossier des symboles de l'utilisateur (avec un mode d'emploi) et l'ouvre dans l'explorateur."""
    d = dossier_symboles_perso()
    for g in SYMBOLES_GENRES:
        os.makedirs(os.path.join(d, g), exist_ok=True)
    lisez = os.path.join(d, "LISEZ-MOI.txt")
    # (refait s'il est d'une version d'avant : ex. sans le dossier « plan »)
    try:
        ancien = open(lisez, encoding="utf-8").read()
    except OSError:
        ancien = None
    if ancien is None or ancien.replace("\r\n", "\n") != LISEZ_MOI_SYMBOLES:
        with open(lisez, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(LISEZ_MOI_SYMBOLES)
    ouvrir_fichier(d)
    return {"chemin": d}
