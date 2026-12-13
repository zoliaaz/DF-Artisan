# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Documents (devis pour l'instant)
# ---------------------------------------------------------------------------
def charger_json(v, defaut):
    if v in (None, ""):
        return defaut
    if isinstance(v, (list, dict)):
        return v
    try:
        return json.loads(v)
    except ValueError:
        return defaut


def lignes_document(c, doc_id):
    rows = [dict(r) for r in c.execute("SELECT * FROM document_lignes WHERE document_id=? ORDER BY position, id", (doc_id,))]
    for r in rows:
        r["composition"] = charger_json(r.get("composition"), None)
    return rows


def totaux_document(d, lignes):
    return calculer_totaux(
        lignes,
        d.get("acompte_pct") or 0,
        bool(d.get("autoliquidation")),
        charger_json(d.get("echeancier"), None),
        charger_json(d.get("postes"), []),
    )


def document_complet(c, doc_id, params=None):
    r = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not r:
        raise ErreurUtilisateur("Document introuvable.")
    d = dict(r)
    d.pop("rendu_fige", None)  # (paramètres figés d'une facture émise : lus seulement pour l'impression)
    d["lignes"] = lignes_document(c, doc_id)
    d["echeancier"] = charger_json(d.get("echeancier"), [])
    d["postes"] = charger_json(d.get("postes"), [])
    libres = charger_json(d.get("champs_libres"), {})
    d["champs_libres"] = libres if isinstance(libres, dict) else {}
    d["totaux"] = totaux_document(d, d["lignes"])
    d["client"] = ligne_client(c, d["client_id"])
    try:
        d["client_fige"] = json.loads(d["client_fige"]) if d["client_fige"] else None
    except ValueError:
        d["client_fige"] = None
    d["client_nom"] = nom_client(d["client_fige"] or d["client"])
    if d["type"] in TYPES_FACTURATION:
        completer_facture(c, d)
    return d


def resume_doc(c, doc_id):
    r = c.execute(
        "SELECT id, type, genre, numero, date_doc, statut, emise_le, total_ht, total_ttc FROM documents WHERE id=?", (doc_id,)
    ).fetchone()
    return dict(r) if r else None


