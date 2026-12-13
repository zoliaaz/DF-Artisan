"""Impression des étiquettes de tableau (module Tableaux électriques) : la taille imprimée doit être exacte.

Une rangée de 13 modules de 18 mm doit faire 234 mm sur le papier. Si quelque chose dépasse la largeur de la page,
Edge et Chrome réduisent toute l'impression (ex. 96 % : 22,5 cm au lieu de 23,4 cm). Le test lance l'impression
d'un tableau de 4 rangées de 13 modules, puis vérifie :
  - que rien ne dépasse de la page (sinon le navigateur réduirait tout) ;
  - que chaque rangée mesure exactement 13 × 18 mm ;
  - que les 4 rangées tiennent sur une seule feuille A4 paysage.

Il a besoin de Playwright pour Python (avec son navigateur Chromium) ; sinon il est sauté (« sauté » dans le résumé).
"""

import unittest

import outils

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # (Playwright non installé : test sauté)
    sync_playwright = None

MM = 96 / 25.4  # pixels CSS par millimètre


@unittest.skipIf(sync_playwright is None, "Playwright pour Python n'est pas installé")
class ImpressionEtiquettes(unittest.TestCase):
    def setUp(self):
        self.url = outils.demarrer()

    def test_4_rangees_de_13_modules(self):
        with sync_playwright() as pw:
            try:
                nav = pw.chromium.launch()
            except Exception as e:  # (navigateur de Playwright absent)
                self.skipTest("Chromium de Playwright introuvable : %s" % e)
            try:
                ctx = nav.new_context(viewport={"width": 1300, "height": 900})
                page = ctx.new_page()
                page.goto(self.url + "/")
                page.wait_for_function("() => typeof imprimerTableau === 'function' && typeof etVide === 'function'")
                with ctx.expect_page() as fenetre:
                    page.evaluate("""() => {
                        const d = etVide();
                        d.rangees = [0, 1, 2, 3].map(k => ({ modules: Array.from({ length: 13 }, (_, i) => ({
                          genre: "disj", rep: "Q" + (k * 13 + i + 1), texte: "Prises", picto: "prise", calibre: "16 A", courbe: "C", desc: "Pièce" })) }));
                        imprimerTableau("Essai d'impression", d, {}, { ...ET_IMPR_DEFAUT, garde: false, schema: false,
                          nomenclature: false, synoptique: false });
                      }""")
                w = fenetre.value
                w.wait_for_selector("section .bande", timeout=15000)
                w.wait_for_timeout(800)
                w.emulate_media(media="print")
                # rien ne dépasse de sa feuille (largeur de la section imprimée)
                trop = w.evaluate(
                    """() => { const r = []; for (const s of document.querySelectorAll('section')) { const l = s.getBoundingClientRect().right;
                      for (const e of s.querySelectorAll('*')) { const b = e.getBoundingClientRect(); if (b.width && b.right > l + 1) r.push(e.tagName + '.' + String(e.className.baseVal ?? e.className).slice(0, 30)); } }
                      return r.slice(0, 8); }"""
                )
                self.assertEqual(trop, [], "Dépasse de la page (impression réduite) : %s" % trop)
                # chaque rangée : 13 × 18 mm
                largeurs = w.evaluate(
                    "() => [...document.querySelectorAll('.bande svg')].filter(s => !s.closest('.cal') && !s.closest('.ciseau')).map(s => s.getBoundingClientRect().width)"
                )
                self.assertGreaterEqual(len(largeurs), 4)
                for k, px in enumerate(largeurs[:4]):
                    self.assertAlmostEqual(
                        px / MM, 13 * 18, delta=0.5, msg="Rangée %d : %.1f mm au lieu de 234 mm" % (k + 1, px / MM)
                    )
                # une seule feuille pour les 4 rangées
                feuilles = w.evaluate(
                    "() => [...document.querySelectorAll('section')].filter(s => s.querySelector('.bande')).length"
                )
                self.assertEqual(feuilles, 1, "Les 4 rangées devraient tenir sur une feuille A4 paysage")
            finally:
                nav.close()


if __name__ == "__main__":
    unittest.main()
