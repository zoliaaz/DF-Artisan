# -*- coding: utf-8 -*-
"""
Base de données SQLite (un seul fichier : donnees/batidevis.db).

Tout est rangé dans ce fichier : paramètres de l'entreprise, clients, catalogue
(articles et ouvrages), devis et leurs lignes. Une copie de sauvegarde est faite
automatiquement à chaque démarrage (dossier donnees/sauvegardes, 60 dernières gardées).
"""

import base64
import datetime
import json
import os
import sqlite3

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
DOSSIER_DONNEES = os.path.join(RACINE, "donnees")
# dossier des données choisi dans Paramètres > Général (ex. une installation de développement et une de travail) :
# son chemin est noté dans emplacement_donnees.txt, à la racine de l'installation (jamais remplacé par une mise à jour)
FICHIER_EMPLACEMENT = os.path.join(RACINE, "emplacement_donnees.txt")
try:
    with open(FICHIER_EMPLACEMENT, encoding="utf-8") as _f:
        _choisi = _f.read().strip().strip('"')
    if _choisi:
        DOSSIER_DONNEES = os.path.normpath(_choisi)
except OSError:
    pass
CHEMIN_DB = os.path.join(DOSSIER_DONNEES, "batidevis.db")
DOSSIER_SAUVEGARDES = os.path.join(DOSSIER_DONNEES, "sauvegardes")
SAUVEGARDES_GARDEES = 60

VERSION_SCHEMA = 4

