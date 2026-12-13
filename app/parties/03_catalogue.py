# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Catalogue : articles et ouvrages
# ---------------------------------------------------------------------------
def api_articles_liste(c, q, archives=False, limite=300, famille="", categorie=""):
    sql = "SELECT * FROM articles WHERE 1=1"
    args = []
    if categorie:
        sql += " AND COALESCE(categorie, 'fourniture')=?"
        args.append(categorie)
    if famille:
        sql += " AND (famille=? OR famille LIKE ?)"  # une famille et ses sous-familles (« A > B »)
        args += [famille, famille + " > %"]
    if not archives:
        sql += " AND actif=1"
    if q:
        for mot in q.split():
            # (sans la famille ni la catégorie : elles ont leur propre filtre)
            sql += " AND (ref LIKE ? OR designation LIKE ? OR ean LIKE ? OR fournisseur LIKE ? OR mot_cle LIKE ?)"
            args += ["%" + mot + "%"] * 5
    total = c.execute(sql.replace("SELECT *", "SELECT COUNT(*)"), args).fetchone()[0]
    sql += " ORDER BY designation COLLATE NOCASE LIMIT ?"
    args.append(int(limite))
    return {"articles": [dict(r) for r in c.execute(sql, args)], "total": total}


def api_article_enregistrer(c, valeurs, article_id=None):
    v = nettoyer(valeurs, CHAMPS_ARTICLE)
    if "ref" in v and not v["ref"]:
        raise ErreurUtilisateur("La référence est obligatoire.")
    v["maj_le"] = maintenant()
    try:
        if article_id:
            c.execute("UPDATE articles SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [article_id])
        else:
            if not v.get("ref"):
                raise ErreurUtilisateur("La référence est obligatoire.")
            v.setdefault("origine", "")
            cur = c.execute("INSERT INTO articles(%s) VALUES (%s)" % (", ".join(v), ", ".join("?" * len(v))), list(v.values()))
            article_id = cur.lastrowid
    except Exception as e:
        if "UNIQUE" in str(e):
            raise ErreurUtilisateur("La référence « %s » existe déjà." % v.get("ref"))
        raise
    return dict(c.execute("SELECT * FROM articles WHERE id=?", (article_id,)).fetchone())


CATEGORIES_COEF = ("fourniture", "main_oeuvre", "sous_traitance", "materiel")


def coef_categorie(coefs, categorie):
    """Coefficient de vente d'une catégorie (frais généraux x bénéfice), comme les tâches Batifree."""
    k = (coefs or {}).get(categorie) or {}
    fg = dec(k.get("fg")) if k.get("fg") not in (None, "") else Decimal("1")
    bn = dec(k.get("bn")) if k.get("bn") not in (None, "") else Decimal("1")
    return fg * bn


def enrichir_element(c, e):
    """Complète un élément d'ouvrage avec les données à jour de l'article ou du sous-ouvrage."""
    e = dict(e)
    if e.get("type") == "article" and e.get("article_id"):
        a = c.execute(
            "SELECT ref, designation, prix_vente, unite, prix_achat, fournisseur, categorie FROM articles WHERE id=?",
            (e["article_id"],),
        ).fetchone()
        if a:
            e.update(
                {
                    "article_ref": a["ref"],
                    "article_designation": a["designation"],
                    "article_prix": a["prix_vente"],
                    "article_unite": a["unite"],
                    "prix_achat_article": a["prix_achat"],
                    "article_fournisseur": a["fournisseur"],
                    "article_categorie": a["categorie"] or "fourniture",
                }
            )
            e["prix_unitaire"] = a["prix_vente"]
    if e.get("type") == "ouvrage" and e.get("sous_ouvrage_id"):
        s = c.execute("SELECT ref, designation, unite FROM ouvrages WHERE id=?", (e["sous_ouvrage_id"],)).fetchone()
        if s:
            e.update({"sous_ref": s["ref"], "sous_designation": s["designation"], "sous_unite": s["unite"]})
    return e


def elements_ouvrage(c, ouvrage_id):
    rows = [dict(r) for r in c.execute("SELECT * FROM ouvrage_elements WHERE ouvrage_id=? ORDER BY position, id", (ouvrage_id,))]
    return [enrichir_element(c, r) for r in rows]


def _pv(pa, coefs, categorie, prix_vente_seul):
    if coefs:
        k = coefs.get(categorie) or {}
        return float(prix_vente_coefs(pa, k.get("fg") or 1, k.get("bn") or 1))
    return float(dec(prix_vente_seul))


def _avec_coefs(el, coefs, categorie):
    """garde les coefficients dans la composition : le devis recalcule la vente si l'achat change"""
    if coefs:
        k = coefs.get(categorie) or {}
        el["fg"], el["bn"] = float(dec(k.get("fg") or 1)), float(dec(k.get("bn") or 1))
    return el


def composition_ouvrage(c, elements, taux, coefs=None, facteur=Decimal("1"), pile=()):
    """Éléments d'un ouvrage du catalogue -> composition d'une tâche de devis (copie figée,
    modifiable ensuite dans le devis sans toucher au catalogue).
    - sans coefficients : prix de vente de l'article, taux horaire de la main d'œuvre ;
    - avec coefficients (tâches Batifree) : prix d'achat x frais généraux x bénéfice de la catégorie.
    Un sous-ouvrage est développé (ses éléments x la quantité), avec les coefficients de l'ouvrage parent."""
    comp = []
    for e in elements:
        q = dec(e.get("quantite")) * facteur
        t = e.get("type")
        if t == "main_oeuvre":
            code = e.get("code_mo") or ""
            pa = float(dec(taux.get(code, taux.get("", 0))))
            comp.append(
                _avec_coefs(
                    {
                        "type": "main_oeuvre",
                        "code_mo": code,
                        "ref": code,
                        "designation": e.get("designation") or "Main d'œuvre",
                        "unite": "h",
                        "quantite": float(q),
                        "prix_achat": pa,
                        "prix_vente": _pv(pa, coefs, "main_oeuvre", pa),
                    },
                    coefs,
                    "main_oeuvre",
                )
            )
        elif t == "article":
            cat = e.get("article_categorie") or "fourniture"
            pa = float(dec(e.get("prix_achat_article")))
            comp.append(
                _avec_coefs(
                    {
                        "type": "fourniture" if cat == "fourniture" else "autre",
                        "categorie": cat,
                        "article_id": e.get("article_id"),
                        "ref": e.get("article_ref") or "",
                        "designation": e.get("article_designation") or e.get("designation") or "",
                        "unite": e.get("article_unite") or "",
                        "quantite": float(q),
                        "prix_achat": pa,
                        "prix_vente": _pv(pa, coefs, cat, e.get("prix_unitaire")),
                        "fournisseur": e.get("article_fournisseur") or "",
                    },
                    coefs,
                    cat,
                )
            )
        elif t == "ouvrage":
            sid = e.get("sous_ouvrage_id")
            s = c.execute("SELECT * FROM ouvrages WHERE id=?", (sid,)).fetchone() if sid else None
            if not s or sid in pile:
                continue
            sous = elements_ouvrage(c, sid)
            if sous:
                comp += composition_ouvrage(c, sous, taux, coefs or charger_json(s["coefs"], None), q, pile + (sid,))
            elif s["prix_force"] is not None:
                pu = float(dec(s["prix_force"]))
                comp.append(
                    {
                        "type": "autre",
                        "ref": s["ref"],
                        "designation": s["designation"],
                        "unite": s["unite"],
                        "quantite": float(q),
                        "prix_achat": pu,
                        "prix_vente": pu,
                    }
                )
        else:
            pu = float(dec(e.get("prix_unitaire")))
            comp.append(
                {
                    "type": "autre",
                    "ref": "",
                    "designation": e.get("designation") or "",
                    "unite": "",
                    "quantite": float(q),
                    "prix_achat": pu,
                    "prix_vente": pu,
                }
            )
    return comp


def calcul_ouvrage(c, elements, coefs, taux):
    comp = composition_ouvrage(c, elements, taux, coefs)
    pc = prix_composition(comp)
    return comp, pc


def ouvrage_complet(c, ouvrage_id, taux):
    r = c.execute("SELECT * FROM ouvrages WHERE id=?", (ouvrage_id,)).fetchone()
    if not r:
        raise ErreurUtilisateur("Ouvrage introuvable.")
    o = dict(r)
    o["coefs"] = charger_json(o.get("coefs"), None)
    o["elements"] = elements_ouvrage(c, ouvrage_id)
    for e in o["elements"]:
        if e["type"] == "main_oeuvre":
            e["prix_unitaire"] = float(dec(taux.get(e.get("code_mo") or "", taux.get("", 0))))
    o["composition"], pc = calcul_ouvrage(c, o["elements"], o["coefs"], taux)
    o["prix_calcule"] = pc["vente"]
    o["debourse"] = pc["debourse"]
    o["materiel"] = pc["materiel"]
    o["heures"] = pc["heures"]
    o["prix"] = o["prix_force"] if o["prix_force"] is not None else o["prix_calcule"]
    return o


def api_ouvrages_liste(c, q, taux, famille=""):
    sql = "SELECT id FROM ouvrages WHERE COALESCE(actif, 1)=1"
    args = []
    if famille:
        sql += " AND (famille=? OR famille LIKE ?)"  # une famille et ses sous-familles (« A > B »)
        args += [famille, famille + " > %"]
    for mot in (q or "").split():
        sql += " AND (ref LIKE ? OR designation LIKE ? OR description LIKE ? OR mot_cle LIKE ?)"  # (famille : son filtre)
        args += ["%" + mot + "%"] * 4
    sql += " ORDER BY designation COLLATE NOCASE"
    return [ouvrage_complet(c, r["id"], taux) for r in c.execute(sql, args).fetchall()]


CHAMPS_OUVRAGE = ("ref", "designation", "description", "unite", "tva", "prix_force", "famille", "mot_cle", "actif", "date_tarif")


def api_ouvrage_enregistrer(c, valeurs, ouvrage_id=None):
    champs = {k: valeurs.get(k) for k in CHAMPS_OUVRAGE if k in valeurs}
    v = nettoyer(champs, CHAMPS_OUVRAGE)
    if "description" in champs:
        v["description"] = (champs.get("description") or "").rstrip()
    if "coefs" in valeurs:
        k = valeurs.get("coefs")
        v["coefs"] = (
            json.dumps(
                {
                    cat: {
                        "fg": float(dec((k.get(cat) or {}).get("fg") or 1)),
                        "bn": float(dec((k.get(cat) or {}).get("bn") or 1)),
                    }
                    for cat in CATEGORIES_COEF
                }
            )
            if isinstance(k, dict)
            else None
        )
    if not v.get("ref") and not ouvrage_id:
        raise ErreurUtilisateur("La référence de l'ouvrage est obligatoire.")
    v["modifie_le"] = maintenant()
    try:
        if ouvrage_id:
            c.execute("UPDATE ouvrages SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [ouvrage_id])
        else:
            cur = c.execute("INSERT INTO ouvrages(%s) VALUES (%s)" % (", ".join(v), ", ".join("?" * len(v))), list(v.values()))
            ouvrage_id = cur.lastrowid
    except Exception as e:
        if "UNIQUE" in str(e):
            raise ErreurUtilisateur("La référence « %s » existe déjà." % v.get("ref"))
        raise
    if "elements" in valeurs:
        c.execute("DELETE FROM ouvrage_elements WHERE ouvrage_id=?", (ouvrage_id,))
        for i, e in enumerate(valeurs.get("elements") or []):
            t = e.get("type") if e.get("type") in ("article", "main_oeuvre", "libre", "ouvrage") else "libre"
            sid = e.get("sous_ouvrage_id") if t == "ouvrage" else None
            if t == "ouvrage" and (not sid or int(sid) == int(ouvrage_id)):
                continue
            c.execute(
                "INSERT INTO ouvrage_elements(ouvrage_id, position, type, article_id, designation, "
                "quantite, prix_unitaire, code_mo, sous_ouvrage_id) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    ouvrage_id,
                    i,
                    t,
                    e.get("article_id") if t == "article" else None,
                    (e.get("designation") or "").strip(),
                    float(dec(e.get("quantite"))),
                    float(dec(e.get("prix_unitaire"))),
                    (e.get("code_mo") or "") if t == "main_oeuvre" else "",
                    sid,
                ),
            )
    return ouvrage_id


def api_recherche_catalogue(c, q, taux, genre="", famille=""):
    """Pour l'ajout d'une ligne dans un devis : ouvrages puis articles correspondant à la recherche
    (genre « ouvrage » ou « article » pour n'avoir que l'un des deux, famille pour parcourir la bibliothèque)."""
    ouvrages = api_ouvrages_liste(c, q, taux, famille)[: 300 if genre == "ouvrage" else 40] if genre in ("", "ouvrage") else []
    articles = (
        api_articles_liste(c, q, limite=200 if genre == "article" else 80, famille=famille)["articles"]
        if genre in ("", "article")
        else []
    )
    res = []
    for o in ouvrages:
        res.append(
            {
                "genre": "ouvrage",
                "id": o["id"],
                "ref": o["ref"],
                "designation": o["designation"],
                "description": o["description"],
                "unite": o["unite"],
                "prix": o["prix"],
                "tva": o["tva"],
                "composition": o["composition"],
                "prix_impose": o["prix_force"] is not None,
                "debourse": o["debourse"],
                "heures": o["heures"],
                "famille": o["famille"],
            }
        )
    if genre in ("", "lot") and not famille:
        for x in api_lots_liste(c, q)[: 200 if genre == "lot" else 30]:
            res.append(
                {
                    "genre": "lot",
                    "id": x["id"],
                    "ref": x["ref"],
                    "designation": x["designation"],
                    "description": "",
                    "unite": "",
                    "prix": x["prix"],
                    "tva": None,
                    "famille": x["famille"],
                    "nb_lignes": x["nb_lignes"],
                }
            )
    for a in articles:
        res.append(
            {
                "genre": "article",
                "id": a["id"],
                "ref": a["ref"],
                "designation": a["designation"],
                "description": "",
                "unite": a["unite"],
                "prix": a["prix_vente"],
                "tva": a["tva"],
                "prix_achat": a["prix_achat"],
                "fournisseur": a["fournisseur"],
                "famille": a["famille"],
            }
        )
    return res
