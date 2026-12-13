"""Lecture des relevés bancaires PDF (Crédit Agricole, scannés avec reconnaissance de texte)."""

from __future__ import annotations

import re

from .extract import sans_accents, texte_pdf

MOIS_FR = {
    "janvier": 1,
    "fevrier": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "aout": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "decembre": 12,
}

# montant bancaire : « 1 000,00 », « 85,00 » — précédé d'un blanc, suivi d'un blanc / fin / |
RE_MT = re.compile(r"(?:(?<=\s)|(?<=^)|(?<=\|))(\d{1,3}(?: \d{3})+|\d+),(\d{2})(?=\s|$|\||[A-Za-z]{0,1}\s)")
RE_DEBUT_OP = re.compile(r"^\s*(\d{2})\s*[.,]\s*(\d{2})\s*[|\[\]lI!(]?\s*(\d{2})\s*[.,]\s*(\d{2})\s*[|\[\]lI!(]*\s*(.*)$")

MOTS_DEBIT = [
    "carte",
    "prlv",
    "priv",
    "prelevement",
    "prelev",
    "virement web",
    "vir web",
    "effets",
    "cheque n",
    "cheque emis",
    "frais",
    "cotisation",
    "retrait",
    "commission",
    "echeance pret",
    "abonnement",
    "interets debiteurs",
]
MOTS_CREDIT = ["remise", "versement", "virement", "vir ", "avoir", "remboursement", "interets crediteurs"]

_IGNOREES = r"page\s*\d|releve\s*de\s*comptes|date\s*d.arr|^\s*eirl|iban|libell|op[ée]\.|" r"date\s*\|\s*date|r\.c\.s|^\s*m\.\s"
LIGNES_IGNOREES = re.compile(r"(?i)(" + _IGNOREES + ")")
_EN_PLUS = {"titulaire": [], "entetes": []}


def _recompiler():
    global LIGNES_IGNOREES
    mots = sorted(set(_EN_PLUS["titulaire"] + _EN_PLUS["entetes"]))
    LIGNES_IGNOREES = re.compile(r"(?i)(" + _IGNOREES + ("|" + "|".join(mots) if mots else "") + ")")


def regler_titulaire(noms):
    """Nom du titulaire du compte (en-tête des relevés, à ignorer) : repris des paramètres de DF artisan."""
    _EN_PLUS["titulaire"] = [re.escape(m.lower()) for n in noms for m in str(n or "").split() if len(m) >= 4]
    _recompiler()


def regler_entetes(texte):
    """Textes des en-têtes du relevé à ignorer (un par ligne, réglables dans les paramètres de la comptabilité)."""
    _EN_PLUS["entetes"] = [
        r"\s*".join(re.escape(m) for m in l.lower().split()) for l in str(texte or "").splitlines() if l.strip()
    ]
    _recompiler()


def montants_banque(s: str) -> list[float]:
    res = []
    for m in RE_MT.finditer(s):
        try:
            res.append(float(m.group(1).replace(" ", "") + "." + m.group(2)))
        except ValueError:
            pass
    return res


def sens_probable(libelle: str) -> tuple[str | None, bool]:
    """Renvoie (sens, sûr ?) d'après les mots du libellé."""
    t = sans_accents(libelle).lower()
    t = re.sub(r"\s+", " ", t)
    for k in MOTS_DEBIT:
        if k in t[:40]:
            return "débit", True
    for k in MOTS_CREDIT:
        if k in t[:30]:
            return "crédit", True
    return None, False


def mode_depuis_libelle(libelle: str) -> str | None:
    t = sans_accents(libelle).lower()
    if "carte" in t[:25]:
        return "CB"
    if re.search(r"\b(prlv|priv|prelev)", t[:25]):
        return "Prélèvement"
    if "effet" in t[:25]:
        return "LCR"
    if "remise" in t[:25] or "cheque" in t[:25]:
        return "Chèque"
    if "vir" in t[:25]:
        return "Virement"
    return None