SCHEMA = """
CREATE TABLE IF NOT EXISTS parametres (
    cle    TEXT PRIMARY KEY,
    valeur TEXT
);

CREATE TABLE IF NOT EXISTS compteurs (
    type     TEXT PRIMARY KEY,   -- devis, facture, ...
    prefixe  TEXT NOT NULL,
    prochain INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS clients (
    id          INTEGER PRIMARY KEY,
    type        TEXT NOT NULL DEFAULT 'particulier',   -- particulier | professionnel
    civilite    TEXT DEFAULT '',
    nom         TEXT DEFAULT '',
    prenom      TEXT DEFAULT '',
    societe     TEXT DEFAULT '',
    adresse     TEXT DEFAULT '',
    cp          TEXT DEFAULT '',
    ville       TEXT DEFAULT '',
    email       TEXT DEFAULT '',
    telephone   TEXT DEFAULT '',
    siren       TEXT DEFAULT '',
    tva_intra   TEXT DEFAULT '',
    notes       TEXT DEFAULT '',
    cree_le     TEXT,
    modifie_le  TEXT
);

CREATE TABLE IF NOT EXISTS articles (
    id              INTEGER PRIMARY KEY,
    ref             TEXT NOT NULL UNIQUE,
    designation     TEXT DEFAULT '',
    unite           TEXT DEFAULT 'U',
    prix_tarif      REAL DEFAULT 0,     -- prix fournisseur (avant remise)
    remise          REAL DEFAULT 0,     -- % de remise fournisseur
    prix_achat      REAL DEFAULT 0,     -- prix net d'achat HT
    frais_generaux  REAL DEFAULT 1,     -- coefficient frais généraux
    coef_marge      REAL DEFAULT 1.3,   -- coefficient de marge
    prix_vente      REAL DEFAULT 0,     -- prix de vente HT
    tva             REAL DEFAULT 20,
    ean             TEXT DEFAULT '',
    fournisseur     TEXT DEFAULT '',
    origine         TEXT DEFAULT '',    -- 'batifree' si importé
    actif           INTEGER DEFAULT 1,  -- 0 = archivé (ex. « ARTICLE A SUPPRIMER »)
    notes           TEXT DEFAULT '',
    famille         TEXT DEFAULT '',
    mot_cle         TEXT DEFAULT '',
    maj_le          TEXT
);

-- v0.7.41 : sécurité (mot de passe, code de récupération, clé des copies chiffrées) ; jamais envoyée à la page
CREATE TABLE IF NOT EXISTS securite (
    cle TEXT PRIMARY KEY,
    valeur TEXT
);

-- v0.7.38 : lots du catalogue (un lot tout fait : ses lignes, ex. une ligne matériel et une ligne main d'œuvre)
CREATE TABLE IF NOT EXISTS textes_catalogue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    titre TEXT DEFAULT '',
    texte TEXT DEFAULT '',
    famille TEXT DEFAULT '',
    modifie_le TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nom TEXT DEFAULT '',
    client_id INTEGER,
    document_id INTEGER,
    adresse TEXT DEFAULT '',
    donnees TEXT DEFAULT '{}',
    cree_le TEXT DEFAULT '',
    modifie_le TEXT DEFAULT ''
);
-- Suivi des interventions (module Interventions) : un problème d'une installation, et sa chronologie
CREATE TABLE IF NOT EXISTS interv_problemes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER,
    contact_nom TEXT DEFAULT '',       -- nom d'un contact de la fiche client (résidence, interlocuteur) : lié par le nom
    installation TEXT DEFAULT '',
    adresse TEXT DEFAULT '',
    titre TEXT DEFAULT '',
    statut TEXT DEFAULT 'ouvert',      -- ouvert | surveille | resolu
    notes TEXT DEFAULT '',
    cree_le TEXT DEFAULT '',
    modifie_le TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS interv_evenements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    probleme_id INTEGER NOT NULL REFERENCES interv_problemes(id) ON DELETE CASCADE,
    date TEXT DEFAULT '',
    genre TEXT DEFAULT 'passage',      -- contact (du client) | passage (intervention)
    canal TEXT DEFAULT '',             -- appel, SMS, mail, sur place
    description TEXT DEFAULT '',       -- signalé par le client / constaté
    indication_client TEXT DEFAULT '', -- ce que le client a indiqué (passage)
    cause TEXT DEFAULT '',
    action TEXT DEFAULT '',
    materiel TEXT DEFAULT '',
    duree_h REAL DEFAULT 0,            -- temps passé sur place
    trajet_h REAL DEFAULT 0,           -- temps de trajet
    facturation TEXT DEFAULT '',       -- '' | facture | garantie | offert
    document_id INTEGER,
    cree_le TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS lots_catalogue (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref TEXT DEFAULT '',
    designation TEXT DEFAULT '',
    famille TEXT DEFAULT '',
    quantite REAL DEFAULT 1,
    lignes TEXT,
    notes TEXT DEFAULT '',
    cree_le TEXT,
    maj_le TEXT
);

CREATE TABLE IF NOT EXISTS ouvrages (
    id           INTEGER PRIMARY KEY,
    ref          TEXT NOT NULL UNIQUE,
    designation  TEXT DEFAULT '',     -- titre (en gras sur le devis)
    description  TEXT DEFAULT '',     -- détail (puces « - » possibles)
    unite        TEXT DEFAULT 'FF',
    tva          REAL DEFAULT 20,
    prix_force   REAL,                -- prix imposé (sinon calculé à partir des éléments)
    famille      TEXT DEFAULT '',
    mot_cle      TEXT DEFAULT '',
    modifie_le   TEXT
);

CREATE TABLE IF NOT EXISTS ouvrage_elements (
    id             INTEGER PRIMARY KEY,
    ouvrage_id     INTEGER NOT NULL REFERENCES ouvrages(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL DEFAULT 0,
    type           TEXT NOT NULL DEFAULT 'article',   -- article | main_oeuvre | libre
    article_id     INTEGER REFERENCES articles(id) ON DELETE SET NULL,
    designation    TEXT DEFAULT '',
    quantite       REAL DEFAULT 1,
    prix_unitaire  REAL DEFAULT 0,    -- pour 'libre' (et copie du prix article)
    code_mo        TEXT DEFAULT ''    -- pour 'main_oeuvre' : code du taux horaire (ex. 45HT)
);

CREATE TABLE IF NOT EXISTS documents (
    id                 INTEGER PRIMARY KEY,
    type               TEXT NOT NULL DEFAULT 'devis',
    numero             TEXT NOT NULL,
    date_doc           TEXT NOT NULL,
    client_id          INTEGER REFERENCES clients(id),
    client_fige        TEXT,              -- copie du client au moment de l'enregistrement (JSON)
    objet              TEXT DEFAULT '',
    chantier_adresse   TEXT DEFAULT '',
    statut             TEXT DEFAULT 'brouillon',
    validite_jours     INTEGER DEFAULT 30,
    acompte_pct        REAL DEFAULT 30,
    autoliquidation    INTEGER DEFAULT 0,
    mention_gratuit    INTEGER DEFAULT 1,
    note_entete        TEXT DEFAULT '',   -- texte en rouge au-dessus du tableau
    texte_conditions   TEXT DEFAULT '',   -- conditions de paiement (champs {{...}} acceptés)
    texte_libre        TEXT DEFAULT '',   -- délais, durée, validité...
    origine_id         INTEGER,
    echeancier         TEXT,              -- JSON : [{"pct": 30, "libelle": "..."}, {"solde": true, "libelle": "..."}]
    debut_travaux      TEXT DEFAULT '',
    duree_intervention TEXT DEFAULT '',
    modele_id          INTEGER,           -- conclusion choisie
    total_ht           REAL DEFAULT 0,    -- recopiés à chaque enregistrement (pour les listes)
    total_ttc          REAL DEFAULT 0,
    cree_le            TEXT,
    modifie_le         TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_documents_numero ON documents(type, numero);

CREATE TABLE IF NOT EXISTS document_lignes (
    id             INTEGER PRIMARY KEY,
    document_id    INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    position       INTEGER NOT NULL DEFAULT 0,
    type           TEXT NOT NULL DEFAULT 'ligne',   -- lot | tache | ligne | texte
    niveau         INTEGER DEFAULT 0,               -- 0, 1, 2 : profondeur dans les lots
    option         INTEGER DEFAULT 0,               -- 1 = option : prix affiché, hors total
    ref            TEXT DEFAULT '',
    composition    TEXT,                            -- tâche : JSON de ses éléments (main d'œuvre, fournitures)
    prix_impose    INTEGER DEFAULT 0,               -- tâche : 1 = prix saisi à la main
    designation    TEXT DEFAULT '',
    unite          TEXT DEFAULT '',
    quantite       REAL DEFAULT 1,
    prix_unitaire  REAL DEFAULT 0,
    tva            REAL DEFAULT 20,
    prix_achat     REAL,
    article_id     INTEGER,
    ouvrage_id     INTEGER
);

CREATE TABLE IF NOT EXISTS modeles_texte (
    id               INTEGER PRIMARY KEY,
    type_doc         TEXT NOT NULL DEFAULT 'devis',
    nom              TEXT NOT NULL,
    contenu          TEXT DEFAULT '',
    echeancier       TEXT,            -- JSON, ou NULL = ne change pas l'échéancier du document
    autoliquidation  INTEGER,         -- NULL = ne change pas ; 0 / 1
    position         INTEGER DEFAULT 0
);

-- Contacts d'un client (interlocuteurs, adresses de chantier : résidences d'un syndic...)
CREATE TABLE IF NOT EXISTS client_contacts (
    id           INTEGER PRIMARY KEY,
    client_id    INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    position     INTEGER DEFAULT 0,
    civilite     TEXT DEFAULT '',
    nom          TEXT DEFAULT '',
    fonction     TEXT DEFAULT '',
    adresse      TEXT DEFAULT '',
    cp           TEXT DEFAULT '',
    ville        TEXT DEFAULT '',
    telephone    TEXT DEFAULT '',
    portable     TEXT DEFAULT '',
    email        TEXT DEFAULT '',
    notes        TEXT DEFAULT ''
);

-- Anciens devis et factures de Batifree (en-têtes et montants, pour l'historique du client)
CREATE TABLE IF NOT EXISTS affaires_batifree (
    id              INTEGER PRIMARY KEY,
    code            TEXT NOT NULL UNIQUE,     -- DVS004, FCT032...
    type            TEXT DEFAULT '',          -- D devis, F facture, A acompte, S situation
    date_doc        TEXT DEFAULT '',
    client_code     TEXT DEFAULT '',
    client_id       INTEGER REFERENCES clients(id) ON DELETE SET NULL,
    descriptif      TEXT DEFAULT '',
    montant_ht      REAL DEFAULT 0,
    montant_tva     REAL DEFAULT 0,
    montant_ttc     REAL DEFAULT 0,
    solde_du        REAL DEFAULT 0,
    valide          INTEGER DEFAULT 0,
    etat            INTEGER,
    code_transfert  TEXT DEFAULT '',          -- devis transformé en facture FCT...
    chantier        TEXT DEFAULT ''
);

-- Communes de France (code postal -> ville), pour remplir la ville toute seule
CREATE TABLE IF NOT EXISTS communes (
    cp      TEXT NOT NULL,
    nom     TEXT NOT NULL,
    cle     TEXT NOT NULL,        -- nom sans accents ni tirets, en majuscules (recherche)
    PRIMARY KEY (cp, cle)
);
CREATE INDEX IF NOT EXISTS idx_communes_cle ON communes(cle);

-- Règlements reçus pour une facture (suivi des paiements)
CREATE TABLE IF NOT EXISTS reglements (
    id           INTEGER PRIMARY KEY,
    document_id  INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    date_reglement TEXT NOT NULL,
    montant      REAL NOT NULL DEFAULT 0,
    mode         TEXT DEFAULT '',      -- virement, chèque, espèces, carte
    notes        TEXT DEFAULT '',
    cree_le      TEXT
);
"""

