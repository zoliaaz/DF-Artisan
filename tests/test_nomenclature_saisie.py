"""Nomenclature en saisie rapide (tableaux) :
- les places vides y sont (pour concevoir le tableau), la colonne « Modules » change la largeur ;
- un type de circuit tapé met le pictogramme, comme dans le panneau ;
- ⚙ ouvre tous les réglages de l'étiquette dans une fenêtre, et le panneau revient à sa place en la fermant ;
- colonnes affichées au choix ; plusieurs étiquettes supprimées d'un coup (Ctrl+clic puis Suppr) ;
- la table défile dans son cadre, qui finit au bas de l'écran (barre horizontale toujours visible)."""

from outils import api
from navigateur import TestNavigateur, attendre


class NomenclatureSaisie(TestNavigateur):
    def ouvrir(self, modules):
        d = self.page.evaluate("(m) => { const d = etVide(); d.rangees = [{ modules: m }]; return d; }", modules)
        p = api("POST", "/api/plans", {"genre": "etiquettes", "nom": "Essai", "donnees": d})
        self.page.set_viewport_size({"width": 1400, "height": 800})
        self.page.evaluate("([s, a]) => aller(s, a)", ["etiquettes", {"id": p["id"]}])
        self.page.locator(".et-module").first.wait_for()
        return p

    def test_saisie(self):
        p = self.ouvrir(
            [
                {"genre": "disj", "rep": "Q1", "calibre": "16 A"},
                {"genre": "vide"},
                {"genre": "disj", "rep": "Q2", "calibre": "10 A"},
            ]
        )
        self.page.locator("button", has_text="Nomenclature").first.click()
        lignes = self.page.locator("table.et-saisie tbody tr")
        lignes.first.wait_for()
        self.assertEqual(lignes.count(), 3, "la place vide est dans la nomenclature")
        self.assertIn("et-nomen-vide", lignes.nth(1).get_attribute("class"))
        # type de circuit tapé : pictogramme
        ent = [t.inner_text() for t in self.page.locator("table.et-saisie thead th").all()]
        ci = ent.index("Type de circuit") - 1
        champ = lignes.first.locator("td").nth(ci + 1).locator("input")
        champ.fill("Éclairage")
        champ.press("Tab")
        # largeur
        cm = ent.index("Modules") - 1
        larg = lignes.nth(2).locator("td").nth(cm + 1).locator("input")
        larg.fill("2")
        larg.press("Tab")
        self.page.wait_for_timeout(1500)
        ms = api("GET", "/api/plans/%d" % p["id"])["donnees"]["rangees"][0]["modules"]
        self.assertEqual(ms[0].get("picto"), "lumiere")
        self.assertEqual(ms[2].get("largeur"), 2)
        # ⚙ : le panneau dans une fenêtre, puis de retour à sa place
        self.page.locator("table.et-saisie tbody tr").first.locator("button", has_text="⚙").click()
        boite = self.page.locator(".modale-boite")
        boite.locator(".et-panneau").wait_for()
        self.assertTrue(boite.locator("text=Appareil").count())
        # (la fenêtre défile sans que le panneau rétrécisse)
        h0 = self.page.evaluate("() => document.querySelector('.modale-boite .et-panneau').getBoundingClientRect().height")
        self.page.mouse.move(700, 400)
        self.page.mouse.wheel(0, 600)
        self.page.wait_for_timeout(300)
        h1 = self.page.evaluate("() => document.querySelector('.modale-boite .et-panneau').getBoundingClientRect().height")
        self.assertAlmostEqual(h0, h1, delta=2)
        self.page.keyboard.press("Escape")
        attendre(
            lambda: self.page.evaluate("() => !!document.querySelector('.et-corps > .et-panneau')"), message="panneau pas revenu"
        )
        # colonnes affichées
        self.page.evaluate("() => localStorage.setItem('dfa_et_nomen_cachees', JSON.stringify(['perso']))")
        self.page.locator("button", has_text="Colonnes affichées").click()
        self.page.locator(".modale-boite label", has_text="Section").locator("input").uncheck()
        self.page.evaluate("() => fermerModale()")
        ent = [t.inner_text() for t in self.page.locator("table.et-saisie thead th").all()]
        self.assertNotIn("Section", ent)
        self.assertNotIn("Note personnelle", ent)
        self.page.evaluate("() => localStorage.removeItem('dfa_et_nomen_cachees')")

    def test_supprimer_plusieurs(self):
        p = self.ouvrir([{"genre": "disj", "rep": "Q%d" % i} for i in range(1, 5)])
        mods = self.page.locator(".et-module")
        mods.nth(0).click()
        mods.nth(2).click(modifiers=["Control"])
        self.page.locator(".et-panneau", has_text="2 étiquettes choisies").wait_for()
        self.page.keyboard.press("Delete")
        self.page.locator(".modale-boite button", has_text="OK").first.click()
        self.page.wait_for_timeout(1500)
        ms = api("GET", "/api/plans/%d" % p["id"])["donnees"]["rangees"][0]["modules"]
        self.assertEqual([m["rep"] for m in ms], ["Q2", "Q4"])

    def test_cadre_au_bas_de_l_ecran(self):
        self.ouvrir([{"genre": "disj", "rep": "Q%d" % i} for i in range(1, 40)])
        self.page.locator("button", has_text="Nomenclature").first.click()
        self.page.locator("table.et-saisie tbody tr").first.wait_for()
        r = self.page.evaluate("""() => { const c = document.querySelector(".et-nomenclature-cadre");
            return { bas: c.getBoundingClientRect().bottom, h: innerHeight, o: getComputedStyle(c).overflowX,
                     page: document.querySelector(".et-page").scrollTop, defile: c.scrollHeight > c.clientHeight }; }""")
        self.assertEqual(r["o"], "scroll", r)
        self.assertEqual(r["page"], 0, r)
        self.assertTrue(r["defile"], r)
        self.assertLessEqual(r["bas"], r["h"] + 1, r)
        self.assertGreater(r["bas"], r["h"] - 20, r)

    def test_tab_et_fleches_gardent_le_curseur(self):
        """valeur changée puis Tab, ou flèche : le curseur passe à la case suivante (il partait dans les menus, la
        table étant refaite)"""
        self.ouvrir([{"genre": "disj", "rep": "Q1", "calibre": "16 A"}, {"genre": "disj", "rep": "Q2", "calibre": "10 A"}])
        self.page.locator("button", has_text="Nomenclature").first.click()
        lignes = self.page.locator("table.et-saisie tbody tr")
        lignes.first.wait_for()
        dans = "() => !!(document.activeElement && document.activeElement.closest('table.et-saisie'))"
        champ = lignes.first.locator("input[type=text]").nth(1)
        champ.fill("Nouveau")
        champ.press("Tab")
        self.assertTrue(self.page.evaluate(dans), "Tab")
        self.page.keyboard.type("x")
        champ = lignes.nth(1).locator("input[type=text]").nth(1)
        champ.fill("Autre")
        champ.press("ArrowUp")
        self.assertTrue(self.page.evaluate(dans), "flèche")
        self.page.wait_for_timeout(1500)
        self.assertTrue(self.page.evaluate(dans), "après l'enregistrement")
        self.page.evaluate("() => localStorage.removeItem('dfa_et_vue')")
