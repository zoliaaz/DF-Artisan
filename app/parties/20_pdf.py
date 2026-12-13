# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


# ---------------------------------------------------------------------------
# PDF direct (sans passer par la fenêtre d'impression du navigateur) : Edge ou Chrome en arrière-plan
# ---------------------------------------------------------------------------
def navigateur_pdf(params):
    choix = (
        (params.get("general", {}).get("navigateur_pdf") or os.environ.get("BATIDEVIS_NAVIGATEUR_PDF") or "").strip().strip('"')
    )
    candidats = [choix] if choix else []
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            candidats += [
                os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
            ]
    candidats += [
        "/usr/bin/microsoft-edge",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/snap/bin/chromium",
    ]
    if os.name != "nt":  # Linux : où qu'il soit installé
        import shutil

        candidats += [
            shutil.which(n) for n in ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable", "microsoft-edge")
        ]
    for c in candidats:
        if c and os.path.isfile(c):
            return c
    return None


def message_sans_navigateur_pdf():
    if os.name == "nt":
        return "Microsoft Edge ou Google Chrome est introuvable : indiquez son emplacement dans Paramètres > Général."
    return (
        "Chromium (ou Google Chrome) est introuvable. Vous n'avez pas à utiliser DF artisan avec lui, mais Chromium "
        "est indispensable pour générer les PDF, dont les factures électroniques (Factur-X) : DF artisan s'en sert en "
        "arrière-plan, sans l'ouvrir. Installez-le (sudo apt install chromium) ou indiquez son emplacement dans Paramètres > Général."
    )


MODELE_NOM_PDF = "{{date_iso}} [{{numero}}] - {{client}} - {{objet}}"
CHAMPS_NOM_PDF = (
    ("date_iso", "date (2026-11-01, se range dans l'ordre)"),
    ("date", "date (01-11-2026)"),
    ("annee", "année"),
    ("mois", "mois"),
    ("numero", "n° du devis ou de la facture"),
    ("type", "Devis, Facture, Acompte, Situation, Avoir"),
    ("client", "client"),
    ("ville", "ville du client"),
    ("objet", "objet"),
    ("ref", "réf. libre"),
    ("devis", "n° du devis d'origine (factures)"),
)


def nom_fichier_pdf(d, client_nom, sans_prix=False, general=None):
    """Nom du fichier PDF d'un devis ou d'une facture, d'après le modèle des Paramètres (Général > PDF)."""
    fact = d.get("type") in TYPES_FACTURATION
    modele = str(((general or {}).get("modele_nom_facture" if fact else "modele_nom_devis")) or "").strip() or MODELE_NOM_PDF
    date = str(d.get("date_doc") or "")[:10]
    cl = d.get("client_fige") or d.get("client") or {}
    sorte = (
        "Avoir"
        if d.get("type") == "avoir"
        else {"acompte": "Acompte", "situation": "Situation"}.get(d.get("genre") or "", "Facture") if fact else "Devis"
    )
    vals = {
        "date_iso": date,
        "date": "-".join(reversed(date.split("-"))) if date else "",
        "annee": date[:4],
        "mois": date[5:7],
        "numero": d.get("numero") or "",
        "numero_seul": re.sub(r"^[^\d]*", "", d.get("numero") or ""),
        "type": sorte,
        "client": client_nom or "",
        "ville": (cl.get("ville") if isinstance(cl, dict) else "") or "",
        "objet": d.get("objet") or "",
        "ref": d.get("ref_libre") or "",
        "devis": ((d.get("devis_origine") or {}).get("numero") or ""),
    }
    brut = re.sub(r"\{\{\s*([a-z_]+)\s*\}\}", lambda m: str(vals.get(m.group(1), "")), modele)
    brut = re.sub(r'[\\/:*?"<>|\r\n\t]', " ", brut)
    brut = re.sub(r"\[\s*\]|\(\s*\)", " ", brut)  # crochets ou parenthèses vides (champ vide)
    brut = re.sub(r"(\s*-\s*)+(?=\s*-|$)", "", brut)  # séparateurs « - » qui ne séparent plus rien
    brut = re.sub(r"^\s*-\s*", "", brut)
    brut = re.sub(r"\s+", " ", brut).strip().strip(".")[:150].strip() or (sorte + " " + (d.get("numero") or ""))
    return brut + (" - suivi de chantier" if sans_prix else "") + ".pdf"


