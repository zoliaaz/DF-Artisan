# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Clients
# ---------------------------------------------------------------------------
def api_clients_liste(c, q):
    sql = "SELECT * FROM clients"
    args = []
    if q:
        sql += (
            " WHERE nom LIKE ? OR prenom LIKE ? OR societe LIKE ? OR ville LIKE ? OR cp LIKE ?"
            " OR email LIKE ? OR telephone LIKE ? OR code LIKE ? OR portable LIKE ?"
            " OR id IN (SELECT client_id FROM client_contacts WHERE nom LIKE ? OR adresse LIKE ? OR ville LIKE ?)"
        )
        args = ["%" + q + "%"] * 12
    sql += " ORDER BY COALESCE(NULLIF(societe,''), nom) COLLATE NOCASE, prenom COLLATE NOCASE"
    rows = [dict(r) for r in c.execute(sql, args)]
    for r in rows:
        r["nom_affiche"] = nom_client(r)
    return rows


def api_client_enregistrer(c, valeurs, client_id=None):
    v = nettoyer(valeurs, CHAMPS_CLIENT)
    # délai de paiement propre au client : vide = celui des Paramètres
    if "echeance_jours" in v:
        ej = str(v["echeance_jours"] if v["echeance_jours"] is not None else "").strip()
        v["echeance_jours"] = int(dec(ej)) if ej not in ("", "None") else None
    if "echeance_fin_mois" in v:
        v["echeance_fin_mois"] = 1 if v["echeance_fin_mois"] else 0
    if not (v.get("nom") or v.get("societe")):
        raise ErreurUtilisateur("Il faut au moins un nom ou une société.")
    # code client : date de création (comme dans Batifree), unique, donné par le logiciel et non modifiable
    v.pop("code", None)
    if not client_id:
        v["code"] = db.code_client_libre(c, maintenant())
    v["modifie_le"] = maintenant()
    if client_id:
        c.execute("UPDATE clients SET %s WHERE id=?" % ", ".join("%s=?" % k for k in v), list(v.values()) + [client_id])
    else:
        v["cree_le"] = v["modifie_le"]
        cur = c.execute("INSERT INTO clients(%s) VALUES (%s)" % (", ".join(v), ", ".join("?" * len(v))), list(v.values()))
        client_id = cur.lastrowid
    if isinstance(valeurs.get("contacts"), list):
        c.execute("DELETE FROM client_contacts WHERE client_id=?", (client_id,))
        for i, k in enumerate(valeurs["contacts"]):
            v2 = {
                f: str(k.get(f) or "").strip() if f not in ("adresse", "notes") else str(k.get(f) or "").rstrip()
                for f in CHAMPS_CONTACT
            }
            if not any(v2.values()):
                continue
            c.execute(
                "INSERT INTO client_contacts(client_id, position, %s) VALUES (?,?,%s)"
                % (", ".join(CHAMPS_CONTACT), ",".join("?" * len(CHAMPS_CONTACT))),
                [client_id, i] + [v2[f] for f in CHAMPS_CONTACT],
            )
    return client_complet(c, client_id)


def client_complet(c, client_id):
    r = ligne_client(c, client_id)
    if not r:
        raise ErreurUtilisateur("Client introuvable.")
    r["nom_affiche"] = nom_client(r)
    r["contacts"] = [
        dict(x) for x in c.execute("SELECT * FROM client_contacts WHERE client_id=? ORDER BY position, id", (client_id,))
    ]
    r["affaires_batifree"] = [
        dict(x)
        for x in c.execute("SELECT * FROM affaires_batifree WHERE client_id=? ORDER BY date_doc DESC, code DESC", (client_id,))
    ]
    return r


def api_client_supprimer(c, client_id):
    n = c.execute("SELECT COUNT(*) FROM documents WHERE client_id=?", (client_id,)).fetchone()[0]
    if n:
        raise ErreurUtilisateur("Ce client a %d document(s) : il ne peut pas être supprimé." % n)
    c.execute("DELETE FROM clients WHERE id=?", (client_id,))
    return {"ok": True}
