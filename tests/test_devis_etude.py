"""Étude d'un devis, dans le navigateur : composition d'un ouvrage complétée depuis le catalogue (bouton de la
composition, et menu clic droit > Ajouter à la composition > Article du catalogue…)."""

import unittest

import outils
from navigateur import TestNavigateur
from outils import api


class EtudeDevis(TestNavigateur):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        outils.entreprise_de_test()
        cls.client = outils.client_de_test()
        cls.article = a = api(
            "POST",
            "/api/articles",
            {
                "ref": "ESSAI-COMPO-1",
                "designation": "Boîte d'encastrement essai",
                "unite": "U",
                "prix_achat": 2.5,
                "coef_marge": 2,
            },
        )
        cls.ouvrage = api(
            "POST",
            "/api/ouvrages",
            {
                "ref": "ESSAI-ALIM",
                "designation": "Alimentation essai 2x1,5",
                "unite": "U",
                "elements": [
                    {"type": "article", "article_id": a["id"], "quantite": 3},
                    {"type": "libre", "designation": "Câble essai", "quantite": 1, "prix_unitaire": 4},
                ],
            },
        )

    def test_article_du_catalogue_dans_la_composition(self):
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        d = api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {
                "lignes": [
                    {"type": "tache", "designation": "Prise essai", "unite": "U", "quantite": 1, "composition": [], "niveau": 0}
                ],
                "_modifie_le": d["modifie_le"],
            },
        )
        self.page.evaluate("i => aller('devis', i)", d["id"])
        self.page.get_by_role("button", name="Étude", exact=True).first.click()
        page = self.page
        # clic droit sur l'ouvrage : Ajouter à la composition > Article du catalogue…
        page.locator("tr.tache .champ-ligne").first.click(button="right")
        page.locator(".menu-contextuel .item", has_text="Ajouter à la composition").first.hover()
        page.locator(".menu-contextuel .item", has_text="Article ou ouvrage du catalogue").first.click()
        boite = page.locator(".modale-boite").last
        boite.locator(".modale-titre, h2, h3", has_text="Ajouter à la composition").first.wait_for()
        self.assertEqual(boite.locator(".sous-onglets button", has_text="Lots").count(), 0, "articles et ouvrages seulement")
        boite.locator("input[type=search]").fill("ESSAI-COMPO")
        boite.locator("tr", has_text="Boîte d'encastrement essai").first.click()
        page.locator(".modale-boite .btn.principal", has_text="Terminé").click()
        comp = page.locator(".composition-boite tbody tr[data-k]")
        self.assertEqual(comp.count(), 1)
        self.assertIn("ESSAI-COMPO-1", comp.first.locator("input").first.input_value())
        # le bouton de la composition fait de même
        page.locator(".composition-boite button[data-rc=k]").click()
        boite = page.locator(".modale-boite").last
        boite.locator("input[type=search]").fill("ESSAI-COMPO")
        boite.locator("tr", has_text="Boîte d'encastrement essai").first.click()
        page.locator(".modale-boite .btn.principal", has_text="Terminé").click()
        self.assertEqual(comp.count(), 2)
        # un ouvrage du catalogue : sous-ouvrage, ses éléments groupés sous une ligne d'en-tête
        page.locator(".composition-boite button[data-rc=k]").click()
        boite = page.locator(".modale-boite").last
        boite.locator("input[type=search]").fill("ESSAI-ALIM")
        boite.locator("tr", has_text="Alimentation essai 2x1,5").first.click()
        page.locator(".modale-boite .btn.principal", has_text="Terminé").click()
        self.assertEqual(comp.count(), 4)
        qte = lambda n: comp.nth(n).locator("td[data-col=q] input").input_value()  # noqa: E731
        self.assertEqual(qte(2), "3")
        tete = page.locator(".composition-boite tr.sous-ouvrage-tete")
        self.assertEqual(tete.count(), 1)
        self.assertIn("Alimentation essai 2x1,5", tete.inner_text())
        # quantité du sous-ouvrage : ses éléments restent affichés pour 1 unité, leur quantité réelle suit
        q = tete.locator("input[data-sous-qte]")
        q.fill("12")
        q.press("Tab")
        self.assertEqual((qte(2), qte(3)), ("3", "1"))
        total = lambda n: comp.nth(n).locator("td.tot").inner_text()  # noqa: E731
        self.assertEqual(total(3), "48,00 €", "câble 4 € × 1 × 12")
        # quantité pour 1 unité changée : le total suit
        c3 = comp.nth(3).locator("td[data-col=q] input")
        c3.fill("2")
        c3.press("Tab")
        self.assertEqual(total(3), "96,00 €")
        # repliable : ▾ cache ses éléments, ▸ les remontre
        page.locator(".composition-boite tr.sous-ouvrage-tete .deplie-sous").click()
        self.assertEqual(comp.count(), 2)
        page.locator(".composition-boite tr.sous-ouvrage-tete .deplie-sous").click()
        self.assertEqual(comp.count(), 4)
        # enregistré avec le devis
        page.wait_for_timeout(1500)
        page.keyboard.press("Control+s")
        page.wait_for_timeout(1500)
        compo = api("GET", "/api/documents/%d" % d["id"])["lignes"][0]["composition"]
        self.assertEqual([x.get("sous_ref") for x in compo], [None, None, "ESSAI-ALIM", "ESSAI-ALIM"])
        self.assertEqual([x["quantite"] for x in compo[2:]], [36, 24], "quantités réelles enregistrées")
        # ✕ de l'en-tête : le sous-ouvrage entier part
        page.locator(".composition-boite tr.sous-ouvrage-tete button.danger").click()
        self.assertEqual(comp.count(), 2)
        self.assertEqual(page.locator(".composition-boite tr.sous-ouvrage-tete").count(), 0)

    def test_reference_tapee_puis_entree(self):
        """composition au clavier : Alt+F, la référence tapée puis Entrée remplit l'élément (sans cliquer la liste) ;
        le curseur va dans sa quantité ; la liste flotte par-dessus la page (pas coupée par la composition)"""
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        d = api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {
                "lignes": [
                    {"type": "tache", "designation": "Prise clavier", "unite": "U", "quantite": 1, "composition": [], "niveau": 0}
                ],
                "_modifie_le": d["modifie_le"],
            },
        )
        page = self.page
        page.evaluate("i => aller('devis', i)", d["id"])
        page.get_by_role("button", name="Étude", exact=True).first.click()
        page.locator("tr.tache .champ-ligne").first.click()
        page.keyboard.press("Alt+f")
        page.keyboard.type("Boîte d'enc")
        liste = page.locator("body > .auto-liste.flottante")
        liste.wait_for()
        self.assertTrue(liste.is_visible())
        page.keyboard.press("Control+a")
        page.keyboard.type("essai-compo-1")
        page.keyboard.press("Enter")
        champ_qte = page.locator(".composition-boite tbody tr[data-k='0'] td[data-col=q] input")
        champ_qte.wait_for()
        page.wait_for_function(
            "() => document.activeElement && document.activeElement.closest('tr[data-k=\"0\"]') && document.activeElement.classList.contains('nombre')"
        )
        self.assertEqual(page.locator(".composition-boite tbody tr[data-k='0'] input").first.input_value(), "ESSAI-COMPO-1")
        self.assertEqual(page.locator("body > .auto-liste").count(), 0, "liste refermée")

    def test_reference_tapee_puis_tab(self):
        """composition : référence exacte tapée puis Tab : l'élément se remplit aussi"""
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        d = api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {
                "lignes": [
                    {"type": "tache", "designation": "Prise tab", "unite": "U", "quantite": 1, "composition": [], "niveau": 0}
                ],
                "_modifie_le": d["modifie_le"],
            },
        )
        page = self.page
        page.evaluate("i => aller('devis', i)", d["id"])
        page.get_by_role("button", name="Étude", exact=True).first.click()
        page.locator("tr.tache .champ-ligne").first.click()
        page.keyboard.press("Alt+f")
        page.wait_for_function("() => document.activeElement && document.activeElement.placeholder === 'Chercher…'")
        page.keyboard.type("ESSAI-COMPO-1")
        page.keyboard.press("Tab")
        page.wait_for_function(
            "() => [...document.querySelectorAll('.composition-boite tbody tr[data-k=\"0\"] input')].some(i => i.value === \"Boîte d'encastrement essai\")"
        )

    def test_sous_ouvrage_dans_une_facture(self):
        """étude d'une facture (brouillon) : même composition, sous-ouvrage compris"""
        dv = api("POST", "/api/documents", {"client_id": self.client["id"]})
        dv = api(
            "PUT",
            "/api/documents/%d" % dv["id"],
            {
                "objet": "Essai facture",
                "lignes": [
                    {
                        "type": "tache",
                        "designation": "Prise facture",
                        "unite": "U",
                        "quantite": 1,
                        "composition": [],
                        "niveau": 0,
                        "tva": 20,
                    }
                ],
                "_modifie_le": dv["modifie_le"],
            },
        )
        f = api("POST", "/api/factures", {"devis_id": dv["id"]})
        self.assertEqual(f["type"], "facture")
        page = self.page
        page.evaluate("i => aller('factures', i)", f["id"])
        page.get_by_role("button", name="Étude", exact=True).first.click()
        page.locator("tr.tache .icone.deplie").first.click()
        page.locator(".composition-boite button[data-rc=k]").click()
        boite = page.locator(".modale-boite").last
        boite.locator("input[type=search]").fill("ESSAI-ALIM")
        boite.locator("tr", has_text="Alimentation essai 2x1,5").first.click()
        page.locator(".modale-boite .btn.principal", has_text="Terminé").click()
        tete = page.locator(".composition-boite tr.sous-ouvrage-tete")
        self.assertEqual(tete.count(), 1)
        q = tete.locator("input[data-sous-qte]")
        q.fill("5")
        q.press("Tab")
        self.assertEqual(page.locator(".composition-boite tr.dans-sous td.tot").last.inner_text(), "20,00 €", "câble 4 € × 5")

    def test_bouton_ouvrage_de_la_composition(self):
        """« + Ouvrage » (Alt+U) : une ligne pour chercher l'ouvrage, sa référence puis Entrée ; le curseur va dans la
        quantité du sous-ouvrage"""
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        d = api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {
                "lignes": [
                    {"type": "tache", "designation": "Prise ouvrage", "unite": "U", "quantite": 1, "composition": [], "niveau": 0}
                ],
                "_modifie_le": d["modifie_le"],
            },
        )
        page = self.page
        page.evaluate("i => aller('devis', i)", d["id"])
        page.get_by_role("button", name="Étude", exact=True).first.click()
        page.locator("tr.tache .champ-ligne").first.click()
        page.keyboard.press("Alt+u")
        page.wait_for_function("() => document.activeElement && document.activeElement.dataset.chercheOuvrage")
        page.keyboard.type("ESSAI-ALIM")
        page.keyboard.press("Enter")
        page.wait_for_function("() => document.activeElement && document.activeElement.dataset.sousQte")
        self.assertEqual(page.locator(".composition-boite tr.sous-ouvrage-tete").count(), 1)
        self.assertEqual(page.locator(".composition-boite tr.dans-sous").count(), 2)
        self.assertEqual(page.locator("input[data-cherche-ouvrage]").count(), 0)

    def test_composition_alignee_sur_l_etude(self):
        """composition dans les colonnes de l'étude : pas de titres à part, mêmes largeurs que l'étude ; ↓ passe à la
        même colonne de l'élément suivant ; icône du type (✋ main d'œuvre)"""
        compo = [
            {
                "type": "main_oeuvre",
                "designation": "Main d'œuvre",
                "unite": "h",
                "quantite": 1,
                "prix_achat": 50,
                "prix_vente": 50,
            },
            {
                "type": "fourniture",
                "ref": "A1",
                "designation": "Fourniture 1",
                "unite": "U",
                "quantite": 2,
                "prix_achat": 3,
                "prix_vente": 4,
            },
            {
                "type": "fourniture",
                "ref": "A2",
                "designation": "Fourniture 2",
                "unite": "U",
                "quantite": 5,
                "prix_achat": 1,
                "prix_vente": 2,
            },
        ]
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        d = api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {
                "lignes": [
                    {
                        "type": "tache",
                        "designation": "Ouvrage aligné",
                        "unite": "U",
                        "quantite": 1,
                        "composition": compo,
                        "niveau": 0,
                    }
                ],
                "_modifie_le": d["modifie_le"],
            },
        )
        page = self.page
        page.evaluate("i => aller('devis', i)", d["id"])
        page.get_by_role("button", name="Étude", exact=True).first.click()
        page.locator("tr.tache .icone.deplie").first.click()
        self.assertEqual(page.locator(".composition-boite thead").count(), 0, "pas de ligne de titres")
        # mêmes colonnes, mêmes largeurs que l'étude
        x_etude = page.evaluate(
            "() => document.querySelector('table.lignes.etude thead th:nth-child(5)').getBoundingClientRect().left"
        )
        x_comp = page.evaluate(
            "() => document.querySelector('.composition-boite tr[data-k=\"1\"] td[data-col=q]').getBoundingClientRect().left"
        )
        self.assertLess(abs(x_etude - x_comp), 4)
        self.assertEqual(page.locator(".composition-boite tr[data-k='0'] .type-element").inner_text(), "✋")
        page.locator(".composition-boite tr[data-k='1'] td[data-col=q] input").click()
        page.keyboard.press("ArrowDown")
        page.wait_for_function(
            "() => document.activeElement.closest('tr[data-k=\"2\"]') && document.activeElement.closest('td').dataset.col === 'q'"
        )

    def _devis_avec_compo(self):
        compo = [
            {
                "type": "main_oeuvre",
                "designation": "Main d'œuvre",
                "unite": "h",
                "quantite": 1,
                "prix_achat": 50,
                "prix_vente": 50,
            },
            {
                "type": "fourniture",
                "ref": "A1",
                "designation": "Fourniture 1",
                "unite": "U",
                "quantite": 2,
                "prix_achat": 3,
                "prix_vente": 4,
            },
        ]
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        return api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {
                "objet": "Essai factures",
                "lignes": [
                    {
                        "type": "tache",
                        "designation": "Ouvrage",
                        "unite": "U",
                        "quantite": 2,
                        "prix_unitaire": 60,
                        "tva": 20,
                        "composition": compo,
                        "niveau": 0,
                    }
                ],
                "_modifie_le": d["modifie_le"],
            },
        )

    def _composition_alignee(self, doc_id):
        page = self.page
        page.evaluate("i => aller('factures', i)", doc_id)
        page.get_by_role("button", name="Étude", exact=True).first.click()
        page.locator("tr.tache .icone.deplie").first.click()
        page.locator(".composition-boite tr[data-k='1']").wait_for()
        nb = page.evaluate("() => document.querySelectorAll('table.lignes.etude thead tr:first-child > th').length")
        self.assertEqual(page.locator(".composition-boite tr[data-k='1'] > td").count(), nb, "autant de cellules que de colonnes")
        x_e = page.evaluate(
            "() => document.querySelector('table.lignes.etude thead th:nth-child(5)').getBoundingClientRect().left"
        )
        x_c = page.evaluate(
            "() => document.querySelector('.composition-boite tr[data-k=\"1\"] > td:nth-child(5)').getBoundingClientRect().left"
        )
        self.assertLess(abs(x_e - x_c), 4)
        return page.locator(".composition-boite tr[data-k='1'] td[data-col=deb] input")

    def test_composition_facture_de_situation(self):
        """facture de situation (colonnes d'avancement en plus) : composition alignée elle aussi"""
        dv = self._devis_avec_compo()
        f = api("POST", "/api/factures", {"devis_id": dv["id"], "genre": "situation"})
        achat = self._composition_alignee(f["id"])
        self.assertTrue(achat.is_enabled())

    def test_composition_facture_emise(self):
        """facture émise : la composition (achats) reste modifiable et alignée ; le reste de l'étude est figé"""
        dv = self._devis_avec_compo()
        f = api("POST", "/api/factures", {"devis_id": dv["id"]})
        if not f["lignes"]:
            f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": dv["lignes"], "_modifie_le": f["modifie_le"]})
        api("POST", "/api/documents/%d/emettre" % f["id"], {})
        achat = self._composition_alignee(f["id"])
        self.assertTrue(achat.is_enabled(), "achats de la composition modifiables")
        self.assertFalse(self.page.locator("tr.tache td[data-col=q] input").first.is_enabled(), "quantité facturée figée")

    def test_composition_avoir(self):
        """avoir d'une facture émise : sa composition s'ouvre alignée elle aussi"""
        dv = self._devis_avec_compo()
        f = api("POST", "/api/factures", {"devis_id": dv["id"]})
        if not f["lignes"]:
            f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": dv["lignes"], "_modifie_le": f["modifie_le"]})
        api("POST", "/api/documents/%d/emettre" % f["id"], {})
        av = api("POST", "/api/documents/%d/avoir" % f["id"], {})
        if any(x.get("type") == "tache" for x in av.get("lignes") or []):
            self._composition_alignee(av["id"])


if __name__ == "__main__":
    unittest.main()
