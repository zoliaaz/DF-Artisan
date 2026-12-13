# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Emplacement du dossier des données (Paramètres > Général) : noté dans emplacement_donnees.txt, puis redémarrage
# ---------------------------------------------------------------------------
DEFAUT_DONNEES = os.path.join(db.RACINE, "donnees")


@route("GET", r"/api/donnees/emplacement")
def r_emplacement(c, corps, q):
    return {"actuel": db.DOSSIER_DONNEES, "defaut": DEFAUT_DONNEES, "port": PORT, "dossiers": dossiers_utiles()}


def dossiers_utiles():
    """Dossiers de l'installation : données (avec les paramètres, dans la base), sauvegardes, logiciel ;
    et, sous Windows, celui des petits réglages de l'installation (dossier d'installation choisi, fenêtre)."""
    out = {"donnees": db.DOSSIER_DONNEES, "sauvegardes": db.DOSSIER_SAUVEGARDES, "logiciel": os.path.abspath(db.RACINE)}
    local = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".config"), "DF artisan")
    if os.path.isdir(local):
        out["reglages"] = local
    return out


@route("POST", r"/api/donnees/ouvrir-dossier")
def r_ouvrir_dossier(c, corps, q):
    """Ouvre un dossier de l'installation dans l'explorateur de fichiers (données, sauvegardes, logiciel, réglages)."""
    chemin = dossiers_utiles().get(str(corps.get("quoi") or ""))
    if not chemin:
        raise ErreurUtilisateur("Dossier inconnu.")
    os.makedirs(chemin, exist_ok=True)
    ouvrir_fichier(chemin)
    return {"chemin": chemin}


@route("POST", r"/api/vie")
def r_vie(c, corps, q):
    i = str(corps.get("id") or "")[:40]
    if i:
        ONGLETS[i] = _time.monotonic()
        ONGLETS_ETAT["vu"] = True
        if ONGLETS_ETAT["veille"] is None:
            threading.Thread(target=surveiller_onglets, daemon=True).start()
            ONGLETS_ETAT["veille"] = True
    return {"ok": True}


@route("POST", r"/api/au-revoir")
def r_au_revoir(c, corps, q):
    ONGLETS.pop(str(corps.get("id") or ""), None)
    return {"ok": True}


def surveiller_onglets():
    precedent = _time.monotonic()
    vide_depuis = None
    while True:
        threading.Event().wait(2)
        maintenant_ = _time.monotonic()
        if maintenant_ - precedent > 10:  # PC en veille : on repart de zéro
            for k in list(ONGLETS):
                ONGLETS[k] = maintenant_
        precedent = maintenant_
        # (un onglet sans signe de vie n'est pas forcément fermé : Edge endort les onglets inactifs, qui ne donnent plus
        #  de nouvelles ; un onglet fermé, lui, dit au revoir. On ne l'oublie qu'après 12 heures de silence — avant,
        #  3 minutes : DF artisan s'arrêtait tout seul pendant qu'on faisait autre chose)
        for k, t in list(ONGLETS.items()):
            if maintenant_ - t > 12 * 3600:
                ONGLETS.pop(k, None)
        if ONGLETS or not ONGLETS_ETAT["vu"] or suivi_web.ANALYSE.get("en_cours"):
            vide_depuis = None
            continue
        vide_depuis = vide_depuis or maintenant_
        if maintenant_ - vide_depuis >= 6:  # (le temps de recharger la page)
            arreter_logiciel(0)
            return


@route("POST", r"/api/profils")
def r_profil_creer(c, corps, q):
    pid = creer_profil(c, corps.get("nom"), bool(corps.get("essai")), bool(corps.get("catalogue")))
    return dict(liste_profils(), nouveau=pid)


@route("POST", r"/api/profils/activer")
def r_profil_activer(c, corps, q):
    changer_profil(str(corps.get("id") or ""))
    return liste_profils()


@route("POST", r"/api/profils/renommer")
def r_profil_renommer(c, corps, q):
    p = db.lire_profils()
    for x in p["profils"]:
        if x["id"] == corps.get("id"):
            x["nom"] = str(corps.get("nom") or "").strip()
    db.ecrire_profils(p)
    return liste_profils()


@route("POST", r"/api/profils/supprimer")
def r_profil_supprimer(c, corps, q):
    """Le profil est retiré de la liste ; son dossier est gardé, renommé (rien n'est effacé)."""
    import datetime as _dt

    pid = str(corps.get("id") or "")
    if pid == "principal":
        raise ErreurUtilisateur("Le profil principal ne se supprime pas.")
    if pid == db.PROFIL_ACTIF:
        raise ErreurUtilisateur("Passez d'abord sur un autre profil.")
    p = db.lire_profils()
    p["profils"] = [x for x in p["profils"] if x["id"] != pid]
    db.ecrire_profils(p)
    dossier = db.dossier_profil(pid)
    if os.path.isdir(dossier):
        os.replace(dossier, dossier + "_supprime_" + _dt.datetime.now().strftime("%Y%m%d%H%M%S"))
    return liste_profils()


@route("POST", r"/api/profils/essai/recreer")
def r_profil_essai_recreer(c, corps, q):
    """Remet le profil d'essai à neuf (données fictives de départ)."""
    p = db.lire_profils()
    profil = next((x for x in p["profils"] if x.get("essai")), None)
    if not profil:
        raise ErreurUtilisateur("Il n'y a pas de profil d'essai.")
    pid = profil["id"]
    actif = db.PROFIL_ACTIF == pid
    general = {
        k: v
        for k, v in (params_courants(c).get("general") or {}).items()
        if k in ("navigateur_pdf", "pdf_demander", "dossier_mises_a_jour")
    }
    c.close()
    dossier = db.dossier_profil(pid)
    if os.path.isdir(dossier):  # (données fictives : l'ancien profil d'essai est effacé)
        import shutil

        shutil.rmtree(dossier, ignore_errors=True)
    remplir_profil(pid, general, True)
    if actif:
        db.appliquer_profil(pid)
    return liste_profils()
