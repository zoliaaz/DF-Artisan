# -*- coding: utf-8 -*-
"""
Suivi des factures (entrées / sorties) dans DF artisan : les routes /api/suivi/…

Les calculs, la lecture des PDF et des relevés, le rapprochement bancaire, les formules et l'export Excel sont
ceux du logiciel « Suivi des factures » (dossier app/suivi, repris tels quels). Ce fichier fait le lien avec
l'interface web (web/suivi.js) : il reprend ce que faisaient les fenêtres de l'ancien logiciel (ui*.py).

Les données restent dans la base de l'ancien logiciel (comptabilite.db), recopiée dans le dossier du profil :
rien n'est converti. Les factures clients validées dans DF artisan y arrivent toutes seules (origine « dfartisan »).
"""

import json
import re
import os
import shutil
import threading
import traceback
from datetime import date, datetime, timedelta

import db as dfdb
from suivi import banque, calc, export, formules as F, import_excel, rappro, service
from suivi.db import Base, MODES_PAIEMENT, exercice_du_jour, mois_de_exercice, nom_mois
from suivi.extract import cle_nom, nom_proche, sans_accents, taux_proche
from suivi.formats import fmt_date, fmt_montant, lire_date, lire_nombre

VERROU = threading.RLock()  # une seule connexion à comptabilite.db, partagée par les requêtes
_BASES = {}
ANALYSE = {"en_cours": False}  # analyse du dossier en arrière-plan (progression, rapport)

COLONNES = [
    "date_saisie",
    "chantier",
    "type_tiers",
    "tiers",
    "numero",
    "nature",
    "objet",
    "date_facture",
    "date_paiement",
    "mode_paiement",
    "num_cheque",
    "sens",
    "ht",
    "taux",
    "ttc",
    "tva",
    "autoliq",
    "km",
]
TYPES = {
    "date_saisie": "date",
    "date_facture": "date",
    "date_paiement": "date",
    "ht": "num",
    "taux": "num",
    "ttc": "num",
    "tva": "num",
    "km": "num",
}
GROUPE_MONTANTS = {"ht", "taux", "ttc", "tva"}


class Erreur(Exception):
    pass


def chemin_base():
    return os.path.join(dfdb.dossier_profil(dfdb.PROFIL_ACTIF), "suivi", "comptabilite.db")


def base_existe():
    return os.path.isfile(chemin_base())


def regler_exercice(b):
    """Mois de début de l'exercice de cette comptabilité (option). Une comptabilité déjà commencée sans l'option
    reste sur octobre → septembre ; une nouvelle prend le début d'exercice des Paramètres de DF artisan."""
    from suivi import db as _sdb

    m = b.param("mois_debut_exercice")
    if not m:
        if b.exercices():
            m = "10"
        else:
            try:
                cx = dfdb.connexion()
                try:
                    r = cx.execute("SELECT valeur FROM parametres WHERE cle='entreprise'").fetchone()
                finally:
                    cx.close()
                m = str(int((json.loads(r[0]) if r else {}).get("debut_exercice") or 1))
            except Exception:
                m = "1"
        b.set_param("mois_debut_exercice", m)
    _sdb.regler_mois_debut(m)


def base():
    """Base du profil actif ; à la première ouverture, les mêmes remises en ordre que l'ancien logiciel."""
    ch = chemin_base()
    b = _BASES.get(ch)
    if b:
        regler_exercice(b)
        return b
    b = Base(ch)
    regler_exercice(b)
    try:
        # l'entreprise (SIREN, nom du titulaire des relevés) vient des paramètres de DF artisan
        try:
            from suivi import banque as _banque, extract as _extract

            cx = dfdb.connexion()
            try:
                r = cx.execute("SELECT valeur FROM parametres WHERE cle='entreprise'").fetchone()
            finally:
                cx.close()
            ent = json.loads(r[0]) if r else {}
            _extract.SIREN_ENTREPRISE = "".join(
                ch for ch in str(ent.get("siren") or ent.get("siret") or "")[:11] if ch.isdigit()
            )[:9]
            _banque.regler_titulaire([ent.get("dirigeant")])
            _banque.regler_entetes(b.param("banque_lignes_ignorees"))
        except Exception:
            pass
        service.migrer_fusion_excel(b)
        rappro.migrer_creations_sures(b)
        if rappro.nettoyer_liens_orphelins(b) or not b.param("urssaf_mois_v1"):
            rappro.fusionner_lignes_creees(b)
            rappro.rapprocher(b)
            b.set_param("urssaf_mois_v1", "1")
        if not b.param("doublons_excel_v1"):
            service.fusionner_doublons_excel(b)
            b.set_param("doublons_excel_v1", "1")
        if b.param("dossier_maitre"):
            service.assurer_exercice(b, exercice_du_jour())
            service.generer_recurrences(b)
        # sauvegardes : faites avec celles de DF artisan (Paramètres > Général), voir db.sauvegarder
    except Exception:
        _journal("Suivi (ouverture) : " + traceback.format_exc())
    _BASES[ch] = b
    return b


def tiers_et_clients(b):
    """Noms de tiers du suivi + clients de DF artisan (pour la liste et la saisie semi-automatique)."""
    noms = list(b.tous_tiers())
    vus = {cle_nom(n) for n in noms}
    try:
        cx = dfdb.connexion()
        try:
            for cl in cx.execute("SELECT type, civilite, nom, prenom, societe FROM clients ORDER BY nom, prenom"):
                cl = dict(cl)
                if cl.get("type") == "professionnel" and cl.get("societe"):
                    n = cl["societe"]
                else:
                    n = " ".join(x.strip() for x in (cl.get("civilite"), cl.get("nom"), cl.get("prenom")) if x and x.strip()) or (
                        cl.get("societe") or ""
                    )
                if n and cle_nom(n) not in vus:
                    vus.add(cle_nom(n))
                    noms.append(n)
        finally:
            cx.close()
    except Exception:
        pass
    return noms


def fermer_bases():
    for b in _BASES.values():
        try:
            b.cx.commit()
        except Exception:
            pass
        try:
            b.cx.close()
        except Exception:
            pass
    _BASES.clear()


def _journal(t):
    try:
        with open(os.path.join(dfdb.DOSSIER_DONNEES, "erreurs.log"), "a", encoding="utf-8") as f:
            f.write("\n--- %s\n%s" % (datetime.now(), t))
    except OSError:
        pass


def exercice_courant(b):
    ex = b.param("exercice_courant") or ""
    if not ex or not b.exercice(ex):
        ex = exercice_du_jour() if b.exercice(exercice_du_jour()) else (ex or exercice_du_jour())
    return ex


# ---------------------------------------------------------------------------
# lignes d'un mois
# ---------------------------------------------------------------------------
def ligne_json(e, rapp):
    d = dict(e)
    d["_rapproche"] = e["id"] in rapp
    return d


def donnees_mois(b, mois):
    ecr = b.ecritures_mois(mois)
    rapp = b.ecritures_rapprochees()
    men = b.mensuel(mois)
    s = calc.synthese_mois(ecr, men, b)
    return {
        "mois": mois,
        "nom": "%s %s" % (nom_mois(mois), mois[:4]),
        "lignes": [ligne_json(e, rapp) for e in ecr],
        "mensuel": men,
        "synthese": s,
        "libelles": calc.LIBELLES_MOIS,
        "nb_doutes": sum(1 for e in ecr if e.get("doutes")),
    }


def enregistrer_ligne(b, mois_onglet, eid, valeurs, champs, une_seule):
    """Reprend OngletMois._enregistrer_ligne : valeurs = textes de toutes les cases de la ligne."""
    ancien = (b.ecriture(eid) or {}) if eid else {}
    e, erreurs = {}, []
    for champ in COLONNES:
        brut = valeurs.get(champ, "")
        typ = TYPES.get(champ)
        if typ == "date":
            v = lire_date(brut)
            if v is None:
                erreurs.append("Date non comprise : « %s » (format jj/mm/aaaa)" % brut)
                v = ancien.get(champ, "")
        elif typ == "num":
            v = lire_nombre(brut)
            if v is None and str(brut).strip():
                erreurs.append("Nombre non compris : « %s »" % brut)
                v = ancien.get(champ)
        else:
            v = str(brut).strip() if brut is not None else ""
        e[champ] = v
    if not eid and not any(e.get(k) for k in e if k != "autoliq"):
        return {"rien": True}
    champs = set(champs)
    ht, taux, ttc, tva = e.get("ht"), e.get("taux"), e.get("ttc"), e.get("tva")
    if champs & {"ht", "taux"} and ht is not None:
        if taux is None:
            taux = 20.0 if e.get("type_tiers") != "client" else 10.0
            e["taux"] = taux
        ttc = round(ht * (1 + taux / 100), 2)
        e["ttc"], e["tva"] = ttc, round(ttc - ht, 2)
    elif "ttc" in champs and ttc is not None:
        if taux is not None:
            e["ht"] = round(ttc / (1 + taux / 100), 2)
            e["tva"] = round(ttc - e["ht"], 2)
        elif ht is not None:
            e["tva"] = round(ttc - ht, 2)
            e["taux"] = taux_proche(ht, e["tva"])
    elif "tva" in champs and tva is not None and ht is not None:
        e["ttc"] = round(ht + tva, 2)
        e["taux"] = taux_proche(ht, tva)
    if "type_tiers" in champs and e.get("type_tiers") and not ancien.get("sens") and "sens" not in champs:
        e["sens"] = "crédit" if e["type_tiers"] == "client" else "débit"
    if not e.get("autoliq"):
        e["autoliq"] = "non"
    if "tiers" in champs and e.get("tiers") and not e.get("nature"):
        for t, m in b.memoire_tiers().items():
            if cle_nom(t) == cle_nom(e["tiers"]) and m.get("nature"):
                e["nature"] = m["nature"]
                if not e.get("type_tiers") and m.get("type_tiers"):
                    e["type_tiers"] = m["type_tiers"]
                    e["sens"] = e.get("sens") or ("crédit" if m["type_tiers"] == "client" else "débit")
                break
    doutes = dict(ancien.get("doutes") or {})
    for ch in champs:
        doutes.pop(ch, None)
        if ch in GROUPE_MONTANTS:
            for k in GROUPE_MONTANTS:
                doutes.pop(k, None)
    e["doutes"] = doutes
    mois = ancien.get("mois") or mois_onglet
    if e.get("date_facture") and ("date_facture" in champs or not eid):
        mois = e["date_facture"][:7]
    e["mois"] = mois
    if not eid:
        if not e.get("date_saisie"):
            e["date_saisie"] = date.today().isoformat()
        service.assurer_exercice(b, service.exercice_pour_date(mois))
        eid = b.ajouter_ecriture(e)
    else:
        b.maj_ecriture(eid, **e)
        if e.get("tiers"):
            b.memoriser_tiers(e["tiers"], e.get("nature"), e.get("type_tiers"))
    nouv = b.ecriture(eid)
    res = {
        "ligne": ligne_json(nouv, b.ecritures_rapprochees()),
        "erreurs": erreurs,
        "deplace": mois if mois != mois_onglet else None,
    }
    if une_seule and "tiers" in champs and nouv.get("tiers") and nouv.get("tiers") != ancien.get("tiers"):
        res["nom"] = verifier_nom(b, eid, ancien.get("tiers") or "")
    elif (
        une_seule
        and "nature" in champs
        and nouv.get("tiers")
        and nouv.get("nature")
        and nouv.get("nature") != ancien.get("nature")
    ):
        n = b.cx.execute(
            "SELECT COUNT(*) FROM ecritures WHERE tiers=? AND COALESCE(nature,'')<>? AND id<>?",
            (nouv["tiers"], nouv["nature"], eid),
        ).fetchone()[0]
        b.memoriser_tiers(nouv["tiers"], nouv["nature"], nouv.get("type_tiers"))
        res["nature"] = {"eid": eid, "n": n, "tiers": nouv["tiers"], "nature": nouv["nature"]}
    return res


def verifier_nom(b, eid, ancien_nom):
    """Après correction d'un nom de tiers : noms proches à proposer (OngletMois._verifier_nom)."""
    e = b.ecriture(eid)
    nom = e["tiers"]
    candidats = {}
    if ancien_nom and ancien_nom != nom and b.nb_lignes_tiers(ancien_nom):
        candidats[ancien_nom] = b.nb_lignes_tiers(ancien_nom)
    for t in b.tous_tiers():
        if t == nom or t in candidats:
            continue
        if cle_nom(t) == cle_nom(nom) or nom_proche(nom, [t], 0.8)[0]:
            candidats[t] = b.nb_lignes_tiers(t)
    if ancien_nom and ancien_nom != nom:
        b.set_alias(ancien_nom, nom)
    if not candidats:
        apres_nom(b, eid)
        return None
    return {"eid": eid, "nom": nom, "candidats": sorted(candidats.items(), key=lambda x: -x[1])}


def apres_nom(b, eid):
    e = b.ecriture(eid)
    if e and not e.get("nature"):
        for t, m in b.memoire_tiers().items():
            if t == e["tiers"] and m.get("nature"):
                b.maj_ecriture(eid, nature=m["nature"])