def lire_releve(chemin: str, texte: str | None = None) -> dict:
    if texte is None:
        texte = texte_pdf(chemin)
    lignes = texte.split("\n")
    t0 = sans_accents(texte).lower()
    annee = mois = None
    m = re.search(r"date\s*d.arr[eê]t[eé]\s*:?\s*(\d{1,2})\s+([a-z]+)\s+(\d{4})", t0)
    if m and m.group(2) in MOIS_FR:
        annee, mois = int(m.group(3)), MOIS_FR[m.group(2)]
        date_arrete = f"{annee}-{mois:02d}-{int(m.group(1)):02d}"
    else:
        m = re.search(r"(\d{2})[./](\d{2})[./](\d{4})", texte)
        date_arrete = f"{m.group(3)}-{m.group(2)}-{m.group(1)}" if m else None
        if m:
            annee, mois = int(m.group(3)), int(m.group(2))

    solde_initial = solde_final = total_debit = total_credit = None
    ops: list[dict] = []
    courant = None
    en_zone = False
    for l in lignes:
        ls = sans_accents(l).lower()
        if re.search(r"ancien\s+solde", ls):
            v = montants_banque(l)
            if v:
                solde_initial = v[-1] * (-1 if "debiteur" in ls else 1)
            en_zone = True
            continue
        if re.search(r"total\s*des\s*op", ls):
            v = montants_banque(l)
            if len(v) >= 2:
                total_debit, total_credit = v[-2], v[-1]
            elif len(v) == 1:
                total_debit = v[0]
            courant = None
            en_zone = False
            continue
        if re.search(r"nouveau\s+solde", ls):
            v = montants_banque(l)
            if v:
                solde_final = v[-1] * (-1 if "debiteur" in ls else 1)
            continue
        if re.search(r"libell", ls) and ("debit" in ls or "credit" in ls):
            en_zone = True
            courant = None
            continue
        if not en_zone:
            continue
        md = RE_DEBUT_OP.match(l)
        if md and 1 <= int(md.group(1)) <= 31 and 1 <= int(md.group(2)) <= 12:
            j, mo = int(md.group(1)), int(md.group(2))
            a = annee or 2000
            if mois and mo > mois + 1:
                a -= 1
            reste = md.group(5)
            courant = {"date_op": f"{a}-{mo:02d}-{j:02d}", "brut": [reste], "montants": montants_banque(" " + reste)}
            ops.append(courant)
            continue
        if courant is not None and l.strip():
            if LIGNES_IGNOREES.search(l):
                continue
            if len(courant["brut"]) < 4:
                courant["brut"].append(l.strip())
                if not courant["montants"]:
                    courant["montants"] = montants_banque(" " + l)

    resultat = []
    for o in ops:
        lib = " ".join(re.sub(r"\s{2,}", " ", b).strip() for b in o["brut"])
        lib = re.sub(r"(?<=\s)(\d{1,3}(?: \d{3})+|\d+),\d{2}(?=\s|$|\|)", " ", lib)
        lib = re.sub(r"[|\[\]]", " ", lib)
        lib = re.sub(r"\s{2,}", " ", lib).strip(" —-_")
        while re.search(r"\s\S$", lib):  # marques de la colonne de droite (o, c, =…)
            lib = lib[:-2].rstrip(" —-_")
        sens, sur = sens_probable(lib)
        doute = []
        mt = o["montants"][-1] if o["montants"] else None
        if mt is None:
            doute.append("Montant illisible")
        if sens is None:
            doute.append("Débit/crédit incertain")
            sens = "débit"
        resultat.append({"date_op": o["date_op"], "libelle": lib, "montant": mt, "sens": sens, "doute": doute})
    controle = controler(resultat, solde_initial, solde_final, total_debit, total_credit)
    for o in resultat:
        o["doute"] = "; ".join(o["doute"])
    return {
        "date_arrete": date_arrete,
        "solde_initial": solde_initial,
        "solde_final": solde_final,
        "total_debit": total_debit,
        "total_credit": total_credit,
        "operations": resultat,
        "controle": controle,
    }


