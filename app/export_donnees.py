"""Export de toutes les données de DF artisan dans un classeur Excel (une feuille par sorte de données), au format
d'échange de DF artisan : le même classeur se réimporte (Paramètres > Général > Importer depuis Excel), et le modèle
d'import vide (classeur sans données) est fait ici aussi. Une personne qui vient d'un autre logiciel peut y recopier
ses données (ou les y faire convertir), colonne par colonne. Les feuilles « Entreprise », « Lots » et « Règlements »
sont seulement exportées. Le fichier est seulement écrit : rien n'est modifié dans DF artisan."""
import os
import re
import sys

_VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
if _VENDOR not in sys.path:
    sys.path.append(_VENDOR)

MARQUAGE = re.compile(r"\*\*|\[/?(u|i|grand|petit|centre|droite|gauche)\]|\[couleur=#[0-9a-fA-F]+\]|\[/couleur\]|\[taille=\d+\]|\[/taille\]")


def sans_marquage(t):
    """texte sans les mises en forme de DF artisan (**gras**, [u]…[/u]…)"""
    return MARQUAGE.sub("", str(t or ""))


def _colonnes(c, table):
    return [r[1] for r in c.execute("PRAGMA table_info(%s)" % table)]


def _feuille(wb, titre, entetes, lignes, largeurs=None):
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    ws = wb.create_sheet(titre[:31])
    ws.append(entetes)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="DDE6F5")
    for l in lignes:
        ws.append([("" if v is None else v) for v in l])
    ws.freeze_panes = "A2"
    if entetes:
        ws.auto_filter.ref = "A1:%s%d" % (get_column_letter(len(entetes)), max(1, ws.max_row))
    for i, e in enumerate(entetes, 1):
        larg = (largeurs or {}).get(e)
        if not larg:
            vus = [len(str(e))] + [min(60, max((len(x) for x in str(r[i - 1] or "").split("\n")), default=0)) for r in lignes[:300]]
            larg = min(60, max(vus) + 2)
        ws.column_dimensions[get_column_letter(i)].width = larg
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            if isinstance(cell.value, str) and "\n" in cell.value:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
    return ws


def _table(wb, c, titre, table, exclure=(), ordre="id"):
    cols = [x for x in _colonnes(c, table) if x not in exclure]
    lignes = [list(r) for r in c.execute("SELECT %s FROM %s ORDER BY %s" % (", ".join(cols), table, ordre))]
    _feuille(wb, titre, cols, lignes)
    return len(lignes)


