# -*- coding: utf-8 -*-
"""
Module « Suivi » de DF artisan : le logiciel « Suivi des factures » (suivi des entrées et sorties, banque,
synthèses) intégré. Toute la partie qui travaille (lecture des PDF, relevés, rapprochement, calculs, formules,
export, reprise des anciens Excel) est celle du logiciel d'origine, dans le dossier app/suivi, sans changement
(sauf : connexion utilisable par plusieurs fils, et rattachement des PDF aux factures venues de DF artisan).
Ce fichier ne fait que relier ces fonctions aux écrans de DF artisan (web/suivi.js), comme le faisaient les
fenêtres du logiciel d'origine (ui.py, ui_mois.py, ui_banque.py, ui_formules.py).

Les données restent dans le fichier « comptabilite.db » du logiciel d'origine (même structure), rangé dans le
dossier du profil : donnees/profils/<profil>/suivi/comptabilite.db.
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
from datetime import date, datetime, timedelta

ICI = os.path.dirname(os.path.abspath(__file__))
_vendor = os.path.join(ICI, "vendor")
if _vendor not in sys.path:
    sys.path.append(_vendor)

from suivi import calc, rappro, service  # noqa: E402
from suivi import formules as F  # noqa: E402
from suivi.db import Base, MODES_PAIEMENT, exercice_du_jour, exercice_de_mois, mois_de_exercice, nom_mois  # noqa: E402
from suivi.extract import cle_nom, nom_proche, taux_proche  # noqa: E402
from suivi.formats import fmt_date, fmt_montant, lire_date, lire_nombre  # noqa: E402

VERROU = threading.RLock()  # une seule opération à la fois sur la base du suivi
_BASES = {}
ANALYSE = {"en_cours": False}  # analyse du dossier en arrière-plan (progression lue par la page)

# colonnes d'un mois (champ, titre, largeur, type) : celles du logiciel d'origine
COLONNES = [
    ("_etat", "⚠", 30, "ro"),
    ("_banque", "Pointé", 52, "ro"),
    ("date_saisie", "Date de saisie", 88, "date"),
    ("chantier", "Nom de chantier", 115, "texte"),
    ("type_tiers", "Type tiers", 86, "dd_type"),
    ("tiers", "Nom de tiers", 145, "dd_tiers"),
    ("numero", "N° facture", 96, "texte"),
    ("nature", "Nature de la facture", 150, "dd_nature"),
    ("objet", "Objet de la facture", 160, "texte"),
    ("date_facture", "Date de facture", 88, "date"),
    ("date_paiement", "Date de paiement", 88, "date"),
    ("mode_paiement", "Mode de paiement", 92, "dd_mode"),
    ("num_cheque", "N° chèque", 78, "texte"),
    ("sens", "Débit/crédit", 76, "dd_sens"),
    ("ht", "Montant HT", 88, "num"),
    ("taux", "Taux TVA", 58, "num"),
    ("ttc", "Montant TTC", 88, "num"),
    ("tva", "TVA", 72, "num"),
    ("autoliq", "Autoliq. TVA", 70, "dd_oui"),
    ("km", "Km", 58, "num"),
    ("_pdf", "PDF", 40, "ro"),
]
GROUPE_MONTANTS = {"ht", "taux", "ttc", "tva"}


def chemin_base():
    import db as dfa

    return os.path.join(os.path.dirname(os.path.abspath(dfa.CHEMIN_DB)), "suivi", "comptabilite.db")


def base_ouverte():
    """La base du suivi du profil actif (ouverte une fois ; à l'ouverture, les mêmes contrôles que le logiciel
    d'origine à son démarrage)."""
    ch = chemin_base()
    if ch in _BASES:
        return _BASES[ch]
    if not os.path.exists(ch):
        return None
    b = Base(ch)
    try:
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
    except Exception:
        _journal("Ouverture du suivi : " + traceback.format_exc())
    _BASES[ch] = b
    sauvegarde_externe(b, force=True)
    return b


def fermer_bases():
    for b in list(_BASES.values()):
        try:
            b.cx.commit()
            b.cx.close()
        except Exception:
            pass
    _BASES.clear()


def _journal(t):
    try:
        import db as dfa

        with open(os.path.join(os.path.dirname(os.path.abspath(dfa.CHEMIN_DB)), "erreurs.log"), "a", encoding="utf-8") as f:
            f.write("\n--- %s\n%s" % (datetime.now(), t))
    except Exception:
        pass


_DERNIERE_SAUVEGARDE = {}


def sauvegarde_externe(b, force=False):
    """« Sauvegarde à la fermeture dans… » du logiciel d'origine : DF artisan n'ayant pas de fermeture nette,
    la copie est faite à l'ouverture, puis au plus une fois par heure pendant l'utilisation."""
    dossier = (b.param("dossier_sauvegarde_fermeture") or "").strip()
    if not dossier or not os.path.isdir(dossier):
        return
    if not force and time.time() - _DERNIERE_SAUVEGARDE.get(b.chemin, 0) < 3600:
        return
    _DERNIERE_SAUVEGARDE[b.chemin] = time.time()
    try:
        b.sauvegarder_vers(dossier)
    except Exception:
        _journal("Sauvegarde du suivi : " + traceback.format_exc())


def ouvrir_fichier(chemin, S):
    if not chemin or not os.path.exists(chemin):
        raise S.ErreurUtilisateur("Le fichier n'existe plus :\n%s" % chemin)
    if sys.platform.startswith("win"):
        os.startfile(chemin)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", chemin])
    else:
        subprocess.Popen(["xdg-open", chemin])


# ---------------------------------------------------------------------------
# lignes d'un mois
# ---------------------------------------------------------------------------
def ecriture_pour_page(e, rapp):
    d = dict(e)
    d["rapproche"] = e["id"] in rapp
    return d


def enregistrer_ligne(b, mois_onglet, eid, valeurs, champs, verifier_tiers=False, verifier_nature=False):
    """Même chose que OngletMois._enregistrer_ligne du logiciel d'origine : valeurs = textes de la ligne."""
    ancien = (b.ecriture(eid) or {}) if eid else {}
    e, erreurs = {}, []
    for champ, _, _, typ in COLONNES:
        if champ.startswith("_"):
            continue
        brut = valeurs.get(champ, "")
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
    if eid is None and not any(e.get(k) for k in e if k not in ("autoliq",)):
        return {"vide": True}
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
    if e.get("date_facture") and ("date_facture" in champs or eid is None):
        mois = e["date_facture"][:7]
    e["mois"] = mois
    if eid is None:
        if not e.get("date_saisie"):
            e["date_saisie"] = date.today().isoformat()
        eid = b.ajouter_ecriture(e)
    else:
        b.maj_ecriture(eid, **e)
        if e.get("tiers"):
            b.memoriser_tiers(e["tiers"], e.get("nature"), e.get("type_tiers"))
    nouv = b.ecriture(eid)
    res = {"eid": eid, "erreurs": erreurs, "ecriture": ecriture_pour_page(nouv, b.ecritures_rapprochees())}
    if mois != mois_onglet:
        res["deplace"] = mois
    # le logiciel apprend : nom de tiers corrigé, nature corrigée
    if verifier_tiers and nouv.get("tiers") and nouv.get("tiers") != ancien.get("tiers"):
        res["nom"] = verifier_nom(b, eid, ancien.get("tiers") or "")
    elif verifier_nature and nouv.get("tiers") and nouv.get("nature") and nouv.get("nature") != ancien.get("nature"):
        n = b.cx.execute(
            "SELECT COUNT(*) FROM ecritures WHERE tiers=? AND COALESCE(nature,'')<>? AND id<>?",
            (nouv["tiers"], nouv["nature"], eid),
        ).fetchone()[0]
        b.memoriser_tiers(nouv["tiers"], nouv["nature"], nouv.get("type_tiers"))
        res["nature"] = {"n": n, "tiers": nouv["tiers"], "nature": nouv["nature"]}
    return res


def verifier_nom(b, eid, ancien_nom):
    e = b.ecriture(eid)
    if not e or not e.get("tiers"):
        return None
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
    return {"eid": eid, "nom": nom, "candidats": candidats}


def apres_nom(b, eid):
    e = b.ecriture(eid)
    if e and not e.get("nature"):
        for t, m in b.memoire_tiers().items():
            if t == e["tiers"] and m.get("nature"):
                b.maj_ecriture(eid, nature=m["nature"])


def plage_rapprochement(b, ids):
    if not ids or None in ids:
        return None
    dates = []
    for eid in ids:
        e = b.ecriture(eid)
        if e:
            d = e.get("date_facture") or ((e.get("mois") or "") + "-01")
            try:
                dates.append(date.fromisoformat(d[:10]))
            except ValueError:
                return None
    if not dates:
        return ("9999", "9999")
    return ((min(dates) - timedelta(days=45)).isoformat(), (max(dates) + timedelta(days=400)).isoformat())


# ---------------------------------------------------------------------------
# banque
# ---------------------------------------------------------------------------
ORDRE_ETAT = {"a_traiter": 0, "auto_faible": 1, "auto_moyenne": 2, "auto_forte": 3, "valide": 4, "ignore": 5}


def cle_etat(o):
    if o["statut"] in ("valide", "ignore", "a_traiter"):
        return o["statut"]
    try:
        conf = json.loads(o["proposition"] or "{}").get("confiance", "moyenne")
    except ValueError:
        conf = "moyenne"
    return "auto_%s" % conf


def compteurs_banque(b):
    nb = {"a_traiter": 0, "verif": 0}
    for o in b.operations():
        k = cle_etat(o)
        if k == "a_traiter":
            nb["a_traiter"] += 1
        elif k in ("auto_moyenne", "auto_faible"):
            nb["verif"] += 1
    return nb


# ---------------------------------------------------------------------------
# factures de DF artisan → lignes du suivi (au fur et à mesure, plus de lecture de PDF pour elles)
# ---------------------------------------------------------------------------
def ligne_depuis_facture(b, d, client_nom, modes_reglement):
    """Écriture du suivi pour une facture (ou un avoir) validée dans DF artisan."""
    avoir = d["type"] == "avoir"
    t = d.get("totaux") or {}
    ht, ttc = float(t.get("total_ht") or 0), float(t.get("total_ttc") or 0)
    tva = round(ttc - ht, 2)
    taux_l = (
        sorted({float(v.get("taux")) for v in (t.get("tva") or []) if isinstance(v, dict) and v.get("taux") is not None})
        if isinstance(t.get("tva"), list)
        else []
    )
    taux = taux_proche(ht, tva) if ht else 0.0
    doutes = {}
    if len(taux_l) > 1:
        doutes["taux"] = "Facture à plusieurs taux de TVA (%s) : taux moyen" % ", ".join(
            ("%g" % x).replace(".", ",") for x in taux_l
        )
    # nom du client : celui déjà corrigé ou connu dans le suivi s'il y en a un très proche
    tiers = (client_nom or "").strip()
    alias = b.alias_tiers()
    if cle_nom(tiers) in alias:
        tiers = alias[cle_nom(tiers)]
    else:
        clients = [r[0] for r in b.cx.execute("SELECT DISTINCT tiers FROM ecritures WHERE type_tiers='client' AND tiers<>''")]
        proche, _ = nom_proche(tiers, clients, 0.9) if clients and tiers else (None, 0)
        if proche:
            tiers = proche
    nature = ""
    for tt, m in b.memoire_tiers().items():
        if cle_nom(tt) == cle_nom(tiers) and m.get("nature"):
            nature = m["nature"]
            break
    regs = d.get("reglements") or []
    paye = d.get("reste") is not None and d["reste"] <= 0.004 and regs
    mode = ""
    if regs:
        m = regs[-1].get("mode") or ""
        mode = {"virement": "Virement", "cheque": "Chèque", "especes": "Espèce", "carte": "CB"}.get(m, "")
    return {
        "mois": d["date_doc"][:7],
        "type_tiers": "client",
        "sens": "débit" if avoir else "crédit",
        "tiers": tiers,
        "chantier": tiers,
        "numero": d.get("numero") or "",
        "nature": nature or "prestation de service",
        "objet": ("AVOIR - " if avoir else "") + (d.get("objet") or ""),
        "date_facture": d["date_doc"],
        "echeance": d.get("date_echeance") or "",
        "date_paiement": max(r["date_reglement"] for r in regs) if paye else "",
        "mode_paiement": mode,
        "num_cheque": (regs[-1].get("numero") or "") if regs and regs[-1].get("mode") == "cheque" else "",
        "ht": round(abs(ht), 2),
        "taux": taux,
        "ttc": round(abs(ttc), 2),
        "tva": round(abs(tva), 2),
        "autoliq": "oui" if d.get("autoliquidation") else "non",
        "origine": "dfartisan",
        "doutes": doutes,
    }


def synchroniser_facture(b, d, client_nom):
    """Ajoute ou met à jour la ligne du suivi d'une facture DF artisan validée (à partir de la date de bascule)."""
    depuis = b.param("dfartisan_depuis")
    if not depuis or not d.get("emise_le") or d["type"] not in ("facture", "avoir") or d.get("origine") == "batifree":
        return None
    if (d.get("date_doc") or "") < depuis:
        return None
    e = ligne_depuis_facture(b, d, client_nom, None)
    x = b.cx.execute(
        "SELECT * FROM ecritures WHERE origine='dfartisan' AND upper(trim(numero))=?", (e["numero"].upper(),)
    ).fetchone()
    if x:
        # déjà là : seuls le paiement (règlements) et les montants suivent ; vos corrections restent
        champs = {k: e[k] for k in ("date_paiement", "mode_paiement", "num_cheque") if e[k] and not x[k]}
        if champs:
            b.maj_ecriture(x["id"], **champs)
        return x["id"]
    # facture déjà présente autrement (PDF lu avant la bascule, saisie à la main) : on n'y touche pas
    for y in b.cx.execute(
        "SELECT id, tiers FROM ecritures WHERE type_tiers='client' AND upper(trim(numero))=?", (e["numero"].upper(),)
    ).fetchall():
        return y["id"]
    service.assurer_exercice(b, exercice_de_mois(e["mois"]))
    return b.ajouter_ecriture(e)


def retirer_facture(b, numero):
    """Facture supprimée dans DF artisan (dernière facture refaite) : sa ligne du suivi est retirée."""
    for x in b.cx.execute(
        "SELECT id FROM ecritures WHERE origine='dfartisan' AND upper(trim(numero))=?", ((numero or "").strip().upper(),)
    ).fetchall():
        b.supprimer_ecriture(x["id"])


# ---------------------------------------------------------------------------
# routes
# ---------------------------------------------------------------------------
def installer(S):
    route, Err = S.route, S.ErreurUtilisateur

    def base():
        b = base_ouverte()
        if not b:
            raise Err("Le suivi n'est pas encore installé : Suivi > « Reprendre mes données » ou « Commencer ».")
        return b

    def avec_verrou(f):
        def g(*a, **k):
            if ANALYSE.get("en_cours") and not VERROU.acquire(timeout=0.1):
                raise Err("Analyse du dossier en cours : patientez quelques instants.")
            if ANALYSE.get("en_cours"):
                VERROU.release()
            with VERROU:
                return f(*a, **k)

        g.__name__ = f.__name__
        return g

    def r(methode, motif):
        def deco(f):
            return route(methode, motif)(avec_verrou(f))

        return deco

    def exercice_courant(b):
        ex = b.param("exercice_courant") or ""
        if not ex or not b.exercice(ex):
            ex = (
                exercice_du_jour()
                if b.exercice(exercice_du_jour())
                else (b.exercices()[-1]["label"] if b.exercices() else exercice_du_jour())
            )
        return ex

    # ------------------------------------------------------------ état général
    @r("GET", r"/api/suivi/etat")
    def r_etat(c, corps, q):
        ch = chemin_base()
        if not os.path.exists(ch):
            return {"installe": False, "chemin": ch}
        b = base()
        ex = exercice_courant(b)
        service.assurer_exercice(b, ex)
        doutes = {}
        for m in mois_de_exercice(ex):
            doutes[m] = sum(1 for e in b.ecritures_mois(m) if e.get("doutes"))
        maitre = b.param("dossier_maitre")
        annees = sorted({e for _, e in service.dossiers_annees(maitre) if e} | {x["label"] for x in b.exercices()})
        try:
            larg = json.loads(b.param("largeurs_colonnes_mois", "") or "null")
        except ValueError:
            larg = None
        sauvegarde_externe(b)
        return {
            "installe": True,
            "chemin": ch,
            "exercice": ex,
            "exercices": [x["label"] for x in b.exercices()],
            "mois": [{"mois": m, "nom": nom_mois(m), "doutes": doutes[m]} for m in mois_de_exercice(ex)],
            "dossier_maitre": maitre,
            "annees": annees,
            "choix_analyse": b.param("analyser_seulement"),
            "mois_rapide": service.MOIS_ANALYSE_RAPIDE,
            "date_rapide": service.date_limite_recente(),
            "panneau": b.param("panneau_synthese", "1") == "1",
            "analyse_auto": b.param("analyse_au_demarrage", "1") == "1",
            "onglets_en_bas": b.param("onglets_en_bas", "1") == "1",
            "largeurs": larg if isinstance(larg, list) else None,
            "colonnes": [list(x) for x in COLONNES],
            "banque": compteurs_banque(b),
            "dfartisan_depuis": b.param("dfartisan_depuis"),
            "analyse": dict(ANALYSE),
        }

    @route("POST", r"/api/suivi/reprendre")
    def r_reprendre(c, corps, q):
        """Reprise des données du logiciel « Suivi des factures » : son fichier comptabilite.db est copié tel quel."""
        src = (corps.get("chemin") or "").strip().strip('"')
        if os.path.isdir(src):
            src = os.path.join(src, "comptabilite.db")
        if not os.path.isfile(src):
            raise Err("Fichier introuvable : %s" % src)
        try:
            cx = sqlite3.connect(src)
            n = cx.execute("SELECT COUNT(*) FROM ecritures").fetchone()[0]
            cx.close()
        except sqlite3.Error:
            raise Err("Ce fichier n'est pas une base du logiciel « Suivi des factures » (comptabilite.db).")
        with VERROU:
            ch = chemin_base()
            os.makedirs(os.path.dirname(ch), exist_ok=True)
            if ch in _BASES:
                try:
                    _BASES[ch].cx.close()
                except Exception:
                    pass
                _BASES.pop(ch, None)
            if os.path.exists(ch):
                shutil.copy2(ch, ch + datetime.now().strftime(".avant_reprise_%Y%m%d_%H%M%S"))
            # copie cohérente même si l'autre logiciel est ouvert
            s, d = sqlite3.connect(src), sqlite3.connect(ch + ".partiel")
            try:
                s.backup(d)
            finally:
                s.close()
                d.close()
            os.replace(ch + ".partiel", ch)
            b = base_ouverte()
            if not b.param("dfartisan_depuis"):
                b.set_param("dfartisan_depuis", date.today().isoformat())
        return {"ok": True, "lignes": n}

    @route("POST", r"/api/suivi/commencer")
    def r_commencer(c, corps, q):
        """Nouveau suivi (sans reprise) : dossier des factures, trésorerie et TVA de départ."""
        d = (corps.get("dossier") or "").strip()
        if d and not os.path.isdir(d):
            raise Err("Dossier introuvable : %s" % d)
        with VERROU:
            ch = chemin_base()
            os.makedirs(os.path.dirname(ch), exist_ok=True)
            b = Base(ch)
            _BASES[ch] = b
            b.set_param("dossier_maitre", d)
            b.set_param("analyser_depuis", "")
            ex = exercice_du_jour()
            if not b.exercice(ex):
                b.creer_exercice(ex, "", None, 0)
            b.maj_exercice(
                ex,
                tresorerie_initiale=lire_nombre(corps.get("tresorerie") or ""),
                tva_reliquat=lire_nombre(corps.get("tva") or "") or 0,
            )
            b.set_param("exercice_courant", ex)
            b.set_param("dfartisan_depuis", date.today().isoformat())
        return {"ok": True}

    @r("POST", r"/api/suivi/exercice")
    def r_exercice(c, corps, q):
        b = base()
        ex = corps.get("exercice") or ""
        service.assurer_exercice(b, ex)
        b.set_param("exercice_courant", ex)
        return {"ok": True}

    @r("POST", r"/api/suivi/param")
    def r_param(c, corps, q):
        b = base()
        permis = {"panneau_synthese", "analyser_seulement", "largeurs_colonnes_mois"}
        for k, v in (corps or {}).items():
            if k in permis:
                b.set_param(k, json.dumps(v) if isinstance(v, list) else v)
        return {"ok": True}

    # ------------------------------------------------------------ un mois
    @r("GET", r"/api/suivi/mois")
    def r_mois(c, corps, q):
        b = base()
        m = q.get("m") or ""
        rapp = b.ecritures_rapprochees()
        ecr = [ecriture_pour_page(e, rapp) for e in b.ecritures_mois(m)]
        men = b.mensuel(m)
        return {
            "mois": m,
            "nom": "%s %s" % (nom_mois(m), m[:4]),
            "ecritures": ecr,
            "synthese": calc.synthese_mois(b.ecritures_mois(m), men, b),
            "mensuel": men,
            "libelles": calc.LIBELLES_MOIS,
            "tiers": b.tous_tiers(),
            "natures": b.liste("nature"),
            "modes": MODES_PAIEMENT,
            "aujourdhui": date.today().isoformat(),
        }

    @r("POST", r"/api/suivi/lignes")
    def r_lignes(c, corps, q):
        """Lignes modifiées dans un mois (une ou plusieurs : collage, Ctrl+B…)."""
        b = base()
        m = corps.get("mois") or ""
        lignes = corps.get("lignes") or []
        une_seule = len(lignes) == 1 and len(lignes[0].get("champs") or []) == 1
        res = []
        for l in lignes:
            champs = set(l.get("champs") or [])
            eid = l.get("eid")
            res.append(
                enregistrer_ligne(
                    b,
                    m,
                    int(eid) if eid else None,
                    l.get("valeurs") or {},
                    champs,
                    verifier_tiers=une_seule and "tiers" in champs,
                    verifier_nature=une_seule and "nature" in champs,
                )
            )
        men = b.mensuel(m)
        return {"resultats": res, "synthese": calc.synthese_mois(b.ecritures_mois(m), men, b)}

    @r("POST", r"/api/suivi/nom")
    def r_nom(c, corps, q):
        """Correction d'un nom de tiers : remplacer les noms proches, ou reprendre un nom existant."""
        b = base()
        eid, nom, action = int(corps["eid"]), corps.get("nom") or "", corps.get("action")
        noms = corps.get("noms") or []
        msg = ""
        if action == "remplacer":
            n = sum(b.renommer_tiers(t, nom) for t in noms)
            msg = "« %s » appliqué à %d autre(s) ligne(s). Les prochaines factures seront corrigées." % (nom, n)
        elif action == "existant":
            garde = corps.get("existant") or nom
            b.maj_ecriture(eid, tiers=garde)
            b.set_alias(nom, garde)
            n = sum(b.renommer_tiers(t, garde) for t in noms if t != garde)
            msg = "Nom « %s » utilisé" % garde + (" (et %d autre(s) ligne(s) renommée(s))." % n if n else ".")
        apres_nom(b, eid)
        return {"message": msg}

    @r("POST", r"/api/suivi/nature")
    def r_nature(c, corps, q):
        b = base()
        e = b.ecriture(int(corps["eid"]))
        if not e:
            return {"n": 0}
        n = b.appliquer_nature(e["tiers"], e["nature"], e["id"]) if corps.get("appliquer") else 0
        return {"n": n}

    @r("POST", r"/api/suivi/mensuel")
    def r_mensuel(c, corps, q):
        b = base()
        m, k = corps.get("mois"), corps.get("champ")
        if k not in ("salaire_net", "remb_tva", "paiement_tva", "remb_apport"):
            raise Err("Case inconnue.")
        txt = str(corps.get("valeur") or "").strip()
        v = lire_nombre(txt)
        if v is None and txt:
            raise Err("Nombre non compris : %s" % txt)
        b.set_mensuel(m, **{k: v})
        return {"synthese": calc.synthese_mois(b.ecritures_mois(m), b.mensuel(m), b), "mensuel": b.mensuel(m)}

    @r("POST", r"/api/suivi/action")
    def r_action(c, corps, q):
        """Clic droit dans un mois : vérifier, supprimer, relire, fusionner, associer un PDF, ouvrir le PDF."""
        b = base()
        a = corps.get("action")
        ids = [int(i) for i in corps.get("ids") or [] if i]
        if a == "verifier":
            for i in ids:
                b.maj_ecriture(i, doutes={})
            return {"ok": True}
        if a == "supprimer":
            for i in ids:
                b.supprimer_ecriture(i)
            return {"ok": True}
        if a == "relire":
            n = sum(1 for i in ids if (b.ecriture(i) or {}).get("fichier") and service.relire_facture(b, i))
            return {"message": "%d facture(s) relue(s)." % n}
        if a == "ouvrir":
            for i in ids[:3]:
                ouvrir_fichier((b.ecriture(i) or {}).get("fichier"), S)
            return {"ok": True}
        if a == "fusionner":
            if len(ids) != 2:
                raise Err("Sélectionnez les 2 lignes de la même facture (Ctrl + clic sur la 2e ligne).")
            x, y = b.ecriture(ids[0]), b.ecriture(ids[1])
            garder, autre = (y, x) if (x.get("fichier") and not y.get("fichier")) else (x, y)
            if not corps.get("confirme"):
                return {
                    "question": (
                        "Garder les valeurs de : %s — %s € (%s)\net y rattacher le PDF et le pointage de : %s — %s €%s ?\n\n"
                        "La 2e ligne sera supprimée."
                        % (
                            garder.get("tiers"),
                            fmt_montant(garder.get("ttc")),
                            "sans PDF" if not garder.get("fichier") else os.path.basename(garder["fichier"]),
                            autre.get("tiers"),
                            fmt_montant(autre.get("ttc")),
                            " (" + os.path.basename(autre["fichier"]) + ")" if autre.get("fichier") else "",
                        )
                    )
                }
            service.fusionner_lignes(b, garder["id"], autre["id"])
            return {"ok": True, "relancer": [garder["id"]]}
        if a == "associer_pdf":
            if len(ids) != 1:
                raise Err("Sélectionnez une seule ligne.")
            chemin = corps.get("chemin")
            if not chemin:
                e = b.ecriture(ids[0]) or {}
                init = os.path.dirname(e.get("fichier") or "") or b.param("dossier_maitre") or os.path.expanduser("~")
                chemin = S.fenetre_choix({"titre": "PDF de la facture", "types": [["PDF", "*.pdf"]], "initial": init})
                if not chemin:
                    return {"annule": True}
            chemin = os.path.normpath(chemin)
            autre = service.ligne_du_pdf(b, chemin, ids[0])
            if autre and corps.get("fusionner") is None:
                x = b.ecriture(autre) or {}
                return {
                    "question_pdf": (
                        "Ce PDF est déjà rattaché à une autre ligne : %s — %s € (%s %s).\n\n"
                        "OK : c'est la même facture → fusionner (on garde les valeurs de la ligne choisie, l'autre ligne est "
                        "supprimée).\nAnnuler : associer le PDF sans toucher à l'autre ligne."
                        % (
                            x.get("tiers"),
                            fmt_montant(x.get("ttc")),
                            nom_mois(x.get("mois") or "2000-01"),
                            (x.get("mois") or "")[:4],
                        )
                    ),
                    "chemin": chemin,
                }
            service.associer_pdf(b, ids[0], chemin, fusionner=bool(corps.get("fusionner")))
            return {"message": "PDF associé à la ligne : %s" % os.path.basename(chemin)}
        raise Err("Action inconnue.")

    @r("POST", r"/api/suivi/rapprocher")
    def r_rapprocher(c, corps, q):
        """Relance le rapprochement bancaire après une saisie (sur les opérations proches des lignes modifiées)."""
        b = base()
        ids = corps.get("ids")
        plage = None if ids is None else plage_rapprochement(b, [int(i) for i in ids if i])
        n_fus = rappro.fusionner_lignes_creees(b)
        st = rappro.rapprocher(b, plage=plage)
        return {
            "fusions": n_fus,
            "lies": st.get("lies", 0),
            "crees": st.get("crees", 0),
            "salaire": st.get("salaire", 0),
            "restants": st.get("restants", 0),
            "mois": sorted(st.get("mois") or []),
            "banque": compteurs_banque(b),
        }

    @r("POST", r"/api/suivi/ouvrir")
    def r_ouvrir(c, corps, q):
        ouvrir_fichier(corps.get("chemin"), S)
        return {"ok": True}

    @r("GET", r"/api/suivi/ecriture")
    def r_ecriture(c, corps, q):
        e = base().ecriture(int(q.get("id") or 0))
        if not e:
            raise Err("Ligne introuvable.")
        return {"id": e["id"], "mois": e.get("mois"), "exercice": exercice_de_mois(e["mois"]) if e.get("mois") else None}

    # ------------------------------------------------------------ explications, détail, formules
    def explication(k, b, ligne="mois"):
        fixes = {
            "ecart_reference": "Bénéfice HT du mois − bénéfice du même mois de l'année de référence (⚙ Paramètres).",
            "tresorerie": "Trésorerie du mois précédent (ou initiale) + encaissements TTC − sorties TTC "
            "− remboursement de l'apport + remboursement de TVA − paiement de TVA à l'État.",
            "salaire_possible": "« possible » si le bénéfice simulé (bénéfice HT − montant de simulation du salaire) est positif.",
            "remb_tva": "Saisi à la main : double-cliquez sur la case du mois pour le modifier (aussi dans le panneau de droite du mois).",
            "paiement_tva": "Saisi à la main (montant positif) : TVA payée à l'État ce mois-ci. Vient en moins du total "
            "« TVA à payer » et de la trésorerie. Double-cliquez sur la case du mois pour le modifier.",
            "remb_apport": "Saisi à la main : double-cliquez sur la case du mois pour le modifier (aussi dans le panneau de droite du mois).",
        }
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
        if k in fixes:
            return fixes[k]
        if k in F.DEFAUT:
            f = F.formules(b)[k]
            x = F.EXPLICATION.get(k) or ""
            perso = " (formule modifiée)" if k in F.modifiees(b) else ""
            return "%s = %s%s" % (F.LIBELLE[k], f, perso) + ("   —   %s" % x if x else "") + "   (double-clic : détail)"
        return ""

    @r("GET", r"/api/suivi/explication")
    def r_explication(c, corps, q):
        return {"texte": explication(q.get("k") or "", base(), q.get("ligne") or "mois")}

    @r("GET", r"/api/suivi/detail")
    def r_detail(c, corps, q):
        b = base()
        k, m = q.get("k") or "", q.get("mois") or ""
        res = {"titre": F.LIBELLE.get(k, k) + (" — %s %s" % (nom_mois(m), m[:4]) if m else "")}
        if k in F.DEFAUT:
            res["formule"] = F.formules(b)[k]
            res["explication"] = F.EXPLICATION.get(k) or ""
        else:
            res["explication"] = explication(k, b)
        if m and k in F.DEFAUT:
            res["lignes"] = F.lignes_utilisees(k, b.ecritures_mois(m), b.mensuel(m), b)
            men = b.mensuel(m)
            res["saisis"] = [
                "%s : %s" % (lib, fmt_montant(men.get(cc)))
                for lib, cc in (
                    ("Salaire net saisi", "salaire_net"),
                    ("Remboursement de TVA", "remb_tva"),
                    ("Paiement de TVA à l'État", "paiement_tva"),
                    ("Remboursement de l'apport", "remb_apport"),
                )
                if men.get(cc)
            ]
        return res

    def perso_formules(b):
        try:
            return json.loads(b.param("formules_perso", "") or "{}")
        except ValueError:
            return {}

    @r("GET", r"/api/suivi/formules")
    def r_formules(c, corps, q):
        b = base()
        p = perso_formules(b)
        return {
            "perso": p,
            "indicateurs": [{"k": k, "lib": lib, "defaut": d, "explication": x} for k, lib, d, x in F.INDICATEURS],
        }

    @r("POST", r"/api/suivi/formules/tester")
    def r_formules_tester(c, corps, q):
        b = base()
        f = {k: ((corps.get("perso") or {}).get(k) or F.DEFAUT[k]) for k in F.DEFAUT}
        err = F.verifier_tout(f)
        if err:
            return {"ok": False, "erreur": err}
        m, k = corps.get("mois"), corps.get("k")
        if m and k:
            v = F.Calcul(b.ecritures_mois(m), b.mensuel(m), b, f).indicateur(k)
            return {"ok": True, "valeur": v, "mois": "%s %s" % (nom_mois(m), m[:4])}
        return {"ok": True}

    @r("POST", r"/api/suivi/formules")
    def r_formules_enr(c, corps, q):
        b = base()
        perso = {
            k: v
            for k, v in (corps.get("perso") or {}).items()
            if v and k in F.DEFAUT and F._norm(v) != F._norm(F.DEFAUT.get(k, ""))
        }
        f = {k: (perso.get(k) or F.DEFAUT[k]) for k in F.DEFAUT}
        err = F.verifier_tout(f)
        if err:
            raise Err("La formule n'est pas enregistrée : " + err)
        b.set_param("formules_perso", json.dumps(perso, ensure_ascii=False))
        return {"ok": True}

    # ------------------------------------------------------------ synthèse annuelle et comparaison
    @r("GET", r"/api/suivi/synthese")
    def r_synthese(c, corps, q):
        b = base()
        ex = exercice_courant(b)
        syn = calc.synthese_annuelle(b, ex)
        exr = b.exercice(ex)
        return {
            "exercice": ex,
            "colonnes": [[x[1], x[2]] for x in calc.COLONNES_ANNUELLES],
            "syn": syn,
            "tva_reliquat": exr["tva_reliquat"] if exr else 0,
            "moyenne_a_atteindre": b.param_float("moyenne_a_atteindre"),
            "saisies": ["remb_tva", "paiement_tva", "remb_apport", "salaire_net"],
        }

    @r("POST", r"/api/suivi/synthese")
    def r_synthese_maj(c, corps, q):
        b = base()
        ex = exercice_courant(b)
        if corps.get("champ") in ("tresorerie_initiale", "tva_reliquat"):
            v = lire_nombre(corps.get("valeur") or "")
            b.maj_exercice(ex, **{corps["champ"]: v if corps["champ"] == "tresorerie_initiale" else (v or 0)})
        return {"ok": True}

    @r("GET", r"/api/suivi/comparaison")
    def r_comparaison(c, corps, q):
        b = base()
        ex = exercice_courant(b)
        return {"exercice": ex, "comp": calc.comparaison(b, ex)}

    @r("POST", r"/api/suivi/comparaison")
    def r_comparaison_maj(c, corps, q):
        b = base()
        a, ligne = corps.get("annee"), int(corps.get("ligne"))
        if a == exercice_courant(b):
            return {"ok": True}
        v = lire_nombre(corps.get("valeur") or "")
        if ligne == 0:
            b.set_historique(a, "marge_brute", 0, v)
        elif ligne == 2:
            b.set_historique(a, "ca", 0, v)
        elif 3 <= ligne <= 14:
            b.set_historique(a, "benefice", ligne - 2, v)
        return {"ok": True}

    @r("POST", r"/api/suivi/cloturer")
    def r_cloturer(c, corps, q):
        b = base()
        calc.cloturer_exercice(b, exercice_courant(b))
        return {"ok": True}

    # ------------------------------------------------------------ analyse du dossier (en arrière-plan)
    @route("POST", r"/api/suivi/analyser")
    def r_analyser(c, corps, q):
        b = base_ouverte()
        if not b:
            raise Err("Le suivi n'est pas installé.")
        if ANALYSE.get("en_cours"):
            return {"en_cours": True}
        maitre = b.param("dossier_maitre")
        if not maitre or not os.path.isdir(maitre):
            raise Err(
                "Dossier des factures introuvable : vérifiez-le dans ⚙ Paramètres."
                if maitre
                else "Choisissez d'abord le dossier qui regroupe les dossiers des années (⚙ Paramètres)."
            )
        mode = corps.get("mode")
        choix = b.param("analyser_seulement")
        seulement, recent = "", None
        if mode == "rapide" or (mode is None and not choix):
            recent = service.date_limite_recente()
        elif mode is None and choix != "tout":
            seulement = choix
        ANALYSE.clear()
        ANALYSE.update(en_cours=True, i=0, n=0, nom="Recherche des nouveaux fichiers…", silencieux=bool(corps.get("silencieux")))

        def travail():
            with VERROU:
                try:

                    def prog(i, n, nom):
                        ANALYSE.update(i=i, n=n, nom=nom)

                    rap = service.analyser_dossier(b, maitre, prog, b.param("analyser_depuis"), seulement, recent)
                    ANALYSE["resultat"] = resume_analyse(b, rap, recent)
                except Exception as ex:
                    _journal("Analyse du dossier : " + traceback.format_exc())
                    ANALYSE["resultat"] = {"message": "L'analyse s'est arrêtée : %s" % ex, "erreur": True}
                finally:
                    ANALYSE["en_cours"] = False
                    ANALYSE["fini"] = time.time()

        threading.Thread(target=travail, daemon=True).start()
        return {"en_cours": True}

    def resume_analyse(b, rap, recent):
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
        ex = b.param("exercice_courant")
        if len(par_ex) > 1 or (par_ex and ex not in par_ex):
            msg += "\n\nRépartition par exercice (d'après la date de facture) : " + ", ".join(
                "%s : %d" % kv for kv in sorted(par_ex.items())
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
                "\n\n(Analyse rapide : seuls les fichiers datés depuis le %s ont été lus. Choisissez « Analyse "
                "complète » à côté du bouton pour tout relire.)" % fmt_date(recent)
            )
        rien = not (nf or nr or rap["erreurs"] or rap.get("relues"))
        return {
            "message": msg,
            "rien": rien,
            "court": (
                msg.split("\n")[0]
                if not rien
                else "Dossier analysé : aucun nouveau fichier" + (" depuis le %s." % fmt_date(recent) if recent else ".")
            ),
        }

    @route("GET", r"/api/suivi/analyse")
    def r_analyse_etat(c, corps, q):
        return dict(ANALYSE)

    # ------------------------------------------------------------ recherche et contrôle d'un dossier
    @r("GET", r"/api/suivi/recherche")
    def r_recherche(c, corps, q):
        b = base()
        qq = cle_nom(q.get("q") or "")
        if len(qq) < 2:
            return {"lignes": [], "supprimes": []}
        rapp = b.ecritures_rapprochees()
        res = []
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
                res.append(
                    {
                        "id": e["id"],
                        "mois": "%s %s" % (nom_mois(m), m[:4]) if m else "",
                        "tiers": e.get("tiers") or "",
                        "numero": e.get("numero") or "",
                        "objet": e.get("objet") or "",
                        "ttc": e.get("ttc"),
                        "pointe": e["id"] in rapp,
                        "fichier": os.path.basename(e.get("fichier") or ""),
                        "chemin": e.get("fichier") or "",
                    }
                )
        sup = [
            os.path.basename(x[0])
            for x in b.cx.execute("SELECT chemin FROM fichiers WHERE statut='supprime'")
            if qq in cle_nom(os.path.basename(x[0]))
        ]
        return {"lignes": res, "supprimes": sup}

    @r("POST", r"/api/suivi/controle")
    def r_controle(c, corps, q):
        b = base()
        d = corps.get("dossier")
        if not d:
            d = S.fenetre_choix(
                {
                    "titre": "Dossier à contrôler (ex. Facture fournisseur de novembre)",
                    "initial": b.param("dossier_maitre") or os.path.expanduser("~"),
                    "dossier": True,
                }
            )
            if not d:
                return {"annule": True}
        lst = service.controle_dossier(b, os.path.normpath(d))
        for x in lst:
            m_dos = service.mois_du_dossier(x["fichier"])
            x["rouge"] = not (x["etat"].startswith("Ligne en") and "même ligne" not in x["etat"])
            if x.get("mois") and m_dos and x["mois"] != m_dos:
                x["rouge"] = True
                x["etat"] += " (dossier : %s %s)" % (nom_mois(m_dos), m_dos[:4])
            x["nom"] = os.path.basename(x["fichier"])
        return {"dossier": d, "fichiers": lst}

    @r("POST", r"/api/suivi/controle/action")
    def r_controle_action(c, corps, q):
        b = base()
        a, fichiers = corps.get("action"), corps.get("fichiers") or []
        if a == "ranger":
            n, sans = 0, []
            for x in fichiers:
                m = service.mois_du_dossier(x["fichier"])
                if not x.get("eid") or not m:
                    sans.append(os.path.basename(x["fichier"]))
                    continue
                service.ranger_dans_mois(b, x["eid"], m)
                n += 1
            return {"n": n, "sans": sans}
        if a == "reimporter":
            n, err = 0, []
            for x in fichiers:
                if not x["fichier"].lower().endswith(".pdf"):
                    continue
                try:
                    service.reimporter_fichier(b, x["fichier"])
                    n += 1
                except Exception as ex:
                    err.append("%s : %s" % (os.path.basename(x["fichier"]), ex))
            if n:
                rappro.rapprocher(b)
            return {"n": n, "erreurs": err}
        raise Err("Action inconnue.")

    # ------------------------------------------------------------ banque
    @r("GET", r"/api/suivi/banque")
    def r_banque(c, corps, q):
        b = base()
        rid = int(q["releve"]) if (q.get("releve") or "").isdigit() else None
        ops = b.operations(rid)
        f = q.get("filtre") or "Tout"
        if f == "À traiter":
            ops = [o for o in ops if o["statut"] == "a_traiter"]
        elif f == "À vérifier":
            ops = [o for o in ops if cle_etat(o) in ("auto_moyenne", "auto_faible", "a_traiter")]
        elif f == "Validé / auto":
            ops = [o for o in ops if cle_etat(o) in ("valide", "auto_forte")]
        lignes = []
        for o in ops:
            try:
                prop = json.loads(o["proposition"] or "{}")
            except ValueError:
                prop = {}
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
            expl = prop.get("raison", "")
            if o["doute"]:
                expl = (o["doute"] + " — " + expl) if expl else o["doute"]
            lignes.append(
                {
                    "id": o["id"],
                    "etat": cle_etat(o),
                    "date_op": o["date_op"],
                    "libelle": o["libelle"] or "",
                    "montant": o["montant"],
                    "sens": o["sens"],
                    "liens": " + ".join(liens),
                    "explication": expl,
                    "doute": o["doute"] or "",
                    "statut": o["statut"],
                }
            )
        qq = cle_nom(q.get("q") or "")
        if qq:
            lignes = [
                l
                for l in lignes
                if qq
                in cle_nom(
                    "%s %s %s %s %s" % (l["libelle"], fmt_montant(l["montant"]), l["liens"], l["explication"], l["montant"] or "")
                )
            ]
        col, desc = int(q.get("tri") or 1), q.get("desc") == "1"

        def cle(l):
            if col == 0:
                return (ORDRE_ETAT.get(l["etat"], 9), l["date_op"] or "")
            if col == 1:
                return (l["date_op"] or "", l["id"])
            if col in (3, 4):
                sens = "débit" if col == 3 else "crédit"
                return (l["sens"] != sens, l["montant"] or 0)
            k = {2: "libelle", 5: "liens", 6: "explication"}.get(col, "libelle")
            return ((l[k] or "").lower(), l["date_op"] or "")

        lignes.sort(key=cle, reverse=desc)
        if col in (3, 4) and desc:
            lignes.sort(key=lambda l: l["sens"] != ("débit" if col == 3 else "crédit"))
        releves = [
            {
                "id": x["id"],
                "date_arrete": x["date_arrete"],
                "controle": x["controle"] or "",
                "fichier": os.path.basename(x["fichier"]),
                "chemin": x["fichier"],
                "ecart": (x["controle"] or "").startswith(("ÉCART", "Totaux")) or "≠" in (x["controle"] or ""),
            }
            for x in b.releves()
        ]
        return {"releves": releves, "operations": lignes, "compteurs": compteurs_banque(b)}

    @r("POST", r"/api/suivi/banque/action")
    def r_banque_action(c, corps, q):
        b = base()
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
            return {
                "message": "Rapprochement : %d liée(s), %d ligne(s) créée(s), %d restante(s) à traiter."
                % (st["lies"], st["crees"], st["restants"])
            }
        elif a == "modifier":
            oid, col, val = int(corps["op"]), int(corps["col"]), corps.get("valeur")
            o = b.operation(oid)
            if col == 1:
                d = lire_date(val)
                if d:
                    b.maj_operation(oid, date_op=d)
            elif col == 2:
                b.maj_operation(oid, libelle=str(val))
            elif col in (3, 4):
                v = lire_nombre(val)
                if v is None and str(val or "").strip():
                    raise Err("Nombre non compris : %s" % val)
                if v is None:
                    autre = lire_nombre(corps.get("autre") or "")
                    if autre is None:
                        return {"ok": True}
                    b.maj_operation(oid, montant=autre, sens="crédit" if col == 3 else "débit", doute="")
                else:
                    b.maj_operation(oid, montant=v, sens="débit" if col == 3 else "crédit", doute="")
                rappro.annuler(b, oid)
        elif a == "retirer_releve":
            service.supprimer_releve(b, int(corps["releve"]))
        elif a == "ouvrir_releve":
            x = b.cx.execute("SELECT fichier FROM releves WHERE id=?", (int(corps["releve"]),)).fetchone()
            if x:
                ouvrir_fichier(x[0], S)
        elif a == "importer":
            init = os.path.join(os.path.expanduser("~"), "Downloads")
            chemin = corps.get("chemin") or S.fenetre_choix(
                {
                    "titre": "Fichier des opérations bancaires",
                    "types": [["Relevés bancaires", "*.xlsx *.xlsm *.csv *.pdf"]],
                    "initial": init if os.path.isdir(init) else os.path.expanduser("~"),
                }
            )
            if not chemin:
                return {"annule": True}
            try:
                rid, msg = service.importer_fichier_banque(b, os.path.normpath(chemin))
            except Exception as ex:
                raise Err("Le fichier n'a pas pu être lu :\n%s" % ex)
            if rid:
                st = rappro.rapprocher(b)
                msg += (
                    "\n\nRapprochement bancaire : %d opération(s) reliée(s) à des factures, %d ligne(s) créée(s), "
                    "%d à traiter ici." % (st["lies"], st["crees"], st["restants"])
                )
            return {"message": msg}
        else:
            raise Err("Action inconnue.")
        return {"ok": True}

    @r("GET", r"/api/suivi/banque/factures")
    def r_banque_factures(c, corps, q):
        """« Choisir les factures… » d'une opération bancaire."""
        b = base()
        op = b.operation(int(q["op"]))
        deja = set(b.rapprochements_operation(op["id"]))
        rapp = b.ecritures_rapprochees()
        filtre = cle_nom(q.get("q") or "")
        type_avoir = "fournisseur" if op["sens"] == "débit" else "client"
        lst = [
            e for e in b.toutes_ecritures() if (e.get("sens") or "") == op["sens"] or (e.get("type_tiers") or "") == type_avoir
        ]
        if q.get("tous") != "1":
            lst = [e for e in lst if (e["id"] not in rapp and not e.get("date_paiement")) or e["id"] in deja]
        if filtre:
            lst = [
                e
                for e in lst
                if filtre in cle_nom("%s %s %s" % (e.get("tiers"), e.get("numero"), e.get("objet")))
                or filtre in cle_nom(fmt_montant(e.get("ttc")))
            ]
        lib = op["libelle"] or ""
        lst.sort(
            key=lambda e: (
                -rappro.indice_nom(lib, e.get("tiers") or ""),
                abs((e.get("ttc") or 0) - (op["montant"] or 0)) > 0.005,
                e.get("date_facture") or "",
            )
        )
        res = []
        for e in lst[:400]:
            d = e.get("doutes") or {}
            v = e.get("ttc") or 0
            res.append(
                {
                    "id": e["id"],
                    "doute": bool({"ht", "ttc", "tva", "taux"} & set(d)) or e.get("ttc") is None,
                    "date_facture": e.get("date_facture"),
                    "tiers": e.get("tiers") or "",
                    "numero": e.get("numero") or "",
                    "objet": e.get("objet") or "",
                    "ht": e.get("ht"),
                    "taux": e.get("taux"),
                    "ttc": e.get("ttc"),
                    "valeur": v if (e.get("sens") or "") == op["sens"] else -v,
                    "date_paiement": e.get("date_paiement"),
                    "fichier": e.get("fichier") or "",
                }
            )
        return {"op": op, "factures": res, "deja": sorted(deja)}

    @r("POST", r"/api/suivi/banque/lier")
    def r_banque_lier(c, corps, q):
        b = base()
        rappro.lier_manuellement(b, int(corps["op"]), [int(i) for i in corps.get("ids") or []])
        return {"ok": True}

    @r("POST", r"/api/suivi/banque/creer")
    def r_banque_creer(c, corps, q):
        """« Créer une ligne… » depuis le relevé (URSSAF, assurance, frais…)."""
        b = base()
        tiers = (corps.get("tiers") or "").strip()
        if not tiers:
            raise Err("Indiquez le tiers.")
        oid = int(corps["op"])
        rappro.annuler(b, oid)
        op = b.operation(oid)
        taux = lire_nombre(corps.get("taux") or "") or 0.0
        prop = {
            "type": "creer",
            "confiance": "forte",
            "raison": "Ligne créée à la main",
            "ecriture": {
                "tiers": tiers,
                "nature": (corps.get("nature") or "").strip(),
                "objet": (corps.get("objet") or "").strip(),
            },
        }
        rappro.appliquer(b, op, prop, statut="valide")
        for eid in b.rapprochements_operation(op["id"]):
            ttc = op["montant"]
            ht = round(ttc / (1 + taux / 100), 2)
            b.maj_ecriture(eid, taux=taux, ht=ht, tva=round(ttc - ht, 2), doutes={})
        b.memoriser_tiers(tiers, (corps.get("nature") or "").strip(), "fournisseur" if op["sens"] == "débit" else "client")
        if corps.get("regle") and (corps.get("motif") or "").strip():
            b.ajouter_regle_banque(
                corps["motif"], tiers, (corps.get("nature") or "").strip(), (corps.get("objet") or "").strip(), "creer"
            )
        return {"ok": True}

    @r("GET", r"/api/suivi/banque/creer")
    def r_banque_creer_infos(c, corps, q):
        b = base()
        op = b.operation(int(q["op"]))
        return {
            "op": op,
            "motif": rappro.motif_libelle(op["libelle"] or ""),
            "tiers": b.tous_tiers(),
            "natures": b.liste("nature"),
        }

    @r("POST", r"/api/suivi/montants")
    def r_montants(c, corps, q):
        """« Corriger les montants… » d'une facture."""
        b = base()
        eid = int(corps["eid"])
        ht, taux, ttc = (lire_nombre(corps.get(k) or "") for k in ("ht", "taux", "ttc"))
        if ttc is None and ht is not None and taux is not None:
            ttc = round(ht * (1 + taux / 100), 2)
        if ht is None and ttc is not None and taux is not None:
            ht = round(ttc / (1 + taux / 100), 2)
        if ht is None or ttc is None:
            raise Err("Indiquez au moins le HT et le taux, ou le TTC et le taux.")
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

    # ------------------------------------------------------------ listes, règles, lignes récurrentes
    @r("GET", r"/api/suivi/listes")
    def r_listes(c, corps, q):
        b = base()
        return {
            "nature": b.liste("nature"),
            "fournisseur": b.liste("fournisseur"),
            "regles": b.regles_banque(),
            "recurrences": b.recurrences(),
            "tiers": b.tous_tiers(),
        }

    @r("POST", r"/api/suivi/listes")
    def r_listes_enr(c, corps, q):
        import re

        b = base()
        for nom in ("nature", "fournisseur"):
            if isinstance(corps.get(nom), list):
                b.set_liste(nom, [str(x).strip() for x in corps[nom] if str(x).strip()])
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
        for d in corps.get("recurrences") or []:
            if not str(d.get("tiers") or "").strip():
                continue
            d = {k: (str(v).strip() if isinstance(v, str) else v) for k, v in d.items()}
            d["ht"] = lire_nombre(d.get("ht") or "") if not isinstance(d.get("ht"), (int, float)) else d["ht"]
            d["taux"] = (lire_nombre(d.get("taux") or "") if not isinstance(d.get("taux"), (int, float)) else d["taux"]) or 0
            try:
                d["jour"] = int(d.get("jour") or 1)
            except ValueError:
                d["jour"] = 1
            for k in ("debut", "fin"):
                v = str(d.get(k) or "").replace("/", "-")
                m = re.match(r"^(\d{1,2})-(\d{4})$", v)
                d[k] = "%s-%02d" % (m.group(2), int(m.group(1))) if m else v
            recs.append(d)
        b.enregistrer_recurrences(recs)
        n = service.generer_recurrences(b)
        return {
            "message": "Listes, règles et lignes récurrentes enregistrées."
            + (" %d ligne(s) récurrente(s) ajoutée(s)." % n if n else "")
        }

    # ------------------------------------------------------------ paramètres, export, reprises
    CHAMPS_PARAM = ["coef_salaire_brut", "montant_simulation_salaire", "taux_cotisation_annee_suivante", "moyenne_a_atteindre"]

    @r("GET", r"/api/suivi/parametres")
    def r_parametres(c, corps, q):
        b = base()
        return {
            "dossier_maitre": b.param("dossier_maitre"),
            **{k: b.param(k).replace(".", ",") for k in CHAMPS_PARAM},
            "exercice_reference": b.param("exercice_reference"),
            "references": sorted(b.historique()),
            "onglets_en_bas": b.param("onglets_en_bas", "1") == "1",
            "analyse_au_demarrage": b.param("analyse_au_demarrage", "1") == "1",
            "dossier_sauvegarde_fermeture": b.param("dossier_sauvegarde_fermeture") or "",
            "supprimes": b.cx.execute("SELECT COUNT(*) FROM fichiers WHERE statut='supprime'").fetchone()[0],
            "formules_modifiees": len(F.modifiees(b)),
            "chemin": b.chemin,
            "mois_rapide": service.MOIS_ANALYSE_RAPIDE,
            "dfartisan_depuis": b.param("dfartisan_depuis"),
        }

    @r("POST", r"/api/suivi/parametres")
    def r_parametres_enr(c, corps, q):
        b = base()
        for k in CHAMPS_PARAM:
            n = lire_nombre(corps.get(k) or "")
            if n is not None:
                b.set_param(k, n)
        if corps.get("exercice_reference"):
            b.set_param("exercice_reference", corps["exercice_reference"])
        sauv = (corps.get("dossier_sauvegarde_fermeture") or "").strip()
        maitre = (corps.get("dossier_maitre") or "").strip()
        if sauv:
            if not os.path.isdir(sauv):
                raise Err("Le dossier de sauvegarde n'existe pas.")
            try:
                dans = maitre and os.path.commonpath([os.path.abspath(sauv), os.path.abspath(maitre)]) == os.path.abspath(maitre)
            except ValueError:
                dans = False
            if dans:
                raise Err(
                    "Choisissez un dossier en dehors du dossier des factures (le logiciel n'écrit jamais dans le dossier des factures)."
                )
        b.set_param("dossier_sauvegarde_fermeture", sauv)
        b.set_param("analyse_au_demarrage", "1" if corps.get("analyse_au_demarrage") else "0")
        b.set_param("onglets_en_bas", "1" if corps.get("onglets_en_bas") else "0")
        if corps.get("dfartisan_depuis") is not None:
            v = lire_date(corps.get("dfartisan_depuis"))
            b.set_param("dfartisan_depuis", v or "")
        ancien = b.param("dossier_maitre")
        b.set_param("dossier_maitre", maitre)
        return {"relancer_analyse": maitre != ancien and os.path.isdir(maitre)}

    @r("POST", r"/api/suivi/reimporter-supprimes")
    def r_reimp(c, corps, q):
        return {"n": service.reimporter_supprimes(base())}

    @r("POST", r"/api/suivi/ancien-excel")
    def r_ancien_excel(c, corps, q):
        """Reprend un ancien fichier Excel de suivi (une année). Le fichier est seulement lu."""
        from suivi import import_excel

        b = base()
        chemin = corps.get("chemin") or S.fenetre_choix(
            {"titre": "Ancien fichier Excel de suivi", "types": [["Classeur Excel", "*.xlsx *.xlsm"]], "initial": ""}
        )
        if not chemin:
            return {"annule": True}
        try:
            d = import_excel.lire(chemin)
        except Exception as ex:
            raise Err("Le fichier n'a pas pu être lu :\n%s" % ex)
        if not corps.get("confirme"):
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
                    "\nLe logiciel a déjà %d ligne(s) pour ces mois (PDF, relevés) : celles qui correspondent à une ligne de "
                    "l'Excel (même mois, même montant TTC, même tiers) sont complétées avec les valeurs de l'Excel (PDF et "
                    "pointage gardés) ; les autres sont signalées en jaune.\n" % deja
                    if deja
                    else ""
                )
                + "\nLe fichier Excel n'est pas modifié. Reprendre ces lignes ?"
            )
            return {"question": msg, "chemin": chemin}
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

    @r("POST", r"/api/suivi/exporter")
    def r_exporter(c, corps, q):
        from suivi import export

        b = base()
        ex = exercice_courant(b)
        init = os.path.join(os.path.expanduser("~"), "Documents")
        if not os.path.isdir(init):
            init = os.path.expanduser("~")
        nom = "Suivi %s - export du %s.xlsx" % (ex, datetime.now().strftime("%Y-%m-%d %Hh%M"))
        chemin = S.fenetre_choix(
            {
                "titre": "Exporter vers Excel",
                "types": [["Classeur Excel", "*.xlsx"]],
                "enregistrer": True,
                "extension": ".xlsx",
                "initial": os.path.join(init, nom),
            }
        )
        if not chemin:
            return {"annule": True}
        if not chemin.lower().endswith(".xlsx"):
            chemin += ".xlsx"
        if os.path.exists(chemin):
            racine, ext = os.path.splitext(chemin)
            i = 2
            while os.path.exists("%s (%d)%s" % (racine, i, ext)):
                i += 1
            chemin = "%s (%d)%s" % (racine, i, ext)
        export.exporter(b, ex, chemin)
        return {"chemin": chemin}

    @r("POST", r"/api/suivi/dfartisan")
    def r_dfartisan(c, corps, q):
        """Reprend dans le suivi les factures validées dans DF artisan depuis la date de bascule (déjà là : ignorées)."""
        b = base()
        depuis = b.param("dfartisan_depuis")
        if not depuis:
            raise Err("Indiquez d'abord la date à partir de laquelle les factures viennent de DF artisan (⚙ Paramètres).")
        n = 0
        for x in c.execute(
            "SELECT id FROM documents WHERE type IN ('facture','avoir') AND emise_le IS NOT NULL AND date_doc>=? "
            "AND COALESCE(origine,'')<>'batifree' ORDER BY date_doc, id",
            (depuis,),
        ).fetchall():
            d = S.document_complet(c, x["id"])
            avant = b.cx.execute("SELECT COUNT(*) FROM ecritures").fetchone()[0]
            synchroniser_facture(b, d, S.nom_client(d.get("client_fige") or d.get("client") or {}))
            n += b.cx.execute("SELECT COUNT(*) FROM ecritures").fetchone()[0] - avant
        rappro.rapprocher(b)
        return {"message": "%d facture(s) de DF artisan ajoutée(s) au suivi (depuis le %s)." % (n, fmt_date(depuis))}


def apres_validation(S, c, doc_id):
    """Appelé par DF artisan après l'enregistrement d'une validation ou d'un règlement : la ligne du suivi suit."""
    b = base_ouverte()
    if not b:
        return
    try:
        with VERROU:
            d = S.document_complet(c, int(doc_id))
            synchroniser_facture(b, d, S.nom_client(d.get("client_fige") or d.get("client") or {}))
    except Exception:
        _journal("Suivi (facture %s) : " % doc_id + traceback.format_exc())


def apres_suppression(numero):
    b = base_ouverte()
    if not b:
        return
    try:
        with VERROU:
            retirer_facture(b, numero)
    except Exception:
        _journal("Suivi (suppression %s) : " % numero + traceback.format_exc())