def completer_facture(c, d):
    """Facture ou avoir : devis / facture d'origine, règlements, reste à payer, acomptes du devis."""
    d["emise"] = bool(d.get("emise_le"))
    orig = resume_doc(c, d["origine_id"]) if d.get("origine_id") else None
    d["devis_origine"] = orig if orig and orig["type"] == "devis" else None
    d["facture_origine"] = orig if orig and orig["type"] == "facture" else None
    if d["facture_origine"] and d["facture_origine"].get("origine_id") is None:
        o2 = c.execute("SELECT origine_id FROM documents WHERE id=?", (orig["id"],)).fetchone()
        if o2 and o2["origine_id"]:
            dv = resume_doc(c, o2["origine_id"])
            d["devis_origine"] = dv if dv and dv["type"] == "devis" else None
    d["reglements"] = [
        dict(r) for r in c.execute("SELECT * FROM reglements WHERE document_id=? ORDER BY date_reglement, id", (d["id"],))
    ]
    paye = sum(Decimal(str(r["montant"])) for r in d["reglements"])
    d["paye"] = float(paye)
    # avoirs émis sur cette facture : ils diminuent ce qui reste à payer (avoir total = facture annulée)
    avoirs = (
        dec(
            c.execute(
                "SELECT COALESCE(SUM(total_ttc), 0) FROM documents WHERE type='avoir' AND origine_id=? AND emise_le IS NOT NULL",
                (d["id"],),
            ).fetchone()[0]
        )
        if d["type"] == "facture"
        else Decimal("0")
    )
    d["avoirs"] = float(avoirs)
    d["reste"] = float(arrondi(Decimal(str(d["totaux"]["total_ttc"])) - paye - avoirs))
    # acomptes facturés sur le devis avant cette facture (champ {{acompte_montant}} de la conclusion), en TTC (HT en autoliquidation)
    if d["type"] == "facture" and d.get("genre") != "acompte" and d["devis_origine"]:
        cle = (d.get("emise_le") or "9999", d["id"])
        d["acomptes_ttc"] = float(
            sum(
                (
                    dec(x["total_ht" if d.get("autoliquidation") else "total_ttc"])
                    for x in acomptes_du_devis(c, d["devis_origine"]["id"])
                    if x["emise_le"] and (x["emise_le"], x["id"]) < cle
                ),
                Decimal("0"),
            )
        )
    # facture finale avec des acomptes (ou des situations) déduits : montant total des travaux, déductions, reste à payer
    ht = bool(d.get("autoliquidation"))
    ttc_de = lambda m, taux: m if ht else arrondi(m * (Decimal("1") + dec(taux) / Decimal("100")))
    postes_calc = (d.get("totaux") or {}).get("postes") or []
    # (situation reprise de Batifree, ou importée d'un autre logiciel : ses lignes n'ont pas de % d'avancement, elle
    #  garde le récapitulatif d'une facture ; importée d'un export de DF artisan, elle les a)
    avec_avancement = any(l.get("avancement") is not None for l in d.get("lignes") or [])
    if (
        d.get("genre") == "situation"
        and d["devis_origine"]
        and (d.get("origine") not in ("batifree", "import") or (d.get("origine") == "import" and avec_avancement))
    ):
        d["situation_resume"] = resume_situation(c, d)
        d["situation_no"] = d["situation_resume"]["numero"]
    elif d.get("genre") != "acompte":
        ac = [
            p
            for p in postes_calc
            if p.get("acompte_id")
            or (str(p.get("designation") or "").lower().startswith("acompte") and not p.get("situation_id"))
        ]
        st = [
            p
            for p in postes_calc
            if p.get("situation_id")
            or (str(p.get("designation") or "").lower().startswith("situation") and not p.get("acompte_id"))
        ]
        if ac or st:  # (pas de tableau pour un devis facturé en une seule facture)
            noms, noms_s, dates, dates_s, total_ac, total_s = [], [], [], [], Decimal("0"), Decimal("0")
            for p in ac:
                total_ac += ttc_de(-dec(p["montant"]), p.get("tva"))
                a = resume_doc(c, p["acompte_id"]) if p.get("acompte_id") else None
                if a and a["numero"] not in noms:
                    noms.append(a["numero"])
                    dates.append(a["date_doc"])
            for p in st:
                total_s += ttc_de(-dec(p["montant"]), p.get("tva"))
                a = resume_doc(c, p["situation_id"]) if p.get("situation_id") else None
                if a and a["numero"] not in noms_s:
                    noms_s.append(a["numero"])
                    dates_s.append(a["date_doc"])
            ici = dec(d["totaux"]["total_ht" if ht else "total_ttc"])
            d["solde_resume"] = {
                "ht": ht,
                "total": float(arrondi(ici + total_ac + total_s)),
                "acomptes": float(arrondi(total_ac)),
                "noms": noms,
                "situations": float(arrondi(total_s)),
                "noms_situations": noms_s,
                "ici": float(ici),
                "reste": 0.0,
                "dates": dates,
                "dates_situations": dates_s,
            }
    # acompte : ce que représente cette facture dans le devis (montant total, acomptes déjà facturés, reste)
    if d.get("genre") == "acompte" and d["devis_origine"]:
        dv = document_complet(c, d["devis_origine"]["id"])
        autres = [
            x
            for x in acomptes_du_devis(c, dv["id"])
            if x["id"] != d["id"] and (x["emise_le"] or "") and (not d.get("emise_le") or x["emise_le"] < d["emise_le"])
        ]
        cle = "total_ht" if d.get("autoliquidation") else "total_ttc"
        total = Decimal(str(dv["totaux"][cle]))
        avant = sum(Decimal(str(x[cle])) for x in autres)
        ici = Decimal(str(d["totaux"][cle]))
        d["acompte_resume"] = {
            "ht": bool(d.get("autoliquidation")),
            "total": float(total),
            "precedents": float(avant),
            "acompte": float(ici),
            "reste": float(arrondi(total - avant - ici)),
            "precedentes": [x["numero"] for x in autres],
        }
    return d


