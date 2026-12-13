# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Paramètres > Réglages > Factures : supprimer la dernière facture (ou le dernier avoir) validée
# Seule la plus récente se supprime : la numérotation reste sans trou et son numéro est repris par la suivante.
# ---------------------------------------------------------------------------
def derniere_emise(c):
    r = c.execute(
        "SELECT id FROM documents WHERE type IN ('facture', 'avoir') AND emise_le IS NOT NULL "
        "ORDER BY emise_le DESC, id DESC LIMIT 1"
    ).fetchone()
    return r["id"] if r else None


def empechements_suppression(c, d):
    """Documents qui dépendent de la facture d (avoir, facture suivante du même devis) : à supprimer avant."""
    pb = []
    for a in c.execute("SELECT numero, emise_le FROM documents WHERE type='avoir' AND origine_id=?", (d["id"],)):
        pb.append("l'avoir %s" % (a["numero"] if a["emise_le"] else "en brouillon"))
    if d["type"] == "facture" and d.get("devis_origine"):
        for f in c.execute(
            "SELECT id, numero, emise_le, postes FROM documents WHERE type='facture' AND origine_id=? AND id<>?",
            (d["devis_origine"]["id"], d["id"]),
        ):
            postes = charger_json(f["postes"], [])
            if f["id"] > d["id"] or any(p.get("acompte_id") == d["id"] or p.get("situation_id") == d["id"] for p in postes):
                pb.append("la facture %s du même devis" % (f["numero"] if f["emise_le"] else "en brouillon"))
    return pb


CLE_PLANCHER = "suppression_facture_plancher"


def refus_plancher(c, did):
    """Après une suppression, la facture devenue la dernière est protégée : on ne remonte pas de suppression en suppression.
    Seule une facture validée ensuite pourra à nouveau être supprimée."""
    r = c.execute("SELECT valeur FROM parametres WHERE cle=?", (CLE_PLANCHER,)).fetchone()
    d = c.execute("SELECT emise_le, id FROM documents WHERE id=?", (did,)).fetchone()
    if r and d:
        p = charger_json(r["valeur"], None)
        if p and (d["emise_le"], d["id"]) <= (p[0], p[1]):
            return (
                "Une facture vient d'être supprimée : celle d'avant ne peut pas l'être à son tour (on ne supprime pas "
                "les factures les unes après les autres). Pour l'annuler, faites un avoir (« Corriger… »)."
            )
    return ""


@route("GET", r"/api/factures/derniere-emise")
def r_derniere_emise(c, corps, q):
    did = derniere_emise(c)
    if not did:
        return {"document": None}
    d = document_complet(c, did)
    cl = d.get("client") or d.get("client_fige")
    nb_regl = c.execute("SELECT COUNT(*) FROM reglements WHERE document_id=?", (did,)).fetchone()[0]
    return {
        "document": {
            "id": did,
            "type": d["type"],
            "genre": d.get("genre"),
            "numero": d["numero"],
            "date_doc": d["date_doc"],
            "client": nom_client(cl) if cl else "",
            "objet": d.get("objet") or "",
            "total_ttc": d["totaux"]["total_ttc"],
            "statut": d["statut"],
            "reglements": nb_regl,
            "empechements": empechements_suppression(c, d),
            "refus": refus_plancher(c, did),
        }
    }


@route("POST", r"/api/factures/supprimer-emise")
def r_supprimer_emise(c, corps, q):
    did = int(corps.get("id") or 0)
    if not did or did != derniere_emise(c):
        raise ErreurUtilisateur(
            "Seule la dernière facture validée peut être supprimée (sinon la numérotation aurait un trou) : "
            "pour une facture plus ancienne, faites un avoir."
        )
    if refus_plancher(c, did):
        raise ErreurUtilisateur(refus_plancher(c, did))
    d = document_complet(c, did)
    pb = empechements_suppression(c, d)
    if pb:
        raise ErreurUtilisateur("Supprimez d'abord " + ", ".join(pb) + ".")
    c.execute("DELETE FROM reglements WHERE document_id=?", (did,))
    c.execute("DELETE FROM documents WHERE id=?", (did,))
    suivi_web.supprimer_facture(d.get("numero"))
    # la facture qui devient la dernière ne pourra pas être supprimée à son tour
    prec = c.execute(
        "SELECT emise_le, id FROM documents WHERE type IN ('facture', 'avoir') AND emise_le IS NOT NULL "
        "ORDER BY emise_le DESC, id DESC LIMIT 1"
    ).fetchone()
    if prec:
        c.execute(
            "INSERT OR REPLACE INTO parametres(cle, valeur) VALUES (?, ?)",
            (CLE_PLANCHER, json.dumps([prec["emise_le"], prec["id"]])),
        )
    # son numéro est rendu : la prochaine facture le reprend
    cpt = c.execute("SELECT prefixe, prochain FROM compteurs WHERE type='facture'").fetchone()
    m = re.match(r"^%s(\d+)$" % re.escape(cpt["prefixe"] or ""), d["numero"] or "") if cpt else None
    if m and int(m.group(1)) < cpt["prochain"]:
        c.execute("UPDATE compteurs SET prochain=? WHERE type='facture'", (int(m.group(1)),))
    cpt = c.execute("SELECT prefixe, prochain FROM compteurs WHERE type='facture'").fetchone()
    return {"ok": True, "numero": d["numero"], "prochain": cpt["prochain"] if cpt else None}


