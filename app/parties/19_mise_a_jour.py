# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Mise à jour : installer une nouvelle version depuis son fichier .zip (vos données ne sont pas touchées)
# ---------------------------------------------------------------------------
def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4])


def lire_zip_version(chemin):
    """(préfixe dans le zip, version) d'un zip de DF artisan ; erreur si ce n'en est pas un."""
    import zipfile

    try:
        z = zipfile.ZipFile(chemin)
    except (OSError, zipfile.BadZipFile):
        raise ErreurUtilisateur("Ce fichier n'est pas un zip lisible : %s" % chemin)
    with z:
        noms = [n for n in z.namelist() if n.replace("\\", "/").endswith("app/serveur.py")]
        if not noms:
            raise ErreurUtilisateur("Ce zip ne contient pas DF artisan (app/serveur.py introuvable).")
        nom = min(noms, key=len)
        prefixe = nom[: -len("app/serveur.py")]
        m = re.search(r'^VERSION = "([^"]+)"', z.read(nom).decode("utf-8", "replace"), re.M)
        if not m:
            raise ErreurUtilisateur("Version introuvable dans ce zip.")
        return prefixe, m.group(1)


def dossiers_telechargements(params=None):
    maison = os.path.expanduser("~")
    out = []
    g = (params or {}).get("general", {})
    for d in (g.get("dossier_mises_a_jour"), g.get("dernier_dossier_maj")):
        d = (d or "").strip().strip('"')
        if d and os.path.isdir(d) and d not in out:
            out.append(d)
    for d in (
        "Downloads",
        "Téléchargements",
        "Desktop",
        "Bureau",
        os.path.join("OneDrive", "Bureau"),
        os.path.join("OneDrive", "Desktop"),
    ):
        chemin = os.path.join(maison, d)
        if os.path.isdir(chemin) and chemin not in out:
            out.append(chemin)
    return out


@route("GET", r"/api/main-oeuvre/usage")
def r_mo_usage(c, corps, q):
    """Nombre d'ouvrages du catalogue qui utilisent chaque taux de main d'œuvre."""
    return {
        r["code_mo"]: r["n"]
        for r in c.execute(
            "SELECT code_mo, COUNT(DISTINCT ouvrage_id) AS n FROM ouvrage_elements WHERE type='main_oeuvre' GROUP BY code_mo"
        )
    }


@route("GET", r"/api/main-oeuvre/ouvrages")
def r_mo_ouvrages(c, corps, q):
    """Ouvrages du catalogue qui utilisent un taux de main d'œuvre (pour les retrouver avant de l'archiver)."""
    return [
        dict(r)
        for r in c.execute(
            "SELECT DISTINCT o.id, o.ref, o.designation, o.famille, COALESCE(o.actif, 1) AS actif FROM ouvrage_elements e JOIN ouvrages o ON o.id = e.ouvrage_id "
            "WHERE e.type='main_oeuvre' AND e.code_mo=? ORDER BY o.ref",
            (q.get("code", ""),),
        )
    ]


@route("POST", r"/api/main-oeuvre/remplacer")
def r_mo_remplacer(c, corps, q):
    """Change le taux de main d'œuvre de tous les ouvrages qui utilisent l'ancien (avant de le supprimer)."""
    ancien, nouveau = str(corps.get("ancien") or ""), str(corps.get("nouveau") or "")
    if not ancien or not nouveau or ancien == nouveau:
        raise ErreurUtilisateur("Choisissez un autre taux.")
    n = c.execute(
        "SELECT COUNT(DISTINCT ouvrage_id) FROM ouvrage_elements WHERE type='main_oeuvre' AND code_mo=?", (ancien,)
    ).fetchone()[0]
    c.execute("UPDATE ouvrage_elements SET code_mo=? WHERE type='main_oeuvre' AND code_mo=?", (nouveau, ancien))
    return {"ok": True, "ouvrages": n}


