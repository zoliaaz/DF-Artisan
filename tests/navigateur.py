"""Outils des tests dans le navigateur (Playwright pour Python) : DF artisan ouvert sur le serveur de test.

Sans Playwright, ou sans son navigateur Chromium, les tests qui s'en servent sont sautés (« sauté » dans le résumé).
"""

import json
import os
import time
import unittest

import outils

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # (Playwright non installé : tests sautés)
    sync_playwright = None

DONNEES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "donnees")


def plan_essai(**plus):
    """Crée le plan d'essai (2 armoires, 7 circuits, 4 pièces) ; renvoie sa ligne."""
    with open(os.path.join(DONNEES, "plan_essai.json"), encoding="utf-8") as f:
        j = json.load(f)
    return outils.api("POST", "/api/plans", {"genre": "plan", "nom": j["nom"], "donnees": j["donnees"], **plus})


def attendre(fonction, delai=20, message="délai dépassé"):
    """Attend qu'une fonction renvoie une valeur vraie (lecture de l'API après un enregistrement automatique)."""
    fin = time.time() + delai
    while True:
        v = fonction()
        if v:
            return v
        if time.time() > fin:
            raise AssertionError(message)
        time.sleep(0.25)


class TestNavigateur(unittest.TestCase):
    """Un navigateur pour toute la classe ; self.page : une page neuve sur DF artisan à chaque test."""

    @classmethod
    def setUpClass(cls):
        if sync_playwright is None:
            raise unittest.SkipTest("Playwright pour Python n'est pas installé")
        cls.url = outils.demarrer()
        cls._pw = sync_playwright().start()
        try:
            cls.nav = cls._pw.chromium.launch()
        except Exception as e:  # (navigateur de Playwright absent)
            cls._pw.stop()
            raise unittest.SkipTest("Chromium de Playwright introuvable : %s" % e)

    @classmethod
    def tearDownClass(cls):
        cls.nav.close()
        cls._pw.stop()

    def setUp(self):
        self.ctx = self.nav.new_context(viewport={"width": 1400, "height": 900})
        self.page = self.ctx.new_page()
        self.erreurs = []
        self.page.on("pageerror", lambda e: self.erreurs.append(str(e)))
        self.page.goto(self.url + "/")
        self.page.wait_for_function("() => typeof aller === 'function' && !!PARAMS && typeof PARAMS === 'object'")

    def tearDown(self):
        self.ctx.close()
        self.assertEqual(self.erreurs, [], "Erreurs JavaScript dans la page")

    def aller(self, section, arg=None, attente=1500):
        self.page.evaluate("([s, a]) => aller(s, a)", [section, arg])
        self.page.wait_for_timeout(attente)

    def valider_modale(self):
        """Clique le bouton principal de la fenêtre ouverte."""
        self.page.locator(".modale-boite .btn.principal").last.click()
