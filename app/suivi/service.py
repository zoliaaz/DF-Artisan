"""Analyse du dossier de l'exercice : nouvelles factures, nouveaux relevés."""

from __future__ import annotations

import os
import re

from . import banque, extract, rappro
from . import db as _db
from .db import Base, exercice_de_mois
from .extract import cle_nom, sans_accents


def _categorie_dossier(chemin_relatif: str) -> str | None:
    p = sans_accents(chemin_relatif).lower().replace("\\", "/")
    if "remise" in p:
        return None  # bordereaux de remise : justificatifs seulement
    if "releve" in p:
        return "releve"
    # tout autre PDF (Facture client, Facture fournisseur, Avoir, fichier posé à la racine…) est une facture
    return "facture"


def fichiers_du_dossier(dossier: str):
    for racine, dirs, fichiers in os.walk(dossier):
        dirs.sort()
        for f in sorted(fichiers):
            if f.lower().endswith(".pdf"):
                chemin = os.path.join(racine, f)
                cat = _categorie_dossier(os.path.relpath(chemin, dossier))
                if cat:
                    yield cat, chemin
            elif f.lower().endswith(banque.EXTENSIONS_EXPORT) and not f.startswith("~$"):
                # téléchargement des opérations bancaires (Excel / CSV) : vérifié à l'ouverture
                chemin = os.path.join(racine, f)
                if _categorie_dossier(os.path.relpath(chemin, dossier)):
                    yield "export", chemin


RE_ANNEE = re.compile(r"(20\d\d)\s*[-_ ]\s*(20\d\d)")


RE_ANNEE_SEULE = re.compile(r"(?<!\d)(20\d\d)(?!\d)")


def exercice_du_dossier(nom: str) -> str | None:
    """« 2026-2027 - Facture client et fournisseur » -> « 2026-2027 » (exercice à cheval) ;
    « 2026 - Facture client et fournisseur » -> « 2026 » (exercice sur l'année civile)."""
    m = RE_ANNEE.search(nom)
    if m and int(m.group(2)) == int(m.group(1)) + 1:
        return f"{m.group(1)}-{m.group(2)}" if _db.MOIS_DEBUT != 1 else None
    if _db.MOIS_DEBUT == 1:
        m = RE_ANNEE_SEULE.search(nom)
        if m:
            return m.group(1)
    return None


MOIS_ANALYSE_RAPIDE = 4
RE_DATE_NOM = re.compile(r"(20\d\d)[-_. ](\d\d)(?:[-_. ](\d\d))?(?!\d)")


def date_limite_recente(aujourd_hui=None, nb_mois: int = MOIS_ANALYSE_RAPIDE) -> str:
    """Premier jour du mois, `nb_mois` mois avant aujourd'hui (13/10/2026 -> 2026-06-01)."""
    from datetime import date

    d = aujourd_hui or date.today()
    a, m = d.year, d.month - nb_mois
    while m < 1:
        a, m = a - 1, m + 12
    return f"{a}-{m:02d}-01"


def date_du_fichier(chemin: str) -> str:
    """Date du fichier : celle écrite dans son nom (AAAA-MM-JJ ou AAAA-MM), sinon sa date de modification."""
    m = RE_DATE_NOM.search(os.path.basename(chemin))
    if m and 1 <= int(m.group(2)) <= 12:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3) or '01'}"
    from datetime import date

    try:
        return date.fromtimestamp(os.path.getmtime(chemin)).isoformat()
    except OSError:
        return "9999-12-31"


def dossiers_annees(
    maitre: str, depuis: str = "", seulement: str = "", recent: str | None = None
) -> list[tuple[str, str | None]]:
    """Liste des dossiers à parcourir dans le dossier maître : [(chemin, exercice ou None)].
    Les dossiers d'années antérieures à `depuis` sont laissés de côté."""
    if not maitre or not os.path.isdir(maitre):
        return []
    # le dossier choisi est peut-être directement un dossier d'année
    ex = exercice_du_dossier(os.path.basename(os.path.normpath(maitre)))
    if ex:
        return [(maitre, ex)]
    res = []
    for nom in sorted(os.listdir(maitre)):
        chemin = os.path.join(maitre, nom)
        if not os.path.isdir(chemin):
            continue
        ex = exercice_du_dossier(nom)
        if ex and depuis and ex < depuis:
            continue
        if seulement and ex != seulement:
            continue
        if ex and recent and _db.fin_exercice(ex) < recent:
            continue  # exercice terminé avant la période récente
        res.append((chemin, ex))
    return res


