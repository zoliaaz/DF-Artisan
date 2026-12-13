"""Écran « Importer depuis Excel » (Paramètres > Général) : l'aperçu montre les nombres par feuille et les erreurs,
la case « mettre à jour » relance l'aperçu, « Importer » écrit les données."""

import json
import os
import tempfile

from outils import api
from navigateur import TestNavigateur, attendre


class EcranImportExcel(TestNavigateur):
    def test_apercu_puis_import(self):
        import openpyxl

        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        ws = wb.create_sheet("Articles")
        ws.append(["Référence", "Désignation", "Prix de vente HT", "TVA %", "Unité"])
        ws.append(["ECR-1", "Article de l'écran d'import", "12,5", "20", "u"])
        ws.append(["ECR-2", "Prix illisible", "abc", "20", "u"])
        chemin = os.path.join(tempfile.mkdtemp(), "ecran.xlsx")
        wb.save(chemin)

        # (la fenêtre de choix du fichier ne s'ouvre pas pendant les tests : le chemin est ajouté à la demande)
        def ajouter_chemin(route):
            corps = json.loads(route.request.post_data or "{}")
            corps.setdefault("chemin", chemin)
            route.continue_(post_data=json.dumps(corps))

        self.page.route("**/api/import/excel/analyse", ajouter_chemin)
        self.page.evaluate("() => fenetreImportExcel()")
        boite = self.page.locator(".modale-boite").last
        boite.locator("text=Articles").first.wait_for()
        texte = boite.inner_text()
        self.assertIn("ecran.xlsx", texte)
        self.assertIn("ligne 3", texte)
        self.assertFalse(api("GET", "/api/articles?q=ECR-1")["articles"], "l'aperçu n'écrit rien")
        boite.locator("label", has_text="Mettre aussi à jour").locator("input").check()
        self.page.wait_for_timeout(500)
        # ligne 3 (prix illisible) : « importer quand même »
        boite.locator("label", has_text="ligne 3").locator("input").check()
        boite.locator("text=0 ligne(s) seront ignorées").wait_for()
        self.assertTrue(boite.locator("label", has_text="ligne 3").locator("input").is_checked())
        if os.environ.get("CAPTURE"):
            self.page.screenshot(path=os.environ["CAPTURE"])
        self.valider_modale()
        a = attendre(lambda: api("GET", "/api/articles?q=ECR-1")["articles"], message="article non importé")
        self.assertEqual(a[0]["prix_vente"], 12.5)
        self.assertTrue(attendre(lambda: api("GET", "/api/articles?q=ECR-2")["articles"], message="ligne forcée non importée"))


if __name__ == "__main__":
    import unittest

    unittest.main()