def plage_rapprochement(b, ids):
    dates = []
    for eid in ids or []:
        e = b.ecriture(eid)
        if e:
            d = e.get("date_facture") or ((e.get("mois") or "") + "-01")
            try:
                dates.append(date.fromisoformat(d[:10]))
            except ValueError:
                return None
    if not ids:
        return None
    if not dates:
        return ("9999", "9999")
    return ((min(dates) - timedelta(days=45)).isoformat(), (max(dates) + timedelta(days=400)).isoformat())


def etat_banque(b):
    nb = {"a_traiter": 0, "verif": 0}
    for o in b.operations():
        k = cle_etat(o)
        if k == "a_traiter":
            nb["a_traiter"] += 1
        elif k in ("auto_moyenne", "auto_faible"):
            nb["verif"] += 1
    return nb


def cle_etat(o):
    if o["statut"] in ("valide", "ignore", "a_traiter"):
        return o["statut"]
    try:
        conf = json.loads(o["proposition"] or "{}").get("confiance", "moyenne")
    except ValueError:
        conf = "moyenne"
    return "auto_" + conf


def titres_onglets(b, ex):
    out = {}
    for m in mois_de_exercice(ex):
        out[m] = sum(1 for e in b.ecritures_mois(m) if e.get("doutes"))
    return out


def explication(k, b, ligne="mois"):
    if ligne == "moyenne":
        return "%s : moyenne des mois non nuls." % F.LIBELLE.get(k, k)
    if ligne == "total":
        if k == "tva_a_payer":
            return (
                "TVA à payer (total) : somme des mois + TVA restant de l'année précédente "
                "+ remboursements de TVA − paiements de TVA à l'État."
            )
        if k == "tresorerie":
            return "Trésorerie de fin d'année : celle du dernier mois."
        return "%s : somme des 12 mois." % F.LIBELLE.get(k, k)
    fixes = {
        "ecart_reference": "Bénéfice HT du mois − bénéfice du même mois de l'année de référence (⚙ Paramètres).",
        "tresorerie": "Trésorerie du mois précédent (ou initiale) + encaissements TTC − sorties TTC "
        "− remboursement de l'apport + remboursement de TVA − paiement de TVA à l'État.",
        "salaire_possible": "« possible » si le bénéfice simulé (bénéfice HT − montant de simulation du salaire) est positif.",
        "remb_tva": "Saisi à la main : tapez le montant dans la case du mois (aussi dans le panneau de droite du mois).",
        "paiement_tva": "Saisi à la main (montant positif) : TVA payée à l'État ce mois-ci. Vient en moins du total "
        "« TVA à payer » et de la trésorerie.",
        "remb_apport": "Saisi à la main : tapez le montant dans la case du mois (aussi dans le panneau de droite du mois).",
    }
    if k in fixes:
        return fixes[k]
    if k in F.DEFAUT:
        f = F.formules(b)[k]
        x = F.EXPLICATION.get(k) or ""
        perso = " (formule modifiée)" if k in F.modifiees(b) else ""
        return "%s = %s%s" % (F.LIBELLE[k], f, perso) + ("   —   " + x if x else "") + "   (double-clic : détail)"
    return ""


# ---------------------------------------------------------------------------
# factures clients de DF artisan → lignes du suivi
# ---------------------------------------------------------------------------
MODES_DF = {"virement": "Virement", "cheque": "Chèque", "especes": "Espèce", "carte": "CB"}


def champs_facture_df(d):
    """Valeurs d'une ligne du suivi pour une facture (ou un avoir) de DF artisan."""
    cl = d.get("client_fige") or d.get("client") or {}
    nom = d.get("client_nom") or (cl.get("nom_affiche") if isinstance(cl, dict) else "") or ""
    t = d.get("totaux") or {}
    ht, ttc = round(float(t.get("total_ht") or 0), 2), round(float(t.get("total_ttc") or 0), 2)
    tva = round(ttc - ht, 2)
    taux_l = (
        sorted({float(x.get("taux")) for x in (t.get("tva") or []) if x.get("taux") is not None})
        if isinstance(t.get("tva"), list)
        else []
    )
    taux = taux_l[0] if len(taux_l) == 1 else (taux_proche(ht, tva) if ht else 0)
    avoir = d["type"] == "avoir"
    regs = d.get("reglements") or []
    paye = d.get("reste") is not None and d["reste"] <= 0.004 and regs
    dern = max(regs, key=lambda r: (r["date_reglement"] or "", r.get("id") or 0)) if regs else None
    objet = d.get("objet") or ""
    champs = {
        "type_tiers": "client",
        "tiers": nom,
        "numero": d.get("numero") or "",
        "objet": ("AVOIR - " + objet) if avoir else objet,
        "date_facture": d.get("date_doc"),
        "sens": "débit" if avoir else "crédit",
        "ht": abs(ht),
        "taux": taux,
        "ttc": abs(ttc),
        "tva": abs(tva),
        "autoliq": "oui" if d.get("autoliquidation") else "non",
        "echeance": d.get("date_echeance") or None,
        "date_paiement": dern["date_reglement"] if paye else None,
        "mode_paiement": MODES_DF.get((dern or {}).get("mode") or "", "") if paye else "",
        "num_cheque": ((dern or {}).get("numero") or "") if paye else "",
        "mois": str(d.get("date_doc") or "")[:7],
        "origine": "dfartisan",
    }
    return champs


def synchroniser_facture(d, forcer=False):
    """Facture (ou avoir) validée dans DF artisan : sa ligne dans le suivi (créée ou mise à jour).
    Seulement si le suivi est en place et pour les factures validées à partir de la date de départ réglée.
    Ne bloque jamais DF artisan (erreurs notées dans erreurs.log)."""
    try:
        if not base_existe() or not d or d.get("type") not in ("facture", "avoir") or not d.get("emise_le"):
            return False
        with VERROU:
            b = base()
            depuis = b.param("dfartisan_depuis") or ""
            if d.get("origine") == "batifree" or not depuis or (str(d.get("date_doc") or "") < depuis and not forcer):
                # facture d'avant la bascule (ou reprise de Batifree) : sa ligne (scannée) reçoit seulement le paiement
                return paiement_seul(b, d)
            champs = champs_facture_df(d)
            ex = b.cx.execute(
                "SELECT id FROM ecritures WHERE origine='dfartisan' AND UPPER(TRIM(numero))=UPPER(?)", (champs["numero"],)
            ).fetchone()
            service.assurer_exercice(b, service.exercice_pour_date(champs["mois"]))
            if ex:
                e = b.ecriture(ex[0]) or {}
                # ce qui a été pointé à la main dans le suivi (rapprochement bancaire) reste
                if e.get("date_paiement") and not champs["date_paiement"]:
                    for k in ("date_paiement", "mode_paiement", "num_cheque"):
                        champs.pop(k, None)
                b.maj_ecriture(ex[0], **champs)
            else:
                devis = (d.get("devis_origine") or {}).get("numero") or ""
                champs.update(
                    chantier=devis,
                    nature=(b.memoire_tiers().get(champs.get("tiers") or "") or {}).get("nature") or "",
                    doutes={},
                    date_saisie=date.today().isoformat(),
                )
                b.ajouter_ecriture(champs)
            return True
    except Exception:
        _journal("Suivi : facture %s : %s" % (d.get("numero") if d else "?", traceback.format_exc()))
        return False


# fonction de DF artisan (serveur.py) qui ajoute un règlement à une facture : branchée au démarrage
REGLEMENT_DF = None


def reporter_paiements_df(b):
    """Entrées d'argent du relevé reliées sûrement (sans doute) à une facture client : règlement ajouté à la facture
    de DF artisan, si elle n'est pas déjà soldée (une seule fois par opération). Ne bloque jamais le suivi."""
    if REGLEMENT_DF is None:
        return 0
    n = 0
    try:
        for o in b.operations():
            if o["sens"] != "crédit" or o["statut"] not in ("auto", "valide"):
                continue
            eids = b.rapprochements_operation(o["id"])
            for eid in eids:
                e = b.ecriture(eid)
                if (
                    not e
                    or (e.get("type_tiers") or "") == "fournisseur"
                    or (e.get("sens") or "") != "crédit"
                    or not e.get("numero")
                ):
                    continue
                if (e.get("doutes") or {}).get("date_paiement"):
                    continue  # rapprochement encore à vérifier
                montant = o["montant"] if len(eids) == 1 else e.get("ttc")
                if not montant:
                    continue
                if REGLEMENT_DF(
                    str(e["numero"]), float(montant), o["date_op"], banque.mode_depuis_libelle(o["libelle"] or "") or "", o["id"]
                ):
                    n += 1
    except Exception:
        try:
            with open(os.path.join(dfdb.DOSSIER_DONNEES, "erreurs.log"), "a", encoding="utf-8") as f:
                f.write("Report des paiements du relevé dans DF artisan : " + traceback.format_exc() + "\n")
        except Exception:
            pass
    return n


def paiement_seul(b, d):
    """Règlement saisi dans DF artisan pour une facture déjà dans le suivi (ligne scannée ou reprise) : date,
    mode et n° de chèque reportés (rien d'autre n'est touché)."""
    num = str(d.get("numero") or "").strip()
    if not num:
        return False
    ex = b.cx.execute(
        "SELECT id FROM ecritures WHERE UPPER(TRIM(numero))=UPPER(?) AND COALESCE(type_tiers,'')<>'fournisseur'", (num,)
    ).fetchone()
    if not ex:
        return False
    ch = champs_facture_df(d)
    e = b.ecriture(ex[0]) or {}
    if not ch.get("date_paiement"):  # pas (encore) entièrement payée
        return False
    maj = {k: ch[k] for k in ("date_paiement", "mode_paiement", "num_cheque")}
    d2 = dict(e.get("doutes") or {})
    d2.pop("date_paiement", None)
    maj["doutes"] = d2
    b.maj_ecriture(ex[0], **maj)
    return True


def supprimer_facture(numero):
    """Dernière facture supprimée dans DF artisan (erreur à refaire) : sa ligne du suivi aussi."""
    try:
        if not base_existe() or not numero:
            return
        with VERROU:
            b = base()
            for r in b.cx.execute("SELECT id FROM ecritures WHERE origine='dfartisan' AND numero=?", (numero,)).fetchall():
                b.supprimer_ecriture(r[0])
    except Exception:
        _journal("Suivi : suppression %s : %s" % (numero, traceback.format_exc()))


