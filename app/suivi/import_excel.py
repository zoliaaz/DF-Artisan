"""Reprise des anciens fichiers Excel de suivi (une année fiscale par fichier).

Le fichier est seulement LU (jamais modifié). Les colonnes sont reconnues par leur titre (ligne 2),
ce qui accepte les différentes versions du fichier (avec ou sans colonne « Chantier en zone AFR »…).
"""

from __future__ import annotations

import re
from datetime import date, datetime
from difflib import SequenceMatcher

from .extract import cle_nom, sans_accents

FEUILLES = [
    "octobre",
    "novembre",
    "decembre",
    "janvier",
    "fevrier",
    "mars",
    "avril",
    "mai",
    "juin",
    "juillet",
    "aout",
    "septembre",
]

# titre de colonne (sans accents, minuscules) → champ ; « = » : titre exact, sinon début du titre
TITRES = [
    ("date de saisie", "date_saisie"),
    ("nom de chantier", "chantier"),
    ("type tiers", "type_tiers"),
    ("nom de tiers", "tiers"),
    ("n° facture", "numero"),
    ("n facture", "numero"),
    ("numero de facture", "numero"),
    ("nature", "nature"),
    ("objet", "objet"),
    ("date de facture", "date_facture"),
    ("date de paiement", "date_paiement"),
    ("mode de paiement", "mode_paiement"),
    ("n° cheque", "num_cheque"),
    ("n cheque", "num_cheque"),
    ("debit/credit", "sens"),
    ("debit / credit", "sens"),
    ("montant ht", "ht"),
    ("taux tva", "taux"),
    ("montant ttc", "ttc"),
    ("=tva", "tva"),
    ("autoliquidation", "autoliq"),
    ("=km", "km"),
]


def _t(v) -> str:
    return re.sub(r"\s+", " ", sans_accents(str(v or "")).lower()).strip()


def _nombre(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).replace(" ", "").replace("\xa0", "").replace(" ", "").replace("€", "").replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return None


def _date(v):
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    m = re.match(r"\s*(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})", str(v or ""))
    if m:
        a = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
        try:
            return date(a, int(m.group(2)), int(m.group(1))).isoformat()
        except ValueError:
            return None
    return None


def exercice_du_fichier(chemin: str, wb) -> str | None:
    import os

    m = re.search(r"(20\d\d)\s*[-_ ]\s*(20\d\d)", os.path.basename(chemin))
    if m and int(m.group(2)) == int(m.group(1)) + 1:
        return f"{m.group(1)}-{m.group(2)}"
    for ws in wb.worksheets:
        if "synthese" in _t(ws.title):
            for row in ws.iter_rows(min_row=1, max_row=4, max_col=3, values_only=True):
                for v in row:
                    m = re.search(r"(20\d\d)\s*-\s*(20\d\d)", str(v or ""))
                    if m:
                        return f"{m.group(1)}-{m.group(2)}"
    return None


def _valeur_a_droite(row, i):
    for v in row[i + 1 : i + 5]:
        n = _nombre(v)
        if n is not None:
            return n
    return None


