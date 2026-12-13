# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


@route("GET", r"/api/articles")
def r_articles(c, corps, q):
    return api_articles_liste(
        c, q.get("q", ""), q.get("archives") == "1", int(q.get("limite", 300)), q.get("famille", ""), q.get("categorie", "")
    )


@route("GET", r"/api/articles/(\d+)")
def r_article(c, corps, q, aid):
    r = c.execute("SELECT * FROM articles WHERE id=?", (int(aid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Article introuvable.")
    return dict(r)


@route("POST", r"/api/articles")
def r_article_creer(c, corps, q):
    return api_article_enregistrer(c, corps)


@route("PUT", r"/api/articles/(\d+)")
def r_article_maj(c, corps, q, aid):
    return api_article_enregistrer(c, corps, int(aid))


@route("DELETE", r"/api/articles/(\d+)")
def r_article_suppr(c, corps, q, aid):
    c.execute("DELETE FROM articles WHERE id=?", (int(aid),))
    return {"ok": True}


def taux_horaire(c):
    """{code: taux} pour la main d'œuvre ; la clé "" donne le taux par défaut."""
    cat = params_courants(c).get("catalogue", {})
    taux = {}
    for t in cat.get("main_oeuvre") or []:
        try:
            taux[str(t.get("code") or "")] = float(dec(t.get("taux")))
        except Exception:
            pass
    defaut = cat.get("code_mo_defaut")
    taux[""] = taux.get(defaut, float(dec(cat.get("taux_horaire"))) if not taux else next(iter(taux.values())))
    return taux


@route("GET", r"/api/ouvrages")
def r_ouvrages(c, corps, q):
    return api_ouvrages_liste(c, q.get("q", ""), taux_horaire(c), q.get("famille", ""))


@route("GET", r"/api/ouvrages/(\d+)")
def r_ouvrage(c, corps, q, oid):
    return ouvrage_complet(c, int(oid), taux_horaire(c))


@route("POST", r"/api/ouvrages")
def r_ouvrage_creer(c, corps, q):
    return ouvrage_complet(c, api_ouvrage_enregistrer(c, corps), taux_horaire(c))


def ouvrage_depuis_tache(c, corps):
    """Enregistre au catalogue une tâche faite dans un devis (nouvel ouvrage, ou mise à jour de l'ouvrage
    indiqué). Main d'œuvre -> taux horaire, fourniture liée à un article -> l'article, le reste -> élément libre."""
    l = corps.get("ligne") or {}
    texte = (l.get("designation") or "").replace("\r", "")
    premiere, _, reste = texte.partition("\n")
    titre = re.sub(
        r"\*\*|\[(?:centre|droite)\]|\[/?(?:u|i|grand|petit)\]|\[couleur=#[0-9a-fA-F]+\]|\[/couleur\]|\[taille=\d+\]|\[/taille\]",
        "",
        premiere,
    ).strip()
    elements, coefs = [], {}
    for e in l.get("composition") or []:
        t = e.get("type")
        cat = (
            "main_oeuvre"
            if t == "main_oeuvre"
            else (e.get("categorie") or ("fourniture" if t == "fourniture" else "sous_traitance"))
        )
        if e.get("fg") is not None and cat not in coefs:
            coefs[cat] = {"fg": e.get("fg") or 1, "bn": e.get("bn") or 1}
        if t == "main_oeuvre":
            elements.append(
                {
                    "type": "main_oeuvre",
                    "code_mo": e.get("code_mo") or e.get("ref") or "",
                    "designation": e.get("designation") or "Main d'œuvre",
                    "quantite": e.get("quantite"),
                }
            )
        elif (
            t == "fourniture"
            and e.get("article_id")
            and c.execute("SELECT 1 FROM articles WHERE id=?", (e["article_id"],)).fetchone()
        ):
            elements.append({"type": "article", "article_id": e["article_id"], "quantite": e.get("quantite")})
        else:
            elements.append(
                {
                    "type": "libre",
                    "designation": e.get("designation") or e.get("ref") or "",
                    "quantite": e.get("quantite"),
                    "prix_unitaire": e.get("prix_vente"),
                }
            )
    valeurs = {
        "ref": (corps.get("ref") or "").strip(),
        "designation": titre,
        "description": reste.strip("\n"),
        "unite": l.get("unite") or "U",
        "tva": l.get("tva") if l.get("tva") is not None else 20,
        "famille": corps.get("famille") or "",
        "mot_cle": corps.get("mot_cle") or "",
        "prix_force": l.get("prix_unitaire") if l.get("prix_impose") else None,
        "date_tarif": maintenant()[:10],
        "elements": elements,
    }
    if coefs:
        valeurs["coefs"] = {k: coefs.get(k) or {"fg": 1, "bn": 1} for k in CATEGORIES_COEF}
    oid = corps.get("ouvrage_id") if corps.get("mettre_a_jour") else None
    return ouvrage_complet(c, api_ouvrage_enregistrer(c, valeurs, int(oid) if oid else None), taux_horaire(c))


@route("POST", r"/api/ouvrages/depuis-tache")
def r_ouvrage_depuis_tache(c, corps, q):
    return ouvrage_depuis_tache(c, corps)


@route("PUT", r"/api/ouvrages/(\d+)")
def r_ouvrage_maj(c, corps, q, oid):
    return ouvrage_complet(c, api_ouvrage_enregistrer(c, corps, int(oid)), taux_horaire(c))


# ---------- catalogue : modèles de texte (lignes « Texte » de l'étude) ----------
@route("GET", r"/api/textes")
def r_textes(c, corps, q):
    sql, args = "SELECT * FROM textes_catalogue WHERE 1=1", []
    for mot in (q.get("q") or "").split():
        sql += " AND (titre LIKE ? OR texte LIKE ?)"
        args += ["%" + mot + "%"] * 2
    return [dict(r) for r in c.execute(sql + " ORDER BY titre COLLATE NOCASE", args)]


@route("POST", r"/api/textes")
def r_texte_creer(c, corps, q):
    titre, texte = str(corps.get("titre") or "").strip(), str(corps.get("texte") or "")
    if not titre:
        raise ErreurUtilisateur("Donnez un titre au modèle de texte.")
    cur = c.execute(
        "INSERT INTO textes_catalogue(titre, texte, famille, modifie_le) VALUES(?,?,?,?)",
        (titre, texte, str(corps.get("famille") or "").strip(), maintenant()),
    )
    c.commit()
    return {"id": cur.lastrowid}


@route("PUT", r"/api/textes/(\d+)")
def r_texte_maj(c, corps, q, tid):
    titre = str(corps.get("titre") or "").strip()
    if not titre:
        raise ErreurUtilisateur("Donnez un titre au modèle de texte.")
    c.execute(
        "UPDATE textes_catalogue SET titre=?, texte=?, famille=?, modifie_le=? WHERE id=?",
        (titre, str(corps.get("texte") or ""), str(corps.get("famille") or "").strip(), maintenant(), int(tid)),
    )
    c.commit()
    return {"ok": True}


@route("DELETE", r"/api/textes/(\d+)")
def r_texte_suppr(c, corps, q, tid):
    c.execute("DELETE FROM textes_catalogue WHERE id=?", (int(tid),))
    c.commit()
    return {"ok": True}


@route("GET", r"/api/lots")
def r_lots(c, corps, q):
    return api_lots_liste(c, q.get("q", ""))


@route("GET", r"/api/lots/(\d+)")
def r_lot(c, corps, q, lid):
    r = c.execute("SELECT * FROM lots_catalogue WHERE id=?", (int(lid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Lot introuvable.")
    return lot_catalogue_dict(r)


@route("GET", r"/api/lots/(\d+)/lignes")
def r_lot_lignes(c, corps, q, lid):
    return lignes_lot_a_inserer(c, int(lid))


@route("POST", r"/api/lots")
def r_lot_creer(c, corps, q):
    return api_lot_enregistrer(c, corps)


@route("PUT", r"/api/lots/(\d+)")
def r_lot_maj(c, corps, q, lid):
    return api_lot_enregistrer(c, corps, int(lid))


@route("DELETE", r"/api/lots/(\d+)")
def r_lot_suppr(c, corps, q, lid):
    c.execute("DELETE FROM lots_catalogue WHERE id=?", (int(lid),))
    return {"ok": True}


@route("DELETE", r"/api/ouvrages/(\d+)")
def r_ouvrage_suppr(c, corps, q, oid):
    c.execute("DELETE FROM ouvrages WHERE id=?", (int(oid),))
    return {"ok": True}


@route("GET", r"/api/articles/(\d+)/historique")
def r_article_historique(c, corps, q, aid):
    """Prix de l'article dans tous les devis et factures (aussi les anciens, repris de Batifree) : ses lignes
    et les fournitures des ouvrages, par l'article ou, à défaut, par la même référence."""
    a = c.execute("SELECT id, ref FROM articles WHERE id=?", (int(aid),)).fetchone()
    if not a:
        raise ErreurUtilisateur("Article introuvable.")
    aid, ref = a["id"], (a["ref"] or "").strip()
    meme = lambda x: (x.get("article_id") == aid) or (not x.get("article_id") and ref and str(x.get("ref") or "").strip() == ref)
    sortes = {"devis": "devis", "facture": "facture", "avoir": "avoir"}
    out, clients = [], {}
    sql = (
        "SELECT d.id, d.type, d.genre, d.numero, d.emise_le, d.date_doc, d.statut, d.client_id, d.client_fige, "
        "l.type AS ltype, l.ref, l.article_id, l.designation, l.quantite, l.unite, l.prix_unitaire, l.prix_achat, l.composition "
        "FROM document_lignes l JOIN documents d ON d.id = l.document_id "
        "WHERE (l.type='ligne' AND (l.article_id=? OR (l.article_id IS NULL AND ?<>'' AND TRIM(l.ref)=?))) "
        "OR (l.type='tache' AND (l.composition LIKE ? OR l.composition LIKE ?)) ORDER BY d.date_doc DESC, d.id DESC"
    )
    motifs = ('%%"article_id": %d%%' % aid, "%%%s%%" % ref if ref else "\x00")  # (vérifié ensuite élément par élément)
    for r in c.execute(sql, (aid, ref, ref) + motifs):
        x = dict(r)
        if x["client_id"] not in clients:
            try:
                fige = json.loads(x["client_fige"] or "null")
            except ValueError:
                fige = None
            clients[x["client_id"]] = nom_client(fige or ligne_client(c, x["client_id"]))
        base = {
            "id": x["id"],
            "date_doc": x["date_doc"],
            "numero": x["numero"] if (x["type"] == "devis" or x["emise_le"]) else "",
            "sorte": (x["genre"] or sortes.get(x["type"], x["type"])),
            "client_nom": clients[x["client_id"]],
        }
        if x["ltype"] == "ligne":
            out.append(
                dict(
                    base,
                    dans="",
                    quantite=x["quantite"],
                    unite=x["unite"],
                    prix_achat=x["prix_achat"],
                    prix_vente=x["prix_unitaire"],
                )
            )
            continue
        try:
            comp = json.loads(x["composition"] or "[]")
        except ValueError:
            continue
        for e in comp if isinstance(comp, list) else []:
            if isinstance(e, dict) and e.get("type") != "main_oeuvre" and meme(e):
                out.append(
                    dict(
                        base,
                        dans=(x["designation"] or "").replace("**", "").split("\n")[0][:80],
                        quantite=e.get("quantite"),
                        unite=e.get("unite"),
                        prix_achat=e.get("prix_achat"),
                        prix_vente=e.get("prix_vente"),
                    )
                )
    return out


@route("GET", r"/api/ouvrages/(\d+)/historique")
def r_ouvrage_historique(c, corps, q, oid):
    """Devis (et plus tard factures) où cet ouvrage a été utilisé, avec le prix appliqué."""
    o = c.execute("SELECT ref FROM ouvrages WHERE id=?", (int(oid),)).fetchone()
    if not o:
        raise ErreurUtilisateur("Ouvrage introuvable.")
    statuts = ("accepte",) if q.get("tous") != "1" else tuple(STATUTS_DOC)
    sql = (
        "SELECT d.id, d.type, d.numero, d.date_doc, d.statut, d.objet, d.client_id, d.client_fige, "
        "l.quantite, l.prix_unitaire, l.unite, l.option, l.prix_impose, l.position, l.niveau "
        "FROM document_lignes l JOIN documents d ON d.id = l.document_id "
        "WHERE l.type='tache' AND (l.ouvrage_id=? OR (l.ouvrage_id IS NULL AND l.ref<>'' AND l.ref=?)) "
        "AND d.statut IN (%s) ORDER BY d.date_doc DESC, d.id DESC, l.position" % ",".join("?" * len(statuts))
    )
    out = []
    for r in c.execute(sql, [int(oid), o["ref"]] + list(statuts)):
        x = dict(r)
        try:
            fige = json.loads(x.pop("client_fige") or "null")
        except ValueError:
            fige = None
        x["client_nom"] = nom_client(fige or ligne_client(c, x["client_id"]))
        # lot où se trouve la ligne (pour s'y retrouver quand l'ouvrage est plusieurs fois dans le devis)
        lot = c.execute(
            "SELECT designation FROM document_lignes WHERE document_id=? AND type='lot' AND position<? AND COALESCE(niveau,0)<? "
            "ORDER BY position DESC LIMIT 1",
            (x["id"], x["position"], x["niveau"] or 0),
        ).fetchone()
        x["lot"] = (lot["designation"] or "").split("\n")[0] if lot else ""
        out.append(x)
    return out


@route("POST", r"/api/ouvrages/calcul")
def r_ouvrage_calcul(c, corps, q):
    taux = taux_horaire(c)
    elements = [enrichir_element(c, e) for e in corps.get("elements") or []]
    coefs = corps.get("coefs") if isinstance(corps.get("coefs"), dict) else None
    comp, pc = calcul_ouvrage(c, elements, coefs, taux)
    # prix de vente unitaire de chaque élément (un sous-ouvrage = prix d'une unité du sous-ouvrage)
    pu = []
    for e in elements:
        ce, pe = calcul_ouvrage(c, [dict(e, quantite=1)], coefs, taux)
        x = {"vente": pe["vente"], "achat": pe["debourse"]}
        if e.get("type") == "ouvrage":
            x["detail"] = ce  # contenu d'UNE unité du sous-ouvrage (pour l'afficher replié/déplié)
        pu.append(x)
    return {
        "prix_calcule": pc["vente"],
        "debourse": pc["debourse"],
        "materiel": pc["materiel"],
        "heures": pc["heures"],
        "elements": pu,
    }


@route("GET", r"/api/catalogue/recherche")
def r_recherche(c, corps, q):
    return api_recherche_catalogue(c, q.get("q", ""), taux_horaire(c), q.get("genre", ""), q.get("famille", ""))