# ---------------------------------------------------------------------------
# routes
# ---------------------------------------------------------------------------
def installer(route, ErreurUtilisateur, fenetre_choix, charger_document):
    """Déclare les routes /api/suivi/… dans le serveur de DF artisan."""

    def avec_base(f):
        def g(c, corps, q, *a):
            if not base_existe():
                raise ErreurUtilisateur("Le suivi des factures n'est pas encore en place : ouvrez la rubrique « Suivi ».")
            if ANALYSE.get("en_cours"):
                raise ErreurUtilisateur("Analyse du dossier en cours : un instant…")
            with VERROU:
                try:
                    return f(base(), corps, q, *a)
                except Erreur as e:
                    raise ErreurUtilisateur(str(e))

        return g

    def r(methode, motif, avec=True):
        def deco(f):
            route(methode, motif)(avec_base(f) if avec else f)
            return f

        return deco

    def ouvrir_fichier(chemin):
        if not chemin or not os.path.exists(chemin):
            raise Erreur("Le fichier n'existe plus :\n%s" % chemin)
        if os.name == "nt":
            os.startfile(chemin)
        return {"ok": True}

    def choisir(titre, types=None, dossier=False, initial="", enregistrer=False):
        return fenetre_choix(
            {"titre": titre, "types": types or [], "dossier": dossier, "initial": initial, "enregistrer": enregistrer}
        )

    # -------- état, mise en place, reprise de l'ancien logiciel
    @r("GET", r"/api/suivi/etat", avec=False)
    def etat(c, corps, q):
        if not base_existe():
            return {"existe": False, "chemin": chemin_base()}
        if ANALYSE.get("en_cours"):
            return {"existe": True, "analyse": True}
        with VERROU:
            b = base()
            ex = exercice_courant(b)
            from suivi import db as _sdb

            # (exercices de la même forme que l'option : « 2026-2027 » ou « 2026 »)
            exs = [x["label"] for x in b.exercices() if _sdb.exercice_de_mois(mois_de_exercice(x["label"])[0]) == x["label"]]
            annees = sorted({e for _, e in service.dossiers_annees(b.param("dossier_maitre")) if e} | set(exs))
            if ex not in exs:
                ex = exercice_du_jour()
            return {
                "existe": True,
                "exercice": ex,
                "exercices": exs or [ex],
                "mois": mois_de_exercice(ex),
                "noms_mois": [nom_mois(m) for m in mois_de_exercice(ex)],
                "doutes": titres_onglets(b, ex),
                "banque": etat_banque(b),
                "dossier_maitre": b.param("dossier_maitre"),
                "annees": annees,
                "analyser_seulement": b.param("analyser_seulement"),
                "mois_rapide": service.MOIS_ANALYSE_RAPIDE,
                "depuis_rapide": service.date_limite_recente(),
                "panneau": b.param("panneau_synthese", "1") == "1",
                "auto": b.param("analyse_au_demarrage", "1") == "1",
                "largeurs": b.param("largeurs_colonnes_mois", ""),
                "dfartisan_depuis": b.param("dfartisan_depuis"),
                "tiers": tiers_et_clients(b),
                "natures": b.liste("nature"),
                "modes": MODES_PAIEMENT,
                "colonnes_annuelles": calc.COLONNES_ANNUELLES,
                "chemin": b.chemin,
                "mois_debut_exercice": int(b.param("mois_debut_exercice") or 10),
            }

    @route("POST", r"/api/suivi/reprendre")
    def reprendre(c, corps, q):
        """Recopie la base de l'ancien logiciel (comptabilite.db) : rien n'est converti."""
        src = (corps.get("chemin") or "").strip().strip('"')
        if not src:
            src = choisir("Base de l'ancien logiciel (dossier « donnees » : comptabilite.db)", [["Base", "*.db"]])
            if not src:
                return {"annule": True}
        if os.path.isdir(src):
            src = os.path.join(src, "comptabilite.db")
        if not os.path.isfile(src):
            raise ErreurUtilisateur("Fichier introuvable : %s" % src)
        import sqlite3

        try:
            t = sqlite3.connect(src)
            nb = t.execute("SELECT COUNT(*) FROM ecritures").fetchone()[0]
            t.close()
        except sqlite3.Error:
            raise ErreurUtilisateur("Ce fichier n'est pas une base du logiciel « Suivi des factures ».")
        with VERROU:
            fermer_bases()
            dst = chemin_base()
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.exists(dst):
                shutil.copy2(dst, dst + datetime.now().strftime(".avant_reprise_%Y%m%d_%H%M%S"))
            tmp = sqlite3.connect(src)
            out = sqlite3.connect(dst + ".tmp")
            tmp.backup(out)  # copie propre, même si l'ancien logiciel est ouvert
            out.close()
            tmp.close()
            os.replace(dst + ".tmp", dst)
            b = base()
            if not b.param("dfartisan_depuis"):
                b.set_param("dfartisan_depuis", date.today().isoformat())
        return {"ok": True, "lignes": nb}

    @route("POST", r"/api/suivi/creer")
    def creer(c, corps, q):
        """Commencer un suivi vide (sans ancien logiciel)."""
        with VERROU:
            fermer_bases()
            b = base()
            if not b.param("dfartisan_depuis"):
                b.set_param("dfartisan_depuis", date.today().isoformat())
        return {"ok": True}

    @r("POST", r"/api/suivi/config")
    def config(b, corps, q):
        d = (corps.get("dossier_maitre") or "").strip().strip('"')
        if not d or not os.path.isdir(d):
            raise Erreur("Choisissez un dossier existant.")
        b.set_param("dossier_maitre", d)
        b.set_param("analyser_depuis", "")
        if corps.get("mois_debut_exercice"):
            b.set_param("mois_debut_exercice", str(int(corps["mois_debut_exercice"])))
            regler_exercice(b)
        ex = exercice_du_jour()
        service.assurer_exercice(b, ex)
        if corps.get("tresorerie") not in (None, ""):
            b.maj_exercice(ex, tresorerie_initiale=lire_nombre(corps.get("tresorerie")))
        if corps.get("tva") not in (None, ""):
            b.maj_exercice(ex, tva_reliquat=lire_nombre(corps.get("tva")) or 0)
        b.set_param("exercice_courant", ex)
        return {"ok": True}

    @route("POST", r"/api/suivi/choisir")
    def r_choisir(c, corps, q):
        sorte = corps.get("sorte")
        if sorte == "dossier":
            return {
                "chemin": choisir(corps.get("titre") or "Choisir un dossier", dossier=True, initial=corps.get("initial") or "")
            }
        if sorte == "pdf":
            return {"chemin": choisir("PDF de la facture", [["PDF", "*.pdf"]], initial=corps.get("initial") or "")}
        if sorte == "banque":
            init = os.path.join(os.path.expanduser("~"), "Downloads")
            return {
                "chemin": choisir(
                    "Fichier des opérations bancaires", [["Relevés bancaires", "*.xlsx *.xlsm *.csv *.pdf"]], initial=init
                )
            }
        if sorte == "excel":
            return {"chemin": choisir("Ancien fichier Excel de suivi", [["Classeur Excel", "*.xlsx *.xlsm"]])}
        raise ErreurUtilisateur("Choix inconnu.")

    @r("POST", r"/api/suivi/exercice")
    def r_exercice(b, corps, q):
        ex = corps.get("exercice") or exercice_du_jour()
        service.assurer_exercice(b, ex)
        b.set_param("exercice_courant", ex)
        return {"ok": True}

    @r("POST", r"/api/suivi/param")
    def r_param(b, corps, q):
        for k, v in (corps or {}).items():
            if k in ("panneau_synthese", "analyse_au_demarrage", "analyser_seulement", "largeurs_colonnes_mois"):
                b.set_param(k, v)
        return {"ok": True}

    # -------- mois
    @r("GET", r"/api/suivi/mois/(\d{4}-\d{2})")
    def r_mois(b, corps, q, mois):
        return donnees_mois(b, mois)

    @r("POST", r"/api/suivi/ligne")
    def r_ligne(b, corps, q):
        res = enregistrer_ligne(
            b,
            corps["mois"],
            corps.get("eid"),
            corps.get("valeurs") or {},
            corps.get("champs") or [],
            bool(corps.get("une_seule")),
        )
        if "numero" in (corps.get("champs") or []) and res.get("ligne"):
            completer_depuis_df(b, res, corps["mois"])
        return res

    def facture_df(num, e):
        """Facture (ou avoir) validée de DF artisan pour un n° du suivi : (id, numero, approché) ou None."""
        num = str(num or "").strip()
        if not num:
            return None
        cx = dfdb.connexion()
        try:
            r = cx.execute(
                "SELECT id, numero FROM documents WHERE type IN ('facture','avoir') AND emise_le IS NOT NULL "
                "AND UPPER(TRIM(numero))=UPPER(?)",
                (num,),
            ).fetchone()
            if r:
                return r["id"], r["numero"], False
            if (
                not (num[:1].isalpha() and any(ch.isdigit() for ch in num))
                or e.get("type_tiers") == "fournisseur"
                or e.get("sens") == "débit"
                and not num.lower().startswith("av")
            ):
                return None
            n = int("".join(ch for ch in num if ch.isdigit()))
            for x in cx.execute(
                "SELECT id, numero, type FROM documents WHERE type IN ('facture','avoir') AND emise_le IS NOT NULL ORDER BY id DESC"
            ):
                chiffres = "".join(ch for ch in (x["numero"] or "") if ch.isdigit())
                if chiffres and int(chiffres) == n and (x["type"] == "avoir") == num.lower().startswith("av"):
                    return x["id"], x["numero"], True
        finally:
            cx.close()
        return None

    @r("POST", r"/api/suivi/depuis-df")
    def r_depuis_df(b, corps, q):
        """Lignes de factures clients (scannées) : montants, dates, objet… repris de la facture de DF artisan
        (les valeurs de DF artisan sont sûres : les cases jaunes correspondantes disparaissent)."""
        if corps.get("tout"):
            ids = [
                x[0]
                for x in b.cx.execute(
                    "SELECT id FROM ecritures WHERE COALESCE(numero,'')<>'' AND COALESCE(origine,'')<>'dfartisan' "
                    "AND COALESCE(type_tiers,'')<>'fournisseur'"
                )
            ]
        else:
            ids = [int(i) for i in corps.get("ids") or []]
        faites, absentes = 0, []
        for eid in ids:
            e = b.ecriture(eid)
            if not e or not e.get("numero") or e.get("type_tiers") == "fournisseur":
                continue
            t = facture_df(e["numero"], e)
            if not t:
                absentes.append(e["numero"])
                continue
            d = charger_document(t[0])
            if not d:
                continue
            ch = champs_facture_df(d)
            if t[2] and e.get("tiers") and cle_nom(e["tiers"]) != cle_nom(ch["tiers"]) and not corps.get("forcer"):
                absentes.append(e["numero"])
                continue
            maj = {
                k: ch[k]
                for k in ("type_tiers", "sens", "date_facture", "ht", "taux", "ttc", "tva", "autoliq", "echeance")
                if ch.get(k) not in (None, "")
            }
            if not e.get("objet") and ch.get("objet"):
                maj["objet"] = ch["objet"]
            if not e.get("tiers"):
                maj["tiers"] = ch["tiers"]
            if not e.get("chantier") and (d.get("devis_origine") or {}).get("numero"):
                maj["chantier"] = d["devis_origine"]["numero"]
            if not e.get("date_paiement") and ch.get("date_paiement"):
                maj.update({k: ch[k] for k in ("date_paiement", "mode_paiement", "num_cheque")})
            doutes = {
                k: v for k, v in (e.get("doutes") or {}).items() if k not in maj and k not in ("numero", "tiers", "type_tiers")
            }
            maj["doutes"] = doutes
            if maj.get("date_facture") and maj["date_facture"][:7] != e.get("mois"):
                maj["mois"] = maj["date_facture"][:7]
                service.assurer_exercice(b, service.exercice_pour_date(maj["mois"]))
            b.maj_ecriture(eid, **maj)
            faites += 1
        if faites:
            rappro.rapprocher(b)
        return {"n": faites, "absentes": absentes}

    def completer_depuis_df(b, res, mois_onglet):
        """N° d'une facture de DF artisan tapé : la ligne est complétée (cases vides seulement) et rangée dans
        le mois de la facture ; si la facture est déjà dans le suivi, on le signale."""
        e = res["ligne"]
        num = str(e.get("numero") or "").strip()
        if not num:
            return
        cx = dfdb.connexion()
        try:
            r = cx.execute(
                "SELECT id, numero FROM documents WHERE type IN ('facture','avoir') AND emise_le IS NOT NULL "
                "AND UPPER(TRIM(numero))=UPPER(?)",
                (num,),
            ).fetchone()
            if not r and num[:1].isalpha() and any(ch.isdigit() for ch in num):
                # « fac151 » tapé pour « FA-151 » ou « F151 » : même nombre (factures et avoirs validés)
                n = int("".join(ch for ch in num if ch.isdigit()))
                for x in cx.execute(
                    "SELECT id, numero, type FROM documents WHERE type IN ('facture','avoir') AND emise_le IS NOT NULL ORDER BY id DESC"
                ):
                    chiffres = "".join(ch for ch in (x["numero"] or "") if ch.isdigit())
                    if chiffres and int(chiffres) == n and (x["type"] == "avoir") == num.lower().startswith("av"):
                        r = x
                        break
                # seulement pour une ligne client (un n° de facture fournisseur peut avoir le même nombre)
                if r and (e.get("type_tiers") == "fournisseur" or e.get("sens") == "débit"):
                    r = None
                approx = bool(r)
            else:
                approx = False
        finally:
            cx.close()
        if not r:
            return
        autre = b.cx.execute(
            "SELECT id, mois FROM ecritures WHERE UPPER(TRIM(numero)) IN (UPPER(?), UPPER(?)) AND id<>?",
            (num, r["numero"] or num, e["id"]),
        ).fetchone()
        if autre:
            res["deja"] = {"id": autre[0], "mois": autre[1], "nom": "%s %s" % (nom_mois(autre[1]), autre[1][:4])}
            return
        d = charger_document(r[0])
        if not d:
            return
        ch = champs_facture_df(d)
        if approx and e.get("tiers") and cle_nom(e["tiers"]) != cle_nom(ch["tiers"]):
            return
        ch["chantier"] = (d.get("devis_origine") or {}).get("numero") or ""
        ch["nature"] = (b.memoire_tiers().get(ch["tiers"]) or {}).get("nature") or ""
        # cases vides, ou en jaune (valeur lue avec un doute) : la valeur de DF artisan est sûre
        douteux = set(e.get("doutes") or {})
        maj = {
            k: v
            for k, v in ch.items()
            if k not in ("origine", "numero") and v not in (None, "") and (e.get(k) in (None, "", 0) or k in douteux)
        }
        if douteux & set(maj):
            maj["doutes"] = {k: v for k, v in (e.get("doutes") or {}).items() if k not in maj}
        if not e.get("mois") or e.get("mois") != ch["mois"]:
            maj["mois"] = ch["mois"]
            service.assurer_exercice(b, service.exercice_pour_date(ch["mois"]))
        maj["origine"] = "dfartisan"
        b.maj_ecriture(e["id"], **maj)
        nouv = b.ecriture(e["id"])
        res["ligne"] = ligne_json(nouv, b.ecritures_rapprochees())
        res["complete"] = sorted(k for k in maj if k not in ("mois", "origine"))
        if nouv.get("mois") != mois_onglet:
            res["deplace"] = nouv.get("mois")

    @r("POST", r"/api/suivi/lignes")
    def r_lignes(b, corps, q):
        """Plusieurs lignes à la fois (coller, Ctrl+B, Suppr sur une sélection…)."""
        out = []
        for x in corps.get("lignes") or []:
            out.append(enregistrer_ligne(b, corps["mois"], x.get("eid"), x.get("valeurs") or {}, x.get("champs") or [], False))
        return {"resultats": out}

    @r("POST", r"/api/suivi/nom")
    def r_nom(b, corps, q):
        eid, nom, action = corps["eid"], corps["nom"], corps.get("action")
        msg = ""
        if action == "remplacer":
            n = sum(b.renommer_tiers(t, nom) for t in corps.get("noms") or [])
            msg = "« %s » appliqué à %d autre(s) ligne(s). Les prochaines factures seront corrigées." % (nom, n)
        elif action == "existant":
            garde = corps["existant"]
            b.maj_ecriture(eid, tiers=garde)
            b.set_alias(nom, garde)
            n = sum(b.renommer_tiers(t, garde) for t in corps.get("noms") or [] if t != garde)
            msg = "Nom « %s » utilisé" % garde + (" (et %d autre(s) ligne(s) renommée(s))." % n if n else ".")
        apres_nom(b, eid)
        return {"message": msg}

    @r("POST", r"/api/suivi/nature")
    def r_nature(b, corps, q):
        e = b.ecriture(corps["eid"])
        if e and corps.get("appliquer"):
            n = b.appliquer_nature(e["tiers"], e["nature"], e["id"])
            return {"message": "Nature « %s » appliquée à %d ligne(s) de « %s »." % (e["nature"], n, e["tiers"])}
        return {"message": "Les prochaines factures de « %s » auront la nature « %s »." % (e["tiers"], e["nature"]) if e else ""}

    @r("POST", r"/api/suivi/mensuel")
    def r_mensuel(b, corps, q):
        v = corps.get("valeur")
        v = lire_nombre(v) if isinstance(v, str) else v
        if isinstance(corps.get("valeur"), str) and corps["valeur"].strip() and v is None:
            raise Erreur("Nombre non compris : %s" % corps["valeur"])
        if corps["cle"] not in ("salaire_net", "remb_tva", "paiement_tva", "remb_apport"):
            raise Erreur("Case inconnue.")
        b.set_mensuel(corps["mois"], **{corps["cle"]: v})
        return {"ok": True}

    @r("POST", r"/api/suivi/action")
    def r_action(b, corps, q):
        a, ids = corps.get("action"), [int(i) for i in corps.get("ids") or []]
        if a == "verifier":
            for i in ids:
                b.maj_ecriture(i, doutes={}, verifiee=date.today().isoformat())
            return {"ok": True}
        if a == "supprimer":
            for i in ids:
                b.supprimer_ecriture(i)
            return {"ok": True}
        if a == "relire":
            n = sum(1 for i in ids if service.relire_facture(b, i))
            return {"message": "%d facture(s) relue(s)." % n}
        if a == "fusionner":
            if len(ids) != 2:
                raise Erreur("Sélectionnez les 2 lignes de la même facture (Ctrl + clic sur la 2e ligne).")
            service.fusionner_lignes(b, ids[0], ids[1])
            return {"message": "Lignes fusionnées.", "garder": ids[0]}
        if a == "ouvrir":
            e = b.ecriture(ids[0]) if ids else None
            return ouvrir_fichier((e or {}).get("fichier"))
        raise Erreur("Action inconnue.")

    @r("POST", r"/api/suivi/fusion-infos")
    def r_fusion_infos(b, corps, q):
        a, c2 = (b.ecriture(int(i)) for i in corps["ids"][:2])
        garder, autre = (c2, a) if (a.get("fichier") and not c2.get("fichier")) else (a, c2)
        return {"garder": garder, "autre": autre}

    @r("POST", r"/api/suivi/associer-pdf")
    def r_associer(b, corps, q):
        # plusieurs lignes possibles : une facture payée en plusieurs prélèvements (une ligne par prélèvement, même PDF)
        eids = [int(i) for i in (corps.get("eids") or [corps["eid"]])]
        eid = eids[0]
        chemin = corps.get("chemin")
        if not chemin:
            e = b.ecriture(eid) or {}
            chemin = choisir(
                "PDF de la facture",
                [["PDF", "*.pdf"]],
                initial=os.path.dirname(e.get("fichier") or "") or b.param("dossier_maitre"),
            )
            if not chemin:
                return {"annule": True}
            chemin = os.path.normpath(chemin)
            autre = service.ligne_du_pdf(b, chemin, eid)
            if autre and autre not in eids and len(eids) == 1 and corps.get("fusionner") is None:
                x = b.ecriture(autre) or {}
                return {"question": True, "chemin": chemin, "autre": x}
        if len(eids) > 1:
            for i in eids:
                b.maj_ecriture(i, fichier=chemin)
            b.set_fichier(chemin, service.extract.empreinte_fichier(chemin), "facture", eids[0])
            return {"message": "PDF associé aux %d lignes : %s" % (len(eids), os.path.basename(chemin))}
        service.associer_pdf(b, eid, chemin, fusionner=bool(corps.get("fusionner")))
        return {"message": "PDF associé à la ligne : %s" % os.path.basename(chemin)}

    @r("POST", r"/api/suivi/rappro")
    def r_rappro(b, corps, q):
        plage = plage_rapprochement(b, [int(i) for i in corps.get("ids") or []]) if corps.get("ids") else None
        n_fus = rappro.fusionner_lignes_creees(b)
        st = rappro.rapprocher(b, plage=plage)
        return {
            "lies": st["lies"] + n_fus,
            "crees": st["crees"],
            "salaire": st["salaire"],
            "restants": st.get("restants", 0),
            "mois": sorted(st.get("mois") or []),
            "fusion": n_fus,
        }

    @r("GET", r"/api/suivi/explication")
    def r_expl(b, corps, q):
        return {"texte": explication(q.get("k", ""), b, q.get("ligne", "mois"))}

    @r("GET", r"/api/suivi/detail")
    def r_detail(b, corps, q):
        k, mois = q.get("k", ""), q.get("mois") or None
        out = {
            "libelle": F.LIBELLE.get(k, k),
            "titre": F.LIBELLE.get(k, k) + (" — %s %s" % (nom_mois(mois), mois[:4]) if mois else ""),
        }
        if k in F.DEFAUT:
            out["formule"] = F.formules(b)[k]
            out["explication"] = F.EXPLICATION.get(k) or ""
        else:
            out["explication"] = explication(k, b)
        if mois and k in F.DEFAUT:
            ecr = b.ecritures_mois(mois)
            out["lignes"] = F.lignes_utilisees(k, ecr, b.mensuel(mois), b)
            out["mensuel"] = b.mensuel(mois)
        return out

    # -------- synthèse annuelle, comparaison
    @r("GET", r"/api/suivi/synthese")
    def r_synthese(b, corps, q):
        ex = q.get("exercice") or exercice_courant(b)
        syn = calc.synthese_annuelle(b, ex)
        e = b.exercice(ex)
        return {
            "syn": syn,
            "tva_reliquat": e["tva_reliquat"] if e else 0,
            "colonnes": colonnes_synthese(b, ex),
            "moyenne_a_atteindre": b.param_float("moyenne_a_atteindre"),
            "objectifs": b.objectifs_synthese(),
            "exercice": ex,
        }

    def colonnes_synthese(b, ex):
        """Colonnes de la synthèse d'un exercice : un en-tête renommé vaut pour l'exercice où il l'a été et les
        suivants, jusqu'au prochain changement ; les exercices d'avant gardent le leur."""
        try:
            renoms = json.loads(b.param("titres_synthese") or "{}")
        except ValueError:
            renoms = {}
        titres = {}
        for e in sorted(x for x in renoms if x <= ex):
            titres.update(renoms[e])
        return [(l, k, titres.get(k) or t) for l, k, t in calc.COLONNES_ANNUELLES]

    @r("POST", r"/api/suivi/synthese/titre")
    def r_syn_titre(b, corps, q):
        """Renomme une colonne de la synthèse à partir d'un exercice (titre vide : le nom d'origine)."""
        ex, cle, titre = corps["exercice"], corps.get("cle") or "", (corps.get("titre") or "").strip()
        origine = {k: t for _, k, t in calc.COLONNES_ANNUELLES}
        if cle not in origine:
            raise ErreurUtilisateur("Colonne inconnue : %s" % cle)
        try:
            renoms = json.loads(b.param("titres_synthese") or "{}")
        except ValueError:
            renoms = {}
        renoms.setdefault(ex, {})[cle] = titre or origine[cle]
        b.set_param("titres_synthese", json.dumps(renoms, ensure_ascii=False))
        return {"ok": True}

    @r("GET", r"/api/suivi/commentaires")
    def r_commentaires(b, corps, q):
        """Commentaires des cases (mois : « m:<ligne>:<colonne> », synthèse : « s:<exercice>:<ligne>:<colonne> »)."""
        try:
            return {"commentaires": json.loads(b.param("commentaires_cases") or "{}")}
        except ValueError:
            return {"commentaires": {}}

    @r("POST", r"/api/suivi/commentaires")
    def r_commentaire(b, corps, q):
        """Ajoute, modifie ou supprime (texte vide) le commentaire d'une case."""
        cle, texte = str(corps.get("cle") or ""), (corps.get("texte") or "").strip()
        if not cle:
            raise ErreurUtilisateur("Case inconnue.")
        try:
            coms = json.loads(b.param("commentaires_cases") or "{}")
        except ValueError:
            coms = {}
        if texte:
            coms[cle] = texte
        else:
            coms.pop(cle, None)
        b.set_param("commentaires_cases", json.dumps(coms, ensure_ascii=False))
        return {"ok": True}

    @r("POST", r"/api/suivi/synthese/objectif")
    def r_syn_objectif(b, corps, q):
        """Moyenne à atteindre d'une colonne de la synthèse (cle : ca_ht, marge_brute, benefice_ht…) ; valeur vide :
        aucune."""
        cle = corps.get("cle") or ""
        if cle not in {k for _, k, _ in calc.COLONNES_ANNUELLES}:
            raise ErreurUtilisateur("Colonne inconnue : %s" % cle)
        b.set_objectif_synthese(cle, lire_nombre(corps.get("valeur") or ""))
        return {"ok": True}

    @r("POST", r"/api/suivi/synthese/exercice")
    def r_syn_ex(b, corps, q):
        ex, champ = corps["exercice"], corps["champ"]
        v = lire_nombre(corps.get("valeur"))
        if champ == "tresorerie_initiale":
            b.maj_exercice(ex, tresorerie_initiale=v)
        elif champ == "tva_reliquat":
            b.maj_exercice(ex, tva_reliquat=v or 0)
        return {"ok": True}

    @r("GET", r"/api/suivi/comparaison")
    def r_comp(b, corps, q):
        ex = q.get("exercice") or exercice_courant(b)
        return {"comp": calc.comparaison(b, ex), "exercice": ex}

    @r("POST", r"/api/suivi/historique")
    def r_histo(b, corps, q):
        a, ligne = corps["annee"], int(corps["ligne"])
        v = lire_nombre(corps.get("valeur"))
        if ligne == 0:
            b.set_historique(a, "marge_brute", 0, v)
        elif ligne == 2:
            b.set_historique(a, "ca", 0, v)
        elif 3 <= ligne <= 14:
            b.set_historique(a, "benefice", ligne - 2, v)
        return {"ok": True}

    @r("POST", r"/api/suivi/cloturer")
    def r_cloturer(b, corps, q):
        calc.cloturer_exercice(b, corps["exercice"])
        return {"ok": True}

    # -------- analyse du dossier (en arrière-plan, avec progression)
    @route("POST", r"/api/suivi/analyser")
    def r_analyser(c, corps, q):
        if not base_existe():
            raise ErreurUtilisateur("Le suivi n'est pas en place.")
        if ANALYSE.get("en_cours"):
            return {"en_cours": True}
        with VERROU:
            b = base()
            maitre = b.param("dossier_maitre")
            if not maitre or not os.path.isdir(maitre):
                raise ErreurUtilisateur("Dossier des factures introuvable : vérifiez-le dans ⚙ Paramètres.")
            mode = corps.get("mode")
            choix = b.param("analyser_seulement")
            seulement, recent = "", None
            if mode == "rapide" or (mode is None and not choix):
                recent = service.date_limite_recente()
            elif mode is None and choix != "tout":
                seulement = choix
        ANALYSE.clear()
        ANALYSE.update(
            en_cours=True,
            i=0,
            n=0,
            nom="Recherche des nouveaux fichiers…",
            rapport=None,
            erreur=None,
            recent=recent,
            silencieux=bool(corps.get("silencieux")),
        )

        def prog(i, n, nom):
            ANALYSE.update(i=i, n=n, nom=nom)

        def tache():
            try:
                with VERROU:
                    bb = base()
                    rap = service.analyser_dossier(
                        bb, bb.param("dossier_maitre"), prog, bb.param("analyser_depuis"), seulement, recent
                    )
                    ANALYSE["rapport"] = resume_analyse(bb, rap, recent, exercice_courant(bb))
            except Exception as e:
                _journal("Suivi (analyse) : " + traceback.format_exc())
                ANALYSE["erreur"] = str(e)
            finally:
                ANALYSE["en_cours"] = False

        threading.Thread(target=tache, daemon=True).start()
        return {"en_cours": True}

    @route("GET", r"/api/suivi/analyse")
    def r_analyse(c, corps, q):
        return {k: ANALYSE.get(k) for k in ("en_cours", "i", "n", "nom", "rapport", "erreur", "silencieux")}

    def resume_analyse(b, rap, recent, ex_aff):
        nf, nr = len(rap["factures"]), len(rap["releves"])
        douteuses = sum(1 for i in rap["factures"] if (b.ecriture(i) or {}).get("doutes"))
        par_ex = {}
        for i in rap["factures"]:
            e = b.ecriture(i)
            if e and e.get("mois"):
                k = service.exercice_pour_date(e["mois"])
                par_ex[k] = par_ex.get(k, 0) + 1
        rp = rap.get("rapprochement", {})
        msg = (
            "%d nouvelle(s) facture(s) ajoutée(s), dont %d avec des valeurs à vérifier (en jaune).\n"
            "%d nouveau(x) relevé(s) bancaire(s).\n" % (nf, douteuses, nr)
        )
        if rp:
            msg += (
                "\nRapprochement bancaire : %d opération(s) reliée(s) à des factures, %d ligne(s) créée(s) "
                "(URSSAF, frais…), %d opération(s) à traiter dans l'onglet Banque."
                % (rp.get("lies", 0), rp.get("crees", 0), rp.get("restants", 0))
            )
        if len(par_ex) > 1 or (par_ex and ex_aff not in par_ex):
            msg += "\n\nRépartition par exercice (d'après la date de facture) : " + ", ".join(
                "%s : %d" % (k, v) for k, v in sorted(par_ex.items())
            )
        if rap.get("relues"):
            msg += (
                "\n\n%d ligne(s) aux montants incertains relue(s) avec la lecture améliorée (ex. factures Sonepar)."
                % rap["relues"]
            )
        if rap["erreurs"]:
            msg += "\n\nFichiers non lus :\n" + "\n".join(rap["erreurs"][:10])
        if recent:
            msg += (
                "\n\n(Analyse rapide : seuls les fichiers datés depuis le %s ont été lus. "
                "Choisissez « Analyse complète » à côté du bouton pour tout relire.)" % fmt_date(recent)
            )
        rien = not (nf or nr or rap["erreurs"] or rap.get("relues"))
        return {"message": msg, "rien": rien, "premiere": msg.split("\n")[0], "recent": recent}

    # -------- recherche, contrôle d'un dossier
    @r("GET", r"/api/suivi/recherche")
    def r_recherche(b, corps, q):
        qq = cle_nom(q.get("q", ""))
        if len(qq) < 2:
            return {"lignes": [], "supprimes": []}
        rapp = b.ecritures_rapprochees()
        out = []
        for e in b.toutes_ecritures():
            texte = "%s %s %s %s %s %s" % (
                e.get("tiers"),
                e.get("numero"),
                e.get("objet"),
                os.path.basename(e.get("fichier") or ""),
                fmt_montant(e.get("ttc")),
                e.get("ttc"),
            )
            if qq in cle_nom(texte):
                m = e.get("mois") or ""
                out.append(
                    {
                        "id": e["id"],
                        "mois": "%s %s" % (nom_mois(m), m[:4]) if m else "",
                        "tiers": e.get("tiers") or "",
                        "numero": e.get("numero") or "",
                        "objet": e.get("objet") or "",
                        "ttc": e.get("ttc"),
                        "pointe": e["id"] in rapp,
                        "fichier": os.path.basename(e.get("fichier") or ""),
                    }
                )
        sup = [
            os.path.basename(x[0])
            for x in b.cx.execute("SELECT chemin FROM fichiers WHERE statut='supprime'")
            if qq in cle_nom(os.path.basename(x[0]))
        ]
        return {"lignes": out, "supprimes": sup}

    @r("GET", r"/api/suivi/ligne/(\d+)")
    def r_une_ligne(b, corps, q, eid):
        e = b.ecriture(int(eid))
        if not e:
            raise Erreur("Ligne introuvable.")
        return {"ligne": e, "exercice": service.exercice_pour_date(e["mois"]) if e.get("mois") else None}

    @r("POST", r"/api/suivi/controle")
    def r_controle(b, corps, q):
        d = corps.get("dossier")
        if not d:
            d = choisir(
                "Dossier à contrôler (ex. Facture fournisseur de novembre)", dossier=True, initial=b.param("dossier_maitre")
            )
            if not d:
                return {"annule": True}
        lst = service.controle_dossier(b, os.path.normpath(d))
        mois_vus, lignes = {}, set()
        for x in lst:
            if x.get("eid"):
                lignes.add(x["eid"])
            if x.get("mois"):
                mois_vus[x["mois"]] = mois_vus.get(x["mois"], 0) + 1
            rouge = not (x["etat"].startswith("Ligne en") and "même ligne" not in x["etat"])
            m_dos = service.mois_du_dossier(x["fichier"])
            if x.get("mois") and m_dos and x["mois"] != m_dos:
                rouge = True
                x["etat"] += " (dossier : %s %s)" % (nom_mois(m_dos), m_dos[:4])
            x["rouge"] = rouge
            x["nom"] = os.path.basename(x["fichier"])
        rep = ", ".join("%s %s : %d" % (nom_mois(m), m[:4], n) for m, n in sorted(mois_vus.items()))
        return {"dossier": d, "fichiers": lst, "nb_lignes": len(lignes), "repartition": rep}

    @r("POST", r"/api/suivi/controle/action")
    def r_controle_action(b, corps, q):
        a, fichiers = corps.get("action"), corps.get("fichiers") or []
        n, autres = 0, []
        if a == "ranger":
            for x in fichiers:
                m = service.mois_du_dossier(x["fichier"])
                if not x.get("eid") or not m:
                    autres.append(os.path.basename(x["fichier"]))
                    continue
                service.ranger_dans_mois(b, x["eid"], m)
                n += 1
        elif a == "reimporter":
            for x in fichiers:
                if not x["fichier"].lower().endswith(".pdf"):
                    continue
                try:
                    service.reimporter_fichier(b, x["fichier"])
                    n += 1
                except Exception as ex:
                    autres.append("%s : %s" % (os.path.basename(x["fichier"]), ex))
            if n:
                rappro.rapprocher(b)
        elif a == "ouvrir":
            return ouvrir_fichier(fichiers[0]["fichier"] if fichiers else "")
        return {"n": n, "autres": autres}

    @route("POST", r"/api/suivi/ouvrir")
    def r_ouvrir(c, corps, q):
        try:
            return ouvrir_fichier(corps.get("chemin"))
        except Erreur as e:
            raise ErreurUtilisateur(str(e))

    # -------- paramètres
    CHAMPS_PARAM = [
        ("coef_salaire_brut", "Coefficient salaire net → brut"),
        ("montant_simulation_salaire", "Montant retiré pour simuler un salaire net de 2000 € (€/mois)"),
        ("taux_cotisation_annee_suivante", "Taux des cotisations à payer l'année suivante"),
        ("moyenne_a_atteindre", "Moyenne à atteindre du bénéfice HT (€ par mois, aussi dans la synthèse annuelle)"),
    ]

    @r("GET", r"/api/suivi/parametres")
    def r_params(b, corps, q):
        return {
            "dossier_maitre": b.param("dossier_maitre"),
            "champs": [[k, lib, b.param(k).replace(".", ",")] for k, lib in CHAMPS_PARAM],
            "exercice_reference": b.param("exercice_reference"),
            "references": sorted(b.historique()),
            "analyse_au_demarrage": b.param("analyse_au_demarrage", "1") == "1",
            "sauvegarde": b.param("dossier_sauvegarde_fermeture") or "",
            "nb_supprimes": b.cx.execute("SELECT COUNT(*) FROM fichiers WHERE statut='supprime'").fetchone()[0],
            "mois_debut_exercice": int(b.param("mois_debut_exercice") or 10),
            "nb_formules": len(F.modifiees(b)),
            "chemin": b.chemin,
            "banque_ignorees": b.param("banque_lignes_ignorees") or "",
            "dfartisan_depuis": b.param("dfartisan_depuis"),
        }

    @r("POST", r"/api/suivi/parametres")
    def r_params_ok(b, corps, q):
        for k, _ in CHAMPS_PARAM:
            n = lire_nombre(corps.get(k))
            if n is not None:
                b.set_param(k, n)
        if corps.get("exercice_reference"):
            b.set_param("exercice_reference", corps["exercice_reference"])
        sauv = (corps.get("sauvegarde") or "").strip().strip('"')
        maitre = (corps.get("dossier_maitre") or "").strip().strip('"')
        if sauv:
            if not os.path.isdir(sauv):
                raise Erreur("Le dossier de sauvegarde n'existe pas.")
            try:
                dans = maitre and os.path.commonpath([os.path.abspath(sauv), os.path.abspath(maitre)]) == os.path.abspath(maitre)
            except ValueError:
                dans = False
            if dans:
                raise Erreur(
                    "Choisissez un dossier de sauvegarde en dehors du dossier des factures "
                    "(le logiciel n'écrit jamais dans le dossier des factures)."
                )
        b.set_param("dossier_sauvegarde_fermeture", sauv)
        b.set_param("analyse_au_demarrage", "1" if corps.get("analyse_au_demarrage") else "0")
        if corps.get("mois_debut_exercice"):
            m = int(corps["mois_debut_exercice"])
            if 1 <= m <= 12 and str(m) != b.param("mois_debut_exercice"):
                b.set_param("mois_debut_exercice", str(m))
                regler_exercice(b)
                ex = exercice_du_jour()
                service.assurer_exercice(b, ex)
                b.set_param("exercice_courant", ex)
        if "banque_ignorees" in corps:
            from suivi import banque as _banque

            texte = "\n".join(l.strip() for l in str(corps.get("banque_ignorees") or "").splitlines() if l.strip())
            b.set_param("banque_lignes_ignorees", texte)
            _banque.regler_entetes(texte)
        if corps.get("dfartisan_depuis"):
            b.set_param("dfartisan_depuis", lire_date(corps["dfartisan_depuis"]) or corps["dfartisan_depuis"])
        ancien = b.param("dossier_maitre")
        b.set_param("dossier_maitre", maitre)
        return {"ok": True, "relancer": bool(maitre and maitre != ancien and os.path.isdir(maitre))}

    @r("POST", r"/api/suivi/reimporter-supprimes")
    def r_reimp(b, corps, q):
        return {"n": service.reimporter_supprimes(b)}

    @r("POST", r"/api/suivi/sauvegarder")
    def r_sauver(b, corps, q):
        sauv = (b.param("dossier_sauvegarde_fermeture") or "").strip()
        if not sauv or not os.path.isdir(sauv):
            raise Erreur("Choisissez d'abord le dossier de sauvegarde (⚙ Paramètres).")
        return {"chemin": b.sauvegarder_vers(sauv)}

    @r("POST", r"/api/suivi/ancien-excel")
    def r_ancien(b, corps, q):
        chemin = corps.get("chemin")
        if not chemin:
            raise Erreur("Choisissez le fichier.")
        try:
            d = import_excel.lire(chemin)
        except Exception as ex:
            raise Erreur("Le fichier n'a pas pu être lu :\n%s" % ex)
        if not corps.get("confirmer"):
            n = sum(len(v["lignes"]) for v in d["mois"].values())
            deja = sum(len(b.ecritures_mois(m)) for m in d["mois"])
            msg = (
                "Année fiscale %s : %d ligne(s) dans %d mois.\n" % (d["exercice"], n, len(d["mois"]))
                + (
                    "Trésorerie initiale : %s €\n" % fmt_montant(d["tresorerie_initiale"])
                    if d.get("tresorerie_initiale") is not None
                    else ""
                )
                + (
                    "TVA restant de l'année précédente : %s €\n" % fmt_montant(d["tva_reliquat"])
                    if d.get("tva_reliquat") is not None
                    else ""
                )
                + (
                    "\nLe logiciel a déjà %d ligne(s) pour ces mois (PDF, relevés) : celles qui correspondent à une ligne "
                    "de l'Excel (même mois, même montant TTC, même tiers) sont complétées avec les valeurs de l'Excel "
                    "(PDF et pointage gardés) ; les autres sont signalées en jaune.\n" % deja
                    if deja
                    else ""
                )
                + "\nLe fichier Excel n'est pas modifié. Reprendre ces lignes ?"
            )
            return {"question": msg}
        st = import_excel.importer(b, d)
        rappro.fusionner_lignes_creees(b)
        rappro.rapprocher(b)
        b.set_param("exercice_courant", d["exercice"])
        return {
            "message": "%s : %d ligne(s) ajoutée(s), %d ligne(s) existante(s) complétée(s)"
            % (d["exercice"], st["ajoutees"], st["completees"])
            + (
                ", %d ligne(s) absente(s) de l'Excel signalée(s) en jaune (doublon ou ligne en trop ?)" % st["signalees"]
                if st["signalees"]
                else ""
            )
            + "."
        }

    @r("POST", r"/api/suivi/synchroniser")
    def r_synchro(b, corps, q):
        """Toutes les factures validées de DF artisan depuis la date de départ : lignes créées ou mises à jour."""
        n = 0
        depuis = b.param("dfartisan_depuis") or ""
        for i in c_df_factures(depuis):
            if synchroniser_facture(charger_document(i)):
                n += 1
        return {"n": n}

    def c_df_factures(depuis):
        cx = dfdb.connexion()
        try:
            ids = [
                r["id"]
                for r in cx.execute(
                    "SELECT id FROM documents WHERE type IN ('facture','avoir') AND emise_le IS NOT NULL "
                    "AND COALESCE(origine,'')<>'batifree' AND date_doc>=? ORDER BY date_doc, id",
                    (depuis,),
                )
            ]
        finally:
            cx.close()
        for i in ids:
            yield i

    # -------- formules
    @r("GET", r"/api/suivi/formules")
    def r_formules(b, corps, q):
        try:
            perso = json.loads(b.param("formules_perso", "") or "{}")
        except ValueError:
            perso = {}
        return {"indicateurs": [[k, lib, d, x] for k, lib, d, x in F.INDICATEURS], "perso": perso}

    @r("POST", r"/api/suivi/formules/tester")
    def r_formules_test(b, corps, q):
        f = corps.get("formules") or {}
        err = F.verifier_tout(f)
        if err:
            return {"erreur": err}
        mois, k = corps.get("mois"), corps.get("k")
        if mois and k:
            v = F.Calcul(b.ecritures_mois(mois), b.mensuel(mois), b, f).indicateur(k)
            return {"valeur": v, "nom": "%s %s" % (nom_mois(mois), mois[:4])}
        return {"ok": True}

    @r("POST", r"/api/suivi/formules")
    def r_formules_ok(b, corps, q):
        perso = {k: v for k, v in (corps.get("perso") or {}).items() if v and F._norm(v) != F._norm(F.DEFAUT.get(k, ""))}
        b.set_param("formules_perso", json.dumps(perso, ensure_ascii=False))
        return {"ok": True}

    # -------- export Excel
    @r("POST", r"/api/suivi/exporter")
    def r_exporter(b, corps, q):
        ex = corps.get("exercice") or exercice_courant(b)
        nom = "Suivi %s - export du %s.xlsx" % (ex, datetime.now().strftime("%Y-%m-%d %Hh%M"))
        init = os.path.join(os.path.expanduser("~"), "Documents")
        chemin = choisir("Exporter vers Excel", [["Classeur Excel", "*.xlsx"]], initial=os.path.join(init, nom), enregistrer=True)
        if not chemin:
            return {"annule": True}
        if not chemin.lower().endswith(".xlsx"):
            chemin = os.path.splitext(chemin)[0] + ".xlsx"
        if os.path.exists(chemin):
            racine, ext = os.path.splitext(chemin)
            i = 2
            while os.path.exists("%s (%d)%s" % (racine, i, ext)):
                i += 1
            chemin = "%s (%d)%s" % (racine, i, ext)
        export.exporter(b, ex, chemin)
        return {"chemin": chemin}

    # -------- listes, règles, lignes récurrentes
    @r("GET", r"/api/suivi/listes")
    def r_listes(b, corps, q):
        return {
            "natures": b.liste("nature"),
            "fournisseurs": b.liste("fournisseur"),
            "regles": b.regles_banque(),
            "recurrences": b.recurrences(),
            "tiers": tiers_et_clients(b),
        }

    @r("POST", r"/api/suivi/listes")
    def r_listes_ok(b, corps, q):
        b.set_liste("nature", [x.strip() for x in corps.get("natures") or [] if x.strip()])
        b.set_liste("fournisseur", [x.strip() for x in corps.get("fournisseurs") or [] if x.strip()])
        b.cx.execute("DELETE FROM regles_banque")
        for x in corps.get("regles") or []:
            if str(x.get("motif") or "").strip():
                b.ajouter_regle_banque(
                    str(x["motif"]),
                    str(x.get("tiers") or ""),
                    str(x.get("nature") or ""),
                    str(x.get("objet") or ""),
                    str(x.get("action") or "") or "creer",
                )
        b.commit()
        recs = []
        import re as _re

        for d in corps.get("recurrences") or []:
            if not str(d.get("tiers") or "").strip():
                continue
            d = dict(d)
            d["ht"] = lire_nombre(d.get("ht"))
            d["taux"] = lire_nombre(d.get("taux")) or 0
            try:
                d["jour"] = int(d.get("jour") or 1)
            except ValueError:
                d["jour"] = 1
            for k in ("debut", "fin"):
                v = str(d.get(k) or "").replace("/", "-")
                m = _re.match(r"^(\d{1,2})-(\d{4})$", v)
                d[k] = "%s-%02d" % (m.group(2), int(m.group(1))) if m else v
            recs.append(d)
        b.enregistrer_recurrences(recs)
        rapport = []
        n = service.generer_recurrences(b, rapport=rapport)
        return {
            "message": "Listes, règles et lignes récurrentes enregistrées."
            + (" %d ligne(s) récurrente(s) ajoutée(s)." % n if n else ""),
            "remarques": rapport,
        }

    @r("POST", r"/api/suivi/recurrence/recreer")
    def r_recurrence_recreer(b, corps, q):
        n = service.recreer_recurrence(b, int(corps["id"]))
        return {"n": n}

    # -------- banque
    @r("GET", r"/api/suivi/banque")
    def r_banque(b, corps, q):
        rid = q.get("releve")
        rid = int(rid) if rid and rid != "tous" else None
        releves = [
            {
                "id": x["id"],
                "date_arrete": x["date_arrete"],
                "controle": x["controle"] or "",
                "fichier": os.path.basename(x["fichier"] or ""),
                "total_debit": x["total_debit"],
                "total_credit": x["total_credit"],
                "ecart": (x["controle"] or "").startswith(("ÉCART", "Totaux")) or "≠" in (x["controle"] or ""),
            }
            for x in b.releves()
        ]
        ops = []
        for o in b.operations(rid):
            prop = {}
            try:
                prop = json.loads(o["proposition"] or "{}")
            except ValueError:
                pass
            liens = []
            for eid in b.rapprochements_operation(o["id"]):
                e = b.ecriture(eid)
                if e:
                    liens.append(
                        ("%s %s (%s)" % (e.get("tiers") or "?", e.get("numero") or "", fmt_montant(e.get("ttc")))).replace(
                            "  ", " "
                        )
                    )
            if prop.get("type") == "salaire":
                liens = ["Salaire net du mois"]
            elif prop.get("type") in rappro.VALEURS_MOIS:
                liens = [rappro.LIBELLES_VALEURS_MOIS[prop["type"]] + " (valeur du mois)"]
            expl = prop.get("raison", "")
            if o["doute"]:
                expl = (o["doute"] + " — " + expl) if expl else o["doute"]
            ops.append(dict(o, etat=cle_etat(o), liens=" + ".join(liens), explication=expl))
        return {"releves": releves, "operations": ops, "compte": etat_banque(b)}

    @r("POST", r"/api/suivi/banque/action")
    def r_banque_action(b, corps, q):
        a, ids = corps.get("action"), [int(i) for i in corps.get("ids") or []]
        if a == "valider":
            for oid in ids:
                o = b.operation(oid)
                if o and o["statut"] == "auto":
                    b.maj_operation(oid, statut="valide")
                    for eid in b.rapprochements_operation(oid):
                        e = b.ecriture(eid)
                        if e:
                            d = dict(e.get("doutes") or {})
                            d.pop("date_paiement", None)
                            b.maj_ecriture(eid, doutes=d)
            reporter_paiements_df(b)
        elif a == "ignorer":
            for oid in ids:
                rappro.annuler(b, oid)
                b.maj_operation(oid, statut="ignore", proposition=json.dumps({"type": "ignorer", "raison": "Ignoré à la main"}))
        elif a == "annuler":
            for oid in ids:
                rappro.annuler(b, oid)
        elif a == "relancer":
            rappro.fusionner_lignes_creees(b)
            st = rappro.rapprocher(b)
            reporter_paiements_df(b)
            return {
                "message": "Rapprochement : %d liée(s), %d ligne(s) créée(s), %d restante(s) à traiter."
                % (st["lies"], st["crees"], st["restants"])
            }
        elif a == "ouvrir_releve":
            x = b.cx.execute("SELECT fichier FROM releves WHERE id=?", (ids[0],)).fetchone() if ids else None
            return ouvrir_fichier(x[0] if x else "")
        elif a == "retirer_releve":
            service.supprimer_releve(b, ids[0])
        elif a in ("salaire", "valeur_mois"):
            # opération sans facture comptée dans une valeur du mois : salaire net versé, paiement ou remboursement de TVA,
            # remboursement de l'apport (et règle pour les prochains relevés, si demandé)
            t = "salaire" if a == "salaire" else str(corps.get("type") or "")
            if t not in rappro.VALEURS_MOIS:
                raise Erreur("Type inconnu.")
            mois = set()
            for oid in ids:
                rappro.annuler(b, oid)
                op = b.operation(oid)
                rappro.appliquer(
                    b,
                    op,
                    {"type": t, "confiance": "forte", "raison": rappro.LIBELLES_VALEURS_MOIS[t] + " (choisi à la main)"},
                    statut="valide",
                )
                mois.add((op["date_op"] or "")[:7])
            motif = (corps.get("motif") or "").strip().lower()
            if corps.get("regle") and motif:
                b.ajouter_regle_banque(motif, "", "", rappro.LIBELLES_VALEURS_MOIS[t], t)
            b.commit()
            return {
                "ok": True,
                "message": "%d opération(s) comptée(s) en « %s » (%s)"
                % (len(ids), rappro.LIBELLES_VALEURS_MOIS[t], ", ".join(sorted(m for m in mois if m))),
            }
        elif a == "totaux_releve":
            # totaux du relevé saisis à la main (quand ils n'ont pas été lus) : contrôle refait, opérations inchangées
            td, tc = lire_nombre(corps.get("total_debit")), lire_nombre(corps.get("total_credit"))
            if td is None or tc is None:
                raise Erreur("Indiquez le total des débits et le total des crédits du relevé.")
            td, tc = round(float(td), 2), round(float(tc), 2)
            ops = b.operations(ids[0])
            d = round(sum(o["montant"] or 0 for o in ops if o["sens"] == "débit"), 2)
            c = round(sum(o["montant"] or 0 for o in ops if o["sens"] == "crédit"), 2)
            if abs(d - td) < 0.005 and abs(c - tc) < 0.005:
                msg = "OK : les totaux saisis correspondent"
            else:
                msg = "ÉCART : débits lus %.2f / saisis %.2f — crédits lus %.2f / saisis %.2f" % (d, td, c, tc)
            b.cx.execute("UPDATE releves SET total_debit=?, total_credit=?, controle=? WHERE id=?", (td, tc, msg, ids[0]))
            b.commit()
            return {"ok": True, "message": msg}
        return {"ok": True}

    @r("POST", r"/api/suivi/banque/modifier")
    def r_banque_modif(b, corps, q):
        oid, col, val = int(corps["id"]), corps["col"], corps.get("valeur")
        if col == "date":
            d = lire_date(val)
            if d:
                b.maj_operation(oid, date_op=d)
        elif col == "libelle":
            b.maj_operation(oid, libelle=str(val))
        elif col in ("debit", "credit"):
            v = lire_nombre(val)
            if v is None and str(val or "").strip():
                raise Erreur("Nombre non compris : %s" % val)
            if v is None:
                autre = lire_nombre(corps.get("autre"))
                if autre is None:
                    return {"ok": True}
                b.maj_operation(oid, montant=autre, sens="crédit" if col == "debit" else "débit", doute="")
            else:
                b.maj_operation(oid, montant=v, sens="débit" if col == "debit" else "crédit", doute="")
            rappro.annuler(b, oid)
        return {"ok": True}

    @r("GET", r"/api/suivi/banque/factures/(\d+)")
    def r_banque_factures(b, corps, q, oid):
        op = b.operation(int(oid))
        rapp = b.ecritures_rapprochees()
        deja = set(b.rapprochements_operation(op["id"]))
        type_avoir = "fournisseur" if op["sens"] == "débit" else "client"
        filtre = cle_nom(q.get("filtre", ""))
        if filtre:
            # recherche tapée : toutes les lignes (clients et fournisseurs, payées ou non), n° avec ou sans « FAC »
            chiffres = re.sub(r"\D", "", filtre)
            lst = [
                e
                for e in b.toutes_ecritures()
                if filtre in cle_nom("%s %s %s" % (e.get("tiers"), e.get("numero"), e.get("objet")))
                or filtre in cle_nom(fmt_montant(e.get("ttc")))
                or (len(chiffres) >= 2 and chiffres == re.sub(r"\D", "", str(e.get("numero") or "")))
            ]
        else:
            lst = [
                e
                for e in b.toutes_ecritures()
                if (e.get("sens") or "") == op["sens"] or (e.get("type_tiers") or "") == type_avoir
            ]
            if q.get("tous") != "1":
                lst = [e for e in lst if (e["id"] not in rapp and not e.get("date_paiement")) or e["id"] in deja]
        lib = op["libelle"] or ""
        lst.sort(
            key=lambda e: (
                -rappro.indice_nom(lib, e.get("tiers") or ""),
                abs((e.get("ttc") or 0) - (op["montant"] or 0)) > 0.005,
                e.get("date_facture") or "",
            )
        )
        out = []
        for e in lst[:400]:
            d = e.get("doutes") or {}
            out.append(
                dict(
                    e,
                    _doute=bool({"ht", "ttc", "tva", "taux"} & set(d)) or e.get("ttc") is None,
                    _valeur=(e.get("ttc") or 0) if (e.get("sens") or "") == op["sens"] else -(e.get("ttc") or 0),
                )
            )
        return {"operation": op, "factures": out, "deja": sorted(deja)}

    @r("POST", r"/api/suivi/banque/lier")
    def r_banque_lier(b, corps, q):
        # une ou plusieurs opérations (ex. petits prélèvements) reliées aux mêmes factures
        ops = [int(i) for i in (corps.get("ops") or [corps["id"]])]
        ids = [int(i) for i in corps.get("ids") or []]
        for oid in ops:
            if corps.get(
                "inverser_sens"
            ):  # opération lue dans le mauvais sens (débit au lieu de crédit…) : corrigée avant le lien
                op = b.operation(oid)
                b.maj_operation(op["id"], sens="crédit" if op["sens"] == "débit" else "débit")
            rappro.lier_manuellement(b, oid, ids)
        reporter_paiements_df(b)
        return {"ok": True}

    @r("POST", r"/api/suivi/montants")
    def r_montants(b, corps, q):
        eid = int(corps["eid"])
        ht, taux, ttc = (lire_nombre(corps.get(k)) for k in ("ht", "taux", "ttc"))
        if ttc is None and ht is not None and taux is not None:
            ttc = round(ht * (1 + taux / 100), 2)
        if ht is None and ttc is not None and taux is not None:
            ht = round(ttc / (1 + taux / 100), 2)
        if ht is None or ttc is None:
            raise Erreur("Indiquez au moins le HT et le taux, ou le TTC et le taux.")
        e = b.ecriture(eid)
        d = {k: v for k, v in (e.get("doutes") or {}).items() if k not in ("ht", "ttc", "tva", "taux")}
        b.maj_ecriture(
            eid,
            ht=ht,
            ttc=ttc,
            tva=round(ttc - ht, 2),
            taux=taux if taux is not None else (round((ttc / ht - 1) * 100, 2) if ht else 0),
            doutes=d,
        )
        return {"ok": True}

    @r("POST", r"/api/suivi/banque/creer")
    def r_banque_creer(b, corps, q):
        oid = int(corps["id"])
        tiers = (corps.get("tiers") or "").strip()
        if not tiers:
            raise Erreur("Indiquez le tiers.")
        rappro.annuler(b, oid)
        op = b.operation(oid)
        taux = lire_nombre(corps.get("taux")) or 0.0
        nature, objet = (corps.get("nature") or "").strip(), (corps.get("objet") or "").strip()
        prop = {
            "type": "creer",
            "confiance": "forte",
            "raison": "Ligne créée à la main",
            "ecriture": {"tiers": tiers, "nature": nature, "objet": objet},
        }
        rappro.appliquer(b, op, prop, statut="valide")
        for eid in b.rapprochements_operation(op["id"]):
            ttc = op["montant"]
            ht = round(ttc / (1 + taux / 100), 2)
            b.maj_ecriture(eid, taux=taux, ht=ht, tva=round(ttc - ht, 2), doutes={})
        b.memoriser_tiers(tiers, nature, "fournisseur" if op["sens"] == "débit" else "client")
        if corps.get("regle") and (corps.get("motif") or "").strip():
            b.ajouter_regle_banque(corps["motif"], tiers, nature, objet, "creer")
        return {"ok": True}

    @r("GET", r"/api/suivi/banque/motif/(\d+)")
    def r_motif(b, corps, q, oid):
        op = b.operation(int(oid))
        return {
            "motif": rappro.motif_libelle(op["libelle"] or ""),
            "operation": op,
            "tiers": tiers_et_clients(b),
            "natures": b.liste("nature"),
        }

    @r("POST", r"/api/suivi/banque/importer")
    def r_banque_importer(b, corps, q):
        chemin = (corps.get("chemin") or "").strip()
        if not chemin:
            raise Erreur("Choisissez le fichier.")
        try:
            rid, msg = service.importer_fichier_banque(b, os.path.normpath(chemin))
            if rid:
                st = rappro.rapprocher(b)
                reporter_paiements_df(b)
                msg += (
                    "\n\nRapprochement bancaire : %d opération(s) reliée(s) à des factures, %d ligne(s) créée(s), "
                    "%d à traiter ici." % (st["lies"], st["crees"], st["restants"])
                )
        except Erreur:
            raise
        except Exception as ex:
            raise Erreur("Le fichier n'a pas pu être lu :\n%s" % ex)
        return {"message": msg, "importe": bool(rid)}

    # -------- suivi de chantier (temps passé) : tableau libre façon Excel, colonnes et formules réglables
    # (rubrique « Chantiers » de la colonne de gauche : données dans la base de DF artisan, pas dans celle du suivi)
    def rdf(methode, motif):
        def deco(f):
            def g(c, corps, q, *a):
                try:
                    return f(_ConfigDF(c), corps, q, *a)
                except Erreur as e:
                    raise ErreurUtilisateur(str(e))

            route(methode, motif)(g)
            return f

        return deco

    @rdf("GET", r"/api/chantiers")
    def r_chantier(b, corps, q):
        table_chantier(b)
        cols = json.loads(b.param("chantier_colonnes", "") or "null") or COLONNES_CHANTIER
        params = json.loads(b.param("chantier_params", "") or "null") or PARAMS_CHANTIER
        lignes = [
            dict(json.loads(v or "{}"), _id=i)
            for i, v in b.cx.execute("SELECT id, valeurs FROM suivi_chantier ORDER BY ordre, rowid")
        ]
        # (avant : le « temps total » calculé était relié au temps passé du devis ; maintenant chaque temps a sa colonne)
        if migrer_temps_chantier(cols):
            b.set_param("chantier_colonnes", json.dumps(cols, ensure_ascii=False))
        # temps notés dans un devis de DF artisan (intervention, relevé et devis, trajets) : repris dans une case vide
        # de la ligne (jamais par-dessus une valeur tapée ici)
        c_num = colonnes_source(cols, "numero")
        liees = [(src, colonnes_source(cols, src)) for src in ("temps_passe", "temps_devis", "trajet")]
        liees = [(src, cid) for src, cid in liees if cid]
        if c_num and liees:
            for l in lignes:
                auto = l.get("auto") if isinstance(l.get("auto"), list) else []
                # (lignes d'avant la 0.68.14 : pas touchées — seulement si on les modifie, ici ou depuis le devis)
                if not l.get(c_num) or not l.get("liee"):
                    continue
                dv = None
                change = False
                for src, cid in liees:
                    if l.get(cid) not in (None, "") and cid not in auto:
                        continue
                    dv = dv or devis_du_numero(b.cx, l[c_num]) or {}
                    if dv.get(src) is None:
                        continue
                    v = ("%g" % dv[src]).replace(".", ",")
                    if l.get(cid) != v:
                        l[cid] = v
                        auto = sorted(set(auto) | {cid})
                        l["auto"] = auto
                        change = True
                if change:
                    vals = {k: x for k, x in l.items() if not k.startswith("_")}
                    b.cx.execute(
                        "UPDATE suivi_chantier SET valeurs=? WHERE id=?", (json.dumps(vals, ensure_ascii=False), l["_id"])
                    )
            b.commit()
        try:  # exercice de la comptabilité (filtre par exercice)
            mde = (
                int(base().param("mois_debut_exercice") or 10)
                if base_existe()
                else int(
                    (
                        json.loads((b.cx.execute("SELECT valeur FROM parametres WHERE cle='entreprise'").fetchone() or ["{}"])[0])
                        or {}
                    ).get("debut_exercice")
                    or 1
                )
            )
        except Exception:
            mde = 10
        return {"colonnes": cols, "params": params, "lignes": lignes, "mois_debut_exercice": mde}

    @rdf("GET", r"/api/chantiers/doublon")
    def r_chantier_doublon(b, corps, q):
        """Autre ligne du tableau pour le même chantier : même n°, ou n° du même devis (devis / ses factures)."""
        cols = json.loads(b.param("chantier_colonnes", "") or "null") or COLONNES_CHANTIER
        c_num = colonnes_source(cols, "numero")
        num = (q.get("numero") or "").strip()
        if not c_num or not num:
            return {}
        cle = lambda n: " ".join(sans_accents(str(n)).upper().split())
        dv = devis_du_numero(b.cx, num)
        for i, v in b.cx.execute("SELECT id, valeurs FROM suivi_chantier ORDER BY ordre, rowid"):
            if i == q.get("id"):
                continue
            n2 = (json.loads(v or "{}").get(c_num) or "").strip()
            if not n2:
                continue
            if cle(n2) == cle(num):
                return {"id": i, "numero": n2}
            if dv:
                d2 = devis_du_numero(b.cx, n2)
                if d2 and d2["id"] == dv["id"]:
                    return {"id": i, "numero": n2}
        return {}

    @rdf("POST", r"/api/chantiers/temps")
    def r_chantier_temps(b, corps, q):
        """Temps tapé dans la rentabilité (intervention, relevé et devis, trajets) : reporté dans le devis de DF
        artisan (un seul endroit à tenir)."""
        dv = devis_du_numero(b.cx, corps.get("numero"))
        if not dv:
            return {"ok": False}
        v = lire_nombre(corps.get("valeur")) if str(corps.get("valeur") or "").strip() else None
        champ = corps.get("champ") or "temps_passe"
        if champ == "trajet":
            # (le devis compte les trajets en nombre × durée d'un aller-retour : le nombre gardé, la durée suit)
            if v is None:
                b.cx.execute("UPDATE documents SET trajets=NULL, trajet_duree=NULL WHERE id=?", (dv["id"],))
            else:
                n = dv.get("trajets") or 1
                b.cx.execute("UPDATE documents SET trajets=?, trajet_duree=? WHERE id=?", (n, v / n, dv["id"]))
        elif champ in ("temps_passe", "temps_devis"):
            b.cx.execute("UPDATE documents SET %s=? WHERE id=?" % champ, (v, dv["id"]))
        else:
            return {"ok": False}
        b.commit()
        return {"ok": True, "devis": dv["numero"]}

    @rdf("POST", r"/api/chantiers/ligne")
    def r_chantier_ligne(b, corps, q):
        table_chantier(b)
        i, vals = str(corps.get("id") or ""), corps.get("valeurs") or {}
        if not i:
            raise Erreur("Ligne sans identifiant.")
        vals = {k: v for k, v in vals.items() if v not in (None, "") and not k.startswith("_")}
        vals["liee"] = 1  # (ligne créée ou modifiée : ses temps se remplissent depuis le devis)
        if b.cx.execute("SELECT 1 FROM suivi_chantier WHERE id=?", (i,)).fetchone():
            b.cx.execute("UPDATE suivi_chantier SET valeurs=? WHERE id=?", (json.dumps(vals, ensure_ascii=False), i))
        else:
            n = b.cx.execute("SELECT COALESCE(MAX(ordre), 0) + 1 FROM suivi_chantier").fetchone()[0]
            b.cx.execute(
                "INSERT INTO suivi_chantier(id, ordre, valeurs) VALUES(?,?,?)", (i, n, json.dumps(vals, ensure_ascii=False))
            )
        b.commit()
        return {"ok": True}

    @rdf("POST", r"/api/chantiers/supprimer")
    def r_chantier_suppr(b, corps, q):
        table_chantier(b)
        for i in corps.get("ids") or []:
            b.cx.execute("DELETE FROM suivi_chantier WHERE id=?", (str(i),))
        b.commit()
        return {"ok": True}

    @rdf("POST", r"/api/chantiers/config")
    def r_chantier_config(b, corps, q):
        if corps.get("colonnes") is not None:
            b.set_param("chantier_colonnes", json.dumps(corps["colonnes"], ensure_ascii=False))
        if corps.get("params") is not None:
            b.set_param("chantier_params", json.dumps(corps["params"], ensure_ascii=False))
        if corps.get("defaut"):
            b.set_param("chantier_colonnes", "")
        return {"ok": True}

    @rdf("POST", r"/api/chantiers/importer")
    def r_chantier_importer(b, corps, q):
        """Reprend l'onglet « Suivi par chantier » d'un fichier Excel (seulement lu) : les valeurs tapées ;
        les formules sont celles des colonnes (une valeur tapée à la place d'une formule est gardée)."""
        table_chantier(b)
        chemin = corps.get("chemin") or choisir(
            "Fichier Excel de suivi (onglet « Suivi par chantier »)", [["Classeur Excel", "*.xlsx *.xlsm"]]
        )
        if not chemin:
            return {"annule": True}
        import warnings
        import openpyxl

        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            wb = openpyxl.load_workbook(chemin)
        noms = [n for n in wb.sheetnames if "chantier" in n.lower()]
        if not noms:
            raise Erreur("Pas d'onglet « … chantier » dans ce fichier.")
        ws = wb[noms[0]]
        nb_col = ws.max_column
        for t in ws.tables.values():
            ref = t if isinstance(t, str) else t.ref
            from openpyxl.utils import range_boundaries

            nb_col = range_boundaries(ref)[2]
            break
        cols = json.loads(b.param("chantier_colonnes", "") or "null") or [dict(c) for c in COLONNES_CHANTIER]
        norm = lambda t: " ".join(sans_accents(str(t)).lower().split())
        par_titre = {norm(c["titre"]): c for c in cols}
        entetes = [ws.cell(1, j).value for j in range(1, nb_col + 1)]
        cles = []
        for j, t in enumerate(entetes):
            t = str(t or "").strip()
            if not t:
                cles.append(None)
                continue
            c = par_titre.get(norm(t))
            if not c:
                c = {
                    "id": "c%d" % (max(int(x["id"][1:]) for x in cols if x["id"][1:].isdigit()) + 1),
                    "titre": t,
                    "type": "nombre",
                    "format": "nombre",
                    "formule": "",
                    "cache": False,
                    "largeur": 90,
                }
                cols.append(c)
                par_titre[norm(t)] = c
            cles.append(c)
        n = deja = 0
        ordre = b.cx.execute("SELECT COALESCE(MAX(ordre), 0) FROM suivi_chantier").fetchone()[0]
        # reprise faite deux fois : les lignes identiques déjà présentes ne sont pas recopiées
        existantes = {
            json.dumps({k: v for k, v in json.loads(x[0] or "{}").items() if k != "auto"}, sort_keys=True, ensure_ascii=False)
            for x in b.cx.execute("SELECT valeurs FROM suivi_chantier")
        }
        import uuid

        for row in ws.iter_rows(min_row=2, max_col=nb_col):
            vals = {}
            for c, cell in zip(cles, row):
                v = cell.value
                if c is None or v is None or v == "" or (isinstance(v, str) and v.startswith("=")):
                    continue
                if hasattr(v, "date"):
                    v = v.date().isoformat()
                elif isinstance(v, float) and v == int(v):
                    v = int(v)
                vals[c["id"]] = str(v) if not isinstance(v, (int, float)) else str(v).replace(".", ",")
            if not vals:
                continue
            if json.dumps(vals, sort_keys=True, ensure_ascii=False) in existantes:
                deja += 1
                continue
            ordre += 1
            b.cx.execute(
                "INSERT INTO suivi_chantier(id, ordre, valeurs) VALUES(?,?,?)",
                (uuid.uuid4().hex, ordre, json.dumps(vals, ensure_ascii=False)),
            )
            n += 1
        # objectif de taux horaire et salaire (petit tableau à côté : 2e ligne de valeurs)
        params = json.loads(b.param("chantier_params", "") or "null") or [dict(p) for p in PARAMS_CHANTIER]
        for j in range(nb_col + 1, ws.max_column + 1):
            t = sans_accents(str(ws.cell(1, j).value or "")).lower()
            v = ws.cell(3, j).value if isinstance(ws.cell(3, j).value, (int, float)) else ws.cell(2, j).value
            if not isinstance(v, (int, float)):
                continue
            for p in params:
                if ("taux horaire" in t and "taux" in sans_accents(p["nom"]).lower()) or (
                    "salaire" in t and "salaire" in sans_accents(p["nom"]).lower()
                ):
                    p["valeur"] = str(v).replace(".", ",")
        b.set_param("chantier_colonnes", json.dumps(cols, ensure_ascii=False))
        b.set_param("chantier_params", json.dumps(params, ensure_ascii=False))
        b.commit()
        return {
            "message": "%d chantier(s) repris de l'onglet « %s »." % (n, noms[0])
            + (" %d déjà présent(s), pas recopié(s)." % deja if deja else "")
        }