# Format d'échange : feuilles importables, colonnes (titre en clair, clé, aide). Une colonne « (calculé) » est
# seulement exportée (pour information) : elle est ignorée à l'import. À l'import, les titres sont reconnus sans tenir
# compte des majuscules, des accents ni de la ponctuation, et la clé seule est reconnue aussi (ex. « ref »).
OUI_NON = "oui ou non (vide = non)"
FEUILLES = [
    (
        "Clients",
        "Un client par ligne. Reconnu à l'import par son code, sinon par son nom (ou sa société) et sa ville.",
        [
            ("Code", "code", "code client de DF artisan (laisser vide pour un nouveau client)"),
            ("Type", "type", "particulier ou professionnel"),
            ("Civilité", "civilite", "M., Mme…"),
            ("Nom", "nom", "nom de famille (ou nom du contact pour une société)"),
            ("Prénom", "prenom", ""),
            ("Société", "societe", "raison sociale pour un professionnel"),
            ("Adresse", "adresse", "rue (plusieurs lignes possibles)"),
            ("Code postal", "cp", ""),
            ("Ville", "ville", ""),
            ("Téléphone", "telephone", ""),
            ("Portable", "portable", ""),
            ("E-mail", "email", ""),
            ("SIREN", "siren", "9 chiffres (professionnel)"),
            ("TVA intracommunautaire", "tva_intra", "ex. FR12345678901"),
            ("Délai de paiement (jours)", "echeance_jours", "vide = celui des Paramètres"),
            ("Fin de mois", "echeance_fin_mois", OUI_NON),
            ("Prospect", "prospect", OUI_NON),
            ("Notes", "notes", ""),
        ],
    ),
    (
        "Contacts des clients",
        "Les contacts d'un client (chantier, gardien, comptabilité…), une ligne par contact.",
        [
            ("Client", "client", "code du client, ou son nom (ou sa société) tel qu'écrit dans la feuille Clients"),
            ("Civilité", "civilite", ""),
            ("Nom", "nom", ""),
            ("Fonction", "fonction", ""),
            ("Adresse", "adresse", ""),
            ("Code postal", "cp", ""),
            ("Ville", "ville", ""),
            ("Téléphone", "telephone", ""),
            ("Portable", "portable", ""),
            ("E-mail", "email", ""),
            ("Notes", "notes", ""),
        ],
    ),
    (
        "Articles",
        "Fournitures, une par ligne. Reconnu à l'import par sa référence (obligatoire, unique).",
        [
            ("Référence", "ref", "obligatoire, unique"),
            ("Désignation", "designation", "obligatoire"),
            ("Unité", "unite", "u, m, ml, m², h, ens…"),
            ("Prix tarif HT", "prix_tarif", "prix public du fournisseur"),
            ("Remise %", "remise", "remise du fournisseur, en %"),
            ("Prix d'achat HT", "prix_achat", "prix payé"),
            ("Frais généraux", "frais_generaux", "coefficient (ex. 1,1)"),
            ("Coefficient de marge", "coef_marge", "ex. 1,3"),
            ("Prix de vente HT", "prix_vente", ""),
            ("TVA %", "tva", "ex. 20 ; 10 ; 5,5"),
            ("EAN", "ean", "code-barres"),
            ("Fournisseur", "fournisseur", ""),
            ("Famille", "famille", ""),
            ("Mot-clé", "mot_cle", ""),
            ("Catégorie", "categorie", "fourniture, sous_traitance ou materiel (vide = fourniture)"),
            ("Actif", "actif", "oui ou non (vide = oui)"),
            ("Notes", "notes", ""),
        ],
    ),
    (
        "Main d'oeuvre",
        "Les taux de main-d'œuvre. Reconnu à l'import par son code.",
        [
            ("Code", "code", "obligatoire, court (ex. MO, MOQ)"),
            ("Libellé", "libelle", "ex. Électricien"),
            ("Taux horaire HT", "taux", ""),
            ("Archivé", "archive", OUI_NON),
        ],
    ),
    (
        "Textes",
        "Textes types (conditions, descriptifs…). Reconnu à l'import par son titre.",
        [("Titre", "titre", "obligatoire"), ("Texte", "texte", ""), ("Famille", "famille", "")],
    ),
    (
        "Ouvrages",
        "Ouvrages (prestations composées), un par ligne ; leur composition est dans la feuille suivante. Reconnu à l'import "
        "par sa référence.",
        [
            ("Référence", "ref", "obligatoire, unique"),
            ("Désignation", "designation", "obligatoire"),
            ("Description", "description", "texte détaillé"),
            ("Unité", "unite", ""),
            ("TVA %", "tva", ""),
            ("Prix imposé HT", "prix_force", "vide = prix calculé d'après la composition"),
            ("Famille", "famille", ""),
            ("Mot-clé", "mot_cle", ""),
            ("Actif", "actif", "oui ou non (vide = oui)"),
            ("Complément DF artisan", "complement", "réservé à DF artisan (coefficients…) ; à laisser vide"),
            ("Prix de vente HT (calculé)", "prix", "seulement pour information"),
            ("Heures (calculé)", "heures", "seulement pour information"),
        ],
    ),
    (
        "Composition des ouvrages",
        "Ce qui compose chaque ouvrage, une ligne par élément, dans l'ordre.",
        [
            ("Ouvrage", "ouvrage", "référence de l'ouvrage"),
            ("Type", "type", "article, main d'oeuvre, ouvrage (sous-ouvrage) ou libre"),
            ("Article", "article", "référence de l'article (type article)"),
            ("Code main d'oeuvre", "code_mo", "code de la main-d'œuvre (type main d'oeuvre)"),
            ("Sous-ouvrage", "sous_ouvrage", "référence de l'ouvrage inclus (type ouvrage)"),
            ("Désignation", "designation", "pour un élément libre"),
            ("Quantité", "quantite", "heures pour la main-d'œuvre"),
            ("Prix unitaire HT", "prix_unitaire", "pour un élément libre"),
        ],
    ),
    (
        "Devis et factures",
        "Un document par ligne ; ses lignes sont dans la feuille suivante. Les factures et avoirs reprennent leur numéro et "
        "sont « importés » (émis, comme dans votre ancien logiciel, jamais envoyés à la plateforme). Un document déjà là "
        "(même type, même numéro) n'est jamais modifié.",
        [
            ("Type", "type", "devis, facture ou avoir"),
            ("Numéro", "numero", "obligatoire, ex. DE125, FA87"),
            ("Date", "date_doc", "jj/mm/aaaa"),
            ("Client", "client", "code du client, ou son nom (ou sa société) ; un client inconnu est créé"),
            ("Objet", "objet", ""),
            ("Référence", "ref_libre", "référence libre (bon de commande…)"),
            ("Interlocuteur", "interlocuteur", ""),
            ("Adresse du chantier", "chantier_adresse", ""),
            ("Statut", "statut", "devis : brouillon, envoyé, accepté, refusé ou annulé"),
            ("Genre de facture", "genre", "vide (facture), acompte ou situation"),
            ("Devis d'origine", "devis_origine", "facture : numéro du devis facturé ; avoir : numéro de la facture"),
            ("Date d'échéance", "date_echeance", "factures : date limite de paiement"),
            ("Autoliquidation", "autoliquidation", OUI_NON),
            ("Déjà réglé TTC", "regle", "factures : montant déjà payé (ignoré si la feuille Règlements détaille ceux de la facture)"),
            ("Acompte demandé %", "acompte_pct", "devis : acompte demandé à la commande"),
            ("Validité (jours)", "validite_jours", "devis"),
            ("Début des travaux", "debut_travaux", ""),
            ("Durée des travaux", "duree_intervention", ""),
            ("Date des travaux", "date_travaux", "factures : fin des travaux (début pour un acompte)"),
            ("Note d'en-tête", "note_entete", "texte au-dessus du tableau"),
            ("Conditions", "texte_conditions", "conditions de paiement…"),
            ("Texte libre", "texte_libre", "délais, durée, validité…"),
            ("Complément DF artisan", "complement", "réservé à DF artisan (échéancier, déductions, facture figée…) ; à laisser vide"),
            ("Total HT (calculé)", "total_ht", "seulement pour information (vérifié à l'import)"),
            ("Total TTC (calculé)", "total_ttc", "seulement pour information (vérifié à l'import)"),
        ],
    ),
    (
        "Lignes des documents",
        "Les lignes de chaque document, dans l'ordre : lots (titres), ouvrages, articles, textes.",
        [
            ("Document", "document", "numéro du document"),
            ("Type de ligne", "type", "lot, ouvrage, article ou texte"),
            ("Niveau", "niveau", "profondeur dans les lots : 0, 1 ou 2"),
            ("Option", "option", OUI_NON),
            ("Référence", "ref", "référence de l'ouvrage ou de l'article"),
            ("Désignation", "designation", "obligatoire"),
            ("Unité", "unite", ""),
            ("Quantité", "quantite", ""),
            ("Prix unitaire HT", "prix_unitaire", ""),
            ("TVA %", "tva", ""),
            ("Prix d'achat HT", "prix_achat", "pour l'analyse des marges"),
            ("Avancement %", "avancement", "factures de situation : avancement cumulé de la ligne"),
            ("Avancement précédent %", "avancement_prec", "factures de situation : avancement déjà facturé"),
            ("Prix imposé", "prix_impose", "ouvrage : oui si son prix a été saisi à la main (vide à l'import = oui)"),
            ("Détail DF artisan", "composition", "réservé à DF artisan (composition de l'ouvrage) ; à laisser vide"),
        ],
    ),
    (
        "Règlements",
        "Les paiements reçus, un par ligne, pour les factures importées. Une facture qui en a ici ignore sa colonne "
        "« Déjà réglé TTC ».",
        [
            ("Facture", "facture", "numéro de la facture"),
            ("Date", "date_reglement", "jj/mm/aaaa"),
            ("Montant TTC", "montant", "obligatoire"),
            ("Mode", "mode", "virement, cheque, especes, carte, autre"),
            ("Numéro", "numero", "n° de chèque, de remise…"),
            ("Notes", "notes", ""),
        ],
    ),
]
# (colonne « Complément DF artisan » des documents : ce qui n'a pas de colonne à soi, en JSON)
COMPLEMENT_DOC = (
    "statut",
    "mention_gratuit",
    "mention_tva_reduite",
    "tva_reduite_auto",
    "tva_defaut",
    "echeancier",
    "postes",
    "champs_libres",
    "temps_passe",
    "temps_devis",
    "trajets",
    "trajet_duree",
    "nature_operation",
    "tampon_paye",
    "emise_le",
    "cree_le",
    "client_fige",
    "rendu_fige",
)
CHAMPS_JSON = ("echeancier", "postes", "champs_libres", "client_fige", "rendu_fige", "coefs", "composition")


