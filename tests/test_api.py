"""Parcours complets par l'API, sur des données vides (dossier temporaire) :
client -> devis -> facture -> validation (numéro) -> Factur-X -> règlement -> avoir ; catalogue ; protections."""

import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

import outils
from outils import api, ErreurApi

NS = {
    "rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
    "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
}


def lignes_devis():
    return [
        {"type": "lot", "designation": "Électricité", "niveau": 0},
        {
            "type": "ligne",
            "designation": "Prise de courant",
            "quantite": 4,
            "unite": "u",
            "prix_unitaire": 45,
            "tva": 20,
            "niveau": 1,
        },
        {
            "type": "ligne",
            "designation": "Main d'œuvre",
            "quantite": 3,
            "unite": "h",
            "prix_unitaire": 50,
            "tva": 20,
            "niveau": 1,
        },
        {"type": "texte", "designation": "Matériel garanti 2 ans"},
    ]


class Parcours(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        outils.demarrer()
        outils.entreprise_de_test()
        cls.client = outils.client_de_test()

    def nouveau_devis(self):
        d = api("POST", "/api/documents", {"client_id": self.client["id"]})
        return api(
            "PUT", "/api/documents/%d" % d["id"], {"objet": "Essai", "lignes": lignes_devis(), "_modifie_le": d["modifie_le"]}
        )

    def test_temps_du_devis_dans_le_taux_reel(self):
        """onglet Analyse : le temps du relevé et de la réalisation du devis s'ajoute au temps d'intervention pour le
        taux horaire réel ; il est enregistré avec le devis"""
        d = self.nouveau_devis()
        d = api("PUT", "/api/documents/%d" % d["id"], {"temps_passe": 6, "temps_devis": 2, "_modifie_le": d["modifie_le"]})
        self.assertEqual((d["temps_passe"], d["temps_devis"]), (6.0, 2.0))
        a = api("GET", "/api/documents/%d/analyse" % d["id"])
        self.assertAlmostEqual(a["taux_horaire_reel"], round(a["marge_brute"] / 8, 2), places=2)
        self.assertEqual(a["temps_devis"], 2.0)

    def test_temps_relies_au_suivi_de_chantier(self):
        """suivi de chantier : temps passé, temps du devis et trajets reliés chacun à sa colonne, dans les 2 sens ;
        les anciens réglages (« temps total » relié) sont déplacés ; une ligne déjà remplie ne change pas"""
        d = self.nouveau_devis()
        d = api(
            "PUT",
            "/api/documents/%d" % d["id"],
            {"temps_passe": 6, "temps_devis": 1.5, "trajets": 4, "trajet_duree": 0.5, "_modifie_le": d["modifie_le"]},
        )
        a = api("GET", "/api/documents/%d/analyse" % d["id"])
        self.assertAlmostEqual(a["taux_horaire_reel"], round(a["marge_brute"] / 9.5, 2), places=2)
        x = api("GET", "/api/chantiers/devis?numero=" + d["numero"])
        self.assertEqual((x["temps_passe"], x["temps_devis"], x["trajet"]), (6.0, 1.5, 2.0))
        # (anciens réglages : le temps total relié au devis)
        cols = api("GET", "/api/chantiers")["colonnes"]
        for c in cols:
            c.pop("source", None) if c["id"] in ("c9", "c10", "c11") else None
            if c["id"] == "c12":
                c["source"] = "temps_passe"
        api("POST", "/api/chantiers/config", {"colonnes": cols})
        api("POST", "/api/chantiers/ligne", {"id": "essai-neuve", "valeurs": {"c2": d["numero"]}})
        api("POST", "/api/chantiers/ligne", {"id": "essai-remplie", "valeurs": {"c2": d["numero"], "c9": "3"}})
        # (ligne d'avant : écrite sans la marque « liee »)
        import db

        cx = db.connexion()
        cx.execute(
            "INSERT INTO suivi_chantier(id, ordre, valeurs) VALUES('essai-ancienne', 99, ?)", ('{"c2": "%s"}' % d["numero"],)
        )
        cx.commit()
        cx.close()
        r = api("GET", "/api/chantiers")
        src = {c["id"]: c.get("source") for c in r["colonnes"]}
        self.assertEqual((src["c9"], src["c10"], src["c11"], src["c12"]), ("temps_passe", "temps_devis", "trajet", ""))
        lg = {l["_id"]: l for l in r["lignes"]}
        self.assertEqual((lg["essai-neuve"]["c9"], lg["essai-neuve"]["c10"], lg["essai-neuve"]["c11"]), ("6", "1,5", "2"))
        self.assertEqual(lg["essai-remplie"]["c9"], "3", "une valeur tapée n'est pas remplacée")
        self.assertNotIn("c9", lg["essai-ancienne"], "une ancienne ligne n'est pas remplie toute seule")
        # (temps changé depuis le devis : ses lignes suivent, l'ancienne aussi)
        d = api("GET", "/api/documents/%d" % d["id"])
        api("PUT", "/api/documents/%d" % d["id"], {"temps_passe": 7, "_modifie_le": d["modifie_le"]})
        lg = {l["_id"]: l for l in api("GET", "/api/chantiers")["lignes"]}
        self.assertEqual((lg["essai-ancienne"]["c9"], lg["essai-remplie"]["c9"]), ("7", "7"))
        # (trajets tapés dans le suivi : le nombre de trajets du devis est gardé, la durée suit)
        api("POST", "/api/chantiers/temps", {"numero": d["numero"], "valeur": "3", "champ": "trajet"})
        d2 = api("GET", "/api/documents/%d" % d["id"])
        self.assertEqual((d2["trajets"], d2["trajet_duree"]), (4.0, 0.75))
        api("POST", "/api/chantiers/supprimer", {"ids": ["essai-neuve", "essai-remplie", "essai-ancienne"]})
        api("POST", "/api/chantiers/config", {"defaut": True})

    def test_devis_totaux(self):
        d = self.nouveau_devis()
        self.assertEqual(d["type"], "devis")
        self.assertEqual(d["totaux"]["total_ht"], 330.0)  # 4 x 45 + 3 x 50
        self.assertEqual(d["totaux"]["total_ttc"], 396.0)
        self.assertTrue(d["numero"])

    def test_facture_validee_numero_et_facturx(self):
        dv = self.nouveau_devis()
        f = api("POST", "/api/factures", {"devis_id": dv["id"]})
        self.assertEqual(f["type"], "facture")
        self.assertFalse(f.get("emise_le"))
        if not f["lignes"]:
            f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": lignes_devis(), "_modifie_le": f["modifie_le"]})
        f = api("POST", "/api/documents/%d/emettre" % f["id"], {})
        self.assertTrue(f.get("emise_le"))
        self.assertTrue(f["numero"] and not f["numero"].startswith("~"), f["numero"])
        # une facture validée ne se modifie plus
        with self.assertRaises(ErreurApi):
            api("PUT", "/api/documents/%d" % f["id"], {"objet": "changé", "_modifie_le": f["modifie_le"]})
            g = api("GET", "/api/documents/%d" % f["id"])
            if g["objet"] == "changé":
                raise AssertionError("objet modifié après validation")
            raise ErreurApi(0, "refus silencieux")
        # Factur-X : XML EN 16931 cohérent avec les totaux
        import serveur

        c = serveur.connexion()
        try:
            xml = serveur.xml_facturx(c, f["id"])
        finally:
            c.close()
        racine = ET.fromstring(xml if isinstance(xml, bytes) else xml.encode("utf-8"))
        tot = racine.find(".//ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount", NS)
        self.assertEqual(float(tot.text), f["totaux"]["total_ttc"])
        num = racine.find(".//rsm:ExchangedDocument/ram:ID", NS)
        self.assertEqual(num.text, f["numero"])
        prof = racine.find(".//ram:GuidelineSpecifiedDocumentContextParameter/ram:ID", NS)
        self.assertEqual(prof.text, "urn:cen.eu:en16931:2017")

    def test_numeros_qui_se_suivent(self):
        nums = []
        for _ in range(2):
            dv = self.nouveau_devis()
            f = api("POST", "/api/factures", {"devis_id": dv["id"]})
            if not f["lignes"]:
                f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": lignes_devis(), "_modifie_le": f["modifie_le"]})
            nums.append(api("POST", "/api/documents/%d/emettre" % f["id"], {})["numero"])
        chiffres = [int("".join(ch for ch in n if ch.isdigit())[-4:]) for n in nums]
        self.assertEqual(chiffres[1], chiffres[0] + 1, nums)

    def test_reglement_et_reste(self):
        dv = self.nouveau_devis()
        f = api("POST", "/api/factures", {"devis_id": dv["id"]})
        if not f["lignes"]:
            f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": lignes_devis(), "_modifie_le": f["modifie_le"]})
        f = api("POST", "/api/documents/%d/emettre" % f["id"], {})
        api(
            "POST",
            "/api/documents/%d/reglements" % f["id"],
            {"montant": 100, "date_reglement": f["date_doc"], "mode": "virement"},
        )
        g = api("GET", "/api/documents/%d" % f["id"])
        self.assertAlmostEqual(g["reste"], f["totaux"]["total_ttc"] - 100, places=2)

    def test_avoir(self):
        dv = self.nouveau_devis()
        f = api("POST", "/api/factures", {"devis_id": dv["id"]})
        if not f["lignes"]:
            f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": lignes_devis(), "_modifie_le": f["modifie_le"]})
        f = api("POST", "/api/documents/%d/emettre" % f["id"], {})
        a = api("POST", "/api/documents/%d/avoir" % f["id"], {})
        self.assertEqual(a["type"], "avoir")

    def test_autre_onglet_n_ecrase_pas(self):
        d = self.nouveau_devis()
        ancien = d["modifie_le"]
        import time

        time.sleep(1.1)
        api("PUT", "/api/documents/%d" % d["id"], {"objet": "onglet A", "_modifie_le": ancien})
        with self.assertRaises(ErreurApi):
            api("PUT", "/api/documents/%d" % d["id"], {"objet": "onglet B", "_modifie_le": ancien})
        self.assertEqual(api("GET", "/api/documents/%d" % d["id"])["objet"], "onglet A")


class Catalogue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        outils.demarrer()

    def test_textes(self):
        t = api("POST", "/api/textes", {"titre": "Garantie", "texte": "Garantie **2 ans**"})
        self.assertTrue(any(x["id"] == t["id"] for x in api("GET", "/api/textes?q=garantie")))
        api("DELETE", "/api/textes/%d" % t["id"])
        self.assertFalse(any(x["id"] == t["id"] for x in api("GET", "/api/textes")))

    def test_texte_sans_titre_refuse(self):
        with self.assertRaises(ErreurApi):
            api("POST", "/api/textes", {"titre": " ", "texte": "x"})


class ExtensionPrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        outils.demarrer()

    def test_ajout_d_un_article_depuis_sonepar(self):
        """case « Ajouter au catalogue » de la fiche Sonepar : article créé (fournisseur, EAN, prix), fournisseur coché
        pour la page de revue ; une 2e fois : déjà au catalogue, rien de changé"""
        corps = {"cmd": "add_article", "ref": "ESSAI-EXT-1", "designation": "Interrupteur essai", "ean": "3245060000000"}
        r = api("POST", "/api/extension", dict(corps, source="rexel", prix=12.5, url="https://exemple.invalid/p"))
        self.assertTrue(r.get("ok"), r)
        a = [x for x in api("GET", "/api/articles?q=ESSAI-EXT-1")["articles"] if x["ref"] == "ESSAI-EXT-1"][0]
        self.assertEqual((a["fournisseur"], a["ean"], a["prix_tarif"]), ("Rexel", "3245060000000", 12.5))
        self.assertGreater(a["prix_vente"], 12.5)
        ch = api("POST", "/api/extension", {"cmd": "get_choices"})["choices"]["ESSAI-EXT-1"]
        self.assertEqual((ch["source"], ch["ean"]), ("rexel", "3245060000000"))
        r = api("POST", "/api/extension", dict(corps, source="sonepar", designation="autre"))
        self.assertTrue(r.get("exists"))
        self.assertEqual(r["designation"], "Interrupteur essai")
        self.assertIn("error", api("POST", "/api/extension", dict(corps, ref="ESSAI-EXT-2", source="inconnu")))


class Export(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        outils.demarrer()
        outils.entreprise_de_test()

    def test_classeur_excel(self):
        chemin = os.path.join(tempfile.mkdtemp(), "export.xlsx")
        r = api("POST", "/api/export/donnees", {"chemin": chemin})
        self.assertTrue(os.path.getsize(r["chemin"]) > 1000)
        from openpyxl import load_workbook

        wb = load_workbook(r["chemin"], read_only=True)
        for f in ("Entreprise", "Clients", "Articles", "Ouvrages", "Devis et factures", "Lignes des documents", "Règlements"):
            self.assertIn(f, wb.sheetnames)


if __name__ == "__main__":
    unittest.main()


@unittest.skipUnless(
    os.path.isfile(os.path.join(outils.RACINE, "grammalecte", "grammalecte-server.py")),
    "Grammalecte non installé : test du correcteur sauté",
)
class Correcteur(unittest.TestCase):
    def test_fautes_trouvees(self):
        outils.demarrer()
        r = api("POST", "/api/grammalecte/verifier", {"textes": ["Pose de prise.\nLes prise sont posé avec des cable", ""]})[
            "resultats"
        ]
        types = {f["type"] for f in r[0]}
        self.assertEqual(types, {"orthographe", "grammaire"})
        cable = [f for f in r[0] if f["type"] == "orthographe"][0]
        self.assertEqual("Pose de prise.\nLes prise sont posé avec des cable"[cable["debut"] : cable["fin"]], "cable")
        self.assertIn("câble", cable["suggestions"])
        self.assertEqual(r[1], [])
        # les champs {{...}} ne sont pas signalés
        r = api("POST", "/api/grammalecte/verifier", {"textes": ["Début le {{debut_travaux}} : {{echeancier}}"]})["resultats"]
        self.assertEqual(r[0], [])


class Plans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        outils.demarrer()

    def test_plan_rattache_et_materiel(self):
        cl = outils.client_de_test(nom="Martin")
        d = api("POST", "/api/documents", {"client_id": cl["id"]})
        donnees = {
            "murs": [{"id": "m1", "a": {"x": 0, "y": 0}, "b": {"x": 400, "y": 0}}],
            "ouvertures": [],
            "liaisons": [],
            "circuits": [{"id": "c1", "nom": "Prises", "calibre": 20}],
            "objets": [
                {"id": "o1", "genre": "symbole", "type": "prise", "x": 10, "y": 20, "circuit": "c1"},
                {"id": "o2", "genre": "symbole", "type": "prise", "x": 50, "y": 20, "circuit": "c1"},
                {"id": "o3", "genre": "symbole", "type": "dcl", "x": 200, "y": 150},
            ],
        }
        p = api("POST", "/api/plans", {"nom": "Essai", "document_id": d["id"], "donnees": donnees})
        self.assertEqual(p["client_id"], cl["id"])  # client repris du devis
        self.assertEqual(len(api("GET", "/api/plans?document_id=%d" % d["id"])), 1)
        m = api("GET", "/api/plans/%d/materiel" % p["id"])
        self.assertEqual(m["total"], {"prise": 2, "dcl": 1})
        self.assertEqual(m["circuits"][0]["appareils"], 2)
        r = api("PUT", "/api/plans/%d" % p["id"], {"nom": "Essai 2", "_modifie_le": p["modifie_le"]})
        with self.assertRaises(ErreurApi):  # autre onglet resté sur l'ancienne version
            import time

            time.sleep(1.1)
            api("PUT", "/api/plans/%d" % p["id"], {"nom": "Essai 3", "_modifie_le": r["modifie_le"]})
            api("PUT", "/api/plans/%d" % p["id"], {"nom": "Essai 4", "_modifie_le": r["modifie_le"]})
        api("DELETE", "/api/plans/%d" % p["id"])
        self.assertEqual(api("GET", "/api/plans?document_id=%d" % d["id"]), [])
