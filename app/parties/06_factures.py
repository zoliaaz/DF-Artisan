# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Factures (v0.7) : facture d'un devis, facture d'acompte, facture libre, avoir.
# Numéro attribué à la validation (« émission »), dans l'ordre des dates, sans trou ;
# une facture émise ne se modifie plus et ne se supprime pas : on la corrige par un avoir.
# ---------------------------------------------------------------------------
def modele_conclusion(c, type_doc, autoliquidation):
    """1re conclusion de cette sorte (ordre de la liste des Paramètres), avec ou sans autoliquidation."""
    rows = c.execute("SELECT * FROM modeles_texte WHERE type_doc=? ORDER BY position, id", (type_doc,)).fetchall()
    for r in rows:
        if r["autoliquidation"] is not None and bool(r["autoliquidation"]) == bool(autoliquidation):
            return r
    for r in rows:
        if r["autoliquidation"] is None:
            return r
    return rows[0] if rows else None


def inserer_document(c, doc):
    """Nouveau document de facturation : numéro provisoire (le vrai est attribué à l'émission)."""
    import uuid

    doc["numero"] = "~" + uuid.uuid4().hex[:12]
    cur = c.execute("INSERT INTO documents(%s) VALUES (%s)" % (", ".join(doc), ", ".join("?" * len(doc))), list(doc.values()))
    did = cur.lastrowid
    c.execute("UPDATE documents SET numero=? WHERE id=?", ("~%d" % did, did))
    return did


def lignes_sans_options(lignes):
    """Lignes du devis à facturer : les options (et le contenu des lots en option) ne sont pas reprises."""
    from calcul import options_effectives

    opts = options_effectives(lignes)
    return [dict(l, verrouille=0, option=0) for i, l in enumerate(lignes) if not opts[i]]


def delai_client(cl, params):
    """(jours, fin de mois) du délai de paiement : celui du client s'il en a un, sinon celui des Paramètres."""
    fp = (params or {}).get("facture") or {}
    cl = cl or {}
    jours = (
        int(dec(cl["echeance_jours"]))
        if cl.get("echeance_jours") not in (None, "")
        else int(dec(fp.get("delai_paiement") if fp.get("delai_paiement") not in (None, "") else 30))
    )
    return jours, bool(cl.get("echeance_fin_mois"))


def date_echeance(date_iso, cl, params):
    """Date limite de paiement : date de la facture + délai ; « fin de mois » : le dernier jour de ce mois-là."""
    import calendar
    import datetime as _dt

    jours, fin_mois = delai_client(cl, params)
    d = _dt.date.fromisoformat(str(date_iso)[:10]) + _dt.timedelta(days=jours)
    if fin_mois:
        d = d.replace(day=calendar.monthrange(d.year, d.month)[1])
    return d.isoformat()


