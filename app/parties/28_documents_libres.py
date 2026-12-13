# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.
"""Documents libres : attestations, formulaires de maintenance… sur un modèle entièrement personnalisé
(en-tête, corps, pied), rempli avec un client, un devis et/ou une facture."""

# Modèles rangés dans les paramètres du catalogue : catalogue.documents_libres = [{id, nom, mp, modifie_le}]
# mp = { entete: {hauteur, zones}, pied: {hauteur, zones}, corps: {html}, pages: {pagination} }  (voir mise-en-page.js)
NOM_ONGLET_DOCUMENTS = "Documents"


def _modeles_libres(c):
    return [
        m
        for m in ((params_courants(c).get("catalogue") or {}).get("documents_libres") or [])
        if isinstance(m, dict) and m.get("id")
    ]


def _ecrire_modeles_libres(c, modeles):
    ecrire_parametres(c, {"catalogue": {"documents_libres": modeles}})
    c.commit()


def _modele_libre(c, mid):
    for m in _modeles_libres(c):
        if m["id"] == mid:
            return m
    raise ErreurUtilisateur("Ce modèle de document n'existe plus.")


def _nettoyer_mp_libre(mp):
    """Textes des zones et du corps : mises en forme simples seulement (comme les en-têtes des devis)."""
    mp = mp if isinstance(mp, dict) else {}
    for partie in ("entete", "pied"):
        for z in (mp.get(partie) or {}).get("zones") or []:
            if isinstance(z, dict) and z.get("type") == "texte":
                z["html"] = nettoyer_html(z.get("html") or "")
    if isinstance(mp.get("corps"), dict):
        mp["corps"]["html"] = nettoyer_html(mp["corps"].get("html") or "")
    return mp


@route("GET", r"/api/documents-libres")
def r_documents_libres(c, corps, q):
    """Modèles de documents libres (attestations, formulaires…) et nom de leur onglet dans le catalogue."""
    cat = params_courants(c).get("catalogue") or {}
    return {
        "nom_onglet": (cat.get("nom_onglet_documents") or "").strip() or NOM_ONGLET_DOCUMENTS,
        "modeles": [
            {"id": m["id"], "nom": m.get("nom") or "Document", "modifie_le": m.get("modifie_le") or ""}
            for m in _modeles_libres(c)
        ],
    }


@route("GET", r"/api/documents-libres/(l[0-9a-z]+)")
def r_document_libre(c, corps, q, mid):
    """Un modèle de document libre (avec sa mise en page)."""
    return _modele_libre(c, mid)


@route("POST", r"/api/documents-libres")
def r_document_libre_creer(c, corps, q):
    """Nouveau modèle de document libre."""
    import time

    modeles = _modeles_libres(c)
    m = {
        "id": "l%x" % int(time.time() * 1000),
        "nom": str(corps.get("nom") or "Nouveau document").strip()[:120],
        "mp": _nettoyer_mp_libre(corps.get("mp")),
        "modifie_le": maintenant(),
    }
    modeles.append(m)
    _ecrire_modeles_libres(c, modeles)
    return m


@route("PUT", r"/api/documents-libres/(l[0-9a-z]+)")
def r_document_libre_modifier(c, corps, q, mid):
    """Renomme le modèle et/ou enregistre sa mise en page."""
    modeles = _modeles_libres(c)
    m = next((x for x in modeles if x["id"] == mid), None)
    if not m:
        raise ErreurUtilisateur("Ce modèle de document n'existe plus.")
    if corps.get("nom") is not None:
        m["nom"] = str(corps.get("nom")).strip()[:120] or m.get("nom") or "Document"
    if corps.get("mp") is not None:
        m["mp"] = _nettoyer_mp_libre(corps.get("mp"))
    m["modifie_le"] = maintenant()
    _ecrire_modeles_libres(c, modeles)
    return m


