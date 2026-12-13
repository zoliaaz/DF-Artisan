"""Suivi des factures (entrées / sorties), intégré à DF artisan.

Les modules de ce dossier sont ceux du logiciel « Suivi des factures » (lecture des PDF, relevés bancaires,
rapprochement, calculs, formules, export Excel), repris tels quels : mêmes calculs, même base de données
(comptabilite.db). Seule l'interface est refaite dans DF artisan (web/suivi.js).
"""

import os
import sys

_VENDOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor")
if _VENDOR not in sys.path:
    sys.path.append(_VENDOR)  # openpyxl, et_xmlfile, pypdf (une version installée passe avant)
