# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Serveur HTTP
# ---------------------------------------------------------------------------
ROUTES = []


def route(methode, motif):
    def deco(f):
        ROUTES.append((methode, re.compile("^" + motif + "$"), f))
        return f

    return deco


def params_courants(c):
    return lire_parametres(c)


@route("GET", r"/api/sante")
def r_sante(c, corps, q):
    return {"ok": True, "version": VERSION, "base": db.CHEMIN_DB, "profil": db.PROFIL_ACTIF, "essai": db.PROFIL_ESSAI}
