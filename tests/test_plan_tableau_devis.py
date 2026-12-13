"""Plan → tableau électrique et plan → devis, dans le navigateur, sur le plan d'essai (donnees/plan_essai.json :
2 armoires — TGBT et TD garage —, 7 circuits, 4 pièces).

Vérifie que le passage du plan au tableau donne un tableau par armoire, reliés, avec un disjoncteur par circuit
(repères Q… uniques, repris par le plan), rangés sous des différentiels 30 mA ; et que le passage au devis ajoute un
lot par plan, une partie par pièce, un ouvrage par genre d'appareil avec le bon nombre.
"""

import unittest
from collections import Counter

import navigateur
import outils
from navigateur import attendre


class PlanVersTableau(navigateur.TestNavigateur):
    def test_un_tableau_par_armoire(self):
        pl = navigateur.plan_essai()
        self.aller("plans", {"id": pl["id"], "etiquettes": True}, 2500)
        self.assertGreater(self.page.locator(".modale-boite table tr").count(), 7, "aperçu des circuits")
        self.valider_modale()
        d = attendre(
            lambda: (
                outils.api("GET", "/api/plans/%d" % pl["id"])["donnees"].get("etiquettes_armoires")
                and outils.api("GET", "/api/plans/%d" % pl["id"])["donnees"]
            ),
            message="le plan ne garde pas le lien vers ses tableaux",
        )
        ids = d["etiquettes_armoires"]
        self.assertEqual(len(ids), 2)
        tableaux = {k: outils.api("GET", "/api/plans/%d" % v) for k, v in ids.items()}
        tg, td = tableaux["T1"], tableaux["T2"]
        self.assertEqual(tg["genre"], "etiquettes")
        mods = lambda t: [m for r in t["donnees"]["rangees"] for m in r["modules"]]
        # TD garage alimenté par le TGBT, par un départ « Alim TD garage »
        arm = td["donnees"]["armoire"]
        self.assertEqual(arm["parent"], tg["id"])
        alim = [m for m in mods(tg) if m.get("rep") == arm["depart"]]
        self.assertEqual(len(alim), 1)
        self.assertIn("TD garage", alim[0].get("texte", ""))
        # un disjoncteur par circuit du plan, repères uniques, repris par le plan
        circuits = d["circuits"]
        departs = [
            m for t in (tg, td) for m in mods(t) if m.get("genre") == "disj" and not str(m.get("texte", "")).startswith("Alim")
        ]
        self.assertEqual(len(departs), len(circuits))
        reps = [m["rep"] for t in (tg, td) for m in mods(t) if m.get("genre") == "disj"]  # (ID1, ID2… : par tableau)
        self.assertEqual(len(reps), len(set(reps)), "repères en double : %s" % reps)
        self.assertEqual(
            sorted(c["rep"] for c in circuits), sorted(m["rep"] for m in departs), "le plan reprend les repères du tableau"
        )
        # sous des différentiels 30 mA, 8 départs au plus chacun
        for t in (tg, td):
            ms = mods(t)
            self.assertTrue(any(m.get("genre") == "diff" and "30" in str(m.get("sens", "")) for m in ms))
        # calibre et section d'après le circuit : plaque de cuisson 32 A en 6 mm²
        cuisson = [m for m in departs if m.get("picto") == "cuisson"]
        self.assertEqual(len(cuisson), 1)
        self.assertEqual(str(cuisson[0]["calibre"]).replace(" ", ""), "32A")

    def test_relancer_remplace(self):
        pl = navigateur.plan_essai()
        for _ in range(2):
            self.aller("plans", {"id": pl["id"], "etiquettes": True}, 2500)
            self.valider_modale()
            self.page.wait_for_timeout(500)
            if self.page.locator(".modale-boite .btn.principal").count():  # (confirmation « Remplacer… ? »)
                self.valider_modale()
            attendre(lambda: outils.api("GET", "/api/plans/%d" % pl["id"])["donnees"].get("etiquettes_armoires"))
            self.page.wait_for_timeout(800)
        lies = outils.api("GET", "/api/plans/%d" % pl["id"])["donnees"]["etiquettes_armoires"]
        groupe = outils.api("GET", "/api/plans/%d" % lies["T1"])["donnees"]["armoire"]["groupe"]
        n = sum(1 for t in outils.api("GET", "/api/plans?genre=etiquettes") if t.get("armoire_groupe") == groupe)
        self.assertEqual(n, 2, "relancer « → Tableau » doit remplacer les tableaux, pas en ajouter")


class PlanVersDevis(navigateur.TestNavigateur):
    def test_lot_par_piece(self):
        outils.entreprise_de_test()
        cl = outils.client_de_test()
        dv = outils.api("POST", "/api/documents", {"client_id": cl["id"]})
        ouv = {
            t: outils.api(
                "POST", "/api/ouvrages", {"ref": "TEST-" + t.upper(), "designation": "Pose " + t, "unite": "u", "elements": []}
            )["id"]
            for t in ("prise", "dcl")
        }
        outils.api(
            "PUT",
            "/api/parametres",
            {"plans": {"ouvrages_actif": True, "chantier_defaut": "neuf", "ouvrages_plan": {"neuf": ouv}}},
        )
        pl = navigateur.plan_essai(document_id=dv["id"], client_id=cl["id"])
        self.page.reload()
        self.page.wait_for_function("() => typeof aller === 'function' && !!PARAMS")
        self.aller("plans", {"id": pl["id"], "devis": True}, 2500)
        auto = self.page.locator(".modale-boite input[type=checkbox]")
        if auto.count() and auto.first.is_checked():  # (sans la colonne « sous moulure » : pas d'ouvrage pour elle)
            auto.first.uncheck()
            self.page.wait_for_timeout(300)
        self.valider_modale()
        doc = attendre(
            lambda: (lambda x: x if any(l["type"] == "lot" for l in x["lignes"]) else None)(
                outils.api("GET", "/api/documents/%d" % dv["id"])
            )
        )
        L = doc["lignes"]
        self.assertEqual(sum(1 for l in L if l["type"] == "lot" and l.get("niveau") == 0), 1, "un lot par plan")
        # quantités par pièce = nombre d'appareils du plan
        objets = navigateur.json.load(open(navigateur.os.path.join(navigateur.DONNEES, "plan_essai.json"), encoding="utf-8"))[
            "donnees"
        ]["objets"]
        attendu = Counter((o.get("piece"), o["type"]) for o in objets if o["type"] in ouv)
        trouve, piece = Counter(), None
        for l in L:
            if l["type"] == "lot" and l.get("niveau") == 1:
                piece = l["designation"]
            elif l["type"] != "lot" and str(l.get("designation", "")).strip("*").startswith("Pose "):
                trouve[(piece, l["designation"].strip("*")[5:])] += float(l.get("quantite") or 0)
        self.assertEqual({k: v for k, v in trouve.items()}, {k: float(v) for k, v in attendu.items()})


if __name__ == "__main__":
    unittest.main()
