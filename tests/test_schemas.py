"""Module Schémas interphone / portail, dans le navigateur : appareils depuis les modèles, liaison entre deux
appareils, fils de même repère, alertes (conducteurs, longueur max, câble imposé, chute de tension), fil tiré de
borne à borne en multifilaire, nomenclature, annuler (Ctrl+Z) et modèle enregistré dans les paramètres.
"""

import unittest

import navigateur
import outils
from navigateur import attendre


def _schema(donnees=None, nom="Schéma essai"):
    return outils.api("POST", "/api/plans", {"genre": "schema", "nom": nom, "donnees": donnees or {}})


class Schemas(navigateur.TestNavigateur):
    def _donnees(self, sid):
        return outils.api("GET", "/api/plans/%d" % sid)["donnees"]

    def _ajouter_modele(self, nom):
        self.page.locator(".si-outils .btn.principal").click()
        self.page.locator(".menu-contextuel .item", has_text=nom).first.click()
        self.page.wait_for_timeout(150)

    def test_genre_schema_et_liste(self):
        s = _schema()
        self.assertEqual(outils.api("GET", "/api/plans/%d" % s["id"])["genre"], "schema")
        self.assertIn(s["id"], [p["id"] for p in outils.api("GET", "/api/plans?genre=schema")])
        self.aller("schemas", None, 800)
        self.assertGreater(self.page.locator("table.resultats tr.cliquable").count(), 0)

    def test_liaison_fils_et_alertes(self):
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self._ajouter_modele("Platine de rue 2 fils (bus)")
        self._ajouter_modele("Poste intérieur 2 fils (bus)")
        self.assertEqual(self.page.locator(".si-app").count(), 2)
        # relier : 🔗 puis les deux appareils
        self.page.locator(".si-outils button", has_text="Relier").click()
        apps = self.page.locator(".si-app")
        apps.nth(0).click()
        apps.nth(1).click()
        self.assertEqual(self.page.locator(".si-liaison").count(), 1)
        # fils de même repère : L1–L1, L2–L2
        self.page.locator(".si-panneau button", has_text="Même repère").click()
        self.assertEqual(self.page.locator(".si-fils tbody tr").count(), 2)
        # câble 1 paire, 2 fils : pas d'alerte ; longueur max de la platine dépassée : alerte
        cable = self.page.locator(".si-panneau .si-ligne", has_text="Câble").locator("select")
        cable.select_option(label="SYT1 1 paire 6/10")
        self.page.locator(".si-panneau .si-ligne", has_text="Longueur").locator("input").fill("120")
        self.assertIn("Aucune alerte", self.page.locator(".si-panneau").inner_text())
        self.page.locator(".si-app").nth(0).click()
        self.page.locator(".si-panneau button", has_text="+ Longueur max").click()
        self.page.locator(".si-panneau .si-table").last.locator("input").fill("100")
        self.page.locator(".si-zone").click(position={"x": 8, "y": 8})
        self.assertIn("plus que les 100 m", self.page.locator(".si-panneau").inner_text())
        # un 3e fil sur un câble à 2 conducteurs
        self.page.locator(".si-liaison").first.click()
        self.page.locator(".si-panneau button", has_text="+ Fil").click()
        fil = self.page.locator(".si-fils tbody tr").last.locator("select")
        fil.nth(0).select_option(index=3)
        self.assertIn("3 fils pour 2 conducteurs", self.page.locator(".si-panneau").inner_text())
        # chute de tension : 1 A, 12 V sur 120 m en 0,28 mm² → 19,3 V : alerte
        self.page.locator(".si-panneau .si-ligne", has_text="Courant").locator("input").fill("1")
        self.page.locator(".si-panneau .si-ligne", has_text="Tension").locator("input").fill("12")
        self.assertIn("Chute de tension", self.page.locator(".si-alertes").inner_text())
        d = attendre(
            lambda: (lambda x: x if x.get("liaisons") and x["liaisons"][0].get("tension") == "12" else None)(
                self._donnees(s["id"])
            )
        )
        l = d["liaisons"][0]
        self.assertEqual(l["cable"], "syt1")
        self.assertEqual(len(l["fils"]), 3)
        self.assertEqual(d["appareils"][0]["longueurs"][0]["m"], "100")
        # annuler (Ctrl+Z) : la tension disparaît, le courant reste ; rétablir (Ctrl+Y)
        self.page.locator(".si-zone").focus()
        self.page.keyboard.press("Control+z")
        champ = lambda t: self.page.locator(".si-panneau .si-ligne", has_text=t).locator("input").input_value()
        self.assertEqual((champ("Tension"), champ("Courant")), ("", "1"))
        self.page.keyboard.press("Control+y")
        self.assertEqual(champ("Tension"), "12")

    def test_multifilaire_tirer_un_fil(self):
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self._ajouter_modele("Alimentation 230 V / 12 V")
        self._ajouter_modele("Ventouse 12 V")
        self.page.locator(".si-outils button[data-vue=multifilaire]").click()
        self.page.wait_for_timeout(150)
        p1 = self.page.locator(".si-app").nth(0).locator("[data-borne]").nth(2).bounding_box()  # +12 V
        p2 = self.page.locator(".si-app").nth(1).locator("[data-borne]").nth(0).bounding_box()  # + ventouse
        m = self.page.mouse
        m.move(p1["x"] + p1["width"] / 2, p1["y"] + p1["height"] / 2)
        m.down()
        m.move(p2["x"] + 3, p2["y"] + 3, steps=6)
        m.move(p2["x"] + p2["width"] / 2, p2["y"] + p2["height"] / 2, steps=2)
        m.up()
        self.assertEqual(self.page.locator(".si-fils tbody tr").count(), 1, "un fil tiré de borne à borne")
        d = attendre(lambda: (lambda x: x if x.get("liaisons") else None)(self._donnees(s["id"])))
        A, B = d["appareils"]
        f = d["liaisons"][0]["fils"][0]
        self.assertEqual([b["rep"] for b in A["bornes"] if b["id"] == f["ba"]], ["+"])
        self.assertEqual([b["rep"] for b in B["bornes"] if b["id"] == f["bb"]], ["+"])
        self.assertEqual(d["vue"], "multifilaire")
        # nomenclature : la ventouse dans les appareils, le câble dans les câbles
        self.page.locator(".si-zone").click(position={"x": 8, "y": 8})
        t = self.page.locator(".si-panneau").inner_text()
        self.assertIn("Ventouse 12 V", t)
        self.assertIn("SYT1 2 paires", t)

    def test_cable_impose_et_modele(self):
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self._ajouter_modele("Lecteur Vigik")
        self._ajouter_modele("Antenne Vigik déportée")
        self.page.locator(".si-outils button", has_text="Relier").click()
        apps = self.page.locator(".si-app")
        apps.nth(0).click()
        apps.nth(1).click()
        self.page.locator(".si-panneau button", has_text="Même repère").click()
        self.assertIn("demandent du Coaxial", self.page.locator(".si-panneau").inner_text())
        self.page.locator(".si-panneau .si-ligne", has_text="Câble").locator("select").select_option(label="Coaxial 75 Ω")
        self.assertIn("Aucune alerte", self.page.locator(".si-panneau").inner_text())
        # modèle enregistré : dans les paramètres, proposé dans « + Appareil »
        apps.nth(0).click()
        self.page.locator(".si-panneau .si-ligne", has_text="Nom").locator("input").fill("Lecteur essai")
        self.page.locator(".si-panneau button", has_text="Enregistrer comme modèle").click()
        self.valider_modale()
        attendre(
            lambda: any(
                m["nom"] == "Lecteur essai"
                for m in (outils.api("GET", "/api/parametres").get("schemas") or {}).get("modeles", [])
            )
        )
        self.page.locator(".si-outils .btn.principal").click()
        self.assertEqual(self.page.locator(".menu-contextuel .item", has_text="Lecteur essai").count(), 1)
        self.page.keyboard.press("Escape")

    def test_grouper(self):
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        for n in ("Platine de rue 2 fils (bus)", "Lecteur Vigik", "Poste intérieur 2 fils (bus)"):
            self._ajouter_modele(n)
        apps = self.page.locator(".si-app")
        apps.nth(0).click()
        apps.nth(1).click(modifiers=["Shift"])
        self.assertIn("2 appareils choisis", self.page.locator(".si-panneau").inner_text().lower())
        self.page.locator(".si-panneau button", has_text="Grouper").click()
        self.assertEqual(self.page.locator(".si-ensemble").count(), 1)
        self.page.locator(".si-panneau .si-ligne", has_text="Nom").locator("input").fill("Platine PL1")
        # glisser le cadre : ses deux appareils bougent, pas le 3e
        avant = attendre(
            lambda: (lambda x: x if (x.get("groupes") or [{}])[0].get("nom") == "Platine PL1" else None)(self._donnees(s["id"]))
        )
        self.assertEqual(len(avant["groupes"][0]["membres"]), 2)
        b = self.page.locator(".si-ensemble .si-cadre-nom").bounding_box()
        m = self.page.mouse
        m.move(b["x"] + 5, b["y"] + 5)
        m.down()
        m.move(b["x"] + 44, b["y"] + 63, steps=5)
        m.up()
        apres = attendre(
            lambda: (lambda x: x if x["appareils"][0]["y"] != avant["appareils"][0]["y"] else None)(self._donnees(s["id"]))
        )
        for i in (0, 1):
            self.assertEqual(apres["appareils"][i]["x"] - avant["appareils"][i]["x"], 40)
            self.assertEqual(apres["appareils"][i]["y"] - avant["appareils"][i]["y"], 60)
        self.assertEqual(apres["appareils"][2]["x"], avant["appareils"][2]["x"])
        # nomenclature : l'ensemble et ses modules ; supprimer un module le retire du groupe
        self.page.locator(".si-zone").click(position={"x": 8, "y": 8})
        self.assertIn("Platine PL1", self.page.locator(".si-panneau").inner_text())
        apps.nth(1).click()
        self.page.locator(".si-zone").focus()
        self.page.keyboard.press("Delete")
        d = attendre(lambda: (lambda x: x if len(x["appareils"]) == 2 else None)(self._donnees(s["id"])))
        self.assertEqual(len(d["groupes"][0]["membres"]), 1)

    def test_clic_borne_puis_borne_et_reseau(self):
        """Fil posé par deux clics ; deux fils sur une même borne : un réseau, un point de jonction ; Relier deux
        appareils déjà reliés reprend le câble existant."""
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self._ajouter_modele("Alimentation 230 V / 12 V")
        self._ajouter_modele("Ventouse 12 V")
        self._ajouter_modele("Ventouse 12 V")
        self.page.locator(".si-outils button[data-vue=multifilaire]").click()
        self.page.wait_for_timeout(150)
        apps = self.page.locator(".si-app")
        borne = lambda a, k: apps.nth(a).locator("[data-borne]").nth(k)
        borne(0, 2).click()  # +12 V : attend la 2e borne
        self.assertEqual(self.page.locator(".si-pastille.attente").count(), 1)
        borne(1, 0).click()  # + de la 1re ventouse
        borne(0, 2).click()
        borne(2, 0).click()  # + de la 2e ventouse
        d = attendre(lambda: (lambda x: x if len(x.get("liaisons") or []) == 2 else None)(self._donnees(s["id"])))
        self.assertEqual(sum(len(l["fils"]) for l in d["liaisons"]), 2)
        self.page.wait_for_timeout(200)
        # (deux fils sur le +12 V : réunis par un point de jonction, ou repris de l'autre côté de la borne + de la
        #  1re ventouse, comme un bornier traversé)
        jonctions = self.page.locator(".si-jonction").count()
        traverse = apps.nth(1).locator(".si-pastille").count() == 3  # (+ des deux côtés, − d'un côté)
        self.assertTrue(jonctions == 1 or traverse, "réseau du +12 V : ni jonction ni borne traversée")
        # Relier l'alimentation et la 1re ventouse, déjà reliées : pas de 2e câble
        self.page.locator(".si-outils button", has_text="Relier").click()
        apps.nth(0).click()
        apps.nth(1).click()
        self.page.wait_for_timeout(300)
        self.assertEqual(len(self._donnees(s["id"])["liaisons"]), 2)

    def test_bouton_aide(self):
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self.page.locator(".si-outils .si-aide").click()
        self.assertIn("mode d'emploi", self.page.locator(".modale-haut h3").inner_text())
        texte = self.page.locator(".si-aide-texte").inner_text()
        self.assertNotIn("[object", texte)
        self.assertEqual(self.page.locator(".si-aide-texte h4").count(), 5)
        lien = self.page.locator(".modale-boite a", has_text="Documentation complète").get_attribute("href")
        self.assertTrue(lien.endswith("#schémas-interphone--portail-alpha"))
        with open(outils.RACINE + "/web/aide/documentation.md", encoding="utf-8") as f:
            self.assertIn("### Schémas interphone / portail (ALPHA)", f.read())

    def test_impression_formats(self):
        """Fenêtre d'impression : pages et formats ; A3 en 2 A4 = deux feuilles A4 portrait par vue ; grand format sur
        plusieurs A4 ; nomenclature sur une A4 portrait."""
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        for n in (
            "Platine de rue 2 fils (bus)",
            "Poste intérieur 2 fils (bus)",
            "Poste intérieur 2 fils (bus)",
            "Alimentation 230 V / 12 V",
        ):
            self._ajouter_modele(n)

        def imprimer(format, multi=True, cols=None):
            self.page.locator(".entete-fiche button", has_text="Imprimer").click()
            self.page.locator(".modale-boite select").first.select_option(format)
            if cols:
                self.page.locator(".modale-boite select").nth(1).select_option(str(cols))
            case = self.page.locator(".modale-boite label", has_text="Multifilaire").locator("input")
            if case.is_checked() != multi:
                case.click()
            with self.ctx.expect_page() as pi:
                self.page.locator(".modale-boite .btn.principal").click()
            w = pi.value
            w.wait_for_load_state()
            pages = w.locator("section.page").evaluate_all("l => l.map(p => [p.style.width, p.style.height])")
            w.close()
            return pages

        self.assertEqual(imprimer("a4l"), [["297mm", "210mm"]] * 2 + [["210mm", "297mm"]])
        self.assertEqual(imprimer("a3x2", multi=False), [["210mm", "297mm"]] * 3)  # 2 demi-A3 + nomenclature
        self.assertEqual(imprimer("multi", multi=False, cols=3), [["297mm", "210mm"]] * 3 + [["210mm", "297mm"]])
        self.assertEqual(self._donnees(s["id"]).get("impression", {}).get("format") or "multi", "multi")

    def test_couleurs_normees_et_bornes_fixes(self):
        """Couleur d'un fil = celle de son conducteur dans le câble (SYT1 : blanc, rouge…), qui suit le câble ;
        couleur personnalisée ; bornes à leur place réelle (côté haut)."""
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self._ajouter_modele("Alimentation 230 V / 12 V")
        self._ajouter_modele("Ventouse 12 V")
        self.page.locator(".si-outils button", has_text="Relier").click()
        apps = self.page.locator(".si-app")
        apps.nth(0).click()
        apps.nth(1).click()
        self.page.locator(".si-panneau .si-ligne", has_text="Câble").locator("select").select_option(label="SYT1 1 paire 6/10")
        self.page.locator(".si-panneau button", has_text="Même repère").click()  # + et −
        lignes = self.page.locator(".si-fils tbody tr")
        self.assertEqual(lignes.count(), 2)
        conds = [lignes.nth(i).locator("select").nth(2).locator("option:checked").inner_text() for i in range(2)]
        self.assertEqual(conds, ["P1a blanc", "P1b rouge"])
        # autre câble : mêmes conducteurs, couleurs du nouveau câble
        self.page.locator(".si-panneau .si-ligne", has_text="Câble").locator("select").select_option(label="PTT 298 1 paire 5/10")
        lignes = self.page.locator(".si-fils tbody tr")
        self.assertEqual(lignes.nth(0).locator("select").nth(2).locator("option:checked").inner_text(), "P1a gris")
        # couleur personnalisée : bleu rayé blanc
        lignes.nth(1).locator("select").nth(3).select_option("bleu/blanc")
        d = attendre(
            lambda: (lambda x: x if x.get("liaisons") and x["liaisons"][0]["fils"][1].get("couleur") == "bleu/blanc" else None)(
                self._donnees(s["id"])
            )
        )
        self.assertEqual([f["cond"] for f in d["liaisons"][0]["fils"]], [0, 1])
        # bornes fixes : la borne + de la ventouse en haut
        self.page.locator(".si-outils button[data-vue=multifilaire]").click()
        apps.nth(1).click()
        self.page.locator(".si-panneau label", has_text="place réelle").locator("input").check()
        self.page.locator(".si-bornes tbody tr").first.locator("select").first.select_option("h")
        self.page.wait_for_timeout(200)
        cy = self.page.locator(".si-app").nth(1).locator("[data-borne]").first.get_attribute("cy")
        self.assertEqual(cy, "0", "borne en haut de l'appareil")
        # repère et rôle écrits à la verticale
        vertical = self.page.locator(".si-app").nth(1).locator("text[transform^=rotate]")
        self.assertEqual(vertical.count(), 1)
        self.assertIn("+", vertical.text_content())
        self.assertIn("+12 V", vertical.text_content())
        d = attendre(lambda: (lambda x: x if x["appareils"][1].get("bornes_fixes") else None)(self._donnees(s["id"])))
        self.assertEqual(d["appareils"][1]["bornes"][0]["cote"], "h")

    def test_modeles_generiques_retires_et_rétablis(self):
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        self.page.locator(".si-outils .btn.principal").click()
        self.page.locator(".menu-contextuel .item", has_text="Modèles d'appareils").click()
        lignes = self.page.locator(".modale-boite tbody tr")
        k = lignes.evaluate_all("l => l.findIndex(r => r.querySelector('input').value === 'Ventouse 12 V')")
        ligne = lignes.nth(k)
        ligne.locator("button", has_text="✕").click()
        self.valider_modale()
        attendre(lambda: "g-ventouse" in ((outils.api("GET", "/api/parametres").get("schemas") or {}).get("masques") or []))
        self.page.locator(".si-outils .btn.principal").click()
        self.assertEqual(self.page.locator(".menu-contextuel .item", has_text="Ventouse 12 V").count(), 0)
        self.page.locator(".menu-contextuel .item", has_text="Modèles d'appareils").click()
        self.page.locator(".modale-boite button", has_text="Rétablir").click()
        self.valider_modale()
        attendre(lambda: not ((outils.api("GET", "/api/parametres").get("schemas") or {}).get("masques") or []))

    def test_groupe_un_seul_cable(self):
        """Deux appareils d'un groupe (même endroit) reliés chacun à un appareil extérieur : un seul câble, du groupe à
        l'appareil ; dégrouper le partage en un câble par appareil."""
        s = _schema()
        self.aller("schemas", {"id": s["id"]}, 900)
        for n in ("Ventouse 12 V", "Lecteur Vigik", "Alimentation 230 V / 12 V"):
            self._ajouter_modele(n)
        apps = self.page.locator(".si-app")
        apps.nth(0).click()
        apps.nth(1).click(modifiers=["Shift"])
        self.page.locator(".si-panneau button", has_text="Grouper").click()
        self.page.locator(".si-outils button[data-vue=multifilaire]").click()
        self.page.wait_for_timeout(200)
        borne = lambda a, k: apps.nth(a).locator("[data-borne]").nth(k)
        borne(0, 0).click()  # + ventouse
        borne(2, 2).click()  # + alimentation
        borne(1, 0).click()  # + lecteur
        borne(2, 2).click()
        d = attendre(
            lambda: (lambda x: x if sum(len(l["fils"]) for l in x.get("liaisons", [])) == 2 else None)(self._donnees(s["id"]))
        )
        self.assertEqual(len(d["liaisons"]), 1, "un seul câble du groupe à l'alimentation")
        l = d["liaisons"][0]
        self.assertIn(d["groupes"][0]["id"], (l["a"], l["b"]))
        # synoptique : un seul trait, qui part du cadre du groupe
        self.page.locator(".si-outils button[data-vue=synoptique]").click()
        self.page.wait_for_timeout(200)
        self.assertEqual(self.page.locator(".si-liaison").count(), 1)
        # dégrouper : un câble par appareil, chacun avec son fil
        self.page.locator(".si-ensemble .si-cadre-nom").click()
        self.page.locator(".si-panneau button", has_text="Dégrouper").click()
        d = attendre(lambda: (lambda x: x if not x.get("groupes") else None)(self._donnees(s["id"])))
        self.assertEqual(sorted(len(l["fils"]) for l in d["liaisons"]), [1, 1])
        ids = {a["id"] for a in d["appareils"]}
        self.assertTrue(all(l["a"] in ids and l["b"] in ids for l in d["liaisons"]))

    def test_tablette_portrait_panneau(self):
        """Tablette en portrait : le panneau passe par-dessus le dessin, s'ouvre quand on touche un appareil, se ferme
        quand on touche le fond ; « ▤ Réglages » l'ouvre ou le ferme ; pincer pour zoomer."""
        s = _schema(
            {
                "appareils": [
                    {"id": "a1", "nom": "Ventouse", "rep": "VE1", "categorie": "ventouse", "x": 40, "y": 40, "bornes": []}
                ]
            }
        )
        ctx = self.nav.new_context(viewport={"width": 800, "height": 1280}, has_touch=True, is_mobile=True)
        pg = ctx.new_page()
        pg.goto(self.url + "/")
        pg.wait_for_function("() => typeof aller === 'function' && !!PARAMS && typeof PARAMS === 'object'")
        pg.evaluate("a => aller('schemas', a)", {"id": s["id"]})
        pg.locator(".si-app").first.wait_for()
        page = pg.locator(".si-page")
        self.assertIn("sans-panneau", page.get_attribute("class"))
        pg.locator(".si-app").first.tap()
        self.assertNotIn("sans-panneau", page.get_attribute("class"))
        r = pg.locator(".si-panneau").bounding_box()
        self.assertLess(r["y"] + 40, 1280, "panneau visible dans la fenêtre")
        pg.locator(".si-zone").tap(position={"x": 8, "y": 8})
        self.assertIn("sans-panneau", page.get_attribute("class"))
        pg.locator(".si-bascule-panneau").tap()
        self.assertNotIn("sans-panneau", page.get_attribute("class"))
        # (pas de défilement de la page : la barre d'outils reste en vue)
        self.assertLessEqual(pg.evaluate("() => document.scrollingElement.scrollHeight - innerHeight"), 2)
        ctx.close()

    def test_exporter_importer_fichier(self):
        """DF artisan : un schéma enregistré en fichier (.schemas.json, comme la version web) puis rouvert ; rouvert une
        2e fois, il remplace le même schéma (reconnu par son identifiant) au lieu d'en faire un double."""
        import json
        import os
        import tempfile

        s = _schema(
            {
                "appareils": [
                    {"id": "a1", "nom": "Ventouse", "rep": "VE1", "categorie": "ventouse", "x": 40, "y": 40, "bornes": []}
                ]
            },
            nom="Schéma fichier",
        )
        # (☰ > Exporter ce schéma : le fichier n'a que lui, même si la base des tests en a d'autres)
        self.aller("schemas", {"id": s["id"]}, 900)
        self.page.locator(".si-menu").click()
        with self.page.expect_download() as tel:
            self.page.locator(".menu-contextuel .item", has_text="Exporter ce schéma").click()
        fichier = os.path.join(tempfile.mkdtemp(), "f.schemas.json")
        tel.value.save_as(fichier)
        with open(fichier, encoding="utf-8") as f:
            x = json.load(f)
        self.assertEqual(x["format"], "schemas-interphone")
        moi = [y for y in x["schemas"] if y["nom"] == "Schéma fichier"]
        self.assertEqual(len(moi), 1)
        self.assertEqual(len(x["schemas"]), 1)
        self.assertTrue(moi[0]["donnees"].get("uid"))
        # le schéma supprimé puis rouvert depuis le fichier
        self.aller("schemas", None, 800)
        outils.api("DELETE", "/api/plans/%d" % s["id"])
        compter = lambda: len([p for p in outils.api("GET", "/api/plans?genre=schema") if p["nom"] == "Schéma fichier"])
        self.assertEqual(compter(), 0)
        with self.page.expect_file_chooser() as choix:
            self.page.locator("button", has_text="📂 Importer").click()
        choix.value.set_files(fichier)
        attendre(lambda: compter() == 1)
        # rouvert encore : « déjà là, remplacé » (confirmation), pas de double
        self.aller("schemas", None, 800)
        with self.page.expect_file_chooser() as choix:
            self.page.locator("button", has_text="📂 Importer").click()
        choix.value.set_files(fichier)
        self.page.locator(".modale-boite", has_text="remplacé").wait_for()
        self.valider_modale()
        self.page.wait_for_timeout(600)
        self.assertEqual(compter(), 1)


if __name__ == "__main__":
    unittest.main()