def controler(ops, si, sf, td, tc) -> str:
    """Vérifie les totaux ; corrige un montant illisible ou un sens inversé quand c'est sans ambiguïté."""

    def sommes():
        d = round(sum(o["montant"] or 0 for o in ops if o["sens"] == "débit"), 2)
        c = round(sum(o["montant"] or 0 for o in ops if o["sens"] == "crédit"), 2)
        return d, c

    if td is None and si is not None and sf is not None:
        pass
    d, c = sommes()
    msgs = []
    if td is not None and tc is not None:
        if abs(d - td) > 0.005 or abs(c - tc) > 0.005:
            # 1) un seul montant illisible ?
            manquants = [o for o in ops if o["montant"] is None]
            if len(manquants) == 1:
                o = manquants[0]
                if abs(c - tc) < 0.005 and td - d > 0:
                    o["montant"], o["sens"] = round(td - d, 2), "débit"
                    o["doute"] = [x for x in o["doute"] if x != "Débit/crédit incertain"]
                    o["doute"].append("Montant déduit des totaux du relevé")
                elif abs(d - td) < 0.005 and tc - c > 0:
                    o["montant"], o["sens"] = round(tc - c, 2), "crédit"
                    o["doute"].append("Montant déduit des totaux du relevé")
            d, c = sommes()
        if abs(d - td) > 0.005 or abs(c - tc) > 0.005:
            # 2) un sens inversé ?
            for o in ops:
                if o["montant"] is None:
                    continue
                delta = o["montant"] if o["sens"] == "débit" else -o["montant"]
                if abs((d - delta) - td) < 0.005 and abs((c + delta) - tc) < 0.005:
                    o["sens"] = "crédit" if o["sens"] == "débit" else "débit"
                    o["doute"].append("Sens corrigé d'après les totaux")
                    break
            d, c = sommes()
        if abs(d - td) < 0.005 and abs(c - tc) < 0.005:
            for o in ops:
                o["doute"] = [x for x in o["doute"] if x != "Débit/crédit incertain"]
            msgs.append("OK : les totaux du relevé correspondent")
        else:
            msgs.append(f"ÉCART : débits lus {d:.2f} / relevé {td:.2f} — crédits lus {c:.2f} / relevé {tc:.2f}")
    else:
        msgs.append("Totaux du relevé non trouvés : contrôle impossible")
    if si is not None and sf is not None:
        calc = round(si + c - d, 2)
        if abs(calc - sf) > 0.005:
            msgs.append(f"Solde calculé {calc:.2f} ≠ nouveau solde {sf:.2f}")
    return " ; ".join(msgs)


# ============================================================ export Excel / CSV de la banque
EXTENSIONS_EXPORT = (".xlsx", ".xlsm", ".csv")


def _lignes_tableur(chemin: str) -> list[list]:
    """Toutes les lignes du fichier (lecture seule : le fichier n'est jamais modifié)."""
    if chemin.lower().endswith(".csv"):
        import csv

        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                with open(chemin, newline="", encoding=enc) as f:
                    txt = f.read()
                break
            except UnicodeDecodeError:
                continue
        sep = ";" if txt.count(";") >= txt.count(",") else ","
        return [list(r) for r in csv.reader(txt.splitlines(), delimiter=sep)]
    import openpyxl

    wb = openpyxl.load_workbook(chemin, read_only=True, data_only=True)
    try:
        ws = wb.worksheets[0]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    finally:
        wb.close()


def _montant_cellule(v) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return abs(float(v))
    s = str(v).replace(" ", "").replace("\xa0", "").replace(" ", "").replace("€", "").replace("+", "")
    s = s.replace("EUR", "").strip()
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return abs(float(s))
    except ValueError:
        return None


def _date_cellule(v) -> str | None:
    from datetime import date, datetime

    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if v is None:
        return None
    if isinstance(v, (int, float)) and 30000 < v < 80000:  # date Excel en nombre (ex. 46119)
        from datetime import timedelta

        return (date(1899, 12, 30) + timedelta(days=int(v))).isoformat()
    m = re.match(r"\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})\s*$", str(v))
    if not m:
        return None
    a = int(m.group(3))
    a += 2000 if a < 100 else 0
    try:
        return date(a, int(m.group(2)), int(m.group(1))).isoformat()
    except ValueError:
        return None


def est_export_banque(chemin: str) -> bool:
    """Le fichier ressemble-t-il à un téléchargement des opérations (colonnes Date / Libellé / Débit / Crédit) ?"""
    try:
        return bool(lire_export(chemin)["operations"])  # au moins une opération
    except Exception:
        return False


