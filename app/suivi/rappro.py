"""Rapprochement automatique / semi-automatique entre relevé bancaire et factures."""

from __future__ import annotations

import json
import re
from datetime import date

from .banque import mode_depuis_libelle
from .db import Base
from .extract import cle_nom, sans_accents
from difflib import SequenceMatcher
from functools import lru_cache

FENETRE_AVANT = 130  # jours : une facture peut être payée jusqu'à ~4 mois après (45 j fin de mois…)
FENETRE_APRES = 7  # jours : paiement CB enregistré avant la date de facture


def _d(s: str | None) -> date | None:
    try:
        return date.fromisoformat(s[:10]) if s else None
    except ValueError:
        return None


def _jours(op_date: str, e: dict) -> int | None:
    a, b = _d(op_date), _d(e.get("date_facture"))
    return (a - b).days if a and b else None


def _dans_fenetre(op_date: str, e: dict) -> bool:
    j = _jours(op_date, e)
    return j is None or -FENETRE_APRES <= j <= FENETRE_AVANT


def _mots(s: str) -> list[str]:
    return [w for w in re.split(r"[^a-z0-9]+", sans_accents(s).lower()) if len(w) >= 4]


@lru_cache(maxsize=200_000)
def indice_nom(libelle: str, tiers: str) -> float:
    """0 → 1 : le nom du tiers apparaît-il dans le libellé (tolérant aux erreurs de lecture) ?"""
    lib = cle_nom(libelle)
    k = cle_nom(tiers)
    if len(k) >= 4 and k in lib:
        return 1.0
    meilleur = 0.0
    mots_t = _mots(tiers)
    for w in _mots(libelle):
        for t in mots_t:
            if t in ("monsieur", "madame", "societe", "france"):
                continue
            meilleur = max(meilleur, SequenceMatcher(None, w, t).ratio())
    return meilleur


def references(libelle: str) -> list[str]:
    return sorted({"FAC" + m for m in re.findall(r"FAC\s?(\d{2,5})", libelle.upper())})


def sous_ensemble(cibles: list[dict], montant: float, max_n: int = 22) -> list[dict] | None:
    """Trouve des écritures dont la somme TTC = montant (programmation dynamique au centime)."""
    cibles = [e for e in cibles if e.get("ttc")][:max_n]
    obj = round(montant * 100)
    atteint = {0: []}
    marge = sum(-round(e["ttc"] * 100) for e in cibles if e["ttc"] < 0)  # avoirs (montants négatifs)
    for idx, e in enumerate(cibles):
        v = round(e["ttc"] * 100)
        if v == 0:
            continue
        nouveaux = {}
        for s, chemin in atteint.items():
            t = s + v
            if t <= obj + 1 + marge and t not in atteint and t not in nouveaux:
                nouveaux[t] = chemin + [idx]
        atteint.update(nouveaux)
        for t in (obj, obj - 1, obj + 1):
            if t in atteint and atteint[t]:
                return [cibles[i] for i in atteint[t]]
    return None


def regle_pour(libelle: str, regles: list[dict]) -> dict | None:
    t = sans_accents(libelle).lower()
    for r in sorted(regles, key=lambda r: -len(r["motif"])):
        if sans_accents(r["motif"]).lower() in t:
            return r
    return None