@route("GET", r"/api/documents/(\d+)/associes")
def r_document_associes(c, corps, q, did):
    """L'affaire de ce document : le devis d'origine (en remontant), toutes ses factures (acomptes, situations, solde),
    les avoirs et les copies ; avec le récapitulatif montant total / facturé / payé / reste à payer."""
    did = int(did)
    cols = "id, type, genre, numero, date_doc, total_ht, total_ttc, statut, emise_le, origine_id, autoliquidation"
    d = c.execute("SELECT %s FROM documents WHERE id=?" % cols, (did,)).fetchone()
    if not d:
        return {"documents": [], "recap": None}
    racine, vus = dict(d), {did}
    while racine.get("origine_id") and racine["origine_id"] not in vus:
        r = c.execute("SELECT %s FROM documents WHERE id=?" % cols, (racine["origine_id"],)).fetchone()
        if not r:
            break
        vus.add(r["id"])
        racine = dict(r)
    docs, a_voir = [racine], [racine["id"]]
    while a_voir:
        pid = a_voir.pop(0)
        for r in c.execute("SELECT %s FROM documents WHERE origine_id=? ORDER BY date_doc, id" % cols, (pid,)):
            if r["id"] not in {x["id"] for x in docs}:
                docs.append(dict(r))
                a_voir.append(r["id"])

    def lien(x):
        if x["id"] == racine["id"]:
            return "devis d'origine" if x["type"] == "devis" else "facture d'origine"
        if x["type"] == "devis":
            return "copie"
        if x["type"] == "avoir":
            return "avoir"
        return {"acompte": "facture d'acompte", "situation": "facture de situation"}.get(x["genre"] or "", "facture")

    annulees = {x["origine_id"] for x in docs if x["type"] == "avoir" and x["emise_le"]}
    out = []
    for x in docs:
        e = dict(x, lien=lien(x), ici=x["id"] == did, annulee=x["id"] in annulees)
        if x["type"] in TYPES_FACTURATION and not x["emise_le"]:
            e["numero"] = "Brouillon"
        out.append(e)
    # récapitulatif : montant total de la facture de solde (travaux avant déductions) s'il y en a une, sinon du devis
    recap = None
    factures = [x for x in docs if x["type"] == "facture" and x["emise_le"] and x["id"] not in annulees]
    if racine["type"] == "devis" or factures:
        ht = bool(racine.get("autoliquidation"))
        cle = "total_ht" if ht else "total_ttc"
        soldes = [x for x in factures if not x["genre"]]
        if soldes:
            f = document_complet(c, soldes[-1]["id"])
            total = (f.get("solde_resume") or {}).get("total", f["totaux"][cle])
            base = "facture de solde %s" % f["numero"]
        elif racine["type"] == "devis":
            total, base = racine[cle], "devis %s" % racine["numero"]
        else:
            total, base = sum(dec(x[cle]) for x in factures), "factures"
        facture = sum((dec(x[cle]) for x in factures), Decimal("0"))
        ids = [x["id"] for x in factures]
        paye = (
            dec(
                c.execute(
                    "SELECT COALESCE(SUM(montant), 0) FROM reglements WHERE document_id IN (%s)" % ",".join("?" * len(ids)), ids
                ).fetchone()[0]
            )
            if ids
            else Decimal("0")
        )
        recap = {
            "ht": ht,
            "base": base,
            "total": float(arrondi(dec(total))),
            "facture": float(arrondi(facture)),
            "paye": float(arrondi(paye)),
            "reste_a_facturer": float(arrondi(dec(total) - facture)),
            "reste_a_payer": float(arrondi(dec(total) - paye)),
        }
    return {"documents": out, "recap": recap}


