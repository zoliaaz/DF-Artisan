# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


@route("GET", r"/api/documents")
def r_documents(c, corps, q):
    return api_documents_liste(c, q.get("type", "devis"), q.get("q", ""))


@route("POST", r"/api/documents")
def r_document_creer(c, corps, q):
    return document_complet(c, api_document_creer(c, corps, params_courants(c)))


@route("GET", r"/api/documents/(\d+)")
def r_document(c, corps, q, did):
    return document_complet(c, int(did))


@route("PUT", r"/api/documents/(\d+)")
def r_document_maj(c, corps, q, did):
    api_document_enregistrer(c, int(did), corps)
    return document_complet(c, int(did))


@route("POST", r"/api/factures")
def r_facture_creer(c, corps, q):
    return document_complet(c, api_facture_creer(c, corps, params_courants(c)))


@route("POST", r"/api/documents/(\d+)/avoir")
def r_avoir_creer(c, corps, q, did):
    return document_complet(c, api_avoir_creer(c, int(did), params_courants(c)))


@route("POST", r"/api/documents/(\d+)/corriger")
def r_document_corriger(c, corps, q, did):
    nouveau, avoir = api_corriger(c, int(did), params_courants(c))
    return dict(document_complet(c, nouveau), avoir_numero=avoir)


@route("GET", r"/api/documents/(\d+)/controle")
def r_document_controle(c, corps, q, did):
    """Avant de valider une facture : ce qui manque, et le numéro qu'elle va prendre."""
    d = document_complet(c, int(did))
    return {
        "problemes": controles_emission(c, d),
        "numero": numero_facturation(c, avancer=False),
        "derniere_date": derniere_date_emise(c),
    }


def xml_facturx(c, did, params=None):
    """Données Factur-X (EN 16931) d'une facture émise."""
    import facturx

    d = document_complet(c, did)
    if d["type"] not in TYPES_FACTURATION or not d.get("emise_le"):
        raise ErreurUtilisateur("Le fichier Factur-X se fait pour une facture validée.")
    params = params_impression(c, d, params or params_courants(c))
    ids = []
    for p in d.get("postes") or []:
        if p.get("acompte_id") and p["acompte_id"] not in ids:
            ids.append(p["acompte_id"])
    d["_acomptes"] = [x for x in (resume_doc(c, i) for i in ids) if x]
    return facturx.construire_xml(
        d,
        d["client_fige"] or d["client"] or {},
        params.get("entreprise") or {},
        params.get("facture") or {},
        d.get("devis_origine"),
    )


@route("GET", r"/api/documents/(\d+)/facturx\.xml")
def r_document_facturx(c, corps, q, did):
    return xml_facturx(c, int(did)), "application/xml; charset=utf-8"


@route("POST", r"/api/documents/(\d+)/emettre")
def r_document_emettre(c, corps, q, did):
    if corps.get("date_doc"):
        api_document_enregistrer(c, int(did), {"date_doc": corps["date_doc"]})
    api_emettre(c, int(did), params_courants(c))
    return document_complet(c, int(did))


@route("POST", r"/api/documents/(\d+)/reglements")
def r_reglement_ajouter(c, corps, q, did):
    api_reglement(c, int(did), corps)
    c.commit()
    encaissement_superpdp(c, int(did))  # envoyée par l'API SUPER PDP et soldée : « Encaissée » (e-reporting)
    d = document_complet(c, int(did))
    suivi_web.synchroniser_facture(d)  # payée : date et mode de paiement dans le suivi
    return d


def reglement_depuis_banque(numero, montant, date_op, mode_banque, op_id):
    """Appelé par le suivi : entrée d'argent du relevé reliée à une facture client. Ajoute le règlement à la facture
    de DF artisan si elle a encore un reste dû (pas plus que ce reste), une seule fois par opération bancaire."""
    c = connexion()
    try:
        r = c.execute(
            "SELECT id FROM documents WHERE type='facture' AND emise_le IS NOT NULL AND UPPER(TRIM(numero))=UPPER(TRIM(?))",
            (numero,),
        ).fetchone()
        if not r:
            return False
        did = r["id"]
        marque = "Relevé bancaire (opération %s)" % op_id
        if c.execute("SELECT 1 FROM reglements WHERE document_id=? AND notes=?", (did, marque)).fetchone():
            return False
        d = document_complet(c, did)
        reste = d.get("reste")
        if reste is None or reste <= 0.004:
            return False
        if c.execute(
            "SELECT 1 FROM reglements WHERE document_id=? AND date_reglement=? AND ABS(montant-?)<0.005",
            (did, date_op, float(montant)),
        ).fetchone():
            return False  # déjà saisi à la main dans DF artisan
        mode = {"chèque": "cheque", "cheque": "cheque", "cb": "carte", "virement": "virement"}.get(
            (mode_banque or "").lower(), "virement" if not mode_banque else "autre"
        )
        api_reglement(
            c, did, {"montant": min(float(montant), float(reste)), "date_reglement": date_op, "mode": mode, "notes": marque}
        )
        c.commit()
        encaissement_superpdp(c, did)
        c.commit()
        suivi_web.synchroniser_facture(document_complet(c, did))
        return True
    finally:
        c.close()