def api_facture_creer(c, v, params):
    import datetime as _dt

    fp = params.get("facture") or {}
    genre = v.get("genre") if v.get("genre") in ("acompte", "situation") else ""
    if genre == "situation" and not v.get("devis_id"):
        raise ErreurUtilisateur("Une facture de situation se fait depuis un devis.")
    aujourdhui = _dt.date.today()
    delai = int(dec(fp.get("delai_paiement") if fp.get("delai_paiement") not in (None, "") else 30))
    now = maintenant()
    doc = {
        "type": "facture",
        "genre": genre,
        "date_doc": aujourdhui.isoformat(),
        "statut": "brouillon",
        "client_id": v.get("client_id") or None,
        "objet": "",
        "chantier_adresse": "",
        "nature_operation": fp.get("nature_operation") or "mixte",
        "date_echeance": (aujourdhui + _dt.timedelta(days=delai)).isoformat(),
        "mention_gratuit": 0,
        "validite_jours": 0,
        "acompte_pct": 0,
        "echeancier": "[]",
        "texte_libre": "",
        "note_entete": "",
        "cree_le": now,
        "modifie_le": now,
    }
    dv = None
    if v.get("devis_id"):
        dv = document_complet(c, int(v["devis_id"]))
        if dv["type"] != "devis":
            raise ErreurUtilisateur("Ce document n'est pas un devis.")
        for k in (
            "client_id",
            "objet",
            "chantier_adresse",
            "interlocuteur",
            "ref_libre",
            "autoliquidation",
            "mention_tva_reduite",
        ):
            doc[k] = dv.get(k)
        doc["champs_libres"] = json.dumps(dv.get("champs_libres") or {}, ensure_ascii=False)
        doc["origine_id"] = dv["id"]
    cl = ligne_client(c, doc["client_id"])
    doc["client_fige"] = json.dumps(cl, ensure_ascii=False) if cl else None
    doc["date_echeance"] = date_echeance(doc["date_doc"], cl, params)  # (délai propre au client, s'il en a un)
    m = modele_conclusion(c, genre or "facture", doc.get("autoliquidation"))
    if m:
        doc["texte_conditions"], doc["modele_id"] = m["contenu"], m["id"]
    did = inserer_document(c, doc)
    lignes, postes = [], []
    if dv and genre == "acompte":
        # acompte : un pourcentage du devis (ou un montant TTC), réparti sur ses taux de TVA
        t = dv["totaux"]
        if v.get("montant_ttc") not in (None, ""):
            ttc = dec(v["montant_ttc"])
            pct = ttc * Decimal("100") / dec(t["total_ttc"]) if t["total_ttc"] else Decimal("0")
        else:
            pct = dec(v.get("pct") if v.get("pct") not in (None, "") else 30)
        if pct <= 0:
            raise ErreurUtilisateur("Indiquez le pourcentage ou le montant de l'acompte.")
        lib = (v.get("designation") or "").strip() or "Facture d'acompte avant début des travaux"
        details = [x for x in t["detail_tva"] if x["base"]] or [{"taux": 20, "base": 0}]
        for x in details:
            base = arrondi(dec(x["base"]) * pct / Decimal("100"))
            lignes.append(
                {
                    "type": "ligne",
                    "designation": lib + (" (TVA %s %%)" % ("%g" % x["taux"]).replace(".", ",") if len(details) > 1 else ""),
                    "unite": "FF",
                    "quantite": 1,
                    "prix_unitaire": float(base),
                    "tva": x["taux"],
                }
            )
        if v.get("montant_ttc") not in (None, "") and len(lignes) == 1 and not doc.get("autoliquidation"):
            # montant TTC demandé : le HT est ajusté au centime près pour tomber juste
            taux = dec(lignes[0]["tva"])
            ht = arrondi(dec(v["montant_ttc"]) / (Decimal("1") + taux / Decimal("100")))
            for essai in (ht, ht - Decimal("0.01"), ht + Decimal("0.01")):
                if arrondi(essai + arrondi(essai * taux / Decimal("100"))) == arrondi(dec(v["montant_ttc"])):
                    ht = essai
                    break
            lignes[0]["prix_unitaire"] = float(ht)
    elif dv:
        lignes, postes = lignes_postes_facture(c, dv, genre, v)
    api_document_enregistrer(c, did, {"lignes": lignes, "postes": postes}, force=True)
    return did


def remise_dans_les_prix(lignes, postes):
    """Remise (ou plus-value, arrondi) du pied du devis répartie dans les prix des lignes, à chaque taux de TVA :
    une situation se calcule alors directement sur le montant final du devis."""
    t0 = calculer_totaux([dict(l) for l in lignes])
    t1 = calculer_totaux([dict(l) for l in lignes], postes=postes)
    avant = {x["taux"]: dec(x["base"]) for x in t0["detail_tva"]}
    apres = {x["taux"]: dec(x["base"]) for x in t1["detail_tva"]}
    for l in lignes:
        if l.get("type") not in ("ligne", "tache"):
            continue
        taux = float(dec(l.get("tva")))
        if not avant.get(taux):
            continue
        k = apres.get(taux, Decimal("0")) / avant[taux]
        if k != 1:
            l["prix_unitaire"] = float(arrondi(dec(l.get("prix_unitaire")) * k))
            if l.get("type") == "tache":
                l["prix_impose"] = 1  # (le prix ne suit plus la composition)