@route("POST", r"/api/documents-libres/(l[0-9a-z]+)/dupliquer")
def r_document_libre_dupliquer(c, corps, q, mid):
    """Copie d'un modèle de document libre."""
    import time

    modeles = _modeles_libres(c)
    m = _modele_libre(c, mid)
    copie = json.loads(json.dumps(m))
    copie.update(
        {"id": "l%x" % int(time.time() * 1000), "nom": (m.get("nom") or "Document") + " (copie)", "modifie_le": maintenant()}
    )
    modeles.append(copie)
    _ecrire_modeles_libres(c, modeles)
    return copie


@route("DELETE", r"/api/documents-libres/(l[0-9a-z]+)")
def r_document_libre_supprimer(c, corps, q, mid):
    """Supprime un modèle de document libre."""
    _ecrire_modeles_libres(c, [m for m in _modeles_libres(c) if m["id"] != mid])
    return {"ok": True}


def rendu_document_libre(c, mid, client_id=None, devis_id=None, facture_id=None):
    """Tout ce qu'il faut pour imprimer un document libre : modèle, entreprise, client, champs remplis.
    Champs : ceux de la facture si elle est choisie, sinon du devis ; le client choisi l'emporte pour les champs client."""
    import datetime as _dt

    params = params_courants(c)
    m = _modele_libre(c, mid) if mid else {"id": "", "nom": "Document", "mp": {}}
    principal = facture_id or devis_id
    if principal:
        res = api_document_rendu(c, int(principal), params)
        d = res["document"]
    else:
        d = {
            "id": 0,
            "type": "libre",
            "numero": "",
            "date_doc": _dt.date.today().isoformat(),
            "objet": "",
            "chantier_adresse": "",
            "interlocuteur": "",
            "lignes": [],
            "totaux": {},
        }
        res = {"document": d, "client": {}, "entreprise": params.get("entreprise", {}), "champs": {}}
    client = res.get("client") or {}
    if client_id:
        client = client_complet(c, int(client_id)) or client
    vide = {"total_ht": 0, "total_tva": 0, "total_ttc": 0, "echeances": [], "acompte_pct": 0, "acompte": 0, "solde": 0}
    vals = valeurs_champs(d, client, d.get("totaux") or vide, params) if principal else valeurs_champs(d, client, vide, params)
    if not principal:  # (pas de devis ni de facture : pas de montants ni de numéro)
        for k in (
            "numero",
            "objet",
            "total_ht",
            "total_tva",
            "total_ttc",
            "acompte_montant",
            "solde",
            "echeancier",
            "acompte_pourcentage",
            "validite_jours",
            "date_validite",
        ):
            vals[k] = ""
    if devis_id and facture_id:  # (les deux : le devis en plus, sous devis_…)
        dv = document_complet(c, int(devis_id))
        vals.update(
            {
                "devis_numero": dv.get("numero") or "",
                "devis_date": fmt_date(dv.get("date_doc") or ""),
                "devis_objet": dv.get("objet") or "",
                "devis_total_ttc": format_euros((dv.get("totaux") or {}).get("total_ttc") or 0),
            }
        )
    elif devis_id:
        vals.update(
            {
                "devis_numero": d.get("numero") or "",
                "devis_date": fmt_date(d.get("date_doc") or ""),
                "devis_objet": d.get("objet") or "",
                "devis_total_ttc": vals.get("total_ttc", ""),
            }
        )
    vals["date_jour"] = fmt_date(_dt.date.today().isoformat())
    nom = nom_client(client)
    res.update(
        {
            "client": client,
            "client_nom": nom,
            "champs": vals,
            "entreprise": params.get("entreprise", {}),
            "libre": {"id": m["id"], "nom": m.get("nom") or "Document", "mp": m.get("mp") or {}},
            "nom_fichier": re.sub(
                r'[\\/:*?"<>|\r\n\t]',
                " ",
                " - ".join(x for x in (vals["date_jour"].replace("/", "-"), m.get("nom") or "Document", nom) if x),
            ).strip()[:150],
        }
    )
    return res


