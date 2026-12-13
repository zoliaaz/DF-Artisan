# -*- coding: utf-8 -*-
"""
Données du profil d'essai : une entreprise fictive avec des fournitures, des ouvrages, des clients,
des devis et des factures, pour essayer DF artisan sans toucher à vos vraies données.
Tout est imprimé avec « ESSAI » en travers.
"""

import datetime
import os

ENTREPRISE = {
    "forme": "EI",
    "nom_commercial": "Électricité Démo",
    "activite": "Installation électrique (entreprise fictive)",
    "dirigeant": "Jean Exemple",
    "adresse": "1 rue de l'Essai",
    "cp": "99100",
    "ville": "BOURG-L'ESSAI",
    "telephone": "05.00.00.00.00",
    "email": "contact@exemple.fr",
    "tva_intra": "FR00123456789",
    "siret": "12345678900011",
    "siren": "123456789",
    "rm": "123456789 RM 17",
    "iban": "FR76 0000 0000 0000 0000 0000 000",
    "bic": "EXEMFRPP",
    "assurance": "Assurance décennale (exemple) : Assureur Démo, contrat n° 000000.",
    "mention_forme": "*EI : Entreprise individuelle",
    "logo": "",
}

ARTICLES = [
    ("ESS-PC16", "Prise de courant 2P+T 16 A", "U", 4.20, 20),
    ("ESS-INT", "Interrupteur va-et-vient", "U", 3.80, 20),
    ("ESS-BOI", "Boîte d'encastrement simple", "U", 0.45, 20),
    ("ESS-CAB15", "Câble R2V 3G1,5", "m", 0.75, 20),
    ("ESS-CAB25", "Câble R2V 3G2,5", "m", 1.05, 20),
    ("ESS-DIS16", "Disjoncteur 16 A courbe C", "U", 9.80, 20),
    ("ESS-DIS20", "Disjoncteur 20 A courbe C", "U", 10.30, 20),
    ("ESS-ID40", "Interrupteur différentiel 40 A 30 mA type A", "U", 48.50, 20),
    ("ESS-TAB2", "Tableau 2 rangées 26 modules", "U", 62.00, 20),
    ("ESS-DCL", "Point de centre DCL avec douille", "U", 3.10, 20),
    ("ESS-SPOT", "Spot LED encastrable 6 W", "U", 12.40, 20),
    ("ESS-GAI", "Gaine ICTA 20 mm", "m", 0.32, 20),
    ("ESS-PEI", "Peigne d'alimentation", "U", 2.59, 20),
    ("ESS-VMC", "Bouche d'extraction VMC", "U", 8.90, 20),
    ("ESS-RJ45", "Prise RJ45 catégorie 6", "U", 7.60, 20),
]

# ouvrages : (réf, titre, description, unité, [(réf article, quantité)], heures)
OUVRAGES = [
    (
        "O-PC",
        "Prise de courant 16 A",
        "- fourniture et pose\n- raccordement au tableau",
        "U",
        [("ESS-PC16", 1), ("ESS-BOI", 1), ("ESS-CAB25", 8), ("ESS-GAI", 8)],
        0.75,
    ),
    (
        "O-PL",
        "Point lumineux en plafond",
        "- point de centre DCL\n- commande par interrupteur",
        "U",
        [("ESS-DCL", 1), ("ESS-INT", 1), ("ESS-BOI", 1), ("ESS-CAB15", 10), ("ESS-GAI", 10)],
        1.0,
    ),
    ("O-SPOT", "Spot LED encastré", "- fourniture et pose d'un spot 6 W", "U", [("ESS-SPOT", 1), ("ESS-CAB15", 3)], 0.4),
    (
        "O-CS",
        "Circuit spécialisé 20 A",
        "- protection au tableau\n- câblage 3G2,5",
        "U",
        [("ESS-DIS20", 1), ("ESS-CAB25", 15), ("ESS-GAI", 15), ("ESS-PC16", 1), ("ESS-BOI", 1)],
        1.5,
    ),
    (
        "O-TAB",
        "Remplacement du tableau électrique",
        "- tableau 2 rangées\n- différentiels et disjoncteurs\n- repérage des circuits",
        "FF",
        [("ESS-TAB2", 1), ("ESS-ID40", 2), ("ESS-DIS16", 6), ("ESS-DIS20", 3), ("ESS-PEI", 2)],
        6.0,
    ),
    (
        "O-RJ",
        "Prise réseau RJ45",
        "- câblage catégorie 6 jusqu'au coffret",
        "U",
        [("ESS-RJ45", 1), ("ESS-BOI", 1), ("ESS-GAI", 10)],
        0.75,
    ),
]

