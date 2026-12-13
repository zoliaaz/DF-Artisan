# -*- coding: utf-8 -*-
"""
Import (et mise à jour) du catalogue depuis Batifree (Catalogue.mdb, table Produits).

On peut le relancer autant de fois qu'on veut : les articles déjà importés sont mis à
jour (prix, désignation, EAN), les nouveaux sont ajoutés, rien n'est supprimé. Tant que
vous continuez à faire vos devis dans Batifree et à y mettre les prix à jour avec
l'extension, un clic sur « Mettre à jour depuis Batifree » suffit pour récupérer ici les
derniers prix.

Les préfixes posés par l'extension sont compris :
  (S) (R) (M) (Bricomarché)  -> fournisseur, retiré de la désignation
  (ARTICLE A SUPPRIMER)      -> article archivé (caché, mais pas effacé)
L'EAN et le fournisseur enregistrés par l'extension (extension_choices.json) sont repris.

Les tâches (tables Taches, Liens et Famille du même fichier) deviennent des ouvrages :
  - leur composition (fournitures, main d'œuvre, sous-traitance, matériel, sous-tâches),
  - leurs coefficients de frais généraux et de bénéfice par catégorie (même calcul que Batifree),
  - leur famille (arborescence « Électricité > Tableaux »), leur unité, leur prix imposé.
Les produits de main d'œuvre (type 20) donnent les taux horaires manquants.

Batifree n'est JAMAIS modifié : la base est ouverte en lecture seule.
"""

import json
import os
import re

from db import maintenant
from calcul import dec

RE_SUPPRIMER = re.compile(r"^\s*\(\s*ARTICLE A SUPPRIMER\s*\)\s*", re.I)
RE_PREFIXE = re.compile(r"^\s*\(\s*(S|R|M|B|Bricomarch[eé])\s*\)\s*", re.I)
FOURNISSEURS_PREFIXE = {"s": "Sonepar", "r": "Rexel", "m": "Matériel-Elec.", "b": "Bricomarché"}
FOURNISSEURS_EXTENSION = {
    "sonepar": "Sonepar",
    "rexel": "Rexel",
    "materielelectrique": "Matériel-Elec.",
    "bricomarche": "Bricomarché",
}

# colonne Batifree -> champ du nouveau catalogue (comparaison sans tenir compte des majuscules)
CORRESPONDANCES = {
    "codeproduit": "ref",
    "descriptionproduit": "designation",
    "barcode": "ean",
    "prixtarif": "prix_tarif",
    "remise": "remise",
    "prixunitaire": "prix_achat",
    "fraisgeneraux": "frais_generaux",
    "benefice": "coef_marge",
    "prixvente": "prix_vente",
    "unite": "unite",
    "unité": "unite",
    "uniteproduit": "unite",
    "unitevente": "unite",
    "codeunite": "unite",
    # la colonne TVA de Batifree est un code (0, 1...) et non un taux : elle n'est pas reprise
    "famille": "famille",
    "famillelib": "famille",
    "typeproduit": "type",
    "motcle": "mot_cle",
    "mot_cle": "mot_cle",
    "motscles": "mot_cle",
}
TAUX_TVA_VALIDES = (0.0, 2.1, 5.5, 10.0, 20.0)
# TypeProduit de Batifree
TYPE_MATERIAU, TYPE_MO, TYPE_SOUS_TRAITANCE, TYPE_MATERIEL, TYPE_TACHE, TYPE_ENSEMBLE, TYPE_TEXTE = 10, 20, 30, 40, 50, 60, 70
CATEGORIE_TYPE = {TYPE_MATERIAU: "fourniture", TYPE_SOUS_TRAITANCE: "sous_traitance", TYPE_MATERIEL: "materiel"}


def nettoyer_designation(texte):
    """Retire les marques de l'extension. Renvoie (designation, fournisseur, a_supprimer)."""
    t = texte or ""
    a_supprimer = bool(RE_SUPPRIMER.match(t))
    t = RE_SUPPRIMER.sub("", t)
    fournisseur = ""
    m = RE_PREFIXE.match(t)
    if m:
        cle = m.group(1).lower()[0]
        fournisseur = FOURNISSEURS_PREFIXE.get(cle, "")
        t = RE_PREFIXE.sub("", t)
    return t.strip(), fournisseur, a_supprimer


