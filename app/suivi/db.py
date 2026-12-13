"""Base de données locale (SQLite) du logiciel de suivi des factures."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
from datetime import date, datetime

MOIS_NOMS = [
    "Janvier",
    "Février",
    "Mars",
    "Avril",
    "Mai",
    "Juin",
    "Juillet",
    "Août",
    "Septembre",
    "Octobre",
    "Novembre",
    "Décembre",
]

NATURES_DEFAUT = [
    "Carburant",
    "Fourniture de bureau",
    "Fourniture électrique",
    "Encre",
    "Frais fixe",
    "Outillage",
    "prestation de service",
    "Repas",
    "Cotisation sociale",
    "Véhicule",
    "Vente d'objet",
    "Ordure ménagère",
    "Prévoyance santé",
    "Comptable",
]
FOURNISSEURS_DEFAUT = ["123Elec", "Amazon", "Matérielelectrique.com", "Rexel", "Sonépar"]
MODES_PAIEMENT = ["Chèque", "Espèce", "Virement", "CB", "Prélèvement", "LCR"]

# Historique des années précédentes (onglet « Comparaison des années ») : vide au départ
HISTORIQUE_INITIAL = {}

PARAMETRES_DEFAUT = {
    "coef_salaire_brut": "1.46",
    "montant_simulation_salaire": "2000",
    "taux_cotisation_annee_suivante": "0.46",
    "moyenne_a_atteindre": "0",
    "mois_selon": "date_facture",  # ou "date_paiement"
    "exercice_reference": "",  # année de comparaison (colonne K)
    "exercice_courant": "",
    "dossier_maitre": "",
    "analyser_depuis": "",  # vide = toutes les années
    "analyser_seulement": "",  # un seul dossier d'année (pour aller plus vite)
}

SCHEMA = """
CREATE TABLE IF NOT EXISTS parametres(cle TEXT PRIMARY KEY, valeur TEXT);
CREATE TABLE IF NOT EXISTS exercices(
    label TEXT PRIMARY KEY, dossier TEXT DEFAULT '',
    tresorerie_initiale REAL, tva_reliquat REAL DEFAULT 0);
CREATE TABLE IF NOT EXISTS ecritures(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    mois TEXT,                 -- AAAA-MM
    date_saisie TEXT, chantier TEXT, type_tiers TEXT, tiers TEXT, numero TEXT,
    nature TEXT, objet TEXT, date_facture TEXT, date_paiement TEXT,
    mode_paiement TEXT, num_cheque TEXT, sens TEXT,
    ht REAL, taux REAL, ttc REAL, tva REAL, autoliq TEXT, km REAL,
    echeance TEXT, fichier TEXT, doutes TEXT DEFAULT '{}', ordre INTEGER DEFAULT 0);
CREATE INDEX IF NOT EXISTS idx_ecr_mois ON ecritures(mois);
CREATE TABLE IF NOT EXISTS fichiers(
    chemin TEXT PRIMARY KEY, empreinte TEXT, statut TEXT, ecriture_id INTEGER, vu_le TEXT);
CREATE TABLE IF NOT EXISTS releves(
    id INTEGER PRIMARY KEY AUTOINCREMENT, fichier TEXT UNIQUE, empreinte TEXT,
    date_arrete TEXT, solde_initial REAL, solde_final REAL,
    total_debit REAL, total_credit REAL, controle TEXT);