def resume_situation(c, d):
    """Récapitulatif d'une facture de situation (HT et TTC) : marché, travaux réalisés à ce jour, déjà facturé
    (acomptes et situations précédentes), cette situation, reste à facturer."""
    dv = document_complet(c, d["devis_origine"]["id"])
    # (émises avant celle-ci ; à la même seconde, l'ordre des numéros départage)
    cle = (d.get("emise_le") or "9999", d["id"])
    sits = [x for x in situations_du_devis(c, dv["id"]) if (x["emise_le"], x["id"]) < cle]
    acs = [x for x in acomptes_du_devis(c, dv["id"]) if x["emise_le"] and (x["emise_le"], x["id"]) < cle]
    bases, t = travaux_document(d)
    autoliq = bool(d.get("autoliquidation"))
    fait_ht = dec(t["total_ht"])
    fait_ttc = fait_ht if autoliq else dec(t["total_ttc"])
    marche_ht = dec(dv["totaux"]["total_ht"])
    marche_ttc = marche_ht if autoliq else dec(dv["totaux"]["total_ttc"])
    deja_ht = sum((dec(x["total_ht"]) for x in sits + acs), Decimal("0"))
    deja_ttc = sum((dec(x["total_ht" if autoliq else "total_ttc"]) for x in sits + acs), Decimal("0"))
    ici_ht = dec(d["totaux"]["total_ht"])
    ici_ttc = ici_ht if autoliq else dec(d["totaux"]["total_ttc"])
    f = lambda x: float(arrondi(x))
    return {
        "ht_seul": autoliq,
        "numero": len(sits) + 1,
        "pct": f(fait_ht * 100 / marche_ht) if marche_ht else 0.0,
        "marche": [f(marche_ht), f(marche_ttc)],
        "fait": [f(fait_ht), f(fait_ttc)],
        "deja": [f(deja_ht), f(deja_ttc)],
        "ici": [f(ici_ht), f(ici_ttc)],
        "reste": [f(marche_ht - deja_ht - ici_ht), f(marche_ttc - deja_ttc - ici_ttc)],
        "noms_deja": [x["numero"] for x in acs + sits],
        # détail de ce qui a déjà été facturé : une ligne par acompte et par situation précédente
        "deja_detail": [
            {
                "numero": x["numero"],
                "date": x["date_doc"],
                "sorte": "acompte" if x in acs else "situation",
                "n": (sits.index(x) + 1) if x in sits else None,
                "montant_ht": f(dec(x["total_ht"])),
                "montant": f(dec(x["total_ht" if autoliq else "total_ttc"])),
            }
            for x in acs + sits
        ],
    }


def situations_du_devis(c, devis_id, avant=None):
    """Factures de situation émises d'un devis (hors celles annulées par un avoir), de la plus ancienne à la plus récente ;
    avant = date-heure d'émission : seulement celles émises avant."""
    out = []
    for r in c.execute(
        "SELECT id, numero, date_doc, emise_le, total_ht, total_ttc FROM documents WHERE type='facture' AND genre='situation' "
        "AND origine_id=? AND emise_le IS NOT NULL ORDER BY emise_le, id",
        (devis_id,),
    ):
        x = dict(r)
        if avant and x["emise_le"] >= avant:
            continue
        if not c.execute(
            "SELECT 1 FROM documents WHERE type='avoir' AND origine_id=? AND emise_le IS NOT NULL", (x["id"],)
        ).fetchone():
            out.append(x)
    return out


def postes_travaux(postes):
    """Postes d'un document hors acomptes et situations déduits (remises, plus-values, arrondis)."""
    return [p for p in postes or [] if not est_deduction(p)]


