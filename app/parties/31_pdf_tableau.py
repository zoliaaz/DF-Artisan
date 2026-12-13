# ---------- PDF du dossier d'un tableau électrique (bouton « Créer le PDF » de la fenêtre d'impression) ----------
# La page est fabriquée par le navigateur (etiquettes.js, imprimerTableau) ; elle est renvoyée ici telle quelle et
# imprimée en PDF par Edge ou Chrome en arrière-plan : chaque feuille garde son sens (portrait ou paysage).


@route("POST", r"/api/tableau/pdf")
def r_tableau_pdf(c, corps, q):
    import re
    import subprocess
    import tempfile
    import shutil

    html = str(corps.get("html") or "")
    if "<section" not in html:
        raise ErreurUtilisateur("Rien à mettre dans le PDF.")
    params = params_courants(c)
    exe = navigateur_pdf(params)
    if not exe:
        raise ErreurUtilisateur(message_sans_navigateur_pdf())
    nom = re.sub(r'[\\/:*?"<>|]+', " ", str(corps.get("nom") or "Tableau")).strip() or "Tableau"
    gen = params.get("general", {})
    base = (gen.get("dossier_pdf") or "").strip().strip('"') or os.path.join(
        os.path.expanduser("~"), "Documents", "BatiDevis", "Devis"
    )
    dossier = gen.get("dernier_dossier_pdf_tableaux") or os.path.join(base, "Tableaux")
    sortie = os.path.join(dossier, nom + ".pdf")
    if corps.get("chemin"):  # (tests)
        sortie = str(corps["chemin"])
    elif gen.get("pdf_demander", True):
        choisi = fenetre_choix(
            {"titre": "Enregistrer le PDF", "types": [["PDF", "*.pdf"]], "enregistrer": True, "initial": sortie}
        )
        if not choisi:
            return {"annule": True}
        sortie = choisi if choisi.lower().endswith(".pdf") else choisi + ".pdf"
        ecrire_parametres(c, {"general": {"dernier_dossier_pdf_tableaux": os.path.dirname(sortie)}})
        c.commit()
    os.makedirs(os.path.dirname(sortie) or ".", exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="batidevis_tableau_")
    page = os.path.join(tmp, "tableau.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(html)
    profil = os.path.join(tmp, "profil")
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
        "file:///" + page.replace("\\", "/").lstrip("/"),
    ]
    if os.name != "nt" and hasattr(os, "geteuid") and os.geteuid() == 0:
        args.insert(1, "--no-sandbox")
    try:
        if os.path.exists(sortie):
            os.remove(sortie)
        subprocess.run(args, capture_output=True, timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except PermissionError:
        raise ErreurUtilisateur("Le PDF est ouvert dans un autre programme : fermez-le puis recommencez.")
    except subprocess.TimeoutExpired:
        raise ErreurUtilisateur("La création du PDF a pris trop de temps. En attendant, utilisez « Imprimer ».")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if not os.path.exists(sortie) or os.path.getsize(sortie) < 1000:
        raise ErreurUtilisateur("Le PDF n'a pas pu être créé. En attendant, utilisez « Imprimer ».")
    return {"chemin": sortie}