def tampon_paye(d, params):
    """Tampon « Payée » (et signature) d'une facture entièrement payée, si demandé (réglage, ou case de la facture).
    Paramètres du moment (pas ceux figés à la validation : la facture est payée après coup)."""
    if d.get("type") != "facture" or not d.get("reglements") or d.get("reste") is None or d["reste"] > 0.004:
        return None
    fp = params.get("facture") or {}
    actif = fp.get("tampon_auto", False) if d.get("tampon_paye") is None else bool(d["tampon_paye"])
    if not actif:
        return None
    details = ""
    if fp.get("tampon_details", True):
        modes = modes_payes(d["reglements"])
        details = (
            "le "
            + fmt_date(max(r["date_reglement"] for r in d["reglements"]))
            + ((" · par " + " et ".join(modes)) if modes else "")
        )
    return {
        "texte": str(fp.get("tampon_texte") or "PAYÉE"),
        "details": details,
        "couleur": fp.get("tampon_couleur") or "#c62828",
        "signature": fp.get("tampon_signature") or "",
    }


@route("POST", r"/api/documents/(\d+)/mentions-batifree")
def r_document_mentions_batifree(c, corps, q, did):
    """Facture reprise de Batifree (déjà émise) : autoliquidation et mention TVA réduite étaient dans le modèle
    ou la conclusion de Batifree ; elles se corrigent ici pour que la facture soit comme l'original."""
    did = int(did)
    d = c.execute("SELECT origine FROM documents WHERE id=?", (did,)).fetchone()
    if not d or d["origine"] not in ("batifree", "import"):
        raise ErreurUtilisateur("Seules les factures reprises (Batifree, import Excel) peuvent être corrigées ainsi.")
    for k in ("autoliquidation", "mention_tva_reduite"):
        if k in corps:
            c.execute("UPDATE documents SET %s=? WHERE id=?" % k, (1 if corps[k] else 0, did))
    dc = document_complet(c, did)
    t = dc.get("totaux") or {}
    if t.get("total_ttc") is not None:
        c.execute("UPDATE documents SET total_ht=?, total_ttc=? WHERE id=?", (t["total_ht"], t["total_ttc"], did))
    c.commit()
    return {"ok": True}


@route("POST", r"/api/documents/(\d+)/tampon")
def r_document_tampon(c, corps, q, did):
    """Case « Tampon Payée + signature » d'une facture (modifiable même validée : ce n'est pas le contenu de la facture)."""
    v = corps.get("valeur")
    c.execute(
        "UPDATE documents SET tampon_paye=? WHERE id=? AND type='facture'", (None if v is None else (1 if v else 0), int(did))
    )
    return {"ok": True}


@route("GET", r"/api/documents/(\d+)/rendu")
def r_document_rendu(c, corps, q, did):
    params = params_courants(c)
    res = api_document_rendu(c, int(did), params)
    params = params_impression(c, res["document"], params)
    # aperçu d'un autre modèle de mise en page (éditeur) : ?modele=<id> ou ?modele=origine
    ident = None if not q.get("modele") else "" if q["modele"] == "origine" else q["modele"]
    res["premiere_ligne_gras"] = bool(
        (params.get("devis") or {}).get("premiere_ligne_gras")
    )  # (facture validée : réglage du jour de sa validation)
    return appliquer_modele(
        res, modele_mise_en_page(params.get("devis", {}), ident, res["document"]["type"] in TYPES_FACTURATION)
    )


@route("POST", r"/api/calcul")
def r_calcul(c, corps, q):
    lignes = [dict(l) for l in corps.get("lignes") or []]
    preparer_lignes(lignes)
    postes = corps.get("postes") if isinstance(corps.get("postes"), list) else []
    t = calculer_totaux(
        lignes,
        corps.get("acompte_pct") or 0,
        bool(corps.get("autoliquidation")),
        corps.get("echeancier") if isinstance(corps.get("echeancier"), list) else None,
        postes,
    )
    t["analyse"] = analyser(lignes, None, postes)
    t["prix_lignes"] = [l.get("prix_unitaire") for l in lignes]
    t["niveaux"] = [l.get("niveau") for l in lignes]
    return t


