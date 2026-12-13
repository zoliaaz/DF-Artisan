"""API standard AFNOR XP Z12-013 (version 1.3.0) : liaison avec une plateforme agréée qui la propose.
⚠ NON TESTÉ avec une vraie plateforme : écrit d'après les fichiers officiels (OpenAPI) du Forum National de la
Facture Électronique (github.com/fnfempe/France_RFE, Apache 2.0) ; à vérifier au premier essai réel.

Réglages donnés par la plateforme (Paramètres > Plateforme agréée) :
  - adresse du « Flow Service »      (ex. https://api.plateforme.fr/xxx/flow-service)
  - adresse du « Directory Service » (annuaire, facultatif)
  - adresse du jeton OAuth2 « client credentials », identifiant (client_id) et secret (client_secret)
  - identifiant d'organisation (en-tête Organization-Id, facultatif : plateformes multi-sociétés)

  - jeton   : POST <jeton> (grant_type=client_credentials)
  - essai   : GET  <flux>/v1/healthcheck, puis POST <flux>/v1/flows/search
  - envoi   : POST <flux>/v1/flows (multipart : flowInfo en JSON + file : le PDF Factur-X)
  - suivi   : POST <flux>/v1/flows/search (accusé de réception de notre envoi : Pending, Ok, Error),
              puis les cycles de vie reçus (CustomerInvoiceLC, entrants) : GET <flux>/v1/flows/{id} (CDAR)
  - annuaire: GET  <annuaire>/v1/siren/code-insee:{siren}
"""

import hashlib
import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid


class ErreurAfnor(Exception):
    pass


# statuts de cycle de vie (CDAR) de la réforme : code -> libellé
STATUTS_CYCLE = {
    "200": "Déposée",
    "201": "Émise par la plateforme",
    "202": "Reçue par la plateforme",
    "203": "Mise à disposition",
    "204": "Prise en charge",
    "205": "Approuvée",
    "206": "Approuvée partiellement",
    "207": "En litige",
    "208": "Suspendue",
    "209": "Complétée",
    "210": "Refusée",
    "211": "Paiement transmis",
    "212": "Encaissée",
    "213": "Rejetée",
    "214": "Visée",
    "501": "Irrecevable",
}
STATUTS_ERREUR = {"210", "213", "501"}

_jeton = {"cle": None, "valeur": None, "fin": 0.0}
_verrou = threading.Lock()


def _base(url):
    return (url or "").strip().rstrip("/")


def _message(e, quoi="La plateforme"):
    try:
        corps = e.read().decode("utf-8", "replace")
    except Exception:
        corps = ""
    detail = corps.strip()
    try:
        j = json.loads(corps)
        if isinstance(j, dict):
            detail = (
                j.get("errorMessage")
                or j.get("error_description")
                or j.get("message")
                or j.get("detail")
                or j.get("error")
                or detail
            )
            if isinstance(detail, (dict, list)):
                detail = json.dumps(detail, ensure_ascii=False)
    except ValueError:
        pass
    if e.code == 401:
        return "%s refuse la connexion (identifiant, secret ou adresse du jeton incorrects). %s" % (quoi, str(detail)[:300])
    if e.code == 404:
        return "%s : adresse introuvable (404). Vérifiez l'adresse du service dans Paramètres > Plateforme agréée. %s" % (
            quoi,
            str(detail)[:200],
        )
    return "%s : erreur %s — %s" % (quoi, e.code, str(detail)[:500] or e.reason)


