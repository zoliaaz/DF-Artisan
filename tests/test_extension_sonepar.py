"""Extension Firefox, encadré de la fiche produit Sonepar (content.js) : dans une page d'essai qui imite la fiche
(EAN, référence fabricant, titre), avec les messages vers l'arrière-plan simulés. Case « Ajouter au catalogue »."""

import os
import unittest

import navigateur

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.path.join(RACINE, "extension-prix", "content.js")

PAGE = """<!doctype html><html><body>
<h1>Interrupteur va-et-vient   blanc</h1>
<span class="gtinValue">3245060000017</span>
<button class="x_buttonText__a" data-cs-capture>Réf. 123456</button>
<button class="x_buttonText__b" data-cs-capture>Réf.fab 067701</button>
</body></html>"""

# (réponses simulées de background.js ; les messages envoyés sont gardés dans window.__messages)
SIMULE = """
window.__messages = [];
window.chrome = { runtime: { sendMessage: (m, cb) => {
  window.__messages.push(m);
  const r = { fetchME: { price: "7,80", url: "https://me.invalid", status: "En stock", stock: 3 },
              fetchRexel: { price: 8.4, url: "https://rexel.invalid", stockAgence: 1, stockNational: 0 },
              soneparSyncEAN: { status: "unknown_ref" },
              ajouterArticle: { ok: true, article: { ref: m.ref, designation: m.designation, prix_tarif: m.prix || 0 } } }[m.type];
  setTimeout(() => cb && cb(r), 10);
} } };
"""


class EncadreSonepar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if navigateur.sync_playwright is None:
            raise unittest.SkipTest("Playwright pour Python n'est pas installé")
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

    def test_ajouter_au_catalogue(self):
        page = self.nav.new_page()
        erreurs = []
        page.on("pageerror", lambda e: erreurs.append(str(e)))
        # (une vraie adresse, servie ici : la page a besoin d'un stockage local, refusé à une page vide)
        page.route(
            "https://www.sonepar.fr/**", lambda r: r.fulfill(status=200, body=PAGE, content_type="text/html; charset=utf-8")
        )
        page.goto("https://www.sonepar.fr/catalog/fr-fr/products/essai")
        page.add_script_tag(content=SIMULE)
        page.add_script_tag(path=CONTENT)
        page.locator("#ean-status-text", has_text="3245060000017").wait_for(timeout=5000)
        page.locator("#rexel-line", has_text="8,40").wait_for()
        page.locator("#df-ajout").check()
        bulle = page.locator("#df-ajout-bulle")
        self.assertTrue(bulle.is_visible())
        self.assertEqual(page.locator("#df-ref").input_value(), "067701")
        self.assertEqual(page.locator("#df-des").input_value(), "Interrupteur va-et-vient blanc")
        self.assertIn("8,40", bulle.locator(".df-px[data-src=rexel]").inner_text())
        # sans fournisseur : demandé
        page.locator("#df-valider").click()
        self.assertIn("fournisseur", page.locator("#df-ajout-etat").inner_text())
        bulle.locator("input[value=rexel]").check()
        page.locator("#df-valider").click()
        page.locator("#df-ajout-texte", has_text="Ajouté au catalogue (067701)").wait_for()
        self.assertFalse(bulle.is_visible())
        self.assertTrue(page.locator("#df-ajout").is_disabled())
        m = [x for x in page.evaluate("() => window.__messages") if x["type"] == "ajouterArticle"][0]
        self.assertEqual((m["ref"], m["source"], m["prix"], m["ean"]), ("067701", "rexel", 8.4, "3245060000017"))
        self.assertEqual(erreurs, [])
        page.close()


if __name__ == "__main__":
    unittest.main()