@route("GET", r"/api/mise-a-jour")
def r_mise_a_jour_liste(c, corps, q):
    """Versions de DF artisan trouvées dans Téléchargements et sur le Bureau (fichiers BatiDevis*.zip)."""
    trouvees = []
    for d in dossiers_telechargements(lire_parametres(c)):
        try:
            noms = os.listdir(d)
        except OSError:
            continue
        for n in noms:
            if n.lower().replace(" ", "-").replace("_", "-").startswith(
                ("batidevis", "df-artisan", "dfartisan")
            ) and n.lower().endswith(".zip"):
                chemin = os.path.join(d, n)
                try:
                    _, v = lire_zip_version(chemin)
                except ErreurUtilisateur:
                    continue
                trouvees.append(
                    {
                        "chemin": chemin,
                        "fichier": n,
                        "dossier": d,
                        "version": v,
                        "date": datetime_fichier(chemin),
                        "plus_recente": version_tuple(v) > version_tuple(VERSION),
                    }
                )
    trouvees.sort(key=lambda x: (version_tuple(x["version"]), x["date"]), reverse=True)
    return {"version": VERSION, "trouvees": trouvees[:15]}


def datetime_fichier(chemin):
    import datetime as _dt

    try:
        return _dt.datetime.fromtimestamp(os.path.getmtime(chemin)).strftime("%Y-%m-%d %H:%M")
    except OSError:
        return ""


def installer_zip(chemin):
    """Copie app/, web/ et les fichiers du dossier principal (lancer.bat…) par-dessus l'installation.
    Le dossier « donnees » n'est jamais touché ; la base est sauvegardée avant."""
    import zipfile

    prefixe, version = lire_zip_version(chemin)
    db.sauvegarder("avant_mise_a_jour")
    racine = os.path.abspath(db.RACINE)
    n = 0
    with zipfile.ZipFile(chemin) as z:
        for info in z.infolist():
            nom = info.filename.replace("\\", "/")
            if not nom.startswith(prefixe) or info.is_dir():
                continue
            rel = nom[len(prefixe) :]
            premier = rel.split("/")[0]
            if not rel or "__pycache__" in rel or premier == "donnees":
                continue
            if "/" in rel and premier not in ("app", "web"):
                continue  # seulement le programme
            cible = os.path.abspath(os.path.join(racine, *rel.split("/")))
            if not cible.startswith(racine + os.sep):
                continue
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            tmp = cible + ".maj"
            with z.open(info) as src, open(tmp, "wb") as dst:
                dst.write(src.read())
            os.replace(tmp, cible)
            n += 1
    return version, n


def relancer_serveur():
    """Arrête ce DF artisan et en relance un neuf (la nouvelle version), sans fenêtre."""
    import subprocess

    script = os.path.join(db.RACINE, "app", "serveur.py")
    if os.name == "nt":
        # (sans fenêtre noire : pythonw.exe, à côté de python.exe)
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        subprocess.Popen(
            [pyw if os.path.exists(pyw) else sys.executable, script, "--sans-navigateur", "--relance"],
            creationflags=0x00000008 | 0x00000200,
            cwd=db.RACINE,
        )  # DETACHED_PROCESS | NEW_PROCESS_GROUP
        zone_notif.retirer()
    else:
        subprocess.Popen([sys.executable, script, "--sans-navigateur", "--relance"], start_new_session=True, cwd=db.RACINE)
    threading.Timer(0.8, lambda: os._exit(0)).start()


@route("POST", r"/api/mise-a-jour/installer")
def r_mise_a_jour_installer(c, corps, q):
    chemin = (corps.get("chemin") or "").strip().strip('"')
    if not chemin or not os.path.isfile(chemin):
        raise ErreurUtilisateur("Fichier introuvable : %s" % chemin)
    version, n = installer_zip(chemin)
    # le dossier de ce zip est regardé aussi la prochaine fois
    ecrire_parametres(c, {"general": {"dernier_dossier_maj": os.path.dirname(os.path.abspath(chemin))}})
    c.commit()
    if not corps.get("sans_relance"):
        relancer_serveur()
    return {"version": version, "fichiers": n}
