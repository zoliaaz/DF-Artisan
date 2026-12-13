"""Module Interventions (suivi de maintenance) par l'API : problème, contacts du client et passages, retours,
réouverture, facturation (facture, garantie, offert), liste filtrée, suppression."""

import unittest

import navigateur
import outils
from outils import api, ErreurApi


def _client(nom="Dupont"):
    return api("POST", "/api/clients", {"type": "particulier", "nom": nom, "prenom": "Alice"})


class Interventions(unittest.TestCase):
    def test_chronologie_et_retours(self):
        cl = _client("Martin")
        p = api(
            "POST",
            "/api/interventions",
            {"client_id": cl["id"], "installation": "Portail", "titre": "Ne se ferme pas", "adresse": "3 rue des Lilas"},
        )
        self.assertEqual((p["statut"], p["nb_contacts"], p["nb_passages"], p["retours"]), ("ouvert", 0, 0, 0))
        self.assertIn("Martin", p["client_nom"])
        # un appel du client, sans aucun document, puis un passage
        p = api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "contact", "canal": "appel", "date": "2026-03-03", "description": "Reste ouvert"})
        p = api(
            "POST",
            "/api/interventions/%d/evenements" % p["id"],
            {"genre": "passage", "date": "2026-03-05", "cause": "Cellule", "action": "Réglée", "materiel": "Cellule x1", "duree_h": 1.5, "trajet_h": 0.5, "facturation": "facture"},
        )
        self.assertEqual((p["nb_contacts"], p["nb_passages"], p["retours"]), (1, 1, 0))
        self.assertEqual((p["duree_h"], p["trajet_h"]), (1.5, 0.5))
        # le client rappelle pour le même problème : un retour
        p = api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "contact", "canal": "SMS", "date": "2026-03-20"})
        self.assertEqual(p["retours"], 1)
        p = api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "passage", "date": "2026-03-22", "facturation": "garantie"})
        self.assertEqual((p["nb_passages"], p["sans_facture"], p["dernier"]), (2, 1, "2026-03-22"))
        self.assertEqual([e["date"] for e in p["evenements"]], ["2026-03-03", "2026-03-05", "2026-03-20", "2026-03-22"])

    def test_resolu_puis_nouveau_contact_rouvre(self):
        p = api("POST", "/api/interventions", {"titre": "Platine muette", "installation": "Interphone"})
        p = api("PUT", "/api/interventions/%d" % p["id"], {"statut": "resolu"})
        self.assertEqual(p["statut"], "resolu")
        # un passage ne rouvre pas, un contact du client oui
        p = api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "passage"})
        self.assertEqual(p["statut"], "resolu")
        p = api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "contact"})
        self.assertEqual(p["statut"], "ouvert")

    def test_facture_liee_modifier_supprimer(self):
        cl = _client("Durand")
        doc = api("POST", "/api/documents", {"client_id": cl["id"], "objet": "Dépannage"})
        p = api("POST", "/api/interventions", {"client_id": cl["id"], "titre": "Gâche"})
        p = api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "passage", "document_id": doc["id"], "facturation": "n'importe quoi", "duree_h": "x"})
        e = p["evenements"][0]
        self.assertEqual((e["facturation"], e["duree_h"], e["document_numero"]), ("", 0, doc["numero"]))
        p = api("PUT", "/api/interventions/evenements/%d" % e["id"], {"action": "Gâche changée", "facturation": "offert"})
        self.assertEqual((p["evenements"][0]["action"], p["sans_facture"]), ("Gâche changée", 1))
        p = api("DELETE", "/api/interventions/evenements/%d" % e["id"])
        self.assertEqual(p["evenements"], [])
        api("DELETE", "/api/interventions/%d" % p["id"])
        with self.assertRaises(ErreurApi):
            api("GET", "/api/interventions/%d" % p["id"])

    def test_contact_de_la_fiche_client(self):
        lilas = {"nom": "Résidence Les Lilas", "fonction": "Syndic", "adresse": "3 rue des Lilas", "cp": "17000", "ville": "La Rochelle", "telephone": "0546000000"}
        pins = {"nom": "Résidence Les Pins", "adresse": "8 allée des Pins", "cp": "17000", "ville": "La Rochelle"}
        cl = api("POST", "/api/clients", {"type": "professionnel", "nom": "Agence Test", "contacts": [lilas, pins]})
        p = api("POST", "/api/interventions", {"client_id": cl["id"], "contact_nom": "Résidence Les Lilas", "installation": "Interphone", "titre": "Platine"})
        self.assertEqual((p["contact_nom"], p["contact_fonction"], p["contact_tel"]), ("Résidence Les Lilas", "Syndic", "0546000000"))
        # enregistrer la fiche client recrée ses contacts (autres numéros) : le lien tient par le nom, avec le téléphone à jour
        api("PUT", "/api/clients/%d" % cl["id"], {"type": "professionnel", "nom": "Agence Test", "contacts": [dict(lilas, telephone="0546111111"), pins]})
        p = api("GET", "/api/interventions/%d" % p["id"])
        self.assertEqual((p["contact_nom"], p["contact_tel"]), ("Résidence Les Lilas", "0546111111"))
        # même client : le contact est gardé ; autre client : il est retiré
        self.assertEqual(api("PUT", "/api/interventions/%d" % p["id"], {"client_id": cl["id"]})["contact_nom"], "Résidence Les Lilas")
        self.assertEqual(api("PUT", "/api/interventions/%d" % p["id"], {"client_id": _client("Autre agence")["id"]})["contact_nom"], "")

    def test_liste_des_contacts_des_fiches_client(self):
        cl = api("POST", "/api/clients", {"type": "professionnel", "nom": "Agence Contacts", "contacts": [{"nom": "Résidence Liste", "fonction": "Gardien", "ville": "Niort"}, {"fonction": "sans nom"}]})
        l = [k for k in api("GET", "/api/interventions/contacts") if k["client_id"] == cl["id"]]
        self.assertEqual([(k["nom"], k["fonction"], k["ville"]) for k in l], [("Résidence Liste", "Gardien", "Niort")])
        self.assertIn("Agence Contacts", l[0]["client_nom"])

    def test_liste_filtree(self):
        a, b = _client("Filtre A"), _client("Filtre B")
        pa = api("POST", "/api/interventions", {"client_id": a["id"], "titre": "A1"})
        pb = api("POST", "/api/interventions", {"client_id": b["id"], "titre": "B1", "statut": "surveille"})
        ids = lambda q: [x["id"] for x in api("GET", "/api/interventions" + q)]
        self.assertEqual(ids("?client_id=%d" % a["id"]), [pa["id"]])
        self.assertEqual(ids("?client_id=%d&statut=surveille" % b["id"]), [pb["id"]])
        self.assertEqual(ids("?client_id=%d&statut=resolu" % b["id"]), [])