def analyser_dossier(
    base: Base, maitre: str, progression=None, depuis: str = "", seulement: str = "", recent: str | None = None
) -> dict:
    """Parcourt le dossier maître (tous les dossiers « Année - Facture client et fournisseur »)
    et importe les factures et relevés pas encore vus. Renvoie un rapport.
    `recent` (AAAA-MM-JJ) : analyse rapide, seuls les fichiers datés à partir de ce jour sont lus."""
    rapport = {"factures": [], "releves": [], "ignores": 0, "erreurs": [], "hors_exercice": [], "exercices": []}
    if not maitre or not os.path.isdir(maitre):
        rapport["erreurs"].append(f"Dossier introuvable : {maitre}")
        return rapport
    liste = []
    dossiers = dossiers_annees(maitre, depuis, seulement, recent)
    par_dates = None
    if seulement and not dossiers:
        # pas de dossier nommé avec cette année : on prend tout le dossier, filtré sur les dates de l'exercice
        dossiers = dossiers_annees(maitre, depuis, "", None)
        par_dates = (_db.debut_exercice(seulement), _db.fin_exercice(seulement))
        assurer_exercice(base, seulement)
        seulement = ""
    for chemin_annee, ex in dossiers:
        if ex:
            assurer_exercice(base, ex)
            rapport["exercices"].append(ex)
        liste += list(fichiers_du_dossier(chemin_annee))
    # PDF posés directement dans le dossier maître (sous-dossiers « Facture client »… sans année)
    for f in (
        sorted(os.listdir(maitre)) if not (seulement or exercice_du_dossier(os.path.basename(os.path.normpath(maitre)))) else []
    ):
        chemin = os.path.join(maitre, f)
        if os.path.isfile(chemin) and f.lower().endswith(".pdf"):
            cat = _categorie_dossier(f)
            if cat:
                liste.append((cat, chemin))
    if recent:
        liste = [(c, f) for c, f in liste if date_du_fichier(f) >= recent]
    if par_dates:
        liste = [(c, f) for c, f in liste if par_dates[0] <= date_du_fichier(f) <= par_dates[1]]
    rapport["recent"] = recent
    for i, (cat, chemin) in enumerate(liste):
        if progression:
            progression(i, len(liste), os.path.basename(chemin))
        if base.fichier(chemin):
            rapport["ignores"] += 1
            continue
        try:
            emp = extract.empreinte_fichier(chemin)
        except OSError as ex:
            rapport["erreurs"].append(f"{os.path.basename(chemin)} : {ex}")
            continue
        deja = base.fichier_par_empreinte(emp)
        if deja:
            # même fichier déplacé ou renommé : on met simplement le chemin à jour
            base.set_fichier(chemin, emp, deja["statut"], deja["ecriture_id"])
            if deja["ecriture_id"]:
                base.maj_ecriture(deja["ecriture_id"], fichier=chemin)
            rapport["ignores"] += 1
            continue
        try:
            if cat == "facture":
                eid = importer_facture(base, chemin)
                base.set_fichier(chemin, emp, "facture", eid)
                rapport["factures"].append(eid)
            elif cat == "export" and not banque.est_export_banque(chemin):
                base.set_fichier(chemin, emp, "ignore", None)  # autre fichier Excel : laissé de côté
                rapport["ignores"] += 1
            else:
                rid = importer_releve(base, chemin, emp)
                base.set_fichier(chemin, emp, "releve", None)
                rapport["releves"].append(rid)
        except Exception as ex:  # un fichier illisible ne doit pas bloquer les autres
            rapport["erreurs"].append(f"{os.path.basename(chemin)} : {ex}")
    if not base.param("relecture_montants_v1"):
        # lecture améliorée (format « 1,335.20 », tableaux de totaux) : lignes incertaines relues une fois
        rapport["relues"] = relire_montants_incertains(base, progression)
        base.set_param("relecture_montants_v1", "1")
    rapport["fusionnees"] = fusionner_doublons_excel(base)
    rapport["recurrentes"] = generer_recurrences(base)
    # un relevé importé (ex. fichier Excel des 12 derniers mois) : toutes ses opérations sont rapprochées
    rapport["rapprochement"] = rappro.rapprocher(base, None if rapport["releves"] else recent)
    return rapport


def assurer_exercice(base: Base, ex: str):
    """Crée l'exercice s'il n'existe pas ; sa trésorerie initiale reprend la fin de l'exercice précédent."""
    if base.exercice(ex):
        return
    base.creer_exercice(ex, "", None, 0)  # trésorerie initiale : reprise de l'exercice précédent


def dossier_exercice(base: Base, ex: str) -> str | None:
    """Chemin du dossier « Année - Facture client et fournisseur » de l'exercice, s'il existe."""
    maitre = base.param("dossier_maitre")
    for chemin, e in dossiers_annees(maitre):
        if e == ex:
            return chemin
    return None


def importer_facture(base: Base, chemin: str, mois_defaut: str | None = None) -> int:
    clients = [r[0] for r in base.cx.execute("SELECT DISTINCT tiers FROM ecritures WHERE type_tiers='client' AND tiers<>''")]
    e = extract.analyser_facture(chemin, base.tous_tiers(), base.memoire_tiers(), clients, alias=base.alias_tiers())
    if not e.get("mois"):
        e["mois"] = mois_defaut
        e["doutes"]["date_facture"] = "Date non trouvée : ligne placée dans le mois affiché"
    if not e["mois"]:
        from datetime import date

        e["mois"] = date.today().strftime("%Y-%m")
    inverser_jour_mois(e, chemin)
    # (DF artisan) facture client déjà arrivée depuis DF artisan avec ce numéro : le PDF y est simplement rattaché
    if e.get("numero"):
        for x in base.cx.execute("SELECT id, numero, fichier FROM ecritures WHERE origine='dfartisan'").fetchall():
            if not x["fichier"] and cle_nom(x["numero"] or "") == cle_nom(e["numero"]):
                base.maj_ecriture(x["id"], fichier=chemin)
                return x["id"]
    # ligne déjà saisie sans PDF (ancien fichier Excel, saisie à la main) : le PDF y est rattaché
    from .import_excel import _meme_tiers

    if e.get("ttc") is not None and e.get("mois"):
        a, m = int(e["mois"][:4]), int(e["mois"][5:7])
        voisins = [f"{a + (m - 2) // 12}-{(m - 2) % 12 + 1:02d}", e["mois"], f"{a + m // 12}-{m % 12 + 1:02d}"]
        for mo in voisins:
            for x in base.ecritures_mois(mo):
                if (
                    not x.get("fichier")
                    and not x.get("recurrence_id")
                    and x.get("ttc") is not None
                    and abs(x["ttc"] - e["ttc"]) < 0.02
                    and _meme_tiers(x.get("tiers"), e.get("tiers"))
                    and (not x.get("sens") or x["sens"] == e.get("sens"))
                ):
                    champs = {"fichier": chemin}
                    if not x.get("numero") and e.get("numero"):
                        champs["numero"] = e["numero"]
                    if not x.get("date_facture") and e.get("date_facture"):
                        champs["date_facture"] = e["date_facture"]
                    base.maj_ecriture(x["id"], **champs)
                    return x["id"]
    # doublon possible : même tiers + même numéro, ou même tiers + même date + même TTC
    for x in base.toutes_ecritures():
        if cle_nom(x.get("tiers") or "") != cle_nom(e.get("tiers") or ""):
            continue
        if (e.get("numero") and cle_nom(x.get("numero") or "") == cle_nom(e["numero"])) or (
            x.get("date_facture") == e.get("date_facture") and e.get("ttc") and x.get("ttc") == e.get("ttc")
        ):
            e["doutes"]["numero"] = f"Doublon possible avec une ligne de {x.get('mois')}"
            break
    verifier_emplacement(e, chemin)
    if e.get("nature") == "Carburant" and not e.get("numero"):
        e["doutes"].pop("numero", None)
    assurer_exercice(base, exercice_de_mois(e["mois"]))
    # ligne récurrente déjà créée ce mois-ci pour ce tiers : on y rattache le PDF (si même montant)
    for x in base.ecritures_mois(e["mois"]):
        if x.get("recurrence_id") and not x.get("fichier") and cle_nom(x.get("tiers") or "") == cle_nom(e.get("tiers") or ""):
            if e.get("ttc") is not None and x.get("ttc") is not None and abs(x["ttc"] - e["ttc"]) < 0.01:
                champs = {k: v for k, v in e.items() if k not in ("mois",) and v not in (None, "")}
                champs["doutes"] = e["doutes"]
                base.maj_ecriture(x["id"], **champs)
                return x["id"]
            e["doutes"]["ttc"] = (
                f"« {e.get('tiers')} » a déjà une ligne récurrente ce mois-ci "
                f"({x.get('ttc')} €) : doublon possible (facture annuelle ?)"
            )
            break
    return base.ajouter_ecriture(e)