def temps_trajets_doc(d):
    """Temps des trajets d'un devis : nombre de trajets x durée d'un aller-retour (en heures) ; rien s'il n'y en a pas."""
    try:
        n, t = float(d.get("trajets") or 0), float(d.get("trajet_duree") or 0)
    except (TypeError, ValueError):
        return None
    return round(n * t, 4) if n and t else None


@route("GET", r"/api/documents/(\d+)/analyse")
def r_document_analyse(c, corps, q, did):
    d = document_complet(c, int(did))
    a = analyser(d["lignes"], d.get("temps_passe"), charger_json(d.get("postes"), []), d.get("temps_devis"), temps_trajets_doc(d))
    # TVA du document (pour la ventilation du prix de vente TTC)
    a["tva"] = round(float(d.get("total_ttc") or 0) - float(d.get("total_ht") or 0), 2)
    return a


@route("GET", r"/api/chantiers/devis")
def r_chantier_devis(c, corps, q):
    """Rentabilité des chantiers : ce que DF artisan sait d'un devis (ou d'une facture) par son numéro."""
    num = (q.get("numero") or "").strip()
    if not num:
        return {}
    r = c.execute(
        "SELECT id, type FROM documents WHERE UPPER(TRIM(numero))=UPPER(?) AND type IN ('devis','facture') "
        "ORDER BY type='devis' DESC LIMIT 1",
        (num,),
    ).fetchone()
    if not r and re.sub(r"\D", "", num):
        # « 134 » pour « DE134 » : même nombre, devis d'abord
        n = int(re.sub(r"\D", "", num))
        for x in c.execute(
            "SELECT id, type, numero FROM documents WHERE type IN ('devis','facture') ORDER BY type='devis' DESC, id DESC"
        ):
            chiffres = re.sub(r"\D", "", x["numero"] or "")
            if chiffres and int(chiffres) == n and (x["type"] == "devis" or num[:1].isalpha()):
                r = x
                break
    if not r:
        return {}
    d = document_complet(c, r["id"])
    doc_tape = d.get("numero")
    date_ch = d.get("date_doc")  # la date du document tapé : devis -> date du devis, facture -> date de la facture
    if d["type"] == "facture" and d.get("devis_origine"):
        d = document_complet(c, d["devis_origine"]["id"])
    a = analyser(d["lignes"], d.get("temps_passe"), charger_json(d.get("postes"), []))
    client = d.get("client_nom") or ""
    if not client:
        cl = d.get("client_fige") or d.get("client") or {}
        client = nom_client(cl) if isinstance(cl, dict) and cl else ""
    objet = (d.get("objet") or "").split("\n")[0].strip()
    return {
        "numero": doc_tape,
        "devis": d.get("numero"),
        "date": date_ch,
        "client": client + (" - " + objet if objet else ""),
        "materiel": round(float(a.get("fourniture") or 0) + float(a.get("autre") or 0), 2),
        "entree": round(float(a.get("vente_ht") or 0), 2),
        "heures": round(float(a.get("heures") or 0), 2),
        "temps_passe": d.get("temps_passe"),
        "temps_devis": d.get("temps_devis"),
        "trajet": temps_trajets_doc(d),
    }


@route("GET", r"/api/documents/(\d+)/achats")
def r_document_achats(c, corps, q, did):
    return api_document_achats(c, int(did))


def article_correspondant(c, m):
    """Article du catalogue d'une fourniture du devis : par son lien, sinon par sa référence."""
    if m.get("article_id"):
        r = c.execute("SELECT * FROM articles WHERE id=?", (m["article_id"],)).fetchone()
        if r:
            return dict(r)
    ref = (m.get("ref") or "").strip()
    if ref:
        r = c.execute("SELECT * FROM articles WHERE ref=? COLLATE NOCASE", (ref,)).fetchone()
        if r:
            return dict(r)
    return None


def vente_article(a, prix_achat):
    """Prix de vente d'un article pour un nouveau prix d'achat : achat x frais généraux x marge (comme sa fiche)."""
    fg = dec(a.get("frais_generaux")) if a.get("frais_generaux") not in (None, "", 0) else Decimal("1")
    k = dec(a.get("coef_marge")) if a.get("coef_marge") not in (None, "", 0) else Decimal("1")
    return float(arrondi(arrondi(dec(prix_achat) * fg) * k))