def proposer(
    op: dict,
    libres: list[dict],
    regles: list[dict],
    tiers_connus: list[str],
    partiels: list[dict] | None = None,
    deja_paye: dict | None = None,
) -> dict | None:
    """Renvoie une proposition {type, ecritures|ecriture, confiance, raison}."""
    if op.get("montant") is None:
        return None
    mt = op["montant"]
    meme_sens = [e for e in libres if (e.get("sens") or "") == op["sens"] and e.get("ttc")]
    # avoir fournisseur remboursé (crédit sur le relevé) / avoir client remboursé (débit)
    # avoirs (au crédit pour un fournisseur) : ils se déduisent d'un prélèvement groupé
    type_avoir = "fournisseur" if op["sens"] == "débit" else "client"
    avoirs_deduits = [
        dict(e, ttc=-e["ttc"])
        for e in libres
        if (e.get("sens") or "") != op["sens"] and (e.get("type_tiers") or "") == type_avoir and e.get("ttc")
    ]
    lib = op["libelle"] or ""

    # règle apprise / connue qui lie un libellé à un tiers (ex : « effets relevé » → Sonépar)
    regle = regle_pour(lib, regles)
    tiers_regle = regle["tiers"] if regle and regle.get("tiers") else None

    # 1. référence de facture dans le libellé (virements clients : FAC148…)
    refs = references(lib)
    if refs:
        trouv = [e for e in meme_sens if cle_nom(e.get("numero") or "") in {cle_nom(r) for r in refs}]
        if trouv:
            tot = round(sum(e["ttc"] for e in trouv), 2)
            conf = "forte" if abs(tot - mt) < 0.015 else "faible"
            return {
                "type": "lier",
                "ecritures": [e["id"] for e in trouv],
                "confiance": conf,
                "raison": f"Référence {', '.join(refs)} dans le libellé"
                + ("" if conf == "forte" else f" (montant {tot:.2f} ≠ {mt:.2f})"),
            }

    def score_nom(e):
        s = indice_nom(lib, e.get("tiers") or "")
        if tiers_regle and cle_nom(tiers_regle) == cle_nom(e.get("tiers") or ""):
            s = max(s, 0.95)
        return s

    # 1b. opération sans facture (URSSAF…) : ligne déjà saisie à la main dans le mois, même montant
    if regle and regle.get("action") == "creer" and regle.get("tiers"):
        mois_op = (op.get("date_op") or "")[:7]
        kr = cle_nom(regle["tiers"])

        def du_tiers(e):
            ke = cle_nom(e.get("tiers") or "")
            return bool(ke) and (ke == kr or (len(kr) >= 4 and kr in ke) or (len(ke) >= 4 and ke in kr))

        sures = [
            e
            for e in meme_sens
            if abs(e["ttc"] - mt) < 0.005 and (e.get("mois") or "") == mois_op and (du_tiers(e) or score_nom(e) >= 0.75)
        ]
        if sures:
            e = sures[0]
            return {
                "type": "lier",
                "ecritures": [e["id"]],
                "confiance": "forte",
                "raison": f"Ligne « {e.get('tiers')} » du mois, même montant ({mt:.2f})",
            }
        # ligne du mois pour ce tiers (PDF justificatif…) sans montant ou avec un autre montant :
        # pour ces opérations, c'est la banque qui fait foi → la ligne prend le montant du relevé
        autres = [
            e for e in libres if (e.get("mois") or "") == mois_op and (e.get("sens") or op["sens"]) == op["sens"] and du_tiers(e)
        ]
        if autres:
            autres.sort(key=lambda e: (e.get("ttc") is not None, abs(_jours(op["date_op"], e) or 0)))
            e = autres[0]
            return {
                "type": "lier",
                "ecritures": [e["id"]],
                "confiance": "forte",
                "fixer_montant": True,
                "raison": f"Ligne « {e.get('tiers')} » du mois : montant pris sur le relevé ({mt:.2f})",
            }

    # 2. montant identique
    egaux = [e for e in meme_sens if abs(e["ttc"] - mt) < 0.005 and _dans_fenetre(op["date_op"], e)]
    if egaux:
        egaux.sort(key=lambda e: (-score_nom(e), abs(_jours(op["date_op"], e) or 0)))
        best = egaux[0]
        sn = score_nom(best)
        if sn >= 0.75:
            conf = "forte"
        elif len(egaux) == 1:
            conf = "moyenne"
        else:
            conf = "faible"
        return {
            "type": "lier",
            "ecritures": [best["id"]],
            "confiance": conf,
            "raison": f"Même montant ({mt:.2f})"
            + (
                f", nom « {best.get('tiers')} » reconnu"
                if sn >= 0.75
                else ("" if len(egaux) == 1 else f", {len(egaux)} factures possibles")
            ),
        }

    # 3. plusieurs factures d'un même tiers (Amazon, prélèvement Sonépar, remise de chèques…)
    groupes: dict[str, list[dict]] = {}
    for e in meme_sens + avoirs_deduits:
        if _dans_fenetre(op["date_op"], e) and (_jours(op["date_op"], e) or 0) >= -FENETRE_APRES:
            groupes.setdefault(cle_nom(e.get("tiers") or "?"), []).append(e)
    essais = []
    for k, grp in groupes.items():
        sn = max(score_nom(e) for e in grp)
        essais.append((sn, k, grp))
    essais.sort(key=lambda x: -x[0])
    for sn, k, grp in essais:
        if sn < 0.75:
            continue
        grp.sort(key=lambda e: e.get("date_facture") or "", reverse=True)
        sol = sous_ensemble(grp, mt)
        if sol and len(sol) > 1:
            n_av = sum(1 for e in sol if e["ttc"] < 0)
            return {
                "type": "lier",
                "ecritures": [e["id"] for e in sol],
                "confiance": "moyenne",
                "raison": f"{len(sol) - n_av} facture(s) {sol[0].get('tiers')}"
                + (f" moins {n_av} avoir(s)" if n_av else "")
                + f" : total = {mt:.2f}",
            }
    # 3b. paiement en plusieurs fois d'une même facture (ex. cotisation Capeb prélevée 3-4 fois par an)
    est_prelevement = bool(re.search(r"\b(prlv|priv|prelev\w*|effets?)\b", sans_accents(lib).lower()[:30]))
    if not tiers_regle and partiels and est_prelevement:
        noms = {}
        for e in partiels:
            if e.get("fichier") and (e.get("sens") or "") == op["sens"] and e.get("tiers"):
                noms.setdefault(e["tiers"], indice_nom(lib, e["tiers"]))
        if noms:
            meilleur = max(noms, key=noms.get)
            if noms[meilleur] >= 0.8:
                tiers_regle = meilleur
                regle = regle or {"motif": meilleur, "tiers": meilleur, "action": "lier"}
    if tiers_regle and partiels:
        deja_paye = deja_paye or {}
        cands = []
        for e in partiels:
            ke, kr, km = cle_nom(e.get("tiers") or ""), cle_nom(tiers_regle), cle_nom(regle["motif"])
            meme = ke and (ke == kr or ke in kr or kr in ke or (len(km) >= 4 and km in ke))
            if not meme or (e.get("sens") or "") != op["sens"]:
                continue
            j = _jours(op["date_op"], e)
            if j is None or not (-45 <= j <= 400):
                continue
            reste = round((e.get("ttc") or 0) - deja_paye.get(e["id"], 0), 2)
            if reste >= mt - 0.01 and (e.get("ttc") or 0) > mt + 0.01:
                cands.append((abs(j), e, reste))
        if cands:
            cands.sort(key=lambda x: x[0])
            _, e, reste = cands[0]
            return {
                "type": "lier",
                "ecritures": [e["id"]],
                "confiance": "moyenne",
                "partiel": True,
                "raison": f"Paiement partiel de la facture {e.get('tiers')} {e.get('numero') or ''} "
                f"({e.get('ttc'):.2f} €) — reste {reste - mt:.2f} € après ce prélèvement",
            }
    remise = re.search(r"remise|rem\.? ?chq|cheque", sans_accents(lib).lower())
    if remise and op["sens"] == "crédit":
        clients = [e for e in meme_sens if (e.get("mode_paiement") in ("", None, "Chèque")) and _dans_fenetre(op["date_op"], e)]
        clients.sort(key=lambda e: e.get("date_facture") or "", reverse=True)
        sol = sous_ensemble(clients, mt)
        if sol:
            return {
                "type": "lier",
                "ecritures": [e["id"] for e in sol],
                "confiance": "moyenne",
                "raison": f"Remise de chèques : {len(sol)} facture(s) client dont la somme = {mt:.2f}",
            }

    # 4. règle : écriture sans facture (URSSAF, Free, banque…), salaire, apport
    if regle:
        if regle["action"] == "salaire":
            return {"type": "salaire", "confiance": "forte", "raison": "Virement vers le compte personnel (salaire)"}
        if regle["action"] in VALEURS_MOIS and regle["action"] != "salaire":
            return {"type": regle["action"], "confiance": "forte", "raison": LIBELLES_VALEURS_MOIS[regle["action"]]}
        if regle["action"] == "apport":
            return {"type": "ignorer", "confiance": "forte", "raison": "Apport personnel (pas une facture)"}
        if regle["action"] == "ignorer":
            return {"type": "ignorer", "confiance": "forte", "raison": f"Règle « {regle['motif']} »"}
        if regle["action"] == "creer":
            return {
                "type": "creer",
                "confiance": "moyenne",
                "ecriture": {"tiers": regle["tiers"], "nature": regle["nature"], "objet": regle["objet"]},
                "raison": f"Opération récurrente « {regle['motif']} » sans facture : ligne créée",
            }
    return None


