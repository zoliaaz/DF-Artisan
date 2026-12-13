# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Modèles de texte (conclusions)
# ---------------------------------------------------------------------------
def modele_dict(r):
    m = dict(r)
    m["echeancier"] = charger_json(m["echeancier"], None)
    return m


def api_modele_enregistrer(c, v, modele_id=None):
    nom = (v.get("nom") or "").strip()
    if not nom:
        raise ErreurUtilisateur("Donnez un nom à la conclusion.")
    inconnus = champs_inconnus(v.get("contenu"))
    if inconnus:
        raise ErreurUtilisateur("Champ inconnu dans le texte : {{%s}}" % "}}, {{".join(inconnus))
    ech = v.get("echeancier")
    valeurs = (
        v.get("type_doc") or "devis",
        nom,
        (v.get("contenu") or "").rstrip(),
        json.dumps(ech, ensure_ascii=False) if isinstance(ech, list) else None,
        None if v.get("autoliquidation") is None else (1 if v.get("autoliquidation") else 0),
    )
    if modele_id:
        c.execute(
            "UPDATE modeles_texte SET type_doc=?, nom=?, contenu=?, echeancier=?, autoliquidation=? WHERE id=?",
            valeurs + (modele_id,),
        )
    else:
        pos = c.execute("SELECT COALESCE(MAX(position), 0) + 1 FROM modeles_texte").fetchone()[0]
        modele_id = c.execute(
            "INSERT INTO modeles_texte(type_doc, nom, contenu, echeancier, autoliquidation, position) " "VALUES (?,?,?,?,?,?)",
            valeurs + (pos,),
        ).lastrowid
    return modele_dict(c.execute("SELECT * FROM modeles_texte WHERE id=?", (modele_id,)).fetchone())