def _entete(ligne: list) -> dict | None:
    txt = [sans_accents(str(c or "")).lower().strip() for c in ligne]
    idx = {}
    for i, t in enumerate(txt):
        if t.startswith("date") and "date" not in idx:
            idx["date"] = i
        elif t.startswith("libell"):
            idx["libelle"] = i
        elif t.startswith("debit"):
            idx["debit"] = i
        elif t.startswith("credit"):
            idx["credit"] = i
    return idx if len(idx) == 4 else None


def lire_export(chemin: str) -> dict:
    """Téléchargement des opérations (ex. Crédit Agricole, « CA20261013_232150.xlsx »).
    Un fichier peut contenir plusieurs comptes : seul le compte courant est repris."""
    lignes = _lignes_tableur(chemin)
    sections = []
    libelle_compte, solde, telecharge = "", None, None
    cur = None
    for l in lignes:
        cellules = ["" if c is None else str(c).strip() for c in l]
        texte = " ".join(c for c in cellules if c)
        bas = sans_accents(texte).lower()
        if not texte:
            continue
        # une ligne d'opération (date dans la colonne Date) : jamais confondue avec un en-tête ou un solde
        if cur:
            ix = cur["idx"]
            get = lambda k: l[ix[k]] if ix[k] < len(l) else None
            d = _date_cellule(get("date"))
            if d:
                lib = re.sub(r"\s+", " ", str(get("libelle") or "")).strip()
                deb, cre = _montant_cellule(get("debit")), _montant_cellule(get("credit"))
                if deb:
                    cur["ops"].append({"date_op": d, "libelle": lib, "montant": round(deb, 2), "sens": "débit", "doute": ""})
                elif cre:
                    cur["ops"].append({"date_op": d, "libelle": lib, "montant": round(cre, 2), "sens": "crédit", "doute": ""})
                continue
        m = re.search(r"telechargement du (\d{2}/\d{2}/\d{4})", bas)
        if m:
            telecharge = _date_cellule(m.group(1))
            continue
        idx = _entete(l)
        if idx:
            cur = {"compte": libelle_compte, "solde": solde, "idx": idx, "ops": []}
            sections.append(cur)
            libelle_compte, solde = "", None
            continue
        if re.search(r"n[°o]\s*\d{6,}", bas):
            d0 = _date_cellule(l[cur["idx"]["date"]]) if cur and cur["idx"]["date"] < len(l) else None
            if not d0:  # « Compte courant n° … » : début d'un autre compte
                libelle_compte = texte
                cur = None
                continue
        if bas.startswith("solde au") or " solde au " in f" {bas} ":
            for c in l:
                if c is None or "solde" in sans_accents(str(c)).lower():
                    continue
                v = _montant_cellule(c)
                if v is not None:
                    solde = -v if str(c).strip().startswith("-") or (isinstance(c, (int, float)) and c < 0) else v
            continue
    if not sections:
        raise ValueError("ce fichier ne contient pas de liste d'opérations bancaires (colonnes Date, Libellé, " "Débit, Crédit)")
    choix = [s for s in sections if "courant" in sans_accents(s["compte"]).lower()] or sections[:1]
    sec = choix[0]
    ops = sorted(sec["ops"], key=lambda o: o["date_op"])
    num = re.search(r"n[°o]\s*(\d{6,})", sans_accents(sec["compte"]).lower())
    nom_compte = f"compte n° {num.group(1)}" if num else "compte"
    autres = len(sections) - 1
    controle = (
        f"Fichier Excel ({nom_compte}) : {len(ops)} opération(s)"
        + (
            f" du {ops[0]['date_op'][8:10]}/{ops[0]['date_op'][5:7]}/{ops[0]['date_op'][:4]}"
            f" au {ops[-1]['date_op'][8:10]}/{ops[-1]['date_op'][5:7]}/{ops[-1]['date_op'][:4]}"
            if ops
            else ""
        )
        + (f" ; {autres} autre(s) compte(s) du fichier non repris (livret…)" if autres else "")
    )
    return {
        "date_arrete": telecharge or (ops[-1]["date_op"] if ops else None),
        "solde_initial": None,
        "solde_final": sec["solde"],
        "total_debit": round(sum(o["montant"] for o in ops if o["sens"] == "débit"), 2),
        "total_credit": round(sum(o["montant"] for o in ops if o["sens"] == "crédit"), 2),
        "controle": controle,
        "operations": ops,
    }