def appliquer(base: Base, op: dict, prop: dict, statut: str = "auto"):
    """Applique une proposition : lie les factures, crée la ligne, ou met à jour le salaire."""
    oid = op["id"]
    mode = mode_depuis_libelle(op["libelle"] or "")
    doute = None if prop.get("confiance") == "forte" else f"Rapprochement à vérifier : {prop.get('raison', '')}"
    if prop["type"] == "lier":
        for eid in prop["ecritures"]:
            e = base.ecriture(eid)
            if not e:
                continue
            if prop.get("fixer_montant"):
                fixer_montant(base, e, op)
                e = base.ecriture(eid)
            base.cx.execute("INSERT OR IGNORE INTO rapprochements VALUES(?,?)", (oid, eid))
            doutes = dict(e.get("doutes") or {})
            if doute:
                doutes["date_paiement"] = doute
            else:
                doutes.pop("date_paiement", None)
            champs = {"date_paiement": op["date_op"], "doutes": doutes}
            if mode and not e.get("mode_paiement"):
                champs["mode_paiement"] = mode
            base.maj_ecriture(eid, **champs)
    elif prop["type"] == "creer":
        ec = prop["ecriture"]
        # taux de TVA : celui de la dernière écriture du même tiers, sinon 0
        der = base.cx.execute(
            "SELECT taux FROM ecritures WHERE lower(tiers)=lower(?) AND taux IS NOT NULL " "ORDER BY date_facture DESC LIMIT 1",
            (ec.get("tiers") or "",),
        ).fetchone()
        taux = float(der[0]) if der and der[0] is not None else 0.0
        ttc = op["montant"]
        ht = round(ttc / (1 + taux / 100), 2)
        e = {
            "mois": op["date_op"][:7],
            "type_tiers": "fournisseur" if op["sens"] == "débit" else "client",
            "tiers": ec.get("tiers") or "",
            "nature": ec.get("nature") or "",
            "objet": ec.get("objet") or "",
            "date_facture": op["date_op"],
            "date_paiement": op["date_op"],
            "mode_paiement": mode or "",
            "sens": op["sens"],
            "ht": ht,
            "taux": taux,
            "ttc": ttc,
            "tva": round(ttc - ht, 2),
            "autoliq": "non",
            "numero": "",
            "doutes": (
                {}
                if der or "cotis" in (ec.get("nature") or "").lower()
                else {"ht": f"Ligne créée depuis le relevé (pas de facture) — TVA {taux:g} % " "à vérifier"}
            ),
        }
        from .db import exercice_de_mois
        from .service import assurer_exercice

        assurer_exercice(base, exercice_de_mois(e["mois"]))
        eid = base.ajouter_ecriture(e)
        base.cx.execute("INSERT OR IGNORE INTO rapprochements VALUES(?,?)", (oid, eid))
        prop = dict(prop, ecritures=[eid])
    elif prop["type"] in VALEURS_MOIS:
        mois = op["date_op"][:7]
        # recalcul : somme de toutes les opérations de ce type du mois (salaire, paiement de TVA…)
        base.maj_operation(oid, proposition=json.dumps(prop, ensure_ascii=False), statut=statut)
        recalculer_valeur_mois(base, mois, prop["type"])
        base.commit()
        return
    base.maj_operation(
        oid, proposition=json.dumps(prop, ensure_ascii=False), statut="ignore" if prop["type"] == "ignorer" else statut
    )
    base.commit()


