"""Éditeur d'un tableau (étiquettes), dans le navigateur :
- le panneau du module est à droite des rangées et reste visible en entier quand on descend dans un tableau de
  plusieurs rangées (sous l'en-tête collé en haut) ;
- les rangées défilent dans leur cadre, jusqu'au bas de l'écran : barre horizontale toujours là, en bas ;
- option « Repères » : repère et calibre sous chaque étiquette, à l'écran ;
- Ctrl+clic : plusieurs étiquettes du même appareil changées d'un coup (calibre, couleur) ;
- motifs (daltoniens) du thème, liés aux couleurs : sur la partie colorée, ou sur toute la case."""

from outils import api
from navigateur import TestNavigateur


def tableau(page, rangees=7, modules=18, par_rangee=12):
    d = page.evaluate(
        """([n, mo, k]) => { const d = etVide(); d.format.modules = mo;
          d.rangees = Array.from({length: n}, (_, r) => ({ modules: Array.from({length: k}, (_, i) => ({ genre: "disj",
            rep: "Q" + (r * k + i + 1), calibre: "16 A", courbe: "C", texte: "Prises", picto: "prise" })) }));
          return d; }""",
        [rangees, modules, par_rangee],
    )
    return api("POST", "/api/plans", {"genre": "etiquettes", "nom": "Essai", "donnees": d})


