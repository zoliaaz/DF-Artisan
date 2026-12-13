# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Module « Électricien » : plans d'implantation électrique (murs, portes, fenêtres, appareillages,
# liaisons interrupteur -> lumières, circuits). Un plan peut être rattaché à un client, à un devis et à
# une adresse. Le dessin est gardé tel quel en JSON (colonne « donnees ») : c'est l'interface (web/js/plan.js)
# qui le lit et l'écrit. GET /api/plans/<id>/materiel donne la liste du matériel (pour un devis, plus tard).
# ---------------------------------------------------------------------------
def _plan_ligne(c, r, avec_donnees=False):
    p = dict(r)
    cl = ligne_client(c, p["client_id"]) if p.get("client_id") else None
    p["client_nom"] = nom_client(cl) if cl else ""
    d = (
        c.execute("SELECT numero, objet FROM documents WHERE id=?", (p["document_id"],)).fetchone()
        if p.get("document_id")
        else None
    )
    p["document_numero"], p["document_objet"] = (d["numero"], d["objet"]) if d else ("", "")
    if avec_donnees:
        try:
            p["donnees"] = json.loads(p.get("donnees") or "{}")
        except ValueError:
            p["donnees"] = {}
    else:
        p.pop("donnees", None)
    return p


@route("GET", r"/api/plans")
def r_plans(c, corps, q):
    """Plans, études d'éclairement, tableaux électriques et schémas (genre=plan|eclairage|etiquettes (tableaux électriques)|schema (interphone, portail) ; sans genre : tous), filtrés par client ou devis."""
    sql, args = "SELECT * FROM plans WHERE 1=1", []
    if q.get("genre"):
        sql += " AND COALESCE(genre, 'plan')=?"
        args.append(q["genre"])
    for k in ("client_id", "document_id"):
        if q.get(k):
            sql += " AND %s=?" % k
            args.append(int(q[k]))
    # (plans : date du tableau électrique fait depuis le plan, lue dans le JSON sans le charger en entier)
    try:
        lignes = c.execute(
            sql.replace(
                "SELECT *",
                "SELECT *, json_extract(donnees, '$.etiquettes_le') AS etiquettes_le, json_extract(donnees, '$.devis_le') AS devis_le, json_extract(donnees, '$.armoire.groupe') AS armoire_groupe, json_extract(donnees, '$.armoire.parent') AS armoire_parent, json_extract(donnees, '$.armoire.sans_coffret') AS armoire_sans_coffret",
                1,
            )
            + " ORDER BY modifie_le DESC",
            args,
        ).fetchall()
    except Exception:
        lignes = c.execute(sql + " ORDER BY modifie_le DESC", args).fetchall()
    return [_plan_ligne(c, r) for r in lignes]