def travaux_document(d):
    """Travaux comptés dans une situation (lignes + remises), par taux de TVA réel (même en autoliquidation) : {taux: base},
    et totaux HT / TTC."""
    t = calculer_totaux(d["lignes"], postes=postes_travaux(d.get("postes")))
    bases = {x["taux"]: dec(x["base"]) for x in t["detail_tva"] if x["base"]}
    return bases, t


def acompte_deja_deduit(c, acompte_id, situations):
    """Ce qui a déjà été déduit d'un acompte dans les situations, par taux de TVA (montants HT positifs)."""
    out = {}
    for s in situations:
        sd = document_complet(c, s["id"])
        for p in sd["totaux"]["postes"]:
            if p.get("acompte_id") == acompte_id:
                out[p["tva"]] = out.get(p["tva"], Decimal("0")) - dec(p["montant"])
    return out


def acomptes_du_devis(c, devis_id):
    """Factures d'acompte d'un devis (hors brouillons annulés par un avoir)."""
    out = []
    for r in c.execute(
        "SELECT id, numero, date_doc, emise_le, total_ht, total_ttc, autoliquidation, statut FROM documents "
        "WHERE type='facture' AND genre='acompte' AND origine_id=? ORDER BY date_doc, id",
        (devis_id,),
    ):
        x = dict(r)
        x["annule"] = bool(
            c.execute(
                "SELECT 1 FROM documents WHERE type='avoir' AND origine_id=? AND emise_le IS NOT NULL", (x["id"],)
            ).fetchone()
        )
        if not x["annule"]:
            out.append(x)
    return out


def api_documents_liste(c, type_doc, q):
    sql = (
        "SELECT d.id, d.type, d.numero, d.date_doc, d.objet, d.statut, d.total_ht, d.total_ttc, d.client_id, "
        "d.client_fige, d.ref_libre, d.chantier_adresse, d.interlocuteur, d.modifie_le, d.cree_le, d.origine, cl.ville AS client_ville, "
        "d.genre, d.emise_le, d.date_echeance, d.origine_id, o.numero AS origine_numero, o.type AS origine_type, "
        "(SELECT COALESCE(SUM(r.montant), 0) FROM reglements r WHERE r.document_id = d.id) AS paye, "
        "(SELECT COALESCE(SUM(a.total_ttc), 0) FROM documents a WHERE a.type = 'avoir' AND a.origine_id = d.id AND a.emise_le IS NOT NULL) AS avoirs "
        "FROM documents d LEFT JOIN clients cl ON cl.id = d.client_id LEFT JOIN documents o ON o.id = d.origine_id WHERE "
    )
    if type_doc == "factures":  # liste des factures : factures, acomptes et avoirs
        sql += "d.type IN ('facture', 'avoir')"
        args = []
    else:
        sql += "d.type=?"
        args = [type_doc]
    if q:
        sql += (
            " AND (d.numero LIKE ? OR d.objet LIKE ? OR cl.nom LIKE ? OR cl.prenom LIKE ? "
            "OR cl.societe LIKE ? OR cl.ville LIKE ? OR d.ref_libre LIKE ? OR d.chantier_adresse LIKE ?)"
        )
        args += ["%" + q + "%"] * 8
    sql += " ORDER BY d.date_doc DESC, d.id DESC"
    out = []
    for r in c.execute(sql, args):
        d = dict(r)
        try:
            fige = json.loads(d.pop("client_fige") or "null")
        except ValueError:
            fige = None
        d["client_nom"] = nom_client(fige or ligne_client(c, d["client_id"]))
        if d["type"] in TYPES_FACTURATION:
            d["reste"] = float(arrondi(dec(d["total_ttc"]) - dec(d["paye"]) - dec(d["avoirs"] if d["type"] == "facture" else 0)))
        out.append(d)
    return out