def generer_recurrences(base: Base, jusqu_a: str | None = None, rapport: list | None = None) -> int:
    """Crée les lignes récurrentes (ex. un loyer) pour chaque mois jusqu'au mois en cours.
    Sans montant HT, la ligne est créée sans montant (à compléter). Une ligne supprimée à la main n'est pas recréée.
    `rapport` (liste) reçoit les explications des lignes « oui » qui n'ont rien créé."""
    from datetime import date

    jusqu_a = jusqu_a or date.today().strftime("%Y-%m")
    n = 0
    for r in base.recurrences():
        if (r.get("creer") or "").lower() != "oui" or not r.get("tiers"):
            continue
        debut = r.get("debut") or jusqu_a
        if not re.match(r"^20\d\d-\d\d$", debut):
            if rapport is not None:
                rapport.append("« %s » : date « À partir de » illisible (%s) : écrire AAAA-MM, ex. 2026-10" % (r["tiers"], debut))
            continue
        if debut > jusqu_a and rapport is not None:
            rapport.append("« %s » : commence en %s, après le mois en cours" % (r["tiers"], debut))
        deja_suppr = []
        fin = min(r.get("fin") or jusqu_a, jusqu_a)
        a, m = int(debut[:4]), int(debut[5:7])
        while f"{a}-{m:02d}" <= fin:
            mois = f"{a}-{m:02d}"
            if base.cx.execute("SELECT 1 FROM recurrences_faites WHERE recurrence_id=? AND mois=?", (r["id"], mois)).fetchone():
                if not base.cx.execute("SELECT 1 FROM ecritures WHERE recurrence_id=? AND mois=?", (r["id"], mois)).fetchone():
                    deja_suppr.append(mois)
            else:
                taux = float(r.get("taux") or 0)
                ht = float(r["ht"]) if r.get("ht") is not None else None
                ttc = round(ht * (1 + taux / 100), 2) if ht is not None else None
                jour = min(max(int(r.get("jour") or 1), 1), 28)
                assurer_exercice(base, exercice_de_mois(mois))
                base.ajouter_ecriture(
                    {
                        "mois": mois,
                        "type_tiers": "client" if r.get("sens") == "crédit" else "fournisseur",
                        "sens": r.get("sens") or "débit",
                        "tiers": r["tiers"],
                        "nature": r.get("nature") or "",
                        "objet": r.get("objet") or "",
                        "date_facture": f"{mois}-{jour:02d}",
                        "ht": ht,
                        "taux": taux,
                        "ttc": ttc,
                        "tva": round(ttc - ht, 2) if ht is not None else None,
                        "autoliq": "non",
                        "recurrence_id": r["id"],
                        "doutes": {} if ht is not None else {"ttc": "Ligne récurrente sans montant : à compléter"},
                    }
                )
                base.cx.execute("INSERT INTO recurrences_faites VALUES(?,?)", (r["id"], mois))
                n += 1
            m += 1
            if m > 12:
                a, m = a + 1, 1
        if deja_suppr and rapport is not None:
            rapport.append(
                "« %s » : déjà créée puis supprimée à la main pour %s, pas recréée (clic droit sur la ligne : « Recréer les lignes supprimées »)"
                % (r["tiers"], ", ".join(deja_suppr))
            )
    base.commit()
    return n


def recreer_recurrence(base: Base, rid: int) -> int:
    """Oublie les mois où la ligne récurrente a été supprimée, puis la recrée."""
    base.cx.execute(
        "DELETE FROM recurrences_faites WHERE recurrence_id=? AND mois NOT IN "
        "(SELECT mois FROM ecritures WHERE recurrence_id=?)",
        (rid, rid),
    )
    base.commit()
    return generer_recurrences(base)