def lignes_postes_facture(c, dv, genre, v):
    """Lignes et postes d'une facture faite depuis un devis : facture (totale, ou solde après acomptes et situations)
    ou facture de situation (lignes du devis, ou de la situation précédente, avec leur % d'avancement cumulé).
    Une situation reprend les travaux cumulés, la remise du devis comprise dans les prix ; la situation précédente est
    déduite, et les acomptes en entier (dans la limite de ce que facture la situation)."""
    sits = situations_du_devis(c, dv["id"])
    prec = document_complet(c, sits[-1]["id"]) if sits else None
    marche = dec(calculer_totaux(lignes_sans_options(dv["lignes"]))["total_lignes_ht"])
    if prec:
        lignes = [dict(l, verrouille=0) for l in prec["lignes"]]
    else:
        lignes = lignes_sans_options(dv["lignes"])
    for l in lignes:
        l.pop("id", None)
    postes_devis = postes_travaux(dv.get("postes"))
    # remise (ou plus-value) du devis et situations : elle est mise dans les prix des lignes, pas étalée en ligne
    # « Remise » sur chaque situation (sauf pour un chantier commencé avec une version qui l'étalait)
    ancien_style = bool(prec and postes_travaux(prec.get("postes")))
    if postes_devis and not ancien_style and (genre == "situation" or (prec and not genre)):
        if not prec:
            remise_dans_les_prix(lignes, postes_devis)
        postes_devis = []
    if genre == "situation":
        pct = v.get("pct")
        for l in lignes:
            if l.get("type") not in ("ligne", "tache"):
                l["avancement"] = l["avancement_prec"] = None
                continue
            avant = (
                float(dec(l.get("avancement"))) if prec and l.get("avancement") not in (None, "") else (100.0 if prec else 0.0)
            )
            l["avancement_prec"] = avant
            l["avancement"] = max(avant, min(100.0, float(dec(pct)))) if pct not in (None, "") else avant
        # (chantier commencé avec une version qui étalait la remise : en pourcentage telle quelle, en montant au prorata)
        postes = []
        for p in postes_devis:
            p = dict(p)
            if p.get("mode") != "pct":
                p["prorata"] = {"montant": float(dec(p.get("montant"))), "marche": float(marche), "deja": 0}
            postes.append(p)
    else:
        for l in lignes:
            l["avancement"] = l["avancement_prec"] = None
        postes = [dict(p) for p in postes_devis]
        if prec and not ancien_style and postes_travaux(dv.get("postes")):
            # remise mise dans les prix : quelques centimes d'écart possibles avec le devis, rattrapés ici
            voulu = {x["taux"]: dec(x["base"]) for x in dv["totaux"]["detail_tva"]}
            fait = {x["taux"]: dec(x["base"]) for x in calculer_totaux(lignes)["detail_tva"]}
            for taux in sorted(set(voulu) | set(fait), reverse=True):
                ecart = arrondi(voulu.get(taux, Decimal("0")) - fait.get(taux, Decimal("0")))
                if ecart and abs(ecart) <= 1:
                    postes.append(
                        {"designation": "Arrondi", "mode": "montant", "montant": float(ecart), "tva": taux, "arrondi": True}
                    )
    deja_lignes = Decimal("0")
    if prec:
        # situation précédente déduite : ses travaux cumulés, à chaque taux de TVA
        bases, tp = travaux_document(prec)
        deja_lignes = dec(tp["total_lignes_ht"])
        for taux in sorted(bases, reverse=True):
            postes.append(
                {
                    "designation": "Situation %s déduite (travaux au %s)" % (prec["numero"], fmt_date(prec["date_doc"])),
                    "mode": "montant",
                    "montant": float(-bases[taux]),
                    "tva": taux,
                    "situation_id": prec["id"],
                }
            )
    # acomptes déjà facturés : déduits (HT, à leur taux de TVA) ; sur une situation, au prorata de l'avancement ;
    # sur la facture finale, ce qui n'a pas encore été déduit par les situations
    for a in acomptes_du_devis(c, dv["id"]):
        if not a["emise_le"]:
            continue
        fa = document_complet(c, a["id"])
        deja = acompte_deja_deduit(c, fa["id"], sits)
        for x in fa["totaux"]["detail_tva"]:
            if not x["base"]:
                continue
            base = dec(x["base"])
            reste = arrondi(base - deja.get(x["taux"], Decimal("0")))
            if genre == "situation":
                # l'acompte a été payé en entier avant les travaux : déduit en entier, sans rendre la situation négative
                # (ce qui ne tient pas sur cette situation passe sur la suivante)
                if reste > 0:
                    part = base / sum((dec(y["base"]) for y in fa["totaux"]["detail_tva"] if y["base"]), Decimal("0"))
                    postes.append(
                        {
                            "designation": "Acompte %s déduit" % fa["numero"] + (" (reste)" if deja else ""),
                            "mode": "montant",
                            "montant": float(-reste),
                            "tva": x["taux"],
                            "acompte_id": fa["id"],
                            "plafond": {"montant": float(reste), "deja": float(deja_lignes), "part": float(part)},
                        }
                    )
            else:
                if reste:
                    postes.append(
                        {
                            "designation": "Acompte %s déduit" % fa["numero"] + (" (reste)" if deja else ""),
                            "mode": "montant",
                            "montant": float(-reste),
                            "tva": x["taux"],
                            "acompte_id": fa["id"],
                        }
                    )
    return lignes, postes


