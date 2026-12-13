# -*- coding: utf-8 -*-
"""Reprise des anciens devis de Batifree.

Dans le dossier des affaires de Batifree, chaque devis a son fichier : « D » + code de l'affaire
(DDE144.mdb pour le devis DE144, DDVS001.mdb pour DVS001) ; les factures : « F » + code.
Le fichier contient l'étude (table Etude) et les postes (+/-) du pied (table ComplementHT).
L'en-tête (client, date, objet, intro, conclusion, état) est dans la table Affaire de Clients.mdb.

Table Etude : une ligne par élément, rangées par IDParent / Ordre.
  Type 60 = lot, 50 = tâche (ouvrage), 10 = fourniture, 20 = main d'œuvre,
  30 = sous-traitance, 40 = matériel / engins. TVA = code (0 = 20 %, 1 = 10 %, 2 = 0 %, 3 = 5,5 %).
  Notes = le texte imprimé (RTF), Libelle = le titre court.
"""

import html
import os
import re
from decimal import Decimal, ROUND_HALF_UP

TVA_BATIFREE = {0: 20.0, 1: 10.0, 2: 0.0, 3: 5.5}
CATEGORIE = {10: "fourniture", 20: "main_oeuvre", 30: "sous_traitance", 40: "materiel"}


def dec(v):
    try:
        return Decimal(str(v if v not in (None, "") else 0))
    except Exception:
        return Decimal("0")


def arrondi(x):
    return dec(x).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def vente_coefs(pa, fg, bn):
    return float(arrondi(arrondi(dec(pa) * dec(fg or 1)) * dec(bn or 1)))


def codes_tva(lignes_tva):
    """Taux réel de chaque code TVA de Batifree, déduit de la table Tva de Clients.mdb (montant TVA ÷ base
    de chaque affaire) : les codes dépendent du paramétrage de Batifree (ex. un taux à 5 % ajouté)."""
    vus = {}
    for r in lignes_tva or []:
        try:
            code, base, mt = int(r.get("Taux")), float(dec(r.get("MontantHT"))), float(dec(r.get("MontantTva")))
        except (TypeError, ValueError):
            continue
        if abs(base) < 1:
            continue
        taux = round(mt / base * 100, 1)
        vus.setdefault(code, {}).setdefault(taux, 0)
        vus[code][taux] += 1
    out = dict(TVA_BATIFREE)
    for code, t in vus.items():
        out[code] = max(t.items(), key=lambda x: x[1])[0]
    return out


def taux_tva(code):
    try:
        return TVA_BATIFREE.get(int(code), 20.0)
    except (TypeError, ValueError):
        return 20.0


# ---------------------------------------------------------------------------
# RTF -> texte mis en forme de DF artisan (**gras**, [u]souligné[/u], [couleur=#…]…[/couleur])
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