def api_document_creer(c, valeurs, params):
    import datetime as _dt

    defaut = params.get("devis", {})
    numero = numero_suivant(c, "devis")
    now = maintenant()
    modele = None
    if defaut.get("modele_defaut"):
        modele = c.execute("SELECT * FROM modeles_texte WHERE type_doc='devis' AND nom=?", (defaut["modele_defaut"],)).fetchone()
    doc = {
        "type": "devis",
        "numero": numero,
        "date_doc": _dt.date.today().isoformat(),
        "client_id": valeurs.get("client_id") or None,
        "objet": "",
        "chantier_adresse": "",
        "statut": "brouillon",
        "validite_jours": int(defaut.get("validite_jours") or 30),
        "acompte_pct": float(dec(defaut.get("acompte_pct"))),
        "autoliquidation": 0,
        "mention_gratuit": 1 if defaut.get("mention_gratuit", True) else 0,
        "note_entete": defaut.get("note_entete", ""),
        "texte_conditions": defaut.get("texte_conditions", db.TEXTE_CONDITIONS_DEFAUT),
        "texte_libre": defaut.get("texte_libre", db.TEXTE_LIBRE_DEFAUT),
        "echeancier": json.dumps(defaut.get("echeancier", db.ECHEANCIER_1_ACOMPTE), ensure_ascii=False),
        "cree_le": now,
        "modifie_le": now,
    }
    if modele:
        doc["texte_conditions"] = modele["contenu"]
        doc["modele_id"] = modele["id"]
        if modele["echeancier"] is not None:
            doc["echeancier"] = modele["echeancier"]
        if modele["autoliquidation"] is not None:
            doc["autoliquidation"] = modele["autoliquidation"]
    cl = ligne_client(c, doc["client_id"])
    doc["client_fige"] = json.dumps(cl, ensure_ascii=False) if cl else None
    cur = c.execute("INSERT INTO documents(%s) VALUES (%s)" % (", ".join(doc), ", ".join("?" * len(doc))), list(doc.values()))
    return cur.lastrowid


def enregistrer_lignes(c, doc_id, lignes):
    c.execute("DELETE FROM document_lignes WHERE document_id=?", (doc_id,))
    lignes = [dict(l) for l in (lignes or [])]
    for l in lignes:
        if l.get("type") == "titre":
            l["type"] = "lot"
        if l.get("type") not in ("lot", "tache", "ligne", "texte"):
            l["type"] = "ligne"
        if l.get("type") == "tache" and not isinstance(l.get("composition"), list):
            l["composition"] = charger_json(l.get("composition"), [])
    preparer_lignes(lignes)
    for i, l in enumerate(lignes):
        v = nettoyer(l, CHAMPS_LIGNE)
        for k in ("option", "prix_impose", "ouvert", "replie", "verrouille"):
            if k in v:
                v[k] = 1 if v[k] else 0
        v["document_id"] = doc_id
        v["position"] = i
        c.execute("INSERT INTO document_lignes(%s) VALUES (%s)" % (", ".join(v), ", ".join("?" * len(v))), list(v.values()))