def api_avoir_creer(c, facture_id, params):
    import datetime as _dt

    f = document_complet(c, facture_id)
    if f["type"] != "facture" or not f.get("emise_le"):
        raise ErreurUtilisateur("Un avoir se fait sur une facture émise.")
    now = maintenant()
    doc = {
        "type": "avoir",
        "genre": "",
        "date_doc": _dt.date.today().isoformat(),
        "statut": "brouillon",
        "origine_id": f["id"],
        "nature_operation": f.get("nature_operation") or "",
        "date_travaux": f.get("date_travaux") or "",
        "date_echeance": "",
        "mention_gratuit": 0,
        "validite_jours": 0,
        "acompte_pct": 0,
        "echeancier": "[]",
        "texte_libre": "",
        "note_entete": "",
        "cree_le": now,
        "modifie_le": now,
    }
    for k in (
        "client_id",
        "client_fige",
        "objet",
        "chantier_adresse",
        "interlocuteur",
        "ref_libre",
        "autoliquidation",
        "mention_tva_reduite",
    ):
        doc[k] = (
            f.get(k)
            if k != "client_fige"
            else (json.dumps(f["client_fige"], ensure_ascii=False) if f.get("client_fige") else None)
        )
    doc["champs_libres"] = json.dumps(f.get("champs_libres") or {}, ensure_ascii=False)
    m = modele_conclusion(c, "avoir", doc.get("autoliquidation"))
    if m:
        doc["texte_conditions"], doc["modele_id"] = m["contenu"], m["id"]
    did = inserer_document(c, doc)
    api_document_enregistrer(
        c, did, {"lignes": [dict(l, verrouille=0) for l in f["lignes"]], "postes": f.get("postes") or []}, force=True
    )
    return did