CLIENTS = [
    {
        "type": "particulier",
        "civilite": "Monsieur",
        "nom": "Martin",
        "prenom": "Paul",
        "adresse": "12 rue des Lilas",
        "cp": "12345",
        "ville": "VILLE-EXEMPLE",
        "email": "paul.martin@exemple.fr",
        "telephone": "06.00.00.00.01",
    },
    {
        "type": "particulier",
        "civilite": "Madame",
        "nom": "Durand",
        "prenom": "Sophie",
        "adresse": "5 impasse du Port",
        "cp": "99200",
        "ville": "PORT-IMAGINAIRE",
        "email": "s.durand@exemple.fr",
        "telephone": "06.00.00.00.02",
    },
    {
        "type": "professionnel",
        "societe": "SCI Les Mouettes (essai)",
        "civilite": "Monsieur",
        "nom": "Leroy",
        "adresse": "8 quai des Brumes",
        "cp": "99200",
        "ville": "PORT-IMAGINAIRE",
        "siren": "000000026",
        "tva_intra": "FR90000000026",
        "email": "gestion@exemple.fr",
    },
    {
        "type": "professionnel",
        "societe": "Bâti Essai Construction",
        "civilite": "Madame",
        "nom": "Petit",
        "adresse": "ZA des Charmilles",
        "cp": "99300",
        "ville": "SAINT-FICTIF",
        "siren": "000000018",
        "tva_intra": "FR66000000018",
        "email": "chantiers@exemple.fr",
    },
    {
        "type": "particulier",
        "civilite": "Monsieur et Madame",
        "nom": "Bernard",
        "adresse": "3 chemin des Vignes",
        "cp": "99400",
        "ville": "LES-VIGNES-SUR-RÊVE",
        "email": "bernard@exemple.fr",
    },
]


