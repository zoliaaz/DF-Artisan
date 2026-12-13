# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Champs {{...}} utilisables dans les textes (et plus tard dans l'éditeur de modèles)
# ---------------------------------------------------------------------------
LISTE_CHAMPS = [
    ("Document", "numero", "Numéro du document", "DE145"),
    ("Document", "date", "Date du document", "10/02/2026"),
    ("Document", "objet", "Objet", "Création de l'alimentation de la pompe du puits"),
    ("Document", "validite_jours", "Durée de validité (jours)", "30"),
    ("Document", "date_validite", "Date de fin de validité", "12/03/2026"),
    ("Document", "debut_travaux", "Début des travaux (texte libre)", "fin mars"),
    ("Document", "duree_intervention", "Durée estimée de l'intervention", "5-7h"),
    ("Chantier", "chantier_adresse", "Adresse du chantier", "11 Rue du traineau, 17250 GEAY"),
    ("Client", "client_nom", "Nom complet du client", "Monsieur Simonet Yannick"),
    ("Client", "client_adresse", "Adresse du client", "11 Rue du traineau"),
    ("Client", "client_cp", "Code postal du client", "17250"),
    ("Client", "client_ville", "Ville du client", "GEAY"),
    ("Client", "client_email", "E-mail du client", ""),
    ("Client", "client_telephone", "Téléphone du client", ""),
    ("Client", "client_siren", "SIREN du client", ""),
    ("Client", "client_tva_intra", "N° TVA intracommunautaire du client", ""),
    ("Montants", "total_ht", "Total HT", "452,29 €"),
    ("Montants", "total_tva", "Total TVA", "90,46 €"),
    ("Montants", "total_ttc", "Total TTC", "542,75 €"),
    ("Acompte", "acompte_pourcentage", "Pourcentage d'acompte", "30"),
    ("Acompte", "acompte_montant", "Montant de l'acompte", "162,83 €"),
    ("Acompte", "solde", "Solde à payer", "379,92 €"),
    (
        "Acompte",
        "echeancier",
        "Échéancier complet (une ligne par acompte, puis le solde)",
        "- d'un acompte de 30 % avant le début des travaux : 162,83 €",
    ),
    ("Entreprise", "entreprise_nom", "Nom commercial", "Mon entreprise"),
    ("Entreprise", "entreprise_forme", "Forme juridique", "EIRL"),
    ("Entreprise", "entreprise_activite", "Activité", "Installation électrique générale"),
    ("Entreprise", "entreprise_dirigeant", "Dirigeant", ""),
    ("Entreprise", "entreprise_adresse", "Adresse de l'entreprise", ""),
    ("Entreprise", "entreprise_cp", "Code postal de l'entreprise", ""),
    ("Entreprise", "entreprise_ville", "Ville de l'entreprise", ""),
    ("Entreprise", "entreprise_telephone", "Téléphone de l'entreprise", ""),
    ("Entreprise", "entreprise_email", "E-mail de l'entreprise", ""),
    ("Entreprise", "entreprise_tva", "N° TVA de l'entreprise", ""),
    ("Entreprise", "entreprise_siret", "SIRET", ""),
    ("Entreprise", "entreprise_siren", "SIREN", ""),
    ("Entreprise", "entreprise_rm", "RM", ""),
    ("Entreprise", "entreprise_iban", "IBAN", ""),
    ("Entreprise", "entreprise_bic", "BIC", ""),
    ("Client", "interlocuteur", "Interlocuteur chez le client", ""),
    ("Facture", "type_operation", "Type d'opération (services, biens, mixte)", "opération mixte"),
    ("Facture", "date_travaux", "Date de fin des travaux (début pour un acompte)", "26/10/2026"),
    ("Facture", "date_echeance", "Date limite de paiement", "27/11/2026"),
    ("Facture", "delai_paiement", "Délai de paiement (jours)", "30"),
    ("Facture", "delai_paiement_texte", "Délai de paiement en toutes lettres (ex. 30 jours fin de mois)", "30 jours fin de mois"),
    (
        "Facture",
        "acquittee",
        "« Facture acquittée par … le … » (si elle est payée)",
        "Facture acquittée par virement le 20/03/2026.",
    ),
    ("Facture", "tva_debits", "Mention TVA sur les débits (si l'option est choisie)", ""),
    ("Facture", "devis_numero", "N° du devis d'origine", "DE034"),
    ("Facture", "facture_origine", "Avoir : n° de la facture corrigée", "FAC012"),
    ("Facture", "date_facture_origine", "Avoir : date de la facture corrigée", "27/10/2026"),
    ("Facture", "reste_a_payer", "Reste à payer", "408,00 €"),
    ("Divers", "date_jour", "Date du jour (impression)", "09/11/2026"),
    ("Divers", "devis_date", "Date du devis (documents libres)", "02/10/2026"),
    ("Divers", "devis_objet", "Objet du devis (documents libres)", "Mise en sécurité du tableau"),
    ("Divers", "devis_total_ttc", "Total TTC du devis (documents libres)", "1 250,00 €"),
]
NATURES_OPERATION = {"services": "prestation de services", "biens": "livraison de biens", "mixte": "opération mixte"}
MODES_REGLEMENT = {"virement": "virement", "cheque": "chèque", "especes": "espèces", "carte": "carte bancaire", "autre": "autre"}
TYPES_FACTURATION = ("facture", "avoir")