def fabriquer_pdf(c, d, params, exe, sortie, sans_prix=False):
    """Crée le PDF d'un devis ou d'une facture (navigateur en arrière-plan) ; facture validée : Factur-X.
    Rend (facturx_fait, facturx_erreur)."""
    import subprocess
    import tempfile

    did = d["id"]
    url = "http://127.0.0.1:%d/impression.html?id=%d&pdf=1%s" % (PORT, int(did), "&sans_prix=1" if sans_prix else "")
    if verrou_actif():  # (logiciel protégé par mot de passe : un laissez-passer d'une minute pour la page du PDF)
        url += "&jeton=" + jeton_temporaire()
    profil = tempfile.mkdtemp(prefix="batidevis_pdf_")
    args = [
        exe,
        "--headless",
        "--disable-gpu",
        "--no-first-run",
        "--no-default-browser-check",
        "--user-data-dir=" + profil,
        "--no-pdf-header-footer",
        "--print-to-pdf-no-header",
        "--virtual-time-budget=15000",
        "--run-all-compositor-stages-before-draw",
        "--print-to-pdf=" + sortie,
        url,
    ]
    if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0:
        args.insert(1, "--no-sandbox")
    try:
        if os.path.exists(sortie):
            os.remove(sortie)
        subprocess.run(args, capture_output=True, timeout=45, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except PermissionError:
        raise ErreurUtilisateur("Le PDF est ouvert dans un autre programme : fermez-le puis recommencez.")
    except subprocess.TimeoutExpired:
        raise ErreurUtilisateur("La création du PDF a pris trop de temps. En attendant, utilisez « Aperçu / Imprimer ».")
    finally:
        import shutil

        shutil.rmtree(profil, ignore_errors=True)
    if not os.path.exists(sortie) or os.path.getsize(sortie) < 1000:
        raise ErreurUtilisateur(
            "Le PDF n'a pas pu être créé avec %s. En attendant, utilisez « Aperçu / Imprimer »." % os.path.basename(exe)
        )
    facturx_fait = facturx_erreur = False
    if (
        d["type"] in TYPES_FACTURATION
        and d.get("emise_le")
        and d.get("origine") not in ("batifree", "import")
        and (params.get("facture") or {}).get("facturx", True)
        and not sans_prix
    ):
        # Factur-X : le PDF devient un PDF/A-3 qui contient les données de la facture (factur-x.xml)
        import facturx

        with open(sortie, "rb") as f:
            brut = f.read()
        ent = params_impression(c, d, params).get("entreprise") or {}
        titre = "%s %s" % ("Avoir" if d["type"] == "avoir" else "Facture", d["numero"])
        try:
            resultat = facturx.pdf_facturx(
                brut,
                xml_facturx(c, d["id"], params),
                titre=titre,
                auteur=ent.get("nom_commercial") or "",
                sujet="%s du %s - %s" % (titre, fmt_date(d["date_doc"]), d.get("client_nom") or ""),
                outil="DF artisan %s" % VERSION,
            )
            with open(sortie, "wb") as f:
                f.write(resultat)
            facturx_fait = True
        except Exception:
            # le PDF simple reste là ; le détail est noté pour comprendre
            journal_erreur("Factur-X : " + traceback.format_exc())
            facturx_erreur = True
    return facturx_fait, facturx_erreur


@route("POST", r"/api/documents/(\d+)/pdf")
def r_document_pdf(c, corps, q, did):
    """Crée le PDF du devis dans le dossier des PDF (Paramètres), avec les mêmes marges et pages que l'aperçu."""
    params = params_courants(c)
    exe = navigateur_pdf(params)
    if not exe:
        raise ErreurUtilisateur(message_sans_navigateur_pdf())
    d = document_complet(c, int(did))
    fact = d["type"] in TYPES_FACTURATION
    dossier = (params.get("general", {}).get("dossier_pdf_factures" if fact else "dossier_pdf") or "").strip().strip(
        '"'
    ) or os.path.join(os.path.expanduser("~"), "Documents", "BatiDevis", "Factures" if fact else "Devis")
    cle_dernier = "dernier_dossier_pdf_factures" if fact else "dernier_dossier_pdf"
    os.makedirs(dossier, exist_ok=True)
    sans_prix = bool(corps.get("sans_prix"))
    sortie = os.path.join(
        dossier,
        nom_fichier_pdf(
            dict(d, numero="Brouillon") if fact and not d.get("emise_le") else d,
            d.get("client_nom"),
            sans_prix,
            params.get("general"),
        ),
    )
    if params.get("general", {}).get("pdf_demander", True):
        # « Enregistrer sous » : nom proposé, dans le dernier dossier utilisé
        dernier = params.get("general", {}).get(cle_dernier) or dossier
        choisi = fenetre_choix(
            {
                "titre": "Enregistrer le PDF",
                "types": [["PDF", "*.pdf"]],
                "enregistrer": True,
                "initial": os.path.join(dernier, os.path.basename(sortie)),
            }
        )
        if not choisi:
            return {"annule": True}
        sortie = choisi if choisi.lower().endswith(".pdf") else choisi + ".pdf"
        ecrire_parametres(c, {"general": {cle_dernier: os.path.dirname(sortie)}})
        c.commit()
    facturx_fait, facturx_erreur = fabriquer_pdf(c, d, params, exe, sortie, sans_prix)
    if corps.get("ouvrir", True):
        ouvrir_fichier(sortie)
    return {"chemin": sortie, "dossier": dossier, "facturx": facturx_fait, "facturx_erreur": facturx_erreur}