def api_corriger(c, facture_id, params):
    """Corriger une facture émise : un avoir l'annule (validé tout de suite) et une copie modifiable est créée,
    qui recevra un nouveau numéro à sa validation. Les règlements passent sur la copie."""
    import datetime as _dt

    f = document_complet(c, facture_id)
    if f["type"] != "facture" or not f.get("emise_le"):
        raise ErreurUtilisateur("Seule une facture validée se corrige ainsi (un brouillon se modifie directement).")
    if c.execute(
        "SELECT 1 FROM documents WHERE type='avoir' AND origine_id=? AND emise_le IS NOT NULL", (facture_id,)
    ).fetchone():
        raise ErreurUtilisateur("Cette facture a déjà un avoir.")
    av = api_avoir_creer(c, facture_id, params)
    api_document_enregistrer(c, av, {"date_doc": max(_dt.date.today().isoformat(), derniere_date_emise(c))}, force=True)
    api_emettre(c, av, params)
    now = maintenant()
    doc = {"type": "facture", "statut": "brouillon", "date_doc": _dt.date.today().isoformat(), "cree_le": now, "modifie_le": now}
    for k in (
        "genre",
        "origine_id",
        "client_id",
        "client_fige",
        "objet",
        "chantier_adresse",
        "interlocuteur",
        "ref_libre",
        "autoliquidation",
        "mention_tva_reduite",
        "nature_operation",
        "date_travaux",
        "date_echeance",
        "texte_conditions",
        "texte_libre",
        "note_entete",
        "modele_id",
        "mention_gratuit",
        "validite_jours",
        "acompte_pct",
    ):
        v = f.get(k)
        doc[k] = json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
    doc["champs_libres"] = json.dumps(f.get("champs_libres") or {}, ensure_ascii=False)
    doc["echeancier"] = "[]"
    nouveau = inserer_document(c, doc)
    api_document_enregistrer(
        c, nouveau, {"lignes": [dict(l, verrouille=0) for l in f["lignes"]], "postes": f.get("postes") or []}, force=True
    )
    c.execute("UPDATE reglements SET document_id=? WHERE document_id=?", (nouveau, facture_id))
    return nouveau, resume_doc(c, av)["numero"]


def derniere_date_emise(c, type_doc=None):
    """Date de la dernière facture ou du dernier avoir émis (une seule suite de numéros pour les deux)."""
    r = c.execute("SELECT MAX(date_doc) FROM documents WHERE type IN ('facture', 'avoir') AND emise_le IS NOT NULL").fetchone()
    return r[0] or ""


def numero_facturation(c, avancer=True):
    """Prochain numéro de la suite des factures (FAC…), commune aux factures et aux avoirs ; saute un numéro déjà pris."""
    r = c.execute("SELECT prefixe, prochain FROM compteurs WHERE type='facture'").fetchone()
    prefixe, n = r["prefixe"], r["prochain"]
    while c.execute(
        "SELECT 1 FROM documents WHERE type IN ('facture', 'avoir') AND numero=?", ("%s%d" % (prefixe, n),)
    ).fetchone():
        n += 1
    if avancer:
        c.execute("UPDATE compteurs SET prochain=? WHERE type='facture'", (n + 1,))
    return "%s%d" % (prefixe, n)