def jeton(cfg, secret, forcer=False):
    url, cid = (cfg.get("url_jeton") or "").strip(), (cfg.get("client_id") or "").strip()
    if not url or not cid or not secret:
        raise ErreurAfnor("API AFNOR : indiquez l'adresse du jeton, l'identifiant et le secret (Paramètres > Plateforme agréée).")
    cle = (url, cid, secret)
    with _verrou:
        if not forcer and _jeton["cle"] == cle and _jeton["valeur"] and time.time() < _jeton["fin"] - 60:
            return _jeton["valeur"]
        import base64

        basic = base64.b64encode(
            ("%s:%s" % (urllib.parse.quote(cid, safe=""), urllib.parse.quote(secret, safe=""))).encode("utf-8")
        ).decode("ascii")
        # identifiants dans le corps, ou (refusé) dans l'en-tête « Basic » : les deux façons d'OAuth2
        essais = [
            ({"grant_type": "client_credentials", "client_id": cid, "client_secret": secret}, {}),
            ({"grant_type": "client_credentials"}, {"Authorization": "Basic " + basic}),
        ]
        j = {}
        for n, (champs, en_plus) in enumerate(essais):
            req = urllib.request.Request(
                url,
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
                raise ErreurAfnor(_message(e, "Le service de jeton"))
            except (urllib.error.URLError, OSError) as e:
                raise ErreurAfnor("Service de jeton injoignable (adresse ou connexion internet ?) : %s" % e)
        if not j.get("access_token"):
            raise ErreurAfnor("API AFNOR : pas de jeton d'accès dans la réponse du service de jeton.")
        _jeton.update(cle=cle, valeur=j["access_token"], fin=time.time() + int(j.get("expires_in") or 3600))
        return _jeton["valeur"]


def _appel(cfg, secret, methode, url, corps=None, type_corps=None, brut=False):
    for essai in (0, 1):
        en_tetes = {
            "Authorization": "Bearer " + jeton(cfg, secret, forcer=bool(essai)),
            "Accept": "application/json" if not brut else "*/*",
            "Request-Id": str(uuid.uuid4()),
        }
        if (cfg.get("organisation") or "").strip():
            en_tetes["Organization-Id"] = cfg["organisation"].strip()
        if type_corps:
            en_tetes["Content-Type"] = type_corps
        req = urllib.request.Request(url, data=corps, method=methode, headers=en_tetes)
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                donnees = r.read()
                if brut:
                    return donnees
                return json.loads(donnees.decode("utf-8")) if donnees else {}
        except urllib.error.HTTPError as e:
            if e.code == 401 and not essai:
                continue  # jeton expiré ou révoqué : on en redemande un, une fois
            raise ErreurAfnor(_message(e))
        except (urllib.error.URLError, OSError) as e:
            raise ErreurAfnor("Plateforme injoignable (adresse ou connexion internet ?) : %s" % e)


def _flux(cfg, chemin):
    b = _base(cfg.get("url_flux"))
    if not b:
        raise ErreurAfnor("API AFNOR : indiquez l'adresse du « Flow Service » (Paramètres > Plateforme agréée).")
    return b + chemin


def essai(cfg, secret):
    """Essai de connexion : service en marche (healthcheck), puis une recherche authentifiée."""
    try:
        with urllib.request.urlopen(
            urllib.request.Request(_flux(cfg, "/v1/healthcheck"), headers={"Accept": "application/json"}), timeout=30
        ):
            pass
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):  # (certaines plateformes demandent le jeton dès le healthcheck)
            raise ErreurAfnor(_message(e))
    except (urllib.error.URLError, OSError) as e:
        raise ErreurAfnor("Plateforme injoignable (adresse ou connexion internet ?) : %s" % e)
    depuis = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 86400))
    j = _appel(
        cfg,
        secret,
        "POST",
        _flux(cfg, "/v1/flows/search"),
        json.dumps({"limit": 1, "where": {"updatedAfter": depuis}}).encode("utf-8"),
        "application/json",
    )
    return {"ok": True, "flux_recents": len((j or {}).get("results") or [])}


def envoyer(cfg, secret, pdf, nom_fichier, numero):
    """Dépose le PDF Factur-X (EN16931) ; renvoie les informations du flux créé (flowId, submittedAt…).
    La règle de traitement (B2B, B2C…) est laissée au calcul de la plateforme."""
    info = {
        "trackingId": numero,
        "name": nom_fichier,
        "flowSyntax": "Factur-X",
        "flowProfile": "CIUS",
        "sha256": hashlib.sha256(pdf).hexdigest(),
    }
    limite = "----dfartisan" + uuid.uuid4().hex
    corps = (
        (
            "--%s\r\nContent-Disposition: form-data; name=\"flowInfo\"\r\nContent-Type: application/json\r\n\r\n%s\r\n"
            % (limite, json.dumps(info, ensure_ascii=False))
        ).encode("utf-8")
        + (
            "--%s\r\nContent-Disposition: form-data; name=\"file\"; filename=\"%s\"\r\nContent-Type: application/pdf\r\n\r\n"
            % (limite, nom_fichier.replace('"', ""))
        ).encode("utf-8")
        + pdf
        + ("\r\n--%s--\r\n" % limite).encode("ascii")
    )
    return _appel(cfg, secret, "POST", _flux(cfg, "/v1/flows"), corps, "multipart/form-data; boundary=" + limite)


