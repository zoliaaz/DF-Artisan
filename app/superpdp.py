"""Envoi des factures à la plateforme agréée SUPER PDP par son API (v1.beta), sans module à installer.

Connexion : application créée dans le tableau de bord SUPER PDP (Développeurs > Applications) ;
identifiant (client_id) et secret (client_secret), échangés contre un jeton OAuth2 « client_credentials ».
Le même serveur sert au bac à sable (sandbox) et à la production : c'est l'application qui décide.

  - jeton   : POST https://api.superpdp.tech/oauth2/token
  - société : GET  /v1.beta/companies/me                (essai de connexion)
  - envoi   : POST /v1.beta/invoices?external_id=…      (PDF Factur-X brut, application/pdf)
  - statut  : GET  /v1.beta/invoice_events?invoice_id=… (cycle de vie : api:*, fr:200 … fr:213)
"""

import json
import os
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

HOTE = os.environ.get("DFARTISAN_SUPERPDP_URL") or "https://api.superpdp.tech"  # (variable : essais seulement)
URL_JETON = HOTE + "/oauth2/token"
API = HOTE + "/v1.beta/"

# statuts (documentation SUPER PDP, spécification OpenAPI 1.38) : fr:* = statuts officiels de la réforme,
# api:* = étapes propres à SUPER PDP, ppf:* = échanges avec le portail public (non affichés)
STATUTS = {
    "fr:200": "Déposée",
    "fr:201": "Émise",
    "fr:202": "Reçue par la plateforme du client",
    "fr:203": "Mise à disposition du client",
    "fr:204": "Prise en charge par le client",
    "fr:205": "Approuvée",
    "fr:206": "Approuvée partiellement",
    "fr:207": "En litige",
    "fr:208": "Suspendue",
    "fr:209": "Complétée",
    "fr:210": "Refusée",
    "fr:211": "Paiement transmis",
    "fr:212": "Encaissée",
    "fr:213": "Rejetée",
    "fr:501": "Irrecevable",
    "api:uploaded": "Déposée (contrôle en cours)",
    "api:invalid": "Erreur : facture non valide",
    "api:validated": "Contrôlée",
    "api:sent": "Transmise",
    "api:rejected": "Rejetée par la plateforme du client",
    "api:received": "Reçue",
    "api:acknowledged": "Accusé de réception",
    "api:accepted": "Acceptée",
}
STATUTS_ERREUR = {"api:invalid", "api:rejected", "fr:210", "fr:213", "fr:501"}


class ErreurSuperPdp(Exception):
    pass


_jeton = {"cle": None, "valeur": None, "fin": 0.0}
_verrou = threading.Lock()


def _message(e):
    """Texte lisible d'une erreur HTTP de l'API."""
    try:
        corps = e.read().decode("utf-8", "replace")
    except Exception:
        corps = ""
    detail = corps.strip()
    try:
        j = json.loads(corps)
        if isinstance(j, dict):
            detail = j.get("error_description") or j.get("message") or j.get("detail") or j.get("error") or detail
            if isinstance(detail, (dict, list)):
                detail = json.dumps(detail, ensure_ascii=False)
    except ValueError:
        pass
    if e.code == 401:
        return (
            "SUPER PDP refuse la connexion (identifiant ou secret incorrect, ou application d'un autre environnement). "
            + str(detail)[:300]
        )
    return "SUPER PDP : erreur %s — %s" % (e.code, str(detail)[:500] or e.reason)


def jeton(client_id, secret, forcer=False):
    if not client_id or not secret:
        raise ErreurSuperPdp("SUPER PDP : indiquez l'identifiant et le secret de l'application (Paramètres > Plateforme agréée).")
    cle = (client_id, secret)
    with _verrou:
        if not forcer and _jeton["cle"] == cle and _jeton["valeur"] and time.time() < _jeton["fin"] - 60:
            return _jeton["valeur"]
        # identifiants dans le corps de la requête (comme les exemples officiels SUPER PDP) ;
        # s'ils y sont refusés, nouvel essai avec l'en-tête « Basic »
        import base64

        basic = base64.b64encode(
            ("%s:%s" % (urllib.parse.quote(client_id, safe=""), urllib.parse.quote(secret, safe=""))).encode("utf-8")
        ).decode("ascii")
        essais = [
            ({"grant_type": "client_credentials", "client_id": client_id, "client_secret": secret}, {}),
            ({"grant_type": "client_credentials"}, {"Authorization": "Basic " + basic}),
        ]
        for n, (champs, en_plus) in enumerate(essais):
            req = urllib.request.Request(
                URL_JETON,
                data=urllib.parse.urlencode(champs).encode("ascii"),
                method="POST",
                headers=dict({"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"}, **en_plus),
            )
            try:
                with urllib.request.urlopen(req, timeout=30) as r:
                    j = json.loads(r.read().decode("utf-8"))
                break
            except urllib.error.HTTPError as e:
                if e.code in (400, 401) and n == 0:
                    continue
                raise ErreurSuperPdp(_message(e))
            except (urllib.error.URLError, OSError) as e:
                raise ErreurSuperPdp("SUPER PDP injoignable (connexion internet ?) : %s" % e)
        if not j.get("access_token"):
            raise ErreurSuperPdp("SUPER PDP : pas de jeton d'accès dans la réponse.")
        _jeton.update(cle=cle, valeur=j["access_token"], fin=time.time() + int(j.get("expires_in") or 3600))
        return _jeton["valeur"]