def _json_lu(v):
    import json

    if isinstance(v, str) and v[:1] in "[{":
        try:
            return json.loads(v)
        except ValueError:
            return v
    return v


def complement(d, champs):
    """JSON (une cellule Excel : 32 767 caractères au plus ; la facture figée est laissée de côté si trop longue)"""
    import json

    x = {k: _json_lu(d.get(k)) if k in CHAMPS_JSON else d.get(k) for k in champs}
    x = {k: v for k, v in x.items() if v not in (None, "", "[]", "{}", [], {})}
    t = json.dumps(x, ensure_ascii=False)
    if len(t) > 32000 and "rendu_fige" in x:
        rf = dict(x["rendu_fige"]) if isinstance(x["rendu_fige"], dict) else {}
        if isinstance(rf.get("entreprise"), dict):
            rf["entreprise"] = {k: v for k, v in rf["entreprise"].items() if k != "logo"}
        x["rendu_fige"] = rf
        t = json.dumps(x, ensure_ascii=False)
        if len(t) > 32000:
            del x["rendu_fige"]
            t = json.dumps(x, ensure_ascii=False)
    return t if x else ""
COLONNES = {nom: cols for nom, _, cols in FEUILLES}
TYPES_ELEMENT = {"article": "article", "main_oeuvre": "main d'oeuvre", "ouvrage": "ouvrage", "libre": "libre"}
TYPES_LIGNE = {"lot": "lot", "tache": "ouvrage", "ligne": "article", "texte": "texte"}


