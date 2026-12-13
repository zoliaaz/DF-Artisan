# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Familles du catalogue : séparées pour les articles et pour les ouvrages ; « Famille > Sous-famille »
# ---------------------------------------------------------------------------
GENRES_FAMILLE = {"article": ("articles", "familles_articles"), "ouvrage": ("ouvrages", "familles_ouvrages")}


def genre_famille(v):
    if v not in GENRES_FAMILLE:
        raise ErreurUtilisateur("Genre inconnu (article ou ouvrage).")
    return v


@route("GET", r"/api/familles")
def r_familles(c, corps, q):
    g = q.get("genre", "")
    utilisees = api_familles(c, g)
    # familles créées à la main, même encore vides (Catalogue > Familles…)
    vides = []
    for genre in ([g] if g in GENRES_FAMILLE else list(GENRES_FAMILLE)):
        vides += familles_creees(c, genre)
    return sorted(set(utilisees) | set(vides), key=lambda x: x.lower())


def nettoyer_famille(f):
    """« Électricité>Prises » -> « Électricité > Prises » (niveaux séparés par « > »)."""
    return " > ".join(p.strip() for p in str(f or "").split(">") if p.strip())


def familles_creees(c, genre):
    cle = GENRES_FAMILLE[genre][1]
    return [f for f in (lire_parametres(c).get("catalogue", {}).get(cle) or []) if isinstance(f, str) and f.strip()]


def ecrire_familles_creees(c, genre, liste):
    ecrire_parametres(c, {"catalogue": {GENRES_FAMILLE[genre][1]: liste}})


@route("GET", r"/api/familles/arbre")
def r_familles_arbre(c, corps, q):
    """Les familles et sous-familles des articles (ou des ouvrages), avec leur nombre d'éléments (sous-familles comprises)."""
    genre = genre_famille(q.get("genre", ""))
    table = GENRES_FAMILLE[genre][0]
    comptes = {
        r["famille"]: r["n"] for r in c.execute("SELECT famille, COUNT(*) n FROM %s WHERE famille<>'' GROUP BY famille" % table)
    }
    tous = set()
    for f in set(comptes) | set(familles_creees(c, genre)):
        p = f.split(" > ")
        for i in range(len(p)):
            tous.add(" > ".join(p[: i + 1]))
    out = []
    for f in sorted(tous, key=lambda x: x.lower()):
        total = sum(n for g, n in comptes.items() if g == f or g.startswith(f + " > "))
        out.append({"famille": f, "nombre": comptes.get(f, 0), "total": total})
    return out


def remplacer_famille(c, ancien, nouveau, genre):
    """Renomme / déplace une famille et toutes ses sous-familles (articles ou ouvrages, et familles créées)."""
    table = GENRES_FAMILLE[genre][0]
    c.execute("UPDATE %s SET famille=? WHERE famille=?" % table, (nouveau, ancien))
    c.execute(
        "UPDATE %s SET famille=? || substr(famille, ?) WHERE famille LIKE ?" % table, (nouveau, len(ancien) + 1, ancien + " > %")
    )
    liste = []
    for f in familles_creees(c, genre):
        if f == ancien:
            f = nouveau
        elif f.startswith(ancien + " > "):
            f = nouveau + f[len(ancien) :]
        if f and f not in liste:
            liste.append(f)
    ecrire_familles_creees(c, genre, liste)


@route("POST", r"/api/familles/creer")
def r_familles_creer(c, corps, q):
    genre = genre_famille(corps.get("genre"))
    f = nettoyer_famille(corps.get("famille"))
    if not f:
        raise ErreurUtilisateur("Donnez un nom à la famille.")
    liste = familles_creees(c, genre)
    if f not in liste:
        liste.append(f)
    ecrire_familles_creees(c, genre, liste)
    return {"ok": True, "famille": f}


@route("POST", r"/api/familles/appliquer")
def r_familles_appliquer(c, corps, q):
    """Met la même famille à plusieurs articles (ou ouvrages) d'un coup ; famille vide = sans famille."""
    genre = genre_famille(corps.get("genre"))
    ids = [int(i) for i in corps.get("ids") or [] if str(i).isdigit()]
    f = nettoyer_famille(corps.get("famille"))
    for i in ids:
        c.execute("UPDATE %s SET famille=? WHERE id=?" % GENRES_FAMILLE[genre][0], (f, i))
    return {"ok": True, "nombre": len(ids)}


