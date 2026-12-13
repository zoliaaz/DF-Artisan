"""Import depuis Excel (Paramètres > Général > Importer depuis Excel) :
- un export de DF artisan, réimporté dans un profil vide, redonne les mêmes données (clients, articles, ouvrages et
  leur composition, main-d'œuvre, textes, devis, factures émises avec leur numéro et leurs totaux) ;
- réimporté dans le même profil, rien n'est ajouté en double ;
- un classeur « d'un autre logiciel » (titres sans accents, nombres à la française, dates jj/mm/aaaa) s'importe,
  avec ses erreurs signalées ligne par ligne ; l'aperçu n'écrit rien ;
- le modèle d'import vide s'enregistre.
"""

import os
import tempfile
import unittest

import outils
from outils import api

try:
    import openpyxl
except ImportError:  # (openpyxl est livré dans app/vendor, ajouté au chemin par le serveur)
    openpyxl = None


def nb(chemin):
    return len(api("GET", chemin))


IGNORES = {"id", "modifie_le", "maj_le", "origine", "verrouille", "position", "numero_interne"}


def _net(x):
    """sans les identifiants internes (propres à chaque profil) ni les dates de modification (ni la date de saisie d'un
    client ou d'un règlement : celle de l'import)"""
    if isinstance(x, dict):
        return {
            k: _net(
                {a: b for a, b in v.items() if a != "cree_le"}
                if k in ("client", "client_fige") and isinstance(v, dict)
                else (
                    [{a: b for a, b in r.items() if a != "cree_le"} for r in v]
                    if k == "reglements" and isinstance(v, list)
                    else v
                )
            )
            for k, v in x.items()
            if k not in IGNORES and not k.endswith("_id")
        }
    if isinstance(x, list):
        return [_net(v) for v in x]
    return x


def instantane():
    """toutes les données du profil actif, telles que l'application les montre"""
    out = {}
    for c in api("GET", "/api/clients"):
        out["client " + c["code"]] = api("GET", "/api/clients/%d" % c["id"])
    for a in api("GET", "/api/articles?limite=10000")["articles"]:
        out["article " + a["ref"]] = a
    for o in api("GET", "/api/ouvrages"):
        out["ouvrage " + o["ref"]] = api("GET", "/api/ouvrages/%d" % o["id"])
    for t in ("devis", "factures"):
        for x in api("GET", "/api/documents?type=" + t):
            d = api("GET", "/api/documents/%d" % x["id"])
            brouillon = d["numero"].startswith("~")
            if brouillon:  # (numéro provisoire : celui de la base)
                del d["numero"]
            out["%s %s" % (d["type"], "brouillon " + d["objet"] if brouillon else d["numero"])] = d
    out["main-d'oeuvre"] = api("GET", "/api/parametres")["catalogue"]["main_oeuvre"]
    out["textes"] = sorted(api("GET", "/api/textes"), key=lambda t: t["titre"])
    for k, v in out.items():  # (date d'ajout d'un client, d'un article, d'un ouvrage : celle de l'import)
        if isinstance(v, dict) and not k.startswith(("devis ", "facture ", "avoir ")):
            v.pop("cree_le", None)
    return {k: _net(v) for k, v in out.items()}


