# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Sécurité : mot de passe à l'ouverture, code de récupération, copies chiffrées (voir securite.py)
# ---------------------------------------------------------------------------
import secrets as _secrets  # noqa: E402
import time as _time  # noqa: E402
import securite  # noqa: E402
import superpdp  # noqa: E402
import afnor  # noqa: E402

SESSIONS = {}  # jeton -> (profil, expiration ou None)
ROUTES_LIBRES = (
    "/api/securite/etat",
    "/api/securite/connexion",
    "/api/securite/recuperer",
    "/api/sante",
    "/api/vie",
    "/api/au-revoir",
)


def verrou_actif():
    sec = db.lire_securite()
    return sec.get("verrou") == "1" and bool(sec.get("emballages"))


def jeton_valide(jeton):
    x = SESSIONS.get(jeton or "")
    if not x or x[0] != db.PROFIL_ACTIF:
        return False
    if x[1] is not None and x[1] < _time.time():
        SESSIONS.pop(jeton, None)
        return False
    return True


def nouveau_jeton(duree=None):
    j = _secrets.token_urlsafe(24)
    SESSIONS[j] = (db.PROFIL_ACTIF, _time.time() + duree if duree else None)
    return j


def jeton_temporaire():
    return nouveau_jeton(120)


def cle_locale():
    sec = db.lire_securite()
    return bytes.fromhex(sec["cle"]) if sec.get("cle") else None


@route("GET", r"/api/securite/etat")
def r_securite_etat(c, corps, q):
    sec = db.lire_securite()
    return {
        "mot_de_passe": bool(sec.get("emballages")),
        "verrou": sec.get("verrou") == "1",
        "chiffrer_copies": sec.get("chiffrer_copies") == "1",
        "profil": db.PROFIL_ACTIF,
        "nom_profil": next((x.get("nom") for x in db.lire_profils()["profils"] if x["id"] == db.PROFIL_ACTIF), ""),
    }


def verifier_mot_de_passe(secret):
    sec = db.lire_securite()
    if not sec.get("emballages"):
        raise ErreurUtilisateur("Aucun mot de passe n'est défini.")
    try:
        return securite.deballer(json.loads(sec["emballages"])["mdp"], secret)
    except securite.ErreurSecurite:
        _time.sleep(1)  # (essais en série ralentis)
        raise ErreurUtilisateur("Mot de passe incorrect.")


@route("POST", r"/api/securite/connexion")
def r_securite_connexion(c, corps, q):
    verifier_mot_de_passe(corps.get("mot_de_passe") or "")
    return {"ok": True, "_jeton": nouveau_jeton()}


def controle_mdp(mdp):
    mdp = str(mdp or "")
    if len(mdp) < 6:
        raise ErreurUtilisateur("Le mot de passe doit faire au moins 6 caractères.")
    return mdp


@route("POST", r"/api/securite/recuperer")
def r_securite_recuperer(c, corps, q):
    """Mot de passe oublié : le code de récupération permet d'en choisir un nouveau."""
    sec = db.lire_securite()
    if not sec.get("emballages"):
        raise ErreurUtilisateur("Aucun mot de passe n'est défini.")
    nouveau = controle_mdp(corps.get("nouveau"))
    emb = json.loads(sec["emballages"])
    try:
        cle = securite.deballer(emb["code"], securite.normaliser_code(corps.get("code")))
    except securite.ErreurSecurite:
        _time.sleep(1)
        raise ErreurUtilisateur("Code de récupération incorrect.")
    emb["mdp"] = securite.emballer(cle, nouveau)
    db.ecrire_securite(c, {"emballages": json.dumps(emb), "cle": cle.hex()})
    return {"ok": True, "_jeton": nouveau_jeton()}


@route("POST", r"/api/securite/definir")
def r_securite_definir(c, corps, q):
    """Premier mot de passe : clé des copies tirée au hasard, code de récupération donné une fois."""
    sec = db.lire_securite()
    if sec.get("emballages"):
        raise ErreurUtilisateur("Un mot de passe existe déjà : utilisez « Changer le mot de passe ».")
    mdp = controle_mdp(corps.get("mot_de_passe"))
    cle = cle_locale() or _secrets.token_bytes(
        32
    )  # (mot de passe retiré puis remis : même clé, les anciennes copies restent lisibles)
    code = securite.nouveau_code()
    emb = {"mdp": securite.emballer(cle, mdp), "code": securite.emballer(cle, securite.normaliser_code(code))}
    db.ecrire_securite(
        c,
        {
            "cle": cle.hex(),
            "emballages": json.dumps(emb),
            "verrou": "1" if corps.get("verrou", True) else "0",
            "chiffrer_copies": "1" if corps.get("chiffrer_copies") else "0",
        },
    )
    return {"ok": True, "code": code, "_jeton": nouveau_jeton()}


@route("POST", r"/api/securite/changer")
def r_securite_changer(c, corps, q):
    cle = verifier_mot_de_passe(corps.get("ancien") or "")
    emb = json.loads(db.lire_securite()["emballages"])
    emb["mdp"] = securite.emballer(cle, controle_mdp(corps.get("nouveau")))
    db.ecrire_securite(c, {"emballages": json.dumps(emb)})
    return {"ok": True}


@route("POST", r"/api/securite/code")
def r_securite_code(c, corps, q):
    """Nouveau code de récupération (l'ancien ne marche plus pour les prochaines copies)."""
    cle = verifier_mot_de_passe(corps.get("mot_de_passe") or "")
    emb = json.loads(db.lire_securite()["emballages"])
    code = securite.nouveau_code()
    emb["code"] = securite.emballer(cle, securite.normaliser_code(code))
    db.ecrire_securite(c, {"emballages": json.dumps(emb)})
    return {"ok": True, "code": code}


@route("POST", r"/api/securite/options")
def r_securite_options(c, corps, q):
    if not db.lire_securite().get("emballages"):
        raise ErreurUtilisateur("Définissez d'abord un mot de passe.")
    v = {}
    if "verrou" in corps:
        v["verrou"] = "1" if corps["verrou"] else "0"
    if "chiffrer_copies" in corps:
        v["chiffrer_copies"] = "1" if corps["chiffrer_copies"] else "0"
    db.ecrire_securite(c, v)
    return r_securite_etat(c, {}, {})


@route("POST", r"/api/securite/retirer")
def r_securite_retirer(c, corps, q):
    """Retire le mot de passe. La clé reste sur ce PC : les sauvegardes déjà chiffrées s'y restaurent toujours."""
    verifier_mot_de_passe(corps.get("mot_de_passe") or "")
    db.ecrire_securite(c, {"emballages": None, "verrou": None, "chiffrer_copies": None})
    return {"ok": True}


@route("POST", r"/api/securite/verrouiller")
def r_securite_verrouiller(c, corps, q):
    """Verrouiller maintenant : toutes les sessions de ce profil sont fermées."""
    for j, x in list(SESSIONS.items()):
        if x[0] == db.PROFIL_ACTIF:
            SESSIONS.pop(j, None)
    return {"ok": True}


def fichier_lisible(chemin, secret=None):
    """Sauvegarde à lire : elle-même, ou déchiffrée dans un fichier temporaire (à supprimer après)."""
    if not securite.est_chiffre(chemin):
        return chemin, False
    import tempfile

    fd, tmp = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    try:
        securite.dechiffrer_fichier(chemin, tmp, cle_locale(), secret)
    except securite.ErreurSecurite as e:
        os.remove(tmp)
        raise ErreurUtilisateur("CHIFFRE: " + str(e))
    return tmp, True