MOIS_DOSSIER = {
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


def verifier_emplacement(e: dict, chemin: str):
    """Signale une facture rangée dans le dossier d'une autre année (ou d'un autre mois) que sa date."""
    if not e.get("mois"):
        return
    parts = os.path.normpath(chemin).replace("\\", "/").split("/")[:-1]
    ex_date = exercice_de_mois(e["mois"])
    for part in parts:
        ex = exercice_du_dossier(part)
        if ex and ex != ex_date:
            e["doutes"]["date_facture"] = (
                e["doutes"].get("date_facture", "") + " — " if e["doutes"].get("date_facture") else ""
            ) + f"Fichier rangé dans le dossier {ex}, mais facture datée de l'exercice {ex_date}"
            return
    for part in parts[-2:]:
        mots = re.split(r"[^a-z]+", sans_accents(part).lower())
        mois_dossier = [MOIS_DOSSIER[m] for m in mots if m in MOIS_DOSSIER]
        if len(mois_dossier) == 1 and mois_dossier[0] != int(e["mois"][5:7]):
            e["doutes"]["date_facture"] = (
                e["doutes"].get("date_facture", "") + " — " if e["doutes"].get("date_facture") else ""
            ) + f"Fichier rangé dans le dossier « {part} », mais facture datée d'un autre mois"
            return


def reimporter_supprimes(base: Base) -> int:
    """Les factures dont la ligne a été supprimée à la main seront relues à la prochaine analyse."""
    n = base.cx.execute("DELETE FROM fichiers WHERE statut='supprime'").rowcount
    base.commit()
    return n


def relire_facture(base: Base, eid: int) -> bool:
    """Relit le PDF d'une ligne et remplace les valeurs lues (le pointage bancaire est conservé)."""
    ancien = base.ecriture(eid)
    if not ancien or not ancien.get("fichier") or not os.path.exists(ancien["fichier"]):
        return False
    clients = [
        r[0]
        for r in base.cx.execute("SELECT DISTINCT tiers FROM ecritures WHERE type_tiers='client' AND tiers<>'' AND id<>?", (eid,))
    ]
    e = extract.analyser_facture(ancien["fichier"], base.tous_tiers(), base.memoire_tiers(), clients, alias=base.alias_tiers())
    if not e.get("mois"):
        e["mois"] = ancien["mois"]
    verifier_emplacement(e, ancien["fichier"])
    if e.get("nature") == "Carburant" and not e.get("numero"):
        e["doutes"].pop("numero", None)
    for k in ("date_paiement", "mode_paiement", "num_cheque", "km"):
        if ancien.get(k):
            e[k] = ancien[k]
    if "date_paiement" in (ancien.get("doutes") or {}):
        e["doutes"]["date_paiement"] = ancien["doutes"]["date_paiement"]
    if ancien.get("chantier") and not e.get("chantier"):
        e["chantier"] = ancien["chantier"]
    assurer_exercice(base, exercice_de_mois(e["mois"]))
    champs = {
        k: e.get(k)
        for k in (
            "mois",
            "type_tiers",
            "sens",
            "tiers",
            "numero",
            "date_facture",
            "echeance",
            "ht",
            "tva",
            "ttc",
            "taux",
            "autoliq",
            "objet",
            "chantier",
            "nature",
            "mode_paiement",
            "date_paiement",
            "num_cheque",
            "km",
            "doutes",
        )
    }
    base.maj_ecriture(eid, **champs)
    return True


def _source(fichier: str | None) -> str:
    return "excel" if (fichier or "").lower().endswith(banque.EXTENSIONS_EXPORT) else "pdf"


def operations_deja_presentes(base: Base, ops: list[dict], source: str) -> list[bool]:
    """Pour chaque opération lue, est-elle déjà dans la base (venue d'un autre fichier) ?
    - fichier Excel / relevé PDF : même sens, même montant, date à 3 jours près ;
    - deux fichiers Excel qui se chevauchent : même date, montant, sens et libellé.
    Deux relevés PDF ne se chevauchent jamais : pas de comparaison entre eux.
    Chaque opération existante ne sert qu'une fois (deux achats identiques le même jour restent deux)."""
    from datetime import date as _date

    existantes = []
    for r in base.cx.execute(
        "SELECT o.id, o.date_op, o.montant, o.sens, o.libelle, r.fichier FROM operations o "
        "LEFT JOIN releves r ON r.id = o.releve_id"
    ):
        src = _source(r[5])
        if src == "pdf":
            # PDF / PDF : jamais de chevauchement ; Excel / PDF : réglé par fusionner_avec_excel
            continue
        existantes.append(
            {"id": r[0], "date_op": r[1] or "", "montant": r[2], "sens": r[3], "libelle": r[4] or "", "source": src}
        )
    pris: set[int] = set()
    res = []
    norm = lambda t: re.sub(r"\s+", " ", sans_accents(t or "").lower()).strip()
    for o in ops:
        meilleur = None
        for e in existantes:
            if (
                e["id"] in pris
                or e["sens"] != o["sens"]
                or e["montant"] is None
                or o["montant"] is None
                or abs(e["montant"] - o["montant"]) > 0.005
            ):
                continue
            try:
                ecart = abs((_date.fromisoformat(e["date_op"][:10]) - _date.fromisoformat(o["date_op"][:10])).days)
            except ValueError:
                continue
            if source == "excel" and e["source"] == "excel":
                ok = ecart == 0 and norm(e["libelle"]) == norm(o["libelle"])
            else:
                ok = ecart <= 3
            if ok and (meilleur is None or ecart < meilleur[0]):
                meilleur = (ecart, e["id"])
        if meilleur:
            pris.add(meilleur[1])
        res.append(meilleur is not None)
    return res


def periodes_excel(base: Base, sauf: int | None = None) -> list[tuple[str, str]]:
    """Périodes couvertes par les fichiers Excel de la banque (première → dernière opération)."""
    res = []
    for r in base.cx.execute(
        "SELECT r.id, r.fichier, MIN(o.date_op), MAX(o.date_op) FROM releves r "
        "JOIN operations o ON o.releve_id = r.id GROUP BY r.id"
    ):
        if r[0] != sauf and _source(r[1]) == "excel" and r[2] and r[3]:
            res.append((r[2][:10], r[3][:10]))
    return res


def _norm_lib(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", sans_accents(t or "").lower()).strip()


def _ressemblance(a: str, b: str) -> float:
    from difflib import SequenceMatcher

    a, b = _norm_lib(a), _norm_lib(b)
    if not a or not b:
        return 0.0
    mots_a, mots_b = {w for w in a.split() if len(w) >= 3}, {w for w in b.split() if len(w) >= 3}
    commun = len(mots_a & mots_b) / max(1, min(len(mots_a), len(mots_b)))
    return max(SequenceMatcher(None, a, b).ratio(), commun)


def fusionner_avec_excel(base: Base, rid_excel: int) -> dict:
    """Le fichier Excel vient de la banque : ses montants sont exacts. Sur sa période, les lignes des
    relevés PDF mal lues (montant illisible ou faux) sont remplacées par celles du fichier Excel.
    Les rapprochements déjà faits (✔ validés à la main) sont conservés."""
    from datetime import date as _date

    stats = {"corrigees": 0, "retirees": 0, "communes": 0}
    xops = [dict(o) for o in base.operations(rid_excel)]
    if not xops:
        return stats
    d1, d2 = min(o["date_op"] for o in xops)[:10], max(o["date_op"] for o in xops)[:10]
    pops = []
    for r in base.cx.execute(
        "SELECT o.*, r.fichier FROM operations o JOIN releves r ON r.id = o.releve_id "
        "WHERE substr(o.date_op,1,10) BETWEEN ? AND ?",
        (d1, d2),
    ):
        if _source(r["fichier"]) == "pdf" and r["statut"] != "ignore":
            pops.append(dict(r))
    lies = {r[0] for r in base.cx.execute("SELECT DISTINCT operation_id FROM rapprochements")}

    def jours(a, b):
        try:
            return abs((_date.fromisoformat(a[:10]) - _date.fromisoformat(b[:10])).days)
        except (TypeError, ValueError):
            return 99

    def traitee(o):
        return o["statut"] in ("auto", "valide") or o["id"] in lies

    pris_x: set[int] = set()
    restants = []
    # 1. même sens, même montant (à 3 jours près) : les deux lignes sont la même opération
    for p in pops:
        cands = [
            x
            for x in xops
            if x["id"] not in pris_x
            and x["sens"] == p["sens"]
            and p["montant"] is not None
            and x["montant"] is not None
            and abs(x["montant"] - p["montant"]) < 0.005
            and jours(x["date_op"], p["date_op"]) <= 3
        ]
        if cands:
            x = min(cands, key=lambda x: (jours(x["date_op"], p["date_op"]), -_ressemblance(x["libelle"], p["libelle"])))
            pris_x.add(x["id"])
            _garder_une(base, p, x, traitee)
            stats["communes"] += 1
            continue
        # même montant mais sens inversé : débit lu en crédit (ou l'inverse) sur le PDF scanné
        inv = [
            x
            for x in xops
            if x["id"] not in pris_x
            and p["montant"] is not None
            and x["montant"] is not None
            and x["sens"] != p["sens"]
            and abs(x["montant"] - p["montant"]) < 0.005
            and jours(x["date_op"], p["date_op"]) <= 3
            and (jours(x["date_op"], p["date_op"]) == 0 or _ressemblance(x["libelle"], p["libelle"]) >= 0.35)
        ]
        if inv:
            x = min(inv, key=lambda x: (jours(x["date_op"], p["date_op"]), -_ressemblance(x["libelle"], p["libelle"])))
            pris_x.add(x["id"])
            _garder_une(base, p, x, traitee, corriger=True)
            stats["corrigees"] += 1
        else:
            restants.append(p)
    # 2. ligne PDF mal lue : même jour (ou presque) et libellé ressemblant → valeurs du fichier Excel
    for p in restants:
        cands = []
        for x in xops:
            if x["id"] in pris_x or (p["sens"] and x["sens"] != p["sens"] and p["montant"] is not None):
                continue
            j = jours(x["date_op"], p["date_op"])
            if j > 2:
                continue
            r = _ressemblance(x["libelle"], p["libelle"])
            if r >= (0.35 if j == 0 else 0.55):
                cands.append((j, -r, x))
        meme_jour = [
            x
            for x in xops
            if x["id"] not in pris_x and jours(x["date_op"], p["date_op"]) == 0 and (not p["sens"] or x["sens"] == p["sens"])
        ]
        if not cands and p["montant"] is None and len(meme_jour) == 1:
            cands = [(0, 0, meme_jour[0])]
        if cands:
            cands.sort(key=lambda c: (c[0], c[1]))
            x = cands[0][2]
            pris_x.add(x["id"])
            _garder_une(base, p, x, traitee, corriger=True)
            stats["corrigees"] += 1
        elif not traitee(p):
            # absente du fichier de la banque : lecture parasite du PDF
            base.maj_operation(p["id"], statut="ignore", note="Absente du fichier Excel de la banque (ligne mal lue sur le PDF)")
            stats["retirees"] += 1
        else:
            base.maj_operation(p["id"], doute="Cette opération n'apparaît pas dans le fichier Excel de la banque")
    base.commit()
    return stats


def _garder_une(base: Base, p: dict, x: dict, traitee, corriger: bool = False):
    """p (ligne du PDF) et x (ligne du fichier Excel) sont la même opération : on garde celle du fichier
    Excel (valeurs exactes de la banque) et on lui transfère le pointage de la ligne du PDF.
    Ainsi, retirer plus tard un relevé PDF ne fait jamais disparaître une opération."""
    if traitee(p) and traitee(x):
        base.maj_operation(p["id"], doute="Doublon probable avec une ligne du fichier Excel de la banque")
        return
    if traitee(p):
        changement = p["montant"] is None or abs((p["montant"] or 0) - x["montant"]) >= 0.005 or p["sens"] != x["sens"]
        if changement:
            rappro.annuler(base, p["id"])  # montant / sens corrigé : à rapprocher de nouveau
        else:
            base.cx.execute("UPDATE rapprochements SET operation_id=? WHERE operation_id=?", (x["id"], p["id"]))
            base.cx.execute(
                "UPDATE operations SET statut=?, proposition=?, note=? WHERE id=?",
                (p["statut"], p["proposition"] or "", p.get("note") or "", x["id"]),
            )
    if corriger:
        base.cx.execute("UPDATE operations SET note=? WHERE id=?", ("Remplace une ligne mal lue du relevé PDF", x["id"]))
    base.cx.execute("DELETE FROM rapprochements WHERE operation_id=?", (p["id"],))
    base.cx.execute("DELETE FROM operations WHERE id=?", (p["id"],))


def importer_releve(base: Base, chemin: str, empreinte: str) -> int:
    source = _source(chemin)
    r = banque.lire_export(chemin) if source == "excel" else banque.lire_releve(chemin)
    if source == "pdf":
        # période déjà couverte par un fichier Excel de la banque (montants exacts) : lignes du PDF inutiles
        per = periodes_excel(base)
        avant = len(r["operations"])
        r["operations"] = [o for o in r["operations"] if not any(a <= (o["date_op"] or "")[:10] <= b for a, b in per)]
        if avant - len(r["operations"]):
            r["controle"] = (r["controle"] or "") + (
                f" ; {avant - len(r['operations'])} opération(s) déjà dans " "le fichier Excel de la banque non reprise(s)"
            )
    deja = operations_deja_presentes(base, r["operations"], source)
    n_deja = sum(deja)
    if n_deja:
        r["controle"] = (r["controle"] or "") + (
            f" ; {n_deja} opération(s) déjà présente(s) ("
            + ("autre fichier Excel" if source == "excel" else "fichier Excel")
            + ") non reprise(s)"
        )
    r["operations"] = [o for o, d in zip(r["operations"], deja) if not d]
    cur = base.cx.execute(
        "INSERT INTO releves(fichier, empreinte, date_arrete, solde_initial, solde_final, total_debit,"
        " total_credit, controle) VALUES(?,?,?,?,?,?,?,?)",
        (
            chemin,
            empreinte,
            r["date_arrete"],
            r["solde_initial"],
            r["solde_final"],
            r["total_debit"],
            r["total_credit"],
            r["controle"],
        ),
    )
    rid = cur.lastrowid
    for o in r["operations"]:
        base.cx.execute(
            "INSERT INTO operations(releve_id, date_op, libelle, montant, sens, doute)" " VALUES(?,?,?,?,?,?)",
            (rid, o["date_op"], o["libelle"], o["montant"], o["sens"], o["doute"]),
        )
    base.commit()
    if source == "excel":
        f = fusionner_avec_excel(base, rid)
        if f["corrigees"] or f["retirees"] or f["communes"]:
            ctl = r["controle"] + (f" ; {f['communes']} déjà dans les relevés PDF" if f["communes"] else "")
            if f["corrigees"] or f["retirees"]:
                ctl += f" ; relevés PDF : {f['corrigees']} ligne(s) mal lue(s) corrigée(s)" + (
                    f", {f['retirees']} ligne(s) parasite(s) écartée(s)" if f["retirees"] else ""
                )
            base.cx.execute("UPDATE releves SET controle=? WHERE id=?", (ctl, rid))
            base.commit()
    return rid


def supprimer_releve(base: Base, rid: int):
    rel = base.cx.execute("SELECT fichier FROM releves WHERE id=?", (rid,)).fetchone()
    if rel and _source(rel[0]) == "excel":
        # les lignes des relevés PDF de cette période avaient été remplacées par le fichier Excel :
        # ces relevés PDF seront relus à la prochaine analyse complète
        per = base.cx.execute("SELECT MIN(date_op), MAX(date_op) FROM operations WHERE releve_id=?", (rid,)).fetchone()
        if per and per[0]:
            for r in base.releves():
                if r["id"] != rid and _source(r["fichier"]) == "pdf":
                    d = base.cx.execute(
                        "SELECT MIN(date_op), MAX(date_op) FROM operations WHERE releve_id=?", (r["id"],)
                    ).fetchone()
                    ar = (r["date_arrete"] or "")[:10]
                    if (d and d[0] and d[0][:10] <= per[1][:10] and d[1][:10] >= per[0][:10]) or (
                        per[0][:10] <= ar <= per[1][:10]
                    ):
                        for o in base.operations(r["id"]):
                            rappro.annuler(base, o["id"])
                        base.cx.execute("DELETE FROM operations WHERE releve_id=?", (r["id"],))
                        base.cx.execute("DELETE FROM releves WHERE id=?", (r["id"],))
                        base.cx.execute("DELETE FROM fichiers WHERE chemin=?", (r["fichier"],))
    for o in base.operations(rid):
        rappro.annuler(base, o["id"])
    base.cx.execute("DELETE FROM operations WHERE releve_id=?", (rid,))
    base.cx.execute("DELETE FROM releves WHERE id=?", (rid,))
    if rel:
        base.cx.execute("DELETE FROM fichiers WHERE chemin=?", (rel[0],))
    base.commit()


def exercice_pour_date(d: str) -> str:
    return exercice_de_mois(d[:7])


def importer_fichier_banque(base: Base, chemin: str) -> tuple[int | None, str]:
    """Import manuel d'un relevé (PDF) ou d'un téléchargement Excel/CSV choisi n'importe où.
    Le fichier est seulement lu. Renvoie (id du relevé ou None, message)."""
    emp = extract.empreinte_fichier(chemin)
    deja = base.fichier_par_empreinte(emp) or base.fichier(chemin)
    if deja and deja["statut"] == "releve":
        return None, "Ce fichier a déjà été importé."
    if _source(chemin) == "excel" and not banque.est_export_banque(chemin):
        return None, "Ce fichier ne ressemble pas à une liste d'opérations bancaires (colonnes Date, Libellé, Débit, Crédit)."
    rid = importer_releve(base, chemin, emp)
    base.set_fichier(chemin, emp, "releve", None)
    n = base.cx.execute("SELECT COUNT(*) FROM operations WHERE releve_id=?", (rid,)).fetchone()[0]
    ctl = base.cx.execute("SELECT controle FROM releves WHERE id=?", (rid,)).fetchone()[0] or ""
    return rid, f"{n} nouvelle(s) opération(s) importée(s).\n\n{ctl}"


def migrer_fusion_excel(base: Base):
    """Une seule fois : fichiers Excel importés avant la fusion automatique avec les relevés PDF."""
    if base.param("fusion_excel_v3"):
        return
    lies = {x[0] for x in base.cx.execute("SELECT DISTINCT operation_id FROM rapprochements")}
    for r in base.releves():
        if _source(r["fichier"]) == "excel" and os.path.isfile(r["fichier"] or ""):
            # relecture complète du fichier (l'ancienne version laissait de côté les lignes déjà dans un PDF)
            try:
                lues = banque.lire_export(r["fichier"])["operations"]
            except Exception:
                continue
            for o in base.operations(r["id"]):
                if o["statut"] == "a_traiter" and o["id"] not in lies:
                    base.cx.execute("DELETE FROM operations WHERE id=?", (o["id"],))
            deja = operations_deja_presentes(base, lues, "excel")
            for o, d in zip(lues, deja):
                if not d:
                    base.cx.execute(
                        "INSERT INTO operations(releve_id, date_op, libelle, montant, sens, doute)" " VALUES(?,?,?,?,?,?)",
                        (r["id"], o["date_op"], o["libelle"], o["montant"], o["sens"], ""),
                    )
            base.commit()
            f = fusionner_avec_excel(base, r["id"])
            if f["corrigees"] or f["retirees"]:
                ctl = (r["controle"] or "") + (
                    f" ; relevés PDF : {f['corrigees']} ligne(s) mal lue(s) corrigée(s)"
                    + (f", {f['retirees']} ligne(s) parasite(s) écartée(s)" if f["retirees"] else "")
                )
                base.cx.execute("UPDATE releves SET controle=? WHERE id=?", (ctl, r["id"]))
    base.set_param("fusion_excel_v3", "1")
    base.commit()
    rappro.fusionner_lignes_creees(base)
    rappro.rapprocher(base)  # opérations remises ou corrigées : rapprochées de nouveau


def controle_dossier(base: Base, dossier: str) -> list[dict]:
    """Ce que le logiciel a fait de chaque fichier d'un dossier (pour comprendre un écart de nombre de lignes)."""
    from .db import nom_mois

    res = []
    par_ligne: dict[int, list[str]] = {}
    for racine, dirs, fichiers in os.walk(dossier):
        dirs.sort()
        for f in sorted(fichiers):
            if f.startswith("~$") or not f.lower().endswith((".pdf",) + banque.EXTENSIONS_EXPORT):
                if not f.startswith("~$") and not f.lower().endswith((".ini", ".db", ".lnk")):
                    res.append({"fichier": os.path.join(racine, f), "etat": "Pas un PDF : non lu", "eid": None})
                continue
            chemin = os.path.join(racine, f)
            d = {"fichier": chemin, "eid": None, "etat": ""}
            cat = (
                _categorie_dossier(os.path.relpath(chemin, dossier))
                if "remise" not in sans_accents(os.path.relpath(chemin, dossier)).lower()
                else None
            )
            r = base.fichier(chemin)
            if r is None:
                try:
                    autre = base.fichier_par_empreinte(extract.empreinte_fichier(chemin))
                except OSError:
                    autre = None
                if cat is None:
                    d["etat"] = "Bordereau de remise : non lu (justificatif)"
                elif autre:
                    d["etat"] = f"Même contenu que « {os.path.basename(autre['chemin'])} » : compté une seule fois"
                    d["eid"] = autre["ecriture_id"]
                else:
                    d["etat"] = "Pas encore lu : lancez une « Analyse complète »"
            elif r["statut"] == "supprime":
                d["etat"] = "Ligne supprimée à la main (⚙ Paramètres pour la réimporter)"
            elif r["statut"] == "releve":
                d["etat"] = "Relevé bancaire (onglet Banque)"
            elif r["statut"] == "ignore":
                d["etat"] = "Fichier Excel qui n'est pas une liste d'opérations : ignoré"
            else:
                e = base.ecriture(r["ecriture_id"]) if r["ecriture_id"] else None
                if not e:
                    d["etat"] = "Ligne introuvable (supprimée ?)"
                else:
                    d["eid"] = e["id"]
                    m = e.get("mois") or ""
                    d["etat"] = f"Ligne en {nom_mois(m)} {m[:4]}" if m else "Ligne sans mois"
                    d.update(mois=m, tiers=e.get("tiers"), sens=e.get("sens"), ttc=e.get("ttc"))
                    par_ligne.setdefault(e["id"], []).append(chemin)
            res.append(d)
    for d in res:
        autres = [os.path.basename(x) for x in par_ligne.get(d.get("eid") or -1, []) if x != d["fichier"]]
        if autres and d["etat"].startswith("Ligne en"):
            d["etat"] += f" — même ligne que « {autres[0]} » (contenu identique ou ligne récurrente)"
    return res


def mois_du_dossier(chemin: str) -> str | None:
    """« …\\2024 - Facture…\\Facture Fournisseur\\11 Novembre 2024\\x.pdf » → « 2024-11 »."""
    parts = os.path.normpath(chemin).replace("\\", "/").split("/")[:-1]
    for i in range(len(parts) - 1, max(len(parts) - 3, -1), -1):
        mots = re.split(r"[^a-z0-9]+", sans_accents(parts[i]).lower())
        mois = [MOIS_DOSSIER[m] for m in mots if m in MOIS_DOSSIER]
        if len(mois) != 1:
            continue
        annees = [m for m in mots if re.fullmatch(r"20\d\d", m)]
        if not annees:  # année du dossier parent (« 2024 - Facture client… »)
            for p in reversed(parts[:i]):
                a = re.findall(r"\b(20\d\d)\b", p)
                if a:
                    annees = [a[0]]
                    break
        if annees:
            return f"{annees[0]}-{mois[0]:02d}"
    return None


def ranger_dans_mois(base: Base, eid: int, mois: str):
    """Place la ligne dans le mois voulu (ex. celui du dossier), sans toucher à la date de la facture."""
    e = base.ecriture(eid)
    if not e:
        return
    assurer_exercice(base, exercice_de_mois(mois))
    d = dict(e.get("doutes") or {})
    d.pop("date_facture", None)
    base.maj_ecriture(eid, mois=mois, doutes=d)
    base.commit()


def reimporter_fichier(base: Base, chemin: str) -> int:
    """Relit un fichier précis (ligne supprimée à la main, pas encore lu…) et recrée sa ligne."""
    base.cx.execute("DELETE FROM fichiers WHERE chemin=?", (chemin,))
    emp = extract.empreinte_fichier(chemin)
    base.cx.execute("DELETE FROM fichiers WHERE empreinte=? AND statut='supprime'", (emp,))
    eid = importer_facture(base, chemin)
    base.set_fichier(chemin, emp, "facture", eid)
    return eid


def inverser_jour_mois(e: dict, chemin: str):
    """Nom de fichier avec le jour et le mois inversés (« 2024-05-11 » rangé dans « 11 Novembre 2024 ») :
    si l'inversion tombe sur le mois du dossier, la date est corrigée (et signalée en jaune)."""
    d = e.get("date_facture") or ""
    m_dos = mois_du_dossier(chemin)
    if len(d) < 10 or not m_dos or e.get("mois") == m_dos:
        return
    a, m, j = d[:4], int(d[5:7]), int(d[8:10])
    if j <= 12 and f"{a}-{j:02d}" == m_dos:
        e["date_facture"] = f"{a}-{j:02d}-{m:02d}"
        e["mois"] = m_dos
        e["doutes"]["date_facture"] = (
            f"Jour et mois inversés dans le nom du fichier ? Date lue {d[8:10]}/{d[5:7]}/{a}, "
            f"corrigée en {m:02d}/{j:02d}/{a} (fichier rangé dans « "
            f"{os.path.basename(os.path.dirname(chemin))} »)"
        )


def relire_montants_incertains(base: Base, progression=None) -> int:
    """Une fois, après une amélioration de la lecture (ex. montants au format « 1,335.20 » de Sonepar) :
    les lignes dont les montants étaient « trouvés sans certitude » (jamais corrigées à la main) sont relues.
    Seuls HT / taux / TVA / TTC sont remplacés, et seulement si la nouvelle lecture est sûre."""
    lignes = [
        e
        for e in base.toutes_ecritures()
        if e.get("fichier") and os.path.isfile(e["fichier"]) and "sans certitude" in ((e.get("doutes") or {}).get("ttc") or "")
    ]
    n = 0
    for i, e in enumerate(lignes):
        if progression:
            progression(i, len(lignes), os.path.basename(e["fichier"]))
        try:
            texte = re.sub(r"(?<![\w.,])-\s?(?=\d)", "", extract.texte_pdf(e["fichier"]))  # montants sans signe
            t = extract.chercher_totaux(texte)
        except Exception:
            continue
        if not t or t.get("ttc") is None or (t.get("doutes") or {}).get("ttc"):
            continue
        signe = -1 if (e.get("ttc") or 0) < 0 else 1
        d = dict(e.get("doutes") or {})
        for k in ("ht", "tva", "ttc", "taux"):
            d.pop(k, None)
        base.maj_ecriture(e["id"], ht=signe * t["ht"], tva=signe * t["tva"], ttc=signe * t["ttc"], taux=t.get("taux"), doutes=d)
        n += 1
    return n


def fusionner_lignes(base: Base, garder: int, autre: int) -> int:
    """Deux lignes pour la même facture : on garde les valeurs de `garder` (ex. ligne de l'ancien Excel,
    vérifiée) et on y rattache le PDF et le pointage bancaire de `autre`, qui est supprimée."""
    a, b = base.ecriture(garder), base.ecriture(autre)
    if not a or not b or garder == autre:
        return garder
    champs = {}
    if not a.get("fichier") and b.get("fichier"):
        champs["fichier"] = b["fichier"]
    for k in ("numero", "date_facture", "date_paiement", "mode_paiement", "echeance", "chantier"):
        if not a.get(k) and b.get(k):
            champs[k] = b[k]
    d = dict(a.get("doutes") or {})
    d.pop("objet", None)
    champs["doutes"] = d
    base.maj_ecriture(garder, **champs)
    # pointage bancaire et fichier : transférés sur la ligne gardée
    base.cx.execute("UPDATE OR IGNORE rapprochements SET ecriture_id=? WHERE ecriture_id=?", (garder, autre))
    base.cx.execute("DELETE FROM rapprochements WHERE ecriture_id=?", (autre,))
    base.cx.execute("UPDATE fichiers SET ecriture_id=? WHERE ecriture_id=?", (garder, autre))
    base.cx.execute("DELETE FROM ecritures WHERE id=?", (autre,))
    base.commit()
    return garder


def fusionner_doublons_excel(base: Base, mois_liste: list[str] | None = None) -> int:
    """Ligne reprise d'un ancien Excel (sans PDF) + ligne créée depuis le PDF de la même facture
    (montants mal lus) dans le même mois : même tiers et même n° de facture ou même date → une seule ligne,
    avec les valeurs de l'Excel, le PDF et le pointage."""
    from .import_excel import _meme_tiers

    if mois_liste is None:
        mois_liste = sorted({r[0] for r in base.cx.execute("SELECT DISTINCT mois FROM ecritures WHERE origine='excel'") if r[0]})
    n = 0
    for mois in mois_liste:
        lignes = base.ecritures_mois(mois)
        xls = [e for e in lignes if e.get("origine") == "excel" and not e.get("fichier")]
        pdfs = [e for e in lignes if e.get("origine") != "excel" and e.get("fichier")]
        for x in xls:
            cands = [
                p
                for p in pdfs
                if _meme_tiers(p.get("tiers"), x.get("tiers"))
                and (not x.get("sens") or not p.get("sens") or p["sens"] == x["sens"])
                and (
                    (x.get("numero") and cle_nom(p.get("numero") or "") == cle_nom(x["numero"]))
                    or (x.get("date_facture") and p.get("date_facture") == x["date_facture"])
                )
            ]
            if len(cands) == 1:
                fusionner_lignes(base, x["id"], cands[0]["id"])
                pdfs.remove(cands[0])
                n += 1
    return n


def ligne_du_pdf(base: Base, chemin: str, sauf: int | None = None) -> int | None:
    """Ligne à laquelle ce PDF est déjà rattaché (autre que `sauf`)."""
    try:
        emp = extract.empreinte_fichier(chemin)
    except OSError:
        emp = None
    r = base.fichier(chemin) or (base.fichier_par_empreinte(emp) if emp else None)
    if r and r["ecriture_id"] and r["ecriture_id"] != sauf and base.ecriture(r["ecriture_id"]):
        return r["ecriture_id"]
    x = base.cx.execute("SELECT id FROM ecritures WHERE fichier=? AND id<>?", (chemin, sauf or -1)).fetchone()
    return x[0] if x else None


def associer_pdf(base: Base, eid: int, chemin: str, fusionner: bool = False) -> str | None:
    """Rattache un PDF choisi à la main à une ligne (le fichier n'est ni déplacé ni modifié).
    fusionner=True : la ligne qui avait déjà ce PDF est fusionnée dans celle-ci (valeurs de celle-ci)."""
    emp = extract.empreinte_fichier(chemin)
    autre = ligne_du_pdf(base, chemin, eid)
    if autre and fusionner:
        fusionner_lignes(base, eid, autre)
    base.maj_ecriture(eid, fichier=chemin)
    base.set_fichier(chemin, emp, "facture", eid)
    return None