def fixer_montant(base: Base, e: dict, op: dict):
    """La ligne prend le montant de l'opération bancaire (URSSAF… : la banque fait foi)."""
    taux = float(e.get("taux") or 0)
    ttc = op["montant"]
    ht = round(ttc / (1 + taux / 100), 2)
    d = dict(e.get("doutes") or {})
    for k in ("ht", "ttc", "tva", "taux"):
        d.pop(k, None)
    base.maj_ecriture(e["id"], ht=ht, ttc=ttc, tva=round(ttc - ht, 2), taux=taux, sens=op["sens"], doutes=d)


# opérations sans facture qui remplissent une « valeur saisie à la main » du mois
VALEURS_MOIS = {"salaire": "salaire_net", "paiement_tva": "paiement_tva", "remb_tva": "remb_tva", "remb_apport": "remb_apport"}
LIBELLES_VALEURS_MOIS = {
    "salaire": "Salaire (virement vers le compte personnel)",
    "paiement_tva": "Paiement de TVA à l'État",
    "remb_tva": "Remboursement de TVA par l'État",
    "remb_apport": "Remboursement de l'apport",
}


def recalculer_valeur_mois(base: Base, mois: str, type_: str, vider: bool = False):
    """« Valeur saisie » du mois = somme des opérations de ce type (salaire, paiement / remboursement de TVA, apport)."""
    if type_ == "salaire":
        return recalculer_salaire(base, mois, vider)
    tot, trouve = 0.0, False
    for o in base.operations():
        if (o["date_op"] or "")[:7] != mois or o["statut"] not in ("auto", "valide"):
            continue
        try:
            p = json.loads(o["proposition"] or "{}")
        except ValueError:
            continue
        if p.get("type") == type_:
            tot += o["montant"] or 0
            trouve = True
    if trouve or vider:
        base.set_mensuel(mois, **{VALEURS_MOIS[type_]: round(tot, 2) if trouve else None})