def fmt_date(iso):
    try:
        a, m, j = iso[:10].split("-")
        return "%s/%s/%s" % (j, m, a)
    except Exception:
        return iso or ""


def valeurs_champs(doc, client, totaux, params):
    import datetime as _dt

    ent = params.get("entreprise", {})
    try:
        d = _dt.date.fromisoformat(doc["date_doc"][:10])
        fin = (d + _dt.timedelta(days=int(doc.get("validite_jours") or 0))).isoformat()
    except Exception:
        fin = ""
    cl = client or {}
    return {
        "numero": doc.get("numero", ""),
        "date": fmt_date(doc.get("date_doc", "")),
        "objet": doc.get("objet", ""),
        "validite_jours": str(doc.get("validite_jours") or ""),
        "date_validite": fmt_date(fin),
        "chantier_adresse": doc.get("chantier_adresse", ""),
        "client_nom": nom_client(cl),
        "client_adresse": cl.get("adresse", ""),
        "client_cp": cl.get("cp", ""),
        "client_ville": cl.get("ville", ""),
        "client_email": cl.get("email", ""),
        "client_telephone": cl.get("telephone", ""),
        "client_siren": cl.get("siren", "") or "",
        "client_tva_intra": cl.get("tva_intra", "") or "",
        "total_ht": format_euros(totaux["total_ht"]),
        "total_tva": format_euros(totaux["total_tva"]),
        "total_ttc": format_euros(totaux["total_ttc"]),
        "debut_travaux": doc.get("debut_travaux") or "",
        "duree_intervention": doc.get("duree_intervention") or "",
        "echeancier": texte_echeancier(totaux.get("echeances") or []),
        "acompte_pourcentage": ("%g" % totaux["acompte_pct"]).replace(".", ","),
        # (facture : les acomptes facturés sur le devis ; facture d'acompte : son montant)
        "acompte_montant": (
            format_euros(totaux["acompte"])
            if doc.get("type") not in ("facture", "avoir")
            else (
                format_euros(totaux["total_ht" if doc.get("autoliquidation") else "total_ttc"])
                if doc.get("genre") == "acompte"
                else format_euros(doc.get("acomptes_ttc") or 0)
            )
        ),
        "solde": format_euros(totaux["solde"]),
        "entreprise_nom": ent.get("nom_commercial", ""),
        "entreprise_forme": ent.get("forme", ""),
        "entreprise_activite": ent.get("activite", ""),
        "entreprise_dirigeant": ent.get("dirigeant", ""),
        "entreprise_adresse": ent.get("adresse", ""),
        "entreprise_cp": ent.get("cp", ""),
        "entreprise_ville": ent.get("ville", ""),
        "entreprise_telephone": ent.get("telephone", ""),
        "entreprise_email": ent.get("email", ""),
        "entreprise_tva": ent.get("tva_intra", ""),
        "entreprise_siret": ent.get("siret", ""),
        "entreprise_siren": ent.get("siren", ""),
        "entreprise_rm": ent.get("rm", ""),
        "entreprise_iban": ent.get("iban", ""),
        "entreprise_bic": ent.get("bic", ""),
        "interlocuteur": doc.get("interlocuteur") or "",
        # factures
        "type_operation": NATURES_OPERATION.get(doc.get("nature_operation") or "", ""),
        "date_travaux": fmt_date(doc.get("date_travaux") or ""),
        "date_echeance": fmt_date(doc.get("date_echeance") or ""),
        "delai_paiement": str(delai_client(client if isinstance(client, dict) else {}, params)[0]),
        "delai_paiement_texte": "%d jours%s"
        % (
            delai_client(client if isinstance(client, dict) else {}, params)[0],
            " fin de mois" if delai_client(client if isinstance(client, dict) else {}, params)[1] else "",
        ),
        "acquittee": texte_acquittee(doc),
        "tva_debits": (
            ((params.get("facture") or {}).get("mention_tva_debits") or "")
            if (params.get("facture") or {}).get("tva_debits")
            else ""
        ),
        "devis_numero": ((doc.get("devis_origine") or {}).get("numero") or ""),
        "facture_origine": ((doc.get("facture_origine") or {}).get("numero") or ""),
        "date_facture_origine": fmt_date((doc.get("facture_origine") or {}).get("date_doc") or ""),
        "reste_a_payer": format_euros(doc["reste"]) if doc.get("reste") is not None else "",
        "date_jour": fmt_date(_dt.date.today().isoformat()),
        # champs libres du document (nommés dans les Paramètres)
        **{
            "libre%d" % (i + 1): str((doc.get("champs_libres") or {}).get("libre%d" % (i + 1)) or "")
            for i in range(NB_CHAMPS_LIBRES)
        },
    }


