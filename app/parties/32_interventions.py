# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Module « Interventions » : suivi de maintenance (interphone, portail…), parfois plusieurs fois pour le même
# problème. Un « problème » (panne d'une installation d'un client) a une chronologie d'événements : un contact du
# client (appel, SMS, mail, sur place) ou un passage (intervention). Le client, le devis et la facture sont
# facultatifs : une intervention peut démarrer par un simple appel, sans aucun document.
# Un problème peut être rattaché à un contact de la fiche client (ex. une résidence d'une agence immobilière), par son
# NOM : l'enregistrement d'une fiche client recrée ses contacts (leurs numéros changent), on ne peut pas s'y fier.
# Un « retour » = une demande du client (genre « contact » : appel, SMS, mail) après un premier passage : le même
# problème est revenu.
# ---------------------------------------------------------------------------
GENRES_EVENEMENT = ("contact", "passage")
STATUTS_PROBLEME = ("ouvert", "surveille", "resolu")
FACTURATIONS_EVENEMENT = ("", "facture", "garantie", "offert")


def _evenement_ligne(c, r):
    e = dict(r)
    d = c.execute("SELECT numero, type FROM documents WHERE id=?", (e["document_id"],)).fetchone() if e.get("document_id") else None
    e["document_numero"], e["document_type"] = (d["numero"], d["type"]) if d else ("", "")
    return e


def _probleme_ligne(c, r, avec_evenements=False):
    p = dict(r)
    cl = ligne_client(c, p["client_id"]) if p.get("client_id") else None
    p["client_nom"] = nom_client(cl) if cl else ""
    # (le contact de la fiche client, retrouvé par son nom : fonction et téléphone à jour)
    k = (
        c.execute(
            "SELECT * FROM client_contacts WHERE client_id=? AND nom=? ORDER BY position, id", (p["client_id"], p.get("contact_nom") or "")
        ).fetchone()
        if p.get("client_id") and p.get("contact_nom")
        else None
    )
    p["contact_fonction"] = (k["fonction"] or "") if k else ""
    p["contact_tel"] = " / ".join(x for x in ((k["telephone"], k["portable"]) if k else ()) if x)
    ev = [
        _evenement_ligne(c, e)
        for e in c.execute("SELECT * FROM interv_evenements WHERE probleme_id=? ORDER BY date, id", (p["id"],))
    ]
    vu_passage, retours = False, 0
    for e in ev:
        if e["genre"] == "passage":
            vu_passage = True
        elif vu_passage:
            retours += 1
    p["nb_contacts"] = sum(1 for e in ev if e["genre"] == "contact")
    p["nb_passages"] = sum(1 for e in ev if e["genre"] == "passage")
    p["retours"] = retours
    p["sans_facture"] = sum(1 for e in ev if e["genre"] == "passage" and e["facturation"] in ("garantie", "offert"))
    p["duree_h"] = round(sum(float(e["duree_h"] or 0) for e in ev), 2)
    p["trajet_h"] = round(sum(float(e["trajet_h"] or 0) for e in ev), 2)
    p["dernier"] = ev[-1]["date"] if ev else ""
    if avec_evenements:
        p["evenements"] = ev
    return p


@route("GET", r"/api/interventions")
def r_interventions(c, corps, q):
    """Problèmes suivis (le plus récemment actif d'abord), avec leur nombre de contacts, de passages et de retours ; filtres : client_id, statut."""
    sql, args = "SELECT * FROM interv_problemes WHERE 1=1", []
    if q.get("client_id"):
        sql += " AND client_id=?"
        args.append(int(q["client_id"]))
    if q.get("statut") in STATUTS_PROBLEME:
        sql += " AND statut=?"
        args.append(q["statut"])
    out = [_probleme_ligne(c, r) for r in c.execute(sql, args)]
    out.sort(key=lambda p: (p["dernier"] or p["cree_le"] or "", p["id"]), reverse=True)
    return out


@route("GET", r"/api/interventions/contacts")
def r_interventions_contacts(c, corps, q):
    """Tous les contacts des fiches client (nom, fonction, adresse, ville) avec leur client : pour choisir directement un contact (une résidence…) en créant un problème."""
    noms, out = {}, []
    for r in c.execute("SELECT * FROM client_contacts WHERE TRIM(COALESCE(nom, '')) != '' ORDER BY client_id, position, id"):
        if r["client_id"] not in noms:
            cl = ligne_client(c, r["client_id"])
            noms[r["client_id"]] = nom_client(cl) if cl else None
        if noms[r["client_id"]] is not None:
            out.append(
                {
                    "client_id": r["client_id"],
                    "client_nom": noms[r["client_id"]],
                    "nom": r["nom"],
                    "fonction": r["fonction"] or "",
                    "adresse": r["adresse"] or "",
                    "cp": r["cp"] or "",
                    "ville": r["ville"] or "",
                }
            )
    return out


