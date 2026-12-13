"""Tableaux électriques, dans le navigateur (fonctions du module, sans clic) :
- échange par .json : export puis import, rien de perdu ; exporté par DF artisan et réimporté : tout à l'identique (repères, textes, pièces, calibres, couleurs,
  étiquettes invisibles, différentiels) ;
- schéma unifilaire en folios : tous les folios à la même échelle à l'impression, rien de rogné au bord d'un folio,
  bobine alimentée hors du tableau dessinée avec sa provenance ;
- « N'alimente que… » (ancienne case « tout le circuit passe par le contact ») : pas de ligne en direct à côté de la bobine ; décochée : ligne propre du disjoncteur.
"""

import unittest

import navigateur

TABLEAU = """() => {
  const D = (o) => ({ genre: "disj", calibre: "16 A", courbe: "C", poles: "1P+N", ...o });
  const d = etVide();
  d.rangees = [{ modules: [
    { genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", type: "AC", largeur: 2 },
    ...Array.from({ length: 9 }, (_, i) => D({ rep: "Q" + (i + 1), texte: "Prises", picto: "prise", desc: "Pièce " + (i + 1),
      ...(i === 8 ? { note: "→ Tableau du garage · → Tableau de l'atelier" } : {}) })),
    D({ rep: "Q12", texte: "Volets roulants", picto: "volet" }),
    D({ rep: "Q10", texte: "Éclairage", picto: "lumiere", desc: "Sous-sol", calibre: "10 A", couleur: "#16a34a", commande: "KM1" }),
    { genre: "autre", appareil: "contacteur", rep: "KM1", texte: "Contacteur", parent: "Q10", contacts: [{ t: "NO", dep: "Q10" }] },
    D({ rep: "Q11", texte: "Éclairage", picto: "lumiere", desc: "Extérieur", calibre: "10 A", commande: "KM2", invisible: true }),
    { genre: "autre", appareil: "contacteur", rep: "KM2", texte: "Contacteur", alim_ext: "TD bâtiment B · Q5", contacts: [{ t: "NO", dep: "Q11" }] },
  ] }];
  return d;
}"""


