# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Lots du catalogue : un lot tout fait (titre + ses lignes), inséré d'un coup dans un devis
# ---------------------------------------------------------------------------
def sans_accents(t):
    return unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode("ascii")


def lot_catalogue_dict(r):
    x = dict(r)
    x["lignes"] = [l for l in charger_json(x.get("lignes"), []) if isinstance(l, dict)]
    lg = [dict(l) for l in x["lignes"]]
    preparer_lignes(lg)
    x["prix"] = calculer_totaux(lg)["total_lignes_ht"] if lg else 0.0
    x["nb_lignes"] = sum(1 for l in x["lignes"] if l.get("type") in ("ligne", "tache"))
    return x


def api_lots_liste(c, q=""):
    rows = [lot_catalogue_dict(r) for r in c.execute("SELECT * FROM lots_catalogue ORDER BY designation COLLATE NOCASE, id")]
    mots = [m for m in sans_accents(q or "").lower().split() if m]
    if mots:
        rows = [
            x
            for x in rows
            if all(
                m
                in sans_accents(
                    " ".join(
                        [x["ref"] or "", x["designation"] or "", x["famille"] or ""]
                        + [str(l.get("designation") or "") for l in x["lignes"]]
                    )
                ).lower()
                for m in mots
            )
        ]
    return rows


def api_lot_enregistrer(c, v, lid=None):
    lignes = [dict(l) for l in v.get("lignes") or [] if isinstance(l, dict)]
    for l in lignes:
        l.pop("id", None)
        l["niveau"] = max(0, int(l.get("niveau") or 0))
        if l.get("type") not in ("ligne", "tache", "texte", "lot"):
            l["type"] = "ligne"
    if not (str(v.get("designation") or "").strip()):
        raise ErreurUtilisateur("Donnez un titre au lot.")
    val = {
        "ref": str(v.get("ref") or "").strip(),
        "designation": str(v.get("designation") or "").strip(),
        "famille": str(v.get("famille") or "").strip(),
        "quantite": float(dec(v.get("quantite") if v.get("quantite") not in (None, "") else 1)),
        "lignes": json.dumps(lignes, ensure_ascii=False),
        "notes": str(v.get("notes") or ""),
        "maj_le": maintenant(),
    }
    if lid:
        c.execute("UPDATE lots_catalogue SET %s WHERE id=?" % ", ".join("%s=?" % k for k in val), list(val.values()) + [lid])
    else:
        val["cree_le"] = maintenant()
        lid = c.execute(
            "INSERT INTO lots_catalogue(%s) VALUES (%s)" % (", ".join(val), ", ".join("?" * len(val))), list(val.values())
        ).lastrowid
    return lot_catalogue_dict(c.execute("SELECT * FROM lots_catalogue WHERE id=?", (lid,)).fetchone())


def lignes_lot_a_inserer(c, lid):
    """Lignes d'un lot du catalogue pour un devis : le titre du lot, puis ses lignes, aux prix actuels du catalogue
    (articles et ouvrages qui y sont toujours ; une ligne libre garde son prix)."""
    r = c.execute("SELECT * FROM lots_catalogue WHERE id=?", (lid,)).fetchone()
    if not r:
        raise ErreurUtilisateur("Lot introuvable.")
    lot = lot_catalogue_dict(r)
    taux = taux_horaire(c)
    out = [{"type": "lot", "designation": lot["designation"], "quantite": lot["quantite"] or 1, "niveau": 0}]
    for l in lot["lignes"]:
        l = dict(l, niveau=int(l.get("niveau") or 0) + 1)
        try:
            if l.get("type") == "ligne" and l.get("article_id"):
                a = c.execute(
                    "SELECT prix_vente, prix_achat, fournisseur FROM articles WHERE id=?", (l["article_id"],)
                ).fetchone()
                if a and not l.get("prix_impose"):
                    l.update(prix_unitaire=a["prix_vente"], prix_achat=a["prix_achat"])
            elif l.get("type") == "tache" and l.get("ouvrage_id") and not l.get("prix_impose"):
                o = ouvrage_complet(c, l["ouvrage_id"], taux)
                l.update(
                    prix_unitaire=o["prix"], composition=o["composition"], prix_impose=1 if o.get("prix_force") is not None else 0
                )
        except ErreurUtilisateur:
            pass  # (article ou ouvrage retiré du catalogue : la ligne garde ses prix)
        out.append(l)
    return out


def api_familles(c, genre=""):
    if genre == "ouvrage":
        sql = "SELECT DISTINCT famille FROM ouvrages WHERE famille<>'' AND COALESCE(actif, 1)=1 ORDER BY 1 COLLATE NOCASE"
    elif genre == "article":
        sql = "SELECT DISTINCT famille FROM articles WHERE famille<>'' ORDER BY 1 COLLATE NOCASE"
    else:
        sql = (
            "SELECT famille FROM articles WHERE famille<>'' UNION SELECT famille FROM ouvrages "
            "WHERE famille<>'' ORDER BY 1 COLLATE NOCASE"
        )
    return [r[0] for r in c.execute(sql).fetchall()]
