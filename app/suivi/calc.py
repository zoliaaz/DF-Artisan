"""Calculs : synthèse mensuelle et annuelle (reprend la logique du fichier Excel, erreurs corrigées)."""

from __future__ import annotations

from .db import Base, exercice_precedent, mois_de_exercice, nom_mois


def r2(x) -> float:
    return round(float(x or 0) + 0.0, 2)


def _n(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def _eq(a, b) -> bool:
    return (a or "").strip().lower() == b.lower()


def est_depense(e: dict) -> bool:
    """Comme dans l'Excel : une ligne au débit est une sortie, une ligne au crédit une entrée
    (un avoir fournisseur au crédit compte donc dans le chiffre d'affaires)."""
    return _eq(e.get("sens"), "débit")


def signe(e: dict) -> int:
    return 1


def synthese_mois(ecritures: list[dict], mensuel: dict, base: Base) -> dict:
    """Indicateurs d'un mois (équivalent des colonnes S→V des feuilles mensuelles).
    Les formules sont modifiables dans ⚙ Paramètres → Formules (voir formules.py)."""
    from .formules import Calcul

    return Calcul(ecritures, mensuel, base).tout()


# libellés affichés dans le panneau « Synthèse mensuelle » (ordre de l'Excel)
LIBELLES_MOIS = [
    ("ca_ht", "Chiffre d'affaires HT"),
    ("ca_ttc", "Chiffre d'affaires TTC"),
    ("marchandises_ht", "Marchandises HT"),
    ("frais_fixe_ht", "Frais fixes HT"),
    ("salaire_brut", "Salaire brut"),
    ("salaire_net", "Salaire net"),
    ("ca_moins_marchandises", "CA − marchandises"),
    ("benefice_ht", "Bénéfice HT"),
    ("benefice_simule", "Bénéfice simulé (salaire net 2000)"),
    ("tva_a_payer", "TVA à payer à l'État"),
    ("ca_autoliquidation", "CA en autoliquidation de TVA"),
    ("carburant_ht", "Carburant HT"),
    ("km", "Total km"),
    ("encre", "Encre d'imprimante"),
    ("fourniture_electrique", "Fourniture électrique"),
    ("cotisations", "Cotisation sociale"),
    ("outillage", "Outillage"),
    ("ordures", "Ordure ménagère"),
    ("comptable", "Comptable"),
    ("banque", "Banque"),
    ("prevoyance", "Prévoyance santé"),
]

# colonnes de la synthèse annuelle (lettre Excel, clé, titre)
COLONNES_ANNUELLES = [
    ("B", "ca_ht", "CA HT"),
    ("C", "fourniture_electrique", "Fourniture électrique"),
    ("D", "marge_brute", "Marge brute (CA − fourniture élec.)"),
    ("E", "marchandises_ht", "Marchandises HT"),
    ("F", "cotisations", "Cotisation sociale"),
    ("G", "frais_fixe_ht", "Frais fixe HT"),
    ("H", "salaire_net", "Salaire net"),
    ("I", "charges_total", "Charges total"),
    ("J", "benefice_ht", "Bénéfice HT (sans salaire)"),
    ("K", "ecart_reference", "Écart / année de référence"),
    ("L", "tresorerie", "Trésorerie"),
    ("M", "carburant_ht", "Carburant HT"),
    ("N", "outillage", "Outillage HT"),
    ("O", "encre", "Encre HT"),
    ("P", "km", "km"),
    ("Q", "ca_autoliquidation", "CA HT autoliquidation"),
    ("R", "salaire_possible", "Salaire net 2000 € possible"),
    ("S", "cotis_annee_suivante", "Cotisation à payer l'année suivante"),
    ("T", "tva_a_payer", "TVA à payer"),
    ("U", "remb_tva", "Remboursement de TVA"),
    ("Z", "paiement_tva", "Paiement de TVA à l'État"),
    ("V", "remb_apport", "Remboursement de l'apport"),
    ("W", "comptable", "Comptable"),
    ("X", "banque", "Banque"),
    ("Y", "prevoyance", "Prévoyance santé"),
]

SOMMABLES = {
    "ca_ht",
    "fourniture_electrique",
    "marge_brute",
    "marchandises_ht",
    "cotisations",
    "frais_fixe_ht",
    "salaire_net",
    "charges_total",
    "benefice_ht",
    "ecart_reference",
    "carburant_ht",
    "outillage",
    "encre",
    "km",
    "ca_autoliquidation",
    "cotis_annee_suivante",
    "tva_a_payer",
    "remb_tva",
    "paiement_tva",
    "remb_apport",
    "comptable",
    "banque",
    "prevoyance",
}
MOYENNABLES = [
    "ca_ht",
    "fourniture_electrique",
    "marge_brute",
    "marchandises_ht",
    "cotisations",
    "frais_fixe_ht",
    "salaire_net",
    "charges_total",
    "benefice_ht",
]


def mois_ecriture(e: dict, base: Base) -> str | None:
    return e.get("mois")


def tresorerie_initiale(base: Base, exercice: str, profondeur: int = 0) -> float:
    """Valeur saisie, sinon trésorerie de fin de l'exercice précédent (calcul en chaîne)."""
    ex = base.exercice(exercice)
    if ex and ex["tresorerie_initiale"] is not None:
        return _n(ex["tresorerie_initiale"])
    prec = exercice_precedent(exercice)
    if profondeur < 15 and base.exercice(prec):
        return synthese_annuelle(base, prec, profondeur + 1)["total"]["tresorerie"]
    return 0.0


def synthese_annuelle(base: Base, exercice: str, profondeur: int = 0) -> dict:
    ex = base.exercice(exercice)
    treso = tresorerie_initiale(base, exercice, profondeur)
    treso_init = treso
    tva_reliquat = _n(ex["tva_reliquat"]) if ex else 0.0
    ref = base.param("exercice_reference")
    hist = base.historique().get(ref, {"benefice": [None] * 12})
    lignes = []
    for i, mois in enumerate(mois_de_exercice(exercice)):
        men = base.mensuel(mois)
        s = synthese_mois(base.ecritures_mois(mois), men, base)
        remb_tva, remb_apport = _n(men.get("remb_tva")), _n(men.get("remb_apport"))
        paiement_tva = _n(men.get("paiement_tva"))
        treso = treso + s["encaissements_ttc"] - s["sorties_ttc"] - remb_apport + remb_tva - paiement_tva
        ref_v = hist["benefice"][i] if (base.ecritures_mois(mois) and ref != exercice) else None
        lig = {
            "mois": mois,
            "nom": nom_mois(mois),
            "ca_ht": s["ca_ht"],
            "fourniture_electrique": s["fourniture_electrique"],
            "marge_brute": s["marge_brute"],
            "marchandises_ht": s["marchandises_ht"],
            "cotisations": s["cotisations"],
            "frais_fixe_ht": s["frais_fixe_ht"],
            "salaire_net": s["salaire_net"],
            "charges_total": s["charges_total"],
            "benefice_ht": s["benefice_ht"],
            "ecart_reference": r2(s["benefice_ht"] - ref_v) if ref_v is not None else None,
            "tresorerie": r2(treso),
            "carburant_ht": s["carburant_ht"],
            "outillage": s["outillage"],
            "encre": s["encre"],
            "km": s["km"],
            "ca_autoliquidation": s["ca_autoliquidation"],
            "salaire_possible": "possible" if s["benefice_simule"] > 0 else "impossible",
            "cotis_annee_suivante": s["cotis_annee_suivante"],
            "tva_a_payer": s["tva_a_payer"],
            "remb_tva": r2(remb_tva),
            "remb_apport": r2(remb_apport),
            "paiement_tva": r2(paiement_tva),
            "comptable": s["comptable"],
            "banque": s["banque"],
            "prevoyance": s["prevoyance"],
            "_vide": not base.ecritures_mois(mois),
        }
        lignes.append(lig)
    total = {k: r2(sum(_n(l[k]) for l in lignes if l[k] is not None)) for k in SOMMABLES}
    total["tresorerie"] = lignes[-1]["tresorerie"] if lignes else r2(treso)
    # TVA restant à payer : TVA de l'année + reliquat + remboursements reçus − paiements faits à l'État
    total["tva_a_payer"] = r2(total["tva_a_payer"] + tva_reliquat + total["remb_tva"] - total["paiement_tva"])
    moyenne = {}
    for k in MOYENNABLES:
        vals = [l[k] for l in lignes if l[k]]
        moyenne[k] = r2(sum(vals) / len(vals)) if vals else 0.0
    return {
        "lignes": lignes,
        "total": total,
        "moyenne": moyenne,
        "benefice_sans_salaire": r2(total["benefice_ht"] - total["salaire_net"]),
        "tresorerie_initiale": treso_init,
        "tva_reliquat": tva_reliquat,
        "reference": ref,
    }


def comparaison(base: Base, exercice: str) -> dict:
    """Tableau de comparaison avec les années précédentes (marge brute, CA, bénéfices mensuels)."""
    hist = base.historique()
    syn = synthese_annuelle(base, exercice)
    annees = sorted(set(hist) | {exercice})
    res = {}
    for a in annees:
        if a == exercice:
            res[a] = {
                "marge_brute": syn["total"]["marge_brute"],
                "ca": syn["total"]["ca_ht"],
                "benefice": [l["benefice_ht"] for l in syn["lignes"]],
                "courant": True,
            }
        else:
            h = hist[a]
            res[a] = {"marge_brute": h["marge_brute"], "ca": h["ca"], "benefice": h["benefice"], "courant": False}
        d = res[a]
        d["pct_mb"] = (d["marge_brute"] / d["ca"]) if d["ca"] else None
        vals = [v for v in d["benefice"] if v is not None]
        d["total_benefice"] = r2(sum(vals)) if vals else None
    return res


def cloturer_exercice(base: Base, exercice: str):
    """Enregistre les chiffres de l'exercice dans l'historique (pour les comparaisons futures)."""
    syn = synthese_annuelle(base, exercice)
    base.set_historique(exercice, "marge_brute", 0, syn["total"]["marge_brute"])
    base.set_historique(exercice, "ca", 0, syn["total"]["ca_ht"])
    for i, l in enumerate(syn["lignes"]):
        base.set_historique(exercice, "benefice", i + 1, l["benefice_ht"])