def _appel(client_id, secret, methode, chemin, params=None, corps=None, type_corps=None):
    url = (
        API
        + chemin
        + ("?" + urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v not in (None, "")}) if params else "")
    )
    for essai in (0, 1):
        t = jeton(client_id, secret, forcer=bool(essai))
        en_tetes = {"Authorization": "Bearer " + t, "Accept": "application/json"}
        if type_corps:
            en_tetes["Content-Type"] = type_corps
        req = urllib.request.Request(url, data=corps, method=methode, headers=en_tetes)
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                brut = r.read()
                return json.loads(brut.decode("utf-8")) if brut else {}
        except urllib.error.HTTPError as e:
            if e.code == 401 and not essai:
                continue  # jeton expiré ou révoqué : on en redemande un, une fois
            raise ErreurSuperPdp(_message(e))
        except (urllib.error.URLError, OSError) as e:
            raise ErreurSuperPdp("SUPER PDP injoignable (connexion internet ?) : %s" % e)


def valider(pdf, nom="facture.pdf"):
    """Rapport du validateur SUPER PDP (POST /v1.beta/validation_reports, multipart, sans connexion)."""
    import uuid

    limite = "----dfartisan" + uuid.uuid4().hex
    corps = (
        (
            "--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: application/pdf\r\n\r\n"
            % (limite, nom.replace('"', ""))
        ).encode("utf-8")
        + pdf
        + ("\r\n--%s--\r\n" % limite).encode("ascii")
    )
    req = urllib.request.Request(
        API + "validation_reports",
        data=corps,
        method="POST",
        headers={"Content-Type": "multipart/form-data; boundary=" + limite, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ErreurSuperPdp(_message(e))
    except (urllib.error.URLError, OSError) as e:
        raise ErreurSuperPdp("SUPER PDP injoignable (connexion internet ?) : %s" % e)


def recues(client_id, secret, apres_id=None):
    """Factures reçues (direction « in ») d'id strictement supérieur à apres_id, par ordre croissant, toutes pages."""
    tout, apres = [], apres_id
    for _ in range(50):
        j = _appel(
            client_id,
            secret,
            "GET",
            "invoices",
            {"direction": "in", "starting_after_id": apres, "limit": 100, "expand[]": "en_invoice"},
        )
        page = [x for x in (j.get("data") or []) if isinstance(x, dict)]
        tout += page
        if not page or not j.get("has_after"):
            break
        apres = page[-1].get("id")
    return tout


def pdf_facture(client_id, secret, invoice_id):
    """La facture en PDF Factur-X (convertie par SUPER PDP si elle a été reçue en XML)."""
    url = API + "invoices/%s?format=factur-x" % int(invoice_id)
    for essai in (0, 1):
        req = urllib.request.Request(
            url, headers={"Authorization": "Bearer " + jeton(client_id, secret, forcer=bool(essai)), "Accept": "application/pdf"}
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 401 and not essai:
                continue
            raise ErreurSuperPdp(_message(e))
        except (urllib.error.URLError, OSError) as e:
            raise ErreurSuperPdp("SUPER PDP injoignable (connexion internet ?) : %s" % e)


def societe(client_id, secret):
    """Essai de connexion : la société rattachée à l'application."""
    return _appel(client_id, secret, "GET", "companies/me")


def envoyer(client_id, secret, pdf, reference):
    """Dépose le PDF Factur-X ; renvoie la facture créée par SUPER PDP (avec son id)."""
    return _appel(client_id, secret, "POST", "invoices", {"external_id": reference}, pdf, "application/pdf")


def signaler_encaissee(client_id, secret, invoice_id):
    """Statut « Encaissée » (fr:212) : sans détail, SUPER PDP prend le total de la facture
    (sert à l'e-reporting des paiements, pour les prestations de services)."""
    return _appel(
        client_id,
        secret,
        "POST",
        "invoice_events",
        None,
        json.dumps({"invoice_id": int(invoice_id), "status_code": "fr:212"}).encode("utf-8"),
        "application/json",
    )


def libelle_statut(code, texte=""):
    code = str(code or "")
    return STATUTS.get(code) or texte or code


def dernier_statut(client_id, secret, invoice_id):
    """(code, libellé, date, erreur) du dernier évènement utile de la facture (les évènements arrivent
    par id croissant ; ceux du portail public ppf:* ne sont pas affichés)."""
    evts, apres = [], None
    for _ in range(20):
        j = _appel(
            client_id, secret, "GET", "invoice_events", {"invoice_id": invoice_id, "limit": 1000, "starting_after_id": apres}
        )
        page = [e for e in ((j.get("data") if isinstance(j, dict) else j) or []) if isinstance(e, dict)]
        evts += page
        if not page or not (isinstance(j, dict) and j.get("has_after")):
            break
        apres = page[-1].get("id")
    evts = [e for e in evts if not str(e.get("status_code") or "").startswith("ppf:")]
    if not evts:
        return None, None, None, None
    fr = [e for e in evts if str(e.get("status_code") or "").startswith("fr:")]
    e = (fr or evts)[-1]
    if any(x.get("status_code") in STATUTS_ERREUR for x in evts) and e.get("status_code") not in STATUTS_ERREUR:
        e = [x for x in evts if x.get("status_code") in STATUTS_ERREUR][-1]
    code = e.get("status_code")
    raison = ((e.get("data") or {}).get("reason") or "") if isinstance(e.get("data"), dict) else ""
    if not raison:
        for det in e.get("details") or []:
            notes = " ".join(c.get("content", "") for n in (det.get("notes") or []) for c in (n.get("contents") or []))
            raison = (det.get("reason") or "") + (" " + notes if notes else "")
            if raison.strip():
                break
    lib = libelle_statut(code, e.get("status_text"))
    return code, lib, e.get("created_at"), (raison.strip() if code in STATUTS_ERREUR else None)