@route("GET", r"/api/documents-libres/rendu")
def r_document_libre_rendu(c, corps, q):
    """Document libre rempli : ?modele=…&client=…&devis=…&facture=… (client, devis et facture facultatifs)."""
    ent = lambda k: int(q[k]) if str(q.get(k) or "").isdigit() else None
    return rendu_document_libre(c, q.get("modele") or "", ent("client"), ent("devis"), ent("facture"))


@route("POST", r"/api/documents-libres/pdf")
def r_document_libre_pdf(c, corps, q):
    """Crée le PDF d'un document libre dans le dossier des PDF des devis (sous-dossier « Documents »)."""
    import subprocess
    import tempfile
    import urllib.parse

    params = params_courants(c)
    exe = navigateur_pdf(params)
    if not exe:
        raise ErreurUtilisateur(message_sans_navigateur_pdf())
    choix = {k: corps.get(k) for k in ("modele", "client", "devis", "facture") if corps.get(k)}
    r = rendu_document_libre(
        c, choix.get("modele") or "", *(int(choix[k]) if choix.get(k) else None for k in ("client", "devis", "facture"))
    )
    base = (params.get("general", {}).get("dossier_pdf") or "").strip().strip('"') or os.path.join(
        os.path.expanduser("~"), "Documents", "BatiDevis", "Devis"
    )
    dossier = os.path.join(base, "Documents")
    os.makedirs(dossier, exist_ok=True)
    sortie = os.path.join(dossier, (r.get("nom_fichier") or "Document") + ".pdf")
    if params.get("general", {}).get("pdf_demander", True):
        dernier = params.get("general", {}).get("dernier_dossier_pdf_libres") or dossier
        choisi = fenetre_choix(
            {
                "titre": "Enregistrer le PDF",
                "types": [["PDF", "*.pdf"]],
                "enregistrer": True,
                "initial": os.path.join(dernier, os.path.basename(sortie)),
            }
        )
        if not choisi:
            return {"annule": True}
        sortie = choisi if choisi.lower().endswith(".pdf") else choisi + ".pdf"
        ecrire_parametres(c, {"general": {"dernier_dossier_pdf_libres": os.path.dirname(sortie)}})
        c.commit()
    url = "http://127.0.0.1:%d/impression.html?libre=1&pdf=1&%s" % (
        PORT,
        urllib.parse.urlencode({k: v for k, v in choix.items()}),
    )
    if verrou_actif():
        url += "&jeton=" + jeton_temporaire()
    profil = tempfile.mkdtemp(prefix="batidevis_pdf_")
    args = [
        exe,
        "--headless",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--user-data-dir=" + profil,
        "--no-pdf-header-footer",
        "--print-to-pdf-no-header",
        "--virtual-time-budget=15000",
        "--run-all-compositor-stages-before-draw",
        "--print-to-pdf=" + sortie,
        url,
    ]
    if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0:
        args.insert(1, "--no-sandbox")
    try:
        if os.path.exists(sortie):
            os.remove(sortie)
        subprocess.run(args, capture_output=True, timeout=45, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except PermissionError:
        raise ErreurUtilisateur("Le PDF est ouvert dans un autre programme : fermez-le puis recommencez.")
    except subprocess.TimeoutExpired:
        raise ErreurUtilisateur("La création du PDF a pris trop de temps. En attendant, utilisez « Imprimer ».")
    finally:
        import shutil

        shutil.rmtree(profil, ignore_errors=True)
    if not os.path.exists(sortie) or os.path.getsize(sortie) < 1000:
        raise ErreurUtilisateur("Le PDF n'a pas pu être créé. En attendant, utilisez « Imprimer ».")
    if corps.get("ouvrir", True):
        ouvrir_fichier(sortie)
    return {"chemin": sortie}