CREATE TABLE IF NOT EXISTS operations(
    id INTEGER PRIMARY KEY AUTOINCREMENT, releve_id INTEGER, date_op TEXT,
    libelle TEXT, montant REAL, sens TEXT, doute TEXT DEFAULT '',
    statut TEXT DEFAULT 'a_traiter', proposition TEXT DEFAULT '', note TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS rapprochements(
    operation_id INTEGER, ecriture_id INTEGER, PRIMARY KEY(operation_id, ecriture_id));
CREATE TABLE IF NOT EXISTS mensuel(
    mois TEXT PRIMARY KEY, salaire_net REAL, remb_tva REAL, remb_apport REAL);
CREATE TABLE IF NOT EXISTS historique(
    exercice TEXT, indicateur TEXT, mois INTEGER, valeur REAL,
    PRIMARY KEY(exercice, indicateur, mois));
CREATE TABLE IF NOT EXISTS listes(liste TEXT, valeur TEXT, ordre INTEGER,
    PRIMARY KEY(liste, valeur));
CREATE TABLE IF NOT EXISTS memoire_tiers(
    tiers TEXT PRIMARY KEY, nature TEXT, type_tiers TEXT);
CREATE TABLE IF NOT EXISTS recurrences(
    id INTEGER PRIMARY KEY AUTOINCREMENT, ordre INTEGER, tiers TEXT, nature TEXT, objet TEXT,
    sens TEXT DEFAULT 'débit', ht REAL, taux REAL DEFAULT 0, jour INTEGER DEFAULT 1,
    creer TEXT DEFAULT 'non', debut TEXT DEFAULT '', fin TEXT DEFAULT '');
CREATE TABLE IF NOT EXISTS recurrences_faites(
    recurrence_id INTEGER, mois TEXT, PRIMARY KEY(recurrence_id, mois));
CREATE TABLE IF NOT EXISTS alias_tiers(
    cle TEXT PRIMARY KEY, tiers TEXT);   -- nom lu (nom de fichier…) -> nom corrigé
CREATE TABLE IF NOT EXISTS regles_banque(
    motif TEXT PRIMARY KEY, tiers TEXT, nature TEXT, objet TEXT, action TEXT);
"""

CHAMPS_ECRITURE = [
    "mois",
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
    "echeance",
    "fichier",
    "doutes",
    "ordre",
    "recurrence_id",
    "origine",
    "verifiee",
]

REGLES_BANQUE_DEFAUT = [
    # motif (minuscules, recherché dans le libellé), tiers, nature, objet, action
    ("urssaf", "URSSAF", "Cotisation sociale", "Cotisations URSSAF", "creer"),
    ("free-mobile", "Free", "Frais fixe", "Téléphone", "creer"),
    ("free mobile", "Free", "Frais fixe", "Téléphone", "creer"),
    ("compte personnel", "", "", "Salaire", "salaire"),
    ("apport", "", "", "Apport", "apport"),
]


def maintenant() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# mois de début de l'exercice comptable (10 = octobre → septembre ; 1 = année civile) : option de la
# comptabilité (paramètre « mois_debut_exercice »), réglée à l'ouverture de la base par regler_mois_debut()
MOIS_DEBUT = 10


def regler_mois_debut(m) -> None:
    global MOIS_DEBUT
    try:
        m = int(m)
    except (TypeError, ValueError):
        m = 10
    MOIS_DEBUT = m if 1 <= m <= 12 else 10


def exercice_de_mois(mois: str) -> str:
    """Exercice d'un mois. Octobre → septembre : '2026-10' -> '2026-2027', '2027-03' -> '2026-2027' ;
    année civile : '2026-03' -> '2026'."""
    a, m = int(mois[:4]), int(mois[5:7])
    if MOIS_DEBUT == 1:
        return str(a)
    debut = a if m >= MOIS_DEBUT else a - 1
    return f"{debut}-{debut + 1}"


def mois_de_exercice(label: str) -> list[str]:
    debut = int(label[:4])
    return [f"{debut + (MOIS_DEBUT - 1 + i) // 12}-{(MOIS_DEBUT - 1 + i) % 12 + 1:02d}" for i in range(12)]


def debut_exercice(label: str) -> str:
    """Premier jour de l'exercice (AAAA-MM-JJ)."""
    return mois_de_exercice(label)[0] + "-01"


def fin_exercice(label: str) -> str:
    """Dernier jour de l'exercice (AAAA-MM-JJ)."""
    import calendar

    m = mois_de_exercice(label)[-1]
    return "%s-%02d" % (m, calendar.monthrange(int(m[:4]), int(m[5:7]))[1])


def exercice_precedent(label: str) -> str:
    m = mois_de_exercice(label)[0]
    a, mm = int(m[:4]), int(m[5:7]) - 1
    if mm < 1:
        a, mm = a - 1, 12
    return exercice_de_mois(f"{a}-{mm:02d}")


def nom_mois(mois: str) -> str:
    return MOIS_NOMS[int(mois[5:7]) - 1]


def exercice_du_jour(d: date | None = None) -> str:
    d = d or date.today()
    return exercice_de_mois(f"{d.year}-{d.month:02d}")


class Base:
    def __init__(self, chemin: str):
        self.chemin = chemin
        os.makedirs(os.path.dirname(os.path.abspath(chemin)), exist_ok=True)
        nouveau = not os.path.exists(chemin)
        if not nouveau:
            self._sauvegarde()
        # (DF artisan : une seule connexion partagée par les requêtes, protégées par un verrou)
        self.cx = sqlite3.connect(chemin, check_same_thread=False)
        self.cx.row_factory = sqlite3.Row
        self.cx.executescript(SCHEMA)
        # mises à jour de la base des versions précédentes
        try:
            self.cx.execute("ALTER TABLE ecritures ADD COLUMN recurrence_id INTEGER")
        except sqlite3.OperationalError:
            pass
        try:
            self.cx.execute("ALTER TABLE ecritures ADD COLUMN origine TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            self.cx.execute("ALTER TABLE ecritures ADD COLUMN verifiee TEXT DEFAULT ''")
        except sqlite3.OperationalError:
            pass
        try:
            self.cx.execute("ALTER TABLE mensuel ADD COLUMN paiement_tva REAL")
        except sqlite3.OperationalError:
            pass
        if not self.cx.execute("SELECT 1 FROM parametres WHERE cle='recurrences_initiales'").fetchone():
            for i, (t, n, o, ht, cr) in enumerate([]):
                self.cx.execute(
                    "INSERT INTO recurrences(ordre, tiers, nature, objet, ht, taux, creer, debut)" " VALUES(?,?,?,?,?,0,?,?)",
                    (i, t, n, o, ht, cr, "2026-10" if cr == "oui" else ""),
                )
            self.cx.execute("INSERT INTO parametres VALUES('recurrences_initiales','1')")
        if not self.cx.execute("SELECT 1 FROM parametres WHERE cle='regles_v2'").fetchone():
            # banque et Capeb ont des factures PDF : le relevé est relié à la facture, pas de ligne en double
            self.cx.execute(
                "UPDATE regles_banque SET action='lier' WHERE action='creer' AND "
                "(motif LIKE 'facture cr%dit%agricole' OR motif IN ('capeb','probtp','pro btp'))"
            )
            self.cx.execute("INSERT INTO parametres VALUES('regles_v2','1')")
        self.cx.execute(
            "UPDATE ecritures SET type_tiers=CASE sens WHEN 'débit' THEN 'fournisseur' ELSE 'client' END "
            "WHERE COALESCE(type_tiers,'')='' AND sens IN ('débit','crédit')"
        )
        # avoirs enregistrés en négatif par une version précédente : au crédit, en positif (comme l'Excel)
        self.cx.execute(
            "UPDATE ecritures SET sens=CASE sens WHEN 'débit' THEN 'crédit' ELSE 'débit' END, "
            "ht=-ht, tva=-tva, ttc=-ttc WHERE ttc<0 AND objet LIKE 'AVOIR%'"
        )
        if not self.cx.execute("SELECT 1 FROM parametres WHERE cle='regles_v3'").fetchone():
            self.cx.execute("UPDATE regles_banque SET action='lier' WHERE action='creer' AND motif IN ('probtp','pro btp')")
            self.cx.execute(
                "UPDATE regles_banque SET tiers='ProBTP', nature='Prévoyance santé', objet='Prévoyance',"
                " action='lier' WHERE motif='saf-btp' AND tiers='SAF BTP'"
            )
            self.cx.execute("INSERT INTO parametres VALUES('regles_v3','1')")
        if not self.cx.execute("SELECT 1 FROM parametres WHERE cle='generique_v1'").fetchone():
            # 0.7.111 : formules « Comptable » et « Prévoyance » et filtre du relevé devenus génériques ;
            # une comptabilité existante garde exactement ses anciens calculs (formules personnalisées)
            if not nouveau and self.cx.execute("SELECT 1 FROM ecritures LIMIT 1").fetchone():
                r = self.cx.execute("SELECT valeur FROM parametres WHERE cle='formules_perso'").fetchone()
                try:
                    perso = json.loads(r[0]) if r and r[0] else {}
                except ValueError:
                    perso = {}
                perso.setdefault("comptable", 'SOMME(ht; sens="débit"; tiers="*comptex*")')
                perso.setdefault(
                    "prevoyance",
                    'SOMME(ht; sens="débit"; nature="Prévoyance santé") + '
                    'SOMME(ht; sens="débit"; tiers="probtp*"; nature="!Prévoyance santé")',
                )
                self.cx.execute(
                    "INSERT OR REPLACE INTO parametres VALUES('formules_perso',?)", (json.dumps(perso, ensure_ascii=False),)
                )
                self.cx.execute("INSERT OR IGNORE INTO parametres VALUES('banque_lignes_ignorees','charente-maritime deux')")
            self.cx.execute("INSERT INTO parametres VALUES('generique_v1','1')")
        if nouveau or not self.cx.execute("SELECT 1 FROM listes LIMIT 1").fetchone():
            self._initialiser()
        for k, v in PARAMETRES_DEFAUT.items():
            self.cx.execute("INSERT OR IGNORE INTO parametres VALUES(?,?)", (k, v))
        self.cx.commit()

    # ------------------------------------------------------------------ outils
    def _sauvegarde(self):
        """Copie de sécurité de la base au démarrage (10 dernières gardées)."""
        dossier = os.path.join(os.path.dirname(os.path.abspath(self.chemin)), "sauvegardes")
        os.makedirs(dossier, exist_ok=True)
        cible = os.path.join(dossier, datetime.now().strftime("comptabilite_%Y%m%d_%H%M%S.db"))
        try:
            shutil.copy2(self.chemin, cible)
            fichiers = sorted(f for f in os.listdir(dossier) if f.endswith(".db"))
            for f in fichiers[:-10]:
                os.remove(os.path.join(dossier, f))
        except OSError:
            pass

    PREFIXE_SAUVEGARDE = "comptabilite_sauvegarde_"

    def sauvegarder_vers(self, dossier: str, garder: int = 10) -> str:
        """Copie complète de la base dans `dossier` (ex. Google Drive), à la fermeture du logiciel.
        La copie est d'abord écrite sous un nom provisoire, puis renommée : jamais de fichier à moitié copié.
        Seules les `garder` dernières sauvegardes du logiciel sont gardées (les autres fichiers du dossier
        ne sont jamais touchés)."""
        self.cx.commit()
        os.makedirs(dossier, exist_ok=True)
        nom = datetime.now().strftime(self.PREFIXE_SAUVEGARDE + "%Y%m%d_%H%M%S.db")
        cible = os.path.join(dossier, nom)
        provisoire = cible + ".partiel"
        dest = sqlite3.connect(provisoire)
        try:
            self.cx.backup(dest)
        finally:
            dest.close()
        os.replace(provisoire, cible)
        anciens = sorted(f for f in os.listdir(dossier) if f.startswith(self.PREFIXE_SAUVEGARDE) and f.endswith(".db"))
        for f in anciens[:-garder]:
            try:
                os.remove(os.path.join(dossier, f))
            except OSError:
                pass
        return cible

    def _initialiser(self):
        for i, v in enumerate(NATURES_DEFAUT):
            self.cx.execute("INSERT OR IGNORE INTO listes VALUES('nature',?,?)", (v, i))
        for i, v in enumerate(FOURNISSEURS_DEFAUT):
            self.cx.execute("INSERT OR IGNORE INTO listes VALUES('fournisseur',?,?)", (v, i))
        for ex, d in HISTORIQUE_INITIAL.items():
            self.set_historique(ex, "marge_brute", 0, d["marge_brute"])
            self.set_historique(ex, "ca", 0, d["ca"])
            for i, v in enumerate(d["benefice"]):
                if v is not None:
                    self.set_historique(ex, "benefice", i + 1, v)
        for r in REGLES_BANQUE_DEFAUT:
            self.cx.execute("INSERT OR IGNORE INTO regles_banque VALUES(?,?,?,?,?)", r)
        for t, n in [
            ("Rexel", "Fourniture électrique"),
            ("Sonépar", "Fourniture électrique"),
            ("123Elec", "Fourniture électrique"),
            ("Matérielelectrique.com", "Fourniture électrique"),
            ("Free", "Frais fixe"),
            ("URSSAF", "Cotisation sociale"),
        ]:
            self.cx.execute("INSERT OR IGNORE INTO memoire_tiers VALUES(?,?,?)", (t, n, "fournisseur"))
        self.cx.commit()

    def commit(self):
        self.cx.commit()

    # -------------------------------------------------------------- paramètres
    def param(self, cle: str, defaut: str = "") -> str:
        r = self.cx.execute("SELECT valeur FROM parametres WHERE cle=?", (cle,)).fetchone()
        return r[0] if r and r[0] is not None else PARAMETRES_DEFAUT.get(cle, defaut)

    def param_float(self, cle: str) -> float:
        try:
            return float(str(self.param(cle)).replace(",", "."))
        except ValueError:
            return 0.0

    def objectifs_synthese(self) -> dict:
        """Moyennes à atteindre de la synthèse, par colonne (« Moyenne à atteindre ») : bénéfice HT (le réglage
        moyenne_a_atteindre des paramètres), et les autres colonnes (paramètre objectifs_synthese, en JSON)."""
        try:
            o = json.loads(self.param("objectifs_synthese") or "{}")
        except ValueError:
            o = {}
        o = {k: float(v) for k, v in o.items() if isinstance(v, (int, float))}
        b = self.param_float("moyenne_a_atteindre")
        if b:
            o["benefice_ht"] = b
        else:
            o.pop("benefice_ht", None)
        return o

    def set_objectif_synthese(self, cle: str, valeur):
        """Moyenne à atteindre d'une colonne de la synthèse ; None : aucune."""
        if cle == "benefice_ht":
            self.set_param("moyenne_a_atteindre", valeur if valeur is not None else 0)
            return
        o = self.objectifs_synthese()
        o.pop("benefice_ht", None)
        if valeur is None:
            o.pop(cle, None)
        else:
            o[cle] = float(valeur)
        self.set_param("objectifs_synthese", json.dumps(o))

    def set_param(self, cle: str, valeur):
        self.cx.execute("INSERT OR REPLACE INTO parametres VALUES(?,?)", (cle, str(valeur)))
        self.cx.commit()

    # --------------------------------------------------------------- exercices
    def exercices(self) -> list[sqlite3.Row]:
        return self.cx.execute("SELECT * FROM exercices ORDER BY label").fetchall()

    def exercice(self, label: str) -> sqlite3.Row | None:
        return self.cx.execute("SELECT * FROM exercices WHERE label=?", (label,)).fetchone()

    def creer_exercice(self, label: str, dossier: str = "", treso: float = 0, tva: float = 0):
        self.cx.execute("INSERT OR IGNORE INTO exercices VALUES(?,?,?,?)", (label, dossier, treso, tva))
        self.cx.commit()

    def maj_exercice(self, label: str, **champs):
        for k, v in champs.items():
            self.cx.execute(f"UPDATE exercices SET {k}=? WHERE label=?", (v, label))
        self.cx.commit()

    # ---------------------------------------------------------------- écritures
    def ecritures_mois(self, mois: str) -> list[dict]:
        """Lignes du mois : débits d'abord (lignes récurrentes en tête, dans l'ordre de la liste),
        puis les crédits regroupés en bas."""
        from .extract import cle_nom

        rows = [
            self._dict_ecriture(r)
            for r in self.cx.execute("SELECT * FROM ecritures WHERE mois=? ORDER BY date_facture, ordre, id", (mois,)).fetchall()
        ]
        rang = {}
        for i, r in enumerate(self.recurrences()):
            rang.setdefault(cle_nom(r["tiers"] or ""), i)
        # débits en haut (lignes récurrentes d'abord), crédits (factures clients) regroupés en bas
        return sorted(
            rows,
            key=lambda e: (
                (e.get("sens") or "") == "crédit",
                rang.get(cle_nom(e.get("tiers") or ""), 10**6),
                e.get("date_facture") or "9999",
                e.get("ordre") or 0,
                e["id"],
            ),
        )

    # --------------------------------------------------------- récurrences
    def recurrences(self) -> list[dict]:
        return [dict(r) for r in self.cx.execute("SELECT * FROM recurrences ORDER BY ordre, id")]

    def enregistrer_recurrences(self, lignes: list[dict]):
        gardes = set()
        for i, l in enumerate(lignes):
            vals = (
                i,
                l.get("tiers"),
                l.get("nature"),
                l.get("objet"),
                l.get("sens") or "débit",
                l.get("ht"),
                l.get("taux") or 0,
                l.get("jour") or 1,
                l.get("creer") or "non",
                l.get("debut") or "",
                l.get("fin") or "",
            )
            if l.get("id"):
                self.cx.execute(
                    "UPDATE recurrences SET ordre=?, tiers=?, nature=?, objet=?, sens=?, ht=?, taux=?,"
                    " jour=?, creer=?, debut=?, fin=? WHERE id=?",
                    vals + (l["id"],),
                )
                gardes.add(int(l["id"]))
            else:
                cur = self.cx.execute(
                    "INSERT INTO recurrences(ordre, tiers, nature, objet, sens, ht, taux, jour,"
                    " creer, debut, fin) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    vals,
                )
                gardes.add(cur.lastrowid)
        for r in self.cx.execute("SELECT id FROM recurrences").fetchall():
            if r[0] not in gardes:
                self.cx.execute("DELETE FROM recurrences WHERE id=?", (r[0],))
                self.cx.execute("DELETE FROM recurrences_faites WHERE recurrence_id=?", (r[0],))
        self.cx.commit()

    def ecritures_exercice(self, label: str) -> list[dict]:
        ms = mois_de_exercice(label)
        rows = self.cx.execute(
            f"SELECT * FROM ecritures WHERE mois IN ({','.join('?' * len(ms))}) ORDER BY mois, ordre, id", ms
        ).fetchall()
        return [self._dict_ecriture(r) for r in rows]

    def toutes_ecritures(self) -> list[dict]:
        return [self._dict_ecriture(r) for r in self.cx.execute("SELECT * FROM ecritures").fetchall()]

    def ecriture(self, eid: int) -> dict | None:
        r = self.cx.execute("SELECT * FROM ecritures WHERE id=?", (eid,)).fetchone()
        return self._dict_ecriture(r) if r else None

    @staticmethod
    def _dict_ecriture(r) -> dict:
        d = dict(r)
        try:
            d["doutes"] = json.loads(d.get("doutes") or "{}")
        except ValueError:
            d["doutes"] = {}
        return d

    @staticmethod
    def _type_par_defaut(e: dict):
        if not (e.get("type_tiers") or "").strip() and e.get("sens") in ("débit", "crédit"):
            e["type_tiers"] = "fournisseur" if e["sens"] == "débit" else "client"

    def ajouter_ecriture(self, e: dict) -> int:
        e = dict(e)
        self._type_par_defaut(e)
        e.setdefault("date_saisie", date.today().isoformat())
        if "ordre" not in e or e["ordre"] is None:
            r = self.cx.execute("SELECT COALESCE(MAX(ordre),0)+1 FROM ecritures WHERE mois=?", (e.get("mois"),)).fetchone()
            e["ordre"] = r[0]
        e["doutes"] = json.dumps(e.get("doutes") or {}, ensure_ascii=False)
        cols = [c for c in CHAMPS_ECRITURE if c in e]
        cur = self.cx.execute(
            f"INSERT INTO ecritures({','.join(cols)}) VALUES({','.join('?' * len(cols))})", [e[c] for c in cols]
        )
        self.cx.commit()
        if e.get("tiers"):
            self.memoriser_tiers(e["tiers"], e.get("nature"), e.get("type_tiers"))
        return cur.lastrowid

    def maj_ecriture(self, eid: int, **champs):
        if "doutes" in champs and not isinstance(champs["doutes"], str):
            champs["doutes"] = json.dumps(champs["doutes"], ensure_ascii=False)
        if "sens" in champs and "type_tiers" not in champs:
            r = self.cx.execute("SELECT type_tiers FROM ecritures WHERE id=?", (eid,)).fetchone()
            if r and not (r[0] or "").strip():
                champs = dict(champs, type_tiers="fournisseur" if champs["sens"] == "débit" else "client")
        elif "type_tiers" in champs and not (champs["type_tiers"] or "").strip() and champs.get("sens"):
            champs = dict(champs)
            self._type_par_defaut(champs)
        cols = [c for c in champs if c in CHAMPS_ECRITURE]
        if not cols:
            return
        self.cx.execute(f"UPDATE ecritures SET {','.join(c + '=?' for c in cols)} WHERE id=?", [champs[c] for c in cols] + [eid])
        self.cx.commit()

    def supprimer_ecriture(self, eid: int):
        self.cx.execute("DELETE FROM ecritures WHERE id=?", (eid,))
        self.cx.execute("DELETE FROM rapprochements WHERE ecriture_id=?", (eid,))
        self.cx.execute("UPDATE fichiers SET statut='supprime', ecriture_id=NULL WHERE ecriture_id=?", (eid,))
        self.cx.commit()

    # ------------------------------------------------------------------ listes
    def liste(self, nom: str) -> list[str]:
        return [
            r[0] for r in self.cx.execute("SELECT valeur FROM listes WHERE liste=? ORDER BY ordre, valeur", (nom,)).fetchall()
        ]

    def set_liste(self, nom: str, valeurs: list[str]):
        self.cx.execute("DELETE FROM listes WHERE liste=?", (nom,))
        for i, v in enumerate(valeurs):
            if v.strip():
                self.cx.execute("INSERT OR IGNORE INTO listes VALUES(?,?,?)", (nom, v.strip(), i))
        self.cx.commit()

    def tous_tiers(self) -> list[str]:
        """Fournisseurs de la liste + tous les tiers déjà saisis (sans doublons)."""
        vus, res = set(), []
        for v in (
            self.liste("fournisseur")
            + [
                r[0]
                for r in self.cx.execute(
                    "SELECT DISTINCT tiers FROM ecritures WHERE tiers IS NOT NULL AND tiers<>'' ORDER BY tiers"
                )
            ]
            + [r[0] for r in self.cx.execute("SELECT tiers FROM memoire_tiers ORDER BY tiers")]
        ):
            k = v.strip().lower()
            if k and k not in vus:
                vus.add(k)
                res.append(v.strip())
        return res

    def memoriser_tiers(self, tiers: str, nature: str | None, type_tiers: str | None):
        if not tiers:
            return
        ex = self.cx.execute("SELECT * FROM memoire_tiers WHERE lower(tiers)=lower(?)", (tiers,)).fetchone()
        if ex:
            if nature:
                self.cx.execute("UPDATE memoire_tiers SET nature=? WHERE tiers=?", (nature, ex["tiers"]))
            if type_tiers:
                self.cx.execute("UPDATE memoire_tiers SET type_tiers=? WHERE tiers=?", (type_tiers, ex["tiers"]))
        else:
            self.cx.execute("INSERT INTO memoire_tiers VALUES(?,?,?)", (tiers, nature or "", type_tiers or ""))
        self.cx.commit()

    # ------------------------------------------------- apprentissage des noms
    def set_alias(self, ancien: str, nouveau: str):
        from .extract import cle_nom

        k = cle_nom(ancien)
        if not k or k == cle_nom(nouveau):
            return
        self.cx.execute("INSERT OR REPLACE INTO alias_tiers VALUES(?,?)", (k, nouveau))
        # les alias qui menaient à l'ancien nom mènent maintenant au nouveau
        self.cx.execute("UPDATE alias_tiers SET tiers=? WHERE tiers=?", (nouveau, ancien))
        self.cx.commit()

    def alias_tiers(self) -> dict[str, str]:
        return {r[0]: r[1] for r in self.cx.execute("SELECT cle, tiers FROM alias_tiers")}

    def nb_lignes_tiers(self, nom: str) -> int:
        return self.cx.execute("SELECT COUNT(*) FROM ecritures WHERE tiers=?", (nom,)).fetchone()[0]

    def renommer_tiers(self, ancien: str, nouveau: str) -> int:
        """Remplace un nom de tiers partout (lignes, liste, mémoire) et retient la correction."""
        if ancien == nouveau:
            return 0
        n = self.cx.execute("UPDATE ecritures SET tiers=? WHERE tiers=?", (nouveau, ancien)).rowcount
        self.cx.execute("UPDATE OR IGNORE listes SET valeur=? WHERE liste='fournisseur' AND valeur=?", (nouveau, ancien))
        self.cx.execute("DELETE FROM listes WHERE liste='fournisseur' AND valeur=?", (ancien,))
        vieux = self.cx.execute("SELECT * FROM memoire_tiers WHERE tiers=?", (ancien,)).fetchone()
        if vieux:
            self.cx.execute("DELETE FROM memoire_tiers WHERE tiers=?", (ancien,))
            if not self.cx.execute("SELECT 1 FROM memoire_tiers WHERE tiers=?", (nouveau,)).fetchone():
                self.cx.execute("INSERT INTO memoire_tiers VALUES(?,?,?)", (nouveau, vieux["nature"], vieux["type_tiers"]))
        self.cx.execute("UPDATE regles_banque SET tiers=? WHERE tiers=?", (nouveau, ancien))
        self.cx.commit()
        self.set_alias(ancien, nouveau)
        return n

    def appliquer_nature(self, tiers: str, nature: str, sauf: int | None = None) -> int:
        n = self.cx.execute(
            "UPDATE ecritures SET nature=? WHERE tiers=? AND COALESCE(nature,'')<>? AND id<>?",
            (nature, tiers, nature, sauf or -1),
        ).rowcount
        self.cx.commit()
        return n

    def memoire_tiers(self) -> dict[str, dict]:
        return {r["tiers"]: dict(r) for r in self.cx.execute("SELECT * FROM memoire_tiers")}

    # ----------------------------------------------------------------- mensuel
    def mensuel(self, mois: str) -> dict:
        r = self.cx.execute("SELECT * FROM mensuel WHERE mois=?", (mois,)).fetchone()
        return dict(r) if r else {"mois": mois, "salaire_net": None, "remb_tva": None, "remb_apport": None, "paiement_tva": None}

    def set_mensuel(self, mois: str, **champs):
        self.cx.execute("INSERT OR IGNORE INTO mensuel(mois) VALUES(?)", (mois,))
        for k, v in champs.items():
            self.cx.execute(f"UPDATE mensuel SET {k}=? WHERE mois=?", (v, mois))
        self.cx.commit()

    # -------------------------------------------------------------- historique
    def set_historique(self, exercice: str, indicateur: str, mois: int, valeur):
        if valeur is None or valeur == "":
            self.cx.execute("DELETE FROM historique WHERE exercice=? AND indicateur=? AND mois=?", (exercice, indicateur, mois))
        else:
            self.cx.execute("INSERT OR REPLACE INTO historique VALUES(?,?,?,?)", (exercice, indicateur, mois, float(valeur)))
        self.cx.commit()

    def historique(self) -> dict[str, dict]:
        res: dict[str, dict] = {}
        for r in self.cx.execute("SELECT * FROM historique"):
            d = res.setdefault(r["exercice"], {"marge_brute": None, "ca": None, "benefice": [None] * 12})
            if r["indicateur"] == "benefice" and 1 <= r["mois"] <= 12:
                d["benefice"][r["mois"] - 1] = r["valeur"]
            elif r["indicateur"] in ("marge_brute", "ca"):
                d[r["indicateur"]] = r["valeur"]
        return res

    # ---------------------------------------------------------------- fichiers
    def fichier(self, chemin: str):
        return self.cx.execute("SELECT * FROM fichiers WHERE chemin=?", (chemin,)).fetchone()

    def fichier_par_empreinte(self, empreinte: str):
        return self.cx.execute("SELECT * FROM fichiers WHERE empreinte=? AND statut<>'supprime'", (empreinte,)).fetchone()

    def set_fichier(self, chemin: str, empreinte: str, statut: str, ecriture_id: int | None):
        self.cx.execute(
            "INSERT OR REPLACE INTO fichiers VALUES(?,?,?,?,?)", (chemin, empreinte, statut, ecriture_id, maintenant())
        )
        self.cx.commit()

    # ------------------------------------------------------------------ banque
    def releves(self) -> list[sqlite3.Row]:
        return self.cx.execute("SELECT * FROM releves ORDER BY date_arrete").fetchall()

    def operations(self, releve_id: int | None = None) -> list[dict]:
        if releve_id is None:
            rows = self.cx.execute("SELECT * FROM operations ORDER BY date_op, id").fetchall()
        else:
            rows = self.cx.execute("SELECT * FROM operations WHERE releve_id=? ORDER BY date_op, id", (releve_id,)).fetchall()
        return [dict(r) for r in rows]

    def operation(self, oid: int) -> dict | None:
        r = self.cx.execute("SELECT * FROM operations WHERE id=?", (oid,)).fetchone()
        return dict(r) if r else None

    def maj_operation(self, oid: int, **champs):
        for k, v in champs.items():
            self.cx.execute(f"UPDATE operations SET {k}=? WHERE id=?", (v, oid))
        self.cx.commit()

    def rapprochements_operation(self, oid: int) -> list[int]:
        return [r[0] for r in self.cx.execute("SELECT ecriture_id FROM rapprochements WHERE operation_id=?", (oid,))]

    def ecritures_rapprochees(self) -> set[int]:
        return {r[0] for r in self.cx.execute("SELECT ecriture_id FROM rapprochements")}

    def regles_banque(self) -> list[dict]:
        return [dict(r) for r in self.cx.execute("SELECT * FROM regles_banque")]

    def ajouter_regle_banque(self, motif, tiers, nature, objet, action="creer"):
        self.cx.execute(
            "INSERT OR REPLACE INTO regles_banque VALUES(?,?,?,?,?)", (motif.lower().strip(), tiers, nature, objet, action)
        )
        self.cx.commit()
