"""Version web autonome (Plans électriques) : fabriquée dans un dossier temporaire, servie par un petit serveur web.
Bouton « Nouveautés » ; bandeau « nouvelle version » quand version.json change ; rechargement sans perdre les plans."""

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
import fabriquer_plans_web  # noqa: E402


def _ecrire_version(dossier, v):
    with open(os.path.join(dossier, "version.json"), "w") as f:
        json.dump({"version": v}, f)


class _Silencieux(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class PlansWeb(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if navigateur.sync_playwright is None:
            raise unittest.SkipTest("Playwright pour Python n'est pas installé")
        cls.tmp = tempfile.mkdtemp(prefix="dfartisan-plans-web-")
        fabriquer_plans_web.SORTIE = os.path.join(cls.tmp, "plans-electriques")
        fabriquer_plans_web.main()
        cls.dossier = fabriquer_plans_web.SORTIE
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

    def test_nouveautes_et_nouvelle_version(self):
        ctx = self.nav.new_context(viewport={"width": 1300, "height": 850}, service_workers="block")
        page = ctx.new_page()
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        with open(os.path.join(self.dossier, "videos.md"), "w", encoding="utf-8") as f:
            f.write(
                "<!-- mode d'emploi -->\n\n## Dessiner les murs\nOutil **Rectangle**, puis les cotes.\n"
                "https://exemple.invalid/murs\n\n## Poser les prises\n[la vidéo](videos/prises.mp4)\n"
            )
        page.goto(self.url)
        page.wait_for_function("() => typeof aller === 'function' && !!PARAMS")
        v = fabriquer_plans_web.version()
        # vidéos : bouton, liste avec titre, explication et bouton par vidéo
        page.locator("#videos").wait_for()
        page.locator("#videos").click()
        lignes = page.locator(".video-ligne")
        self.assertEqual(lignes.count(), 2)
        self.assertIn("Rectangle", lignes.first.inner_text())
        ctx.route("https://exemple.invalid/**", lambda r: r.fulfill(status=200, body="ok"))
        with page.expect_popup() as pop:
            lignes.first.locator("button", has_text="Regarder").click()
        self.assertEqual(pop.value.url, "https://exemple.invalid/murs")
        pop.value.close()
        page.evaluate("() => fermerModale()")
        self.assertEqual(page.evaluate("() => window.VERSION_PLANS"), v)
        # nouveautés : point orange avant la 1re lecture, fenêtre avec la liste
        b = page.locator("#nouveautes")
        self.assertIn("non-vu", b.get_attribute("class"))
        b.click()
        boite = page.locator(".modale-boite")
        boite.locator("text=Version " + v).first.wait_for()
        self.assertGreater(boite.locator("li").count(), 3)
        page.evaluate("() => fermerModale()")
        self.assertNotIn("non-vu", b.get_attribute("class"))
        # un plan, puis une nouvelle version en ligne : bandeau, rechargement, le plan est toujours là
        page.evaluate("() => api('POST', '/api/plans', { genre: 'plan', nom: 'Maison gardée', donnees: {} })")
        self.assertEqual(page.locator(".bandeau-maj").count(), 0)
        _ecrire_version(self.dossier, "99.0.0")
        try:
            page.evaluate("() => document.dispatchEvent(new Event('visibilitychange'))")
            page.locator(".bandeau-maj", has_text="99.0.0").wait_for(timeout=10000)
            with page.expect_navigation():
                page.locator(".bandeau-maj button", has_text="Recharger").click()
            page.wait_for_function("() => typeof aller === 'function' && !!PARAMS")
            page.locator("text=Maison gardée").first.wait_for(timeout=10000)
            self.assertNotIn("non-vu", page.locator("#nouveautes").get_attribute("class"), "nouveautés déjà vues")
        finally:
            _ecrire_version(self.dossier, v)
        ctx.close()
        self.assertEqual(erreurs, [])


if __name__ == "__main__":
    unittest.main()
