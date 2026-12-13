# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Communes : code postal <-> ville
# ---------------------------------------------------------------------------
URL_COMMUNES_CP = "https://geo.api.gouv.fr/communes?codePostal=%s&fields=nom,codesPostaux&format=json"


def cle_commune(nom):
    """« Saint-Jean-d'Angély » -> « ST JEAN D ANGELY » (pour chercher sans se soucier des accents ni des tirets)."""
    t = unicodedata.normalize("NFKD", str(nom or "")).encode("ascii", "ignore").decode("ascii").upper()
    t = re.sub(r"[^A-Z0-9]+", " ", t).strip()
    t = re.sub(r"\bSAINTE\b", "STE", t)
    return re.sub(r"\bSAINT\b", "ST", t)


def ville_affichee(nom):
    return str(nom or "").upper()


def enregistrer_communes(c, liste):
    n = 0
    for x in liste:
        nom = (x.get("nom") or "").strip()
        for cp in x.get("codesPostaux") or []:
            if nom and re.match(r"^\d{5}$", cp or ""):
                c.execute("INSERT OR IGNORE INTO communes(cp, nom, cle) VALUES (?,?,?)", (cp, nom, cle_commune(nom)))
                n += 1
    return n


def lire_url_json(url, delai):
    import urllib.request

    req = urllib.request.Request(url, headers={"User-Agent": "DF-artisan/%s" % VERSION, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=delai) as r:
        return json.loads(r.read().decode("utf-8"))


FICHIER_COMMUNES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "communes.txt.gz")


def charger_communes():
    """Base officielle des codes postaux (La Poste), livrée avec DF artisan : marche sans internet."""
    import gzip

    c = connexion()
    try:
        with gzip.open(FICHIER_COMMUNES, "rt", encoding="utf-8") as f:
            for ligne in f:
                if ligne.startswith("#") or ";" not in ligne:
                    continue
                cp, nom = ligne.rstrip("\n").split(";", 1)
                c.execute("INSERT OR IGNORE INTO communes(cp, nom, cle) VALUES (?,?,?)", (cp, nom, cle_commune(nom)))
        c.commit()
        return c.execute("SELECT COUNT(*) FROM communes").fetchone()[0]
    finally:
        c.close()


@route("GET", r"/api/communes")
def r_communes(c, corps, q):
    cp = re.sub(r"\D", "", q.get("cp", ""))[:5]
    ville = cle_commune(q.get("ville", ""))
    if not cp and len(ville) < 2:
        return []
    trouve = {}

    def ajouter(cp_, nom):
        nom = ville_affichee(nom)
        k = (cp_, cle_commune(nom))
        if cp_ and nom and k not in trouve:
            trouve[k] = {"cp": cp_, "ville": nom}

    if cp:
        rows = c.execute("SELECT cp, nom FROM communes WHERE cp LIKE ? ORDER BY cp, cle LIMIT 60", (cp + "%",)).fetchall()
        if not rows and len(cp) == 5:
            # pas encore la liste complète : on demande la commune en ligne (puis elle est retenue)
            try:
                enregistrer_communes(c, lire_url_json(URL_COMMUNES_CP % cp, 4))
                rows = c.execute("SELECT cp, nom FROM communes WHERE cp=? ORDER BY cle", (cp,)).fetchall()
            except Exception:
                rows = []
        for r in rows:
            ajouter(r["cp"], r["nom"])
        # villes déjà saisies dans vos clients (lieux-dits, CEDEX…)
        for t in ("clients", "client_contacts"):
            for r in c.execute("SELECT DISTINCT cp, ville FROM %s WHERE cp LIKE ? AND ville<>'' LIMIT 40" % t, (cp + "%",)):
                ajouter(r["cp"], r["ville"])
    else:
        for r in c.execute("SELECT cp, nom FROM communes WHERE cle LIKE ? ORDER BY cle, cp LIMIT 60", (ville + "%",)):
            ajouter(r["cp"], r["nom"])
        for t in ("clients", "client_contacts"):
            for r in c.execute("SELECT DISTINCT cp, ville FROM %s WHERE ville<>'' AND cp<>''" % t):
                if cle_commune(r["ville"]).startswith(ville):
                    ajouter(r["cp"], r["ville"])
    out = sorted(trouve.values(), key=lambda x: (x["cp"] != cp, x["cp"] if cp else "", cle_commune(x["ville"]), x["cp"]))
    return out[:40]


@route("GET", r"/api/champs-libres/usage")
def r_champs_libres_usage(c, corps, q):
    """Nombre de documents où chaque champ libre est rempli (pour prévenir avant de le renommer ou le retirer)."""
    usage = {"libre%d" % (i + 1): 0 for i in range(NB_CHAMPS_LIBRES)}
    for r in c.execute("SELECT champs_libres FROM documents WHERE champs_libres IS NOT NULL AND champs_libres<>''"):
        v = charger_json(r["champs_libres"], {})
        if isinstance(v, dict):
            for k in usage:
                if str(v.get(k) or "").strip():
                    usage[k] += 1
    return usage


@route("GET", r"/api/communes/etat")
def r_communes_etat(c, corps, q):
    return {"nombre": c.execute("SELECT COUNT(*) FROM communes").fetchone()[0]}


@route("POST", r"/api/communes/telecharger")
def r_communes_telecharger(c, corps, q):
    return {"nombre": charger_communes()}


def communes_au_demarrage():
    """Premier lancement : la liste des communes est installée dans la base (en arrière-plan, une seule fois)."""
    try:
        c = connexion()
        try:
            n = c.execute("SELECT COUNT(*) FROM communes").fetchone()[0]
        finally:
            c.close()
        if n < 30000:
            charger_communes()
    except Exception:
        pass


@route("GET", r"/api/modeles")
def r_modeles(c, corps, q):
    sql = "SELECT * FROM modeles_texte"
    args = []
    if q.get("type"):
        types = [t for t in q["type"].split(",") if t]
        sql += " WHERE type_doc IN (%s)" % ",".join("?" * len(types))
        args += types
    return [modele_dict(r) for r in c.execute(sql + " ORDER BY position, id", args)]


@route("POST", r"/api/modeles")
def r_modele_creer(c, corps, q):
    return api_modele_enregistrer(c, corps)


@route("PUT", r"/api/modeles/(\d+)")
def r_modele_maj(c, corps, q, mid):
    return api_modele_enregistrer(c, corps, int(mid))


@route("POST", r"/api/modeles/(\d+)/defaut")
def r_modele_defaut(c, corps, q, mid):
    """Conclusion proposée par défaut (factures) : placée en tête de la liste."""
    pos = c.execute("SELECT COALESCE(MIN(position), 0) - 1 FROM modeles_texte").fetchone()[0]
    c.execute("UPDATE modeles_texte SET position=? WHERE id=?", (pos, int(mid)))
    return {"ok": True}


@route("DELETE", r"/api/modeles/(\d+)")
def r_modele_suppr(c, corps, q, mid):
    c.execute("DELETE FROM modeles_texte WHERE id=?", (int(mid),))
    return {"ok": True}
