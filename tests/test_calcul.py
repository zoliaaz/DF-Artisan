"""Calculs des devis et factures (app/calcul.py) : totaux, TVA, options, lots, situations, échéances."""

import unittest

import outils  # noqa: F401  (chemin vers app/)
import calcul as C


def ligne(q, pu, tva=20, **k):
    return dict({"type": "ligne", "quantite": q, "prix_unitaire": pu, "tva": tva}, **k)


class Totaux(unittest.TestCase):
    def test_ligne_simple(self):
        t = C.calculer_totaux([ligne(2, 10.5)])
        self.assertEqual(t["total_ht"], 21.0)
        self.assertEqual(t["total_tva"], 4.2)
        self.assertEqual(t["total_ttc"], 25.2)

    def test_plusieurs_taux(self):
        t = C.calculer_totaux([ligne(1, 100, 20), ligne(1, 100, 10), ligne(1, 100, 5.5)])
        self.assertEqual(t["total_ht"], 300.0)
        self.assertEqual(t["total_tva"], 35.5)
        self.assertEqual([d["taux"] for d in t["detail_tva"]], [20.0, 10.0, 5.5])

    def test_arrondi_au_centime(self):
        # 3 x 0,333 = 0,999 -> 1,00 € ; TVA 20 % = 0,20
        t = C.calculer_totaux([ligne(3, 0.333)])
        self.assertEqual(t["total_ht"], 1.0)
        self.assertEqual(t["total_ttc"], 1.2)

    def test_autoliquidation_sans_tva(self):
        t = C.calculer_totaux([ligne(1, 1000, 20)], autoliquidation=True)
        self.assertEqual(t["total_tva"], 0.0)
        self.assertEqual(t["total_ttc"], 1000.0)

    def test_options_non_comptees(self):
        t = C.calculer_totaux([ligne(1, 100), ligne(1, 50, option=1)])
        self.assertEqual(t["total_ht"], 100.0)
        self.assertEqual(t["total_options_ht"], 50.0)

    def test_option_heritee_du_lot(self):
        lignes = [{"type": "lot", "designation": "Option", "option": 1, "niveau": 0}, dict(ligne(1, 80), niveau=1), ligne(1, 20)]
        t = C.calculer_totaux(lignes)
        self.assertEqual(t["total_ht"], 20.0)

    def test_textes_sans_montant(self):
        t = C.calculer_totaux([{"type": "texte", "designation": "Remarque", "quantite": 5, "prix_unitaire": 9}, ligne(1, 10)])
        self.assertEqual(t["total_ht"], 10.0)

    def test_situation_avancement(self):
        # facture de situation : 40 % de 1 000 €
        t = C.calculer_totaux([ligne(1, 1000, avancement=40)])
        self.assertEqual(t["total_ht"], 400.0)

    def test_echeancier_acompte(self):
        t = C.calculer_totaux(
            [ligne(1, 1000)], echeancier=[{"pct": 30, "libelle": "à la commande"}, {"solde": True, "libelle": "fin"}]
        )
        self.assertEqual(t["total_ttc"], 1200.0)
        self.assertEqual(t["acompte"], 360.0)
        self.assertEqual(t["solde"], 840.0)
        self.assertAlmostEqual(sum(e["montant"] for e in t["echeances"]), 1200.0, places=2)


class Prix(unittest.TestCase):
    def test_coefficients(self):
        # prix de vente = achat x frais généraux x bénéfice
        self.assertAlmostEqual(float(C.prix_vente_coefs(100, 1.2, 1.1)), 132.0, places=2)

    def test_arrondi(self):
        self.assertEqual(float(C.arrondi("2.675")), 2.68)
        self.assertEqual(float(C.arrondi("2.665")), 2.67)


if __name__ == "__main__":
    unittest.main()


class ObjectifsSynthese(unittest.TestCase):
    """Suivi, synthèse : moyenne à atteindre par colonne (bénéfice HT = l'ancien réglage, les autres en JSON)."""

    def test_objectifs(self):
        import os
        import tempfile

        from suivi import db

        b = db.Base(os.path.join(tempfile.mkdtemp(), "suivi.db"))
        self.assertEqual(b.objectifs_synthese(), {})
        b.set_objectif_synthese("benefice_ht", 3000)
        b.set_objectif_synthese("marge_brute", 9000)
        b.set_objectif_synthese("ca_ht", 12000.5)
        self.assertEqual(b.objectifs_synthese(), {"benefice_ht": 3000.0, "marge_brute": 9000.0, "ca_ht": 12000.5})
        self.assertEqual(b.param_float("moyenne_a_atteindre"), 3000.0)  # (le réglage des paramètres suit)
        b.set_objectif_synthese("ca_ht", None)
        b.set_objectif_synthese("benefice_ht", None)
        self.assertEqual(b.objectifs_synthese(), {"marge_brute": 9000.0})
        b.cx.close()


class ExerciceComptable(unittest.TestCase):
    """Début de l'exercice de la comptabilité : octobre → septembre, ou année civile."""

    def tearDown(self):
        from suivi import db

        db.regler_mois_debut(10)

    def test_octobre(self):
        from suivi import db, service

        db.regler_mois_debut(10)
        self.assertEqual(db.exercice_de_mois("2026-10"), "2026-2027")
        self.assertEqual(db.exercice_de_mois("2027-09"), "2026-2027")
        self.assertEqual(db.mois_de_exercice("2026-2027")[0], "2026-10")
        self.assertEqual(db.fin_exercice("2026-2027"), "2027-09-30")
        self.assertEqual(db.exercice_precedent("2026-2027"), "2025-2026")
        self.assertEqual(service.exercice_du_dossier("2026-2027 - Facture client et fournisseur"), "2026-2027")

    def test_annee_civile(self):
        from suivi import db, service

        db.regler_mois_debut(1)
        self.assertEqual(db.exercice_de_mois("2026-03"), "2026")
        self.assertEqual(db.mois_de_exercice("2026"), ["2026-%02d" % m for m in range(1, 13)])
        self.assertEqual(db.debut_exercice("2026"), "2026-01-01")
        self.assertEqual(db.fin_exercice("2026"), "2026-12-31")
        self.assertEqual(db.exercice_precedent("2026"), "2025")
        self.assertEqual(service.exercice_du_dossier("2026 - Facture client et fournisseur"), "2026")

    def test_avril(self):
        from suivi import db

        db.regler_mois_debut(4)
        self.assertEqual(db.exercice_de_mois("2027-03"), "2026-2027")
        self.assertEqual(db.fin_exercice("2026-2027"), "2027-03-31")
