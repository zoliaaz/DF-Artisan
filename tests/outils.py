"""Outils communs aux tests : un serveur DF artisan sur des données vides, dans un dossier temporaire.

Les tests ne touchent jamais à vos vraies données : chaque lancement crée un dossier temporaire, effacé à la fin.
"""

import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import urllib.error
import urllib.request

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(RACINE, "app")
if APP not in sys.path:
    sys.path.insert(0, APP)

_serveur = {}


class ErreurApi(Exception):
    def __init__(self, code, message):
        super().__init__("%s : %s" % (code, message))
        self.code, self.message = code, message


def demarrer():
    """Lance (une fois) le serveur sur un dossier de données temporaire ; renvoie l'adresse de base."""
    if _serveur:
        return _serveur["url"]
    dossier = tempfile.mkdtemp(prefix="dfartisan-tests-")
    import db

    db.DOSSIER_DONNEES = dossier
    db.FICHIER_PROFILS = os.path.join(dossier, "profils.json")
    # (db a déjà choisi, à son chargement, la base du profil actif dans les VRAIES données : on repasse sur la base
    #  du dossier temporaire — sans ça, les tests écrivaient dans vos données)
    db.appliquer_profil("principal")
    assert db.CHEMIN_DB.startswith(dossier), "les tests doivent écrire dans le dossier temporaire"
    import serveur
    from http.server import ThreadingHTTPServer

    db.initialiser()
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), serveur.Gestionnaire)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    _serveur.update(url="http://127.0.0.1:%d" % port, httpd=httpd, dossier=dossier)
    return _serveur["url"]


def arreter():
    if _serveur:
        try:
            import serveur

            serveur.arreter_grammalecte()
        except Exception:
            pass
        _serveur["httpd"].shutdown()
        shutil.rmtree(_serveur["dossier"], ignore_errors=True)
        _serveur.clear()


def api(methode, chemin, corps=None):
    """Appel de l'API comme le fait le navigateur ; renvoie le JSON, lève ErreurApi si refus."""
    url = demarrer() + chemin
    data = json.dumps(corps).encode("utf-8") if corps is not None else None
    req = urllib.request.Request(url, data=data, method=methode, headers={"Content-Type": "application/json", "X-BatiDevis": "1"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            brut = r.read()
    except urllib.error.HTTPError as e:
        brut = e.read()
        try:
            msg = json.loads(brut.decode("utf-8")).get("erreur")
        except ValueError:
            msg = brut[:300]
        raise ErreurApi(e.code, msg)
    j = json.loads(brut.decode("utf-8")) if brut else {}
    if isinstance(j, dict) and j.get("erreur"):
        raise ErreurApi(400, j["erreur"])
    return j


def entreprise_de_test():
    """Coordonnées fictives, suffisantes pour valider une facture."""
    api(
        "PUT",
        "/api/parametres",
        {
            "entreprise": {
                "nom_commercial": "Entreprise Essai",
                "forme": "EI",
                "adresse": "1 rue de l'Essai",
                "cp": "75001",
                "ville": "Paris",
                "siret": "00000001800010",
                "siren": "000000018",
                "tva_intra": "FR66000000018",
                "email": "essai@example.com",
                "telephone": "0100000000",
                "iban": "FR7630006000011234567890189",
                "bic": "AGRIFRPP",
            }
        },
    )


def client_de_test(**en_plus):
    v = {"type": "particulier", "nom": "Dupont", "prenom": "Jean", "adresse": "2 rue du Test", "cp": "75002", "ville": "Paris"}
    v.update(en_plus)
    return api("POST", "/api/clients", v)