def recalculer_salaire(base: Base, mois: str, vider: bool = False):
    tot = 0.0
    trouve = False
    for o in base.operations():
        if (o["date_op"] or "")[:7] != mois or o["statut"] not in ("auto", "valide"):
            continue
        try:
            p = json.loads(o["proposition"] or "{}")
        except ValueError:
            continue
        if p.get("type") == "salaire":
            tot += o["montant"] or 0
            trouve = True
    if trouve or vider:
        base.set_mensuel(mois, salaire_net=round(tot, 2) if trouve else None)


def annuler(base: Base, oid: int):
    """Défait le rapprochement d'une opération (les lignes créées automatiquement sont supprimées)."""
    op = base.operation(oid)
    if not op:
        return
    try:
        prop = json.loads(op["proposition"] or "{}")
    except ValueError:
        prop = {}
    for eid in base.rapprochements_operation(oid):
        e = base.ecriture(eid)
        if not e:
            continue
        if prop.get("type") == "creer" and eid in prop.get("ecritures", []):
            base.supprimer_ecriture(eid)
            continue
        autres = base.cx.execute("SELECT 1 FROM rapprochements WHERE ecriture_id=? AND operation_id<>?", (eid, oid)).fetchone()
        if autres:  # paiement en plusieurs fois : les autres prélèvements restent pointés
            continue
        d = dict(e.get("doutes") or {})
        d.pop("date_paiement", None)
        base.maj_ecriture(eid, date_paiement="", doutes=d)
    base.cx.execute("DELETE FROM rapprochements WHERE operation_id=?", (oid,))
    base.maj_operation(oid, statut="a_traiter", proposition="")
    if prop.get("type") in VALEURS_MOIS:
        recalculer_valeur_mois(base, (op["date_op"] or "")[:7], prop["type"], vider=True)
    base.commit()