def modes_payes(regs):
    """Modes de paiement des règlements, dans l'ordre : ["virement", "chèque n° 1234567"] (« chèques n° 12 et 34 »)."""
    modes, cheques = [], []
    for r in regs:
        if (r.get("mode") or "") == "cheque":
            if "cheque" not in modes:
                modes.append("cheque")
            if (r.get("numero") or "").strip():
                cheques.append(r["numero"].strip())
            continue
        m = MODES_REGLEMENT.get(r.get("mode") or "", r.get("mode") or "")
        if m and m != "autre" and m not in modes:
            modes.append(m)
    nb_cheques = sum(1 for r in regs if (r.get("mode") or "") == "cheque")
    out = []
    for m in modes:
        if m == "cheque":
            m = ("chèques" if nb_cheques > 1 else "chèque") + ((" n° " + " et ".join(cheques)) if cheques else "")
        out.append(m)
    return out


def texte_acquittee(doc):
    """« Facture acquittée par virement le 20/03/2026. » quand les règlements couvrent la facture."""
    regs = doc.get("reglements") or []
    if (
        doc.get("type") != "facture"
        or not regs
        or doc.get("reste") is None
        or doc["reste"] > 0.004
        or not doc.get("totaux", {}).get("total_ttc")
    ):
        return ""
    modes = modes_payes(regs)
    dernier = max(r["date_reglement"] for r in regs)
    return "Facture acquittée%s le %s." % ((" par " + " et ".join(modes)) if modes else "", fmt_date(dernier))


def texte_echeancier(echeances):
    lignes = []
    for e in echeances:
        if e["solde"]:
            lignes.append("- du solde %s : %s" % (e["libelle"], format_euros(e["montant"])))
        else:
            pct = ("%g" % e["pct"]).replace(".", ",")
            lignes.append("- d'un acompte de %s %% %s : %s" % (pct, e["libelle"], format_euros(e["montant"])))
    return "\n".join(lignes)


RE_CHAMP = re.compile(r"\{\{\s*([a-z_]+[0-9]*)\s*\}\}")


def remplir(texte, valeurs, serrer=False):
    """Remplace les {{champs}}. Une ligne dont TOUS les champs sont vides est retirée
    (ex. « La durée de l'intervention est estimée à {{duree_intervention}}. » si la durée n'est pas saisie).
    serrer (factures) : la ligne vide qui suit une ligne retirée l'est aussi, s'il y en a déjà une avant."""
    out = []
    retiree = False
    # (délai « 30 jours fin de mois » d'un client : « {{delai_paiement}} jours » des conclusions devient le texte complet)
    texte = re.sub(r"\{\{\s*delai_paiement\s*\}\}\s*jours", "{{delai_paiement_texte}}", texte or "")
    for ligne in (texte or "").split("\n"):
        champs = RE_CHAMP.findall(ligne)
        if champs and all(not valeurs.get(ch, "x") for ch in champs):
            retiree = True
            continue
        if serrer and retiree and not ligne.strip() and (not out or not out[-1].strip()):
            continue
        retiree = False
        out.append(RE_CHAMP.sub(lambda m: valeurs.get(m.group(1), m.group(0)), ligne))
    while serrer and out and not out[-1].strip():
        out.pop()
    return "\n".join(out)


def champs_inconnus(texte):
    connus = {c[1] for c in LISTE_CHAMPS} | {"libre%d" % (i + 1) for i in range(NB_CHAMPS_LIBRES)}
    return sorted({m.group(1) for m in RE_CHAMP.finditer(texte or "") if m.group(1) not in connus})