def colonnes_source(cols, source):
    """Id de la colonne remplie depuis DF artisan avec cette information (anciennes colonnes : celles d'origine)."""
    for c in cols:
        if c.get("source") == source:
            return c["id"]
    if not any("source" in c for c in cols):
        return {"numero": "c2", "temps_passe": "c9", "temps_devis": "c10", "trajet": "c11"}.get(source)
    return None


def temps_depuis_devis(cx, doc_id):
    """Temps changés dans un devis (intervention, relevé et devis, trajets) : reportés dans les lignes du suivi de
    chantier de ce devis — anciennes lignes comprises, puisque c'est une modification faite depuis le devis."""
    try:
        if not cx.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='suivi_chantier'").fetchone():
            return
        r = cx.execute("SELECT valeur FROM chantier_config WHERE cle='chantier_colonnes'").fetchone()
        cols = json.loads((r[0] if r else "") or "null") or json.loads(json.dumps(COLONNES_CHANTIER))
    except Exception:
        return
    migrer_temps_chantier(cols)
    c_num = colonnes_source(cols, "numero")
    liees = [(src, colonnes_source(cols, src)) for src in ("temps_passe", "temps_devis", "trajet")]
    liees = [(src, cid) for src, cid in liees if cid]
    if not c_num or not liees:
        return
    for i, v in cx.execute("SELECT id, valeurs FROM suivi_chantier").fetchall():
        l = json.loads(v or "{}")
        if not l.get(c_num):
            continue
        dv = devis_du_numero(cx, l[c_num])
        if not dv or dv["id"] != doc_id:
            continue
        auto = set(l.get("auto") if isinstance(l.get("auto"), list) else [])
        avant = dict(l)
        for src, cid in liees:
            if dv.get(src) is None:
                l.pop(cid, None)
            else:
                l[cid] = ("%g" % dv[src]).replace(".", ",")
                auto.add(cid)
        if l != avant:
            l["auto"] = sorted(auto)
            l["liee"] = 1
            cx.execute("UPDATE suivi_chantier SET valeurs=? WHERE id=?", (json.dumps(l, ensure_ascii=False), i))