def retenir_operation_famille(c, op):
    """Les renommages et suppressions sont retenus : refaits après une reprise du catalogue Batifree
    (qui remettrait sinon les anciens noms)."""
    ops = list(lire_parametres(c).get("catalogue", {}).get("familles_operations") or [])
    ops.append(op)
    ecrire_parametres(c, {"catalogue": {"familles_operations": ops[-300:]}})


def reappliquer_operations_familles(c):
    for op in lire_parametres(c).get("catalogue", {}).get("familles_operations") or []:
        for genre in ([op["genre"]] if op.get("genre") in GENRES_FAMILLE else list(GENRES_FAMILLE)):
            try:
                if op.get("op") == "renommer":
                    remplacer_famille(c, op["ancien"], op["nouveau"], genre)
                elif op.get("op") == "supprimer":
                    supprimer_famille(c, op["famille"], genre)
            except Exception:
                pass


@route("POST", r"/api/familles/renommer")
def r_familles_renommer(c, corps, q):
    genre = genre_famille(corps.get("genre"))
    ancien, nouveau = nettoyer_famille(corps.get("ancien")), nettoyer_famille(corps.get("nouveau"))
    if not ancien or not nouveau:
        raise ErreurUtilisateur("Nom de famille manquant.")
    if nouveau == ancien or nouveau.startswith(ancien + " > "):
        raise ErreurUtilisateur("Une famille ne peut pas devenir sa propre sous-famille.")
    remplacer_famille(c, ancien, nouveau, genre)
    retenir_operation_famille(c, {"op": "renommer", "genre": genre, "ancien": ancien, "nouveau": nouveau})
    return {"ok": True}


@route("POST", r"/api/familles/supprimer")
def r_familles_supprimer(c, corps, q):
    """Supprime une famille : ses éléments passent dans la famille du dessus (ou sans famille),
    ses sous-familles remontent d'un niveau."""
    genre = genre_famille(corps.get("genre"))
    f = nettoyer_famille(corps.get("famille"))
    if not f:
        raise ErreurUtilisateur("Famille manquante.")
    supprimer_famille(c, f, genre)
    retenir_operation_famille(c, {"op": "supprimer", "genre": genre, "famille": f})
    return {"ok": True}


def supprimer_famille(c, f, genre):
    table = GENRES_FAMILLE[genre][0]
    parent = " > ".join(f.split(" > ")[:-1])
    c.execute("UPDATE %s SET famille=? WHERE famille=?" % table, (parent, f))
    # sous-familles : « A > B > C », on supprime B -> « A > C »
    for r in c.execute("SELECT id, famille FROM %s WHERE famille LIKE ?" % table, (f + " > %",)).fetchall():
        reste = r["famille"][len(f) + 3 :]
        c.execute("UPDATE %s SET famille=? WHERE id=?" % table, ((parent + " > " + reste) if parent else reste, r["id"]))
    liste = []
    for g in familles_creees(c, genre):
        if g == f:
            continue
        if g.startswith(f + " > "):
            g = (parent + " > " + g[len(f) + 3 :]) if parent else g[len(f) + 3 :]
        if g and g not in liste:
            liste.append(g)
    ecrire_familles_creees(c, genre, liste)


@route("POST", r"/api/import/batifree")
def r_import(c, corps, q):
    cat = params_courants(c).get("catalogue", {})
    # fichier choisi dans la fenêtre d'import : on le retient pour les fois suivantes
    for cle in ("batifree_mdb", "batifree_table", "batifree_choix_extension"):
        if cle in corps and corps[cle] is not None:
            cat[cle] = str(corps[cle]).strip().strip('"')
    ecrire_parametres(c, {"catalogue": cat})
    c.commit()
    db.sauvegarder("avant_import")
    try:
        cr = import_batifree.importer_depuis_batifree(c, cat)
    except RuntimeError as e:
        raise ErreurUtilisateur(str(e))
    reappliquer_operations_familles(c)  # vos renommages / suppressions de familles restent faits
    if cr.get("mo_ajoutes"):
        ecrire_parametres(c, {"catalogue": cat})  # nouveaux taux de main d'œuvre
    return cr