def lier_manuellement(base: Base, oid: int, ecriture_ids: list[int], apprendre: bool = True):
    op = base.operation(oid)
    annuler(base, oid)
    op = base.operation(oid)
    prop = {"type": "lier", "ecritures": ecriture_ids, "confiance": "forte", "raison": "Choix manuel"}
    appliquer(base, op, prop, statut="valide")
    if apprendre and ecriture_ids:
        e = base.ecriture(ecriture_ids[0])
        regle = regle_pour(op["libelle"] or "", base.regles_banque())
        if regle and regle["action"] == "creer" and e and e.get("fichier"):
            base.ajouter_regle_banque(regle["motif"], e.get("tiers") or regle["tiers"], regle["nature"], regle["objet"], "lier")
        motif = motif_libelle(op["libelle"] or "")
        if e and motif and e.get("tiers") and indice_nom(op["libelle"], e["tiers"]) < 0.75:
            base.ajouter_regle_banque(motif, e["tiers"], e.get("nature") or "", e.get("objet") or "", "lier")


def motif_libelle(lib: str) -> str:
    """Partie stable d'un libellé (sans numéros, dates…) pour apprendre une règle."""
    t = sans_accents(lib).lower()
    t = re.sub(r"^(carte|prlv|priv|prelevement|virement|vir|effets)\W*(x\d+)?\W*", lambda m: m.group(1) + " ", t)
    mots = [w for w in re.split(r"[^a-z']+", t) if len(w) >= 3][:3]
    return " ".join(mots)


def fusionner_lignes_creees(base: Base) -> int:
    """Une ligne créée depuis le relevé (sans facture) fait doublon avec une facture PDF du même tiers
    et du même montant (ex. prix saisi à la main ensuite) : on supprime la ligne créée et on relie
    l'opération bancaire à la facture."""
    n = 0
    deja = base.ecritures_rapprochees()
    # factures PDF, et lignes saisies à la main (même tiers, même mois) : ex. URSSAF tapée dans le mois
    factures = [e for e in base.toutes_ecritures() if (e.get("ttc") or e.get("fichier")) and e["id"] not in deja]
    for o in base.operations():
        if o["statut"] not in ("auto", "valide"):
            continue
        try:
            p = json.loads(o["proposition"] or "{}")
        except ValueError:
            continue
        if p.get("type") != "creer":
            continue
        for eid in base.rapprochements_operation(o["id"]):
            cree = base.ecriture(eid)
            if not cree or cree.get("fichier"):
                continue
            for f in factures:
                ka, kb = cle_nom(f.get("tiers") or ""), cle_nom(cree.get("tiers") or "")
                meme_tiers = bool(ka) and (ka == kb or (len(kb) >= 4 and kb in ka) or (len(ka) >= 4 and ka in kb))
                if not f.get("fichier") and not (meme_tiers and f.get("mois") == cree.get("mois")):
                    continue
                meme_mois_pdf = (
                    meme_tiers
                    and f.get("fichier")
                    and f.get("mois") == cree.get("mois")
                    and (f.get("sens") or o["sens"]) == o["sens"]
                )
                if meme_mois_pdf or (
                    abs((f["ttc"] or 0) - (o["montant"] or 0)) < 0.005
                    and (f.get("sens") or "") == o["sens"]
                    and _dans_fenetre(o["date_op"], f)
                    and (meme_tiers or indice_nom(o["libelle"] or "", f.get("tiers") or "") >= 0.75)
                ):
                    if meme_mois_pdf and abs((f.get("ttc") or 0) - (o["montant"] or 0)) >= 0.005:
                        fixer_montant(base, f, o)
                    annuler(base, o["id"])  # supprime la ligne créée
                    appliquer(
                        base,
                        base.operation(o["id"]),
                        {
                            "type": "lier",
                            "ecritures": [f["id"]],
                            "confiance": "forte",
                            "raison": ("Facture PDF retrouvée" if f.get("fichier") else "Ligne saisie dans le mois")
                            + " (la ligne créée depuis le relevé a été retirée)",
                        },
                    )
                    factures.remove(f)
                    n += 1
                    break
    return n