def api_document_enregistrer(c, doc_id, valeurs, force=False):
    existant = c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not existant:
        raise ErreurUtilisateur("Document introuvable.")
    # ouvert aussi dans un autre onglet et enregistré là-bas depuis : on n'écrase pas cette version plus récente
    connue = valeurs.pop("_modifie_le", None) if isinstance(valeurs, dict) else None
    if connue and existant["modifie_le"] and connue != existant["modifie_le"] and not force:
        raise ErreurUtilisateur(
            "%s a été modifié dans un autre onglet (ou une autre fenêtre) depuis son ouverture ici : "
            "les changements de cet onglet ne sont pas enregistrés, pour ne pas écraser l'autre version. "
            "Rechargez la page (F5) pour reprendre la dernière version."
            % (existant["numero"] if existant["numero"] and not str(existant["numero"]).startswith("~") else "Ce document")
        )
    if existant["emise_le"] and not force:
        # facture émise : seuls les achats (composition des tâches, prix d'achat) et le temps passé changent, pour l'analyse
        if (
            set(valeurs) <= {"lignes", "temps_passe", "temps_devis", "trajets", "trajet_duree", "postes"}
            and existant["type"] == "facture"
        ):
            return enregistrer_achats_facture(c, existant, valeurs)
        raise ErreurUtilisateur(
            "La facture %s est émise : elle ne peut plus être modifiée. Pour la corriger, faites un avoir." % existant["numero"]
            if existant["type"] == "facture"
            else "L'avoir %s est émis : il ne peut plus être modifié." % existant["numero"]
        )
    v = nettoyer(valeurs, CHAMPS_DOCUMENT)
    if v.get("note_entete"):
        # zone d'introduction mise en forme : seules les mises en forme simples sont gardées
        v["note_entete"] = nettoyer_html(v["note_entete"]) if est_html(v["note_entete"]) else v["note_entete"]
    if "date_doc" in v and not re.match(r"^\d{4}-\d{2}-\d{2}$", v["date_doc"] or ""):
        raise ErreurUtilisateur("Date invalide.")
    if "client_id" in v:
        v["client_id"] = v["client_id"] or None
        cl = ligne_client(c, v["client_id"])
        v["client_fige"] = json.dumps(cl, ensure_ascii=False) if cl else None
        # facture : un autre client, avec son propre délai de paiement, change la date limite
        if existant["type"] == "facture" and v["client_id"] != existant["client_id"] and "date_echeance" not in valeurs:
            v["date_echeance"] = date_echeance(v.get("date_doc") or existant["date_doc"], cl, params_courants(c))
    if "lignes" in valeurs:
        enregistrer_lignes(c, doc_id, valeurs["lignes"])
    # devis qui devient « accepté » : ses prix sont verrouillés (une seule fois : on peut ensuite déverrouiller une ligne)
    if v.get("statut") == "accepte" and existant["statut"] != "accepte":
        db.verrouiller_document(c, doc_id)
    # changement d'état depuis la liste : « n'est plus accepté » avec déverrouillage demandé
    if valeurs.get("deverrouiller") and "lignes" not in valeurs:
        c.execute("UPDATE document_lignes SET verrouille=0 WHERE document_id=?", (doc_id,))
    lignes = lignes_document(c, doc_id)
    etat = dict(existant)
    etat.update(v)
    t = totaux_document(etat, lignes)
    if t["echeances"]:
        v["acompte_pct"] = t["acompte_pct"]
    v["total_ht"], v["total_ttc"] = t["total_ht"], t["total_ttc"]
    v["modifie_le"] = maintenant()
    if (
        existant["type"] == "facture"
        and existant["origine"] not in ("batifree", "import")
        and etat.get("tva_reduite_auto", 1) not in (0, "0", False)
    ):
        v["mention_tva_reduite"] = mention_tva_reduite_auto(etat, lignes)
    c.execute("UPDATE documents SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [doc_id])
    temps_vers_suivi(c, existant, valeurs)


def temps_vers_suivi(c, existant, valeurs):
    """Temps changés depuis le devis (intervention, relevé et devis, trajets) : les lignes du suivi de chantier de ce
    devis suivent, anciennes lignes comprises."""
    lu = lambda x: float(dec(x)) if x not in (None, "") else None
    if not any(
        k in valeurs and lu(valeurs.get(k)) != lu(existant[k]) for k in ("temps_passe", "temps_devis", "trajets", "trajet_duree")
    ):
        return
    try:
        suivi_web.temps_depuis_devis(c, existant["id"])
    except Exception:  # (le suivi ne doit jamais empêcher d'enregistrer le devis)
        pass


def mention_tva_reduite_auto(doc, lignes):
    """Facture : la mention TVA réduite (qui remplace l'attestation) se met toute seule, seulement pour une facture
    sans devis (le devis signé la porte déjà) qui a des lignes à 10 %."""
    from calcul import options_effectives

    if doc.get("origine_id"):
        return 0
    opts = options_effectives(lignes)
    return (
        1
        if any(
            l.get("type") in ("ligne", "tache") and not opts[i] and abs(float(dec(l.get("tva"))) - 10) < 0.001
            for i, l in enumerate(lignes)
        )
        else 0
    )


CHAMPS_VENTE = ("type", "designation", "unite", "quantite", "prix_unitaire", "tva", "niveau", "option", "ref", "avancement")


def enregistrer_achats_facture(c, existant, valeurs):
    """Facture émise : ce qui est vendu ne change pas (lignes, quantités, prix, TVA, postes) ; la composition
    des tâches et les prix d'achat peuvent être corrigés pour que l'analyse soit juste (matériel réellement posé)."""
    doc_id = existant["id"]
    avant = lignes_document(c, doc_id)
    msg = (
        "La facture %s est émise : ce qui est facturé ne change plus (seuls les achats et la composition des tâches se corrigent)."
        % existant["numero"]
    )
    if "postes" in valeurs and json.dumps(charger_json(existant["postes"], []), sort_keys=True) != json.dumps(
        valeurs.get("postes") or [], sort_keys=True
    ):
        raise ErreurUtilisateur(msg)
    if "lignes" in valeurs:
        apres = [dict(l) for l in valeurs.get("lignes") or []]
        if len(apres) != len(avant):
            raise ErreurUtilisateur(msg)
        for a, b in zip(avant, apres):
            for k in CHAMPS_VENTE:
                x, y = a.get(k), b.get(k)
                if k == "avancement":
                    egal = (x in (None, "")) == (y in (None, "")) and (
                        x in (None, "") or abs(float(dec(x)) - float(dec(y))) < 0.0001
                    )
                elif k in ("quantite", "prix_unitaire", "tva"):
                    egal = abs(float(dec(x)) - float(dec(y))) < 0.0001
                elif k in ("niveau", "option"):
                    egal = int(x or 0) == int(y or 0)
                else:
                    egal = str(x or "") == str(y or "")
                if not egal:
                    raise ErreurUtilisateur(msg)
        for a, b in zip(avant, apres):
            b["verrouille"] = a.get("verrouille")
            b["avancement_prec"] = a.get("avancement_prec")
            if a.get("type") == "tache":
                b["prix_impose"] = 1  # le prix de vente reste celui facturé
        total = existant["total_ttc"]
        enregistrer_lignes(c, doc_id, apres)
        t = totaux_document(dict(existant), lignes_document(c, doc_id))
        if abs(t["total_ttc"] - float(total or 0)) > 0.005:
            raise ErreurUtilisateur(msg)
    for k in ("temps_passe", "temps_devis", "trajets", "trajet_duree"):
        if k in valeurs:
            tp = valeurs.get(k)
            c.execute("UPDATE documents SET %s=? WHERE id=?" % k, (float(dec(tp)) if tp not in (None, "") else None, doc_id))
    temps_vers_suivi(c, existant, valeurs)
    c.execute("UPDATE documents SET modifie_le=? WHERE id=?", (maintenant(), doc_id))


def api_document_dupliquer(c, doc_id, params):
    src = document_complet(c, doc_id)
    if src["type"] != "devis":
        raise ErreurUtilisateur("Seuls les devis se dupliquent.")
    nouveau = api_document_creer(c, {"client_id": src["client_id"]}, params)
    valeurs = {
        k: src[k]
        for k in CHAMPS_DOCUMENT
        if k not in ("date_doc", "statut", "temps_passe", "temps_devis", "trajets", "trajet_duree")
    }
    valeurs["lignes"] = [dict(l, verrouille=0) for l in src["lignes"]]  # la copie n'est pas acceptée : rien de verrouillé
    valeurs["statut"] = "brouillon"
    api_document_enregistrer(c, nouveau, valeurs)
    c.execute("UPDATE documents SET origine_id=? WHERE id=?", (doc_id, nouveau))
    return nouveau
