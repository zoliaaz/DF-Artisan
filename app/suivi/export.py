"""Export vers un NOUVEAU classeur Excel, structure proche du fichier de suivi d'origine."""

from __future__ import annotations

import json
from datetime import date

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, FormulaRule, IconSetRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from . import calc
from .db import Base, mois_de_exercice, nom_mois

JAUNE = PatternFill("solid", fgColor="FFE58A")
ENTETE = PatternFill("solid", fgColor="DCE6F1")
SYNTH = PatternFill("solid", fgColor="F2F2F2")
VERT = PatternFill("solid", fgColor="E2F0D9")
GRAS = Font(bold=True)
TITRE = Font(bold=True, size=14)
FIN = Side(style="thin", color="BFBFBF")
BORD = Border(left=FIN, right=FIN, top=FIN, bottom=FIN)
NB = '#,##0.00'
FIN_LIGNE = 1000  # plage des formules (lignes 3 → 1000)

# mises en forme conditionnelles reprises du fichier d'origine
F_ROUGE = Font(bold=True, color="FF0000")
F_VERT = Font(bold=True, color="00B050")
BON = dict(font=Font(color="006100"), fill=PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid"))
MAUVAIS = dict(font=Font(color="9C0006"), fill=PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid"))


def couleurs_mois(ws):
    plage = f"M3:O{FIN_LIGNE}"
    ws.conditional_formatting.add(plage, FormulaRule(formula=['$L3="débit"'], font=F_ROUGE))
    ws.conditional_formatting.add(plage, FormulaRule(formula=['$L3="crédit"'], font=F_VERT))
    plage = f"P3:P{FIN_LIGNE}"
    ws.conditional_formatting.add(plage, FormulaRule(formula=['$L3="débit"'], font=F_VERT))
    ws.conditional_formatting.add(plage, FormulaRule(formula=['$L3="crédit"'], font=F_ROUGE))
    ws.conditional_formatting.add("U23", CellIsRule(operator="greaterThan", formula=["0"], font=F_ROUGE))
    ws.conditional_formatting.add("U23", CellIsRule(operator="lessThan", formula=["0"], font=F_VERT))


def couleurs_synthese(ws, derniere_col: str):
    ws.conditional_formatting.add("J5:J17 M19", CellIsRule(operator="greaterThan", formula=["0"], **BON))
    ws.conditional_formatting.add("J5:J17 M19", CellIsRule(operator="lessThan", formula=["0"], **MAUVAIS))
    ws.conditional_formatting.add("K5:K17", IconSetRule("3Arrows", "num", [-1e12, 0, 0]))
    ws.conditional_formatting.add("T5:T17", CellIsRule(operator="lessThan", formula=["0"], **BON))
    ws.conditional_formatting.add("W5:Y16", CellIsRule(operator="lessThan", formula=["0"], **BON))
    ws.conditional_formatting.add(
        f"B36:{derniere_col}47",
        ColorScaleRule(
            start_type="num",
            start_value=-0.001,
            start_color="F8696B",
            mid_type="num",
            mid_value=0,
            mid_color="FFEB84",
            end_type="num",
            end_value=0.001,
            end_color="63BE7B",
        ),
    )
    ws.conditional_formatting.add(
        f"B48:{derniere_col}48",
        ColorScaleRule(
            start_type="min",
            start_color="F8696B",
            mid_type="percentile",
            mid_value=50,
            mid_color="FFEB84",
            end_type="max",
            end_color="63BE7B",
        ),
    )


# colonne de chaque champ (identique au fichier d'origine, + R = Km)
COL = {
    "date_saisie": "A",
    "chantier": "B",
    "type_tiers": "C",
    "tiers": "D",
    "numero": "E",
    "nature": "F",
    "objet": "G",
    "date_facture": "H",
    "date_paiement": "I",
    "mode_paiement": "J",
    "num_cheque": "K",
    "sens": "L",
    "ht": "M",
    "taux": "N",
    "ttc": "O",
    "tva": "P",
    "autoliq": "Q",
    "km": "R",
}
TITRES = {
    "date_saisie": "Date de saisie",
    "chantier": "Nom de chantier",
    "type_tiers": "Type tiers\n(fournisseur / client)",
    "tiers": "Nom de tiers",
    "numero": "N° facture",
    "nature": "Nature de la facture",
    "objet": "Objet de la facture",
    "date_facture": "Date de facture",
    "date_paiement": "Date de paiement",
    "mode_paiement": "Mode de paiement",
    "num_cheque": "N° chèque",
    "sens": "Débit/crédit",
    "ht": "Montant HT",
    "taux": "Taux TVA",
    "ttc": "Montant TTC",
    "tva": "TVA",
    "autoliq": "autoliquidation de TVA",
    "km": "Km (nouveau)",
}


def _rg(col: str) -> str:
    return f"${col}$3:${col}${FIN_LIGNE}"


def _d(iso):
    try:
        return date.fromisoformat(iso[:10]) if iso else None
    except ValueError:
        return iso


def feuille_mois(wb: Workbook, base: Base, mois: str, ligne_synth: int):
    ws = wb.create_sheet(nom_mois(mois) if nom_mois(mois) != "Août" else "Aout")
    ws["A1"] = f"{nom_mois(mois)} {mois[:4]}"
    ws["A1"].font = TITRE
    ws.merge_cells("A1:M1")
    ws["N1"] = "Trésorerie:"
    ws["N1"].font = GRAS
    ws["P1"] = f"='Synthèse annuelle'!L{ligne_synth}"
    ws["P1"].number_format = NB
    for champ, col in COL.items():
        c = ws[f"{col}2"]
        c.value = TITRES[champ]
        c.font, c.fill, c.border = GRAS, ENTETE, BORD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[2].height = 45
    rapp = base.ecritures_rapprochees()
    for i, e in enumerate(base.ecritures_mois(mois)):
        r = 3 + i
        for champ, col in COL.items():
            v = e.get(champ)
            if champ.startswith("date"):
                v = _d(v)
            c = ws[f"{col}{r}"]
            c.value = v if v not in ("",) else None
            c.border = BORD
            if champ.startswith("date"):
                c.number_format = "DD/MM/YYYY"
            elif champ in ("ht", "ttc", "tva"):
                c.number_format = NB
        for champ, msg in (e.get("doutes") or {}).items():
            if champ in COL:
                c = ws[f"{COL[champ]}{r}"]
                c.fill = JAUNE
                c.comment = Comment(f"À vérifier : {msg}", "Suivi des factures")
        if e["id"] in rapp:
            ws[f"I{r}"].fill = VERT

    # ---- synthèse mensuelle (colonnes S à V, comme l'original)
    men = base.mensuel(mois)
    L, M, O, P, F, D, G, Q, R, C = (_rg(x) for x in "LMOPFDGQRC")
    coef = base.param_float("coef_salaire_brut")
    sim = base.param_float("montant_simulation_salaire")

    def net(col, cote, *crit):
        """Comme dans l'Excel : sorties = lignes au débit, entrées = lignes au crédit (avoirs compris)."""
        sens = "débit" if cote == "dep" else "crédit"
        ex = "".join(f',{rg},"{v}"' for rg, v in crit)
        return f'SUMIFS({col},{L},"{sens}"{ex})'

    cot = (F, "Cotisation sociale")
    lignes = [
        (1, "Synthèse mensuelle", "HT", "TTC"),
        (2, "Chiffre d'affaire :", f"={net(M, 'rec')}-{net(M, 'rec', cot)}", f"={net(O, 'rec')}-{net(O, 'rec', cot)}"),
        (
            3,
            "Marchandise\n(total débit - frais fixes - cotisations)",
            f"={net(M, 'dep')}-U5-{net(M, 'dep', cot)}",
            f"={net(O, 'dep')}-V5",
        ),
        (
            5,
            "Frais fixe",
            f"={net(M, 'dep', (F, 'frais fixe'))}+U43",
            f"={net(O, 'dep', (F, 'frais fixe'))}+{net(O, 'dep', (F, 'Ordure ménagère'))}",
        ),
        (6, "Salaire brut", f"=U7*{coef}", None),
        (7, "Salaire net (saisi)", men.get("salaire_net") or 0, None),
        (8, "CA - marchandises", "=U2-U3", None),
        (11, "Bénéfice HT\nentrées - sorties - frais fixes - cotisations", "=U2-(U3+U5+U39)", None),
        (16, "Bénéfice\nsimulé avec un salaire net de 2000", f"=U11-{sim}", None),
        (22, "TVA", None, None),
        (23, "TVA à payer à l'état", f"={net(P, 'rec')}-{net(P, 'dep')}", None),
        (25, '=IF(U23<0,"Crédit TVA","")', None, None),
        (26, "C.A en auto-liquidation de TVA", f"={net(M, 'rec', (Q, 'oui'), (P, '0'))}", None),
        (29, "Frais de carburant HT", f"={net(M, 'dep', (F, 'carburant'))}", None),
        (30, "Total Km", f'=SUMIF({F},"carburant",{R})', None),
        (35, "Encre d'imprimante", f"={net(M, 'dep', (F, 'Encre'))}", None),
        (37, "Fourniture électrique", f"={net(M, 'dep', (F, 'Fourniture électrique'))}", None),
        (39, "Cotisation sociale", f"={net(M, 'dep', cot)}-{net(M, 'rec', cot)}", None),
        (41, "Outillage", f"={net(M, 'dep', (F, 'Outillage'))}", None),
        (43, "Ordure ménagère", f"={net(M, 'dep', (F, 'Ordure ménagère'))}", None),
        (45, "Comptable", f"={net(M, 'dep', (F, 'Comptable'))}", None),
        (47, "Banque", f"={net(M, 'dep', (G, 'Banque*'))}", None),
        (49, "Prévoyance santé", f"={net(M, 'dep', (F, 'Prévoyance santé'))}", None),
    ]
    # formules modifiées dans le logiciel (⚙ Paramètres → Formules) : la valeur calculée est écrite
    from . import formules as _F

    perso = _F.modifiees(base)
    cles = {
        2: ("ca_ht", "ca_ttc"),
        3: ("marchandises_ht", "marchandises_ttc"),
        5: ("frais_fixe_ht", "frais_fixe_ttc"),
        6: ("salaire_brut", None),
        8: ("ca_moins_marchandises", None),
        11: ("benefice_ht", None),
        16: ("benefice_simule", None),
        23: ("tva_a_payer", None),
        26: ("ca_autoliquidation", None),
        29: ("carburant_ht", None),
        30: ("km", None),
        35: ("encre", None),
        37: ("fourniture_electrique", None),
        39: ("cotisations", None),
        41: ("outillage", None),
        43: ("ordures", None),
        45: ("comptable", None),
        47: ("banque", None),
        49: ("prevoyance", None),
    }
    valeurs = calc.synthese_mois(base.ecritures_mois(mois), men, base) if perso else {}
    if perso:
        lignes = [
            (
                r,
                lib,
                valeurs[cles[r][0]] if r in cles and cles[r][0] in perso else ht,
                valeurs[cles[r][1]] if r in cles and cles[r][1] in perso else ttc,
            )
            for r, lib, ht, ttc in lignes
        ]
    for r, lib, ht, ttc in lignes:
        ws[f"S{r}"] = lib
        ws[f"S{r}"].font = GRAS
        ws[f"S{r}"].alignment = Alignment(wrap_text=True, vertical="center")
        ws.merge_cells(f"S{r}:T{r}")
        for col, v in (("U", ht), ("V", ttc)):
            if v is not None:
                ws[f"{col}{r}"] = v
                ws[f"{col}{r}"].number_format = NB
                ws[f"{col}{r}"].fill = SYNTH
        if lib in ("HT",):
            pass
    ws["U1"].font = ws["V1"].font = GRAS
    ws["U7"].fill = JAUNE
    ws["U7"].comment = Comment("Valeur saisie à la main (ou reprise du virement de salaire du relevé).", "Suivi")
    ws["X1"] = "Pour le calcul de trésorerie"
    ws["X1"].font = GRAS
    ws["X2"] = "Sorties TTC (débits + salaire net)"
    ws["Y2"] = f'=SUMIF({L},"débit",{O})+U7'
    ws["X3"] = "Encaissements TTC"
    ws["Y3"] = f'=SUMIF({L},"crédit",{O})'
    if "sorties_ttc" in perso:
        ws["Y2"] = valeurs["sorties_ttc"]
    if "encaissements_ttc" in perso:
        ws["Y3"] = valeurs["encaissements_ttc"]
    for r, (a, b) in cles.items():
        for col, k in (("U", a), ("V", b)):
            if k and k in perso:
                ws[f"{col}{r}"].comment = Comment("Formule modifiée dans le logiciel : valeur calculée.", "Suivi")
    for c in ("Y2", "Y3"):
        ws[c].number_format = NB
    larg = {
        "A": 11,
        "B": 16,
        "C": 12,
        "D": 20,
        "E": 13,
        "F": 20,
        "G": 28,
        "H": 11,
        "I": 11,
        "J": 11,
        "K": 10,
        "L": 10,
        "M": 11,
        "N": 7,
        "O": 11,
        "P": 9,
        "Q": 10,
        "R": 8,
        "S": 22,
        "T": 14,
        "U": 12,
        "V": 12,
        "X": 30,
        "Y": 12,
    }
    for k, v in larg.items():
        ws.column_dimensions[k].width = v
    couleurs_mois(ws)
    ws.freeze_panes = "A3"
    return ws.title


def exporter(base: Base, exercice: str, chemin: str):
    wb = Workbook()
    wb.remove(wb.active)
    mois = mois_de_exercice(exercice)
    noms = [feuille_mois(wb, base, m, 5 + i) for i, m in enumerate(mois)]
    syn = synthese(wb, base, exercice, noms)
    rapprochement(wb, base, exercice)
    wb.active = wb.sheetnames.index(syn.title)
    wb.save(chemin)
    return chemin


def synthese(wb: Workbook, base: Base, exercice: str, noms: list[str]):
    from . import formules as _F

    ws = wb.create_sheet("Synthèse annuelle")
    ex = base.exercice(exercice)
    ws["A2"] = exercice
    ws["A2"].font = TITRE
    ws["K1"] = "Trésorerie initiale:"
    ws["L1"] = calc.tresorerie_initiale(base, exercice)
    ws["O1"] = "TVA restant de l'année précédente"
    ws["P1"] = float(ex["tva_reliquat"] or 0) if ex else 0
    for c in ("L1", "P1"):
        ws[c].number_format = NB
        ws[c].fill = JAUNE
    titres = {
        "B": "CA HT",
        "C": "Fourniture électrique",
        "D": "Marge brute (MB)\n(CA - fourniture électrique)",
        "E": "Marchandises HT",
        "F": "Cotisation sociale",
        "G": "Frais fixe HT",
        "H": "Salaire net",
        "I": "Charges total",
        "J": "Bénéfice HT\n(Rentabilité)\nsans retirer le salaire",
        "K": f"Bénéfice par rapport à {base.param('exercice_reference')}",
        "L": "Trésorerie",
        "M": "Carburant\nHT",
        "N": "Outillage HT",
        "O": "Encre\nHT",
        "P": "km",
        "Q": "CA HT en autoliquidation",
        "R": "Possibilité de me verser un salaire net de 2000€",
        "S": "cotisation sociale à payer l'année suivante",
        "T": "TVA à payer",
        "U": "Remboursement de TVA",
        "V": "remboursement de l'apport initial",
        "W": "Comptable",
        "X": "Banque",
        "Y": "Prévoyance santé",
        "Z": "Paiement de TVA à l'État",
    }
    for col, t in titres.items():
        c = ws[f"{col}2"]
        c.value, c.font, c.fill, c.border = t, GRAS, ENTETE, BORD
        c.alignment = Alignment(wrap_text=True, vertical="center", horizontal="center")
    ws.row_dimensions[2].height = 60
    ws["A3"] = "Moyenne"
    ws["A4"] = "Moyenne à atteindre"
    # moyennes à atteindre : bénéfice HT, et celles des autres colonnes saisies dans la synthèse
    lettres = {k: col for col, k, _ in calc.COLONNES_ANNUELLES}
    for k, v in base.objectifs_synthese().items():
        if k in lettres:
            ws[f"{lettres[k]}4"] = v
            ws[f"{lettres[k]}4"].number_format = NB
    for col in "BCDEFGHIJ":
        ws[f"{col}3"] = f'=IFERROR(AVERAGEIF({col}5:{col}16,"<>0"),0)'
        ws[f"{col}3"].number_format = NB
    taux_c = base.param_float("taux_cotisation_annee_suivante")
    # historique / comparaison (lignes 33 → 50, comme l'original)
    comp = calc.comparaison(base, exercice)
    annees = sorted(comp)
    col_annee = {a: get_column_letter(2 + i) for i, a in enumerate(annees)}
    ref = base.param("exercice_reference")
    for i, (m, feuille) in enumerate(zip(mois_de_exercice(exercice), noms)):
        r = 5 + i
        f = f"'{feuille}'!"
        men = base.mensuel(m)
        ws[f"A{r}"] = nom_mois(m)
        ws[f"A{r}"].font = GRAS
        vals = {
            "B": f"={f}U2",
            "C": f"={f}U37",
            "D": f"=B{r}-C{r}",
            "E": f"={f}U3",
            "F": f"={f}U39",
            "G": f"={f}U5",
            "H": f"={f}U7",
            "I": f"=SUM(E{r}:H{r})",
            "J": f"=B{r}-(E{r}+F{r}+G{r})",
            "L": (f"=$L$1+{f}Y3-{f}Y2-V{r}+U{r}-Z{r}" if i == 0 else f"=L{r - 1}+{f}Y3-{f}Y2-V{r}+U{r}-Z{r}"),
            "M": f"={f}U29",
            "N": f"={f}U41",
            "O": f"={f}U35",
            "P": f"={f}U30",
            "Q": f"={f}U26",
            "R": f'=IF({f}U16>0,"possible","impossible")',
            "S": f"=H{r}*{taux_c}",
            "T": f"={f}U23",
            "U": men.get("remb_tva") or 0,
            "V": men.get("remb_apport") or 0,
            "Z": men.get("paiement_tva") or 0,
            "W": f"={f}U45",
            "X": f"={f}U47",
            "Y": f"={f}U49",
        }
        perso = _F.modifiees(base)
        if perso & {"marge_brute", "charges_total", "benefice_ht", "cotis_annee_suivante"}:
            sm = calc.synthese_mois(base.ecritures_mois(m), men, base)
            for col, k in (("D", "marge_brute"), ("I", "charges_total"), ("J", "benefice_ht"), ("S", "cotis_annee_suivante")):
                if k in perso:
                    vals[col] = sm[k]
        if ref in col_annee and ref != exercice and comp[ref]["benefice"][i] is not None and base.ecritures_mois(m):
            vals["K"] = f"=J{r}-{col_annee[ref]}{36 + i}"
        for col, v in vals.items():
            c = ws[f"{col}{r}"]
            c.value = v
            c.border = BORD
            if col != "R":
                c.number_format = NB
        ws[f"U{r}"].fill = ws[f"V{r}"].fill = ws[f"Z{r}"].fill = JAUNE
    ws["A17"] = "Total"
    ws["A17"].font = GRAS
    for col in "BCDEFGHIJKMNOPQSUVWXYZ":
        ws[f"{col}17"] = f"=SUM({col}5:{col}16)"
        ws[f"{col}17"].number_format = NB
        ws[f"{col}17"].font = GRAS
    ws["L17"] = "=L16"
    ws["T17"] = "=SUM(T5:T16)+P1+SUM(U5:U16)-SUM(Z5:Z16)"
    for col in "LT":
        ws[f"{col}17"].number_format = NB
        ws[f"{col}17"].font = GRAS
    ws["K19"] = "Bénéfice de l'entreprise :\nsalaires retirés"
    ws["K19"].alignment = Alignment(wrap_text=True)
    ws["M19"] = "=J17-H17"
    ws["M19"].number_format = NB
    ws["A22"] = "Résumé de l'année"
    ws["A22"].font = GRAS
    ws["A24"] = "Salaires versés :"
    ws["C24"] = "=H17"
    ws["C24"].number_format = NB

    # tableau de comparaison
    ws["A33"] = "Marge brute"
    ws["A34"] = "% du CA"
    ws["A35"] = "Bénéfice année fiscale"
    ws["A48"] = "Total"
    ws["A50"] = "CA"
    for r in (33, 34, 35, 48, 50):
        ws[f"A{r}"].font = GRAS
    mnoms = [
        "Octobre",
        "novembre",
        "décembre",
        "janvier",
        "février",
        "mars",
        "avril",
        "mai",
        "juin",
        "juillet",
        "août",
        "septembre",
    ]
    for i, n in enumerate(mnoms):
        ws[f"A{36 + i}"] = n
    for a in annees:
        col = col_annee[a]
        d = comp[a]
        ws[f"{col}35"] = a
        ws[f"{col}35"].font, ws[f"{col}35"].fill = GRAS, ENTETE
        if d["courant"]:
            ws[f"{col}33"] = "=D17"
            ws[f"{col}50"] = "=B17"
            for i in range(12):
                ws[f"{col}{36 + i}"] = f"=J{5 + i}"
        else:
            ws[f"{col}33"] = d["marge_brute"]
            ws[f"{col}50"] = d["ca"]
            for i, v in enumerate(d["benefice"]):
                ws[f"{col}{36 + i}"] = v
        ws[f"{col}34"] = f"=IFERROR({col}33/{col}50,\"\")"
        ws[f"{col}34"].number_format = "0.0%"
        ws[f"{col}48"] = f"=SUM({col}36:{col}47)"
        for r in [33, 48, 50] + list(range(36, 48)):
            ws[f"{col}{r}"].number_format = NB
        ws[f"{col}33"].fill = VERT
    couleurs_synthese(ws, col_annee[annees[-1]] if annees else "B")
    ws.column_dimensions["A"].width = 24
    for i in range(2, 27):
        ws.column_dimensions[get_column_letter(i)].width = 13
    ws.freeze_panes = "B3"
    return ws


def rapprochement(wb: Workbook, base: Base, exercice: str):
    ws = wb.create_sheet("Rapprochement bancaire")
    ent = ["Date", "Libellé (relevé)", "Débit", "Crédit", "État", "Factures rapprochées", "Explication"]
    for i, t in enumerate(ent, start=1):
        c = ws.cell(1, i, t)
        c.font, c.fill = GRAS, ENTETE
    ms = set(mois_de_exercice(exercice))
    r = 2
    etats = {"valide": "Validé", "auto": "Automatique", "a_traiter": "À traiter", "ignore": "Ignoré"}
    for o in base.operations():
        if (o["date_op"] or "")[:7] not in ms:
            continue
        try:
            p = json.loads(o["proposition"] or "{}")
        except ValueError:
            p = {}
        liens = []
        for eid in base.rapprochements_operation(o["id"]):
            e = base.ecriture(eid)
            if e:
                liens.append(f"{e.get('tiers')} {e.get('numero') or ''} ({e.get('ttc')})")
        ws.cell(r, 1, _d(o["date_op"])).number_format = "DD/MM/YYYY"
        ws.cell(r, 2, o["libelle"])
        ws.cell(r, 3 if o["sens"] == "débit" else 4, o["montant"]).number_format = NB
        etat = etats.get(o["statut"], o["statut"])
        if o["statut"] == "auto" and p.get("confiance") != "forte":
            etat = "Automatique — à vérifier"
        ws.cell(r, 5, etat)
        ws.cell(r, 6, " + ".join(liens) or ("Salaire" if p.get("type") == "salaire" else ""))
        ws.cell(r, 7, ((o["doute"] + " — ") if o["doute"] else "") + (p.get("raison") or ""))
        if o["statut"] == "a_traiter" or "vérifier" in etat or o["doute"]:
            ws.cell(r, 5).fill = JAUNE
        r += 1
    for col, w in zip("ABCDEFG", (11, 60, 11, 11, 24, 50, 60)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
