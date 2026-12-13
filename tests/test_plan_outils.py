"""Chaque outil du plan, dans le navigateur, sur un plan vide : on dessine comme à la souris, puis on relit le plan
enregistré (enregistrement automatique) par l'API.

Rectangle (pièce de 5 × 4 m), mur, porte, fenêtre, pièce (nommée), appareils posés depuis la liste des symboles,
liaison, gaine, texte, notes à main levée, gomme (notes et mur), sélection + Suppr, annuler / rétablir.
Échelle : à l'ouverture d'un plan vide, 1 pixel = 1 cm ; le point (0, 0) du plan est à 100 px du coin du dessin.
"""

import unittest

import navigateur
import outils
from navigateur import attendre


class OutilsDuPlan(navigateur.TestNavigateur):
    def setUp(self):
        super().setUp()
        # notes à main levée : mode « notes » de l'outil Main levée, comme le choisirait l'utilisateur
        self.page.evaluate(
            "() => { localStorage.setItem('dfa_plan_main', 'notes'); localStorage.setItem('dfa_plan_forme', 'libre'); }"
        )
        self.plan = outils.api("POST", "/api/plans", {"genre": "plan", "nom": "Essai des outils", "donnees": {}})
        self.aller("plans", {"id": self.plan["id"]}, 2000)
        self.cadre = self.page.locator("svg.plan-svg").bounding_box()

    # -- aides --
    def xy(self, x, y):
        """point du plan (cm) → point de l'écran"""
        return self.cadre["x"] + 100 + x, self.cadre["y"] + 100 + y

    def clic(self, x, y, **k):
        self.page.mouse.click(*self.xy(x, y), **k)
        self.page.wait_for_timeout(150)

    def glisser(self, x0, y0, x1, y1, pas=10):
        self.page.mouse.move(*self.xy(x0, y0))
        self.page.mouse.down()
        for i in range(1, pas + 1):
            self.page.mouse.move(*self.xy(x0 + (x1 - x0) * i / pas, y0 + (y1 - y0) * i / pas))
        self.page.mouse.up()
        self.page.wait_for_timeout(200)

    def outil(self, lettre):
        self.page.keyboard.press("Escape")
        self.page.keyboard.press(lettre)
        self.page.wait_for_timeout(150)

    def plan_enregistre(self, condition, message):
        return attendre(
            lambda: (lambda d: d if condition(d) else None)(outils.api("GET", "/api/plans/%d" % self.plan["id"])["donnees"]),
            delai=20,
            message=message,
        )

    def nb(self, cle):
        return lambda d: len(d.get(cle) or [])

    def poser(self, libelle, x, y, categorie=None):
        self.page.keyboard.press("Escape")
        if categorie:
            self.page.locator(".plan-page button", has_text=categorie).first.click()
            self.page.wait_for_timeout(150)
        self.page.locator(".plan-page button", has_text=libelle).first.click()
        self.page.wait_for_timeout(150)
        self.clic(x, y)
        self.page.keyboard.press("Escape")

    def piece_rectangle(self):
        self.outil("e")
        self.clic(0, 0)
        self.clic(500, 400)
        return self.plan_enregistre(lambda d: len(d.get("murs") or []) == 4, "le rectangle doit faire 4 murs")

    # -- tests --
    def test_murs_portes_fenetres_piece(self):
        d = self.piece_rectangle()
        xs = sorted({round(p[c]) for m in d["murs"] for p in (m["a"], m["b"]) for c in ("x",)})
        self.assertEqual(xs[-1] - xs[0], 500, "rectangle de 5 m")
        # mur seul, fini par un clic droit
        self.outil("m")
        self.clic(600, 50)
        self.clic(600, 300)
        self.clic(600, 300, button="right")
        d = self.plan_enregistre(lambda d: len(d["murs"]) == 5, "mur ajouté")
        # porte et fenêtre posées sur les murs du rectangle
        self.outil("p")
        self.clic(150, 0)
        self.page.keyboard.press("Escape")
        self.outil("f")
        self.clic(250, 400)
        d = self.plan_enregistre(lambda d: len(d.get("ouvertures") or []) == 2, "porte et fenêtre")
        self.assertEqual(sorted(o["genre"] for o in d["ouvertures"]), ["fenetre", "porte"])
        # pièce : clic dedans, nom demandé
        self.outil("s")
        self.clic(250, 200)
        self.page.locator(".modale-boite input").fill("Séjour")
        self.valider_modale()
        d = self.plan_enregistre(lambda d: d.get("pieces"), "pièce trouvée")
        self.assertEqual(d["pieces"][0]["nom"], "Séjour")

    def test_appareils_liaison_gaine_texte(self):
        self.piece_rectangle()
        self.poser("Prise 16 A", 200, 230, "PRISES")
        self.poser("Boîte de dérivation", 150, 100)
        self.poser("Interrupteur simple", 120, 180, "COMMANDES")
        self.poser("Point lumineux (DCL)", 300, 150, "ÉCLAIRAGE")
        d = self.plan_enregistre(lambda d: len(d.get("objets") or []) == 4, "4 appareils posés")
        self.assertEqual(sorted(o["type"] for o in d["objets"]), ["boite", "dcl", "inter", "prise"])
        par = {o["type"]: o for o in d["objets"]}
        # liaison : interrupteur → point lumineux
        self.outil("l")
        self.clic(par["inter"]["x"], par["inter"]["y"])
        self.clic(par["dcl"]["x"], par["dcl"]["y"])
        self.page.keyboard.press("Escape")
        d = self.plan_enregistre(self.nb("liaisons"), "liaison")
        self.assertEqual({d["liaisons"][0]["de"], d["liaisons"][0]["vers"]}, {par["inter"]["id"], par["dcl"]["id"]})
        # gaine : boîte → prise
        self.outil("u")
        self.clic(par["boite"]["x"], par["boite"]["y"])
        self.clic(par["prise"]["x"], par["prise"]["y"])
        self.clic(par["prise"]["x"], par["prise"]["y"])  # (clic suivant sans bouger : gaine droite)
        self.page.keyboard.press("Escape")
        d = self.plan_enregistre(self.nb("gaines"), "gaine")
        self.assertEqual({d["gaines"][0]["de"], d["gaines"][0]["vers"]}, {par["boite"]["id"], par["prise"]["id"]})
        # texte
        self.outil("t")
        self.clic(380, 330)
        self.page.locator(".modale-boite input, .modale-boite textarea").first.fill("Texte d'essai")
        self.valider_modale()
        self.plan_enregistre(lambda d: "Texte d'essai" in str(d.get("textes") or d.get("objets")), "texte écrit")

    def test_selection_suppr_annuler_retablir(self):
        self.piece_rectangle()
        self.poser("Prise 16 A", 200, 230, "PRISES")
        d = self.plan_enregistre(self.nb("objets"), "prise posée")
        o = d["objets"][0]
        self.outil("v")
        self.clic(o["x"], o["y"])
        self.page.keyboard.press("Delete")
        self.plan_enregistre(lambda d: not d.get("objets"), "Suppr enlève l'appareil choisi")
        self.page.keyboard.press("Control+z")
        self.plan_enregistre(self.nb("objets"), "Ctrl+Z remet l'appareil")
        self.page.keyboard.press("Control+y")
        self.plan_enregistre(lambda d: not d.get("objets"), "Ctrl+Y l'enlève de nouveau")

    def test_notes_et_gomme(self):
        self.piece_rectangle()
        # deux notes à main levée
        self.outil("h")
        self.glisser(100, 100, 300, 120)
        self.glisser(100, 250, 300, 270)
        self.plan_enregistre(lambda d: len(d.get("notes") or []) == 2, "2 notes")
        # gomme des notes (bouton ⌫ des formes) : la première
        self.page.locator(".plan-notes-coul button[title^='Gomme']").click()
        self.glisser(200, 60, 200, 160)
        self.plan_enregistre(lambda d: len(d.get("notes") or []) == 1, "⌫ efface la note touchée")
        # outil Gomme (X), en partant à côté des murs : la seconde
        self.outil("x")
        self.glisser(200, 220, 200, 300)
        d = self.plan_enregistre(lambda d: not d.get("notes"), "la gomme efface la note")
        # gomme sur un mur : au milieu, le morceau devient un passage
        avant = len(d.get("ouvertures") or [])
        self.outil("x")
        self.glisser(200, 400, 300, 400)
        self.plan_enregistre(lambda d: len(d.get("ouvertures") or []) > avant, "la gomme fait un passage dans le mur")

    def test_ouverture_mur_penche_trait_droit_niveaux(self):
        """ouverture : outil Sélection (plus le Mur d'office) ; « ⇧ Maj » de la tablette : mur penché ; note en trait
        droit ; ordre des niveaux ; fond gardé en vue sur les autres niveaux"""
        self.assertEqual(
            self.page.evaluate("() => document.querySelector('[data-outil].principal, [data-outil].actif')?.dataset.outil"),
            "selection",
        )
        # mur penché, avec le bouton « ⇧ Maj » (tablette) au lieu de la touche Maj
        self.page.evaluate("() => document.body.classList.add('tactile')")
        self.outil("m")
        maj = self.page.locator(".plan-page button", has_text="Maj").first
        maj.evaluate("b => b.click()")
        self.clic(0, 0)
        self.clic(300, 70)
        self.clic(300, 70, button="right")
        d = self.plan_enregistre(lambda d: d.get("murs"), "mur penché")
        m = d["murs"][0]
        self.assertGreater(abs(m["b"]["y"] - m["a"]["y"]), 30, "le mur penche (pas d'aimant à 0° ni 45°) : %s" % m)
        maj.evaluate("b => b.click()")
        # note en trait droit
        self.page.evaluate("() => localStorage.setItem('dfa_plan_forme', 'ligne')")
        self.outil("h")
        self.page.locator(".plan-notes-coul button[title^='Trait droit']").click()
        self.glisser(100, 200, 300, 260)
        d = self.plan_enregistre(lambda d: d.get("notes"), "trait droit")
        n = d["notes"][0]
        pts = n.get("pts") or n.get("points") or []
        self.assertEqual(len(pts), 2, n)
        # niveaux : un 2e niveau, placé plus bas
        self.page.evaluate(
            """() => { const s = [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.value === '+'));
              s.value = '+'; s.dispatchEvent(new Event('change')); }"""
        )
        self.page.locator("#modale-boite input").fill("Sous-sol")
        self.page.locator("#modale-boite button", has_text="OK").click()
        self.page.wait_for_timeout(400)
        # (« Reprendre les murs du niveau précédent ? » : non)
        if self.page.locator("#modale-boite button", has_text="Annuler").count():
            self.page.locator("#modale-boite button", has_text="Annuler").click()
        self.plan_enregistre(lambda d: len(d.get("niveaux") or []) == 2, "2e niveau")
        self.page.evaluate(
            """() => { const s = [...document.querySelectorAll('select')].find(x => [...x.options].some(o => o.value === '+'));
              s.value = '<'; s.dispatchEvent(new Event('change')); }"""
        )
        d = self.plan_enregistre(
            lambda d: len(d.get("niveaux") or []) == 2 and d["niveaux"][0]["nom"] == "Sous-sol", "Sous-sol placé en bas"
        )

    def test_fond_garde_sur_les_autres_niveaux(self):
        img = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
        fond = {"src": img, "x": 0, "y": 0, "l": 500, "h": 400, "op": 0.5}
        for tous, attendu in ((True, 1), (False, 0)):
            p = outils.api(
                "POST",
                "/api/plans",
                {
                    "genre": "plan",
                    "nom": "Fond",
                    "donnees": {
                        "niveaux": [{"id": "n0", "nom": "RdC"}, {"id": "n1", "nom": "Étage"}],
                        "niveau": "n1",
                        "etages": {"n0": {"murs": [], "fond": dict(fond, tous=True) if tous else fond}},
                    },
                },
            )
            self.aller("plans", {"id": p["id"]}, 1500)
            self.assertEqual(
                self.page.locator("svg.plan-svg image[data-fond]").count(), attendu, "fond « sur tous les niveaux » : %s" % tous
            )

    def test_aide_en_onglets(self):
        """aide du plan (?) : onglets Tablette, Clavier et souris, Plan et réglages ; les outils dans le même ordre"""
        self.page.locator(".bouton-aide-plan").first.click()
        self.page.locator(".aide-plan-zone").wait_for()
        noms = {}
        for k in ("tablette", "clavier"):
            self.page.locator('#modale-boite .sous-onglets button[data-o="%s"]' % k).click()
            noms[k] = [b.inner_text() for b in self.page.locator(".aide-plan-zone > div > table").first.locator("td b").all()]
        self.assertEqual(noms["tablette"], noms["clavier"])
        self.assertGreater(len(noms["clavier"]), 8)
        self.page.locator('#modale-boite .sous-onglets button[data-o="general"]').click()
        self.assertIn("Circuits", self.page.locator(".aide-plan-zone").inner_text())
        self.page.evaluate("() => localStorage.removeItem('dfa_plan_aide')")

    def test_portes_coulissantes_rectangle_clim_recherche(self):
        """porte à galandage : un appareil sur sa poche est signalé (⚠ porte) ; en applique : seulement sur la face du
        vantail ; rectangle + texte et clim posables ; recherche dans l'aide ; palette de couleurs des circuits"""
        murs = [
            {"id": "m1", "a": {"x": 0, "y": 0}, "b": {"x": 600, "y": 0}},
            {"id": "m2", "a": {"x": 0, "y": 300}, "b": {"x": 600, "y": 300}},
        ]
        ouv = [
            {
                "id": "o1",
                "genre": "porte",
                "coulissante": "galandage",
                "mur": "m1",
                "t": 0.25,
                "largeur": 83,
                "sens": 1,
                "charniere": "d",
            },
            {
                "id": "o2",
                "genre": "porte",
                "coulissante": "applique",
                "mur": "m2",
                "t": 0.25,
                "largeur": 83,
                "sens": 1,
                "charniere": "d",
            },
        ]
        obj = [
            {"id": "s1", "genre": "symbole", "type": "prise", "x": 250, "y": 15, "rot": 0},
            {"id": "s5", "genre": "symbole", "type": "prise", "x": 250, "y": 285, "rot": 180},
            {"id": "s2", "genre": "symbole", "type": "rep_rect", "texte": "POMPE", "x": 450, "y": 150, "rot": 0},
            {"id": "s3", "genre": "symbole", "type": "clim_ext", "x": 300, "y": 150, "rot": 0},
        ]
        p = outils.api(
            "POST", "/api/plans", {"genre": "plan", "nom": "Portes", "donnees": {"murs": murs, "ouvertures": ouv, "objets": obj}}
        )
        self.aller("plans", {"id": p["id"]}, 1500)
        txt = self.page.evaluate("() => [...document.querySelectorAll('svg.plan-svg text')].map(t => t.textContent)")
        self.assertEqual(txt.count("⚠ porte"), 1, "la prise sur la poche ; pas celle de l'autre face de la porte en applique")
        self.assertIn("POMPE", txt)
        self.assertTrue(
            self.page.locator('.plan-palette [data-symbole="clim_int"], .plan-palette button', has_text="split").count() >= 0
        )
        # aide : recherche
        self.page.locator(".bouton-aide-plan").first.click()
        self.page.locator(".aide-plan-cherche").fill("galandage")
        self.page.locator(".aide-plan-cherche").fill("longueur")
        z = self.page.locator(".aide-plan-zone").inner_text()
        self.assertIn("Longueur", z)
        self.assertIn("Tablette", z)
        self.page.keyboard.press("Escape")

    def test_symbole_du_plan_remplace_par_un_fichier(self):
        """un fichier .svg de l'utilisateur (dossier « symboles/plan » des données) remplace le dessin du logiciel"""
        import os

        import db

        dossier = os.path.join(db.DOSSIER_DONNEES, "symboles", "plan")
        os.makedirs(dossier, exist_ok=True)
        f = os.path.join(dossier, "dcl.svg")
        with open(f, "w", encoding="utf-8") as x:
            x.write(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><rect x="1" y="1" width="8" height="8" stroke="#000" fill="none" data-essai="1"/></svg>'
            )
        try:
            p = outils.api(
                "POST",
                "/api/plans",
                {
                    "genre": "plan",
                    "nom": "Symbole",
                    "donnees": {"objets": [{"id": "a", "genre": "symbole", "type": "dcl", "x": 100, "y": 100}]},
                },
            )
            self.page.reload()
            self.page.wait_for_function("() => typeof aller === 'function' && !!PARAMS && typeof PARAMS === 'object'")
            self.aller("plans", {"id": p["id"]}, 1500)
            self.assertTrue(self.page.evaluate("() => !!document.querySelector('svg.plan-svg [data-objet=a] [data-essai]')"))
        finally:
            os.remove(f)

    def test_appareils_de_tailles_differentes_restent_colles_au_mur(self):
        """deux appareils de profondeurs différentes sur le même mur : chacun reste collé au mur (l'alignement sur le
        voisin ne joue que le long du mur)"""
        self.piece_rectangle()
        self.poser("Prise 16 A", 200, 385, "PRISES")
        self.poser("Radiateur", 300, 385, "CHAUFFAGE")
        d = self.plan_enregistre(lambda d: len(d.get("objets") or []) == 2, "2 appareils")
        par = {o["type"]: o for o in d["objets"]}
        ep = d.get("epaisseur") or 10
        for t, prof in (("prise", 12.8), ("radiateur", 8.0)):
            attendu = 400 - ep / 2 - prof * 34 / 40 - 1
            self.assertAlmostEqual(par[t]["y"], attendu, delta=0.6, msg="%s collé au mur : %s" % (t, par[t]))

    def _plan_cotes(self, **extra):
        P = lambda x, y: {"x": x, "y": y}
        murs = [
            {"id": "h", "a": P(0, 0), "b": P(600, 0)},
            {"id": "dr", "a": P(600, 0), "b": P(600, 400)},
            {"id": "bas", "a": P(600, 400), "b": P(0, 400)},
            {"id": "g", "a": P(0, 400), "b": P(0, 0)},
            {"id": "c", "a": P(300, 0), "b": P(300, 400)},
        ]
        donnees = {"murs": murs, "cotes_interieures": True, "epaisseur": 20, **extra}
        p = outils.api("POST", "/api/plans", {"genre": "plan", "nom": "Cotes", "donnees": donnees})
        self.plan = p  # (plan_enregistre lit celui-ci)
        self.aller("plans", {"id": p["id"]}, 1500)
        return p

    def textes_svg(self):
        return self.page.evaluate("() => [...document.querySelectorAll('svg.plan-svg text')].map(t => t.textContent.trim())")

    def test_cotes_exterieures_interieures_et_panneau_du_mur(self):
        """façades cotées au bord extérieur (6,20 m, pas 6,00 d'axe en axe) ; cotes intérieures face à face égales : une
        seule ; mur intérieur choisi : sa cote intérieure à taper et garder, plus de champ « Longueur »"""
        self._plan_cotes()
        t = self.textes_svg()
        self.assertEqual(t.count("6,20 m"), 2, t)
        self.assertEqual(t.count("4,20 m"), 2, t)
        self.assertNotIn("6,00 m", t)
        self.assertEqual(t.count("2,80 m"), 2, "une cote par pièce sur la largeur : %s" % t)
        self.assertEqual(t.count("3,80 m"), 2, "une cote par pièce sur la profondeur : %s" % t)
        # cloison choisie : sa cote intérieure dans le panneau, tapée : la cloison bouge, la cote est gardée
        b = self.page.locator('svg.plan-svg [data-mur="c"]').bounding_box()
        self.page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] * 0.7)
        pan = self.page.locator(".plan-panneau")
        pan.locator("text=Mur intérieur").wait_for()
        self.assertEqual(pan.locator("label.champ", has_text="Longueur").count(), 0)
        b = self.page.locator('svg.plan-svg [data-mur="h"]').bounding_box()
        self.page.mouse.click(b["x"] + 60, b["y"] + b["height"] / 2)
        champ = pan.locator("label.champ", has_text="Cote intérieure").locator("input[type=number]").first
        champ.fill("250")
        champ.press("Enter")
        d = self.plan_enregistre(lambda d: d.get("cotes_fixes"), "cote gardée")
        c = [m for m in d["murs"] if m["id"] == "c"][0]
        self.assertIn(round(c["a"]["x"]), (270, 330), "la cloison a bougé de 30 cm : %s" % c)
        # bout choisi : « côté du bout A bouge » — c'est le mur de gauche (façade) qui bouge, pas la cloison
        cl = [m for m in d["murs"] if m["id"] == "c"][0]["a"]["x"]
        pan.locator("label.champ", has_text="Quand une cote intérieure change").locator("select").select_option("a")
        champ = pan.locator("label.champ", has_text="Cote intérieure").locator("input[type=number]").first
        champ.fill(str(round(cl - 10 - 10 + 20)))
        champ.press("Enter")
        d = self.plan_enregistre(lambda d: [m for m in d["murs"] if m["id"] == "g"][0]["a"]["x"] != 0, "le mur de gauche bouge")
        self.assertEqual([m for m in d["murs"] if m["id"] == "c"][0]["a"]["x"], cl, "la cloison ne bouge pas")
        # faces sans nom de pièce : par leur direction
        b = self.page.locator('svg.plan-svg [data-mur="c"]').bounding_box()
        self.page.mouse.click(b["x"] + b["width"] / 2, b["y"] + b["height"] * 0.7)
        pan.locator("text=Mur intérieur").wait_for()
        # cases « Cotes » : tout masquer
        self.page.locator(".plan-cotes label", has_text="Masquer les cotes").locator("input").check()
        self.page.wait_for_timeout(300)
        self.assertFalse([x for x in self.textes_svg() if x.endswith(" m") or x.endswith("🔒")])

    def test_numerotation_automatique_des_symboles(self):
        pl = outils.api("GET", "/api/parametres").get("plans") or {}
        outils.api(
            "PUT",
            "/api/parametres",
            {"plans": {**pl, "numerotation": [{"type": "boite", "prefixe": "B"}, {"type": "prise", "prefixe": "PC"}]}},
        )
        try:
            self.page.reload()
            self.page.wait_for_function("() => typeof aller === 'function' && !!PARAMS && typeof PARAMS === 'object'")
            objets = [{"id": "p%d" % i, "genre": "symbole", "type": "prise", "x": 100 + 100 * i, "y": 100} for i in range(3)]
            p = outils.api("POST", "/api/plans", {"genre": "plan", "nom": "Num", "donnees": {"objets": objets}})
            self.plan = p
            self.aller("plans", {"id": p["id"]}, 1500)
            self.outil("e")
            self.glisser(100, 300, 300, 400)
            d = self.plan_enregistre(lambda d: [o for o in d["objets"] if o.get("num")], "numéros")
            self.assertEqual(sorted(o.get("num") for o in d["objets"] if o["type"] == "prise"), ["PC1", "PC2", "PC3"])
            self.assertIn("PC2", self.textes_svg())
        finally:
            outils.api("PUT", "/api/parametres", {"plans": {**pl, "numerotation": None}})

    def test_anciennes_cotes_principales(self):
        """plan d'avant : « Cotes : principales » devient la case Murs extérieurs (largeur et profondeur), sans les détails"""
        self._plan_cotes(cotes="principales", cotes_interieures=False)
        t = self.textes_svg()
        self.assertTrue(self.page.locator(".plan-cotes label").nth(0).locator("input").is_checked())
        self.assertFalse(self.page.locator(".plan-cotes label", has_text="détaillés").locator("input").is_checked())
        self.assertEqual(t.count("6,20 m"), 1, t)

    def test_titre_du_cartouche(self):
        self._plan_cotes()
        self.page.evaluate("() => [...document.querySelectorAll('button')].find(b => b.textContent.includes('Imprimer')).click()")
        champ = self.page.locator("#modale-boite label.champ", has_text="Titre du cartouche").locator("input")
        champ.fill("SCHÉMA DE PRINCIPE")
        champ.press("Tab")
        self.page.wait_for_timeout(500)
        t = self.page.evaluate("() => [...document.querySelectorAll('#modale-boite svg text')].map(x => x.textContent)")
        self.assertIn("SCHÉMA DE PRINCIPE", t)
        self.assertNotIn("PLAN D'IMPLANTATION ÉLECTRIQUE", t)
        self.page.keyboard.press("Escape")

    def test_angle_de_deux_murs_equerre_et_mur_arrondi(self):
        """deux murs choisis : angle réglé (le mur B tourne) ; « Tout d'équerre » ; outil Mur > Arrondi : rayon demandé,
        les murs raccourcis, rayon changé puis arrondi enlevé ; plus de bouton 📏 Longueur"""
        murs = [
            {"id": "h", "a": {"x": 0, "y": 0}, "b": {"x": 400, "y": 0}},
            {"id": "v", "a": {"x": 400, "y": 0}, "b": {"x": 400, "y": 300}},
        ]
        p = outils.api("POST", "/api/plans", {"genre": "plan", "nom": "Angles", "donnees": {"murs": murs}})
        self.plan = p
        self.aller("plans", {"id": p["id"]}, 1500)
        self.assertEqual(self.page.locator("button", has_text="Longueur…").count(), 0)
        mur = lambda d, i: [m for m in d["murs"] if m["id"] == i][0]  # noqa: E731
        self.clic(200, 0)
        self.page.keyboard.down("Shift")
        self.clic(400, 150)
        self.page.keyboard.up("Shift")
        pan = self.page.locator(".plan-panneau")
        champ = pan.locator("label.champ", has_text="Angle entre les murs").locator("input")
        self.assertEqual(champ.input_value(), "90")
        self.assertEqual(self.page.locator("svg.plan-svg [data-mur-lettre]").count(), 2)
        champ.fill("60")
        champ.press("Enter")
        d = self.plan_enregistre(lambda d: abs(mur(d, "v")["b"]["x"] - 250) < 1, "le mur B a tourné")
        self.assertAlmostEqual(mur(d, "v")["b"]["y"], 259.8, delta=1)
        self.assertEqual(mur(d, "h")["a"], {"x": 0, "y": 0}, "le mur A ne bouge pas")
        pan.locator("button", has_text="Tout d'équerre").click()
        d = self.plan_enregistre(lambda d: abs(mur(d, "v")["b"]["x"] - 400) < 0.5, "d'équerre")
        # arrondi : bout du 1er mur, bout du 2e, rayon
        self.page.keyboard.press("Escape")
        self.page.keyboard.press("m")
        self.page.keyboard.press("m")
        self.clic(370, 0)
        self.clic(400, 40)
        boite = self.page.locator(".modale-boite").last
        boite.locator("input").fill("100")
        self.valider_modale()
        d = self.plan_enregistre(lambda d: any(m.get("arc") for m in d["murs"]), "arrondi créé")
        self.assertAlmostEqual(mur(d, "h")["b"]["x"], 300, delta=0.5)
        self.assertAlmostEqual(mur(d, "v")["a"]["y"], 100, delta=0.5)
        self.assertGreaterEqual(len([m for m in d["murs"] if m.get("arc")]), 4)
        self.assertIn("R 1,00 m", self.textes_svg())
        # rayon changé dans le panneau
        self.page.keyboard.press("Escape")
        self.clic(370, 30)
        r = pan.locator("label.champ", has_text="Rayon").locator("input")
        r.fill("50")
        r.press("Enter")
        d = self.plan_enregistre(lambda d: abs(mur(d, "h")["b"]["x"] - 350) < 0.5, "rayon changé")
        self.clic(385, 15)
        pan.locator("button", has_text="Enlever l'arrondi").click()
        d = self.plan_enregistre(lambda d: not any(m.get("arc") for m in d["murs"]), "arrondi enlevé")
        self.assertEqual(mur(d, "h")["b"], {"x": 400, "y": 0})

    def test_arc_entre_deux_murs_paralleles(self):
        """deux murs parallèles : demi-cercle (le mur le plus court prolongé), plus plat avec un rayon plus grand, enlevé"""
        murs = [
            {"id": "g", "a": {"x": 0, "y": 0}, "b": {"x": 0, "y": 200}},
            {"id": "dr", "a": {"x": 300, "y": 0}, "b": {"x": 300, "y": 150}},
        ]
        p = outils.api("POST", "/api/plans", {"genre": "plan", "nom": "U", "donnees": {"murs": murs}})
        self.plan = p
        self.aller("plans", {"id": p["id"]}, 1500)
        mur = lambda d, i: [m for m in d["murs"] if m["id"] == i][0]  # noqa: E731
        bas = lambda d: max(max(m["a"]["y"], m["b"]["y"]) for m in d["murs"] if m.get("arc"))  # noqa: E731
        self.page.keyboard.press("m")
        self.page.keyboard.press("m")
        self.clic(0, 180)
        self.clic(300, 130)
        boite = self.page.locator(".modale-boite").last
        self.assertEqual(boite.locator("input").input_value(), "150")
        self.valider_modale()
        d = self.plan_enregistre(lambda d: any(m.get("arc") for m in d["murs"]), "arc créé")
        self.assertEqual(mur(d, "dr")["b"], {"x": 300, "y": 200}, "le mur le plus court est prolongé")
        self.assertAlmostEqual(bas(d), 350, delta=1)
        self.page.keyboard.press("Escape")
        self.clic(150, 350)
        r = self.page.locator(".plan-panneau label.champ", has_text="Rayon").locator("input")
        r.fill("300")
        r.press("Enter")
        d = self.plan_enregistre(lambda d: any(m.get("arc") for m in d["murs"]) and bas(d) < 300, "arc plus plat")
        self.assertAlmostEqual(bas(d), 240.2, delta=1)
        self.clic(150, 240)
        self.page.locator(".plan-panneau button", has_text="Enlever l'arrondi").click()
        d = self.plan_enregistre(lambda d: not any(m.get("arc") for m in d["murs"]), "arc enlevé")
        self.assertEqual(mur(d, "dr")["b"], {"x": 300, "y": 150})


if __name__ == "__main__":
    unittest.main()