def rtf_en_marquage(rtf):
    """Texte d'une description RTF de Batifree, en gardant le gras, le souligné et les couleurs
    choisies (le vert et le noir de l'éditeur Batifree, l'italique par défaut des articles, sont ignorés)."""
    if not rtf:
        return ""
    t = str(rtf)
    if not t.lstrip().startswith("{\\rtf"):
        return _puces(t.strip())
    couleurs = [None]
    m = re.search(r"\{\\colortbl\s*;?(.*?)\}", t, re.S)
    if m:
        for bloc in m.group(1).split(";"):
            r_ = re.search(r"\\red(\d+)", bloc)
            g_ = re.search(r"\\green(\d+)", bloc)
            b_ = re.search(r"\\blue(\d+)", bloc)
            if r_ and g_ and b_:
                couleurs.append("#%02x%02x%02x" % (int(r_.group(1)), int(g_.group(1)), int(b_.group(1))))
    ignorees = {None, "#000000", "#008000", "#000080"}
    runs = []  # [texte, gras, souligné, couleur]
    pile, etat = [], {"b": False, "u": False, "c": None, "ign": False}
    i, n = 0, len(t)

    def ajouter(txt):
        if etat["ign"] or not txt:
            return
        c = etat["c"] if etat["c"] not in ignorees else None
        if runs and runs[-1][1:] == [etat["b"], etat["u"], c] and txt != "\n" and runs[-1][0] != "\n":
            runs[-1][0] += txt
        else:
            runs.append([txt, etat["b"], etat["u"], c])

    while i < n:
        ch = t[i]
        if ch == "{":
            pile.append(dict(etat))
            i += 1
            m = re.match(
                r"\\(\*|fonttbl|colortbl|stylesheet|pict|info|listtable|listoverridetable|object|themedata|"
                r"datastore|latentstyles|rsidtbl|generator|xmlnstbl|mmathPr)",
                t[i:],
            )
            if m:
                etat["ign"] = True
            continue
        if ch == "}":
            if pile:
                etat.update(pile.pop())
            i += 1
            continue
        if ch == "\\":
            m = re.match(r"\\('([0-9a-fA-F]{2})|([a-zA-Z]+)(-?\d+)? ?|.)", t[i:])
            if not m:
                i += 1
                continue
            i += len(m.group(0))
            if m.group(2):
                ajouter(bytes([int(m.group(2), 16)]).decode("cp1252", "replace"))
            elif m.group(3):
                mot, val = m.group(3), m.group(4)
                if mot in ("par", "line", "row"):
                    ajouter("\n")
                elif mot in ("tab", "cell"):
                    ajouter(" ")
                elif mot == "b":
                    etat["b"] = val != "0"
                elif mot in ("ul", "ulw", "uld"):
                    etat["u"] = val != "0"
                elif mot == "ulnone":
                    etat["u"] = False
                elif mot == "cf":
                    k = int(val or 0)
                    etat["c"] = couleurs[k] if 0 <= k < len(couleurs) else None
                elif mot == "plain":
                    etat.update(b=False, u=False, c=None)
                elif mot == "uc" and val:
                    etat["uc"] = int(val)
                elif mot == "u" and val:
                    ajouter(chr(int(val) % 65536))
                    i = sauter_repli(t, i, etat.get("uc", 1))
            else:
                c = m.group(0)[1:]
                if c in "\\{}":
                    ajouter(c)
                elif c == "~":
                    ajouter("\u00a0")
            continue
        if ch not in "\r\n":
            ajouter(ch)
        i += 1
    # assemblage ligne par ligne (une marque ne traverse jamais un retour à la ligne)
    lignes, cour = [], ""
    for txt, b, u, c in runs:
        if txt == "\n":
            lignes.append(cour)
            cour = ""
            continue
        s = txt
        if s.strip():
            coeur = s.strip()
            avant, apres = s[: len(s) - len(s.lstrip())], s[len(s.rstrip()) :]
            if b:
                coeur = "**" + coeur + "**"
            if u:
                coeur = "[u]" + coeur + "[/u]"
            if c:
                coeur = "[couleur=%s]%s[/couleur]" % (c, coeur)
            s = avant + coeur + apres
        cour += s
    lignes.append(cour)
    texte = "\n".join(l.rstrip() for l in lignes)
    texte = texte.replace("****", "")
    return _puces(texte.strip("\n"))


def _puces(texte):
    lignes = [
        re.sub(r"^\s*(\*\*)?[\u00b7\u2022\uf0b7\u25cf\u25aa]+\s*", lambda m: "- " + (m.group(1) or ""), l.rstrip())
        for l in texte.split("\n")
    ]
    while lignes and not lignes[-1].strip():
        lignes.pop()
    while lignes and not lignes[0].strip():
        lignes.pop(0)
    return "\n".join(lignes)


def marquage_vers_html(texte):
    """Pour la zone d'introduction (HTML) : **gras**, [u]…[/u], [couleur=…]…[/couleur]."""
    out = []
    for l in (texte or "").split("\n"):
        s = html.escape(l)
        s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"\[u\](.+?)\[/u\]", r"<u>\1</u>", s)
        s = re.sub(r"\[couleur=(#[0-9a-fA-F]{3,6})\](.+?)\[/couleur\]", r'<span style="color:\1">\2</span>', s)
        out.append("<div>%s</div>" % (s or "<br>"))
    return "".join(out) if (texte or "").strip() else ""


# ---------------------------------------------------------------------------
# Étude -> lignes de DF artisan
# ---------------------------------------------------------------------------
def _txt(v):
    return str(v).strip() if v is not None else ""