# Colonnes ajoutées après la v0.1 : (table, colonne, définition)
COLONNES_AJOUTEES = [
    ("interv_evenements", "indication_client", "TEXT DEFAULT ''"),  # indication du client, pour un passage
    ("interv_evenements", "trajet_h", "REAL DEFAULT 0"),  # temps de trajet d'un passage
    ("interv_problemes", "contact_nom", "TEXT DEFAULT ''"),  # contact de la fiche client, par son nom
    ("plans", "genre", "TEXT DEFAULT 'plan'"),  # plan d'implantation, ou « eclairage » (étude d'éclairement)
    ("articles", "famille", "TEXT DEFAULT ''"),
    ("articles", "mot_cle", "TEXT DEFAULT ''"),
    ("ouvrages", "famille", "TEXT DEFAULT ''"),
    ("ouvrages", "mot_cle", "TEXT DEFAULT ''"),
    ("ouvrage_elements", "code_mo", "TEXT DEFAULT ''"),
    ("documents", "echeancier", "TEXT"),
    ("documents", "debut_travaux", "TEXT DEFAULT ''"),
    ("documents", "duree_intervention", "TEXT DEFAULT ''"),
    ("documents", "modele_id", "INTEGER"),
    ("document_lignes", "niveau", "INTEGER DEFAULT 0"),
    ("document_lignes", "option", "INTEGER DEFAULT 0"),
    ("document_lignes", "ref", "TEXT DEFAULT ''"),
    ("document_lignes", "composition", "TEXT"),
    ("document_lignes", "prix_impose", "INTEGER DEFAULT 0"),
    ("documents", "mention_tva_reduite", "INTEGER DEFAULT 0"),
    # v0.4 : tâches Batifree
    ("articles", "categorie", "TEXT DEFAULT 'fourniture'"),  # fourniture | sous_traitance | materiel
    ("ouvrages", "coefs", "TEXT"),  # JSON des coefficients par catégorie (comme Batifree)
    ("ouvrages", "origine", "TEXT DEFAULT ''"),  # 'batifree' si importé
    ("ouvrages", "actif", "INTEGER DEFAULT 1"),
    ("ouvrage_elements", "sous_ouvrage_id", "INTEGER"),  # élément de type 'ouvrage' (sous-tâche)
    ("ouvrages", "date_tarif", "TEXT DEFAULT ''"),  # date à laquelle le tarif a été validé
    # v0.4 : clients Batifree
    ("clients", "code", "TEXT DEFAULT ''"),
    ("clients", "portable", "TEXT DEFAULT ''"),
    ("clients", "origine", "TEXT DEFAULT ''"),
    ("clients", "id_batifree", "INTEGER"),
    ("clients", "prospect", "INTEGER DEFAULT 0"),
    ("clients", "valeurs_batifree", "TEXT"),
    ("documents", "ref_libre", "TEXT DEFAULT ''"),
    ("documents", "interlocuteur", "TEXT DEFAULT ''"),
    ("documents", "temps_passe", "REAL"),
    ("documents", "temps_devis", "REAL"),  # (temps du relevé et de la réalisation du devis : analyse, taux horaire réel)
    ("documents", "trajets", "REAL"),  # (nombre de trajets pour le chantier)
    ("documents", "trajet_duree", "REAL"),  # (durée d'un aller-retour, en heures)
    ("documents", "postes", "TEXT"),
    ("documents", "origine", "TEXT DEFAULT ''"),
    ("document_lignes", "ouvert", "INTEGER DEFAULT 0"),  # composition de la tâche dépliée (retenu par devis)
    ("document_lignes", "replie", "INTEGER DEFAULT 0"),
    (
        "document_lignes",
        "verrouille",
        "INTEGER DEFAULT 0",
    ),  # devis accepté : prix verrouillés (déverrouillables à la main)    # lot replié           # 'batifree' : devis repris de Batifree                       # postes (+/-) du pied : remises, plus-values, arrondi                 # heures réellement passées (bilan de rentabilité)   # dernières valeurs importées (pour ne pas écraser vos modifications)
    # v0.6.65 : champs libres du document ({{libre1}} … {{libre5}}, nommés dans les Paramètres)
    ("documents", "champs_libres", "TEXT"),
    # v0.7 : factures, factures d'acompte, avoirs
    ("documents", "genre", "TEXT DEFAULT ''"),  # facture : '' (facture) | 'acompte'
    ("documents", "date_echeance", "TEXT DEFAULT ''"),  # date limite de paiement
    ("documents", "date_travaux", "TEXT DEFAULT ''"),  # fin des travaux (début pour un acompte)
    ("documents", "nature_operation", "TEXT DEFAULT ''"),  # services | biens | mixte
    ("documents", "emise_le", "TEXT"),  # facture validée (numérotée, plus modifiable)
    ("documents", "rendu_fige", "TEXT"),  # paramètres d'impression au moment de l'émission (JSON)
    # v0.7.16 : factures de situation
    ("document_lignes", "avancement", "REAL"),  # % d'avancement cumulé (NULL = ligne entière)
    ("document_lignes", "avancement_prec", "REAL"),  # % de la situation précédente
    # v0.7.29 : mention TVA réduite d'une facture mise toute seule, tant que la case n'a pas été touchée
    ("documents", "tva_reduite_auto", "INTEGER DEFAULT 1"),
    # v0.7.39 : délai de paiement propre à un client (ex. 30 jours fin de mois)
    ("clients", "echeance_jours", "INTEGER"),
    ("clients", "echeance_fin_mois", "INTEGER DEFAULT 0"),
    # v0.7.49 : tampon « Payée » et signature sur une facture payée (NULL = réglage par défaut, 0 = non, 1 = oui)
    ("documents", "tampon_paye", "INTEGER"),
    # v0.7.51 : n° du chèque d'un règlement (imprimé sur le tampon « Payée » et dans « Facture acquittée… »)
    ("reglements", "numero", "TEXT DEFAULT ''"),
    # v0.7.59 : envoi de la facture à la plateforme agréée par e-mail (en_cours / ok / erreur, date, message)
    ("documents", "envoi_pa_etat", "TEXT"),
    ("documents", "envoi_pa_le", "TEXT"),
    ("documents", "envoi_pa_message", "TEXT"),
    # v0.7.115 : envoi par l'API SUPER PDP (n° de la facture chez SUPER PDP, dernier statut connu)
    ("documents", "envoi_pa_ref", "TEXT"),
    ("documents", "envoi_pa_statut", "TEXT"),
    # v0.7.119 : encaissement signalé à SUPER PDP (statut fr:212, e-reporting des paiements) : date
    ("documents", "envoi_pa_encaisse", "TEXT"),
    ("documents", "tva_defaut", "REAL"),  # TVA des nouvelles lignes de ce devis / cette facture
    # v0.7.119 : adresse électronique de facturation donnée par le client (sinon : son SIREN)
    ("clients", "adresse_fe", "TEXT DEFAULT ''"),
]


# ---------------------------------------------------------------------------
# Profils : une base par entreprise (et un profil d'essai). Le profil « principal » est donnees/batidevis.db ;
# les autres sont dans donnees/profils/<id>/batidevis.db, chacun avec ses sauvegardes.
# ---------------------------------------------------------------------------
FICHIER_PROFILS = os.path.join(DOSSIER_DONNEES, "profils.json")
PROFIL_ACTIF = "principal"
PROFIL_ESSAI = False


def lire_profils():
    try:
        with open(FICHIER_PROFILS, encoding="utf-8") as f:
            p = json.load(f)
    except (OSError, ValueError):
        p = {}
    profils = [x for x in (p.get("profils") or []) if isinstance(x, dict) and x.get("id")]
    if not any(x["id"] == "principal" for x in profils):
        profils.insert(0, {"id": "principal", "nom": "", "essai": False})
    actif = p.get("actif") if any(x["id"] == p.get("actif") for x in profils) else "principal"
    return {"actif": actif, "profils": profils}