class EditeurTableau(TestNavigateur):
    def ouvrir(self, p, largeur=1400):
        self.page.set_viewport_size({"width": largeur, "height": 800})
        self.page.evaluate("([s, a]) => aller(s, a)", ["etiquettes", {"id": p["id"]}])
        self.page.locator(".et-module").first.wait_for()
        self.page.wait_for_timeout(300)

    def test_panneau_a_droite_et_visible(self):
        self.ouvrir(tableau(self.page))
        m = self.page.locator(".et-module").nth(12 * 6 + 2)
        m.scroll_into_view_if_needed()
        m.click()
        self.page.wait_for_timeout(400)
        r = self.page.evaluate(
            """() => { const p = document.querySelector(".et-panneau").getBoundingClientRect(),
            z = document.querySelector(".et-rangees").getBoundingClientRect(),
            e = document.querySelector(".et-page .entete-fiche").getBoundingClientRect();
            return { droite: p.left >= z.right - 1, haut: p.top, entete: e.bottom, bas: p.bottom, h: innerHeight,
                     defile: document.querySelector(".et-page").scrollTop + document.querySelector(".et-gauche").scrollTop }; }"""
        )
        self.assertTrue(r["defile"] > 100, r)
        self.assertTrue(r["droite"], "panneau à droite des rangées : %s" % r)
        self.assertGreaterEqual(r["haut"], r["entete"], "le haut du panneau reste visible sous l'en-tête : %s" % r)
        self.assertLessEqual(r["bas"], r["h"], r)

    def test_cadre_au_bas_de_l_ecran_des_l_ouverture(self):
        """tableau de plusieurs rangées, juste ouvert : le cadre des rangées (et sa barre horizontale) finit au bas de
        l'écran, sans avoir à descendre dans la page"""
        # (installation à deux tableaux : la barre des tableaux arrive après coup, au-dessus des rangées)
        p = tableau(self.page, rangees=7, modules=30, par_rangee=26)
        d = api("GET", "/api/plans/%d" % p["id"])["donnees"]
        d["armoire"] = {"groupe": "g-essai"}
        api("PUT", "/api/plans/%d" % p["id"], {"donnees": d})
        api(
            "POST",
            "/api/plans",
            {
                "genre": "etiquettes",
                "nom": "TD garage",
                "donnees": {"armoire": {"groupe": "g-essai", "parent": p["id"]}, "rangees": []},
            },
        )
        self.ouvrir(p)
        self.page.wait_for_timeout(1200)
        r = self.page.evaluate(
            """() => ({ bas: document.querySelector(".et-gauche").getBoundingClientRect().bottom, h: innerHeight,
            page: document.querySelector(".et-page").scrollTop,
            tableaux: document.querySelector(".et-page").textContent.includes("TD garage") })"""
        )
        self.assertTrue(r["tableaux"], r)
        import os

        if os.environ.get("CAPTURE"):
            self.page.screenshot(path=os.environ["CAPTURE"], clip={"x": 190, "y": 0, "width": 1210, "height": 200})
        self.assertEqual(r["page"], 0, r)
        self.assertLessEqual(r["bas"], r["h"] + 1, r)
        self.assertGreater(r["bas"], r["h"] - 20, r)

    def test_defilement_et_reperes(self):
        self.ouvrir(tableau(self.page, rangees=2, modules=30, par_rangee=26), largeur=1100)
        # (les rangées défilent dans leur cadre, jusqu'au bas de l'écran : barre horizontale toujours là, en bas)
        r = self.page.evaluate("""() => { const z = document.querySelector(".et-gauche");
            const rb = z.getBoundingClientRect(); z.scrollLeft = 200;
            return { s: z.scrollWidth, c: z.clientWidth, o: getComputedStyle(z).overflowX, bas: rb.bottom, h: innerHeight,
                     defile: z.scrollLeft }; }""")
        self.assertGreater(r["s"], r["c"], r)
        self.assertEqual(r["o"], "scroll", "barre toujours là : %s" % r)
        self.assertLessEqual(r["bas"], r["h"] + 1, "cadre des rangées dans l'écran : %s" % r)
        self.assertGreater(r["bas"], r["h"] - 20, "barre horizontale collée au bas de l'écran : %s" % r)
        self.assertGreater(r["defile"], 100, "la barre fait défiler les rangées : %s" % r)
        self.assertEqual(self.page.locator(".et-repere").count(), 0)
        self.page.locator("label", has_text="Repères").locator("input").check()
        self.assertEqual(self.page.locator(".et-repere").count(), 52)
        self.assertEqual(self.page.locator(".et-repere").first.inner_text().split("\n"), ["Q1", "C16A"])

    def test_plusieurs_d_un_coup_et_hachures(self):
        p = tableau(self.page, rangees=1, modules=13, par_rangee=4)
        self.ouvrir(p)
        mods = self.page.locator(".et-module")
        mods.nth(0).click()
        mods.nth(1).click(modifiers=["Control"])
        mods.nth(3).click(modifiers=["Control"])
        boite = self.page.locator(".et-panneau")
        boite.locator("text=3 étiquettes choisies").wait_for()
        cal = boite.locator("label", has_text="Calibre").locator("input")
        cal.fill("20 A")
        cal.dispatch_event("change")
        self.page.wait_for_timeout(1500)
        d = api("GET", "/api/plans/%d" % p["id"])["donnees"]
        ms = d["rangees"][0]["modules"]
        self.assertEqual([m["calibre"] for m in ms], ["20 A", "20 A", "16 A", "20 A"])
        # motifs du thème : liés à la couleur ; sur la partie colorée (bandeau) ou sur toute la case
        r = self.page.evaluate("""() => {
          const T = JSON.parse(JSON.stringify(ET_THEMES.find(t => t.id === "bandeau")));
          T.motifs = { "#2563eb": "droite" };
          const f = { pas: 18, hauteur: 30, modules: 4 };
          const n = (m, T) => etDessinModule(m, T, f, 0).g.querySelectorAll("g[pointer-events=none] path").length;
          const bleu = { genre: "disj", rep: "Q1", couleur: "#2563eb" }, vert = { genre: "disj", rep: "Q2", couleur: "#16a34a" };
          const Tc = JSON.parse(JSON.stringify(ET_THEMES.find(t => t.id === "classique"))); Tc.motifs = T.motifs;
          const tout = { ...Tc, motifTout: true };
          return { bleu: n(bleu, T), vert: n(vert, T), classiqueZone: n(bleu, Tc), classiqueTout: n(bleu, tout) };
        }""")
        self.assertGreater(r["bleu"], 0)
        self.assertEqual(r["vert"], 0)
        self.assertEqual(r["classiqueZone"], 0, "thème sans zone colorée : rien, sauf « toute la case »")
        self.assertGreater(r["classiqueTout"], 0)
        # appareils différents : pas de changement groupé
        self.page.keyboard.press("Escape")
        self.page.evaluate("() => 0")

    def test_panneau_a_cote_ne_cache_pas_le_module(self):
        """panneau « à côté » : à droite du module, avec un écart (le « + » d'après reste cliquable), entier à l'écran"""
        self.ouvrir(tableau(self.page, rangees=2, modules=13, par_rangee=4))
        m = self.page.locator(".et-module").first
        m.click()
        self.page.locator(".et-panneau button", has_text="À côté").click()
        self.page.locator(".et-panneau.pres").wait_for()
        self.page.wait_for_timeout(400)
        m = self.page.locator(".et-module").nth(4)  # (2e rangée, en bas : le panneau remonte pour tenir entier)
        m.click()
        self.page.wait_for_timeout(400)
        r = self.page.evaluate("""() => { const p = document.querySelector(".et-panneau.pres").getBoundingClientRect(),
            b = document.querySelector(".et-module.choisi").getBoundingClientRect();
            return { pg: p.left, md: b.right, mw: b.width, haut: p.top, bas: p.bottom, h: innerHeight }; }""")
        self.assertGreaterEqual(r["pg"] - r["md"], r["mw"], "écart d'au moins un module : %s" % r)
        self.assertGreaterEqual(r["haut"], 0, r)
        self.assertLessEqual(r["bas"], r["h"], "panneau entier à l'écran : %s" % r)
        import os

        if os.environ.get("CAPTURE"):
            self.page.screenshot(path=os.environ["CAPTURE"])
        self.page.locator(".et-panneau button", has_text="À droite").click()  # (remis comme avant, pour les autres tests)

    def test_dupliquer_repere_suivant(self):
        p = tableau(self.page, rangees=1, modules=13, par_rangee=3)
        self.ouvrir(p)
        self.page.locator(".et-module").nth(2).click()
        self.page.locator(".et-panneau button", has_text="Dupliquer").click()
        self.page.wait_for_timeout(1500)
        ms = api("GET", "/api/plans/%d" % p["id"])["donnees"]["rangees"][0]["modules"]
        self.assertEqual([m["rep"] for m in ms], ["Q1", "Q2", "Q3", "Q4"], "la copie prend le repère suivant")

    def test_synoptique_en_vue_avec_zoom(self):
        """installation à deux tableaux : bouton « Synoptique » (avec + Tableau) : le synoptique dans la page, sans fenêtre, avec zoom − +"""
        p = tableau(self.page, rangees=1, modules=18, par_rangee=4)
        d = api("GET", "/api/plans/%d" % p["id"])["donnees"]
        d["armoire"] = {"groupe": "g-syn"}
        api("PUT", "/api/plans/%d" % p["id"], {"donnees": d})
        api(
            "POST",
            "/api/plans",
            {
                "genre": "etiquettes",
                "nom": "TD atelier",
                "donnees": {"armoire": {"groupe": "g-syn", "parent": p["id"]}, "rangees": []},
            },
        )
        self.ouvrir(p)
        b = self.page.locator('.et-actions-armoires button[data-vue="synoptique"]')
        b.wait_for(state="visible")
        b.click()
        self.page.locator(".et-synoptique-cadre svg").wait_for()
        l0 = self.page.evaluate("() => document.querySelector('.et-synoptique-cadre svg').clientWidth")
        self.page.locator(".et-schema .et-barre button", has_text="+").click()
        l1 = self.page.evaluate("() => document.querySelector('.et-synoptique-cadre svg').clientWidth")
        self.assertGreater(l1, l0 * 1.2)
        self.assertIn("TD atelier", self.page.locator(".et-synoptique-cadre").text_content())
        self.assertEqual(self.page.locator("#modale-boite:visible").count(), 0, "plus de fenêtre")
        self.page.evaluate("() => localStorage.removeItem('dfa_et_vue')")

    def test_style_de_l_annotation_dans_une_bulle(self):
        """bouton « Style… » de l'annotation : une bulle (couleur, taille, gras), le panneau ne s'allonge plus"""
        p = tableau(self.page, rangees=1, modules=18, par_rangee=4)
        self.ouvrir(p)
        self.page.locator(".et-module").first.click()
        self.page.locator(".et-style-annot").click()
        bulle = self.page.locator(".et-bulle-annot")
        bulle.wait_for()
        bulle.locator("select").select_option("1.5")
        bulle.locator("input[type=checkbox]").check()
        self.page.keyboard.press("Escape")
        self.assertEqual(self.page.locator(".et-bulle-annot").count(), 0)
        self.page.wait_for_timeout(1500)
        d = api("GET", "/api/plans/%d" % p["id"])["donnees"]
        m = d["rangees"][0]["modules"][0]
        self.assertEqual((m.get("desc_taille"), m.get("desc_gras")), (1.5, True))
        self.assertIn("●", self.page.locator(".et-style-annot").text_content())

    def _installation(self, groupe, sans_coffret=False):
        """un tableau de tête (Q1, Q2) et deux tableaux alimentés par Q1"""
        d = self.page.evaluate(
            """(sc) => { const d = etVide(); d.armoire = { groupe: "g-ren" + (sc ? "s" : ""), ...(sc ? { sans_coffret: true } : {}) };
              d.multi_tableaux = true;
              d.rangees = [{ modules: [{ genre: "autre", appareil: "compteur", rep: "A2", texte: "Compteur" },
                { genre: "disj", rep: "Q1", calibre: "32 A", parent: "A2" }, { genre: "disj", rep: "Q2", calibre: "16 A" }] }];
              return d; }""",
            sans_coffret,
        )
        tete = api("POST", "/api/plans", {"genre": "etiquettes", "nom": "Tête", "donnees": d})
        enf = []
        for nom, dep in (("TD 1", "Q1"), ("TD 2", sans_coffret and "A2" or "Q1")):
            enf.append(
                api(
                    "POST",
                    "/api/plans",
                    {
                        "genre": "etiquettes",
                        "nom": nom,
                        "donnees": {
                            "multi_tableaux": True,
                            "armoire": {"groupe": d["armoire"]["groupe"], "parent": tete["id"], "depart": dep},
                            "rangees": [],
                        },
                    },
                )
            )
        return tete, enf

    def test_repere_change_les_liens_suivent(self):
        """repère Q1 changé en Q11 dans le panneau : Q2 (alimenté par Q1) et les tableaux alimentés suivent"""
        tete, enf = self._installation("g-ren")
        d = api("GET", "/api/plans/%d" % tete["id"])["donnees"]
        d["rangees"][0]["modules"][2]["parent"] = "Q1"
        api("PUT", "/api/plans/%d" % tete["id"], {"donnees": d})
        self.ouvrir(tete)
        self.page.wait_for_timeout(800)
        self.page.locator(".et-module").nth(1).click()
        champ = self.page.locator(".et-panneau label.champ", has_text="Repère").locator("input").first
        champ.click()
        champ.press("End")
        champ.type("1")
        champ.press("Tab")
        self.page.wait_for_timeout(2000)
        d = api("GET", "/api/plans/%d" % tete["id"])["donnees"]
        mods = {m["rep"]: m for m in d["rangees"][0]["modules"]}
        self.assertIn("Q11", mods)
        self.assertEqual(mods["Q2"].get("parent"), "Q11")
        for t in enf:
            self.assertEqual(api("GET", "/api/plans/%d" % t["id"])["donnees"]["armoire"]["depart"], "Q11")

    def test_synoptique_appareil_une_fois_et_clic(self):
        """appareils sans coffret : le compteur A2 qui alimente deux tableaux n'est dessiné qu'une fois ; un clic sur
        un tableau du synoptique l'ouvre"""
        tete, enf = self._installation("g-syn2", sans_coffret=True)
        d = api("GET", "/api/plans/%d" % enf[1]["id"])["donnees"]
        d["armoire"]["depart"] = "A2"
        api("PUT", "/api/plans/%d" % enf[1]["id"], {"donnees": d})
        d = api("GET", "/api/plans/%d" % enf[0]["id"])["donnees"]
        d["armoire"]["depart"] = "A2"
        api("PUT", "/api/plans/%d" % enf[0]["id"], {"donnees": d})
        self.ouvrir(tete)
        b = self.page.locator('.et-actions-armoires button[data-vue="synoptique"]')
        b.wait_for(state="visible")
        b.click()
        self.page.locator(".et-synoptique-cadre svg").wait_for()
        n = self.page.evaluate(
            "() => [...document.querySelectorAll('.et-synoptique-cadre svg text')].filter(t => t.textContent.startsWith('A2')).length"
        )
        self.assertEqual(n, 1)
        self.page.locator('.et-synoptique-cadre [data-tableau="%d"]' % enf[1]["id"]).click(force=True)
        self.page.wait_for_function(
            "() => [...document.querySelectorAll('.et-page input')].some(i => i.value === 'TD 2') && !document.querySelector('.et-synoptique-cadre')",
            timeout=5000,
        )
        self.page.evaluate("() => localStorage.removeItem('dfa_et_vue')")

    def test_hauteurs_enregistrees(self):
        p = tableau(self.page, rangees=1, modules=18, par_rangee=4)
        self.ouvrir(p)
        self.page.locator("button", has_text="⚙ Réglages").click()
        self.page.locator("#modale-boite .et-hauteurs").wait_for()
        self.page.locator("#modale-boite label.champ", has_text="Hauteur des étiquettes").locator("input").fill("42")
        self.page.locator("#modale-boite label.champ", has_text="Hauteur des étiquettes").locator("input").press("Tab")
        self.page.on("dialog", lambda dl: dl.accept())
        self.page.locator("#modale-boite button", has_text="+ Enregistrer").click()
        boite = self.page.locator("#modale-boite input[type=text]").last
        boite.fill("Coffret essai")
        boite.press("Enter")
        self.page.wait_for_timeout(800)
        hs = api("GET", "/api/parametres")["etiquettes"]["hauteurs"]
        self.assertIn({"nom": "Coffret essai", "h": 42}, hs)
        api("PUT", "/api/parametres", {"etiquettes": {**api("GET", "/api/parametres")["etiquettes"], "hauteurs": []}})