class Tableau(navigateur.TestNavigateur):
    def test_export_import_tiquettes(self):
        r = self.page.evaluate(
            """(f) => { const d = (eval(f))();
              const sw = etVersTiquettes("Essai", d);
              const avant = d.rangees.flatMap(r => r.modules).filter(m => m.genre === "disj");
              const apres = etDepuisSwitchboard(JSON.parse(JSON.stringify(sw))).flatMap(r => r.modules).filter(m => m.genre === "disj");
              const cle = m => [m.rep, m.texte, m.desc || "", m.note || "", String(m.calibre).replace(/ /g, ""), m.couleur || "", !!m.invisible].join("|");
              return { avant: avant.map(cle), apres: apres.map(cle) }; }""",
            TABLEAU,
        )
        self.assertEqual(r["apres"], r["avant"])

    def test_json_dfartisan_tous_les_choix(self):
        """menu ☰ : « Exporter le tableau (.json) » puis « Importer un tableau » dans un autre tableau : tout revient
        à l'identique (appareils, options du schéma, thème, format…), et le fichier reste lisible par Tiquettes"""
        import json
        import os
        import tempfile

        from outils import api

        d = self.page.evaluate(
            """(f) => { const d = (eval(f))();
              d.schema_texte = 1.4; d.schema_horizontal = true; d.theme = "classique"; d.installation = "tri";
              d.format.modules = 18;
              const m = d.rangees[0].modules.find(x => x.rep === "Q10"); m.seul_circuit = true; m.note = "Bobine 230 V";
              d.rangees[0].modules.push({ genre: "autre", appareil: "transformateur", rep: "T1", texte: "Digicode", largeur: 2.5 });
              d.rangees.push({ modules: [], invisible: true });
              return d; }""",
            TABLEAU,
        )
        a = api("POST", "/api/plans", {"genre": "etiquettes", "nom": "Tableau source", "donnees": d})
        self.page.evaluate("([s, a]) => aller(s, a)", ["etiquettes", {"id": a["id"]}])
        self.page.locator("button.btn", has_text="☰").first.wait_for()
        with self.page.expect_download() as dl:
            self.page.locator("button.btn", has_text="☰").first.click()
            self.page.locator("text=Exporter le tableau").click()
        chemin = os.path.join(tempfile.mkdtemp(), "tableau.json")
        dl.value.save_as(chemin)
        with open(chemin, encoding="utf-8") as f:
            j = json.load(f)
        self.assertTrue(j["rows"], "toujours au format de Tiquettes")
        b = api("POST", "/api/plans", {"genre": "etiquettes", "nom": "Étiquettes du tableau", "donnees": {}})
        self.page.evaluate("([s, a]) => aller(s, a)", ["etiquettes", {"id": b["id"]}])
        self.page.locator("button.btn", has_text="☰").first.wait_for()
        self.page.wait_for_timeout(500)
        with self.page.expect_file_chooser() as fc:
            self.page.locator("button.btn", has_text="☰").first.click()
            self.page.locator("text=Importer un tableau").click()
        fc.value.set_files(chemin)
        navigateur.attendre(
            lambda: (api("GET", "/api/plans/%d" % b["id"])["donnees"] or {}).get("schema_horizontal"),
            message="tableau non importé",
        )
        self.page.wait_for_timeout(1500)  # (enregistrement)
        apres = api("GET", "/api/plans/%d" % b["id"])
        self.assertEqual(apres["donnees"], api("GET", "/api/plans/%d" % a["id"])["donnees"])
        self.assertEqual(apres["nom"], "Tableau source")

    def test_renumeroter_sans_trou(self):
        """disjoncteurs différentiels suivis de disjoncteurs, avec des espaces vides (anciens modules) : la
        renumérotation ne saute aucun numéro"""
        r = self.page.evaluate("""() => {
          const d = etVide();
          const mk = (ch) => { const m = etNouveauModule("disj", d); d.rangees[0].modules.push(m); if (ch) etAppliquerChoix(d, m, ch); return m; };
          for (let k = 0; k < 3; k++) { mk("diff|disj_differentiel"); mk(); mk(); mk("vide"); mk(); }
          d.rangees[0].modules.push({ genre: "vide", rep: "Q2" }); // (ancien fichier : espace vide qui a gardé son repère)
          etRenumeroter(d);
          return d.rangees[0].modules.filter(m => m.genre !== "vide").map(m => m.rep);
        }""")
        self.assertEqual([x for x in r if x.startswith("Q")], ["Q%d" % i for i in range(1, 10)])
        self.assertEqual([x for x in r if x.startswith("DD")], ["DD1", "DD2", "DD3"])

    def test_n_alimente_que(self):
        """disjoncteur qui alimente un appareil (transformateur) : sans réglage, pas de départ à lui (comme avant) ;
        case « N'alimente que T1 » décochée : il garde sa ligne de départ, avec son type de circuit, à côté"""
        r = self.page.evaluate("""() => {
          const fab = (seul) => { const d = etVide();
            const q = { genre: "disj", rep: "Q1", calibre: "16 A", texte: "Sonnette", picto: "sonnette" };
            if (seul !== undefined) q.alimente_seul = seul;
            d.rangees = [{ modules: [{ genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 }, q,
              { genre: "autre", appareil: "transformateur", rep: "T1", texte: "Digicode", parent: "Q1" }] }];
            q.parent = "ID1";
            return [].concat(etSchemaSvg(d, "Essai", {})).map(f => f.textContent).join(" "); };
          return { defaut: fab(), propre: fab(false), seul: fab(true) };
        }""")
        self.assertNotIn("Sonnette", r["defaut"])
        self.assertIn("Sonnette", r["propre"], "ligne de départ propre du disjoncteur")
        self.assertIn("Digicode", r["propre"])
        self.assertNotIn("Sonnette", r["seul"])

    def test_minuterie_n_alimente_que(self):
        """minuterie alimentée par son départ : case « N'alimente que KA1 » cochée, plus de ligne propre du
        disjoncteur (son type de circuit n'est plus écrit à gauche) ; décochée : elle y est"""
        r = self.page.evaluate("""() => {
          const fab = (seul) => { const d = etVide();
            const q = { genre: "disj", rep: "Q1", calibre: "10 A", texte: "Éclairage", parent: "ID1" };
            if (seul !== undefined) q.alimente_seul = seul;
            d.rangees = [{ modules: [{ genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 }, q,
              { genre: "autre", appareil: "minuterie", rep: "KA1", parent: "Q1", texte: "Escalier" }] }];
            const t = [].concat(etSchemaSvg(d, "Essai", {})).map(f => f.textContent).join(" ");
            return (t.match(/Éclairage/g) || []).length; };
          return { seul: fab(true), propre: fab(false) };
        }""")
        self.assertEqual(r["seul"], 0, r)
        self.assertGreater(r["propre"], 0, r)

    def test_ligne_vide_dans_l_annotation(self):
        r = self.page.evaluate("() => etLignes('Cuisine\\n\\nSalon\\n', 40, 30, 6, false).lignes")
        self.assertEqual(r, ["Cuisine", "", "Salon"])
        # (zone basse : au plus petit, ça ne tient pas avec la ligne vide — elle est retirée, le texte reste entier)
        r = self.page.evaluate("() => etLignes('test\\n\\nminuterie', 16.8, 3, 5, false)")
        self.assertEqual(r["lignes"], ["test", "minuterie"])
        # (un texte qui ne tient qu'au plus petit : des lignes quand même — rien n'était dessiné)
        r = self.page.evaluate("() => etLignes('un deux trois quatre cinq six', 16.8, 3.2, 6, false)")
        self.assertTrue(r and r["lignes"], r)
        # (dessinée : une espace insécable, sinon le navigateur ignore la ligne vide)
        t = self.page.evaluate("""() => { const d = etVide(); const T = etTheme(d.theme);
          const m = { genre: "disj", rep: "Q1", texte: "Cuisine\\n\\nSalon" };
          return [...etDessinModule(m, T, d.format, 0).g.querySelectorAll("tspan")].map(x => x.textContent); }""")
        self.assertIn("\u00a0", t)

    def test_etiquette_seule_et_circuit_mixte(self):
        """étiquette seule (sans appareil) : ni repère, ni schéma, ni nomenclature ; circuit mixte : plusieurs
        pictogrammes sur l'étiquette"""
        r = self.page.evaluate("""() => { const d = etVide();
          const e = etNouveauModule("disj", d);
          d.rangees = [{ modules: [{ genre: "disj", rep: "Q1", calibre: "16 A", texte: "Prises" }, e,
            { genre: "disj", rep: "Q2", calibre: "16 A", picto: "prise", pictos: ["prise", "lumiere"] }] }];
          etAppliquerChoix(d, e, "autre|etiquette");
          e.texte = "Réserve VMC";
          etRenumeroter(d);
          const sch = [].concat(etSchemaSvg(d, "Essai", {})).map(f => f.textContent).join(" ");
          const nom = etNomenclatureLignes(d).length;
          const T = etTheme(d.theme);
          const n2 = etDessinModule(d.rangees[0].modules[2], T, d.format, 0).g.querySelectorAll("g[transform*='scale']").length;
          return { rep: e.rep || "", sch, nom, reps: d.rangees[0].modules.map(m => m.rep || ""), n2 }; }""")
        self.assertEqual(r["rep"], "")
        self.assertNotIn("Réserve VMC", r["sch"])
        self.assertEqual(r["nom"], 2)
        self.assertEqual(r["reps"], ["Q1", "", "Q2"])
        self.assertGreaterEqual(r["n2"], 2, "deux pictogrammes")

    def test_circuit_mixte_au_schema(self):
        """circuit mixte : au schéma, ses pictogrammes l'un sous l'autre"""
        r = self.page.evaluate("""() => { const d = etVide();
          d.rangees = [{ modules: [{ genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 },
            { genre: "disj", rep: "Q1", calibre: "16 A", parent: "ID1", picto: "prise", pictos: ["prise", "lumiere"] },
            { genre: "disj", rep: "Q2", calibre: "16 A", parent: "ID1", picto: "prise" }] }];
          const f = [].concat(etSchemaSvg(d, "Essai", {}))[0];
          return [...f.querySelectorAll("g[transform*='scale(0.333']")].map(g => g.getAttribute("transform")); }""")
        self.assertEqual(len(r), 2, r)
        self.assertNotEqual(r[0].split(")")[0], r[1].split(")")[0], "l'un sous l'autre")
        # (minuterie sous ce départ mixte : sa ligne garde un seul pictogramme ; celle du départ, les deux)
        n = self.page.evaluate("""() => { const d = etVide();
          d.rangees = [{ modules: [{ genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 },
            { genre: "disj", rep: "Q1", calibre: "10 A", parent: "ID1", picto: "lumiere", pictos: ["lumiere", "prise"] },
            { genre: "autre", appareil: "minuterie", rep: "KT1", parent: "Q1", desc: "Escalier" }] }];
          const f = [].concat(etSchemaSvg(d, "Essai", {}))[0];
          return f.querySelectorAll("g[transform*='scale(0.333']").length; }""")
        self.assertEqual(n, 2)

    def test_ajout_manuel_sous_un_differentiel(self):
        """un contact dessiné à la main sous un différentiel : sur sa ligne, avant son jeu de barres"""
        t = self.page.evaluate("""() => { const d = etVide();
          d.rangees = [{ modules: [{ genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2,
              ajouts: [{ s: "contact_simple", rep: "S9", t: "" }] },
            { genre: "disj", rep: "Q1", calibre: "16 A", parent: "ID1" }, { genre: "disj", rep: "Q2", calibre: "16 A", parent: "ID1" }] }];
          return [].concat(etSchemaSvg(d, "Essai", {})).map(f => f.textContent).join(" "); }""")
        self.assertIn("S9", t)

    def test_tableaux_d_une_installation_regroupes(self):
        """affaires associées, fiche client : les tableaux d'une même installation en une entrée dépliable, le
        tableau de tête d'abord ; un tableau seul et un plan restent à part"""
        r = self.page.evaluate("""() => {
          const l = [
            { id: 1, genre: "etiquettes", nom: "TD garage", armoire_groupe: "g1", armoire_parent: "3" },
            { id: 2, genre: "plan", nom: "Plan maison" },
            { id: 3, genre: "etiquettes", nom: "TGBT", armoire_groupe: "g1" },
            { id: 4, genre: "etiquettes", nom: "Tableau seul", armoire_groupe: "g2" },
          ];
          const g = regrouperTableaux(l);
          const c = celluleTableaux(g[0].groupe);
          return { forme: g.map(x => x.groupe ? x.groupe.map(p => p.nom) : x.plan.nom), resume: c.querySelector("summary").textContent,
                   liens: c.querySelectorAll("a").length };
        }""")
        self.assertEqual(r["forme"], [["TGBT", "TD garage"], "Plan maison", "Tableau seul"])
        self.assertEqual(r["resume"], "2 tableaux — TGBT")
        self.assertEqual(r["liens"], 2)

    def test_tiret_et_repere_autre(self):
        """« Cuisine - Salon » garde l'espace après le tiret ; un trait d'union collé reste une coupure possible ;
        un « Autre appareil » a le repère E (A se confondait avec une bobine)"""
        r = self.page.evaluate("""() => ({
          tiret: etLignes("Cuisine - Salon", 40, 20, 6, false).lignes,
          union: etLignes("Sèche-serviettes salle de bain", 12, 20, 6, false).lignes,
          rep: (() => { const d = etVide(); const m = etNouveauModule("disj", d); d.rangees[0].modules.push(m); etAppliquerChoix(d, m, "autre|autre"); return m.rep; })(),
        })""")
        self.assertEqual(r["tiret"], ["Cuisine - Salon"])
        self.assertEqual(r["union"][0], "Sèche-")
        self.assertEqual(r["rep"], "E1")

    def test_poles_d_apres_la_largeur_et_annotation(self):
        """pôles d'après le nombre de modules (tant qu'on ne les a pas tapés) ; annotation en couleur, plus grande"""
        r = self.page.evaluate("""() => {
          const d = etVide();
          const q = { genre: "disj", rep: "Q1", largeur: 4 }; etMajPolesLargeur(d, q);
          const q2 = { genre: "disj", rep: "Q2", largeur: 2 }; etMajPolesLargeur(d, q2);
          const id = { genre: "diff", rep: "ID1", largeur: 4 }; etMajPolesLargeur(d, id);
          const man = { genre: "disj", rep: "Q3", largeur: 4, poles: "4P", poles_manuel: true }; etMajPolesLargeur(d, man);
          const T = JSON.parse(JSON.stringify(ET_THEMES.find(t => t.id === "facon_trait") || ET_THEMES[0]));
          if (!T.zones.some(z => z.champ === "desc")) T.zones.push({ champ: "desc", h: 12, taille: 5, align: "c" });
          const f = { pas: 18, hauteur: 30, modules: 4 };
          const m = { genre: "disj", rep: "Q1", desc: "Coupure", desc_couleur: "#dc2626", desc_taille: 1.5, desc_gras: true };
          const g = etDessinModule(m, T, f, 0).g;
          const t = [...g.querySelectorAll("text")].find(x => x.textContent.includes("Coupure"));
          const g0 = etDessinModule({ ...m, desc_couleur: "", desc_taille: "" }, T, f, 0).g;
          const t0 = [...g0.querySelectorAll("text")].find(x => x.textContent.includes("Coupure"));
          return { q: q.poles, q2: q2.poles, id: id.poles, man: man.poles, fill: t.getAttribute("fill"), gras: t.getAttribute("font-weight"),
                   plus: [t.getAttribute("font-size"), t0.getAttribute("font-size"), T.id] };
        }""")
        self.assertEqual((r["q"], r["q2"], r["id"], r["man"]), ("3P+N", "2P", "4P", "4P"))
        self.assertEqual((r["fill"], r["gras"]), ("#dc2626", "700"))
        self.assertTrue(float(r["plus"][0]) >= float(r["plus"][1]))

    def test_contact_sur_un_appareil_qui_alimente_plusieurs_departs(self):
        """contact ajouté à la main (ou contact de commande) sous un disjoncteur qui alimente plusieurs départs :
        dessiné sur sa ligne, avant le jeu de barres de ses départs"""
        r = self.page.evaluate("""() => { const d = etVide();
          d.rangees = [{ modules: [
            { genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 },
            { genre: "disj", rep: "Q1", calibre: "20 A", parent: "ID1", ajouts: [{ s: "contact_simple", rep: "S1", t: "Manuel" }], commande: "S2" },
            { genre: "disj", rep: "Q2", calibre: "10 A", parent: "Q1", texte: "Éclairage" },
            { genre: "disj", rep: "Q3", calibre: "10 A", parent: "Q1", texte: "Prises" },
            { genre: "autre", appareil: "contact", rep: "S2", texte: "Thermostat" },
          ] }];
          return [].concat(etSchemaSvg(d, "Essai", {})).map(f => f.textContent).join(" "); }""")
        self.assertIn("S1", r)
        self.assertIn("Manuel", r)
        self.assertIn("S2", r)

    def test_compteur_circuits_comptes(self):
        """compteur de sous-comptage : sur la ligne de chaque circuit qu'il compte, un tore et son repère ; la
        renumérotation suit"""
        r = self.page.evaluate("""() => { const d = etVide();
          d.rangees = [{ modules: [
            { genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 },
            { genre: "autre", appareil: "compteur", rep: "P1", texte: "Sous-comptage", parent: "ID1", compte: ["Q2", "Q3"] },
            { genre: "disj", rep: "Q2", calibre: "10 A", parent: "ID1", texte: "Éclairage" },
            { genre: "disj", rep: "Q3", calibre: "16 A", parent: "ID1", texte: "Prises" },
            { genre: "disj", rep: "Q4", calibre: "16 A", parent: "ID1", texte: "Four" },
          ] }];
          const f = [].concat(etSchemaSvg(d, "Essai", {}));
          const tores = f.reduce((t, s) => t + [...s.querySelectorAll("text")].filter(x => x.textContent === "P1").length, 0);
          d.rangees[0].modules.find(m => m.rep === "Q2").rep = "Q9";
          d.rangees[0].modules.find(m => m.rep === "P1").compte = ["Q9", "Q3"];
          etRenumeroter(d);
          return { tores, compte: d.rangees[0].modules.find(m => m.rep === "P1").compte }; }""")
        self.assertGreaterEqual(r["tores"], 3, "le repère du compteur sur ses 2 circuits, et sur lui-même")
        self.assertEqual(r["compte"], ["Q1", "Q2"])

    def test_folios_meme_echelle_et_rien_de_rogne(self):
        r = self.page.evaluate(
            """(f) => { const d = (eval(f))();
              const fs = etSchemaSvg(d, "Essai", {}, { colonnes: 6 });
              document.body.append(...fs);
              const res = fs.map(s => {
                const vb = s.getAttribute("viewBox").split(" ").map(Number);
                // textes des appareils (repères, calibres, notes) : dans la feuille
                const hors = [...s.querySelectorAll("text")].filter(t => !t.closest("[clip-path]")).filter(t => { const b = t.getBBox(); return b.width && (b.x + b.width > vb[0] + vb[2] + 0.5); }).map(t => t.textContent);
                return { l: +s.dataset.l, h: +s.dataset.h, hors, textes: s.textContent };
              });
              return res; }""",
            TABLEAU,
        )
        self.assertGreater(len(r), 1, "le tableau doit tenir sur plusieurs folios")
        for i, f in enumerate(r):
            self.assertEqual(f["hors"], [], "folio %d/%d : texte qui dépasse de la feuille" % (i + 1, len(r)))
        tout = " ".join(f["textes"] for f in r)
        self.assertIn("TD bâtiment B", tout, "provenance de la bobine alimentée hors du tableau")
        # le texte de la note de Q9 n'est écrit qu'une fois (pas de morceau sur le folio voisin)
        self.assertEqual(tout.count("garage"), 1)

    def test_impression_meme_echelle(self):
        with self.ctx.expect_page() as fen:
            self.page.evaluate(
                """(f) => imprimerTableau("Essai", (eval(f))(), {}, { ...ET_IMPR_DEFAUT, garde: false, etiquettes: false,
                  nomenclature: false, synoptique: false, colonnes: "6", orientation: "mixte" })""",
                TABLEAU,
            )
        w = fen.value
        w.wait_for_selector("section svg", timeout=15000)
        echelles = w.evaluate("""() => [...document.querySelectorAll("section.sch svg, section.schp svg")].map(s => {
              const vb = s.getAttribute("viewBox").split(" ").map(Number); return s.getBoundingClientRect().width / vb[2]; })""")
        self.assertGreater(len(echelles), 1)
        for e in echelles:
            self.assertAlmostEqual(e, echelles[0], delta=0.01, msg="tous les folios à la même échelle : %s" % echelles)

    def test_impression_toutes_en_paysage(self):
        """« toutes en paysage » : feuille par défaut couchée (Edge l'utilise sur une imprimante) et chaque folio,
        en-tête compris, aussi large que la feuille"""
        with self.ctx.expect_page() as fen:
            self.page.evaluate(
                """(f) => imprimerTableau("Essai", (eval(f))(), {}, { ...ET_IMPR_DEFAUT, garde: false, etiquettes: false,
                  nomenclature: false, synoptique: false, colonnes: "auto", orientation: "paysage" })""",
                TABLEAU,
            )
        w = fen.value
        w.wait_for_selector("section svg", timeout=15000)
        self.assertIn("@page{size:A4 landscape", w.content())
        r = w.evaluate("""() => [...document.querySelectorAll("section svg")].map(s => {
              const e = s.closest("section").querySelector(".sch-entete");
              return { mm: s.getBoundingClientRect().width / (96 / 25.4), ligne: e.getBoundingClientRect().width / (96 / 25.4) / 277,
                       titre: parseFloat(getComputedStyle(e.querySelector("b")).fontSize),
                       sch: s.closest("section").className }; })""")
        self.assertTrue(r)
        for f in r:
            self.assertEqual(f["sch"], "sch", r)
            self.assertAlmostEqual(f["mm"], 277, delta=1.5, msg="folio aussi large que la feuille : %s" % r)
            self.assertGreater(f["ligne"], 0.97, "en-tête d'un bord à l'autre : %s" % r)
            self.assertGreater(f["titre"], 13, "en-tête à taille fixe (10,5 pt), pas rapetissé avec le schéma : %s" % r)

    def test_tout_en_paysage_avec_page_de_garde(self):
        """Edge (imprimante) met toutes les feuilles dans le sens de la première : « tout en paysage » couche aussi la
        page de garde, les étiquettes et la nomenclature"""
        with self.ctx.expect_page() as fen:
            self.page.evaluate(
                """(f) => imprimerTableau("Essai", (eval(f))(), {}, { ...ET_IMPR_DEFAUT, garde: true, etiquettes: true,
                  nomenclature: true, synoptique: false, colonnes: "auto", orientation: "paysage" })""",
                TABLEAU,
            )
        w = fen.value
        w.wait_for_selector("section svg", timeout=15000)
        self.assertIn("@page{size:A4 landscape", w.content())
        sens = w.evaluate("""() => [...document.querySelectorAll("section")].map(s => s.className.split(" ")[0])""")
        self.assertTrue(sens and all(x in ("pay", "sch") for x in sens), sens)
        self.assertNotIn("Attention", w.inner_text(".aide"))
        # mixte : le mélange est signalé
        with self.ctx.expect_page() as fen:
            self.page.evaluate(
                """(f) => imprimerTableau("Essai", (eval(f))(), {}, { ...ET_IMPR_DEFAUT, garde: true, etiquettes: false,
                  nomenclature: false, synoptique: false, colonnes: "auto", orientation: "mixte" })""",
                TABLEAU,
            )
        w = fen.value
        w.wait_for_selector("section svg", timeout=15000)
        self.assertIn("Attention", w.inner_text(".aide"))

    def test_creer_le_pdf(self):
        """bouton « Créer le PDF » : le PDF garde le sens de chaque feuille (garde en portrait, schéma en paysage)"""
        import glob
        import os
        import tempfile

        from outils import api

        exe = os.environ.get("BATIDEVIS_NAVIGATEUR_PDF") or next(
            iter(glob.glob("/opt/pw-browsers/chromium_headless_shell-*/*/chrome-headless-shell")), None
        )
        if not exe:
            self.skipTest("pas de navigateur pour fabriquer le PDF")
        os.environ["BATIDEVIS_NAVIGATEUR_PDF"] = exe
        with self.ctx.expect_page() as fen:
            self.page.evaluate(
                """(f) => imprimerTableau("Essai", (eval(f))(), {}, { ...ET_IMPR_DEFAUT, garde: true, etiquettes: false,
                  nomenclature: false, synoptique: false, colonnes: "auto", orientation: "mixte" })""",
                TABLEAU,
            )
        w = fen.value
        w.wait_for_selector("section svg", timeout=15000)
        self.assertTrue(w.locator("text=Créer le PDF").count())
        chemin = os.path.join(tempfile.mkdtemp(), "tableau.pdf")
        api("POST", "/api/tableau/pdf", {"html": w.evaluate("() => window.__pagePdf"), "nom": "Essai", "chemin": chemin})
        import pypdf

        pages = [(round(p.mediabox.width), round(p.mediabox.height)) for p in pypdf.PdfReader(chemin).pages]
        self.assertEqual(pages[0], (595, 842), "page de garde en portrait : %s" % pages)
        self.assertIn((842, 595), pages[1:], "schéma en paysage : %s" % pages)
        # le bouton, avec la proposition d'ouvrir le PDF (la fenêtre « Enregistrer » est remplacée par un chemin)
        import json

        chemin2 = os.path.join(os.path.dirname(chemin), "bouton.pdf")

        def ajouter_chemin(route):
            corps = json.loads(route.request.post_data or "{}")
            corps["chemin"] = chemin2
            route.continue_(post_data=json.dumps(corps))

        self.page.route("**/api/tableau/pdf", ajouter_chemin)
        w.locator("button", has_text="Créer le PDF").click()
        w.locator("text=Ouvrir le PDF").wait_for(timeout=60000)
        self.assertTrue(os.path.getsize(chemin2) > 1000)
        if os.environ.get("CAPTURE"):
            w.screenshot(path=os.environ["CAPTURE"])

    def test_prise_modulaire_2_5_modules(self):
        r = self.page.evaluate("""() => {
          const d = etVide(), m = { genre: "disj", rep: "Q1" };
          d.rangees = [{ modules: [m] }];
          etAppliquerChoix(d, m, "autre|prise");
          const l1 = m.largeur, p = m.picto;
          etAppliquerChoix(d, m, "autre|contacteur");
          const l2 = m.largeur || null;
          etAppliquerChoix(d, m, "autre|prise");
          d.rangees[0].modules.push({ genre: "disj", rep: "Q2", texte: "Éclairage" });
          const f = etSchemaSvg(d, "Essai", {});
          return { l1, p, l2, svg: [].concat(f).length };
        }""")
        self.assertEqual(r["l1"], 2.5)
        self.assertEqual(r["p"], "prise")
        self.assertIsNone(r["l2"], "revient à la largeur par défaut en changeant d'appareil")
        self.assertGreater(r["svg"], 0)

    def test_transformateur(self):
        """appareil « Transformateur » (liste Autre) : son symbole (deux cercles), repère T ; la prise modulaire n'a aucun symbole
        à lui (prise modulaire) est le rectangle avec son nom, pas un disjoncteur"""
        r = self.page.evaluate("""() => {
          const d = etVide(), t = { genre: "disj", rep: "Q1" }, p = { genre: "disj", rep: "Q2", texte: "Prise" };
          d.rangees = [{ modules: [{ genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", largeur: 2 }, t, p] }];
          t.parent = "ID1"; p.parent = "ID1";
          etAppliquerChoix(d, t, "autre|transformateur");
          etAppliquerChoix(d, p, "autre|prise");
          const svg = [].concat(etSchemaSvg(d, "Essai", {})).map(f => f.outerHTML || String(f)).join("");
          return { rep: t.rep, sym: etSymboleSchema(t), symP: etSymboleSchema(p), r10: (svg.match(/r="10"/g) || []).length };
        }""")
        self.assertEqual(r["sym"], "transformateur")
        self.assertTrue(r["rep"].startswith("T"), r)
        self.assertEqual(r["symP"], "fil", "prise modulaire : aucun symbole, le fil continue")
        self.assertGreaterEqual(r["r10"], 2, "les deux cercles du transformateur sont dessinés")

    def test_arrivee_horizontale_moins_haute(self):
        r = self.page.evaluate("""() => { const D = (o) => ({ genre: "disj", calibre: "10 A", courbe: "C", poles: "1P+N", ...o });
              const d = etVide();
              d.rangees = [{ modules: [
                { genre: "general", rep: "Q0", texte: "Général", calibre: "40 A", poles: "2P", largeur: 2 },
                { genre: "diff", rep: "ID1", calibre: "40 A", sens: "30 mA", type: "AC", largeur: 2, parent: "Q0" },
                D({ rep: "Q1", parent: "ID1", desc: "Séjour" }), D({ rep: "Q2", parent: "ID1", desc: "Cuisine" }) ] }];
              const h = s => +s.dataset.h;
              const v = etSchemaSvg(d, "E", {}, {})[0], hz = etSchemaSvg(d, "E", {}, { horizontal: true })[0];
              return [h(v), h(hz), hz.textContent.includes("Q0"), hz.textContent.includes("ID1")]; }""")
        self.assertLess(r[1], r[0] - 30, "l'arrivée à l'horizontale doit gagner de la hauteur : %s" % r)
        self.assertTrue(r[2] and r[3])

    def test_tout_le_circuit_par_le_contact(self):
        r = self.page.evaluate(
            """(f) => { const d = (eval(f))();
              const n = () => etSchemaSvg(d, "Essai", {}, {})[0].textContent.split("Sous-sol").length - 1;
              const avant = n();
              d.rangees[0].modules.find(m => m.rep === "KM1").seul_circuit = true;
              return [avant, n()]; }""",
            TABLEAU,
        )
        self.assertEqual(r[0], 1)
        self.assertEqual(r[1], 1, "« Sous-sol » écrit une fois, sous le contact")


if __name__ == "__main__":
    unittest.main()