suivi_web.REGLEMENT_DF = reglement_depuis_banque


@route("DELETE", r"/api/reglements/(\d+)")
def r_reglement_suppr(c, corps, q, rid):
    r = c.execute("SELECT document_id FROM reglements WHERE id=?", (int(rid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Règlement introuvable.")
    c.execute("DELETE FROM reglements WHERE id=?", (int(rid),))
    d = document_complet(c, r["document_id"])
    suivi_web.synchroniser_facture(d)
    return d


@route("GET", r"/api/devis/(\d+)/facturation")
def r_devis_facturation(c, corps, q, did):
    """Ce qui a déjà été facturé sur un devis : factures, acomptes, avoirs."""
    dv = document_complet(c, int(did))
    docs = []
    for r in c.execute("SELECT id FROM documents WHERE type='facture' AND origine_id=? ORDER BY date_doc, id", (dv["id"],)):
        f = document_complet(c, r["id"])
        docs.append(
            {
                k: f.get(k)
                for k in ("id", "numero", "genre", "date_doc", "emise_le", "statut", "total_ht", "total_ttc", "paye", "reste")
            }
        )
        for a in c.execute("SELECT id FROM documents WHERE type='avoir' AND origine_id=?", (r["id"],)):
            av = document_complet(c, a["id"])
            docs.append(
                {k: av.get(k) for k in ("id", "numero", "type", "date_doc", "emise_le", "statut", "total_ht", "total_ttc")}
            )
    t = dv["totaux"]
    acomptes = [x for x in docs if x.get("genre") == "acompte" and x.get("emise_le")]
    return {
        "documents": docs,
        "total_ttc": t["total_ttc"],
        "total_ht": t["total_ht"],
        "acomptes_ttc": float(sum(dec(x["total_ttc"]) for x in acomptes)),
        "pct_suggere": next((e["pct"] for e in t["echeances"] if not e["solde"]), 30) if t["echeances"] else 30,
    }


@route("POST", r"/api/documents/(\d+)/dupliquer")
def r_document_dupliquer(c, corps, q, did):
    return document_complet(c, api_document_dupliquer(c, int(did), params_courants(c)))


@route("DELETE", r"/api/documents/(\d+)")
def r_document_suppr(c, corps, q, did):
    d = c.execute("SELECT type, numero, statut, emise_le FROM documents WHERE id=?", (int(did),)).fetchone()
    if not d:
        return {"ok": True}
    if d["type"] in TYPES_FACTURATION:
        if d["emise_le"]:
            raise ErreurUtilisateur(
                "La facture %s est émise : elle ne peut pas être supprimée ici. Pour l'annuler, faites un avoir ; si c'est la dernière et "
                "qu'elle n'a été envoyée nulle part (ni plateforme agréée, ni client) : Paramètres > Réglages > Factures."
                % d["numero"]
                if d["type"] == "facture"
                else "L'avoir %s est émis : il ne peut pas être supprimé (obligation légale)." % d["numero"]
            )
        c.execute("DELETE FROM documents WHERE id=?", (int(did),))
        return {"ok": True}
    # un devis accepté, ou qui a une facture, ne se supprime pas
    if d["statut"] == "accepte":
        raise ErreurUtilisateur(
            "Le devis %s est accepté : il ne peut pas être supprimé. "
            "Si c'est une erreur, changez d'abord son état." % d["numero"]
        )
    fact = c.execute(
        "SELECT numero, emise_le FROM documents WHERE type='facture' AND origine_id=? LIMIT 1", (int(did),)
    ).fetchone()
    if fact:
        raise ErreurUtilisateur(
            "Le devis %s a une facture (%s) : il ne peut pas être supprimé."
            % (d["numero"], fact["numero"] if fact["emise_le"] else "brouillon")
        )
    c.execute("DELETE FROM documents WHERE id=?", (int(did),))
    # si c'était le dernier numéro attribué, on le rend (pas de trou dans la numérotation des devis)
    cpt = c.execute("SELECT prefixe, prochain FROM compteurs WHERE type=?", (d["type"],)).fetchone()
    if cpt and d["numero"] == "%s%d" % (cpt["prefixe"], cpt["prochain"] - 1):
        c.execute("UPDATE compteurs SET prochain=? WHERE type=?", (cpt["prochain"] - 1, d["type"]))
    return {"ok": True}