def lire(chemin: str) -> dict:
    """Lit un ancien fichier de suivi. Renvoie {exercice, tresorerie_initiale, tva_reliquat, mois: {...}}."""
    import openpyxl

    wb = openpyxl.load_workbook(chemin, data_only=True, read_only=True)
    try:
        ex = exercice_du_fichier(chemin, wb)
        if not ex:
            raise ValueError("année fiscale introuvable (le nom du fichier doit contenir par ex. « 2023-2024 »)")
        a0 = int(ex[:4])
        res = {"exercice": ex, "tresorerie_initiale": None, "tva_reliquat": None, "mois": {}}
        noms = {_t(ws.title): ws for ws in wb.worksheets}
        for i, nom in enumerate(FEUILLES):
            ws = noms.get(nom)
            if ws is None:
                continue
            mois = f"{a0 if i < 3 else a0 + 1}-{(10 + i if i < 3 else i - 2):02d}"
            lignes_ws = [list(r) for r in ws.iter_rows(values_only=True)]
            # ligne des titres
            entete, cols = None, {}
            for n, row in enumerate(lignes_ws[:6]):
                txt = [_t(v) for v in row]
                if any(t.startswith("nom de tiers") for t in txt):
                    entete = n
                    for c, t in enumerate(txt):
                        for motif, champ in TITRES:
                            ok = (t == motif[1:]) if motif.startswith("=") else t.startswith(motif)
                            if ok and champ not in cols:
                                cols[champ] = c
                                break
                    break
            if entete is None:
                continue
            lignes = []
            for row in lignes_ws[entete + 1 :]:
                get = lambda k: row[cols[k]] if k in cols and cols[k] < len(row) else None
                tiers = str(get("tiers") or "").strip()
                ht, ttc = _nombre(get("ht")), _nombre(get("ttc"))
                if not tiers and not ht and not ttc:
                    continue  # ligne vide (formules à 0)
                taux = _nombre(get("taux"))
                if taux is not None and 0 < taux < 1:
                    taux = round(taux * 100, 2)
                tva = _nombre(get("tva"))
                if ttc is not None and ht is not None and tva is None:
                    tva = ttc - ht
                sens = _t(get("sens"))
                sens = "débit" if sens.startswith("debit") else "crédit" if sens.startswith("credit") else ""
                tt = _t(get("type_tiers"))
                lignes.append(
                    {
                        "mois": mois,
                        "tiers": tiers,
                        "type_tiers": tt if tt in ("client", "fournisseur") else "",
                        "numero": str(get("numero") or "").strip(),
                        "nature": str(get("nature") or "").strip(),
                        "objet": str(get("objet") or "").strip(),
                        "chantier": str(get("chantier") or "").strip(),
                        "date_saisie": _date(get("date_saisie")) or "",
                        "date_facture": _date(get("date_facture")) or "",
                        "date_paiement": _date(get("date_paiement")) or "",
                        "mode_paiement": str(get("mode_paiement") or "").strip(),
                        "num_cheque": str(get("num_cheque") or "").strip(),
                        "sens": sens,
                        "ht": round(ht, 2) if ht is not None else None,
                        "taux": taux,
                        "ttc": round(ttc, 2) if ttc is not None else None,
                        "tva": round(tva, 2) if tva is not None else None,
                        "autoliq": "oui" if _t(get("autoliq")) == "oui" else "non",
                        "km": _nombre(get("km")),
                    }
                )
            # salaire net saisi dans la synthèse du mois (colonnes de droite)
            salaire = None
            for row in lignes_ws[:20]:
                for c, v in enumerate(row):
                    if c >= 16 and _t(v).startswith("salaire net"):
                        salaire = _valeur_a_droite(row, c)
                        break
                if salaire is not None:
                    break
            res["mois"][mois] = {"lignes": lignes, "salaire_net": salaire}
        # synthèse annuelle : trésorerie initiale, TVA restant, remboursements saisis
        syn = next((ws for ws in wb.worksheets if "synthese" in _t(ws.title)), None)
        if syn is not None:
            rows = [list(r) for r in syn.iter_rows(min_row=1, max_row=20, values_only=True)]
            for row in rows[:3]:
                for c, v in enumerate(row):
                    t = _t(v)
                    if t.startswith("tresorerie initiale"):
                        res["tresorerie_initiale"] = _valeur_a_droite(row, c)
                    elif t.startswith("tva restant"):
                        res["tva_reliquat"] = _valeur_a_droite(row, c)
            titres = next((r for r in rows[:4] if any(_t(v).startswith("ca ht") for v in r)), None)
            if titres:
                col = {}
                for c, v in enumerate(titres):
                    t = _t(v)
                    if t.startswith("remboursement de tva"):
                        col["remb_tva"] = c
                    elif t.startswith("remboursement de l'apport"):
                        col["remb_apport"] = c
                    elif t.startswith("paiement de tva"):
                        col["paiement_tva"] = c
                for row in rows:
                    nom = _t(row[0]) if row else ""
                    nom = "aout" if nom.startswith("ao") else nom
                    if nom in FEUILLES:
                        i = FEUILLES.index(nom)
                        mois = f"{a0 if i < 3 else a0 + 1}-{(10 + i if i < 3 else i - 2):02d}"
                        for k, c in col.items():
                            v = _nombre(row[c]) if c < len(row) else None
                            if v:
                                res["mois"].setdefault(mois, {"lignes": [], "salaire_net": None})[k] = v
        return res
    finally:
        wb.close()


