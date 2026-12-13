"""Site de présentation : fabriqué dans un dossier temporaire, servi par un petit serveur web. Une page par menu,
onglets de la barre du haut (une fonctionnalité à la fois), repères sur les captures, documentation jointe."""

import functools
import http.server
import os
import shutil
import sys
import tempfile
import threading
import unittest

import navigateur

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "outils"))
import fabriquer_site  # noqa: E402


class _Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class SitePresentation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if navigateur.sync_playwright is None:
            raise unittest.SkipTest("Playwright pour Python n'est pas installé")
        cls.tmp = tempfile.mkdtemp(prefix="dfartisan-site-")
        fabriquer_site.SORTIE = os.path.join(cls.tmp, "site")
        fabriquer_site.main()
        cls.httpd = http.server.ThreadingHTTPServer(
            ("127.0.0.1", 0), functools.partial(_Silencieux, directory=fabriquer_site.SORTIE)
        )
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        cls.url = "http://127.0.0.1:%d/" % cls.httpd.server_address[1]
        cls._pw = navigateur.sync_playwright().start()
        try:
            cls.nav = cls._pw.chromium.launch()
        except Exception as e:
            cls._pw.stop()
            raise unittest.SkipTest("Chromium de Playwright introuvable : %s" % e)

    @classmethod
    def tearDownClass(cls):
        cls.nav.close()
        cls._pw.stop()
        cls.httpd.shutdown()
        cls.httpd.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_pages_onglets_reperes(self):
        page = self.nav.new_page(viewport={"width": 1300, "height": 850})
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(self.url)
        menus = page.locator(".colonne nav a")
        self.assertGreaterEqual(menus.count(), 12)
        # chaque page du menu s'ouvre, sans image manquante
        for href in [menus.nth(i).get_attribute("href") for i in range(menus.count())]:
            if href.startswith("documentation"):
                continue
            page.goto(self.url + href)
            self.assertEqual(page.locator(".colonne nav a.actif").get_attribute("href"), href)
            for src in page.locator("main img").evaluate_all("l => l.map(i => i.getAttribute('src'))"):
                self.assertEqual(page.request.get(self.url + src).status, 200, src)
        # devis : une fonctionnalité à la fois, l'adresse garde l'onglet
        page.goto(self.url + "devis.html")
        visibles = lambda: [s for s in page.locator("main > .fonction").all() if s.is_visible()]  # noqa: E731
        self.assertEqual(len(visibles()), 1)
        self.assertEqual(page.locator(".repere").count(), 5)
        page.locator(".onglets a", has_text="Analyse").click()
        self.assertEqual(visibles()[0].get_attribute("id"), "analyse")
        self.assertTrue(page.url.endswith("#analyse"))
        page.goto(self.url + "devis.html#achats")
        self.assertEqual(visibles()[0].get_attribute("id"), "achats")
        # plans : bouton vers le module en ligne
        page.goto(self.url + "plans.html")
        self.assertIn("github.io", page.locator("a.bouton", has_text="module Plans").get_attribute("href"))
        # documentation jointe
        page.goto(self.url + "documentation/")
        page.locator("h2").first.wait_for()
        self.assertEqual(erreurs, [])
        page.close()


if __name__ == "__main__":
    unittest.main()