class InterventionsEcran(navigateur.TestNavigateur):
    def test_liste_fiche_et_nouveau_passage(self):
        cl = _client("Ecran")
        p = api("POST", "/api/interventions", {"client_id": cl["id"], "installation": "Interphone", "titre": "Platine écran"})
        api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "contact", "canal": "Appel", "description": "Plus de son"})
        self.aller("interventions", None, 800)
        ligne = self.page.locator("table.resultats tr.cliquable", has_text="Platine écran")
        self.assertEqual(ligne.count(), 1)
        self.assertIn("1 demande", ligne.inner_text())
        ligne.click()
        self.page.wait_for_timeout(800)
        self.assertEqual(self.page.locator("table.resultats tbody tr").count(), 1)
        # + Passage : cause, action, durée, facturation
        self.page.locator("button", has_text="+ Passage").click()
        modale = self.page.locator(".modale-boite")
        modale.locator("textarea").nth(0).fill("Le client dit qu'on n'entend plus rien")  # (indication client)
        modale.locator("textarea").nth(1).fill("Le haut-parleur grésille")  # (le constaté : « Observations »)
        modale.locator("textarea").nth(2).fill("Haut-parleur HS")  # (la cause : après « Indication client » et « Constaté sur place »)
        champs = modale.locator("input.heures")  # durée sur place, trajet : « 1h30 » comme dans les devis
        champs.first.fill("1h30")
        champs.nth(1).fill("0:30")
        self.valider_modale()
        navigateur.attendre(lambda: len(api("GET", "/api/interventions/%d" % p["id"])["evenements"]) == 2)
        q = api("GET", "/api/interventions/%d" % p["id"])
        self.assertEqual((q["nb_passages"], q["nb_contacts"], q["duree_h"], q["trajet_h"]), (1, 1, 1.5, 0.5))
        self.assertEqual(q["evenements"][1]["cause"], "Haut-parleur HS")
        self.assertEqual(q["evenements"][1]["indication_client"], "Le client dit qu'on n'entend plus rien")
        navigateur.attendre(lambda: self.page.locator("table.resultats tbody tr").count() == 2)  # (l'écran est redessiné)
        self.assertEqual(self.page.locator("table.resultats tbody td b", has_text="Indication client :").count(), 1)
        # « Observations : » en gras devant le constaté du passage (pas devant la demande du client)
        self.assertEqual(self.page.locator("table.resultats tbody td b", has_text="Observations :").count(), 1)
        # affiché « 1h30 » dans la chronologie, comme dans les devis
        self.assertIn("1h30", self.page.locator("table.resultats tbody tr").nth(1).inner_text())
        # « Cause : » en gras dans la chronologie
        self.assertEqual(self.page.locator("table.resultats tbody td b", has_text="Cause :").count(), 1)

    def test_nouveau_probleme_avec_contact_du_client(self):
        lilas = {"nom": "Résidence Écran", "fonction": "Syndic", "adresse": "3 rue des Lilas", "cp": "17000", "ville": "La Rochelle"}
        cl = api("POST", "/api/clients", {"type": "professionnel", "nom": "Agence Écran", "contacts": [lilas]})
        self.aller("interventions", None, 800)
        self.page.evaluate("id => nouveauProbleme(null, id)", cl["id"])
        modale = self.page.locator(".modale-boite")
        modale.locator("select").first.wait_for()
        modale.locator("select").first.select_option(label="Résidence Écran — Syndic (La Rochelle)")
        navigateur.attendre(lambda: "3 rue des Lilas" in modale.locator("textarea").input_value())
        modale.locator("input[list=int-installations]").fill("Interphone")
        modale.locator("input[type=text]").last.fill("Platine muette")
        self.valider_modale()
        navigateur.attendre(lambda: any(x["contact_nom"] == "Résidence Écran" for x in api("GET", "/api/interventions?client_id=%d" % cl["id"])))
        p = api("GET", "/api/interventions?client_id=%d" % cl["id"])[0]
        self.assertEqual((p["adresse"], p["installation"], p["titre"]), ("3 rue des Lilas, 17000 La Rochelle", "Interphone", "Platine muette"))
        # la fiche affiche le contact, la liste aussi
        navigateur.attendre(lambda: self.page.locator("select", has_text="Résidence Écran").count() == 1)

    def test_changer_client_liste_visible(self):
        _client("Cherché Visible")
        p = api("POST", "/api/interventions", {"titre": "Sans client"})
        self.aller("interventions", {"id": p["id"]}, 800)
        self.page.locator("button", has_text="Changer…").click()
        modale = self.page.locator(".modale-boite")
        modale.locator("input[type=text]").fill("Cherché")
        item = modale.locator(".liste-sous-champ .item").first
        item.wait_for()
        corps, it = modale.locator(".modale-corps").bounding_box(), item.bounding_box()
        # la liste déroulante n'est pas coupée par le bas de la fenêtre
        self.assertLessEqual(it["y"] + it["height"], corps["y"] + corps["height"] + 1)

    def test_choisir_directement_le_contact(self):
        lilas = {"nom": "Résidence Directe", "fonction": "Syndic", "adresse": "5 quai Vauban", "cp": "17000", "ville": "La Rochelle"}
        cl = api("POST", "/api/clients", {"type": "professionnel", "nom": "Agence Directe", "contacts": [lilas]})
        self.aller("interventions", None, 800)
        self.page.evaluate("() => nouveauProbleme()")
        modale = self.page.locator(".modale-boite")
        champ = modale.locator("input[type=text]").first
        champ.fill("Résidence Directe")  # on tape le contact, pas le client
        modale.locator(".liste-sous-champ .item", has_text="Agence Directe — Résidence Directe").click()
        navigateur.attendre(lambda: "5 quai Vauban" in modale.locator("textarea").input_value())
        self.assertIn("Agence Directe", champ.input_value())  # le client est choisi
        self.assertEqual(modale.locator("select").first.locator("option:checked").inner_text(), "Résidence Directe — Syndic (La Rochelle)")
        modale.locator("input[type=text]").last.fill("Portail bloqué")
        self.valider_modale()
        navigateur.attendre(lambda: any(x["contact_nom"] == "Résidence Directe" for x in api("GET", "/api/interventions?client_id=%d" % cl["id"])))

    def test_interventions_dans_la_fiche_client(self):
        api("PUT", "/api/parametres", {"general": {"module_interventions": True}})
        cl = api("POST", "/api/clients", {"type": "professionnel", "nom": "Agence Fiche", "contacts": [{"nom": "Résidence Fiche"}]})
        p = api("POST", "/api/interventions", {"client_id": cl["id"], "contact_nom": "Résidence Fiche", "installation": "Interphone", "titre": "Platine HS"})
        api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "passage", "date": "2026-05-02"})
        self.page.reload()
        self.page.wait_for_function("() => typeof aller === 'function' && !!PARAMS && typeof PARAMS === 'object'")
        self.aller("clients", cl["id"], 1000)
        self.page.locator(".sous-onglets button", has_text="Interventions (1)").click()
        ligne = self.page.locator("table.resultats tr.cliquable", has_text="Platine HS")
        self.assertEqual(ligne.count(), 1)
        self.assertIn("Résidence Fiche", ligne.inner_text())  # le contact dans la colonne « N° »
        self.assertIn("1 passage", ligne.inner_text())
        ligne.click()
        navigateur.attendre(lambda: self.page.locator("h3", has_text="Chronologie").count() == 1)

    def test_facture_choisie_passe_en_facture(self):
        cl = _client("Auto facture")
        devis = api("POST", "/api/documents", {"client_id": cl["id"], "objet": "Dépannage"})
        fact = api("POST", "/api/factures", {"devis_id": devis["id"]})
        p = api("POST", "/api/interventions", {"client_id": cl["id"], "titre": "Facturation auto"})
        self.aller("interventions", {"id": p["id"]}, 800)
        self.page.locator("button", has_text="+ Passage").click()
        modale = self.page.locator(".modale-boite")
        sel_fact, sel_doc = modale.locator("select").nth(2), modale.locator("select").nth(3)  # (type, moyen, facturation, document)
        self.assertEqual(sel_fact.input_value(), "")  # « À voir »
        # un devis ne change rien
        sel_doc.select_option(value=str(devis["id"]))
        self.assertEqual(sel_fact.input_value(), "")
        # une facture : « Facturé » ; la retirer remet « À voir »
        sel_doc.select_option(value=str(fact["id"]))
        self.assertEqual(sel_fact.input_value(), "facture")
        sel_doc.select_option(value="")
        self.assertEqual(sel_fact.input_value(), "")
        sel_doc.select_option(value=str(fact["id"]))
        self.valider_modale()
        navigateur.attendre(lambda: len(api("GET", "/api/interventions/%d" % p["id"])["evenements"]) == 1)
        e = api("GET", "/api/interventions/%d" % p["id"])["evenements"][0]
        self.assertEqual((e["facturation"], e["document_id"]), ("facture", fact["id"]))

    def test_temps_comme_dans_les_devis(self):
        p = api("POST", "/api/interventions", {"titre": "Format du temps"})
        self.aller("interventions", {"id": p["id"]}, 800)
        self.page.locator("button", has_text="+ Passage").click()
        modale = self.page.locator(".modale-boite")
        duree = modale.locator("input.heures").first
        # « 1,9 » n'est pas une durée (comme dans les devis : après la virgule, ce sont des minutes) : refusé
        duree.fill("1,9")
        self.assertIn("invalide", duree.get_attribute("class"))
        self.valider_modale()
        self.page.wait_for_timeout(500)
        self.assertEqual(api("GET", "/api/interventions/%d" % p["id"])["evenements"], [])
        # « 1,30 » = 1 h 30
        duree.fill("1,30")
        modale.locator("input.heures").nth(1).fill("45min")
        self.valider_modale()
        navigateur.attendre(lambda: len(api("GET", "/api/interventions/%d" % p["id"])["evenements"]) == 1)
        e = api("GET", "/api/interventions/%d" % p["id"])["evenements"][0]
        self.assertEqual((e["duree_h"], e["trajet_h"]), (1.5, 0.75))

    def test_trajet_du_premier_passage_repris(self):
        p = api("POST", "/api/interventions", {"titre": "Même lieu"})
        api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "passage", "date": "2026-06-01", "trajet_h": 0.5})
        self.aller("interventions", {"id": p["id"]}, 800)
        self.page.locator("button", has_text="+ Passage").click()
        modale = self.page.locator(".modale-boite")
        trajet = modale.locator("input.heures").nth(1)
        self.assertEqual(trajet.input_value(), "0h30")  # repris du premier passage
        self.assertEqual(modale.locator("input.heures").first.input_value(), "")  # (pas la durée)
        # modifiable à la main
        trajet.fill("1h")
        self.valider_modale()
        navigateur.attendre(lambda: len(api("GET", "/api/interventions/%d" % p["id"])["evenements"]) == 2)
        self.assertEqual([e["trajet_h"] for e in api("GET", "/api/interventions/%d" % p["id"])["evenements"]], [0.5, 1.0])
        # modifier un passage existant ne remet rien à la place de sa valeur
        self.page.locator("button[title=Modifier]").last.click()
        self.assertEqual(self.page.locator(".modale-boite input.heures").nth(1).input_value(), "1h")
        self.page.locator(".modale-boite button", has_text="Annuler").click()
        # premier passage sans trajet : rien n'est proposé
        q = api("POST", "/api/interventions", {"titre": "Sans trajet"})
        api("POST", "/api/interventions/%d/evenements" % q["id"], {"genre": "passage"})
        self.aller("interventions", {"id": q["id"]}, 800)
        self.page.locator("button", has_text="+ Passage").click()
        self.assertEqual(self.page.locator(".modale-boite input.heures").nth(1).input_value(), "")

    def test_etat_dans_la_barre_du_haut(self):
        p = api("POST", "/api/interventions", {"titre": "Etat en haut"})
        self.aller("interventions", {"id": p["id"]}, 800)
        etat = self.page.locator(".entete-fiche select")  # avec les boutons du haut, plus dans les champs
        self.assertEqual(etat.count(), 1)
        self.assertEqual(self.page.locator(".entete-fiche button", has_text="+ Passage").count(), 1)
        etat.select_option(value="resolu")
        navigateur.attendre(lambda: api("GET", "/api/interventions/%d" % p["id"])["statut"] == "resolu")
        self.assertEqual(self.page.locator(".fiche .pile select").count(), 0)

    def test_rapport_et_menu_du_module(self):
        p = api("POST", "/api/interventions", {"titre": "Rapport essai", "installation": "Portail"})
        api("POST", "/api/interventions/%d/evenements" % p["id"], {"genre": "passage", "description": "Premier constat\nSecond constat", "indication_client": "Grince\nle matin", "cause": "Cause A\nCause B", "action": "Réglage fin de course", "materiel": "Aimant\nCellule", "date": "2026-04-01", "duree_h": 2, "trajet_h": 0.75})
        api("PUT", "/api/parametres", {"general": {"module_interventions": True, "electricien_dans_menu": True}})
        self.page.reload()
        self.page.wait_for_function("() => typeof aller === 'function' && !!PARAMS && typeof PARAMS === 'object'")
        self.page.wait_for_timeout(800)
        self.assertEqual(self.page.locator("#nav-electricien button[data-section=interventions]").count(), 1)
        self.aller("interventions", {"id": p["id"]}, 800)
        def rapport(avec):
            self.page.locator("button", has_text="Rapport PDF").click()
            case = self.page.locator(".modale-boite input[type=checkbox]")
            case.set_checked(avec)
            with self.page.expect_popup() as popup:
                self.page.locator(".modale-boite button", has_text="Imprimer").click()
            r = popup.value
            r.wait_for_load_state()
            return r

        r = rapport(True)
        texte = r.inner_text("body")
        self.assertIn("Rapport essai", texte)
        self.assertIn("Réglage fin de course", texte)
        self.assertEqual(r.locator("td b", has_text="Fait :").count(), 1)
        self.assertEqual(r.locator("td b", has_text="Indication client :").count(), 1)
        self.assertEqual(r.locator("td b", has_text="Observations :").count(), 1)  # le constaté du passage
        self.assertIn("01/04/2026", texte)
        # les retours à la ligne saisis dans les champs sont gardés dans le rapport
        for lignes in ("Indication client : Grince\nle matin", "Observations : Premier constat\nSecond constat", "Cause : Cause A\nCause B", "Aimant\nCellule"):
            self.assertIn(lignes, texte)
        # avec les durées : colonnes Durée et Trajet, et le total dans le résumé
        self.assertEqual(r.locator("th", has_text="Durée").count() + r.locator("th", has_text="Trajet").count(), 2)
        self.assertIn("2h sur place · 0h45 de trajet", texte)
        # sans les durées (et le choix est retenu à la fenêtre suivante)
        r = rapport(False)
        texte = r.inner_text("body")
        self.assertIn("Réglage fin de course", texte)
        self.assertEqual(r.locator("th", has_text="Durée").count() + r.locator("th", has_text="Trajet").count(), 0)
        self.assertNotIn("sur place", texte)
        self.assertNotIn("0h45", texte)
        self.page.locator("button", has_text="Rapport PDF").click()
        self.assertFalse(self.page.locator(".modale-boite input[type=checkbox]").is_checked())


if __name__ == "__main__":
    unittest.main()
