# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Profils : plusieurs entreprises, et un profil d'essai (données fictives)
# ---------------------------------------------------------------------------
VERROU_PROFIL = threading.Lock()


def nom_entreprise_profil(pid):
    """Nom commercial enregistré dans la base du profil (pour la liste)."""
    chemin = os.path.join(db.dossier_profil(pid), "batidevis.db")
    if not os.path.exists(chemin):
        return ""
    try:
        s = sqlite3.connect(pathlib.Path(chemin).as_uri() + "?mode=ro", uri=True)
        try:
            r = s.execute("SELECT valeur FROM parametres WHERE cle='entreprise'").fetchone()
            return (json.loads(r[0]) or {}).get("nom_commercial") or "" if r else ""
        finally:
            s.close()
    except Exception:
        return ""


def liste_profils():
    p = db.lire_profils()
    return {
        "actif": p["actif"],
        "profils": [
            dict(
                x,
                nom=x.get("nom") or nom_entreprise_profil(x["id"]) or ("Mon entreprise" if x["id"] == "principal" else x["id"]),
                actif=x["id"] == p["actif"],
            )
            for x in p["profils"]
        ],
    }


def changer_profil(pid):
    with VERROU_PROFIL:
        p = db.lire_profils()
        if not any(x["id"] == pid for x in p["profils"]):
            raise ErreurUtilisateur("Profil introuvable.")
        p["actif"] = pid
        db.ecrire_profils(p)
        profil = db.appliquer_profil(pid)
        db.initialiser(vierge=True)
        return profil


def creer_profil(c, nom, essai=False, catalogue=False):
    import uuid

    nom = (nom or "").strip() or ("Essai" if essai else "")
    if not nom:
        raise ErreurUtilisateur("Donnez un nom au profil (ex. le nom de l'entreprise).")
    p = db.lire_profils()
    if essai and any(x.get("essai") for x in p["profils"]):
        raise ErreurUtilisateur("Le profil d'essai existe déjà : « Recréer les données d'essai » le remet à neuf.")
    pid = ("essai" if essai else "p") + uuid.uuid4().hex[:8]
    p["profils"].append({"id": pid, "nom": nom, "essai": bool(essai)})
    db.ecrire_profils(p)
    # paramètres pratiques repris du profil actuel (navigateur pour les PDF, dossiers…) ; catalogue si demandé
    actuel = params_courants(c)
    general = {
        k: v
        for k, v in (actuel.get("general") or {}).items()
        if k in ("navigateur_pdf", "pdf_demander", "dossier_mises_a_jour", "afficher_raccourcis")
    }
    remplir_profil(pid, general, essai, c if catalogue and not essai else None)
    return pid


def remplir_profil(pid, general, essai, source=None):
    """Crée la base du profil (vierge), puis les données d'essai ou le catalogue copié depuis source."""
    ancien = db.PROFIL_ACTIF
    with VERROU_PROFIL:
        try:
            db.appliquer_profil(pid)
            db.initialiser(vierge=True)
            c2 = connexion()
            try:
                if general:
                    ecrire_parametres(c2, {"general": general})
                if source is not None:
                    copier_catalogue(source, c2)
                if essai:
                    import essai as donnees_essai

                    donnees_essai.remplir(sys.modules[__name__], c2)
                c2.commit()
            finally:
                c2.close()
        finally:
            db.appliquer_profil(ancien)


def copier_catalogue(src, dst):
    """Articles, ouvrages (avec leur composition) et taux de main d'œuvre d'un profil vers un autre."""
    cat = lire_parametres(src).get("catalogue") or {}
    ecrire_parametres(
        dst,
        {
            "catalogue": {
                k: cat[k]
                for k in ("main_oeuvre", "code_mo_defaut", "coef_marge_defaut", "familles_articles", "familles_ouvrages")
                if k in cat
            }
        },
    )
    for table in ("articles", "ouvrages", "ouvrage_elements"):
        cols = [r[1] for r in src.execute("PRAGMA table_info(%s)" % table)]
        dcols = {r[1] for r in dst.execute("PRAGMA table_info(%s)" % table)}
        cols = [x for x in cols if x in dcols]
        for r in src.execute("SELECT %s FROM %s" % (", ".join(cols), table)):
            dst.execute("INSERT INTO %s(%s) VALUES (%s)" % (table, ", ".join(cols), ", ".join("?" * len(cols))), tuple(r))


@route("GET", r"/api/profils")
def r_profils(c, corps, q):
    return liste_profils()


def arreter_logiciel(attente=0.4):
    """Sauvegarde de fermeture puis arrêt du serveur (la fenêtre noire se ferme avec lui)."""

    def arret():
        threading.Event().wait(attente)
        try:
            suivi_web.fermer_bases()
        except Exception:
            pass
        try:  # sauvegarde à la fermeture (DF artisan + suivi des factures), et la copie supplémentaire si réglée
            if db.sauvegarde_auto("fermeture"):  # (la copie supplémentaire suit la même case)
                cx = db.connexion()
                try:
                    db.copier_vers(lire_parametres(cx).get("general", {}).get("dossier_copie"))
                finally:
                    cx.close()
        except Exception:
            pass
        zone_notif.retirer()
        os._exit(0)

    threading.Thread(target=arret, daemon=True).start()


@route("POST", r"/api/quitter")
def r_quitter(c, corps, q):
    """Bouton « Quitter »."""
    arreter_logiciel()
    return {"ok": True}


# Onglet de DF artisan fermé dans le navigateur : le logiciel s'arrête aussi.
# Chaque onglet ouvert se signale toutes les 10 s ; en se fermant il dit « au revoir ». Plus aucun onglet
# (au revoir, ou plus de nouvelles depuis 3 min : navigateur fermé brutalement ; un onglet en arrière-plan peut
# être ralenti par le navigateur) : arrêt, sauf rechargement de la page entre-temps.
ONGLETS = {}  # id de l'onglet -> dernière nouvelle (time.monotonic)
ONGLETS_ETAT = {"vu": False, "veille": None}
