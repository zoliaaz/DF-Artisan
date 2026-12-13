# -*- coding: utf-8 -*-
"""
DF artisan — serveur local.

Lancé par lancer.bat. Il tourne sur votre PC (adresse 127.0.0.1, invisible depuis le réseau,
sauf accès tablette ouvert à la demande : parties/27_reseau.py) et sert l'interface à Firefox : http://localhost:8765

Fermer la fenêtre noire « DF artisan » arrête le logiciel. Rien ne se perd : chaque
enregistrement est écrit tout de suite dans donnees/batidevis.db.
"""

# (ces modules et noms sont utilisés par les parties du serveur, chargées plus bas dans le même espace de noms :
#  les outils d'analyse qui lisent ce fichier seul les croient inutiles — voir ARCHITECTURE.md, « Vérifier le code »)
from decimal import Decimal  # noqa: F401
import html
import json
import shutil
import os
import pathlib
import re
import sqlite3
import sys
import threading
import traceback
import unicodedata
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import db  # noqa: E402
import suivi_web  # noqa: E402
import zone_notif  # noqa: E402
from db import connexion, maintenant, lire_parametres, ecrire_parametres, numero_suivant  # noqa: E402
from calcul import (
    calculer_totaux,
    format_euros,
    dec,
    preparer_lignes,  # noqa: E402
    prix_composition,
    analyser,
    liste_achats,
    prix_vente_coefs,
    arrondi,
    est_deduction,
)
import import_batifree  # noqa: E402
import import_devis_batifree as idb  # noqa: E402
from html_simple import nettoyer_html, est_html, texte_vers_html  # noqa: E402

VERSION = "0.73.9"
PORT = int(os.environ.get("BATIDEVIS_PORT", "8765"))
WEB = os.path.join(db.RACINE, "web")
TYPES_MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".json": "application/json",
    ".webp": "image/webp",
    ".ttf": "font/ttf",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
    ".xml": "application/xml",
    ".webmanifest": "application/manifest+json",
    ".gif": "image/gif",
}


class ErreurUtilisateur(Exception):
    """Erreur à afficher telle quelle à l'utilisateur (pas un plantage)."""


# ---------------------------------------------------------------------------
# Le serveur est rangé en parties (dossier app/parties), chargées dans l'ordre ci-dessous dans le même
# espace de noms que ce fichier : c'est exactement comme un seul grand fichier, découpé pour s'y retrouver.
# Une partie peut donc utiliser tout ce qui est défini dans les autres ; l'ordre ne compte que pour le code
# exécuté au chargement (décorateur @route, constantes calculées).
# ---------------------------------------------------------------------------
PARTIES = [
    "00_outils.py",
    "01_champs.py",
    "02_clients.py",
    "03_catalogue.py",
    "04_lots.py",
    "05_documents.py",
    "06_factures.py",
    "07_modeles_texte.py",
    "08_serveur_http.py",
    "09_profils.py",
    "10_extension_firefox.py",
    "11_routes_application.py",
    "12_routes_parametres.py",
    "13_routes_clients_batifree.py",
    "14_routes_catalogue.py",
    "15_routes_documents.py",
    "16_suppression_facture.py",
    "17_communes.py",
    "18_familles.py",
    "19_mise_a_jour.py",
    "20_pdf.py",
    "21_plateforme_agreee.py",
    "22_securite.py",
    "23_comptabilite_demarrage.py",
    "24_grammalecte.py",
    "25_plans.py",
    "26_contacts.py",
    "27_reseau.py",
    "28_documents_libres.py",
    "29_symboles.py",
    "30_import_excel.py",
    "31_pdf_tableau.py",
    "32_interventions.py",
]


def _charger_parties():
    dossier = os.path.join(os.path.dirname(os.path.abspath(__file__)), "parties")
    for nom in PARTIES:
        chemin = os.path.join(dossier, nom)
        with open(chemin, encoding="utf-8") as f:
            exec(compile(f.read(), chemin, "exec"), globals())


_charger_parties()


if __name__ == "__main__":
    main()