def controles_emission(c, d):
    """Ce qui empêche d'émettre la facture (liste de phrases) ; vide = tout va bien."""
    import datetime as _dt

    pb = []
    cl = d["client"] or d["client_fige"]
    if not cl:
        pb.append("choisissez le client")
    if not any(l["type"] in ("ligne", "tache") for l in d["lignes"]) and not d.get("postes"):
        pb.append("la facture n'a aucune ligne")
    if d["type"] == "avoir" and d["totaux"]["total_ttc"] <= 0:
        pb.append("le montant d'un avoir doit être positif")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", d.get("date_doc") or ""):
        pb.append("date invalide")
    else:
        if d["date_doc"] > _dt.date.today().isoformat():
            pb.append("la date ne peut pas être dans le futur")
        der = derniere_date_emise(c, d["type"])
        if der and d["date_doc"] < der:
            pb.append(
                "la date doit être le %s ou après (date de la dernière facture ou du dernier avoir : les numéros suivent l'ordre des dates)"
                % fmt_date(der)
            )
    if d["type"] == "facture" and not d.get("date_echeance"):
        pb.append("indiquez la date limite de paiement")
    if d.get("date_echeance") and d.get("date_doc") and d["date_echeance"] < d["date_doc"]:
        pb.append("la date limite de paiement est avant la date de la facture")
    if d["type"] == "facture" and d.get("genre") != "acompte" and d.get("devis_origine"):
        sits = [x for x in situations_du_devis(c, d["devis_origine"]["id"]) if x["id"] != d["id"]]
        deduits = {p.get("acompte_id") for p in d.get("postes") or []}
        for x in sits:  # (un acompte entièrement déduit par les situations n'apparaît plus sur la facture finale)
            deduits |= {
                p.get("acompte_id")
                for p in charger_json(c.execute("SELECT postes FROM documents WHERE id=?", (x["id"],)).fetchone()[0], [])
            }
        refaire = " : supprimez ce brouillon et refaites la facture depuis le devis"
        for a in acomptes_du_devis(c, d["devis_origine"]["id"]):
            if a["emise_le"] and a["id"] not in deduits:
                pb.append(
                    "la facture d'acompte %s (%s TTC) n'est pas déduite%s" % (a["numero"], format_euros(a["total_ttc"]), refaire)
                )
        if sits and not any(p.get("situation_id") == sits[-1]["id"] for p in d.get("postes") or []):
            pb.append("la situation %s n'est pas déduite%s" % (sits[-1]["numero"], refaire))
    if d.get("genre") == "situation":
        for i, l in enumerate(d["lignes"]):
            if l["type"] not in ("ligne", "tache") or l.get("avancement") is None:
                continue
            av, prec = float(l["avancement"]), float(l.get("avancement_prec") or 0)
            if av > 100 or av < prec - 0.0001:
                pb.append(
                    "ligne %s : l'avancement (%s %%) doit être entre %s %% (situation précédente) et 100 %%"
                    % (d["totaux"]["numeros"][i], ("%g" % av).replace(".", ","), ("%g" % prec).replace(".", ","))
                )
        if not any(
            float(l.get("avancement") or 0) > float(l.get("avancement_prec") or 0) + 0.0001
            for l in d["lignes"]
            if l["type"] in ("ligne", "tache") and l.get("avancement") is not None
        ):
            pb.append("aucune ligne n'a avancé depuis la situation précédente : augmentez l'avancement des lignes")
    if not d.get("nature_operation"):
        pb.append("indiquez le type d'opération (services, biens ou mixte)")
    if cl and d.get("autoliquidation") and not (cl.get("siren") or cl.get("tva_intra")):
        pb.append("autoliquidation : le SIREN ou le n° de TVA du client est obligatoire (fiche du client)")
    return pb


def api_emettre(c, doc_id, params):
    d = document_complet(c, doc_id)
    if d["type"] not in TYPES_FACTURATION:
        raise ErreurUtilisateur("Seules les factures et les avoirs s'émettent.")
    if d.get("emise_le"):
        raise ErreurUtilisateur("Déjà émise (n° %s)." % d["numero"])
    pb = controles_emission(c, d)
    if pb:
        raise ErreurUtilisateur("Impossible de valider : " + " ; ".join(pb) + ".")
    numero = numero_facturation(c)
    cl = ligne_client(c, d["client_id"]) or d["client_fige"]
    # paramètres d'impression figés : la facture se réimprime toujours à l'identique
    fige = {k: params.get(k) for k in ("entreprise", "devis", "facture")}
    c.execute(
        "UPDATE documents SET numero=?, statut='emise', emise_le=?, client_fige=?, rendu_fige=?, modifie_le=? WHERE id=?",
        (
            numero,
            maintenant(),
            json.dumps(cl, ensure_ascii=False) if cl else None,
            json.dumps(fige, ensure_ascii=False),
            maintenant(),
            doc_id,
        ),
    )
    db.verrouiller_document(c, doc_id)
    suivi_web.synchroniser_facture(document_complet(c, doc_id))  # ligne dans le suivi des factures (entrées)
    # plateforme agréée en mode automatique : envoyée par e-mail juste après l'enregistrement de la validation
    if mode_envoi_pa(params) == "auto" and d.get("origine") not in ("batifree", "import"):
        c.execute("UPDATE documents SET envoi_pa_etat='en_cours', envoi_pa_message=NULL WHERE id=?", (doc_id,))
        ENVOIS_APRES.ids.append(doc_id)
    return numero


