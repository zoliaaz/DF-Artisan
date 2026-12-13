"""Version web autonome des schémas (Schémas interphone) : fabriquée dans un dossier temporaire, servie par un petit
serveur web. Nouveau schéma, appareils, fil posé au doigt (tactile), schéma gardé dans le navigateur après
rechargement, enregistrement en fichier puis réouverture dans un autre navigateur."""

import functools
import http.server
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest

import navigateur

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RACINE, "outils"))
import fabriquer_schemas_web  # noqa: E402


class _Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class SchemasWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if navigateur.sync_playwright is None:
            raise unittest.SkipTest("Playwright pour Python n'est pas installé")
        cls.tmp = tempfile.mkdtemp(prefix="dfartisan-schemas-web-")
        cls.dossier = fabriquer_schemas_web.main(os.path.join(cls.tmp, "schemas-interphone"), zipper=False)
        cls.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(_Silencieux, directory=cls.dossier))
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
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def test_schema_autonome_au_doigt(self):
        ctx = self.nav.new_context(viewport={"width": 1300, "height": 850}, service_workers="block", has_touch=True)
        page = ctx.new_page()
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        page.goto(self.url)
        page.wait_for_function("() => typeof aller === 'function' && !!PARAMS && !!document.querySelector('.fiche')")
        self.assertEqual(page.evaluate("window.VERSION_SCHEMAS"), fabriquer_schemas_web.version())
        page.locator("#nouveau-schema").click()
        page.locator(".si-outils").wait_for()
        # ni clients ni devis : seulement l'adresse
        self.assertEqual(page.locator(".entete-fiche button", has_text="Adresse").count(), 1)
        for nom in ("Alimentation 230 V / 12 V", "Gâche électrique"):
            page.locator(".si-outils .btn.principal").click()
            page.locator(".menu-contextuel .item", has_text=nom).first.click()
        page.locator(".si-outils button[data-vue=multifilaire]").click()
        page.wait_for_timeout(200)
        apps = page.locator(".si-app")
        # au doigt : toucher une borne puis l'autre
        apps.nth(0).locator("[data-borne]").nth(2).tap()
        apps.nth(1).locator("[data-borne]").nth(0).tap()
        self.assertEqual(page.locator(".si-fils tbody tr").count(), 1)
        page.wait_for_timeout(1500)  # (enregistrement dans le navigateur)
        page.reload()
        page.wait_for_function("() => typeof aller === 'function' && !!document.querySelector('table.resultats')")
        page.locator("table.resultats tr.cliquable").first.click()
        page.locator(".si-app").first.wait_for()
        self.assertEqual(page.locator(".si-liaison").count(), 1, "schéma gardé dans le navigateur")
        # enregistrer en fichier
        with page.expect_download() as tel:
            page.locator("#exporter").click()
        fichier = os.path.join(self.tmp, "mes.schemas.json")
        tel.value.save_as(fichier)
        with open(fichier, encoding="utf-8") as f:
            x = json.load(f)
        self.assertEqual(x["format"], "schemas-interphone")
        self.assertEqual(len(x["schemas"]), 1)
        self.assertEqual(len(x["schemas"][0]["donnees"]["appareils"]), 2)
        self.assertEqual(erreurs, [])
        ctx.close()
        # réouverture du fichier dans un autre navigateur (vide) : le schéma revient
        ctx = self.nav.new_context(service_workers="block")
        page = ctx.new_page()
        page.goto(self.url)
        page.wait_for_function("() => typeof aller === 'function' && !!document.querySelector('.fiche')")
        with page.expect_file_chooser() as choix:
            page.locator("#importer").click()
        choix.value.set_files(fichier)
        page.locator("table.resultats tr.cliquable").first.click()
        page.locator(".si-app").first.wait_for()
        self.assertEqual(page.locator(".si-app").count(), 2)
        self.assertEqual(page.locator(".si-liaison").count(), 1)
        ctx.close()


if __name__ == "__main__":
    unittest.main()
