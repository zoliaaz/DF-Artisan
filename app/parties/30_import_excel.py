# ---------------------------------------------------------------------------
# Import depuis Excel (format d'échange de DF artisan : export_donnees.FEUILLES) : clients et contacts, articles,
# main-d'œuvre, textes, ouvrages et leur composition, devis, factures et avoirs avec leurs lignes. Pour reprendre
# un export de DF artisan, ou les données d'un autre logiciel recopiées dans le modèle d'import.
#
# Toujours en deux temps : l'aperçu fait l'import complet puis l'annule (mêmes nombres, mêmes erreurs que l'import
# réel) ; l'import est précédé d'une sauvegarde. Ce qui existe déjà : ajouté seulement s'il est nouveau, ou mis à jour
# (cases remplies seulement : une case vide ne vide jamais une donnée) ; un devis, une facture ou un avoir déjà là
# n'est jamais modifié. Les factures et avoirs importés gardent leur numéro, sont émis et marqués « import »
# (comme les reprises de Batifree : jamais envoyés à la plateforme agréée).
# ---------------------------------------------------------------------------
import unicodedata as _ud


def _complement(v):
    """colonne « Complément DF artisan » : JSON écrit par l'export (vide pour un autre logiciel)"""
    if not v or not str(v).strip().startswith("{"):
        return {}
    try:
        x = json.loads(str(v))
    except ValueError:
        return {}
    return x if isinstance(x, dict) else {}


def _json_ou(v):
    if isinstance(v, str) and v.strip()[:1] in "[{":
        try:
            return json.loads(v)
        except ValueError:
            return None
    return None


def _norme(t):
    """titre de colonne ou nom comparable : sans accents, minuscules, lettres et chiffres seulement"""
    t = _ud.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", t)


def _texte(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def _nombre(v, defaut=None):
    """12,50 € ; 1 234,5 ; 0.2 → nombre ; vide → défaut ; illisible → ValueError"""
    if v is None or v == "":
        return defaut
    if isinstance(v, (int, float)):
        return float(v)
    t = str(v).replace(" ", "").replace(" ", "").replace(" ", "").replace("€", "").replace("%", "").strip()
    if not t:
        return defaut
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".") if t.rfind(",") > t.rfind(".") else t.replace(",", "")
    else:
        t = t.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        raise ValueError("« %s » n'est pas un nombre" % str(v).strip()) from None


def _oui(v, defaut=False):
    t = _norme(v)
    if not t:
        return defaut
    return t in ("oui", "o", "x", "1", "vrai", "true", "yes", "y")


def _date(v):
    """jj/mm/aaaa, aaaa-mm-jj ou date Excel → aaaa-mm-jj ; vide → '' ; illisible → ValueError"""
    if v is None or v == "":
        return ""
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d")
    t = str(v).strip()
    m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", t)
    if m:
        j, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        a += 2000 if a < 100 else 0
        return "%04d-%02d-%02d" % (a, mo, j)
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        return m.group(0)
    raise ValueError("date illisible : %s" % t)


def lire_classeur_import(chemin):
    """{nom de feuille du format : [ {clé: valeur, '_ligne': n°}, … ]} ; feuilles et colonnes reconnues sans tenir
    compte des majuscules ni des accents (titre en clair ou clé)."""
    import export_donnees
    from openpyxl import load_workbook

    try:
        wb = load_workbook(chemin, read_only=True, data_only=True)
    except Exception as e:
        raise ErreurUtilisateur("Ce fichier ne s'ouvre pas comme un classeur Excel (.xlsx) : %s" % e)
    par_nom = {_norme(ws.title): ws for ws in wb.worksheets}
    out = {}
    for nom, _, cols in export_donnees.FEUILLES:
        ws = par_nom.get(_norme(nom))
        if ws is None:
            continue
        connus = {}
        for titre, cle, _ in cols:
            if "(calcule)" in titre.lower().replace("é", "e"):
                continue
            connus[_norme(titre)] = cle
            connus.setdefault(_norme(cle), cle)
        lignes, idx = [], None
        for n, row in enumerate(ws.iter_rows(values_only=True), 1):
            if idx is None:
                idx = {i: connus[_norme(v)] for i, v in enumerate(row) if _norme(v) in connus}
                continue
            if not any(v not in (None, "") for v in row):
                continue
            d = {cle: row[i] for i, cle in idx.items() if i < len(row)}
            d["_ligne"] = n
            lignes.append(d)
        out[nom] = lignes
    wb.close()
    return out


def _nom_client(cl):
    return (cl.get("societe") or ("%s %s" % (cl.get("nom") or "", cl.get("prenom") or "")).strip() or "").strip()