def _meme_tiers(a: str, b: str) -> bool:
    ka, kb = cle_nom(a or ""), cle_nom(b or "")
    if not ka or not kb:
        return False
    return ka == kb or (len(ka) >= 4 and ka in kb) or (len(kb) >= 4 and kb in ka) or SequenceMatcher(None, ka, kb).ratio() >= 0.8


def importer(base, donnees: dict) -> dict:
    """Les lignes de l'Excel (vérifiées à l'époque) font foi pour cette année fiscale :
    - une ligne déjà créée (PDF, relevé) qui correspond (même mois, montant TTC, tiers) est complétée
      avec les valeurs de l'Excel ; son PDF et son pointage bancaire sont gardés ;
    - les autres lignes de l'Excel sont ajoutées ;
    - les lignes déjà présentes absentes de l'Excel sont signalées (case jaune) pour vérification.
    Ré-importer le même fichier ne crée pas de doublon."""
    from .service import assurer_exercice

    ex = donnees["exercice"]
    assurer_exercice(base, ex)
    champs_ex = {}
    if donnees.get("tresorerie_initiale") is not None:
        champs_ex["tresorerie_initiale"] = round(donnees["tresorerie_initiale"], 2)
    if donnees.get("tva_reliquat") is not None:
        champs_ex["tva_reliquat"] = round(donnees["tva_reliquat"], 2)
    if champs_ex:
        base.maj_exercice(ex, **champs_ex)
    st = {"ajoutees": 0, "completees": 0, "signalees": 0, "mois": 0}
    for mois, d in sorted(donnees["mois"].items()):
        st["mois"] += 1
        existantes = base.ecritures_mois(mois)
        prises: set[int] = set()
        for l in d["lignes"]:
            cand = None
            for e in existantes:
                if e["id"] in prises:
                    continue
                if (
                    l["ttc"] is not None
                    and e.get("ttc") is not None
                    and abs(e["ttc"] - l["ttc"]) < 0.02
                    and (not l["sens"] or not e.get("sens") or e["sens"] == l["sens"])
                    and (
                        _meme_tiers(e.get("tiers"), l["tiers"]) or (not cle_nom(e.get("tiers") or "") and not cle_nom(l["tiers"]))
                    )
                ):
                    cand = e
                    break
            valeurs = {k: v for k, v in l.items() if k != "mois" and v not in (None, "")}
            if cand:
                prises.add(cand["id"])
                # l'Excel complète la ligne ; le PDF, le pointage et la date de paiement relevée sont gardés
                if cand.get("date_paiement"):
                    valeurs.pop("date_paiement", None)
                valeurs["doutes"] = {}
                valeurs["origine"] = "excel"
                base.maj_ecriture(cand["id"], **valeurs)
                st["completees"] += 1
            else:
                valeurs.update(mois=mois, doutes={}, origine="excel")
                eid = base.ajouter_ecriture(valeurs)
                prises.add(eid)
                st["ajoutees"] += 1
        for e in existantes:
            if e["id"] not in prises and e.get("origine") != "excel":
                dts = dict(e.get("doutes") or {})
                dts["objet"] = "Absente de l'ancien fichier Excel de cette année : doublon ou ligne en trop ?"
                base.maj_ecriture(e["id"], doutes=dts)
                st["signalees"] += 1
        # doublons Excel / PDF de la même facture dont les montants du PDF étaient mal lus
        from .service import fusionner_doublons_excel

        f = fusionner_doublons_excel(base, [mois])
        st["fusionnees"] = st.get("fusionnees", 0) + f
        st["signalees"] -= f
        men = {k: d[k] for k in ("salaire_net", "remb_tva", "remb_apport", "paiement_tva") if d.get(k) is not None}
        if men:
            base.set_mensuel(mois, **men)
    base.commit()
    return st