def migrer_temps_chantier(cols):
    """Colonnes d'avant la 0.68.13 : le « temps total » (calculé) était relié au temps passé du devis. Chaque temps a
    maintenant sa colonne reliée : temps passé (intervention), temps pour faire le devis, trajet. Vrai si changé."""
    tot = next((c for c in cols if c.get("source") == "temps_passe" and c.get("type") == "formule"), None)
    if not tot:
        return False
    tot["source"] = ""
    nom = lambda c: " ".join(sans_accents(c.get("titre") or "").lower().split())
    libres = [c for c in cols if c.get("type") != "formule" and not c.get("source")]
    for src, test in (
        ("temps_passe", lambda n: n == "temps passe"),
        ("temps_devis", lambda n: "devis" in n and "temps" in n),
        ("trajet", lambda n: "trajet" in n),
    ):
        c = next((x for x in libres if test(nom(x))), None)
        if c:
            c["source"] = src
    return True


def devis_du_numero(cx, num):
    """Devis de DF artisan pour un n° tapé (devis, ou facture -> son devis ; facture sans devis : elle-même)."""
    num = str(num or "").strip()
    if not num:
        return None
    r = cx.execute(
        "SELECT id, type, numero, origine_id, temps_passe, temps_devis, trajets, trajet_duree FROM documents WHERE UPPER(TRIM(numero))=UPPER(?) "
        "AND type IN ('devis','facture') ORDER BY type='devis' DESC LIMIT 1",
        (num,),
    ).fetchone()
    if not r and any(ch.isdigit() for ch in num):
        n = int("".join(ch for ch in num if ch.isdigit()))
        for x in cx.execute(
            "SELECT id, type, numero, origine_id, temps_passe, temps_devis, trajets, trajet_duree FROM documents WHERE type IN ('devis','facture') "
            "ORDER BY type='devis' DESC, id DESC"
        ):
            chiffres = "".join(ch for ch in (x["numero"] or "") if ch.isdigit())
            if chiffres and int(chiffres) == n and (x["type"] == "devis" or num[:1].isalpha()):
                r = x
                break
    for _ in range(3):  # facture -> devis (ou facture d'acompte -> devis) ; facture sans devis : elle-même
        if not r or r["type"] == "devis" or not r["origine_id"]:
            break
        o = cx.execute(
            "SELECT id, type, numero, origine_id, temps_passe, temps_devis, trajets, trajet_duree FROM documents WHERE id=?",
            (r["origine_id"],),
        ).fetchone()
        if not o:
            break
        r = o
    if not r:
        return None
    tr = r["trajets"] * r["trajet_duree"] if r["trajets"] and r["trajet_duree"] else None
    return {
        "id": r["id"],
        "numero": r["numero"],
        "temps_passe": r["temps_passe"],
        "temps_devis": r["temps_devis"],
        "trajets": r["trajets"],
        "trajet": round(tr, 4) if tr else None,
    }


