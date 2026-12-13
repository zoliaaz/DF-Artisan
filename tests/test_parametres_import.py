"""Paramètres > Général > Importation – exportation : Batifree dans sa fenêtre (avec ses boutons de reprise et ses
chemins, enregistrés en la fermant), boutons Excel."""

import json
import os
import tempfile

from outils import api
from navigateur import TestNavigateur, attendre


class MenuImportExport(TestNavigateur):
    def test_menu(self):
        self.aller("reglages")
        self.page.locator("button", has_text="Général").first.click()
        self.page.wait_for_timeout(300)
        section = self.page.locator("h3", has_text="Importation – exportation")
        section.scroll_into_view_if_needed()
        for b in ("Batifree…", "Importer depuis Excel…", "Modèle d'import (Excel)…", "Exporter les données (Excel)…"):
            self.assertEqual(self.page.locator("button", has_text=b).count(), 1, b)
        self.assertEqual(self.page.locator("h3", has_text="Reprise depuis Batifree").count(), 0)
        if os.environ.get("CAPTURE"):
            self.page.screenshot(path=os.environ["CAPTURE"] + "-section.png")
        self.page.locator("button", has_text="Batifree…").click()
        boite = self.page.locator(".modale-boite")
        boite.locator("text=Reprise depuis Batifree").wait_for()
        for b in ("Catalogue", "Entreprise", "Clients", "Devis", "Factures"):
            self.assertTrue(boite.locator("button", has_text=b).count(), b)
        if os.environ.get("CAPTURE"):
            self.page.screenshot(path=os.environ["CAPTURE"] + "-batifree.png")
        champ = boite.locator("label", has_text="Table").locator("input")
        champ.fill("Table_essai")
        self.valider_modale()
        attendre(
            lambda: (api("GET", "/api/parametres").get("catalogue") or {}).get("batifree_table") == "Table_essai",
            message="chemin de la fenêtre Batifree non enregistré",
        )
        # rouverte : toujours là
        self.page.locator("button", has_text="Batifree…").click()
        boite.locator("text=Reprise depuis Batifree").wait_for()
        self.assertEqual(boite.locator("label", has_text="Table").locator("input").input_value(), "Table_essai")

    def test_chaque_bouton(self):
        """chaque bouton ouvre bien sa fenêtre (ou fait son travail) depuis la nouvelle rubrique"""
        self.aller("reglages")
        self.page.locator("button", has_text="Général").first.click()
        self.page.wait_for_timeout(300)
        boite = self.page.locator(".modale-boite")
        # Batifree : les 5 reprises, chacune ouvre sa fenêtre et on revient à la fenêtre Batifree en la fermant
        for bouton, titre in (
            ("Catalogue", "Mettre à jour depuis Batifree"),
            ("Entreprise", "Coordonnées de l'entreprise depuis Batifree"),
            ("Clients", "Clients depuis Batifree"),
            ("Devis", "Reprendre les anciens devis de Batifree"),
            ("Factures", "Reprendre les anciennes factures de Batifree"),
        ):
            self.page.locator("button", has_text="Batifree…").click()
            boite.locator("text=Reprise depuis Batifree").wait_for()
            boite.locator("button", has_text=bouton).first.click()
            boite.locator("text=" + titre).first.wait_for(timeout=5000)
            self.page.evaluate("() => fermerModale()")
            boite.locator("text=Reprise depuis Batifree").wait_for(timeout=5000)
            self.page.evaluate("() => fermerModale()")
            self.page.wait_for_timeout(200)
        # Excel : la fenêtre « Enregistrer » / « Ouvrir » de Windows est remplacée par un chemin
        dossier = tempfile.mkdtemp()

        def chemin(nom):
            def f(route):
                corps = json.loads(route.request.post_data or "{}")
                corps.setdefault("chemin", os.path.join(dossier, nom))
                route.continue_(post_data=json.dumps(corps))

            return f

        self.page.route(
            "**/api/fichier/ouvrir", lambda route: route.fulfill(status=200, body="{}", content_type="application/json")
        )
        self.page.route("**/api/export/donnees", chemin("export.xlsx"))
        self.page.locator("button", has_text="Exporter les données (Excel)…").click()
        boite.locator("text=Données exportées").wait_for(timeout=15000)
        self.page.evaluate("() => fermerModale()")
        self.assertTrue(os.path.getsize(os.path.join(dossier, "export.xlsx")) > 1000)
        self.page.route("**/api/import/excel/modele", chemin("modele.xlsx"))
        self.page.locator("button", has_text="Modèle d'import (Excel)…").click()
        attendre(lambda: os.path.isfile(os.path.join(dossier, "modele.xlsx")), message="modèle non enregistré")
        self.page.route("**/api/import/excel/analyse", chemin("export.xlsx"))
        self.page.locator("button", has_text="Importer depuis Excel…").click()
        boite.locator("text=Importer depuis Excel").first.wait_for(timeout=15000)
        self.assertIn("export.xlsx", boite.inner_text())
        self.page.evaluate("() => fermerModale()")