SCRIPT_CHOIX_FICHIER = r"""
import sys, json, os
import tkinter as tk
from tkinter import filedialog
racine = tk.Tk(); racine.withdraw(); racine.attributes("-topmost", True)
args = json.loads(sys.argv[1])
initial = args.get("initial") or ""
dossier = initial if os.path.isdir(initial) else os.path.dirname(initial)
if args.get("enregistrer"):
    r = filedialog.asksaveasfilename(parent=racine, title=args.get("titre"), initialdir=dossier or None,
                                     initialfile=os.path.basename(initial), defaultextension=args.get("ext") or ".pdf",
                                     filetypes=[tuple(t) for t in args.get("types", [])])
elif args.get("dossier"):
    r = filedialog.askdirectory(parent=racine, title=args.get("titre"), initialdir=dossier or None)
else:
    r = filedialog.askopenfilename(parent=racine, title=args.get("titre"), initialdir=dossier or None,
                                   filetypes=[tuple(t) for t in args.get("types", [])] + [("Tous les fichiers", "*.*")])
print(json.dumps({"chemin": os.path.normpath(r) if r else ""}))
"""

TYPES_FICHIERS = {
    "mdb": ("Choisir le catalogue Batifree", [["Base Access", "*.mdb *.accdb"]]),
    "json": ("Choisir le fichier des choix de l'extension prix", [["Fichier JSON", "*.json"]]),
    "dossier": ("Choisir un dossier", []),
    "exe": ("Choisir le navigateur (msedge.exe ou chrome.exe)", [["Programme", "*.exe"]]),
    "zip": ("Choisir la nouvelle version de DF artisan (fichier .zip)", [["Archive zip", "*.zip"]]),
    "db": ("Choisir une sauvegarde de DF artisan", [["Sauvegarde DF artisan", "*.db"]]),
    "zipgl": ("Choisir le fichier de Grammalecte (Grammalecte-fr-v….zip)", [["Archive zip", "*.zip"]]),
}


@route("POST", r"/api/choisir-fichier")
def r_choisir_fichier(c, corps, q):
    """Ouvre la fenêtre Windows « Ouvrir » sur ce PC et renvoie le chemin choisi
    (un navigateur ne peut pas donner le chemin complet d'un fichier, d'où ce détour)."""
    sorte = corps.get("type") if corps.get("type") in TYPES_FICHIERS else "mdb"
    titre, types = TYPES_FICHIERS[sorte]
    return {
        "chemin": fenetre_choix(
            {"titre": titre, "types": types, "initial": corps.get("initial") or "", "dossier": sorte == "dossier"}
        )
    }


def _fenetre_choix_linux(options):
    """Fenêtre de choix de fichier sous Linux avec zenity (GNOME…) ou kdialog (KDE). None : ni l'un ni l'autre."""
    import shutil
    import subprocess

    initial = options.get("initial") or ""
    motifs = " ".join(t[1] for t in options.get("types") or [])
    if shutil.which("zenity"):
        cmd = ["zenity", "--file-selection", "--title=" + (options.get("titre") or "")]
        if options.get("enregistrer"):
            cmd += ["--save", "--confirm-overwrite"]
        elif options.get("dossier"):
            cmd += ["--directory"]
        if initial:
            cmd += ["--filename=" + initial + ("/" if os.path.isdir(initial) else "")]
        for nom, motif in options.get("types") or []:
            cmd += ["--file-filter=%s | %s" % (nom, motif)]
    elif shutil.which("kdialog"):
        mode = (
            "--getsavefilename"
            if options.get("enregistrer")
            else "--getexistingdirectory" if options.get("dossier") else "--getopenfilename"
        )
        cmd = ["kdialog", "--title", options.get("titre") or "", mode, initial or os.path.expanduser("~")]
        if motifs and not options.get("dossier"):
            cmd.append(motifs)
    else:
        return None
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except Exception:
        return None
    return (r.stdout or "").strip() if r.returncode == 0 else ""


def fenetre_choix(options):
    """Fenêtre Windows « Ouvrir » / « Enregistrer sous » (tkinter, dans un processus à part)."""
    import subprocess

    args = json.dumps(options)
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        sans_console = exe[:-10] + "pythonw.exe"
        if os.path.exists(sans_console):
            exe = sans_console
    if os.name != "nt":  # Linux : fenêtre du bureau (zenity ou kdialog) si elle existe, sinon tkinter
        res = _fenetre_choix_linux(options)
        if res is not None:
            return res
    try:
        r = subprocess.run([exe, "-c", SCRIPT_CHOIX_FICHIER, args], capture_output=True, text=True, timeout=600)
        res = json.loads((r.stdout or "").strip().splitlines()[-1])
    except Exception:
        raise ErreurUtilisateur("La fenêtre de choix de fichier n'a pas pu s'ouvrir : collez le chemin à la main.")
    return res.get("chemin", "")
