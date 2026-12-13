# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
def ouvrir_fichier(chemin):
    """Ouvre un fichier avec le programme habituel (Windows : comme un double-clic ; Linux : xdg-open)."""
    try:
        if os.name == "nt":
            os.startfile(chemin)
        else:
            import subprocess

            subprocess.Popen(["xdg-open", chemin], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def nom_client(cl):
    if not cl:
        return ""
    if (cl.get("type") == "professionnel") and cl.get("societe"):
        return cl["societe"]
    morceaux = [cl.get("civilite") or "", cl.get("nom") or "", cl.get("prenom") or ""]
    nom = " ".join(m.strip() for m in morceaux if m and m.strip())
    return nom or (cl.get("societe") or "")


def ligne_client(c, client_id):
    if not client_id:
        return None
    r = c.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone()
    return dict(r) if r else None


CHAMPS_CLIENT = (
    "type",
    "civilite",
    "nom",
    "prenom",
    "societe",
    "adresse",
    "cp",
    "ville",
    "email",
    "telephone",
    "portable",
    "siren",
    "tva_intra",
    "notes",
    "code",
    "echeance_jours",
    "echeance_fin_mois",
    "adresse_fe",
)
CHAMPS_CONTACT = ("civilite", "nom", "fonction", "adresse", "cp", "ville", "telephone", "portable", "email", "notes")
CHAMPS_ARTICLE = (
    "ref",
    "designation",
    "unite",
    "prix_tarif",
    "remise",
    "prix_achat",
    "frais_generaux",
    "coef_marge",
    "prix_vente",
    "tva",
    "ean",
    "fournisseur",
    "actif",
    "notes",
    "famille",
    "mot_cle",
    "categorie",
)
CHAMPS_DOCUMENT = (
    "date_doc",
    "client_id",
    "objet",
    "chantier_adresse",
    "statut",
    "validite_jours",
    "acompte_pct",
    "autoliquidation",
    "mention_gratuit",
    "note_entete",
    "texte_conditions",
    "texte_libre",
    "echeancier",
    "debut_travaux",
    "duree_intervention",
    "modele_id",
    "mention_tva_reduite",
    "ref_libre",
    "interlocuteur",
    "temps_passe",
    "temps_devis",
    "trajets",
    "trajet_duree",
    "postes",
    "champs_libres",
    "date_echeance",
    "date_travaux",
    "nature_operation",
    "tva_reduite_auto",
    "tva_defaut",
)
CHAMPS_LIGNE = (
    "type",
    "designation",
    "unite",
    "quantite",
    "prix_unitaire",
    "tva",
    "prix_achat",
    "article_id",
    "ouvrage_id",
    "niveau",
    "option",
    "ref",
    "composition",
    "prix_impose",
    "ouvert",
    "replie",
    "verrouille",
    "avancement",
    "avancement_prec",
)
STATUTS_DOC = ("brouillon", "envoye", "accepte", "refuse", "annule")
CHAMPS_JSON = {"echeancier", "composition", "postes", "champs_libres"}
NB_CHAMPS_LIBRES = 5
NUMERIQUES = {
    "prix_tarif",
    "remise",
    "prix_achat",
    "frais_generaux",
    "coef_marge",
    "prix_vente",
    "tva",
    "quantite",
    "prix_unitaire",
    "acompte_pct",
    "prix_force",
    "temps_passe",
    "temps_devis",
    "trajets",
    "trajet_duree",
    "avancement",
    "avancement_prec",
}


def nettoyer(valeurs, champs):
    out = {}
    for k in champs:
        if k not in valeurs:
            continue
        v = valeurs[k]
        if k in CHAMPS_JSON:
            v = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else (v or None)
        elif k in NUMERIQUES and v is not None and v != "":
            v = float(dec(v))
        elif k in NUMERIQUES:
            v = (
                None
                if k
                in (
                    "prix_achat",
                    "prix_force",
                    "temps_passe",
                    "temps_devis",
                    "trajets",
                    "trajet_duree",
                    "avancement",
                    "avancement_prec",
                )
                else 0.0
            )
        elif isinstance(v, bool):
            v = 1 if v else 0
        elif isinstance(v, str):
            v = (
                v.strip()
                if k
                not in (
                    "designation",
                    "texte_conditions",
                    "texte_libre",
                    "note_entete",
                    "notes",
                    "adresse",
                    "chantier_adresse",
                    "description",
                )
                else v.rstrip()
            )
        out[k] = v
    return out