def _ecrire_format(wb, nom, lignes):
    """feuille du format d'échange : titres en clair (avec leur aide en commentaire)"""
    from openpyxl.comments import Comment
    from openpyxl.styles import Font

    cols = COLONNES[nom]
    ws = _feuille(wb, nom, [t for t, _, _ in cols], [[l.get(k) for _, k, _ in cols] for l in lignes])
    for cell, (_, _, aide) in zip(ws[1], cols):
        if aide:
            cell.comment = Comment(aide, "DF artisan")
        if "(calculé)" in str(cell.value):
            cell.font = Font(bold=True, italic=True, color="666666")
    return len(lignes)


def _lisez_moi(wb):
    ws = _feuille(wb, "Lisez-moi", ["Feuille", "Colonne", "Contenu"], [], {"Feuille": 26, "Colonne": 30, "Contenu": 90})
    ws.append(["Classeur au format d'échange de DF artisan : il se réimporte dans Paramètres > Général > Importer depuis Excel."])
    ws.append(["Pour venir d'un autre logiciel : recopiez vos données dans ces feuilles (ou faites-les convertir), une ligne par élément ; les feuilles inutiles peuvent rester vides."])
    ws.append(["Nombres : virgule ou point (12,50) ; dates : jj/mm/aaaa ; oui / non pour les cases. Les colonnes « (calculé) » sont ignorées à l'import."])
    for nom, desc, cols in FEUILLES:
        ws.append([nom, "", desc])
        for t, _, aide in cols:
            ws.append(["", t, aide])
    return ws