def api_reglement(c, doc_id, v):
    d = c.execute("SELECT type, emise_le FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not d or d["type"] not in TYPES_FACTURATION:
        raise ErreurUtilisateur("Facture introuvable.")
    if not d["emise_le"]:
        raise ErreurUtilisateur("Validez d'abord la facture (elle reçoit alors son numéro).")
    date_r = str(v.get("date_reglement") or "")
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_r):
        raise ErreurUtilisateur("Date du règlement invalide.")
    montant = arrondi(dec(v.get("montant")))
    if montant == 0:
        raise ErreurUtilisateur("Indiquez le montant du règlement.")
    mode = str(v.get("mode") or "")
    numero = str(v.get("numero") or "").strip() if mode == "cheque" else ""
    c.execute(
        "INSERT INTO reglements(document_id, date_reglement, montant, mode, numero, notes, cree_le) VALUES (?,?,?,?,?,?,?)",
        (doc_id, date_r, float(montant), mode, numero, str(v.get("notes") or "").strip(), maintenant()),
    )


def api_document_rendu(c, doc_id, params):
    """Tout ce qu'il faut pour imprimer : document, entreprise, textes avec les champs remplis."""
    d = document_complet(c, doc_id)
    tampon = tampon_paye(d, params)  # (paramètres du moment, avant ceux figés à la validation)
    params = params_impression(c, d, params)
    client = d["client_fige"] or d["client"] or {}
    vals = valeurs_champs(d, client, d["totaux"], params)
    if tampon:  # le tampon « Payée » remplace la ligne « Facture acquittée… » de la conclusion : l'un ou l'autre
        vals["acquittee"] = ""
    devis_p = params.get("devis", {})
    textes = {
        "note_entete": remplir(
            d["note_entete"] if est_html(d["note_entete"]) else texte_vers_html(d["note_entete"]),
            {k: html.escape(str(x)) for k, x in vals.items()},
        ),
        "texte_conditions": (
            remplir(d["texte_conditions"], vals, d["type"] in TYPES_FACTURATION) if d["totaux"]["total_ttc"] else ""
        ),
        "texte_libre": remplir(d["texte_libre"], vals),
        "autoliquidation": remplir(devis_p.get("mention_autoliquidation", ""), vals) if d["autoliquidation"] else "",
        "tva_reduite": (
            remplir(
                (
                    (params.get("facture") or {}).get("mention_tva_reduite") or db.MENTION_TVA_REDUITE_FACTURE
                    if d["type"] in TYPES_FACTURATION
                    else devis_p.get("mention_tva_reduite", "")
                ),
                vals,
            )
            if d.get("mention_tva_reduite")
            else ""
        ),
        "titre_tva_reduite": devis_p.get("titre_tva_reduite", "") if d.get("mention_tva_reduite") else "",
    }
    dv_actuel = params_courants(c).get("devis") or {}
    nom_pdf = nom_fichier_pdf(
        dict(d, numero="BROUILLON") if d["type"] in TYPES_FACTURATION and not d.get("emise_le") else d,
        nom_client(client),
        False,
        (params_courants(c).get("general") or {}),
    )
    return {
        "tampon": tampon,
        "document": d,
        "client": client,
        "client_nom": nom_client(client),
        "essai": db.PROFIL_ESSAI,
        "nom_fichier": nom_pdf[:-4],
        "entreprise": params.get("entreprise", {}),
        "textes": textes,
        "champs": vals,
        "annexe_tva_reduite": bool(devis_p.get("feuille_tva_reduite", True)),
        "annexe_html": devis_p.get("feuille_tva_html") or "",
        "texte_signature": devis_p.get("texte_signature") or "",
        # personnalisation des documents : cadres des textes ; le modèle de mise en page
        # (en-tête, pied, tableau des lignes, pages) est ajouté par appliquer_modele()
        "cadres": devis_p.get("cadres") if isinstance(devis_p.get("cadres"), dict) else {},
        # (paramètres d'avant la 0.6.35 : 3 niveaux, complétés jusqu'à 5)
        "couleurs_lots": (
            list(devis_p.get("couleurs_lots") or [])
            + ["#1f3f8f", "#228b22", "#a0522d", "#7b3f9e", "#2f6f7a"][len(devis_p.get("couleurs_lots") or []) :]
        )[:5],
        "tailles_lots": (
            list(devis_p.get("tailles_lots") or []) + [14, 13, 12, 11, 11][len(devis_p.get("tailles_lots") or []) :]
        )[:5],
        # texte des lignes : taille, espace entre deux lignes, retrait sous les lots ; bas de page (Paramètres > Devis).
        # Présentation seulement : les paramètres du moment, même pour une facture déjà émise (son contenu ne change pas)
        "taille_lignes": dv_actuel.get("taille_lignes") or 11,
        "espace_lignes": dv_actuel.get("espace_lignes", 1.2),
        "retrait_lots": bool(dv_actuel.get("retrait_lots", False)),
        "bas_sous_conclusion": dv_actuel.get("bas_sous_conclusion", "auto"),
    }