@route("GET", r"/api/documents/(\d+)/achats-catalogue")
def r_achats_catalogue(c, corps, q, did):
    """Fournitures du devis comparées au catalogue (pour y reporter les prix d'achat du devis)."""
    res = api_document_achats(c, int(did))
    out = []
    for m in res["materiel"]:
        a = article_correspondant(c, m)
        out.append(
            {
                "ref": m.get("ref") or "",
                "designation": m.get("designation") or "",
                "unite": m.get("unite") or "",
                "fournisseur": m.get("fournisseur") or "",
                "prix_devis": m.get("prix_achat") or 0,
                "article": (
                    {
                        k: a[k]
                        for k in ("id", "ref", "designation", "prix_achat", "prix_vente", "coef_marge", "frais_generaux", "actif")
                    }
                    if a
                    else None
                ),
                "vente_calculee": vente_article(a, m.get("prix_achat") or 0) if a else None,
            }
        )
    return out


@route("POST", r"/api/articles/maj-prix")
def r_articles_maj_prix(c, corps, q):
    """Prix d'achat repris d'un devis : articles mis à jour (et prix de vente recalculé), ou créés."""
    maj, crees = 0, []
    for m in corps.get("maj") or []:
        a = c.execute("SELECT * FROM articles WHERE id=?", (int(m["id"]),)).fetchone()
        if not a:
            continue
        a = dict(a)
        pa = float(dec(m.get("prix_achat")))
        pv = vente_article(a, pa) if m.get("recalculer", True) else a["prix_vente"]
        c.execute("UPDATE articles SET prix_achat=?, prix_vente=?, maj_le=? WHERE id=?", (pa, pv, maintenant(), a["id"]))
        maj += 1
    coef = lire_parametres(c).get("catalogue", {}).get("coef_marge_defaut") or 1.3
    for m in corps.get("creer") or []:
        ref = (m.get("ref") or "").strip()
        if not ref:
            raise ErreurUtilisateur("« %s » : il faut une référence pour l'ajouter au catalogue." % (m.get("designation") or "?"))
        pa = float(dec(m.get("prix_achat")))
        a = api_article_enregistrer(
            c,
            {
                "ref": ref,
                "designation": m.get("designation") or "",
                "unite": m.get("unite") or "U",
                "prix_achat": pa,
                "coef_marge": coef,
                "prix_vente": vente_article({"coef_marge": coef}, pa),
                "fournisseur": m.get("fournisseur") or "",
                "tva": 20,
                "actif": 1,
            },
        )
        crees.append({"id": a["id"], "ref": a["ref"], "cle": m.get("cle") or ref})
    return {"maj": maj, "crees": crees}


CHAMPS_ARTICLE_DEVIS = (
    "id",
    "ref",
    "designation",
    "unite",
    "prix_achat",
    "prix_vente",
    "coef_marge",
    "frais_generaux",
    "fournisseur",
)


@route("POST", r"/api/articles/par-ids")
def r_articles_par_ids(c, corps, q):
    """Fiches des articles utilisés dans un devis (pour voir si la ligne a été modifiée par rapport au catalogue)."""
    ids = [int(x) for x in (corps.get("ids") or []) if str(x).isdigit()][:2000]
    out = []
    for i in range(0, len(ids), 500):
        part = ids[i : i + 500]
        for r in c.execute(
            "SELECT %s FROM articles WHERE id IN (%s)" % (", ".join(CHAMPS_ARTICLE_DEVIS), ",".join("?" * len(part))), part
        ):
            out.append(dict(r))
    return out


@route("POST", r"/api/articles/(\d+)/depuis-devis")
def r_article_depuis_devis(c, corps, q, aid):
    """Fiche article mise à jour avec ce qui a été modifié dans le devis (réf., désignation, unité, prix d'achat)."""
    a = c.execute("SELECT * FROM articles WHERE id=?", (int(aid),)).fetchone()
    if not a:
        raise ErreurUtilisateur("Article introuvable dans le catalogue.")
    a = dict(a)
    v = {}
    for k in ("ref", "designation", "unite"):
        if k in corps and corps[k] is not None:
            v[k] = str(corps[k]).strip() if k != "designation" else str(corps[k])
    if "ref" in v and not v["ref"]:
        raise ErreurUtilisateur("La référence ne peut pas être vide.")
    if "prix_achat" in corps and corps["prix_achat"] is not None:
        v["prix_achat"] = float(dec(corps["prix_achat"]))
        if corps.get("recalculer", True):
            v["prix_vente"] = vente_article(a, v["prix_achat"])
    if not v:
        return {k: a[k] for k in CHAMPS_ARTICLE_DEVIS}
    r = api_article_enregistrer(c, v, int(aid))
    return {k: r[k] for k in CHAMPS_ARTICLE_DEVIS}