def chercher(cfg, secret, where, limite=100):
    """Tous les flux correspondant aux critères (pages suivies)."""
    res, curseur = [], None
    for _ in range(50):
        params = {"limit": limite, "where": where}
        if curseur:
            params["cursor"] = curseur
        j = (
            _appel(cfg, secret, "POST", _flux(cfg, "/v1/flows/search"), json.dumps(params).encode("utf-8"), "application/json")
            or {}
        )
        res += [r for r in (j.get("results") or []) if isinstance(r, dict)]
        curseur = j.get("nextCursor")
        if not curseur:
            break
    return res


def accuse(cfg, secret, flow_id, numero):
    """Accusé de réception de notre envoi : (statut Pending/Ok/Error, détails lisibles)."""
    flux = [
        f
        for f in chercher(cfg, secret, {"trackingId": numero, "flowDirection": ["Out"]})
        if not flow_id or str(f.get("flowId")) == str(flow_id)
    ]
    if not flux:
        return None, ""
    a = flux[-1].get("acknowledgement") or {}
    details = "; ".join(
        "%s : %s" % (d.get("item") or d.get("reasonCode") or "", d.get("reasonMessage") or "")
        for d in (a.get("details") or [])
        if isinstance(d, dict)
    )
    return a.get("status"), details


def _cdar_statuts(xml):
    """Statuts lus dans un message de cycle de vie CDAR : [(numéro de facture, code, date)] (lecture tolérante)."""
    import xml.etree.ElementTree as ET

    try:
        racine = ET.fromstring(xml)
    except ET.ParseError:
        return []
    loc = lambda e: e.tag.rsplit("}", 1)[-1]
    out = []
    for doc in racine.iter():
        if loc(doc) != "ReferenceReferencedDocument":
            continue
        numero = code = date = None
        for e in doc.iter():
            n = loc(e)
            if n == "IssuerAssignedID" and not numero:
                numero = (e.text or "").strip()
            elif n in ("ProcessConditionCode", "StatusCode") and not code:
                code = (e.text or "").strip()
            elif n == "DateTimeString" and not date:
                date = (e.text or "").strip()
        if numero and code:
            out.append((numero, code, date))
    return out


def cycles_de_vie(cfg, secret, depuis_iso):
    """Statuts reçus depuis une date (flux CustomerInvoiceLC entrants) : [(numéro, code, date, flowId)]."""
    out = []
    for f in chercher(cfg, secret, {"updatedAfter": depuis_iso, "flowType": ["CustomerInvoiceLC"], "flowDirection": ["In"]}):
        fid = f.get("flowId")
        if not fid:
            continue
        brut = _appel(
            cfg, secret, "GET", _flux(cfg, "/v1/flows/%s?docType=Original" % urllib.parse.quote(str(fid), safe="")), brut=True
        )
        for numero, code, date in _cdar_statuts(brut):
            out.append((numero, code, date, fid))
    return out


def libelle_statut(code):
    code = re.sub(r"\D", "", str(code or ""))
    return STATUTS_CYCLE.get(code) or ("statut %s" % code if code else "")


def annuaire_siren(cfg, secret, siren):
    """Fiche de l'annuaire pour un SIREN (entreprise inscrite, plateforme de réception…)."""
    b = _base(cfg.get("url_annuaire"))
    if not b:
        raise ErreurAfnor(
            "API AFNOR : indiquez l'adresse du « Directory Service » (annuaire) dans Paramètres > Plateforme agréée."
        )
    siren = re.sub(r"\D", "", str(siren or ""))
    if len(siren) != 9:
        raise ErreurAfnor("SIREN à 9 chiffres attendu.")
    return _appel(cfg, secret, "GET", b + "/v1/siren/code-insee:" + siren)