def releves_fiables(base: Base) -> set[int]:
    """Relevés dont les montants sont sûrs : fichiers Excel de la banque, relevés PDF aux totaux justes."""
    res = set()
    for r in base.cx.execute("SELECT id, fichier, controle FROM releves"):
        f, c = (r[1] or "").lower(), (r[2] or "")
        if f.endswith((".xlsx", ".xlsm", ".csv")) or c.startswith("OK"):
            res.add(r[0])
    return res


def rapprocher(base: Base, depuis: str | None = None, plage: tuple[str, str] | None = None) -> dict:
    """Passe sur toutes les opérations non traitées et applique les propositions.
    `depuis` (AAAA-MM-JJ) : seulement les opérations à partir de cette date (analyse rapide).
    `plage` (début, fin) : seulement les opérations de cette période (relance après une saisie).
    stats["mois"] : mois dont des lignes ont changé (pour ne rafraîchir que ceux-là)."""
    regles = base.regles_banque()
    tiers_connus = base.tous_tiers()
    deja = base.ecritures_rapprochees()
    toutes = base.toutes_ecritures()
    libres = [e for e in toutes if e["id"] not in deja and not e.get("date_paiement")]
    deja_paye: dict = {}
    for r in base.cx.execute(
        "SELECT r.ecriture_id, o.montant FROM rapprochements r " "JOIN operations o ON o.id = r.operation_id"
    ):
        deja_paye[r[0]] = round(deja_paye.get(r[0], 0) + (r[1] or 0), 2)
    ops = [
        o
        for o in base.operations()
        if o["statut"] == "a_traiter"
        and not (depuis and (o.get("date_op") or "9999") < depuis)
        and not (plage and not (plage[0] <= (o.get("date_op") or "") <= plage[1]))
    ]
    stats = {"lies": 0, "crees": 0, "salaire": 0, "ignores": 0, "restants": 0, "mois": set()}
    mois_de = {e["id"]: e.get("mois") for e in toutes}
    # d'abord les propositions les plus sûres
    props = []
    fiables = releves_fiables(base)
    for o in sorted(ops, key=lambda o: o["date_op"] or ""):
        p = proposer(o, libres, regles, tiers_connus, toutes, deja_paye)
        if p and p["type"] == "creer" and o["releve_id"] in fiables and not o.get("doute"):
            # URSSAF, frais… : règle connue + montant sûr (fichier Excel ou relevé aux totaux justes)
            p["confiance"] = "forte"
        if p and p.get("partiel"):
            eid = p["ecritures"][0]
            deja_paye[eid] = round(deja_paye.get(eid, 0) + o["montant"], 2)
        props.append((o, p))
    ordre = {"forte": 0, "moyenne": 1, "faible": 2}
    props.sort(key=lambda x: 9 if x[1] is None else ordre.get(x[1]["confiance"], 3))
    pris: set[int] = set()
    for o, p in props:
        if p and p["type"] == "lier" and not p.get("partiel"):
            if set(p["ecritures"]) & pris:
                restant = [e for e in libres if e["id"] not in pris]
                p = proposer(o, restant, regles, tiers_connus)
                if p and p["type"] == "lier" and set(p["ecritures"]) & pris:
                    p = None
        if p is None or p["type"] == "attente":
            if p:
                txt = json.dumps(p, ensure_ascii=False)
                if txt != (o.get("proposition") or ""):  # pas d'écriture inutile dans la base
                    base.maj_operation(o["id"], proposition=txt)
            stats["restants"] += 1
            continue
        appliquer(base, o, p)
        stats["mois"].update(mois_de.get(i) for i in p.get("ecritures", []))
        if p["type"] == "creer" or p["type"] in VALEURS_MOIS:
            stats["mois"].add((o.get("date_op") or "")[:7])
        if p["type"] == "lier":
            if not p.get("partiel"):
                pris.update(p["ecritures"])
            stats["lies"] += 1
        elif p["type"] == "creer":
            stats["crees"] += 1
        elif p["type"] in VALEURS_MOIS:
            stats["salaire"] += 1
        else:
            stats["ignores"] += 1
    return stats