def lignes_depuis_etude(rows, articles_par_ref=None):
    """Lignes du devis (lots, tâches avec composition, lignes) depuis la table Etude.
    Les prix de vente de Batifree sont gardés tels quels (prix des tâches figés)."""
    articles_par_ref = articles_par_ref or {}
    enfants = {}
    for r in rows:
        enfants.setdefault(int(r.get("IDParent") or 0), []).append(r)
    for v in enfants.values():
        v.sort(key=lambda r: (int(r.get("Ordre") or 0), int(r.get("ID") or 0)))
    lignes, rapport = [], {
        "lots": 0,
        "taches": 0,
        "lignes": 0,
        "non_imprimees": 0,
        "types_inconnus": {},
        "taches_prix_different": 0,
    }

    def element(r, facteur):
        typ = int(r.get("Type") or 0)
        q = float(dec(r.get("Qte")) * facteur)
        pa = float(arrondi(r.get("PAU")))
        fg, bn = float(dec(r.get("FG") or 1)), float(dec(r.get("Benef") or 1))
        e = {
            "ref": _txt(r.get("Code")),
            "designation": _txt(r.get("Libelle")),
            "unite": _txt(r.get("Unite")),
            "quantite": q,
            "prix_achat": pa,
            "fg": fg,
            "bn": bn,
            "prix_vente": vente_coefs(pa, fg, bn),
        }
        if typ == 20:
            e.update(type="main_oeuvre", code_mo=e["ref"], unite="h")
        elif typ == 10:
            e.update(type="fourniture", categorie="fourniture", fournisseur=_txt(r.get("NomFrn")))
            if e["ref"] in articles_par_ref:
                e["article_id"] = articles_par_ref[e["ref"]]
        else:
            e.update(type="autre", categorie=CATEGORIE.get(typ, "sous_traitance"))
        return e

    def composition(parent_id, facteur):
        comp = []
        for r in enfants.get(parent_id, []):
            if int(r.get("Type") or 0) == 50:  # sous-tâche : développée dans la tâche
                comp += composition(int(r["ID"]), facteur * dec(r.get("Qte")))
            else:
                comp.append(element(r, facteur))
        return comp

    def parcourir(parent_id, niveau):
        for r in enfants.get(parent_id, []):
            typ = int(r.get("Type") or 0)
            if r.get("NotPrint"):
                rapport["non_imprimees"] += 1
            texte = rtf_en_marquage(r.get("Notes")) or rtf_en_marquage(r.get("DescriptionCommercial")) or _txt(r.get("Libelle"))
            base = {
                "niveau": min(niveau, 5),
                "ref": _txt(r.get("Code")),
                "unite": _txt(r.get("Unite")),
                "quantite": float(dec(r.get("Qte"))),
                "prix_unitaire": float(arrondi(r.get("PVU"))),
                "tva": taux_tva(r.get("TVA")),
            }
            if typ == 60:
                lignes.append(
                    {
                        "type": "lot",
                        "niveau": min(niveau, 5),
                        "designation": _txt(r.get("Libelle")) or texte,
                        "quantite": float(dec(r.get("Qte"))) if r.get("Qte") is not None else 1.0,
                    }
                )
                rapport["lots"] += 1
                parcourir(int(r["ID"]), niveau + 1)
            elif typ == 50:
                comp = composition(int(r["ID"]), Decimal("1"))
                calc = float(sum((arrondi(dec(e["quantite"]) * dec(e["prix_vente"])) for e in comp), Decimal("0")))
                if comp and abs(calc - base["prix_unitaire"]) > 0.011:
                    rapport["taches_prix_different"] += 1
                lignes.append(dict(base, type="tache", designation=texte, composition=comp, prix_impose=1))
                rapport["taches"] += 1
            elif typ in CATEGORIE:
                l = dict(base, type="ligne", designation=texte, prix_achat=float(arrondi(r.get("PAU"))))
                if base["ref"] in articles_par_ref:
                    l["article_id"] = articles_par_ref[base["ref"]]
                lignes.append(l)
                rapport["lignes"] += 1
            else:
                # type inconnu : ligne de texte si pas de prix, sinon ligne libre
                rapport["types_inconnus"][typ] = rapport["types_inconnus"].get(typ, 0) + 1
                if base["prix_unitaire"] or base["quantite"]:
                    lignes.append(dict(base, type="ligne", designation=texte))
                else:
                    lignes.append({"type": "texte", "niveau": min(niveau, 5), "designation": texte})
                parcourir(int(r["ID"]), niveau)

    parcourir(0, 0)
    return lignes, rapport


def postes_depuis_complement(row, tva_defaut=20.0):
    """Postes (+/-) du pied (remise, plus-value, arrondi…) : jusqu'à 5, montant appliqué gardé tel quel.
    Sans TVA indiquée, le poste prend la TVA par défaut du devis."""
    out = []
    if not row:
        return out
    for k in range(1, 6):
        tot = row.get("CompHTMontantTot%d" % k)
        if tot is None and k == 2:
            tot = row.get("CompHTMontantTot12")  # (nom de colonne de Batifree)
        m = float(arrondi(tot))
        if not m:
            continue
        lib = _txt(row.get("CompHTLib%d" % k))
        out.append(
            {
                "designation": lib or "Poste",
                "mode": "montant",
                "montant": m,
                "pct": 0,
                "tva": taux_tva(row.get("CompHTTva%d" % k)) if row.get("CompHTTva%d" % k) is not None else tva_defaut,
            }
        )
    return out