@route("GET", r"/api/interventions/(\d+)")
def r_intervention(c, corps, q, pid):
    r = c.execute("SELECT * FROM interv_problemes WHERE id=?", (int(pid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Problème introuvable.")
    return _probleme_ligne(c, r, True)


def _probleme_valeurs(corps):
    v = {}
    for k in ("installation", "adresse", "titre", "notes", "contact_nom"):
        if k in corps:
            v[k] = str(corps.get(k) or "").strip() if k in ("installation", "titre", "contact_nom") else str(corps.get(k) or "")
    if "statut" in corps:
        v["statut"] = corps["statut"] if corps.get("statut") in STATUTS_PROBLEME else "ouvert"
    if "client_id" in corps:
        v["client_id"] = int(corps["client_id"]) if corps.get("client_id") else None
    return v


@route("POST", r"/api/interventions")
def r_intervention_creer(c, corps, q):
    v = _probleme_valeurs(corps)
    v.setdefault("titre", "")
    v["titre"] = v["titre"] or "Problème"
    v["cree_le"] = v["modifie_le"] = maintenant()
    cles = sorted(v)
    cur = c.execute(
        "INSERT INTO interv_problemes(%s) VALUES(%s)" % (", ".join(cles), ", ".join("?" * len(cles))), [v[k] for k in cles]
    )
    c.commit()
    return r_intervention(c, {}, {}, cur.lastrowid)


@route("PUT", r"/api/interventions/(\d+)")
def r_intervention_maj(c, corps, q, pid):
    pid = int(pid)
    if not c.execute("SELECT 1 FROM interv_problemes WHERE id=?", (pid,)).fetchone():
        raise ErreurUtilisateur("Problème introuvable.")
    v = _probleme_valeurs(corps)
    # (autre client : l'ancien contact ne lui appartient plus)
    if "client_id" in v and "contact_nom" not in v:
        actuel = c.execute("SELECT client_id FROM interv_problemes WHERE id=?", (pid,)).fetchone()["client_id"]
        if v["client_id"] != actuel:
            v["contact_nom"] = ""
    v["modifie_le"] = maintenant()
    c.execute("UPDATE interv_problemes SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [pid])
    c.commit()
    return r_intervention(c, {}, {}, pid)


@route("DELETE", r"/api/interventions/(\d+)")
def r_intervention_suppr(c, corps, q, pid):
    c.execute("DELETE FROM interv_evenements WHERE probleme_id=?", (int(pid),))
    c.execute("DELETE FROM interv_problemes WHERE id=?", (int(pid),))
    c.commit()
    return {"ok": True}


def _evenement_valeurs(corps):
    import datetime as _dt

    v = {}
    if "genre" in corps:
        v["genre"] = corps["genre"] if corps.get("genre") in GENRES_EVENEMENT else "passage"
    if "date" in corps:
        d = str(corps.get("date") or "")[:10]
        try:
            _dt.date.fromisoformat(d)
        except ValueError:
            d = _dt.date.today().isoformat()
        v["date"] = d
    for k in ("canal", "description", "indication_client", "cause", "action", "materiel"):
        if k in corps:
            v[k] = str(corps.get(k) or "")
    for k in ("duree_h", "trajet_h"):  # temps passé sur place, temps de trajet (heures)
        if k in corps:
            try:
                v[k] = max(0.0, float(corps.get(k) or 0))
            except (TypeError, ValueError):
                v[k] = 0.0
    if "facturation" in corps:
        v["facturation"] = corps["facturation"] if corps.get("facturation") in FACTURATIONS_EVENEMENT else ""
    if "document_id" in corps:
        v["document_id"] = int(corps["document_id"]) if corps.get("document_id") else None
    return v


@route("POST", r"/api/interventions/(\d+)/evenements")
def r_evenement_creer(c, corps, q, pid):
    import datetime as _dt

    pid = int(pid)
    p = c.execute("SELECT statut FROM interv_problemes WHERE id=?", (pid,)).fetchone()
    if not p:
        raise ErreurUtilisateur("Problème introuvable.")
    v = _evenement_valeurs(corps)
    v.setdefault("genre", "passage")
    v.setdefault("date", _dt.date.today().isoformat())
    v["probleme_id"], v["cree_le"] = pid, maintenant()
    cles = sorted(v)
    c.execute(
        "INSERT INTO interv_evenements(%s) VALUES(%s)" % (", ".join(cles), ", ".join("?" * len(cles))), [v[k] for k in cles]
    )
    # (le client rappelle pour un problème noté « résolu » : il est de nouveau ouvert)
    if v["genre"] == "contact" and p["statut"] == "resolu":
        c.execute("UPDATE interv_problemes SET statut='ouvert' WHERE id=?", (pid,))
    c.execute("UPDATE interv_problemes SET modifie_le=? WHERE id=?", (maintenant(), pid))
    c.commit()
    return r_intervention(c, {}, {}, pid)


@route("PUT", r"/api/interventions/evenements/(\d+)")
def r_evenement_maj(c, corps, q, eid):
    eid = int(eid)
    r = c.execute("SELECT probleme_id FROM interv_evenements WHERE id=?", (eid,)).fetchone()
    if not r:
        raise ErreurUtilisateur("Événement introuvable.")
    v = _evenement_valeurs(corps)
    if v:
        c.execute("UPDATE interv_evenements SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [eid])
        c.execute("UPDATE interv_problemes SET modifie_le=? WHERE id=?", (maintenant(), r["probleme_id"]))
        c.commit()
    return r_intervention(c, {}, {}, r["probleme_id"])


@route("DELETE", r"/api/interventions/evenements/(\d+)")
def r_evenement_suppr(c, corps, q, eid):
    r = c.execute("SELECT probleme_id FROM interv_evenements WHERE id=?", (int(eid),)).fetchone()
    if not r:
        raise ErreurUtilisateur("Événement introuvable.")
    c.execute("DELETE FROM interv_evenements WHERE id=?", (int(eid),))
    c.execute("UPDATE interv_problemes SET modifie_le=? WHERE id=?", (maintenant(), r["probleme_id"]))
    c.commit()
    return r_intervention(c, {}, {}, r["probleme_id"])