def ecrire_profils(p):
    os.makedirs(DOSSIER_DONNEES, exist_ok=True)
    tmp = FICHIER_PROFILS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)
    os.replace(tmp, FICHIER_PROFILS)


def dossier_profil(pid):
    return DOSSIER_DONNEES if pid == "principal" else os.path.join(DOSSIER_DONNEES, "profils", pid)


def appliquer_profil(pid):
    """Les connexions suivantes utilisent la base de ce profil."""
    global CHEMIN_DB, DOSSIER_SAUVEGARDES, PROFIL_ACTIF, PROFIL_ESSAI
    p = lire_profils()
    profil = next((x for x in p["profils"] if x["id"] == pid), None) or p["profils"][0]
    PROFIL_ACTIF = profil["id"]
    PROFIL_ESSAI = bool(profil.get("essai"))
    CHEMIN_DB = os.path.join(dossier_profil(PROFIL_ACTIF), "batidevis.db")
    DOSSIER_SAUVEGARDES = os.path.join(dossier_profil(PROFIL_ACTIF), "sauvegardes")
    return profil


def maintenant():
    return datetime.datetime.now().replace(microsecond=0).isoformat(sep=" ")


def connexion():
    os.makedirs(os.path.dirname(CHEMIN_DB), exist_ok=True)
    c = sqlite3.connect(CHEMIN_DB, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys = ON")
    return c


def lignes_en_dicts(rows):
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Valeurs de départ (reprises de votre devis DE144)
# ---------------------------------------------------------------------------
TEXTE_LIBRE_DEFAUT = ""

ECHEANCIER_1_ACOMPTE = [{"pct": 30, "libelle": "avant le début des travaux"}, {"solde": True, "libelle": "à la réception"}]
ECHEANCIER_2_ACOMPTES = [
    {"pct": 30, "libelle": "avant le début des travaux"},
    {"pct": 30, "libelle": "au cours des travaux"},
    {"solde": True, "libelle": "à la réception"},
]

_FIN_DEVIS = (
    "Les travaux se dérouleront normalement à partir du {{debut_travaux}}.\n"
    "La durée de l'intervention est estimée à {{duree_intervention}}.\n\n"
    "Cette proposition commerciale est valable {{validite_jours}} jours.\n"
    "L'acceptation après ce délai pourra entraîner une augmentation des tarifs, ceci afin de "
    "s'adapter à l'inflation générale."
)

# Vos conclusions Batifree, avec les montants et les dates remplis automatiquement
MODELES_INITIAUX = [
    {
        "type_doc": "devis",
        "nom": "Devis - 1 acompte",
        "echeancier": ECHEANCIER_1_ACOMPTE,
        "autoliquidation": None,
        "contenu": "Paiement par chèque ou virement :\n{{echeancier}}\n\n" + _FIN_DEVIS,
    },
    {
        "type_doc": "devis",
        "nom": "Devis - 2 acomptes",
        "echeancier": ECHEANCIER_2_ACOMPTES,
        "autoliquidation": None,
        "contenu": "Paiement à la réception, par chèque ou virement :\n{{echeancier}}\n\n" + _FIN_DEVIS,
    },
    {
        "type_doc": "devis",
        "nom": "Devis - sans acompte",
        "echeancier": [],
        "autoliquidation": None,
        "contenu": "Paiement à la réception, par chèque ou virement.\nDélai de paiement : 30 jours\n\n" + _FIN_DEVIS,
    },
    {
        "type_doc": "devis",
        "nom": "Devis - autoliquidation, sans acompte",
        "echeancier": [],
        "autoliquidation": 1,
        "contenu": _FIN_DEVIS,
    },
]
TEXTE_CONDITIONS_DEFAUT = MODELES_INITIAUX[0]["contenu"]

# Encadré qui remplace l'attestation de TVA réduite (supprimée en 2025), modifiable dans Paramètres > Devis
TITRE_TVA_REDUITE = "(Remplace l'attestation de TVA, depuis février 2025)"
MENTION_TVA_REDUITE = (
    "[i]**" + TITRE_TVA_REDUITE + "**[/i]\n\n"
    "En signant le devis, le client certifie que les conditions pour la TVA à 10 % sont remplies (voir la feuille d'information en dernière page), et que "
    "les travaux sont effectués dans des locaux à usage d'habitation de plus de 2 ans ou destinés à être "
    "affectés à l'habitation à l'issue des travaux, ne répondent pas aux conditions d'exclusion prévues "
    "par les textes, et portent sur des travaux éligibles."
)
# Conclusions des factures (reprises de vos conclusions Batifree), dates et montants remplis automatiquement.
# La 1re conclusion de chaque sorte (facture, acompte, avoir ; avec ou sans autoliquidation) est proposée par défaut.
_PAIEMENT = "**Condition de paiement:**\nRèglement au plus tard le {{date_echeance}} par chèque ou virement.\n{{acquittee}}"
MODELES_FACTURE = [
    {
        "type_doc": "facture",
        "nom": "Facture",
        "autoliquidation": 0,
        "contenu": "**Type d'opération:** {{type_operation}}\n{{tva_debits}}\n\nLes travaux se sont finis le {{date_travaux}}.\n\n"
        + _PAIEMENT,
    },
    {
        "type_doc": "facture",
        "nom": "Facture - dépannage (TVA 10 % urgence)",
        "autoliquidation": 0,
        "contenu": "Intervention d'urgence effectuée dans un local à usage d'habitation, le taux de TVA à 10% est applicable "
        "conformément au §170 du BOI-TVA-LIQ 30-20-90-40.\n\n**Type d'opération:** {{type_operation}}\n{{tva_debits}}\n\n"
        "Les travaux se sont finis le {{date_travaux}}.\n\n" + _PAIEMENT,
    },
    {
        "type_doc": "facture",
        "nom": "Facture - autoliquidation",
        "autoliquidation": 1,
        "contenu": "**Type d'opération:** {{type_operation}}\n\nLes travaux se sont finis le {{date_travaux}}.\n\n"
        "**Condition de paiement:**\nRèglement par chèque ou virement. Délai : {{delai_paiement}} jours.\n"
        "Règlement au plus tard le {{date_echeance}}.\n{{acquittee}}",
    },
    {
        "type_doc": "acompte",
        "nom": "Facture d'acompte",
        "autoliquidation": 0,
        "contenu": "**Type d'opération:** {{type_operation}}\n{{tva_debits}}\n\nTravaux commencés le {{date_travaux}}.\n\n"
        + _PAIEMENT,
    },
    {
        "type_doc": "acompte",
        "nom": "Facture d'acompte - autoliquidation",
        "autoliquidation": 1,
        "contenu": "**Type d'opération:** {{type_operation}}\n\nTravaux commencés le {{date_travaux}}.\n\n"
        "**Condition de paiement:**\nRèglement par chèque ou virement. Délai : {{delai_paiement}} jours.\n"
        "Règlement au plus tard le {{date_echeance}}.\n{{acquittee}}",
    },
    {
        "type_doc": "situation",
        "nom": "Facture de situation",
        "autoliquidation": 0,
        "contenu": "**Type d'opération:** {{type_operation}}\n{{tva_debits}}\n\nAvancement des travaux au {{date_travaux}}.\n\n"
        + _PAIEMENT,
    },
    {
        "type_doc": "situation",
        "nom": "Facture de situation - autoliquidation",
        "autoliquidation": 1,
        "contenu": "**Type d'opération:** {{type_operation}}\n\nAvancement des travaux au {{date_travaux}}.\n\n"
        "**Condition de paiement:**\nRèglement par chèque ou virement. Délai : {{delai_paiement}} jours.\n"
        "Règlement au plus tard le {{date_echeance}}.\n{{acquittee}}",
    },
    {
        "type_doc": "avoir",
        "nom": "Avoir",
        "autoliquidation": None,
        "contenu": "**Type d'opération:** {{type_operation}}\n\nAvoir sur la facture {{facture_origine}} du {{date_facture_origine}}.",
    },
]
MENTION_TVA_REDUITE_FACTURE = (
    "[i]**Mentions pour bénéficier de la TVA à 10%.**[/i]\n[i]**(Remplace l'attestation de TVA, depuis février 2025)**[/i]\n\n"
    "Le client certifie, en payant la facture, que les conditions pour la TVA à 10% sont remplies (voir page suivante), "
    "et que les travaux se sont effectués dans des locaux à usage d'habitation de plus de 2 ans, ne répondent pas aux "
    "conditions d'exclusion prévues par les textes, et portent sur des travaux éligibles."
)
TAUX_MO_INITIAUX = [
    {"code": "45HT", "libelle": "Main d'œuvre", "taux": 45},
    {"code": "50", "libelle": "Main d'œuvre", "taux": 50},
    {"code": "55", "libelle": "Main d'œuvre", "taux": 55},
]


def valeurs_initiales():
    logo = ""
    chemin_logo = os.path.join(ICI, "initial", "logo.jpg")
    if os.path.exists(chemin_logo):
        with open(chemin_logo, "rb") as f:
            logo = "data:image/jpeg;base64," + base64.b64encode(f.read()).decode("ascii")
    # (aucune coordonnée par défaut : chacun saisit les siennes dans Paramètres > Entreprise)
    entreprise = {
        "forme": "",
        "nom_commercial": "",
        "activite": "",
        "dirigeant": "",
        "adresse": "",
        "cp": "",
        "ville": "",
        "telephone": "",
        "email": "",
        "tva_intra": "",
        "siret": "",
        "rm": "",
        "siren": "",
        "iban": "",
        "bic": "",
        "assurance": "",
        "mentions_pied": "Les prix sont établis sur la base des taux de TVA en vigueur au moment de l'offre. "
        "En cas de modification des charges imposée par les pouvoirs publics, il y aura une "
        "variation du prix TTC.\nLes équipements fournis et posés par l'entreprise sont garantis 2 ans.",
        "mention_avenant": "Tous suppléments durant l'exécution des travaux feront l'objet d'un avenant.",
        "mention_forme": "",
        # bas des factures (à la place des mentions du devis et de la mention avenant)
        "mentions_pied_facture": "Les équipements fournis et posés par l'entreprise sont garantis 2 ans.",
        "mention_penalites": "Aucun escompte pour paiement anticipé. Conformément à l'article L441-10 du code du commerce, une indemnité "
        "de recouvrement de 40€ sera exigée en cas de retard de paiement. A cela s'ajoute des pénalités de retard "
        "équivalent à 5 % de la facture, par mois de retard.",
        "logo": logo,
    }
    devis = {
        "validite_jours": 30,
        "acompte_pct": 30,
        "mention_gratuit": True,
        "note_entete": "",
        "texte_conditions": TEXTE_CONDITIONS_DEFAUT,
        "texte_libre": TEXTE_LIBRE_DEFAUT,
        "tva_defaut": 20,
        "taux_tva": [20, 10, 5.5, 0],
        "champs_libres": [
            "",
            "",
            "",
            "",
            "",
        ],  # noms des champs libres 1 à 5 (vide = pas utilisé)   # taux proposés dans les listes (modifiables dans les Paramètres)
        "unite_defaut": "FF",
        "echeancier": ECHEANCIER_1_ACOMPTE,
        "modele_defaut": "Devis - 1 acompte",
        "mention_tva_reduite": MENTION_TVA_REDUITE,
        "titre_tva_reduite": "",  # (v0.6.55 : le titre est la 1re ligne du texte, en gras italique)
        "feuille_tva_reduite": True,  # feuille d'information client en dernière page
        "texte_signature": 'Date, "Bon pour accord" et signature pour valider le devis:',
        "couleurs_lots": [
            "#1f3f8f",
            "#228b22",
            "#a0522d",
            "#7b3f9e",
            "#2f6f7a",
        ],  # lot, sous-lot, sous-sous-lot (comme Batifree), 4e, 5e
        "tailles_lots": [14, 13, 12, 11, 11],  # taille des titres de lot à l'impression (points)
        "mention_autoliquidation": "Autoliquidation de TVA (article 283-2 nonies du CGI) : "
        "la TVA est due par le preneur, {{client_nom}}.",
    }
    catalogue = {
        "taux_horaire": 0,  # ancien réglage unique (v0.1), remplacé par main_oeuvre
        "main_oeuvre": TAUX_MO_INITIAUX,
        "code_mo_defaut": "50",
        "coef_marge_defaut": 1.3,
        "batifree_mdb": "",  # choisi au premier import (bouton « Parcourir… »)
        "batifree_table": "Produits",
        "batifree_choix_extension": r"C:\BatifreePont\extension_choices.json",
        "batifree_clients_mdb": "",  # Clients.mdb de Batifree (import des clients)
    }
    general = {
        "dossier_copie": "",  # copie de sauvegarde supplémentaire (ex. un dossier OneDrive)
        # dossier où sont téléchargées les nouvelles versions (BatiDevis-v….zip), en plus de Téléchargements et du Bureau
        "dossier_mises_a_jour": "",
    }
    facture = {
        "delai_paiement": 30,  # jours : date limite de paiement proposée
        "nature_operation": "mixte",  # services | biens | mixte (mention obligatoire)
        "tva_debits": False,  # option pour le paiement de la TVA d'après les débits
        "mention_tva_debits": "Option pour le paiement de la taxe d'après les débits.",
        "mention_tva_reduite": MENTION_TVA_REDUITE_FACTURE,
        "facturx": True,  # PDF des factures au format Factur-X (fichier XML joint)
    }
    return {"entreprise": entreprise, "devis": devis, "catalogue": catalogue, "general": general, "facture": facture}


def migrer(c):
    """Met à jour une base d'une version précédente, sans rien perdre."""
    for table, col, definition in COLONNES_AJOUTEES:
        cols = {r["name"] for r in c.execute("PRAGMA table_info(%s)" % table)}
        if col not in cols:
            c.execute("ALTER TABLE %s ADD COLUMN %s %s" % (table, col, definition))
    c.execute("UPDATE document_lignes SET type='lot' WHERE type='titre'")
    # échéancier déduit de l'ancien pourcentage d'acompte
    for r in c.execute("SELECT id, acompte_pct FROM documents WHERE echeancier IS NULL").fetchall():
        pct = r["acompte_pct"] or 0
        ech = (
            [{"pct": pct, "libelle": "avant le début des travaux"}, {"solde": True, "libelle": "à la réception"}]
            if pct > 0
            else []
        )
        c.execute("UPDATE documents SET echeancier=? WHERE id=?", (json.dumps(ech, ensure_ascii=False), r["id"]))
    # main d'œuvre des ouvrages sans code de taux : taux par défaut
    code = "50"
    r = c.execute("SELECT valeur FROM parametres WHERE cle='catalogue'").fetchone()
    if r:
        try:
            ancien = float(json.loads(r["valeur"]).get("taux_horaire") or 0)
        except (ValueError, TypeError):
            ancien = 0
        code = {45.0: "45HT", 50.0: "50", 55.0: "55"}.get(ancien, code)
    c.execute("UPDATE ouvrage_elements SET code_mo=? WHERE type='main_oeuvre' AND (code_mo IS NULL OR code_mo='')", (code,))
    if not c.execute("SELECT 1 FROM modeles_texte").fetchone():
        for i, m in enumerate(MODELES_INITIAUX):
            c.execute(
                "INSERT INTO modeles_texte(type_doc, nom, contenu, echeancier, autoliquidation, position) "
                "VALUES (?,?,?,?,?,?)",
                (m["type_doc"], m["nom"], m["contenu"], json.dumps(m["echeancier"], ensure_ascii=False), m["autoliquidation"], i),
            )


TYPES_VERROUILLES = ("lot", "tache", "ligne")


def verrouiller_document(c, doc_id):
    """Devis accepté : les prix de ses lignes sont verrouillés (les tâches gardent leur prix de vente)."""
    c.execute("UPDATE document_lignes SET verrouille=1 WHERE document_id=? AND type IN ('lot','tache','ligne')", (doc_id,))
    c.execute("UPDATE document_lignes SET prix_impose=1 WHERE document_id=? AND type='tache'", (doc_id,))


def verrouiller_acceptes(c):
    for r in c.execute("SELECT id FROM documents WHERE statut='accepte'").fetchall():
        verrouiller_document(c, r["id"])


def code_client_libre(c, date_iso):
    """Code client = date de création JJMMAAAA (ex. 23032026) ; 23032026-2, -3… si plusieurs le même jour."""
    d = str(date_iso or "")[:10]
    base = d[8:10] + d[5:7] + d[0:4] if len(d) == 10 else datetime.date.today().strftime("%d%m%Y")
    code, n = base, 1
    while c.execute("SELECT 1 FROM clients WHERE code=?", (code,)).fetchone():
        n += 1
        code = "%s-%d" % (base, n)
    return code


def initialiser(vierge=False):
    """Crée la base si besoin et ajoute les paramètres manquants (sans jamais écraser les vôtres).
    vierge : nouvelle entreprise (coordonnées vides, numéros à 1) au lieu des paramètres de départ."""
    c = connexion()
    try:
        c.executescript(SCHEMA)
        migrer(c)
        existants = {r["cle"]: r["valeur"] for r in c.execute("SELECT cle, valeur FROM parametres")}
        initiales = valeurs_initiales()
        if not existants:  # nouvelle base : coordonnées vides, numéros à 1
            for k in (
                "forme",
                "nom_commercial",
                "activite",
                "dirigeant",
                "adresse",
                "cp",
                "ville",
                "telephone",
                "email",
                "tva_intra",
                "siret",
                "rm",
                "siren",
                "iban",
                "bic",
                "assurance",
                "mention_forme",
                "logo",
            ):
                initiales["entreprise"][k] = ""
            initiales["general"]["dossier_mises_a_jour"] = ""
            c.execute("INSERT OR IGNORE INTO compteurs(type, prefixe, prochain) VALUES ('devis', 'DE', 1)")
            c.execute("INSERT OR IGNORE INTO compteurs(type, prefixe, prochain) VALUES ('facture', 'FAC', 1)")
        for cle, valeur in initiales.items():
            if cle not in existants:
                c.execute("INSERT INTO parametres(cle, valeur) VALUES (?, ?)", (cle, json.dumps(valeur, ensure_ascii=False)))
            else:
                # nouveaux champs ajoutés dans une version plus récente : on complète seulement
                try:
                    actuel = json.loads(existants[cle])
                except ValueError:
                    actuel = {}
                manquants = {k: v for k, v in valeur.items() if k not in actuel}
                if manquants:
                    actuel.update(manquants)
                    c.execute("UPDATE parametres SET valeur=? WHERE cle=?", (json.dumps(actuel, ensure_ascii=False), cle))
        r = c.execute("SELECT valeur FROM parametres WHERE cle='devis'").fetchone()
        if r:
            dv = json.loads(r["valeur"])
            ancien = str(dv.get("mention_tva_reduite", ""))
            if ancien.startswith("Je soussigné(e) {{client_nom}} certifie") or ancien.startswith(
                "En signant le devis, le client certifie que les conditions pour la TVA à 10 % sont remplies, et que"
            ):
                dv["mention_tva_reduite"] = MENTION_TVA_REDUITE
                c.execute("UPDATE parametres SET valeur=? WHERE cle='devis'", (json.dumps(dv, ensure_ascii=False),))
        # v0.6.73 : familles créées à la main séparées pour les articles et les ouvrages
        r = c.execute("SELECT valeur FROM parametres WHERE cle='catalogue'").fetchone()
        if r:
            ca = json.loads(r["valeur"])
            if "familles" in ca:
                anciennes = ca.pop("familles") or []
                ca.setdefault("familles_articles", list(anciennes))
                ca.setdefault("familles_ouvrages", list(anciennes))
                c.execute("UPDATE parametres SET valeur=? WHERE cle='catalogue'", (json.dumps(ca, ensure_ascii=False),))
        # v0.6.55 : le titre de l'encadré TVA réduite devient la 1re ligne du texte (gras italique)
        r = c.execute("SELECT valeur FROM parametres WHERE cle='devis'").fetchone()
        if r:
            dv = json.loads(r["valeur"])
            titre = str(dv.get("titre_tva_reduite") or "").strip()
            if titre:
                texte = str(dv.get("mention_tva_reduite") or "")
                if not texte.startswith("[i]**" + titre):
                    dv["mention_tva_reduite"] = "[i]**" + titre + "**[/i]\n\n" + texte
                dv["titre_tva_reduite"] = ""
                c.execute("UPDATE parametres SET valeur=? WHERE cle='devis'", (json.dumps(dv, ensure_ascii=False),))
        # v0.7 : numérotation des factures et des avoirs (base créée avant la 0.7)
        if not c.execute("SELECT 1 FROM compteurs WHERE type='facture'").fetchone():
            c.execute("INSERT INTO compteurs(type, prefixe, prochain) VALUES ('facture', 'FAC', 222)")
        if not c.execute("SELECT 1 FROM compteurs WHERE type='avoir'").fetchone():
            c.execute("INSERT INTO compteurs(type, prefixe, prochain) VALUES ('avoir', 'AV', 1)")
        if not c.execute("SELECT 1 FROM parametres WHERE cle='migration_modeles_factures'").fetchone():
            pos = c.execute("SELECT COALESCE(MAX(position), 0) FROM modeles_texte").fetchone()[0]
            for i, m in enumerate(MODELES_FACTURE):
                c.execute(
                    "INSERT INTO modeles_texte(type_doc, nom, contenu, echeancier, autoliquidation, position) VALUES (?,?,?,?,?,?)",
                    (m["type_doc"], m["nom"], m["contenu"], None, m["autoliquidation"], pos + 1 + i),
                )
            c.execute("INSERT INTO parametres(cle, valeur) VALUES ('migration_modeles_factures', '1')")
            c.execute("INSERT INTO parametres(cle, valeur) VALUES ('migration_modeles_situation', '1')")
        # v0.7.16 : conclusions des factures de situation
        if not c.execute("SELECT 1 FROM parametres WHERE cle='migration_modeles_situation'").fetchone():
            pos = c.execute("SELECT COALESCE(MAX(position), 0) FROM modeles_texte").fetchone()[0]
            for i, m in enumerate(x for x in MODELES_FACTURE if x["type_doc"] == "situation"):
                c.execute(
                    "INSERT INTO modeles_texte(type_doc, nom, contenu, echeancier, autoliquidation, position) VALUES (?,?,?,?,?,?)",
                    (m["type_doc"], m["nom"], m["contenu"], None, m["autoliquidation"], pos + 1 + i),
                )
            c.execute("INSERT INTO parametres(cle, valeur) VALUES ('migration_modeles_situation', '1')")
        if not c.execute("SELECT 1 FROM compteurs WHERE type='devis'").fetchone():
            c.execute("INSERT INTO compteurs(type, prefixe, prochain) VALUES ('devis', 'DE', 145)")
        # v0.6.10 : les lots ont une quantité (0 = lot non compté). Avant, elle était enregistrée à 0 : une seule fois, on la met à 1.
        if not c.execute("SELECT 1 FROM parametres WHERE cle='migration_qte_lots'").fetchone():
            c.execute("UPDATE document_lignes SET quantite=1 WHERE type='lot' AND (quantite IS NULL OR quantite=0)")
            c.execute("INSERT INTO parametres(cle, valeur) VALUES ('migration_qte_lots', '1')")
        # v0.6.39 : notes de clients reprises de Batifree restées en RTF brut ({\rtf1…}) : texte simple
        try:
            from import_batifree import rtf_en_texte

            for table in ("clients", "client_contacts"):
                for r in c.execute("SELECT id, notes FROM %s WHERE notes LIKE '{\\rtf%%'" % table).fetchall():
                    c.execute("UPDATE %s SET notes=? WHERE id=?" % table, (rtf_en_texte(r["notes"]), r["id"]))
        except Exception:
            pass
        # v0.6.49 : la mise en page unique devient un modèle de la bibliothèque (choisi par défaut)
        r = c.execute("SELECT valeur FROM parametres WHERE cle='devis'").fetchone()
        if r:
            dv = json.loads(r["valeur"])
            if (
                isinstance(dv.get("mise_en_page"), dict)
                and dv["mise_en_page"].get("entete")
                and not dv.get("modeles_mise_en_page")
            ):
                dv["modeles_mise_en_page"] = [{"id": "m1", "nom": "Ma mise en page", "mp": dv["mise_en_page"]}]
                dv["mise_en_page_defaut"] = "m1"
            change = False
            if "mise_en_page" in dv:
                del dv["mise_en_page"]
                change = True
            # v0.6.54 : tableau des lignes et options des pages font partie du modèle de mise en page
            if any(k in dv for k in ("tableau", "pagination", "rappel_numero")):
                tab = dv.pop("tableau", None)
                pages = {
                    "pagination": dv.pop("pagination", True) is not False,
                    "rappel_numero": dv.pop("rappel_numero", True) is not False,
                }
                perso = isinstance(tab, dict) or not pages["pagination"] or not pages["rappel_numero"]
                if perso:
                    modeles = [
                        m for m in (dv.get("modeles_mise_en_page") or []) if isinstance(m, dict) and isinstance(m.get("mp"), dict)
                    ]
                    for m in modeles:
                        if isinstance(tab, dict) and "tableau" not in m["mp"]:
                            m["mp"]["tableau"] = tab
                        m["mp"].setdefault("pages", pages)
                    if not any(m.get("id") == dv.get("mise_en_page_defaut") for m in modeles):
                        # devis imprimés avec le modèle d'origine : un modèle garde ces paramètres (en-tête d'origine)
                        mp = {"pages": pages}
                        if isinstance(tab, dict):
                            mp["tableau"] = tab
                        modeles.append({"id": "m-reglages", "nom": "Mes paramètres du tableau", "mp": mp})
                        dv["mise_en_page_defaut"] = "m-reglages"
                    dv["modeles_mise_en_page"] = modeles
                change = True
            if change:
                c.execute("UPDATE parametres SET valeur=? WHERE cle='devis'", (json.dumps(dv, ensure_ascii=False),))
        # v0.6.33 : les clients sans code reçoivent la date de leur création comme code (une seule fois)
        if not c.execute("SELECT 1 FROM parametres WHERE cle='migration_codes_clients'").fetchone():
            for r in c.execute("SELECT id, cree_le FROM clients WHERE code IS NULL OR code='' ORDER BY cree_le, id").fetchall():
                c.execute("UPDATE clients SET code=? WHERE id=?", (code_client_libre(c, r["cree_le"]), r["id"]))
            c.execute("INSERT INTO parametres(cle, valeur) VALUES ('migration_codes_clients', '1')")
        # v0.6.21 : les devis déjà acceptés ont leurs prix verrouillés (comme ceux acceptés à partir de maintenant)
        if not c.execute("SELECT 1 FROM parametres WHERE cle='migration_verrou_acceptes'").fetchone():
            verrouiller_acceptes(c)
            c.execute("INSERT INTO parametres(cle, valeur) VALUES ('migration_verrou_acceptes', '1')")
        c.execute("INSERT OR REPLACE INTO parametres(cle, valeur) VALUES ('version_schema', ?)", (str(VERSION_SCHEMA),))
        c.commit()
    finally:
        c.close()


def lire_parametres(c):
    out = {}
    for r in c.execute("SELECT cle, valeur FROM parametres"):
        try:
            out[r["cle"]] = json.loads(r["valeur"])
        except ValueError:
            out[r["cle"]] = r["valeur"]
    out["compteurs"] = {
        r["type"]: {"prefixe": r["prefixe"], "prochain": r["prochain"]} for r in c.execute("SELECT * FROM compteurs")
    }
    return out


def ecrire_parametres(c, valeurs):
    # (etiquettes : thèmes et réglages d'impression du module maison des tableaux ; schemas : modèles d'appareils et câbles)
    for cle in ("entreprise", "devis", "catalogue", "general", "facture", "correcteur", "plans", "etiquettes", "schemas"):
        if cle in valeurs and isinstance(valeurs[cle], dict):
            ligne = c.execute("SELECT valeur FROM parametres WHERE cle=?", (cle,)).fetchone()
            actuel = json.loads(ligne["valeur"]) if ligne else {}
            actuel.update(valeurs[cle])
            for k in [k for k, v in valeurs[cle].items() if v is None]:  # null = revenir au réglage d'origine
                actuel.pop(k, None)
            c.execute(
                "INSERT OR REPLACE INTO parametres(cle, valeur) VALUES (?, ?)", (cle, json.dumps(actuel, ensure_ascii=False))
            )
    for type_doc, cpt in (valeurs.get("compteurs") or {}).items():
        try:
            prochain = int(cpt.get("prochain"))
        except (TypeError, ValueError):
            continue
        c.execute("UPDATE compteurs SET prefixe=?, prochain=? WHERE type=?", (str(cpt.get("prefixe") or ""), prochain, type_doc))


def numero_suivant(c, type_doc):
    """Attribue le prochain numéro (ex. DE145) et avance le compteur. Saute un numéro déjà pris."""
    r = c.execute("SELECT prefixe, prochain FROM compteurs WHERE type=?", (type_doc,)).fetchone()
    prefixe, n = r["prefixe"], r["prochain"]
    while c.execute("SELECT 1 FROM documents WHERE type=? AND numero=?", (type_doc, "%s%d" % (prefixe, n))).fetchone():
        n += 1
    c.execute("UPDATE compteurs SET prochain=? WHERE type=?", (n + 1, type_doc))
    return "%s%d" % (prefixe, n)


# ---------------------------------------------------------------------------
# Sauvegardes
# ---------------------------------------------------------------------------
def sauvegarder(motif="demarrage", dossier=None):
    """Copie cohérente de la base (même si elle est ouverte) dans le dossier de sauvegardes."""
    if not os.path.exists(CHEMIN_DB):
        return None
    dossier = dossier or DOSSIER_SAUVEGARDES
    os.makedirs(dossier, exist_ok=True)
    nom = "batidevis_%s_%s.db" % (datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S"), motif)
    cible = os.path.join(dossier, nom)
    src = sqlite3.connect(CHEMIN_DB)
    dst = sqlite3.connect(cible)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    chiffrer_si_demande(cible)
    # le suivi des factures du profil (suivi/comptabilite.db) est sauvegardé en même temps, au même endroit
    suivi = os.path.join(os.path.dirname(CHEMIN_DB), "suivi", "comptabilite.db")
    if os.path.exists(suivi):
        cible_s = os.path.join(dossier, "suivi_%s_%s.db" % (nom[10:27], motif))
        try:
            src = sqlite3.connect(suivi)
            dst = sqlite3.connect(cible_s)
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            chiffrer_si_demande(cible_s)
        except Exception:
            pass
    nettoyer_sauvegardes(dossier)
    return cible


def lire_securite(chemin=None):
    """Paramètres de sécurité de la base (dict) : cle (hex), emballages, verrou, chiffrer_copies."""
    try:
        c = sqlite3.connect(chemin or CHEMIN_DB)
        try:
            return {r[0]: r[1] for r in c.execute("SELECT cle, valeur FROM securite")}
        finally:
            c.close()
    except sqlite3.Error:
        return {}


def ecrire_securite(c, valeurs):
    for k, v in valeurs.items():
        if v is None:
            c.execute("DELETE FROM securite WHERE cle=?", (k,))
        else:
            c.execute(
                "INSERT INTO securite(cle, valeur) VALUES (?, ?) ON CONFLICT(cle) DO UPDATE SET valeur=excluded.valeur",
                (k, str(v)),
            )


def chiffrer_si_demande(cible):
    """Sauvegarde ou copie : chiffrée si l'option est cochée (Paramètres > Général > Sécurité)."""
    sec = lire_securite()
    if sec.get("chiffrer_copies") != "1" or not sec.get("cle") or not sec.get("emballages"):
        return
    import securite

    clair = cible + ".clair"
    os.replace(cible, clair)
    try:
        securite.chiffrer_fichier(clair, cible, bytes.fromhex(sec["cle"]), json.loads(sec["emballages"]))
    finally:
        try:
            os.remove(clair)
        except OSError:
            pass


def reglage_general(cle, defaut=None):
    """Un réglage de Paramètres > Général (lu directement dans la base, sans connexion du serveur)."""
    try:
        c = sqlite3.connect(CHEMIN_DB)
        try:
            r = c.execute("SELECT valeur FROM parametres WHERE cle='general'").fetchone()
        finally:
            c.close()
        v = (json.loads(r[0]) if r else {}).get(cle)
        return defaut if v is None or v == "" else v
    except Exception:
        return defaut


def sauvegarde_auto(moment):
    """Sauvegarde automatique au démarrage ou à la fermeture, si elle est cochée dans les paramètres
    (par défaut : à la fermeture oui, au démarrage non)."""
    if reglage_general("sauvegarde_" + moment, moment != "demarrage") is not True:
        return None
    return sauvegarder(moment)


def jours_sauvegardes():
    """Nombre de jours de sauvegardes gardés (Paramètres > Général > Sauvegardes), 20 par défaut."""
    try:
        c = sqlite3.connect(CHEMIN_DB)
        try:
            r = c.execute("SELECT valeur FROM parametres WHERE cle='general'").fetchone()
        finally:
            c.close()
        n = int((json.loads(r[0]) if r else {}).get("sauvegardes_jours") or 20)
        return max(2, min(n, 365))
    except Exception:
        return 20


def nettoyer_sauvegardes(dossier):
    """Garde les N dernières sauvegardes du jour (réglage, 5 par défaut), puis la dernière de chacun des jours
    précédents, sur N jours ; les autres sont supprimées (le dossier ne grossit plus sans fin)."""
    jours = jours_sauvegardes()
    limite = (datetime.date.today() - datetime.timedelta(days=jours - 1)).isoformat()
    aujourdhui = datetime.date.today().isoformat()
    try:
        du_jour = max(1, min(int(reglage_general("sauvegardes_du_jour", 5)), 50))
    except (TypeError, ValueError):
        du_jour = 5
    for prefixe in ("batidevis_", "suivi_"):
        _nettoyer(dossier, prefixe, limite, aujourdhui, du_jour)


def _nettoyer(dossier, prefixe, limite, aujourdhui, du_jour=5):
    n = len(prefixe)
    fichiers = sorted(f for f in os.listdir(dossier) if f.startswith(prefixe) and f.endswith(".db"))
    dernier_du_jour = {}
    for f in fichiers:
        dernier_du_jour[f[n : n + 10]] = f  # (préfixe_AAAA-MM-JJ_…, trié : le dernier du jour gagne)
    recents = set([f for f in fichiers if f[n : n + 10] == aujourdhui][-du_jour:])
    for f in fichiers:
        jour = f[n : n + 10]
        garder = f in recents or (jour != aujourdhui and jour >= limite and dernier_du_jour.get(jour) == f)
        if not garder:
            try:
                os.remove(os.path.join(dossier, f))
            except OSError:
                pass


def copier_vers(dossier_externe):
    """Copie supplémentaire (ex. dans OneDrive), si un dossier est réglé."""
    if not dossier_externe:
        return None
    try:
        os.makedirs(dossier_externe, exist_ok=True)
        cible = sauvegarder("copie", dossier_externe)
        return cible
    except Exception:
        return None


# profil choisi la dernière fois
appliquer_profil(lire_profils()["actif"])