def params_impression(c, d, params):
    """Facture émise : paramètres (coordonnées, mentions, mise en page) tels qu'au jour de l'émission."""
    if d["type"] in TYPES_FACTURATION and d.get("emise_le"):
        r = c.execute("SELECT rendu_fige FROM documents WHERE id=?", (d["id"],)).fetchone()
        fige = charger_json(r["rendu_fige"] if r else None, None)
        if isinstance(fige, dict):
            return dict(params, **{k: v for k, v in fige.items() if isinstance(v, dict)})
    return params


def modele_mise_en_page(devis_p, ident=None, facture=False):
    """Modèle de mise en page choisi (par défaut, ou ident) ; None = modèle d'origine.
    Factures : leur propre modèle s'il a été choisi, sinon celui des devis."""
    if ident is None and facture and devis_p.get("mise_en_page_facture") is not None:
        ident = devis_p.get("mise_en_page_facture") or ""
    ident = devis_p.get("mise_en_page_defaut") or "" if ident is None else ident
    for m in devis_p.get("modeles_mise_en_page") or []:
        if isinstance(m, dict) and m.get("id") == ident and isinstance(m.get("mp"), dict):
            return m["mp"]
    return None


def appliquer_modele(res, mp):
    """Ajoute au rendu ce que règle le modèle : en-tête et pied, tableau des lignes, pages."""
    mp = mp or {}
    pages = mp.get("pages") if isinstance(mp.get("pages"), dict) else {}
    res["mise_en_page"] = mp if mp.get("entete") else None
    res["tableau"] = mp.get("tableau") if isinstance(mp.get("tableau"), dict) else None
    res["pagination"] = pages.get("pagination", True) is not False
    res["rappel_numero"] = pages.get("rappel_numero", True) is not False
    return res


def lignes_avec_fournisseurs(c, lignes):
    """Complète les lignes « article » du devis avec la référence et le fournisseur du catalogue."""
    for l in lignes:
        if l.get("article_id") and (not l.get("ref") or not l.get("fournisseur")):
            a = c.execute("SELECT ref, fournisseur FROM articles WHERE id=?", (l["article_id"],)).fetchone()
            if a:
                l.setdefault("fournisseur", a["fournisseur"])
                if not l.get("ref"):
                    l["ref"] = a["ref"]
    return lignes


def api_document_achats(c, doc_id):
    d = document_complet(c, doc_id)
    res = liste_achats(lignes_avec_fournisseurs(c, d["lignes"]))
    res.update(
        {
            "numero": d["numero"],
            "objet": d["objet"],
            "client_nom": d["client_nom"],
            "client": d["client_fige"] or d["client"] or {},
            "date_doc": d["date_doc"],
            "modifie_le": d["modifie_le"],
        }
    )
    return res