class ImportExcel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        outils.demarrer()
        global openpyxl
        if openpyxl is None:
            import openpyxl as o

            openpyxl = o
        cls.dossier = tempfile.mkdtemp(prefix="dfa-import-")

    def remplir(self):
        """un peu de tout dans le profil actif ; renvoie la facture émise"""
        outils.entreprise_de_test()
        cl = outils.client_de_test()
        api("PUT", "/api/clients/%d" % cl["id"], {"nom": "Dupont", "contacts": [{"nom": "Gardien", "telephone": "0600000000"}]})
        art = api(
            "POST",
            "/api/articles",
            {"ref": "PC16", "designation": "Prise 16 A", "unite": "u", "prix_achat": 3.2, "prix_vente": 6.5, "tva": 20},
        )
        api("PUT", "/api/parametres", {"catalogue": {"main_oeuvre": [{"code": "MO", "libelle": "Électricien", "taux": 48}]}})
        api("POST", "/api/textes", {"titre": "Garantie", "texte": "Matériel garanti 2 ans."})
        o = api("POST", "/api/ouvrages", {"ref": "O-PC", "designation": "Pose d'une prise", "unite": "u", "tva": 20})
        oid = o["id"] if isinstance(o, dict) and "id" in o else o
        api(
            "PUT",
            "/api/ouvrages/%d" % oid,
            {
                "elements": [
                    {"type": "article", "article_id": art["id"], "quantite": 1},
                    {"type": "main_oeuvre", "code_mo": "MO", "quantite": 0.5},
                ]
            },
        )
        d = api("POST", "/api/documents", {"client_id": cl["id"]})
        lignes = [
            {"type": "lot", "designation": "Séjour", "niveau": 0},
            {
                "type": "ligne",
                "designation": "Prise 16 A",
                "ref": "PC16",
                "quantite": 4,
                "unite": "u",
                "prix_unitaire": 45,
                "tva": 20,
                "niveau": 1,
            },
            {"type": "texte", "designation": "**Matériel** garanti 2 ans"},
        ]
        d = api("PUT", "/api/documents/%d" % d["id"], {"objet": "Rénovation", "lignes": lignes, "_modifie_le": d["modifie_le"]})
        f = api("POST", "/api/factures", {"devis_id": d["id"]})
        if not f["lignes"]:
            f = api("PUT", "/api/documents/%d" % f["id"], {"lignes": lignes, "_modifie_le": f["modifie_le"]})
        f = api("POST", "/api/documents/%d/emettre" % f["id"], {})
        api(
            "POST", "/api/documents/%d/reglements" % f["id"], {"date_reglement": "2026-10-01", "montant": 100, "mode": "virement"}
        )
        return d, f

    def test_aller_retour_et_doublons(self):
        dv, fa = self.remplir()
        chemin = os.path.join(self.dossier, "export.xlsx")
        api("POST", "/api/export/donnees", {"chemin": chemin})
        # même profil : rien de nouveau
        r = api("POST", "/api/import/excel", {"chemin": chemin})
        nouveaux = {k: v["nouveaux"] for k, v in r["rapport"].items() if v["nouveaux"]}
        self.assertEqual(nouveaux, {}, "réimporté au même endroit, rien ne doit être ajouté : %s" % r["rapport"])
        self.assertEqual(r["nb_erreurs"], 0, r["erreurs"])
        # profil vide : les mêmes données
        p = api("POST", "/api/profils", {"nom": "Import Excel"})
        api("POST", "/api/profils/activer", {"id": p["nouveau"]})
        try:
            self.assertEqual(nb("/api/clients"), 0)
            # (« mettre à jour » : la main-d'œuvre par défaut du profil neuf prend le taux du classeur)
            apercu = api("POST", "/api/import/excel/analyse", {"chemin": chemin, "maj": True})
            self.assertEqual(nb("/api/clients"), 0, "l'aperçu n'écrit rien")
            r = api("POST", "/api/import/excel", {"chemin": chemin, "maj": True})
            self.assertEqual(r["rapport"], apercu["rapport"], "l'aperçu annonce exactement ce que fait l'import")
            self.assertEqual([e for e in r["erreurs"] if not e.get("avertissement")], [])
            cls = [c for c in api("GET", "/api/clients") if c["nom"] == "Dupont"]
            self.assertEqual(len(cls), 1)
            self.assertEqual(api("GET", "/api/clients/%d" % cls[0]["id"])["contacts"][0]["nom"], "Gardien")
            arts = api("GET", "/api/articles?q=PC16")["articles"]
            self.assertEqual(arts[0]["prix_vente"], 6.5)
            ouv = [o for o in api("GET", "/api/ouvrages") if o["ref"] == "O-PC"][0]
            comp = api("GET", "/api/ouvrages/%d" % ouv["id"])
            self.assertEqual(len(comp.get("elements") or comp.get("composition") or []), 2)
            mo = [t for t in api("GET", "/api/parametres")["catalogue"]["main_oeuvre"] if t["code"] == "MO"]
            self.assertEqual(mo[0]["taux"], 48)
            self.assertTrue(any(t["titre"] == "Garantie" for t in api("GET", "/api/textes")))
            facts = api("GET", "/api/documents?type=factures")
            f2 = [x for x in facts if x["numero"] == fa["numero"]]
            self.assertEqual(len(f2), 1, "la facture garde son numéro")
            f2 = api("GET", "/api/documents/%d" % f2[0]["id"])
            self.assertTrue(f2["emise_le"])
            self.assertEqual(f2["origine"], "import")
            self.assertEqual(f2["totaux"]["total_ttc"], fa["totaux"]["total_ttc"])
            self.assertEqual(round(sum(x["montant"] for x in f2.get("reglements") or []), 2), 100)
            d2 = [x for x in api("GET", "/api/documents?type=devis") if x["numero"] == dv["numero"]][0]
            d2 = api("GET", "/api/documents/%d" % d2["id"])
            self.assertEqual(d2["totaux"]["total_ht"], dv["totaux"]["total_ht"])
            self.assertIn(
                "**Matériel**", [l["designation"] for l in d2["lignes"] if l["type"] == "texte"][0], "mise en forme gardée"
            )
            self.assertEqual(f2["origine_id"], d2["id"], "la facture renvoie à son devis")
        finally:
            api("POST", "/api/profils/activer", {"id": "principal"})

    def test_aller_retour_a_l_identique(self):
        """profil d'essai (devis, acompte, situations, facture avec acompte déduit, règlements…) enrichi d'un avoir,
        d'un contact, d'un texte, d'une option, d'un sous-ouvrage et d'un élément libre : exporté puis importé dans un
        profil vide, tout est identique (hors identifiants internes et dates de modification)"""
        p = api("POST", "/api/profils", {"nom": "Essai aller-retour", "essai": True})
        api("POST", "/api/profils/activer", {"id": p["nouveau"]})
        try:
            cl = api("GET", "/api/clients/%d" % api("GET", "/api/clients")[0]["id"])
            api(
                "PUT",
                "/api/clients/%d" % cl["id"],
                {**cl, "contacts": [{"nom": "Gardien", "telephone": "0600000000", "notes": "clé"}]},
            )
            api("POST", "/api/textes", {"titre": "Garantie", "texte": "Matériel **garanti** 2 ans.", "famille": "Conditions"})
            ouvs = api("GET", "/api/ouvrages")
            o = api("POST", "/api/ouvrages", {"ref": "O-KIT", "designation": "Kit", "unite": "ens", "tva": 10})
            oid = o["id"] if isinstance(o, dict) and "id" in o else o
            api(
                "PUT",
                "/api/ouvrages/%d" % oid,
                {
                    "elements": [
                        {"type": "ouvrage", "sous_ouvrage_id": ouvs[0]["id"], "quantite": 2},
                        {"type": "libre", "designation": "Petites fournitures", "quantite": 1, "prix_unitaire": 7.5},
                    ]
                },
            )
            dv = [x for x in api("GET", "/api/documents?type=devis") if x["statut"] == "brouillon"][0]
            dv = api("GET", "/api/documents/%d" % dv["id"])
            lignes = dv["lignes"] + [
                {
                    "type": "ligne",
                    "designation": "Option : prise USB",
                    "quantite": 1,
                    "prix_unitaire": 30,
                    "tva": 20,
                    "option": True,
                }
            ]
            api(
                "PUT",
                "/api/documents/%d" % dv["id"],
                {"lignes": lignes, "note_entete": "Accès par la cour", "_modifie_le": dv["modifie_le"]},
            )
            fa = [x for x in api("GET", "/api/documents?type=factures") if x.get("emise_le") and x.get("genre") != "acompte"][0]
            av = api("POST", "/api/documents/%d/avoir" % fa["id"], {})
            api("POST", "/api/documents/%d/emettre" % av["id"], {})
            a = instantane()
            # (le jeu d'essai contient bien tout cela)
            self.assertTrue(any(k.startswith("avoir ") for k in a), sorted(a))
            self.assertTrue(any(x.get("contacts") for k, x in a.items() if k.startswith("client ")))
            self.assertTrue(any(x.get("postes") for k, x in a.items() if k.startswith("facture ")), "acompte déduit")
            self.assertTrue(any(l.get("avancement") for k, x in a.items() if k.startswith("facture ") for l in x["lignes"]))
            self.assertTrue(any(x.get("reglements") for k, x in a.items() if k.startswith("facture ")))
            self.assertTrue(any(l.get("option") for k, x in a.items() if k.startswith("devis ") for l in x["lignes"]))
            self.assertIn("ouvrage O-KIT", a)
            chemin = os.path.join(self.dossier, "identique.xlsx")
            api("POST", "/api/export/donnees", {"chemin": chemin})
            q = api("POST", "/api/profils", {"nom": "Vide aller-retour"})
            api("POST", "/api/profils/activer", {"id": q["nouveau"]})
            r = api("POST", "/api/import/excel", {"chemin": chemin, "maj": True})
            self.assertEqual(r["erreurs"], [])
            b = instantane()
            self.maxDiff = None
            self.assertEqual(sorted(a), sorted(b))
            for k in a:
                self.assertEqual(a[k], b[k], k)
        finally:
            api("POST", "/api/profils/activer", {"id": "principal"})

    def test_autre_logiciel(self):
        outils.entreprise_de_test()
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        ws = wb.create_sheet("ARTICLES")
        ws.append(["reference", "Designation", "Prix d'achat HT", "PRIX DE VENTE HT", "tva %", "unite"])
        ws.append(["X-CAB", "Câble 3G2,5", "0,85", "1,90 €", "20", "m"])
        ws.append(["", "Sans référence", "1", "2", "20", "u"])
        ws.append(["X-BAD", "Prix illisible", "abc", "2", "20", "u"])
        ws = wb.create_sheet("Devis et factures")
        ws.append(["Type", "Numero", "Date", "Client", "Objet", "Total TTC (calculé)"])
        ws.append(["facture", "ANC-0042", "15/09/2025", "Martin Paul", "Ancienne facture", "120"])
        ws = wb.create_sheet("Lignes des documents")
        ws.append(["Document", "Type de ligne", "Designation", "Quantite", "Prix unitaire HT", "TVA %"])
        ws.append(["ANC-0042", "article", "Câble 3G2,5", "50", "2", "20"])
        chemin = os.path.join(self.dossier, "autre.xlsx")
        wb.save(chemin)
        avant = len(api("GET", "/api/articles?q=X-CAB")["articles"])
        r = api("POST", "/api/import/excel/analyse", {"chemin": chemin})
        self.assertEqual(len(api("GET", "/api/articles?q=X-CAB")["articles"]), avant)
        self.assertEqual(r["rapport"]["Articles"]["nouveaux"], 1)
        self.assertEqual(r["rapport"]["Articles"]["erreurs"], 2)
        self.assertEqual(sorted(e["ligne"] for e in r["erreurs"] if e["feuille"] == "Articles"), [3, 4])
        r = api("POST", "/api/import/excel", {"chemin": chemin})
        a = api("GET", "/api/articles?q=X-CAB")["articles"][0]
        self.assertEqual((a["prix_achat"], a["prix_vente"], a["unite"]), (0.85, 1.9, "m"))
        f = [x for x in api("GET", "/api/documents?type=factures") if x["numero"] == "ANC-0042"][0]
        f = api("GET", "/api/documents/%d" % f["id"])
        self.assertEqual(f["date_doc"], "2025-09-15")
        self.assertEqual(f["totaux"]["total_ttc"], 120.0)
        self.assertTrue(f["emise_le"])
        self.assertTrue(any(c["nom"] == "Martin Paul" for c in api("GET", "/api/clients")), "client inconnu créé")

    def test_importer_quand_meme(self):
        """désignation vide : ligne ignorée, sauf si elle est cochée « importer quand même » (alors la composition
        des ouvrages qui l'utilisent la retrouve)"""
        wb = openpyxl.Workbook()
        wb.remove(wb.active)
        ws = wb.create_sheet("Articles")
        ws.append(["Référence", "Désignation", "Prix de vente HT"])
        ws.append(["QM-1", "", "4"])
        ws.append(["QM-2", "Gaine", "1"])
        ws = wb.create_sheet("Ouvrages")
        ws.append(["Référence", "Désignation"])
        ws.append(["QM-O", "Pose"])
        ws = wb.create_sheet("Composition des ouvrages")
        ws.append(["Ouvrage", "Type", "Article", "Quantité"])
        ws.append(["QM-O", "article", "QM-1", "2"])
        ws.append(["QM-O", "article", "QM-2", "3"])
        chemin = os.path.join(self.dossier, "quand_meme.xlsx")
        wb.save(chemin)
        r = api("POST", "/api/import/excel/analyse", {"chemin": chemin})
        e = [x for x in r["erreurs"] if x["feuille"] == "Articles"][0]
        self.assertEqual((e["ligne"], bool(e.get("force"))), (2, True))
        self.assertEqual(r["rapport"]["Articles"]["nouveaux"], 1)
        r = api("POST", "/api/import/excel", {"chemin": chemin, "forcer": [["Articles", 2]]})
        self.assertEqual(r["rapport"]["Articles"]["nouveaux"], 2)
        self.assertEqual([x for x in r["erreurs"] if not x.get("avertissement")], [])
        a = api("GET", "/api/articles?q=QM-1")["articles"][0]
        self.assertEqual(a["designation"], "QM-1")
        o = [x for x in api("GET", "/api/ouvrages") if x["ref"] == "QM-O"][0]
        els = api("GET", "/api/ouvrages/%d" % o["id"])["elements"]
        self.assertEqual([x["type"] for x in els], ["article", "article"])

    def test_modele_vide(self):
        chemin = os.path.join(self.dossier, "modele.xlsx")
        api("POST", "/api/import/excel/modele", {"chemin": chemin})
        wb = openpyxl.load_workbook(chemin)
        for f in (
            "Lisez-moi",
            "Clients",
            "Articles",
            "Main d'oeuvre",
            "Textes",
            "Ouvrages",
            "Composition des ouvrages",
            "Devis et factures",
            "Lignes des documents",
        ):
            self.assertIn(f, wb.sheetnames)
        self.assertEqual(wb["Articles"]["A1"].value, "Référence")


if __name__ == "__main__":
    unittest.main()