def remplir(S, c):
    """S : le module serveur (fonctions d'enregistrement). c : connexion à la base du profil d'essai."""
    S.ecrire_parametres(c, {"entreprise": ENTREPRISE})
    aujourdhui = datetime.date.today()
    jour = lambda n: (aujourdhui - datetime.timedelta(days=n)).isoformat()
    params = S.params_courants(c)
    # catalogue
    art = {}
    for ref, des, u, pa, tva in ARTICLES:
        aid = S.api_article_enregistrer(
            c,
            {
                "ref": ref,
                "designation": des,
                "unite": u,
                "prix_achat": pa,
                "coef_marge": 1.3,
                "frais_generaux": 1,
                "prix_vente": round(pa * 1.3, 2),
                "tva": tva,
                "fournisseur": "Grossiste Démo",
                "famille": "Essai",
                "categorie": "fourniture",
            },
        )
        art[ref] = aid if isinstance(aid, int) else aid["id"]
    code_mo = str(params.get("catalogue", {}).get("code_mo_defaut") or "")
    ouv = {}
    for ref, titre, desc, u, elements, heures in OUVRAGES:
        els = [{"type": "article", "article_id": art[r], "quantite": q} for r, q in elements]
        els.append({"type": "main_oeuvre", "code_mo": code_mo, "designation": "Main d'œuvre", "quantite": heures})
        ouv[ref] = S.api_ouvrage_enregistrer(
            c, {"ref": ref, "designation": titre, "description": desc, "unite": u, "tva": 10, "famille": "Essai", "elements": els}
        )
    taux = S.taux_horaire(c)
    clients = [S.api_client_enregistrer(c, dict(cl)) for cl in CLIENTS]
    clients = [x if isinstance(x, int) else x["id"] for x in clients]

    def tache(ref, q, tva=10, niveau=1):
        o = S.ouvrage_complet(c, ouv[ref], taux)
        return {
            "type": "tache",
            "ref": ref,
            "designation": "**%s**\n%s" % (o["designation"], o["description"]),
            "unite": o["unite"],
            "quantite": q,
            "prix_unitaire": o["prix"],
            "tva": tva,
            "ouvrage_id": o["id"],
            "composition": o["composition"],
            "niveau": niveau,
        }

    def devis(client, objet, lignes, statut="brouillon", date=0, **autres):
        d = S.api_document_creer(c, {"client_id": clients[client]}, params)
        v = {"objet": objet, "lignes": lignes, "statut": statut, "date_doc": jour(date)}
        v.update(autres)
        S.api_document_enregistrer(c, d, v)
        return d

    # (dans l'ordre des dates : les numéros se suivent)
    devis(4, "Ajout de prises extérieures", [tache("O-PC", 2, niveau=0)], statut="refuse", date=90)
    d4 = devis(
        3,
        "Sous-traitance : lot électricité maison neuve",
        [
            {"type": "lot", "designation": "Logement (x2)", "quantite": 2},
            tache("O-PC", 12, tva=20),
            tache("O-PL", 6, tva=20),
            tache("O-TAB", 1, tva=20),
        ],
        statut="accepte",
        date=60,
        autoliquidation=1,
    )
    d1 = devis(
        0,
        "Rénovation électrique du salon",
        [
            {"type": "lot", "designation": "Salon", "quantite": 1},
            tache("O-PC", 4),
            tache("O-PL", 2),
            tache("O-SPOT", 6),
            {"type": "lot", "designation": "Entrée", "quantite": 1},
            tache("O-PL", 1),
            tache("O-RJ", 1),
            {"type": "lot", "designation": "Option : prises réseau", "quantite": 1, "option": 1},
            tache("O-RJ", 2),
        ],
        statut="accepte",
        date=40,
        mention_tva_reduite=1,
    )
    devis(
        1,
        "Remplacement du tableau électrique",
        [tache("O-TAB", 1, niveau=0), tache("O-CS", 2, niveau=0)],
        statut="envoye",
        date=12,
        mention_tva_reduite=1,
    )
    devis(
        2,
        "Mise aux normes des parties communes",
        [
            {"type": "lot", "designation": "Hall", "quantite": 1},
            tache("O-PL", 4, tva=20),
            tache("O-SPOT", 8, tva=20),
            {"type": "lot", "designation": "Local technique", "quantite": 1},
            tache("O-CS", 1, tva=20),
        ],
        statut="brouillon",
        date=3,
    )

    # factures : acompte payé puis facture finale (acompte déduit), situations en autoliquidation, brouillon de dépannage
    def emettre(fid, date):
        S.api_document_enregistrer(
            c,
            fid,
            {
                "date_doc": jour(date),
                "date_travaux": jour(max(0, date - 1)),
                "date_echeance": (aujourdhui + datetime.timedelta(days=30 - date)).isoformat(),
            },
        )
        S.api_emettre(c, fid, params)

    a1 = S.api_facture_creer(c, {"devis_id": d1, "genre": "acompte", "pct": 30}, params)
    emettre(a1, 35)
    S.api_reglement(
        c, a1, {"date_reglement": jour(33), "montant": S.document_complet(c, a1)["totaux"]["total_ttc"], "mode": "virement"}
    )
    # gros chantier facturé par situations : 1re situation à 40 %, la 2e reste en brouillon
    s1 = S.api_facture_creer(c, {"devis_id": d4, "genre": "situation", "pct": 40}, params)
    emettre(s1, 30)
    S.api_reglement(
        c, s1, {"date_reglement": jour(25), "montant": S.document_complet(c, s1)["totaux"]["total_ttc"], "mode": "virement"}
    )
    f1 = S.api_facture_creer(c, {"devis_id": d1}, params)
    emettre(f1, 20)
    S.api_reglement(c, f1, {"date_reglement": jour(10), "montant": 200, "mode": "cheque", "notes": "chèque n° 0000123"})
    S.api_facture_creer(c, {"devis_id": d4, "genre": "situation", "pct": 75}, params)
    f3 = S.api_facture_creer(c, {"client_id": clients[1]}, params)
    S.api_document_enregistrer(
        c,
        f3,
        {
            "objet": "Dépannage : disjoncteur qui saute",
            "nature_operation": "services",
            "date_travaux": jour(1),
            "lignes": [
                {
                    "type": "ligne",
                    "designation": "Déplacement et recherche de panne",
                    "unite": "FF",
                    "quantite": 1,
                    "prix_unitaire": 65,
                    "tva": 10,
                },
                {
                    "type": "ligne",
                    "designation": "Disjoncteur 16 A courbe C",
                    "unite": "U",
                    "quantite": 1,
                    "prix_unitaire": 12.74,
                    "tva": 10,
                },
            ],
        },
    )
    # tableau de contrôle du schéma (module maison) : les montages particuliers déjà traités, à revoir après chaque
    # mise à jour (télérupteur, contacteur sur le disjoncteur de sa bobine, horloge et contacteur, MN et ses voyants,
    # arrêt d'urgence hors tableau, module sans étiquette…)
    try:
        chemin = os.path.join(os.path.dirname(os.path.abspath(__file__)), "essai_tableau.json")
        with open(chemin, encoding="utf-8") as f:
            donnees = f.read()
        c.execute(
            "INSERT INTO plans(nom, genre, donnees, cree_le, modifie_le) VALUES(?, 'etiquettes', ?, ?, ?)",
            ("Tableau de contrôle (montages du schéma)", donnees, aujourdhui.isoformat(), aujourdhui.isoformat()),
        )
        c.commit()
    except Exception:  # (base sans colonne « genre », fichier absent : le reste du profil est fait)
        pass
    return {"articles": len(ARTICLES), "ouvrages": len(OUVRAGES), "clients": len(CLIENTS), "devis": 5, "factures": 5}