def table_chantier(b):
    b.cx.execute("CREATE TABLE IF NOT EXISTS suivi_chantier(id TEXT PRIMARY KEY, ordre INTEGER, valeurs TEXT)")
    b.cx.execute("CREATE TABLE IF NOT EXISTS chantier_config(cle TEXT PRIMARY KEY, valeur TEXT)")


class _ConfigDF:
    """La base de DF artisan, vue comme la base du suivi (cx, param, set_param, commit) pour le suivi de chantier."""

    def __init__(self, cx):
        self.cx = cx
        table_chantier(self)

    def param(self, k, defaut=""):
        r = self.cx.execute("SELECT valeur FROM chantier_config WHERE cle=?", (k,)).fetchone()
        return r[0] if r and r[0] is not None else defaut

    def set_param(self, k, v):
        self.cx.execute(
            "INSERT INTO chantier_config(cle, valeur) VALUES(?,?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur",
            (k, str(v)),
        )
        self.cx.commit()

    def commit(self):
        self.cx.commit()


# colonnes d'origine : celles de l'onglet « Suivi par chantier » du fichier Excel (formules : [nom de colonne])
COLONNES_CHANTIER = [
    {"id": "c1", "titre": "Date", "source": "date", "type": "date", "format": "date", "largeur": 82},
    {"id": "c2", "titre": "N° devis", "source": "numero", "type": "texte", "format": "texte", "largeur": 70},
    {"id": "c3", "titre": "Nom client", "source": "client", "type": "texte", "format": "texte", "largeur": 260},
    {"id": "c4", "titre": "Matériel", "source": "materiel", "type": "nombre", "format": "euro", "largeur": 90},
    {
        "id": "c5",
        "titre": "Pourcentage du matériel",
        "total": "formule",
        "type": "formule",
        "format": "pourcent",
        "formule": "[Matériel] / [entrée]",
        "largeur": 80,
    },
    {"id": "c6", "titre": "entrée", "source": "entree", "type": "nombre", "format": "euro", "largeur": 90},
    {
        "id": "c7",
        "titre": "Bénéfice chantier",
        "type": "formule",
        "format": "euro",
        "formule": "[entrée] - [Matériel]",
        "largeur": 95,
    },
    {"id": "c8", "titre": "Temps estimé", "source": "heures", "type": "nombre", "format": "nombre", "largeur": 70},
    {"id": "c9", "titre": "Temps passé", "source": "temps_passe", "type": "nombre", "format": "nombre", "largeur": 70},
    {
        "id": "c10",
        "titre": "temps pour faire le devis et la facture",
        "source": "temps_devis",
        "type": "nombre",
        "format": "nombre",
        "largeur": 80,
    },
    {"id": "c11", "titre": "trajet en h", "source": "trajet", "type": "nombre", "format": "nombre", "largeur": 60},
    {
        "id": "c12",
        "titre": "temps total",
        "type": "formule",
        "format": "nombre",
        "formule": "SOMME([Temps passé]; [temps pour faire le devis et la facture]; [trajet en h])",
        "largeur": 65,
    },
    {
        "id": "c13",
        "titre": "Taux horaire",
        "total": "formule",
        "type": "formule",
        "format": "euro",
        "formule": "[Bénéfice chantier] / [temps total]",
        "largeur": 80,
        "couleur": "echelle",
        "echelle": ["25", "26", "33"],
        "seuil": "[Taux horaire visé]",
    },
    {
        "id": "c14",
        "titre": "Manque à gagner",
        "type": "formule",
        "format": "euro0",
        "formule": "SI([Taux horaire] < [Taux horaire visé]; ([Taux horaire visé] - [Taux horaire]) * [temps total]; \"\")",
        "largeur": 85,
    },
    {
        "id": "c15",
        "titre": "Temps passé supplémentaire",
        "type": "formule",
        "format": "heures",
        "formule": "SI([Temps estimé] = \"\"; \"\"; ARRONDI([Temps passé] - [Temps estimé]; 2))",
        "largeur": 85,
        "couleur": "positif_rouge",
    },
    {
        "id": "c16",
        "titre": "Coefficient pour calculer tps reel en fonction du tps estimé",
        "total": "formule",
        "type": "formule",
        "format": "nombre",
        "formule": "[Temps passé] / [Temps estimé]",
        "largeur": 90,
    },
    {
        "id": "c17",
        "titre": "Colonne1",
        "total": "formule",
        "type": "formule",
        "format": "pourcent",
        "formule": "[Coefficient pour calculer tps reel en fonction du tps estimé] - 1",
        "largeur": 70,
        "couleur": "positif_rouge",
    },
]
PARAMS_CHANTIER = [{"nom": "Taux horaire visé", "valeur": "36"}, {"nom": "Salaire mensuel", "valeur": "2000"}]