def modele_vide(chemin):
    """Le modèle d'import : les feuilles du format d'échange, sans données, et la feuille d'explications."""
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    _lisez_moi(wb)
    for nom, _, _ in FEUILLES:
        _ecrire_format(wb, nom, [])
    wb.save(chemin)


def _numero_doc(d):
    n = str(d.get("numero") or "")
    return n if n and not n.startswith("~") else "brouillon-%d" % d["id"]


def exporter(c, chemin, params, ouvrages):
    """Écrit le classeur ; renvoie le nombre de lignes de chaque feuille. `ouvrages` : liste avec les prix calculés."""
    from openpyxl import Workbook

    wb = Workbook()
    wb.remove(wb.active)
    n = {}
    _lisez_moi(wb)
    ent = {k: v for k, v in (params.get("entreprise") or {}).items() if k != "logo" and not isinstance(v, (dict, list))}
    _feuille(wb, "Entreprise", ["Champ", "Valeur"], [[k, v] for k, v in ent.items()], {"Champ": 26, "Valeur": 60})
    oui = lambda v: "oui" if v else ""
    clients = [dict(r) for r in c.execute("SELECT * FROM clients ORDER BY id")]
    for cl in clients:
        cl["echeance_fin_mois"] = oui(cl.get("echeance_fin_mois"))
        cl["prospect"] = oui(cl.get("prospect"))
    n["clients"] = _ecrire_format(wb, "Clients", clients)
    codes = {cl["id"]: cl.get("code") or (cl.get("societe") or ("%s %s" % (cl.get("nom") or "", cl.get("prenom") or "")).strip()) for cl in clients}
    contacts = [dict(r, client=codes.get(r["client_id"], "")) for r in c.execute("SELECT * FROM client_contacts ORDER BY client_id, position")]
    _ecrire_format(wb, "Contacts des clients", contacts)
    arts = [dict(r) for r in c.execute("SELECT * FROM articles ORDER BY designation COLLATE NOCASE")]
    for a in arts:
        a["actif"] = "non" if a.get("actif") == 0 else "oui"
    n["articles"] = _ecrire_format(wb, "Articles", arts)
    mo = [dict(t, archive=oui(t.get("archive"))) for t in (params.get("catalogue") or {}).get("main_oeuvre") or []]
    _ecrire_format(wb, "Main d'oeuvre", mo)
    if "textes_catalogue" in [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]:
        _ecrire_format(wb, "Textes", [dict(r) for r in c.execute("SELECT * FROM textes_catalogue ORDER BY titre COLLATE NOCASE")])
    # ouvrages : avec leur prix calculé (heures, prix HT), pour information
    coefs = {r[0]: {"coefs": r[1], "date_tarif": r[2]} for r in c.execute("SELECT id, coefs, date_tarif FROM ouvrages")}
    ouv = [
        dict(o, actif="non" if o.get("actif") == 0 else "oui", complement=complement(coefs.get(o.get("id"), {}), ("coefs", "date_tarif")))
        for o in ouvrages
    ]
    n["ouvrages"] = _ecrire_format(wb, "Ouvrages", ouv)
    refs = {r[0]: r[1] for r in c.execute("SELECT id, ref FROM ouvrages")}
    refa = {r[0]: r[1] for r in c.execute("SELECT id, ref FROM articles")}
    comp = []
    for r in c.execute("SELECT * FROM ouvrage_elements ORDER BY ouvrage_id, position"):
        r = dict(r)
        comp.append(
            {
                "ouvrage": refs.get(r["ouvrage_id"], ""),
                "type": TYPES_ELEMENT.get(r["type"], r["type"]),
                "article": refa.get(r["article_id"], "") if r.get("article_id") else "",
                "code_mo": r.get("code_mo") or "",
                "sous_ouvrage": refs.get(r["sous_ouvrage_id"], "") if r.get("sous_ouvrage_id") else "",
                "designation": r.get("designation"),
                "quantite": r.get("quantite"),
                "prix_unitaire": r.get("prix_unitaire"),
            }
        )
    _ecrire_format(wb, "Composition des ouvrages", comp)
    # devis, factures, avoirs : un document par ligne, avec le client, les totaux et (factures) ce qui est réglé
    regle = {r[0]: r[1] or 0 for r in c.execute("SELECT document_id, SUM(montant) FROM reglements GROUP BY document_id")}
    docs = [dict(r) for r in c.execute("SELECT * FROM documents WHERE type IN ('devis', 'facture', 'avoir') ORDER BY type DESC, date_doc, numero")]
    numeros = {d["id"]: _numero_doc(d) for d in docs}
    for d in docs:
        d["numero"] = numeros[d["id"]]
        d["client"] = codes.get(d.get("client_id"), "")
        d["devis_origine"] = numeros.get(d.get("origine_id"), "") if d.get("origine_id") else ""
        d["regle"] = round(regle.get(d["id"], 0), 2) if d["type"] == "facture" else ""
        d["autoliquidation"] = oui(d.get("autoliquidation"))
        # (déductions d'acomptes et de situations : par numéro, l'identifiant ne vaut que dans ce profil)
        postes = _json_lu(d.get("postes"))
        if isinstance(postes, list):
            for po in postes:
                for k in ("acompte_id", "situation_id"):
                    if isinstance(po, dict) and po.get(k):
                        po[k.replace("_id", "_numero")] = numeros.get(po.pop(k), "")
            d["postes"] = postes
        d["complement"] = complement(d, COMPLEMENT_DOC)
    n["devis"] = sum(1 for d in docs if d["type"] == "devis")
    n["factures"] = len(docs) - n["devis"]
    _ecrire_format(wb, "Devis et factures", docs)
    lignes = []
    for r in c.execute("SELECT * FROM document_lignes ORDER BY document_id, position"):
        r = dict(r)
        if r["document_id"] not in numeros:
            continue
        lignes.append(
            dict(
                r,
                document=numeros[r["document_id"]],
                type=TYPES_LIGNE.get(r.get("type"), r.get("type")),
                option=oui(r.get("option")),
                prix_impose=("oui" if r.get("prix_impose") else "non") if r.get("type") == "tache" else "",
                composition=r.get("composition") if r.get("composition") not in (None, "", "[]") else "",
            )
        )
    _ecrire_format(wb, "Lignes des documents", lignes)
    _table(wb, c, "Lots", "lots_catalogue")
    regs = [
        dict(r, facture=numeros.get(r["document_id"], ""))
        for r in c.execute("SELECT * FROM reglements ORDER BY date_reglement, id")
        if r["document_id"] in numeros
    ]
    n["reglements"] = _ecrire_format(wb, "Règlements", regs)
    wb.save(chemin)
    return n