def postes_ttc_depuis_complement(row):
    """Postes (+/-) en TTC de Batifree (onglet ComplementTTC, ex. un 2e arrondi sur le total TTC) :
    [{designation, ttc, tva}] ; la TVA est celle indiquée, sinon None (taux du document)."""
    out = []
    if not row:
        return out
    for k in range(1, 6):
        m = float(arrondi(row.get("CompTTCMontantTot%d" % k)))
        if not m:
            continue
        lib = _txt(row.get("CompTTCLib%d" % k))
        tva = row.get("CompHTTva%d" % k)
        out.append({"designation": lib or "Poste", "ttc": m, "tva": taux_tva(tva) if tva not in (None, "") else None})
    return out


RE_RECAP = re.compile(r"^\s*(montant total des travaux|acomptes?\b|reste\b|solde\b|facture actuelle)[^\n]*$", re.I)
RE_MONTANT_SEUL = re.compile(r"^\s*-?[\d\s\u00a0\u202f.,]+\s*€?\s*(€)?\s*$")


def sans_recap_batifree(texte):
    """Conclusion d'une facture Batifree : le tableau « Montant total des travaux / Acompte / Reste à facturer »
    (devenu du texte à la reprise) est retiré, DF artisan l'imprime en vrai tableau, calculé."""
    out = []
    for l in (texte or "").split("\n"):
        brut = re.sub(r"\*\*|\[/?[a-z]+(=[^\]]*)?\]", "", l)
        if (RE_RECAP.match(brut) and re.search(r"\d|:\s*$", brut)) or (brut.strip() and RE_MONTANT_SEUL.match(brut)):
            continue
        out.append(l)
    while out and not out[0].strip():
        out.pop(0)
    return "\n".join(out)


# états des devis dans Batifree : 1 en cours, 2 envoyé, 3 accepté, 4 refusé, 5 à réviser, 6 annulé
ETATS_BATIFREE = {1: "brouillon", 2: "envoye", 3: "accepte", 4: "refuse", 5: "brouillon", 6: "annule"}


def statut_affaire(a):
    """État Batifree -> état ici. Un devis transformé en facture (ou acompte / situation) est accepté,
    même si son état n'a pas été changé dans Batifree (sauf s'il est marqué refusé ou annulé)."""
    try:
        etat = ETATS_BATIFREE.get(int(a.get("Etat")))
    except (TypeError, ValueError):
        etat = None
    transforme = a.get("Transfere") and _txt(a.get("TypeTransfert")) in ("F", "A", "S")
    if transforme and etat not in ("refuse", "annule"):
        return "accepte"
    return etat or "brouillon"


def fichier_affaire(dossier, type_lettre, code):
    """DDE144.mdb pour le devis DE144 (majuscules / minuscules indifférentes)."""
    nom = (type_lettre + code + ".mdb").lower()
    try:
        for f in os.listdir(dossier):
            if f.lower() == nom:
                return os.path.join(dossier, f)
    except OSError:
        return None
    return None


# ---------------------------------------------------------------------------
# Champs automatiques de Batifree dans l'intro et la conclusion : [MontantTtcNet*%30] …
# ---------------------------------------------------------------------------
RE_CHAMP_BATIFREE = re.compile(r"\[([A-Za-z][A-Za-z0-9_]*)(?:\s*\*\s*%\s*(\d+(?:[.,]\d+)?))?\]")
MARQUES_BATIDEVIS = {"u", "i", "grand", "petit", "couleur", "taille"}


def format_nombre(x):
    s = "{:,.2f}".format(float(arrondi(x))).replace(",", " ").replace(".", ",")
    return s


def remplir_champs_batifree(texte, affaire):
    """Remplace les champs de Batifree par leur valeur au moment du devis (ex. « [MontantTtcNet*%30] »
    -> « 900,00 », 30 % du TTC). Renvoie (texte, champs inconnus laissés tels quels)."""
    if not texte or "[" not in texte:
        return texte, []
    par_nom = {str(k).lower(): v for k, v in (affaire or {}).items()}
    inconnus = []

    def remplacer(m):
        nom, pct = m.group(1), m.group(2)
        if nom.lower() in MARQUES_BATIDEVIS:
            return m.group(0)
        if nom.lower() not in par_nom:
            inconnus.append(nom)
            return m.group(0)
        v = par_nom[nom.lower()]
        if isinstance(v, (int, float, Decimal)) and not isinstance(v, bool):
            x = dec(v) * (dec(pct.replace(",", ".")) / Decimal("100") if pct else Decimal("1"))
            return format_nombre(x)
        try:
            float(str(v).replace(",", "."))
            x = dec(str(v).replace(",", ".")) * (dec(pct.replace(",", ".")) / Decimal("100") if pct else Decimal("1"))
            return format_nombre(x)
        except ValueError:
            return _txt(v)[:10] if "date" in nom.lower() else _txt(v)

    return RE_CHAMP_BATIFREE.sub(remplacer, texte), inconnus