def lire_choix_extension(chemin):
    if not chemin or not os.path.exists(chemin):
        return {}
    try:
        with open(chemin, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def lire_mdb(chemin_mdb, table="Produits"):
    """Lit toute la table Produits. Renvoie (noms_de_colonnes, lignes)."""
    return lire_tables(chemin_mdb, [table])[table]


def lire_tables(chemin_mdb, tables):
    """Lit plusieurs tables. Renvoie {table: (colonnes, lignes)} ; une table absente est ignorée
    (sauf la première, obligatoire)."""
    if not chemin_mdb or not os.path.exists(chemin_mdb):
        raise RuntimeError("Fichier Batifree introuvable : %s — choisissez-le avec « Parcourir… »" % chemin_mdb)
    try:
        import pyodbc
    except ImportError:
        raise RuntimeError("Le module pyodbc n'est pas installé : lancez installer.bat, puis réessayez.")
    pilotes = [d for d in pyodbc.drivers() if "Access" in d]
    if not pilotes:
        raise RuntimeError("Pilote Microsoft Access introuvable (Python 32 bits nécessaire, comme pour l'extension prix).")
    conn = pyodbc.connect(r"DRIVER={%s};DBQ=%s;ReadOnly=1;" % (pilotes[0], chemin_mdb), autocommit=True)
    out = {}
    try:
        for i, table in enumerate(tables):
            cur = conn.cursor()
            try:
                cur.execute("SELECT * FROM [%s]" % table.replace("]", ""))
            except pyodbc.Error:
                if i == 0:
                    raise RuntimeError("Table « %s » introuvable dans %s" % (table, chemin_mdb))
                continue
            colonnes = [d[0] for d in cur.description]
            out[table] = (colonnes, [list(r) for r in cur.fetchall()])
    finally:
        conn.close()
    return out


def _valeur_tva(v):
    try:
        f = float(dec(v))
    except Exception:
        return None
    return f if f in TAUX_TVA_VALIDES else None


def importer(c, colonnes, lignes, choix_extension=None):
    """Fusionne les lignes Batifree dans la table articles. Renvoie un compte-rendu."""
    choix_extension = choix_extension or {}
    index = {}
    for i, nom in enumerate(colonnes):
        champ = CORRESPONDANCES.get(str(nom).strip().lower())
        if champ and champ not in index:
            index[champ] = i
    inconnues = [n for n in colonnes if str(n).strip().lower() not in CORRESPONDANCES]
    if "ref" not in index:
        raise RuntimeError("Colonne CodeProduit introuvable dans la table (colonnes : %s)" % ", ".join(colonnes))

    cr = {
        "crees": 0,
        "mis_a_jour": 0,
        "inchanges": 0,
        "archives": 0,
        "ignores": 0,
        "conflits": [],
        "colonnes_non_utilisees": inconnues,
        "total": len(lignes),
        "main_oeuvre": [],
    }
    date = maintenant()
    for row in lignes:
        get = lambda champ: row[index[champ]] if champ in index else None
        ref = str(get("ref") or "").strip()
        if not ref:
            cr["ignores"] += 1
            continue
        try:
            type_produit = int(get("type")) if get("type") is not None else TYPE_MATERIAU
        except (TypeError, ValueError):
            type_produit = TYPE_MATERIAU
        if type_produit == TYPE_MO:
            # main d'œuvre : devient un taux horaire (code = référence Batifree)
            cr["main_oeuvre"].append(
                {
                    "code": ref,
                    "libelle": str(get("designation") or "").strip() or "Main d'œuvre",
                    "taux": float(dec(get("prix_achat"))),
                }
            )
            continue
        if type_produit not in CATEGORIE_TYPE:
            cr["ignores"] += 1  # textes, DTU...
            continue
        categorie = CATEGORIE_TYPE[type_produit]
        designation, fournisseur, a_supprimer = nettoyer_designation(str(get("designation") or ""))
        ch = choix_extension.get(ref) or {}
        if not fournisseur:
            fournisseur = FOURNISSEURS_EXTENSION.get(ch.get("source") or "", "")
        ean = str(get("ean") or "").strip() or str(ch.get("ean") or "").strip()
        valeurs = {
            "designation": designation,
            "prix_tarif": float(dec(get("prix_tarif"))),
            "remise": float(dec(get("remise"))),
            "prix_achat": float(dec(get("prix_achat"))),
            "frais_generaux": float(dec(get("frais_generaux"))) or 1.0,
            "coef_marge": float(dec(get("coef_marge"))) or 1.0,
            "prix_vente": float(dec(get("prix_vente"))),
            "ean": ean,
            "fournisseur": fournisseur,
            "actif": 0 if a_supprimer else 1,
            "categorie": categorie,
        }
        for champ in ("famille", "mot_cle"):
            if champ in index and get(champ) not in (None, ""):
                valeurs[champ] = str(get(champ)).strip()
        unite = str(get("unite") or "").strip()
        tva = None
        if a_supprimer:
            cr["archives"] += 1

        existant = c.execute("SELECT * FROM articles WHERE ref=?", (ref,)).fetchone()
        if existant is None:
            c.execute(
                "INSERT INTO articles(ref, designation, unite, prix_tarif, remise, prix_achat, frais_generaux, "
                "coef_marge, prix_vente, tva, ean, fournisseur, origine, actif, maj_le, famille, mot_cle, categorie) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,'batifree',?,?,?,?,?)",
                (
                    ref,
                    valeurs["designation"],
                    unite or "U",
                    valeurs["prix_tarif"],
                    valeurs["remise"],
                    valeurs["prix_achat"],
                    valeurs["frais_generaux"],
                    valeurs["coef_marge"],
                    valeurs["prix_vente"],
                    tva if tva is not None else 20.0,
                    valeurs["ean"],
                    valeurs["fournisseur"],
                    valeurs["actif"],
                    date,
                    valeurs.get("famille", ""),
                    valeurs.get("mot_cle", ""),
                    categorie,
                ),
            )
            cr["crees"] += 1
            continue
        if existant["origine"] != "batifree":
            cr["conflits"].append(ref)  # article créé à la main avec la même référence : on n'y touche pas
            continue
        changements = {k: v for k, v in valeurs.items() if existant[k] != v and not (k in ("ean", "fournisseur") and not v)}
        if unite and existant["unite"] != unite:
            changements["unite"] = unite
        if existant["tva"] == 0:
            # les versions précédentes reprenaient le code TVA de Batifree (0) comme un taux
            changements["tva"] = 20.0
        if changements:
            changements["maj_le"] = date
            sets = ", ".join("%s=?" % k for k in changements)
            c.execute("UPDATE articles SET %s WHERE id=?" % sets, list(changements.values()) + [existant["id"]])
            cr["mis_a_jour"] += 1
        else:
            cr["inchanges"] += 1
    return cr


# ---------------------------------------------------------------------------
# Tâches -> ouvrages
# ---------------------------------------------------------------------------
def sauter_repli(t, i, nb=1):
    """Après \\uN, le RTF répète le caractère pour les vieux lecteurs (« repli » : \\'e9 ou ?) :
    on le saute, sinon les lettres accentuées sortent en double (éé, ²²)."""
    for _ in range(max(0, nb)):
        if t.startswith("\\'", i):
            i += 4
        elif i < len(t) and t[i] not in "\\{}":
            i += 1
    return i


def rtf_en_texte(rtf):
    """Texte simple d'une description RTF de Batifree (images et mise en forme retirées)."""
    if not rtf:
        return ""
    t = str(rtf)
    if not t.lstrip().startswith("{\\rtf"):
        return "\n".join(re.sub(r"^\s*[\u00b7\u2022\uf0b7\u25cf\u25aa]+\s*", "- ", l.rstrip()) for l in t.strip().split("\n"))
    out, pile, ignorer, uc = [], [], False, 1
    i, n = 0, len(t)
    while i < n:
        ch = t[i]
        if ch == "{":
            pile.append(ignorer)
            i += 1
            m = re.match(
                r"\\(\*|fonttbl|colortbl|stylesheet|pict|info|listtable|listoverridetable|object|themedata|"
                r"datastore|latentstyles|rsidtbl|generator|xmlnstbl|mmathPr)",
                t[i:],
            )
            if m:
                ignorer = True
            continue
        if ch == "}":
            ignorer = pile.pop() if pile else False
            i += 1
            continue
        if ch == "\\":
            m = re.match(r"\\('([0-9a-fA-F]{2})|([a-zA-Z]+)(-?\d+)? ?|.)", t[i:])
            if not m:
                i += 1
                continue
            i += len(m.group(0))
            if ignorer:
                continue
            if m.group(2):
                out.append(bytes([int(m.group(2), 16)]).decode("cp1252", "replace"))
            elif m.group(3):
                mot = m.group(3)
                if mot in ("par", "line", "row"):
                    out.append("\n")
                elif mot == "tab" or mot == "cell":
                    out.append(" ")
                elif mot == "uc" and m.group(4):
                    uc = int(m.group(4))
                elif mot == "u" and m.group(4):
                    out.append(chr(int(m.group(4)) % 65536))
                    i = sauter_repli(t, i, uc)
            else:
                c = m.group(0)[1:]
                if c in "\\{}":
                    out.append(c)
                elif c == "~":
                    out.append("\u00a0")
            continue
        if not ignorer and ch not in "\r\n":
            out.append(ch)
        i += 1
    texte = "".join(out)
    # puces Batifree (« ·· » ou « • » en début de ligne) -> « - », la puce de DF artisan
    lignes = [re.sub(r"^\s*[\u00b7\u2022\uf0b7\u25cf\u25aa]+\s*", "- ", l.rstrip()) for l in texte.split("\n")]
    while lignes and not lignes[-1].strip():
        lignes.pop()
    while lignes and not lignes[0].strip():
        lignes.pop(0)
    return "\n".join(lignes)


def _dicts(table):
    colonnes, lignes = table
    noms = [str(c) for c in colonnes]
    return [dict(zip(noms, r)) for r in lignes]


def _txt(v):
    return str(v).strip() if v is not None else ""


def _num(v):
    try:
        return float(dec(v))
    except Exception:
        return 0.0


def chemin_famille(familles, ident):
    """« Électricité > Tableaux » depuis la table Famille (arborescence par ParentID)."""
    par_id = {f.get("CodeID"): f for f in familles}
    morceaux, vus = [], set()
    while ident and ident in par_id and ident not in vus:
        vus.add(ident)
        f = par_id[ident]
        if not f.get("ParentID"):  # racine « Tous »
            break
        morceaux.insert(0, _txt(f.get("Libelle")))
        ident = f.get("ParentID")
    return " > ".join(m for m in morceaux if m)


def importer_taches(c, taches_t, liens_t, familles_t):
    """Taches + Liens (+ Famille) -> ouvrages. Relançable : les ouvrages importés sont mis à jour."""
    taches = _dicts(taches_t)
    liens = _dicts(liens_t) if liens_t else []
    familles = _dicts(familles_t) if familles_t else []
    cr = {"total": len(taches), "crees": 0, "mis_a_jour": 0, "titres_ignores": 0, "conflits": [], "introuvables": []}
    par_tache = {}
    for l in liens:
        par_tache.setdefault(_txt(l.get("CodeTache")), []).append(l)
    for v in par_tache.values():
        v.sort(key=lambda l: _num(l.get("Ordre")))
    date = maintenant()
    ids = {}  # ref -> id de l'ouvrage (importé ou existant)
    a_lier = []  # (ouvrage_id, liens) : éléments écrits après, quand toutes les tâches existent
    for t in taches:
        ref = _txt(t.get("CodeProduit"))
        if not ref:
            continue
        ses_liens = par_tache.get(ref, [])
        pv = _num(t.get("PrixVente"))
        if not ses_liens and not pv:
            cr["titres_ignores"] += 1  # lignes de titre « -- Gros Oeuvre » de la bibliothèque
            continue
        coefs = {
            "fourniture": {"fg": _num(t.get("FgMx")) or 1, "bn": _num(t.get("BenefMx")) or 1},
            "main_oeuvre": {"fg": _num(t.get("FgMo")) or 1, "bn": _num(t.get("BenefMo")) or 1},
            "sous_traitance": {"fg": _num(t.get("FgSt")) or 1, "bn": _num(t.get("BenefSt")) or 1},
            "materiel": {"fg": _num(t.get("FgEng")) or 1, "bn": _num(t.get("BenefEng")) or 1},
        }
        famille = chemin_famille(familles, t.get("FamilleID")) or _txt(t.get("Famille"))
        valeurs = {
            "designation": _txt(t.get("DescriptionProduit")),
            "description": rtf_en_texte(t.get("DescriptionCommercial")),
            "unite": _txt(t.get("UniteProduit")).replace("M²", "M2") or "U",
            "prix_force": pv if t.get("PVFixe") else None,
            "famille": famille,
            "mot_cle": _txt(t.get("MotCle")),
            "coefs": json.dumps(coefs),
        }
        existant = c.execute("SELECT id, origine FROM ouvrages WHERE ref=?", (ref,)).fetchone()
        if existant and existant["origine"] != "batifree":
            cr["conflits"].append(ref)  # ouvrage créé à la main avec la même référence : on n'y touche pas
            ids[ref] = existant["id"]
            continue
        if existant:
            c.execute(
                "UPDATE ouvrages SET designation=?, description=?, unite=?, prix_force=?, famille=?, mot_cle=?, "
                "coefs=?, modifie_le=? WHERE id=?",
                (
                    valeurs["designation"],
                    valeurs["description"],
                    valeurs["unite"],
                    valeurs["prix_force"],
                    valeurs["famille"],
                    valeurs["mot_cle"],
                    valeurs["coefs"],
                    date,
                    existant["id"],
                ),
            )
            oid = existant["id"]
            cr["mis_a_jour"] += 1
        else:
            oid = c.execute(
                "INSERT INTO ouvrages(ref, designation, description, unite, tva, prix_force, famille, mot_cle, "
                "coefs, origine, actif, modifie_le) VALUES (?,?,?,?,20,?,?,?,?,'batifree',1,?)",
                (
                    ref,
                    valeurs["designation"],
                    valeurs["description"],
                    valeurs["unite"],
                    valeurs["prix_force"],
                    valeurs["famille"],
                    valeurs["mot_cle"],
                    valeurs["coefs"],
                    date,
                ),
            ).lastrowid
            cr["crees"] += 1
        ids[ref] = oid
        a_lier.append((oid, ref, ses_liens))
    articles = {r["ref"]: r["id"] for r in c.execute("SELECT id, ref FROM articles")}
    for oid, ref, ses_liens in a_lier:
        c.execute("DELETE FROM ouvrage_elements WHERE ouvrage_id=?", (oid,))
        for pos, l in enumerate(ses_liens):
            code = _txt(l.get("CodeSousTache"))
            q = _num(l.get("Quantite"))
            try:
                genre = int(l.get("TypeSousTache") or 0)
            except (TypeError, ValueError):
                genre = 0
            if genre == TYPE_MO:
                c.execute(
                    "INSERT INTO ouvrage_elements(ouvrage_id, position, type, designation, quantite, code_mo) "
                    "VALUES (?,?,'main_oeuvre','Main d''œuvre',?,?)",
                    (oid, pos, q, code),
                )
            elif genre in (TYPE_TACHE, TYPE_ENSEMBLE) and code in ids and ids[code] != oid:
                c.execute(
                    "INSERT INTO ouvrage_elements(ouvrage_id, position, type, quantite, sous_ouvrage_id) "
                    "VALUES (?,?,'ouvrage',?,?)",
                    (oid, pos, q, ids[code]),
                )
            elif genre in CATEGORIE_TYPE and code in articles:
                c.execute(
                    "INSERT INTO ouvrage_elements(ouvrage_id, position, type, article_id, quantite) "
                    "VALUES (?,?,'article',?,?)",
                    (oid, pos, articles[code], q),
                )
            else:
                cr["introuvables"].append("%s → %s" % (ref, code))
                c.execute(
                    "INSERT INTO ouvrage_elements(ouvrage_id, position, type, designation, quantite, prix_unitaire) "
                    "VALUES (?,?,'libre',?,?,0)",
                    (oid, pos, "Élément Batifree introuvable : %s" % code, q),
                )
    return cr


def ajouter_main_oeuvre(parametres_catalogue, taux_batifree):
    """Ajoute les taux de main d'œuvre de Batifree qui manquent (les vôtres ne sont pas modifiés)."""
    liste = parametres_catalogue.setdefault("main_oeuvre", [])
    connus = {str(t.get("code")): t for t in liste}
    ajoutes, differents = [], []
    for t in taux_batifree:
        if t["code"] in connus:
            if abs(_num(connus[t["code"]].get("taux")) - t["taux"]) > 0.004:
                differents.append("%s : %s € ici, %s € dans Batifree" % (t["code"], connus[t["code"]].get("taux"), t["taux"]))
            continue
        liste.append(t)
        connus[t["code"]] = t
        ajoutes.append(t["code"])
    return ajoutes, differents


# ---------------------------------------------------------------------------
# Clients (Clients.mdb : Contacts, ContactsDetail, Affaire)
# ---------------------------------------------------------------------------
# Codes de Batifree : les listes de civilités et d'activités sont modifiables dans Batifree et
# rangées ailleurs. Avant l'import, DF artisan montre les codes trouvés (avec des exemples de
# clients) et vous choisissez à quoi ils correspondent ; ces choix sont retenus.
CIVILITES_BATIFREE = {1: "Monsieur", 2: "Madame", 11: "M.", 12: "Mlle", 13: "Mme"}
TYPE_CONTACT_FOURNISSEUR = 4
CODES_IGNORES = {"CUMUL", "EXCELCSV"}


def _cle(d, *noms):
    """valeur de la première colonne trouvée parmi `noms` (sans tenir compte des majuscules)"""
    bas = {str(k).lower(): v for k, v in d.items()}
    for n in noms:
        v = bas.get(n.lower())
        if v not in (None, ""):
            return v
    return None


def _adresse(d, suffixe=""):
    morceaux = [_txt(_cle(d, "Rue" + suffixe)), _txt(_cle(d, "Complement" + suffixe))]
    return "\n".join(m for m in morceaux if m)


def _date(v):
    s = _txt(v)
    return s[:10] if re.match(r"^\d{4}-\d{2}-\d{2}", s) else ""


def tva_depuis_siren(siren):
    """N° de TVA intracommunautaire français calculé depuis le SIREN : FR + clé + SIREN."""
    chiffres = re.sub(r"\D", "", siren or "")[:9]
    if len(chiffres) != 9:
        return ""
    n = int(chiffres)
    return "FR%02d%s" % ((12 + 3 * (n % 97)) % 97, chiffres)


def codes_types(types_contact):
    """(codes « fournisseur », codes « prospect ») d'après les libellés de Parametres.mdb (sinon 4 = fournisseurs)."""
    t = types_contact or {}
    fourn = {k for k, v in t.items() if "fournisseur" in v.lower()} or {TYPE_CONTACT_FOURNISSEUR}
    prosp = {k for k, v in t.items() if "prospect" in v.lower()}
    return fourn, prosp


def analyser_clients(tables, types_contact=None):
    """Codes de civilité et d'activité trouvés, avec quelques clients en exemple."""
    civ, act = {}, {}
    fourn, _ = codes_types(types_contact)
    for d in _dicts(tables["Contacts"]):
        nom = _txt(_cle(d, "NomSociete"))
        if not nom or _cle(d, "TypeContact") in fourn or _txt(_cle(d, "CodeContact")).upper() in CODES_IGNORES:
            continue
        for dico, col in ((civ, "IDCivilite"), (act, "Activite")):
            k = _cle(d, col)
            if k not in (None, 0):
                dico.setdefault(str(k), []).append(nom)
    for d in _dicts(tables["ContactsDetail"]) if tables.get("ContactsDetail") else []:
        k = _cle(d, "IDCivilite")
        if k not in (None, 0) and _txt(_cle(d, "NomSociete")):
            civ.setdefault(str(k), []).append(_txt(_cle(d, "NomSociete")))
    tri = lambda dico: {k: {"nombre": len(v), "exemples": v[:4]} for k, v in sorted(dico.items(), key=lambda x: int(x[0]))}
    return {"civilites": tri(civ), "activites": tri(act)}


def importer_clients(c, tables, civilites=None, activites=None, types_contact=None):
    """civilites : {code: "Monsieur"...} ; activites : {code: "particulier" | "professionnel"} ;
    types_contact : libellés des types (Parametres.mdb) pour reconnaître fournisseurs et prospects"""
    fourn, prosp = codes_types(types_contact)
    civilites = {int(k): v for k, v in (civilites or {}).items()} or dict(CIVILITES_BATIFREE)
    activites = {int(k): v for k, v in (activites or {}).items()}
    contacts = _dicts(tables["Contacts"])
    details = _dicts(tables["ContactsDetail"]) if tables.get("ContactsDetail") else []
    affaires = _dicts(tables["Affaire"]) if tables.get("Affaire") else []
    cr = {
        "total": len(contacts),
        "crees": 0,
        "mis_a_jour": 0,
        "relies": [],
        "ignores": 0,
        "fournisseurs": 0,
        "contacts": 0,
        "affaires": 0,
        "civilites_inconnues": {},
        "activites": {},
    }
    date = maintenant()
    par_id = {}
    for d in contacts:
        code = _txt(_cle(d, "CodeContact"))
        ident = _cle(d, "IDContact")
        nom = _txt(_cle(d, "NomSociete"))
        if not nom or code.upper() in CODES_IGNORES:
            cr["ignores"] += 1
            continue
        if _cle(d, "TypeContact") in fourn:
            cr["fournisseurs"] += 1
            continue
        civ_code = _cle(d, "IDCivilite")
        civilite = civilites.get(civ_code, "")
        if civ_code not in (None, 0) and civ_code not in civilites:
            cr["civilites_inconnues"].setdefault(str(civ_code), []).append(nom)
        activite = _cle(d, "Activite")
        cr["activites"].setdefault(str(activite), []).append(nom)
        siret = re.sub(r"\s", "", _txt(_cle(d, "Siret", "SIRET")))
        siren = re.sub(r"\s", "", _txt(_cle(d, "Siren", "SIREN"))) or siret[:9]
        tva = _txt(_cle(d, "TvaIntra", "NumTVA", "NoTVA", "NumeroTVA", "TVAIntracommunautaire", "NTvaIntra", "Tva"))
        if not tva:
            # n° de TVA saisi dans la fiche « entreprise » : toute colonne dont le nom contient « tva »
            for k, val in d.items():
                if "tva" in str(k).lower() and re.match(r"^\s*[A-Za-z]{2}\s*[0-9A-Za-z ]{8,}$", _txt(val)):
                    tva = re.sub(r"\s", "", _txt(val)).upper()
                    break
        if siren and not tva:
            tva = tva_depuis_siren(siren)  # FR + clé + SIREN
            if tva:
                cr["tva_calculees"] = cr.get("tva_calculees", 0) + 1
        if activite in activites:
            pro = activites[activite] == "professionnel"
        else:
            pro = bool(siren) or activite not in (None, 0, 1)
        tel, portable = _txt(_cle(d, "Telephone")), _txt(_cle(d, "Portable"))
        v = {
            "type": "professionnel" if pro else "particulier",
            "civilite": civilite,
            "nom": "" if pro else nom,
            "prenom": "",
            "societe": nom if pro else "",
            "adresse": _adresse(d),
            "cp": _txt(_cle(d, "CP")),
            "ville": _txt(_cle(d, "Ville")),
            "email": _txt(_cle(d, "Mail")),
            "telephone": tel or portable,
            "portable": portable if tel else "",
            "siren": siren,
            "tva_intra": tva,
            "notes": rtf_en_texte(_cle(d, "Remarques")),
            "code": code,
            "prospect": 1 if _cle(d, "Prospect") or _cle(d, "TypeContact") in prosp else 0,
        }
        ex = c.execute(
            "SELECT * FROM clients WHERE origine='batifree' AND (id_batifree=? OR (code<>'' AND code=?))", (ident, code)
        ).fetchone()
        if not ex:
            # client déjà créé à la main ici (même nom, même code postal) : on le relie sans l'écraser
            for r in c.execute("SELECT * FROM clients WHERE COALESCE(origine,'')<>'batifree' AND cp=?", (v["cp"],)):
                noms = {(r["societe"] or "").lower().strip(), " ".join(x for x in (r["nom"], r["prenom"]) if x).lower().strip()}
                if nom.lower().strip() in noms:
                    c.execute("UPDATE clients SET code=?, id_batifree=? WHERE id=?", (code, ident, r["id"]))
                    cr["relies"].append(nom)
                    par_id[ident] = r["id"]
                    break
            if ident in par_id:
                continue
        if ex:
            # un champ modifié ici depuis le dernier import est conservé ; les autres suivent Batifree
            try:
                avant = json.loads(ex["valeurs_batifree"] or "null")
            except ValueError:
                avant = None
            maj = {
                k: val
                for k, val in v.items()
                if ex[k] != val and (avant is None or (ex[k] or "") == (avant.get(k) or "") or not ex[k])
            }
            if avant is not None:
                cr["gardes"] = cr.get("gardes", 0) + sum(1 for k, val in v.items() if ex[k] != val and k not in maj)
            instantane = dict(v)
            if avant and "_contacts" in avant:
                instantane["_contacts"] = avant["_contacts"]
            maj["valeurs_batifree"] = json.dumps(instantane, ensure_ascii=False)
            c.execute(
                "UPDATE clients SET %s, id_batifree=?, modifie_le=? WHERE id=?" % ", ".join("%s=?" % k for k in maj),
                list(maj.values()) + [ident, date, ex["id"]],
            )
            par_id[ident] = ex["id"]
            cr["mis_a_jour"] += 1
        else:
            cols = list(v) + ["origine", "id_batifree", "cree_le", "modifie_le", "valeurs_batifree"]
            par_id[ident] = c.execute(
                "INSERT INTO clients(%s) VALUES (%s)" % (", ".join(cols), ", ".join("?" * len(cols))),
                list(v.values()) + ["batifree", ident, date, date, json.dumps(v, ensure_ascii=False)],
            ).lastrowid
            cr["crees"] += 1
    # interlocuteurs / adresses des clients venus de Batifree : remplacés par ceux de Batifree,
    # sauf si vous les avez modifiés ici depuis le dernier import
    origine_bf = {r["id"] for r in c.execute("SELECT id FROM clients WHERE origine='batifree'")}
    CH = ("civilite", "nom", "fonction", "adresse", "cp", "ville", "telephone", "portable", "email", "notes")
    nouveaux = {}
    details.sort(key=lambda x: (_num(_cle(x, "IDClient")), _num(_cle(x, "Ordre"))))
    deja = set()
    for d in details:
        cid = par_id.get(_cle(d, "IDClient"))
        nom = _txt(_cle(d, "NomSociete"))
        if not cid or cid not in origine_bf or not (nom or _txt(_cle(d, "Rue"))):
            continue
        k = (
            civilites.get(_cle(d, "IDCivilite"), ""),
            nom,
            _txt(_cle(d, "Fonction")),
            _adresse(d),
            _txt(_cle(d, "CP")),
            _txt(_cle(d, "Ville")),
            _txt(_cle(d, "Telephone")),
            _txt(_cle(d, "Portable")),
            _txt(_cle(d, "Mail")),
            rtf_en_texte(_cle(d, "Remarques")),
        )
        if (cid, k) in deja:  # même contact saisi plusieurs fois
            continue
        deja.add((cid, k))
        nouveaux.setdefault(cid, []).append(list(k))
    for cid in set(par_id.values()) & origine_bf:
        actuels = [
            [r[f] or "" for f in CH]
            for r in c.execute("SELECT * FROM client_contacts WHERE client_id=? ORDER BY position, id", (cid,))
        ]
        r = c.execute("SELECT valeurs_batifree FROM clients WHERE id=?", (cid,)).fetchone()
        try:
            snap = json.loads(r["valeurs_batifree"] or "{}")
        except ValueError:
            snap = {}
        precedents = snap.get("_contacts")
        liste = nouveaux.get(cid, [])
        if precedents is not None and actuels != precedents and actuels:
            cr["contacts_gardes"] = cr.get("contacts_gardes", 0) + 1  # modifiés ici : on garde les vôtres
        else:
            c.execute("DELETE FROM client_contacts WHERE client_id=?", (cid,))
            for pos, k in enumerate(liste):
                c.execute(
                    "INSERT INTO client_contacts(client_id, position, %s) VALUES (?,?,%s)"
                    % (", ".join(CH), ",".join("?" * len(CH))),
                    [cid, pos] + k,
                )
            cr["contacts"] += len(liste)
        snap["_contacts"] = liste
        c.execute("UPDATE clients SET valeurs_batifree=? WHERE id=?", (json.dumps(snap, ensure_ascii=False), cid))
    # anciens devis / factures : en-têtes et montants
    par_code = {r["code"]: r["id"] for r in c.execute("SELECT id, code FROM clients WHERE code<>''")}
    for a in affaires:
        code = _txt(_cle(a, "CodeAffaire"))
        if not code:
            continue
        chantier = ""
        if _cle(a, "AdresseChantier"):
            chantier = ", ".join(
                x
                for x in (
                    _txt(_cle(a, "NomSociete2")),
                    _txt(_cle(a, "Rue2")),
                    " ".join(y for y in (_txt(_cle(a, "CP2")), _txt(_cle(a, "Ville2"))) if y),
                )
                if x
            )
        valeurs = (
            _txt(_cle(a, "Type")),
            _date(_cle(a, "DateCreation")),
            _txt(_cle(a, "CodeClient")),
            par_code.get(_txt(_cle(a, "CodeClient"))),
            _txt(_cle(a, "Descriptif")),
            round(_num(_cle(a, "MontantHtNet")), 2),
            round(_num(_cle(a, "TotalTVA")), 2),
            round(_num(_cle(a, "MontantTtcNet")), 2),
            round(_num(_cle(a, "SoldeDu")), 2),
            1 if _cle(a, "Valide") else 0,
            _cle(a, "Etat"),
            _txt(_cle(a, "CodeTransfert")),
            chantier,
        )
        c.execute(
            "INSERT INTO affaires_batifree(code, type, date_doc, client_code, client_id, descriptif, montant_ht, "
            "montant_tva, montant_ttc, solde_du, valide, etat, code_transfert, chantier) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) "
            "ON CONFLICT(code) DO UPDATE SET type=excluded.type, date_doc=excluded.date_doc, client_code=excluded.client_code, "
            "client_id=excluded.client_id, descriptif=excluded.descriptif, montant_ht=excluded.montant_ht, "
            "montant_tva=excluded.montant_tva, montant_ttc=excluded.montant_ttc, solde_du=excluded.solde_du, "
            "valide=excluded.valide, etat=excluded.etat, code_transfert=excluded.code_transfert, chantier=excluded.chantier",
            (code,) + valeurs,
        )
        cr["affaires"] += 1
    return cr


# ---------------------------------------------------------------------------
# Parametres.mdb de Batifree : libellés des numéros (civilités, activités, types de contact, auteurs,
# chargés d'affaire, TVA) et coordonnées de l'entreprise (table InfoGenerales). Chaque installation
# de Batifree a les siens : on lit celui du dossier de Batifree, à côté de Clients.mdb.
# ---------------------------------------------------------------------------
def trouver_parametres(*chemins):
    """Parametres.mdb à côté d'un des fichiers indiqués (ou dans le dossier parent)."""
    vus = []
    for ch in chemins:
        if not ch:
            continue
        d = ch if os.path.isdir(ch) else os.path.dirname(ch)
        for dossier in (d, os.path.dirname(d)):
            if not dossier or dossier in vus:
                continue
            vus.append(dossier)
            try:
                for nom in os.listdir(dossier):
                    if nom.lower() == "parametres.mdb":
                        return os.path.join(dossier, nom)
            except OSError:
                pass
    return None


def lire_parametres_batifree(chemin):
    """{civilites, activites, types_contact, auteurs, charges, tva: {num: taux}, entreprise: {...}, logo: nom}"""
    tables = lire_tables(chemin, ["Civilite", "Activite", "TypeContact", "Auteur", "ChargeAffaire", "Tva", "InfoGenerales"])

    def liste(t, ident, lib):
        return {
            int(_num(_cle(d, ident))): _txt(_cle(d, lib))
            for d in (_dicts(tables[t]) if t in tables else [])
            if _cle(d, ident) is not None and _txt(_cle(d, lib))
        }

    out = {
        "fichier": chemin,
        "civilites": liste("Civilite", "IDCivilite", "LibCivilite"),
        "activites": liste("Activite", "IDActivite", "LibActivite"),
        "types_contact": liste("TypeContact", "IDTypeContact", "LibTypeContact"),
        "auteurs": liste("Auteur", "IDAuteur", "LibAuteur"),
        "charges": liste("ChargeAffaire", "IDChargeAff", "LibChargeAff"),
        "tva": {},
    }
    for d in _dicts(tables["Tva"]) if "Tva" in tables else []:
        if _cle(d, "TVA_Num") is not None and _cle(d, "TVA_Taux") is not None:
            out["tva"][int(_num(_cle(d, "TVA_Num")))] = round(_num(_cle(d, "TVA_Taux")), 2)
    info = (_dicts(tables["InfoGenerales"]) if "InfoGenerales" in tables else [{}])[:1] or [{}]
    out["entreprise"] = {k: _txt(v) for k, v in info[0].items() if _txt(v)}
    return out


def coordonnees_entreprise(info, dossier):
    """Champs de Paramètres > Coordonnées de l'entreprise tirés de InfoGenerales ; logo cherché dans le dossier de Batifree."""
    g = lambda *n: _txt(_cle(info, *n))
    siret = re.sub(r"\s", "", g("Siret"))
    tel, port = g("Telephone"), g("Portable")
    v = {
        "nom_commercial": g("NomSoc"),
        "forme": g("FormeJuridique"),
        "adresse": "\n".join(x for x in (g("Rue1"), g("Rue2")) if x),
        "cp": g("CP"),
        "ville": g("Ville"),
        "telephone": tel or port,
        "email": g("Email"),
        "siret": siret if len(siret) > 9 else "",
        "siren": siret[:9] if len(siret) >= 9 else "",
        "tva_intra": re.sub(r"\s", "", g("tvaIntra")).upper(),
        "rm": g("rcs"),
    }
    non_repris = {k: g(k) for k in ("Capital", "naf", "Fax", "SiteWeb") if g(k)}
    if tel and port:
        non_repris["Portable"] = port
    logo, logo_nom = "", g("Logo")
    if logo_nom:
        import base64

        nom = os.path.basename(logo_nom.replace("\\", "/"))
        trouve = logo_nom if os.path.isabs(logo_nom) and os.path.exists(logo_nom) else None
        for racine in (dossier, os.path.dirname(dossier)):
            if trouve or not racine:
                break
            for base, dirs, fichiers in os.walk(racine):
                if base[len(racine) :].count(os.sep) > 3:
                    dirs[:] = []
                    continue
                for f in fichiers:
                    if f.lower() == nom.lower():
                        trouve = os.path.join(base, f)
                        break
                if trouve:
                    break
        if trouve:
            ext = os.path.splitext(trouve)[1].lower().lstrip(".")
            mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "gif": "gif", "bmp": "bmp"}.get(ext)
            if mime:
                with open(trouve, "rb") as f:
                    logo = "data:image/%s;base64,%s" % (mime, base64.b64encode(f.read()).decode("ascii"))
        else:
            non_repris["Logo (fichier introuvable)"] = logo_nom
    return {k: x for k, x in v.items() if x}, logo, non_repris


def importer_clients_depuis_batifree(c, chemin, civilites=None, activites=None, analyse=False, parametres=None):
    tables = lire_tables(chemin, ["Contacts", "ContactsDetail", "Affaire"])
    types = (parametres or {}).get("types_contact")
    if analyse:
        return analyser_clients(tables, types)
    cr = importer_clients(c, tables, civilites, activites, types)
    cr["fichier"] = chemin
    return cr


def importer_depuis_batifree(c, parametres_catalogue):
    chemin = parametres_catalogue.get("batifree_mdb")
    table = parametres_catalogue.get("batifree_table") or "Produits"
    tables = lire_tables(chemin, [table, "Taches", "Liens", "Famille"])
    colonnes, lignes = tables[table]
    choix = lire_choix_extension(parametres_catalogue.get("batifree_choix_extension"))
    cr = importer(c, colonnes, lignes, choix)
    cr["fichier"] = chemin
    cr["choix_extension"] = len(choix)
    cr["mo_ajoutes"], cr["mo_differents"] = ajouter_main_oeuvre(parametres_catalogue, cr.pop("main_oeuvre"))
    if "Taches" in tables:
        cr["taches"] = importer_taches(c, tables["Taches"], tables.get("Liens"), tables.get("Famille"))
    return cr