class _Import:
    def __init__(self, c, maj):
        self.c, self.maj = c, maj
        self.rapport = {}
        self.erreurs = []
        self.codes = {}
        self.reglements = {}
        self.forcer = set()

    def compte(self, feuille, quoi, n=1):
        self.rapport.setdefault(feuille, {"nouveaux": 0, "mis_a_jour": 0, "deja_la": 0, "erreurs": 0})
        self.rapport[feuille][quoi] += n

    def erreur(self, feuille, ligne, msg):
        self.compte(feuille, "erreurs")
        self.erreurs.append({"feuille": feuille, "ligne": ligne, "message": msg})

    def force(self, feuille, ligne, msg, comment):
        """erreur qu'on peut passer, ligne par ligne (« importer quand même ») : True si la ligne est à importer
        quand même (`comment` : ce qui est fait alors) ; sinon l'erreur est notée, avec ce choix"""
        e = {"feuille": feuille, "ligne": ligne, "message": msg, "force": comment}
        if (feuille, ligne) in self.forcer:
            self.erreurs.append(dict(e, avertissement=True, force_pris=True))
            return True
        self.compte(feuille, "erreurs")
        self.erreurs.append(e)
        return False

    # -- clients --
    def trouver_client(self, valeur, ville=""):
        v = _texte(valeur)
        if not v:
            return None
        if v in self.codes:  # (code du classeur : le client qu'il désigne ici, même si son code a changé)
            return self.codes[v]
        r = self.c.execute("SELECT id FROM clients WHERE code=?", (v,)).fetchone()
        if r:
            return r["id"]
        cands = [dict(x) for x in self.c.execute("SELECT id, nom, prenom, societe, ville FROM clients")]
        nv = _norme(v)
        bons = [x for x in cands if _norme(_nom_client(x)) == nv or _norme("%s %s" % (x["prenom"] or "", x["nom"] or "")) == nv]
        if ville:
            avec = [x for x in bons if _norme(x["ville"]) == _norme(ville)]
            bons = avec or bons
        return bons[0]["id"] if bons else None

    def clients(self, lignes):
        F = "Clients"
        for l in lignes:
            v = {k: _texte(l.get(k)) for k in CHAMPS_CLIENT if k in l and k != "code"}
            if not (v.get("nom") or v.get("societe")):
                nom = _texte(l.get("code")) or v.get("prenom") or v.get("email") or "Client sans nom (ligne %d)" % l["_ligne"]
                if not self.force(F, l["_ligne"], "ni nom ni société", "importé avec le nom « %s »" % nom):
                    continue
                v["nom"] = nom
            try:
                if "echeance_jours" in v:
                    n = _nombre(v["echeance_jours"])
                    v["echeance_jours"] = int(n) if n is not None else ""
                if "echeance_fin_mois" in l:
                    v["echeance_fin_mois"] = _oui(l.get("echeance_fin_mois"))
            except ValueError:
                self.erreur(F, l["_ligne"], "délai de paiement illisible")
                continue
            t = _norme(v.get("type"))
            v["type"] = "professionnel" if t.startswith("pro") or (not t and v.get("societe")) else "particulier"
            cid = None
            if _texte(l.get("code")):
                r = self.c.execute("SELECT id FROM clients WHERE code=?", (_texte(l.get("code")),)).fetchone()
                cid = r["id"] if r else None
            if not cid:
                cid = self.trouver_client(
                    v.get("societe") or ("%s %s" % (v.get("nom", ""), v.get("prenom", ""))).strip(), v.get("ville", "")
                )
                ville_ici = self.c.execute("SELECT ville FROM clients WHERE id=?", (cid,)).fetchone()["ville"] if cid else ""
                if cid and v.get("ville") and ville_ici and _norme(ville_ici) != _norme(v.get("ville")):
                    cid = None  # (même nom, autre ville : un autre client)
            prospect = _oui(l.get("prospect")) if "prospect" in l else None
            if cid:
                if not self.maj:
                    self.compte(F, "deja_la")
                    continue
                remplis = {k: x for k, x in v.items() if x not in ("", None) or k == "echeance_fin_mois"}
                api_client_enregistrer(self.c, remplis, cid)
                self.compte(F, "mis_a_jour")
            else:
                cid = api_client_enregistrer(self.c, {k: x for k, x in v.items() if x not in ("", None)} | {"origine": "import"})[
                    "id"
                ]
                self.c.execute("UPDATE clients SET origine='import' WHERE id=?", (cid,))
                code = _texte(l.get("code"))
                if code and not self.c.execute("SELECT 1 FROM clients WHERE code=? AND id<>?", (code, cid)).fetchone():
                    self.c.execute("UPDATE clients SET code=? WHERE id=?", (code, cid))  # (le code du classeur est gardé)
                self.compte(F, "nouveaux")
            if _texte(l.get("code")):
                self.codes[_texte(l.get("code"))] = cid
            if prospect is not None:
                self.c.execute("UPDATE clients SET prospect=? WHERE id=?", (1 if prospect else 0, cid))

    def contacts(self, lignes):
        F = "Contacts des clients"
        for l in lignes:
            cid = self.trouver_client(l.get("client"))
            if not cid:
                self.erreur(F, l["_ligne"], "client introuvable : %s" % _texte(l.get("client")))
                continue
            v = {f: _texte(l.get(f)) for f in CHAMPS_CONTACT}
            if not any(v.values()):
                continue
            ex = self.c.execute("SELECT id FROM client_contacts WHERE client_id=? AND nom=?", (cid, v["nom"])).fetchone()
            if ex:
                if not self.maj:
                    self.compte(F, "deja_la")
                    continue
                remplis = {k: x for k, x in v.items() if x}
                if remplis:
                    self.c.execute(
                        "UPDATE client_contacts SET %s WHERE id=?" % ", ".join("%s=?" % k for k in remplis),
                        list(remplis.values()) + [ex["id"]],
                    )
                self.compte(F, "mis_a_jour")
                continue
            pos = self.c.execute(
                "SELECT COALESCE(MAX(position), -1) + 1 FROM client_contacts WHERE client_id=?", (cid,)
            ).fetchone()[0]
            self.c.execute(
                "INSERT INTO client_contacts(client_id, position, %s) VALUES (?,?,%s)"
                % (", ".join(CHAMPS_CONTACT), ",".join("?" * len(CHAMPS_CONTACT))),
                [cid, pos] + [v[f] for f in CHAMPS_CONTACT],
            )
            self.compte(F, "nouveaux")

    # -- catalogue --
    def articles(self, lignes):
        F = "Articles"
        for l in lignes:
            ref = _texte(l.get("ref"))
            if not ref:
                ref = "IMP-%d" % l["_ligne"]
                if not self.force(F, l["_ligne"], "référence vide", "importé avec la référence %s" % ref):
                    continue
            v, illisibles = {}, []
            for k in CHAMPS_ARTICLE:
                if k not in l or k == "ref":
                    continue
                if k in ("prix_tarif", "remise", "prix_achat", "frais_generaux", "coef_marge", "prix_vente", "tva"):
                    try:
                        n = _nombre(l.get(k))
                    except ValueError as e:
                        illisibles.append(str(e))
                        continue
                    if n is not None:
                        v[k] = n
                elif k == "actif":
                    if _texte(l.get(k)):
                        v[k] = 1 if _oui(l.get(k), True) else 0
                else:
                    t = _texte(l.get(k))
                    if t:
                        v[k] = t
            if illisibles and not self.force(
                F, l["_ligne"], "nombre illisible (%s)" % ", ".join(illisibles), "importé sans ce nombre (à compléter)"
            ):
                continue
            ex = self.c.execute("SELECT id FROM articles WHERE ref=?", (ref,)).fetchone()
            if ex:
                if not self.maj:
                    self.compte(F, "deja_la")
                    continue
                if v:
                    api_article_enregistrer(self.c, v, ex["id"])
                self.compte(F, "mis_a_jour")
            else:
                if not v.get("designation"):
                    if not self.force(F, l["_ligne"], "désignation vide (%s)" % ref, "importé avec la désignation « %s »" % ref):
                        continue
                    v["designation"] = ref
                v.setdefault("unite", "u")
                v.setdefault("tva", 20)
                if v.get("prix_achat") is None and v.get("prix_tarif") is not None:
                    v["prix_achat"] = round(v["prix_tarif"] * (1 - (v.get("remise") or 0) / 100), 4)
                aid = api_article_enregistrer(self.c, dict(v, ref=ref))["id"]
                self.c.execute("UPDATE articles SET origine='import' WHERE id=?", (aid,))
                self.compte(F, "nouveaux")

    def main_oeuvre(self, lignes, params):
        F = "Main d'oeuvre"
        cat = dict(params.get("catalogue") or {})
        liste = [dict(t) for t in (cat.get("main_oeuvre") or [])]
        for l in lignes:
            code = _texte(l.get("code"))
            if not code:
                self.erreur(F, l["_ligne"], "code vide")
                continue
            try:
                taux = _nombre(l.get("taux"))
            except ValueError:
                self.erreur(F, l["_ligne"], "taux illisible")
                continue
            ex = next((t for t in liste if _norme(t.get("code")) == _norme(code)), None)
            if ex:
                if not self.maj:
                    self.compte(F, "deja_la")
                    continue
                if _texte(l.get("libelle")):
                    ex["libelle"] = _texte(l.get("libelle"))
                if taux is not None:
                    ex["taux"] = taux
                if _texte(l.get("archive")):
                    ex["archive"] = _oui(l.get("archive"))
                self.compte(F, "mis_a_jour")
            else:
                liste.append(
                    {
                        "code": code,
                        "libelle": _texte(l.get("libelle")) or code,
                        "taux": taux or 0,
                        "archive": _oui(l.get("archive")),
                    }
                )
                self.compte(F, "nouveaux")
        if lignes:
            db.ecrire_parametres(self.c, {"catalogue": {"main_oeuvre": liste}})

    def textes(self, lignes):
        F = "Textes"
        for l in lignes:
            titre = _texte(l.get("titre"))
            if not titre:
                titre = _texte(str(l.get("texte") or "").strip().split("\n")[0])[:50] or "Texte (ligne %d)" % l["_ligne"]
                if not self.force(F, l["_ligne"], "titre vide", "importé avec le titre « %s »" % titre):
                    continue
            ex = self.c.execute("SELECT id FROM textes_catalogue WHERE titre=?", (titre,)).fetchone()
            texte, famille = str(l.get("texte") or ""), _texte(l.get("famille"))
            if ex:
                if not self.maj:
                    self.compte(F, "deja_la")
                    continue
                if texte:
                    self.c.execute(
                        "UPDATE textes_catalogue SET texte=?, modifie_le=? WHERE id=?", (texte, maintenant(), ex["id"])
                    )
                if famille:
                    self.c.execute("UPDATE textes_catalogue SET famille=? WHERE id=?", (famille, ex["id"]))
                self.compte(F, "mis_a_jour")
            else:
                self.c.execute(
                    "INSERT INTO textes_catalogue(titre, texte, famille, modifie_le) VALUES(?,?,?,?)",
                    (titre, texte, famille, maintenant()),
                )
                self.compte(F, "nouveaux")

    def ouvrages(self, lignes, composition):
        F, FC = "Ouvrages", "Composition des ouvrages"
        nouveaux = set()
        for l in lignes:
            ref = _texte(l.get("ref"))
            if not ref:
                self.erreur(F, l["_ligne"], "référence vide")
                continue
            v, illisibles = {}, []
            for k in ("designation", "description", "unite", "famille", "mot_cle"):
                t = str(l.get(k) or "").strip() if k == "description" else _texte(l.get(k))
                if t:
                    v[k] = t
            for k in ("tva", "prix_force"):
                try:
                    if k in l and _nombre(l.get(k)) is not None:
                        v[k] = _nombre(l.get(k))
                except ValueError as e:
                    illisibles.append(str(e))
            if _texte(l.get("actif")):
                v["actif"] = 1 if _oui(l.get("actif"), True) else 0
            if illisibles and not self.force(
                F, l["_ligne"], "nombre illisible (%s)" % ", ".join(illisibles), "importé sans ce nombre (à compléter)"
            ):
                continue
            comp = _complement(l.get("complement"))
            ex = self.c.execute("SELECT id FROM ouvrages WHERE ref=?", (ref,)).fetchone()
            if ex:
                if not self.maj:
                    self.compte(F, "deja_la")
                    continue
                if v:
                    api_ouvrage_enregistrer(self.c, v, ex["id"])
                self.complement_ouvrage(ex["id"], comp)
                nouveaux.add(ref)  # (sa composition, si la feuille en donne une, remplace l'ancienne)
                self.compte(F, "mis_a_jour")
            else:
                if not v.get("designation"):
                    if not self.force(F, l["_ligne"], "désignation vide (%s)" % ref, "importé avec la désignation « %s »" % ref):
                        continue
                    v["designation"] = ref
                v.setdefault("unite", "u")
                v.setdefault("tva", 20)
                oid = api_ouvrage_enregistrer(self.c, dict(v, ref=ref))
                self.c.execute("UPDATE ouvrages SET origine='import' WHERE id=?", (oid,))
                self.complement_ouvrage(oid, comp)
                nouveaux.add(ref)
                self.compte(F, "nouveaux")
        # composition : seulement pour les ouvrages ajoutés ou mis à jour par ce classeur
        par_ouvrage = {}
        for l in composition:
            par_ouvrage.setdefault(_texte(l.get("ouvrage")), []).append(l)
        for ref, els in par_ouvrage.items():
            if ref not in nouveaux:
                if not self.c.execute("SELECT 1 FROM ouvrages WHERE ref=?", (ref,)).fetchone():
                    for l in els:
                        self.erreur(FC, l["_ligne"], "ouvrage introuvable : %s" % ref)
                continue
            oid = self.c.execute("SELECT id FROM ouvrages WHERE ref=?", (ref,)).fetchone()["id"]
            elements = []
            for l in els:
                t = _norme(l.get("type"))
                t = {
                    "article": "article",
                    "fourniture": "article",
                    "mainoeuvre": "main_oeuvre",
                    "maindoeuvre": "main_oeuvre",
                    "mainduvre": "main_oeuvre",  # (« main d'œuvre » : le œ ne se décompose pas)
                    "libre": "libre",
                    "mo": "main_oeuvre",
                    "ouvrage": "ouvrage",
                    "sousouvrage": "ouvrage",
                }.get(t)
                if not t:
                    self.erreur(FC, l["_ligne"], "type inconnu : %s (gardé en élément libre)" % _texte(l.get("type")))
                    t = "libre"
                try:
                    e = {
                        "type": t,
                        "designation": _texte(l.get("designation")),
                        "quantite": _nombre(l.get("quantite"), 1),
                        "prix_unitaire": _nombre(l.get("prix_unitaire"), 0),
                    }
                except ValueError as er:
                    self.erreur(FC, l["_ligne"], "nombre illisible (%s)" % er)
                    continue
                if t == "article":
                    a = self.c.execute("SELECT id, designation FROM articles WHERE ref=?", (_texte(l.get("article")),)).fetchone()
                    if not a:
                        self.erreur(
                            FC, l["_ligne"], "article introuvable : %s (gardé en élément libre)" % _texte(l.get("article"))
                        )
                        e["type"] = "libre"
                        e["designation"] = e["designation"] or _texte(l.get("article"))
                    else:
                        e["article_id"] = a["id"]
                elif t == "main_oeuvre":
                    e["code_mo"] = _texte(l.get("code_mo")) or "MO"
                elif t == "ouvrage":
                    s = self.c.execute("SELECT id FROM ouvrages WHERE ref=?", (_texte(l.get("sous_ouvrage")),)).fetchone()
                    if not s:
                        self.erreur(FC, l["_ligne"], "sous-ouvrage introuvable : %s" % _texte(l.get("sous_ouvrage")))
                        continue
                    e["sous_ouvrage_id"] = s["id"]
                elements.append(e)
            api_ouvrage_enregistrer(self.c, {"elements": elements}, oid)
            self.compte(FC, "nouveaux", len(elements))

    def reglements_a_lire(self, lignes):
        """feuille Règlements : par numéro de facture (seules les factures créées par ce classeur les reçoivent)"""
        F = "Règlements"
        self.reglements = {}
        modes = {"virement": "virement", "cheque": "cheque", "especes": "especes", "carte": "carte", "cb": "carte"}
        for l in lignes:
            num = _texte(l.get("facture"))
            try:
                m = _nombre(l.get("montant"))
                dt = _date(l.get("date_reglement"))
            except ValueError as e:
                self.erreur(F, l["_ligne"], str(e))
                continue
            if not num or m is None:
                self.erreur(F, l["_ligne"], "facture ou montant vide")
                continue
            self.reglements.setdefault(num, []).append(
                {
                    "date": dt,
                    "montant": round(m, 2),
                    "mode": modes.get(_norme(l.get("mode")), _texte(l.get("mode")) or "autre"),
                    "numero": _texte(l.get("numero")),
                    "notes": str(l.get("notes") or "").strip(),
                }
            )

    def poser_deductions(self, did, postes, crees):
        """acomptes et situations déduits : retrouvés par leur numéro"""
        out = []
        for po in postes if isinstance(postes, list) else []:
            if not isinstance(po, dict):
                continue
            po = dict(po)
            for k, typ in (("acompte_numero", "facture"), ("situation_numero", "facture")):
                if po.get(k):
                    i = (
                        crees.get((typ, po[k]))
                        or (
                            self.c.execute("SELECT id FROM documents WHERE type=? AND numero=?", (typ, po[k])).fetchone()
                            or {"id": None}
                        )["id"]
                    )
                    if i:
                        po[k.replace("_numero", "_id")] = i
            out.append(
                {k: v for k, v in po.items() if not k.endswith("_numero")}
                if all(po.get(k.replace("_numero", "_id")) for k in ("acompte_numero", "situation_numero") if po.get(k))
                else po
            )
        self.c.execute("UPDATE documents SET postes=? WHERE id=?", (json.dumps(out, ensure_ascii=False), did))

    def complement_ouvrage(self, oid, comp):
        if "coefs" in comp:
            self.c.execute("UPDATE ouvrages SET coefs=? WHERE id=?", (json.dumps(comp["coefs"], ensure_ascii=False), oid))
        if comp.get("date_tarif"):
            self.c.execute("UPDATE ouvrages SET date_tarif=? WHERE id=?", (comp["date_tarif"], oid))

    def composition(self, x):
        """composition d'un ouvrage de document (export de DF artisan) : articles retrouvés par leur référence"""
        if not isinstance(x, list):
            return []
        out = []
        for e in x:
            if not isinstance(e, dict):
                continue
            e = dict(e)
            if e.get("article_id") or e.get("ref"):
                a = (
                    self.c.execute("SELECT id FROM articles WHERE ref=?", (e["ref"],)).fetchone()
                    if e.get("ref") and e.get("type") != "main_oeuvre"
                    else None
                )
                if a:
                    e["article_id"] = a["id"]
                else:
                    e.pop("article_id", None)
            if e.get("ouvrage_id"):
                o = self.c.execute("SELECT id FROM ouvrages WHERE ref=?", (e.get("ref") or "",)).fetchone()
                if o:
                    e["ouvrage_id"] = o["id"]
                else:
                    e.pop("ouvrage_id", None)
            if isinstance(e.get("composition"), list):
                e["composition"] = self.composition(e["composition"])
            out.append(e)
        return out

    # -- devis, factures, avoirs --
    def documents(self, docs, lignes, params):
        F, FL = "Devis et factures", "Lignes des documents"
        par_doc = {}
        for l in lignes:
            par_doc.setdefault(_texte(l.get("document")), []).append(l)
        statuts = {
            "brouillon": "brouillon",
            "envoye": "envoye",
            "accepte": "accepte",
            "signe": "accepte",
            "refuse": "refuse",
            "annule": "annule",
            "perdu": "refuse",
        }
        types = {"devis": "devis", "facture": "facture", "avoir": "avoir"}
        crees = {}
        # (devis d'abord : les factures peuvent renvoyer à leur devis d'origine)
        deductions = []  # (document, déductions) : les acomptes et situations déduits sont retrouvés une fois tout créé
        ordre = {"devis": 0, "facture": 1, "avoir": 2}
        for d in sorted(docs, key=lambda x: ordre.get(_norme(x.get("type")), 3)):
            typ = types.get(_norme(d.get("type")))
            num = _texte(d.get("numero"))
            if not typ:
                self.erreur(F, d["_ligne"], "type inconnu : %s (devis, facture ou avoir)" % _texte(d.get("type")))
                continue
            if not num:
                self.erreur(F, d["_ligne"], "numéro vide")
                continue
            brouillon = _norme(num).startswith("brouillon")
            if not brouillon and self.c.execute("SELECT 1 FROM documents WHERE type=? AND numero=?", (typ, num)).fetchone():
                self.compte(F, "deja_la")
                continue
            try:
                date_doc = _date(d.get("date_doc")) or maintenant()[:10]
                echeance = _date(d.get("date_echeance"))
                regle = _nombre(d.get("regle"), 0) or 0
            except ValueError as e:
                self.erreur(F, d["_ligne"], str(e))
                continue
            cid = self.trouver_client(d.get("client"))
            # brouillon (sans numéro) : déjà là si un brouillon du même client, même date et même objet existe
            if (
                brouillon
                and cid
                and self.c.execute(
                    "SELECT 1 FROM documents WHERE type=? AND client_id=? AND emise_le IS NULL AND date_doc=? AND COALESCE(objet,'')=?",
                    (typ, cid, date_doc, _texte(d.get("objet"))),
                ).fetchone()
            ):
                self.compte(F, "deja_la")
                continue
            if not cid and _texte(d.get("client")):
                nom = _texte(d.get("client"))
                cid = api_client_enregistrer(self.c, {"nom": nom, "type": "particulier"})["id"]
                self.c.execute("UPDATE clients SET origine='import' WHERE id=?", (cid,))
                self.compte("Clients", "nouveaux")
            if not cid:
                self.erreur(F, d["_ligne"], "client vide (%s)" % num)
                continue
            # lignes
            ls, ok = [], True
            for l in par_doc.get(num, []):
                t = {
                    "lot": "lot",
                    "titre": "lot",
                    "ouvrage": "tache",
                    "tache": "tache",
                    "article": "ligne",
                    "fourniture": "ligne",
                    "ligne": "ligne",
                    "texte": "texte",
                    "commentaire": "texte",
                }.get(_norme(l.get("type")), "ligne")
                try:
                    q = _nombre(l.get("quantite"), 1 if t in ("tache", "ligne", "lot") else 0)
                    pu = _nombre(l.get("prix_unitaire"), 0)
                    tva = _nombre(l.get("tva"))
                    pa = _nombre(l.get("prix_achat"))
                    niv = int(_nombre(l.get("niveau"), 0) or 0)
                    av = _nombre(l.get("avancement"))
                    avp = _nombre(l.get("avancement_prec"))
                except ValueError as e:
                    self.erreur(FL, l["_ligne"], "nombre illisible (%s)" % e)
                    ok = False
                    continue
                x = {
                    "type": t,
                    "designation": str(l.get("designation") or "").strip(),
                    "ref": _texte(l.get("ref")),
                    "unite": _texte(l.get("unite")),
                    "quantite": q,
                    "prix_unitaire": pu,
                    "option": _oui(l.get("option")),
                    "niveau": max(0, min(niv, 2)),
                }
                if av is not None:
                    x["avancement"] = av
                if avp is not None:
                    x["avancement_prec"] = avp
                if tva is not None:
                    x["tva"] = tva
                if pa is not None:
                    x["prix_achat"] = pa
                if t == "tache":
                    # (le prix reste celui du document repris, sauf « Prix imposé : non » de l'export de DF artisan)
                    x["prix_impose"] = 1 if _oui(l.get("prix_impose"), True) else 0
                    o = self.c.execute("SELECT id FROM ouvrages WHERE ref=?", (x["ref"],)).fetchone() if x["ref"] else None
                    x["composition"] = self.composition(_json_ou(l.get("composition")))
                    if o:
                        x["ouvrage_id"] = o["id"]
                elif t == "ligne" and x["ref"]:
                    a = self.c.execute("SELECT id FROM articles WHERE ref=?", (x["ref"],)).fetchone()
                    if a:
                        x["article_id"] = a["id"]
                ls.append(x)
            if not ok:
                self.erreur(F, d["_ligne"], "%s non importé : une de ses lignes est illisible" % num)
                continue
            comp = _complement(d.get("complement"))
            try:
                acompte_pct = _nombre(d.get("acompte_pct"), 0) or 0
                validite = int(_nombre(d.get("validite_jours"), 30 if typ == "devis" else 0) or 0)
            except ValueError as e:
                self.erreur(F, d["_ligne"], str(e))
                continue
            v = {
                "type": typ,
                "numero": None if brouillon else num,
                "date_doc": date_doc,
                "client_id": cid,
                "objet": _texte(d.get("objet")),
                "ref_libre": _texte(d.get("ref_libre")),
                "interlocuteur": _texte(d.get("interlocuteur")),
                "chantier_adresse": str(d.get("chantier_adresse") or "").strip(),
                "statut": (
                    statuts.get(_norme(d.get("statut")), "brouillon")
                    if typ == "devis"
                    else ("brouillon" if brouillon else "emise")
                ),
                "autoliquidation": 1 if _oui(d.get("autoliquidation")) else 0,
                "genre": (
                    {"acompte": "acompte", "situation": "situation"}.get(_norme(d.get("genre")), "") if typ == "facture" else ""
                ),
                "date_echeance": echeance,
                "validite_jours": validite,
                "acompte_pct": acompte_pct,
                "mention_gratuit": 0,
                "echeancier": "[]",
                "postes": "[]",
                "origine": "import",
                "cree_le": date_doc + " 00:00:00",
                "modifie_le": maintenant(),
            }
            for k in ("debut_travaux", "duree_intervention", "note_entete", "texte_conditions", "texte_libre"):
                t = str(d.get(k) or "").strip()
                if t:
                    v[k] = t
            if d.get("date_travaux"):
                try:
                    v["date_travaux"] = _date(d.get("date_travaux")) or ""
                except ValueError:
                    v["date_travaux"] = _texte(d.get("date_travaux"))
            # (export de DF artisan : le reste, à l'identique)
            for k in (
                "mention_gratuit",
                "mention_tva_reduite",
                "tva_reduite_auto",
                "tva_defaut",
                "temps_passe",
                "temps_devis",
                "trajets",
                "trajet_duree",
                "nature_operation",
                "tampon_paye",
                "cree_le",
            ):
                if k in comp:
                    v[k] = comp[k]
            for k in ("echeancier", "champs_libres", "client_fige"):
                if k in comp:
                    v[k] = json.dumps(comp[k], ensure_ascii=False)
            if typ == "devis" and comp.get("statut") in STATUTS_DOC:
                v["statut"] = comp["statut"]
            if typ != "devis":
                # (facture : son devis ; avoir : sa facture)
                torig = "devis" if typ == "facture" else "facture"
                no = _texte(d.get("devis_origine"))
                dv = crees.get((torig, no)) or (
                    (
                        self.c.execute("SELECT id FROM documents WHERE type=? AND numero=?", (torig, no)).fetchone()
                        or {"id": None}
                    )["id"]
                    if no
                    else None
                )
                v["origine_id"] = dv
                if not brouillon:
                    v["emise_le"] = comp.get("emise_le") or date_doc + " 00:00:00"
                    v["rendu_fige"] = json.dumps(
                        comp.get("rendu_fige") or {k: params.get(k) for k in ("entreprise", "devis", "facture")},
                        ensure_ascii=False,
                    )
            if brouillon:
                v["numero"] = "~import%d" % (len(crees) + 1)
            cur = self.c.execute(
                "INSERT INTO documents(%s) VALUES (%s)" % (", ".join(v), ", ".join("?" * len(v))), list(v.values())
            )
            did = cur.lastrowid
            if brouillon:
                self.c.execute("UPDATE documents SET numero=? WHERE id=?", ("~%d" % did, did))
            enregistrer_lignes(self.c, did, ls)
            if comp.get("postes"):
                deductions.append((did, comp["postes"]))
                self.poser_deductions(did, comp["postes"], crees)
            tot = document_complet(self.c, did)["totaux"]
            self.c.execute("UPDATE documents SET total_ht=?, total_ttc=? WHERE id=?", (tot["total_ht"], tot["total_ttc"], did))
            if v["statut"] in ("accepte", "emise"):
                db.verrouiller_document(self.c, did)
            if typ == "facture" and not brouillon and num in self.reglements:
                for rg in self.reglements[num]:
                    self.c.execute(
                        "INSERT INTO reglements(document_id, date_reglement, montant, mode, numero, notes, cree_le) VALUES (?,?,?,?,?,?,?)",
                        (did, rg["date"] or date_doc, rg["montant"], rg["mode"], rg["numero"], rg["notes"], maintenant()),
                    )
                self.compte("Règlements", "nouveaux", len(self.reglements[num]))
            elif typ == "facture" and regle and not brouillon:
                self.c.execute(
                    "INSERT INTO reglements(document_id, date_reglement, montant, mode, notes, cree_le) VALUES (?,?,?,?,?,?)",
                    (did, date_doc, round(regle, 2), "autre", "Repris à l'import", maintenant()),
                )
            # totaux du classeur (s'il les donne) : vérifiés
            for k, lib in (("total_ht", "HT"), ("total_ttc", "TTC")):
                try:
                    attendu = _nombre(d.get(k))
                except ValueError:
                    attendu = None
                if attendu is not None and abs(attendu - tot[k]) > 0.011:
                    self.erreurs.append(
                        {
                            "feuille": F,
                            "ligne": d["_ligne"],
                            "message": "%s importé, mais total %s différent : %.2f dans le classeur, %.2f recalculé"
                            % (num, lib, attendu, tot[k]),
                            "avertissement": True,
                        }
                    )
            crees[(typ, num)] = did
            self.compte(F, "nouveaux")
            self.compte(FL, "nouveaux", len(ls))
        # (déductions qui renvoient à une facture créée plus loin dans le classeur)
        for did, postes in deductions:
            self.poser_deductions(did, postes, crees)
        # numérotation : le prochain devis (facture) fait ici suit le dernier numéro repris, s'il a le même préfixe
        for tcpt, types_sql in (("devis", "type='devis'"), ("facture", "type IN ('facture', 'avoir')")):
            cpt = self.c.execute("SELECT prefixe, prochain FROM compteurs WHERE type=?", (tcpt,)).fetchone()
            if not cpt:
                continue
            nums = [
                int(m.group(1))
                for (n,) in self.c.execute("SELECT numero FROM documents WHERE %s" % types_sql)
                for m in [re.match(r"^%s(\d+)$" % re.escape(cpt["prefixe"] or ""), n or "")]
                if m
            ]
            if nums and max(nums) + 1 > cpt["prochain"]:
                self.c.execute("UPDATE compteurs SET prochain=? WHERE type=?", (max(nums) + 1, tcpt))
                self.rapport.setdefault("_prochains", {})[tcpt] = (cpt["prefixe"] or "") + str(max(nums) + 1)