@route("GET", r"/api/plans/(\d+)")
def r_plan(c, corps, q, pid):
    r = c.execute("SELECT * FROM plans WHERE id=?", (int(pid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Plan introuvable.")
    return _plan_ligne(c, r, True)


def _plan_valeurs(corps):
    v = {}
    for k in ("nom", "adresse"):
        if k in corps:
            v[k] = str(corps.get(k) or "")
    if "genre" in corps:
        v["genre"] = corps.get("genre") if corps.get("genre") in ("eclairage", "etiquettes", "schema") else "plan"
    for k in ("client_id", "document_id"):
        if k in corps:
            v[k] = int(corps[k]) if corps.get(k) else None
    if "donnees" in corps:
        v["donnees"] = json.dumps(corps.get("donnees") or {}, ensure_ascii=False)
    return v


@route("POST", r"/api/plans")
def r_plan_creer(c, corps, q):
    v = _plan_valeurs(corps)
    v.setdefault("nom", "Plan")
    if v.get("document_id") and not v.get("client_id"):
        d = c.execute("SELECT client_id, chantier_adresse FROM documents WHERE id=?", (v["document_id"],)).fetchone()
        if d:
            v["client_id"] = d["client_id"]
            v.setdefault("adresse", d["chantier_adresse"] or "")
    v["cree_le"] = v["modifie_le"] = maintenant()
    cles = sorted(v)
    cur = c.execute("INSERT INTO plans(%s) VALUES(%s)" % (", ".join(cles), ", ".join("?" * len(cles))), [v[k] for k in cles])
    c.commit()
    return r_plan(c, {}, {}, cur.lastrowid)


@route("PUT", r"/api/plans/(\d+)")
def r_plan_maj(c, corps, q, pid):
    pid = int(pid)
    r = c.execute("SELECT modifie_le FROM plans WHERE id=?", (pid,)).fetchone()
    if not r:
        raise ErreurUtilisateur("Plan introuvable.")
    connue = corps.get("_modifie_le")
    if connue and r["modifie_le"] and connue != r["modifie_le"]:
        raise ErreurUtilisateur(
            "Ce plan a été modifié dans un autre onglet depuis son ouverture ici : rechargez la page (F5) pour ne pas l'écraser."
        )
    v = _plan_valeurs(corps)
    # (données envoyées sans « armoire » : le lien entre armoires d'une installation est gardé)
    nd = corps.get("donnees")
    if "donnees" in v and isinstance(nd, dict) and "armoire" not in nd:
        try:
            a = c.execute("SELECT json_extract(donnees, '$.armoire') AS a FROM plans WHERE id=?", (pid,)).fetchone()
        except Exception:
            a = None
        if a and a["a"]:
            v["donnees"] = json.dumps(dict(nd, armoire=json.loads(a["a"])), ensure_ascii=False)
    v["modifie_le"] = maintenant()
    c.execute("UPDATE plans SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [pid])
    c.commit()
    return {"ok": True, "modifie_le": v["modifie_le"]}


@route("DELETE", r"/api/plans/(\d+)")
def r_plan_suppr(c, corps, q, pid):
    c.execute("DELETE FROM plans WHERE id=?", (int(pid),))
    c.commit()
    return {"ok": True}


@route("POST", r"/api/plans/(\d+)/dupliquer")
def r_plan_dupliquer(c, corps, q, pid):
    r = c.execute("SELECT * FROM plans WHERE id=?", (int(pid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Plan introuvable.")
    return r_plan_creer(
        c,
        {
            "nom": (r["nom"] or "Plan") + " (copie)",
            "client_id": r["client_id"],
            "document_id": r["document_id"],
            "adresse": r["adresse"],
            "genre": r["genre"] or "plan",
            "donnees": json.loads(r["donnees"] or "{}"),
        },
        {},
    )


@route("GET", r"/api/plans/(\d+)/materiel")
def r_plan_materiel(c, corps, q, pid):
    """Liste du matériel du plan (nombre de chaque appareil, par pièce et en tout ; départs par circuit) :
    format d'échange prévu pour pré-remplir un devis plus tard."""
    p = r_plan(c, {}, {}, pid)
    d = p.get("donnees") or {}
    # niveaux (étages) : le niveau affiché est dans « objets », les autres dans « etages »
    noms_niv = {n.get("id"): n.get("nom") or "" for n in d.get("niveaux") or []}
    niveaux = [(d.get("niveau"), d.get("objets") or [])] + [
        (k, (v or {}).get("objets") or []) for k, v in (d.get("etages") or {}).items()
    ]
    tous = []
    total, par_piece, par_niveau = {}, {}, {}
    for niv, objets in niveaux:
        for o in objets:
            if o.get("genre") != "symbole":
                continue
            tous.append(o)
            t = o.get("type") or "?"
            total[t] = total.get(t, 0) + 1
            piece = o.get("piece") or ""
            if len(niveaux) > 1 and noms_niv.get(niv):
                piece = (noms_niv[niv] + " · " + piece) if piece else noms_niv[niv]
            par_piece.setdefault(piece, {})[t] = par_piece.setdefault(piece, {}).get(t, 0) + 1
            if len(niveaux) > 1:
                n = noms_niv.get(niv) or ""
                par_niveau.setdefault(n, {})[t] = par_niveau.setdefault(n, {}).get(t, 0) + 1
    circuits = [
        {
            "nom": ci.get("nom"),
            "calibre": ci.get("calibre"),
            "appareils": sum(1 for o in tous if o.get("circuit") == ci.get("id")),
        }
        for ci in d.get("circuits") or []
    ]
    return {"plan": p["nom"], "total": total, "par_piece": par_piece, "par_niveau": par_niveau, "circuits": circuits}
