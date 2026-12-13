"""Suivi entrées-sorties, synthèse annuelle : la ligne « Moyenne à atteindre » se remplit colonne par colonne (bénéfice
HT, CA HT, marge brute…) ; la moyenne de la colonne passe en vert quand elle l'atteint, en rouge sinon."""

import tempfile
import unittest

import navigateur
import outils
from navigateur import attendre


class SyntheseObjectifs(navigateur.TestNavigateur):
    def test_moyenne_a_atteindre_par_colonne(self):
        outils.api("POST", "/api/suivi/creer", {})
        outils.api("POST", "/api/suivi/config", {"dossier_maitre": tempfile.mkdtemp(prefix="dfartisan-suivi-")})
        self.aller("suivi", {"onglet": "synthese"}, 1500)
        self.page.wait_for_function("() => typeof SV === 'object' && !!SV.grilleSyn")
        cols = [c[1] for c in outils.api("GET", "/api/suivi/synthese")["colonnes"]]
        # marge brute : ligne « Moyenne à atteindre » (2e ligne), colonne de la marge
        self.page.evaluate("c => SV.grilleSyn.choisir(1, c)", cols.index("marge_brute"))
        self.page.keyboard.type("9000")
        self.page.keyboard.press("Enter")
        attendre(lambda: outils.api("GET", "/api/suivi/synthese")["objectifs"].get("marge_brute") == 9000)
        # bénéfice HT : le réglage des paramètres suit
        self.page.wait_for_timeout(400)  # (la synthèse se redessine)
        self.page.evaluate("c => { SV.grilleSyn.el.focus(); SV.grilleSyn.choisir(1, c); }", cols.index("benefice_ht"))
        self.page.keyboard.type("2500")
        self.page.keyboard.press("Enter")
        attendre(lambda: outils.api("GET", "/api/suivi/synthese")["objectifs"].get("benefice_ht") == 2500)
        self.assertIn("2500", outils.api("GET", "/api/suivi/parametres")["champs"][3][2])
        # vider une case : plus de moyenne à atteindre pour la colonne
        outils.api("POST", "/api/suivi/synthese/objectif", {"cle": "marge_brute", "valeur": ""})
        outils.api("POST", "/api/suivi/synthese/objectif", {"cle": "benefice_ht", "valeur": ""})
        self.assertEqual(outils.api("GET", "/api/suivi/synthese")["objectifs"], {})
        # en-tête renommé : pour cet exercice et les suivants, pas pour ceux d'avant
        ex = outils.api("GET", "/api/suivi/synthese")["exercice"]
        outils.api("POST", "/api/suivi/synthese/titre", {"exercice": ex, "cle": "ca_ht", "titre": "Chiffre d'affaires"})
        titre = lambda e: {k: t for _, k, t in outils.api("GET", "/api/suivi/synthese?exercice=" + e)["colonnes"]}["ca_ht"]
        self.assertEqual(titre(ex), "Chiffre d'affaires")
        self.assertEqual(titre("2099-2100"), "Chiffre d'affaires")
        self.assertEqual(titre("1999-2000"), "CA HT")
        outils.api("POST", "/api/suivi/synthese/titre", {"exercice": ex, "cle": "ca_ht", "titre": ""})
        self.assertEqual(titre(ex), "CA HT")
        # clic droit sur l'en-tête : « Renommer la colonne… »
        self.aller("suivi", {"onglet": "synthese"}, 1200)
        self.page.locator(".tableur thead th", has_text="CA HT").first.click(button="right")
        self.assertEqual(self.page.locator(".menu-contextuel .item", has_text="Renommer la colonne").count(), 1)
        self.page.keyboard.press("Escape")
        # commentaire d'une case : triangle rouge, texte au survol
        cle = "s:%s:objectif:ca_ht" % ex
        outils.api("POST", "/api/suivi/commentaires", {"cle": cle, "texte": "Objectif fixé avec le comptable"})
        self.aller("suivi", {"onglet": "synthese"}, 1200)
        td = self.page.locator(".tableur td.g-commentaire")
        self.assertEqual(td.count(), 1)
        self.assertIn("Objectif fixé", td.get_attribute("data-note"))
        outils.api("POST", "/api/suivi/commentaires", {"cle": cle, "texte": ""})
        self.assertEqual(outils.api("GET", "/api/suivi/commentaires")["commentaires"], {})


if __name__ == "__main__":
    unittest.main()