def importer_excel(c, chemin, maj=False, essai=True, forcer=()):
    """Import du classeur ; essai : tout est fait puis annulé (aperçu exact). Renvoie le rapport."""
    feuilles = lire_classeur_import(chemin)
    if not any(feuilles.values()):
        raise ErreurUtilisateur(
            "Aucune donnée reconnue dans ce classeur : il faut les feuilles du modèle d'import (Clients, Articles, "
            "Ouvrages, Devis et factures…) avec leurs titres de colonnes en première ligne."
        )
    params = params_courants(c)
    imp = _Import(c, maj)
    imp.forcer = {(str(f), int(n)) for f, n in (forcer or []) if str(n).isdigit()}  # (lignes à importer quand même)
    c.execute("SAVEPOINT import_excel")
    try:
        imp.clients(feuilles.get("Clients", []))
        imp.contacts(feuilles.get("Contacts des clients", []))
        imp.articles(feuilles.get("Articles", []))
        imp.main_oeuvre(feuilles.get("Main d'oeuvre", []), params)
        imp.textes(feuilles.get("Textes", []))
        imp.ouvrages(feuilles.get("Ouvrages", []), feuilles.get("Composition des ouvrages", []))
        imp.reglements_a_lire(feuilles.get("Règlements", []))
        imp.documents(feuilles.get("Devis et factures", []), feuilles.get("Lignes des documents", []), params)
    except Exception:
        c.execute("ROLLBACK TO import_excel")
        c.execute("RELEASE import_excel")
        raise
    if essai:
        c.execute("ROLLBACK TO import_excel")
        c.execute("RELEASE import_excel")
    else:
        c.execute("RELEASE import_excel")
        c.commit()
    prochains = imp.rapport.pop("_prochains", {})
    return {
        "chemin": chemin,
        "feuilles": {k: len(v) for k, v in feuilles.items()},
        "rapport": imp.rapport,
        "erreurs": imp.erreurs[:300],
        "nb_erreurs": len(imp.erreurs),
        "prochains": prochains,
        "essai": essai,
    }