def migrer_creations_sures(base: Base):
    """Une seule fois : les lignes déjà créées depuis un relevé sûr ne restent plus « à vérifier »."""
    if base.param("creer_forte_v1"):
        return
    fiables = releves_fiables(base)
    for o in base.operations():
        if o["statut"] != "auto" or o["releve_id"] not in fiables or o.get("doute"):
            continue
        try:
            p = json.loads(o["proposition"] or "{}")
        except ValueError:
            continue
        if p.get("type") == "creer" and p.get("confiance") != "forte":
            p["confiance"] = "forte"
            base.cx.execute("UPDATE operations SET proposition=? WHERE id=?", (json.dumps(p, ensure_ascii=False), o["id"]))
            for eid in base.rapprochements_operation(o["id"]):
                e = base.ecriture(eid)
                if not e:
                    continue
                d = dict(e.get("doutes") or {})
                d.pop("date_paiement", None)
                # TVA connue (autre ligne du même tiers) ou cotisation (pas de TVA) : plus rien à vérifier
                autre = base.cx.execute(
                    "SELECT 1 FROM ecritures WHERE lower(tiers)=lower(?) AND id<>? LIMIT 1", (e.get("tiers") or "", eid)
                ).fetchone()
                if "Ligne créée depuis le relevé" in (d.get("ht") or "") and (
                    autre or "cotis" in (e.get("nature") or "").lower()
                ):
                    d.pop("ht", None)
                if d != (e.get("doutes") or {}):
                    base.maj_ecriture(eid, doutes=d)
    base.set_param("creer_forte_v1", "1")
    base.commit()


def nettoyer_liens_orphelins(base: Base):
    """Liens vers des opérations bancaires qui n'existent plus (anciennes versions) : retirés,
    la ligne redevient « à pointer » pour être rapprochée de nouveau."""
    orph = [
        r[0]
        for r in base.cx.execute(
            "SELECT DISTINCT ecriture_id FROM rapprochements WHERE operation_id NOT IN (SELECT id FROM operations)"
        )
    ]
    if not orph:
        return 0
    base.cx.execute("DELETE FROM rapprochements WHERE operation_id NOT IN (SELECT id FROM operations)")
    restants = base.ecritures_rapprochees()
    for eid in orph:
        e = base.ecriture(eid)
        if e and eid not in restants:
            d = dict(e.get("doutes") or {})
            d.pop("date_paiement", None)
            base.maj_ecriture(eid, date_paiement="", doutes=d)
    base.commit()
    return len(orph)