@route("POST", r"/api/import/excel/modele")
def r_import_excel_modele(c, corps, q):
    """Enregistre le modèle d'import vide (classeur au format d'échange, avec ses explications)."""
    import export_donnees

    chemin = str(corps.get("chemin") or "").strip()
    if not chemin:
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        chemin = fenetre_choix(
            {
                "titre": "Enregistrer le modèle d'import",
                "types": [["Classeur Excel", "*.xlsx"]],
                "initial": os.path.join(
                    docs if os.path.isdir(docs) else os.path.expanduser("~"), "DF artisan - modèle d'import.xlsx"
                ),
                "enregistrer": True,
                "ext": ".xlsx",
            }
        )
        if not chemin:
            return {"annule": True}
    if not chemin.lower().endswith(".xlsx"):
        chemin += ".xlsx"
    try:
        export_donnees.modele_vide(chemin)
    except PermissionError:
        raise ErreurUtilisateur("Impossible d'écrire %s (fichier ouvert dans Excel ?)." % chemin)
    return {"chemin": chemin}


@route("POST", r"/api/import/excel/analyse")
def r_import_excel_analyse(c, corps, q):
    """Aperçu : l'import fait puis annulé (rien n'est écrit) ; ouvre le choix du fichier s'il n'est pas donné."""
    chemin = str(corps.get("chemin") or "").strip()
    if not chemin:
        chemin = fenetre_choix({"titre": "Classeur Excel à importer", "types": [["Classeur Excel", "*.xlsx"]]})
        if not chemin:
            return {"annule": True}
    if not os.path.isfile(chemin):
        raise ErreurUtilisateur("Fichier introuvable : %s" % chemin)
    r = importer_excel(c, chemin, maj=bool(corps.get("maj")), essai=True, forcer=corps.get("forcer") or [])
    r["chemin"] = chemin
    return r


@route("POST", r"/api/import/excel")
def r_import_excel(c, corps, q):
    """Import réel du classeur (une sauvegarde est faite juste avant)."""
    chemin = str(corps.get("chemin") or "").strip()
    if not os.path.isfile(chemin):
        raise ErreurUtilisateur("Fichier introuvable : %s" % chemin)
    c.commit()
    db.sauvegarder("avant_import_excel")
    return importer_excel(c, chemin, maj=bool(corps.get("maj")), essai=False, forcer=corps.get("forcer") or [])
