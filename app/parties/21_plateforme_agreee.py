# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Envoi des factures validées à la plateforme agréée, par e-mail (Paramètres > Plateforme agréée)
# Le mot de passe d'envoi (mot de passe d'application) reste dans ce PC, chiffré, et n'est jamais renvoyé à la page.
# ---------------------------------------------------------------------------
ENVOIS_APRES = threading.local()
ENVOIS_APRES.ids = []
SERVEURS_SMTP = {
    "gmail": ("smtp.gmail.com", 587, "starttls"),  # (Outlook / Hotmail : OAuth obligatoire depuis 09/2024, pas pris en charge)
    "orange": ("smtp.orange.fr", 465, "ssl"),
    "free": ("smtp.free.fr", 465, "ssl"),
    "sfr": ("smtp.sfr.fr", 465, "ssl"),
    "laposte": ("smtp.laposte.net", 465, "ssl"),
}


def canal_pa(fp):
    return fp.get("envoi_pa_canal") if fp.get("envoi_pa_canal") in ("superpdp", "afnor") else "email"


def config_afnor(fp):
    """Réglages de l'API AFNOR XP Z12-013 (adresses données par la plateforme agréée)."""
    return {
        "url_flux": fp.get("afnor_url_flux") or "",
        "url_annuaire": fp.get("afnor_url_annuaire") or "",
        "url_jeton": fp.get("afnor_url_jeton") or "",
        "client_id": fp.get("afnor_client_id") or "",
        "organisation": fp.get("afnor_organisation") or "",
    }


def secret_afnor():
    sec = db.lire_securite()
    if not sec.get("afnor_secret") or not sec.get("cle_envoi"):
        return ""
    try:
        return securite.dechiffrer_octets(bytes.fromhex(sec["cle_envoi"]), bytes.fromhex(sec["afnor_secret"])).decode("utf-8")
    except Exception:
        return ""


def mode_envoi_pa(params):
    fp = params.get("facture") or {}
    pret = (
        (fp.get("superpdp_client_id") or "").strip()
        if canal_pa(fp) == "superpdp"
        else (
            (fp.get("afnor_url_flux") or "").strip() and (fp.get("afnor_client_id") or "").strip()
            if canal_pa(fp) == "afnor"
            else fp.get("envoi_pa_adresse")
        )
    )
    return fp.get("envoi_pa_mode") if fp.get("envoi_pa_mode") in ("manuel", "auto") and pret else "non"


def secret_superpdp():
    sec = db.lire_securite()
    if not sec.get("superpdp_secret") or not sec.get("cle_envoi"):
        return ""
    try:
        return securite.dechiffrer_octets(bytes.fromhex(sec["cle_envoi"]), bytes.fromhex(sec["superpdp_secret"])).decode("utf-8")
    except Exception:
        return ""


def reglages_smtp(fp):
    fournisseur = fp.get("smtp_fournisseur") or "gmail"
    hote, port, secu = SERVEURS_SMTP.get(
        fournisseur, (fp.get("smtp_serveur") or "", int(fp.get("smtp_port") or 587), fp.get("smtp_securite") or "starttls")
    )
    return {
        "hote": hote,
        "port": int(port),
        "securite": secu,
        "utilisateur": (fp.get("smtp_utilisateur") or "").strip(),
        "expediteur": (fp.get("smtp_expediteur") or fp.get("smtp_utilisateur") or "").strip(),
    }


def mdp_smtp():
    sec = db.lire_securite()
    if not sec.get("smtp_mdp") or not sec.get("cle_envoi"):
        return ""
    try:
        return securite.dechiffrer_octets(bytes.fromhex(sec["cle_envoi"]), bytes.fromhex(sec["smtp_mdp"])).decode("utf-8")
    except Exception:
        return ""


def envoyer_email(r, mdp, destinataires, sujet, texte, pieces=(), copie=None):
    import smtplib
    import ssl
    from email.message import EmailMessage
    from email.utils import formatdate, make_msgid

    if not r["hote"] or not r["utilisateur"]:
        raise ErreurUtilisateur("Envoi par e-mail : indiquez l'adresse d'envoi (Paramètres > Plateforme agréée).")
    if not mdp:
        raise ErreurUtilisateur("Envoi par e-mail : enregistrez le mot de passe d'application (Paramètres > Plateforme agréée).")
    m = EmailMessage()
    m["From"], m["To"], m["Subject"] = r["expediteur"], ", ".join(destinataires), sujet
    if copie:
        m["Cc"] = copie
    m["Date"], m["Message-ID"] = formatdate(localtime=True), make_msgid(domain=(r["expediteur"].split("@")[-1] or "df-artisan"))
    m.set_content(texte)
    for nom, octets in pieces:
        m.add_attachment(octets, maintype="application", subtype="pdf", filename=nom)
    ctx = ssl.create_default_context()
    try:
        if r["securite"] == "ssl":
            serveur = smtplib.SMTP_SSL(r["hote"], r["port"], context=ctx, timeout=30)
        else:
            serveur = smtplib.SMTP(r["hote"], r["port"], timeout=30)
            serveur.ehlo()
            serveur.starttls(context=ctx)  # (jamais d'envoi en clair : la connexion est chiffrée avant le mot de passe)
            serveur.ehlo()
        with serveur:
            serveur.login(r["utilisateur"], mdp)
            serveur.send_message(m)
    except smtplib.SMTPAuthenticationError:
        raise ErreurUtilisateur("Envoi par e-mail refusé : adresse ou mot de passe d'application incorrect.")
    except (smtplib.SMTPException, OSError) as e:
        raise ErreurUtilisateur("Envoi par e-mail impossible (%s:%s) : %s" % (r["hote"], r["port"], e))


def pdf_facturx_octets(c, d, params):
    """(nom du fichier, octets) du PDF Factur-X d'une facture validée, fait dans un dossier temporaire."""
    import tempfile

    exe = navigateur_pdf(params)
    if not exe:
        raise ErreurUtilisateur(message_sans_navigateur_pdf())
    dossier = tempfile.mkdtemp(prefix="dfartisan_envoi_")
    nom = nom_fichier_pdf(d, d.get("client_nom"), False, params.get("general"))
    chemin = os.path.join(dossier, nom)
    try:
        facturx_fait, _ = fabriquer_pdf(c, d, params, exe, chemin)
        if not facturx_fait:
            raise ErreurUtilisateur("Le PDF Factur-X n'a pas pu être fait.")
        with open(chemin, "rb") as f:
            return nom, f.read()
    finally:
        shutil.rmtree(dossier, ignore_errors=True)


@route("POST", r"/api/documents/(\d+)/controle-superpdp")
def r_document_controle_superpdp(c, corps, q, did):
    """Contrôle du PDF Factur-X par le validateur de SUPER PDP (sans envoyer la facture) : règles en échec."""
    d = document_complet(c, int(did))
    if d["type"] not in TYPES_FACTURATION or not d.get("emise_le"):
        raise ErreurUtilisateur("Le contrôle se fait sur une facture (ou un avoir) validée.")
    nom, octets = pdf_facturx_octets(c, d, params_courants(c))
    try:
        rep = superpdp.valider(octets, nom)
    except superpdp.ErreurSuperPdp as e:
        raise ErreurUtilisateur(str(e))
    rapports = rep.get("data") or []
    r = rapports[0] if rapports else {}
    erreurs = []
    for sr in r.get("subreports") or []:
        for m in sr.get("failures") or []:
            erreurs.append(
                {
                    "validateur": sr.get("validator") or "",
                    "message": m.get("message") or m.get("raw") or "",
                    "endroit": m.get("location") or "",
                }
            )
    return {
        "valide": bool(r.get("is_valid")),
        "format": r.get("format") or "",
        "niveau": r.get("conformance_level") or "",
        "erreur": r.get("error") or "",
        "erreurs": erreurs,
        "controles": sum(int(sr.get("checks_count") or 0) for sr in r.get("subreports") or []),
    }


def envoyer_facture_pa(did):
    """Crée le PDF Factur-X de la facture et l'envoie à l'adresse de réception de la plateforme agréée.
    Le résultat est noté sur la facture (envoyée le…, ou l'erreur)."""
    c = connexion()
    try:
        params = params_courants(c)
        fp = params.get("facture") or {}
        d = document_complet(c, int(did))
        try:
            if d["type"] not in TYPES_FACTURATION or not d.get("emise_le"):
                raise ErreurUtilisateur("Seule une facture (ou un avoir) validée s'envoie à la plateforme.")
            api_pa = canal_pa(fp) == "superpdp"
            api_afnor = canal_pa(fp) == "afnor"
            if api_pa and not (fp.get("superpdp_client_id") or "").strip():
                raise ErreurUtilisateur("Indiquez l'identifiant de l'application SUPER PDP (Paramètres > Plateforme agréée).")
            cl_pa = d.get("client_fige") or d.get("client") or {}
            if api_pa and cl_pa.get("type") != "professionnel" and (d.get("nature_operation") or "mixte") == "mixte":
                raise ErreurUtilisateur(
                    "SUPER PDP ne prend pas les factures « opération mixte » pour un particulier : "
                    "la facture doit être soit une prestation de services, soit une livraison de biens."
                )
            if not api_pa and not api_afnor and not fp.get("envoi_pa_adresse"):
                raise ErreurUtilisateur(
                    "Indiquez l'adresse de réception de la plateforme agréée (Paramètres > Plateforme agréée)."
                )
            nom, octets = pdf_facturx_octets(c, d, params)
            if api_afnor:  # API AFNOR XP Z12-013 (non testée avec une vraie plateforme)
                try:
                    rep = afnor.envoyer(config_afnor(fp), secret_afnor(), octets, nom, d["numero"])
                except afnor.ErreurAfnor as e:
                    raise ErreurUtilisateur(str(e))
                ref = str((rep or {}).get("flowId") or "")
                c.execute(
                    "UPDATE documents SET envoi_pa_etat='ok', envoi_pa_le=?, envoi_pa_message=?, envoi_pa_ref=?, envoi_pa_statut=?, envoi_pa_encaisse=NULL WHERE id=?",
                    (
                        maintenant(),
                        "déposée par l'API AFNOR" + (" (flux %s)" % ref if ref else ""),
                        ref or d["numero"],
                        "Déposée (accusé de réception en attente)",
                        int(did),
                    ),
                )
                c.commit()
                return
            if api_pa:
                try:
                    rep = superpdp.envoyer(fp["superpdp_client_id"].strip(), secret_superpdp(), octets, d["numero"])
                except superpdp.ErreurSuperPdp as e:
                    raise ErreurUtilisateur(str(e))
                ref = str(rep.get("id") or "")
                evts = [e for e in (rep.get("events") or []) if isinstance(e, dict)]
                statut = (
                    superpdp.libelle_statut(evts[-1].get("status_code"), evts[-1].get("status_text"))
                    if evts
                    else "Déposée (contrôle en cours)"
                )
                c.execute(
                    "UPDATE documents SET envoi_pa_etat='ok', envoi_pa_le=?, envoi_pa_message=?, envoi_pa_ref=?, envoi_pa_statut=?, envoi_pa_encaisse=NULL WHERE id=?",
                    (maintenant(), "déposée sur SUPER PDP" + (" (n° %s)" % ref if ref else ""), ref or None, statut, int(did)),
                )
                c.commit()
                encaissement_superpdp(c, int(did))  # déjà payée à l'émission : « Encaissée » tout de suite
                c.commit()
                return
            ent = (params.get("entreprise") or {}).get("nom_commercial") or ""
            sorte = "Avoir" if d["type"] == "avoir" else "Facture"
            r = reglages_smtp(fp)
            envoyer_email(
                r,
                mdp_smtp(),
                [fp["envoi_pa_adresse"].strip()],
                "%s %s - %s" % (sorte, d["numero"], ent),
                "%s %s du %s - %s\nMontant TTC : %s\n\nEnvoyé par DF artisan."
                % (
                    sorte,
                    d["numero"],
                    fmt_date(d["date_doc"]),
                    d.get("client_nom") or "",
                    format_euros(d["totaux"]["total_ttc"]),
                ),
                [(nom, octets)],
                copie=r["expediteur"] if fp.get("envoi_pa_copie") else None,
            )
            c.execute(
                "UPDATE documents SET envoi_pa_etat='ok', envoi_pa_le=?, envoi_pa_message=? WHERE id=?",
                (maintenant(), "envoyée à " + fp["envoi_pa_adresse"].strip(), int(did)),
            )
        except ErreurUtilisateur as e:
            c.execute("UPDATE documents SET envoi_pa_etat='erreur', envoi_pa_message=? WHERE id=?", (str(e), int(did)))
        except Exception as e:
            journal_erreur("Envoi plateforme : " + traceback.format_exc())
            c.execute("UPDATE documents SET envoi_pa_etat='erreur', envoi_pa_message=? WHERE id=?", ("Erreur : %s" % e, int(did)))
        c.commit()
    finally:
        c.close()


@route("GET", r"/api/envoi/etat")
def r_envoi_etat(c, corps, q):
    return {
        "mdp_defini": bool(mdp_smtp()),
        "superpdp_secret_defini": bool(secret_superpdp()),
        "afnor_secret_defini": bool(secret_afnor()),
        "serveurs": {k: list(v) for k, v in SERVEURS_SMTP.items()},
    }


def encaissement_superpdp(c, did, forcer=False):
    """Facture envoyée par l'API SUPER PDP et entièrement payée : statut « Encaissée » (fr:212), une seule fois.
    Une erreur n'empêche pas d'enregistrer le règlement : elle est notée dans le statut de la facture."""
    d = document_complet(c, did)
    if d["type"] != "facture" or not d.get("envoi_pa_ref") or (d.get("envoi_pa_encaisse") and not forcer):
        return False
    if canal_pa(params_courants(c).get("facture") or {}) != "superpdp":  # (API AFNOR : statut « Encaissée » pas encore géré)
        if forcer:
            raise ErreurUtilisateur("Le signalement « Encaissée » n'est fait que par l'API SUPER PDP pour l'instant.")
        return False
    if d.get("reste") is None or d["reste"] > 0.004 or not d.get("reglements"):
        if forcer:
            raise ErreurUtilisateur("La facture n'est pas entièrement payée.")
        return False
    fp = params_courants(c).get("facture") or {}
    try:
        superpdp.signaler_encaissee((fp.get("superpdp_client_id") or "").strip(), secret_superpdp(), d["envoi_pa_ref"])
    except superpdp.ErreurSuperPdp as e:
        c.execute("UPDATE documents SET envoi_pa_statut=? WHERE id=?", ("⚠ Encaissement non transmis à SUPER PDP : %s" % e, did))
        if forcer:
            raise ErreurUtilisateur(str(e))
        return False
    c.execute(
        "UPDATE documents SET envoi_pa_encaisse=?, envoi_pa_statut=? WHERE id=?",
        (maintenant(), "Encaissée (%s)" % fmt_date(maintenant()[:10]), did),
    )
    return True


@route("POST", r"/api/documents/(\d+)/encaissee-pa")
def r_document_encaissee_pa(c, corps, q, did):
    """Signaler (à nouveau) à SUPER PDP que la facture est encaissée."""
    encaissement_superpdp(c, int(did), forcer=True)
    c.commit()
    return document_complet(c, int(did))


@route("POST", r"/api/superpdp/recevoir")
def r_superpdp_recevoir(c, corps, q):
    """Factures reçues sur SUPER PDP depuis la dernière fois : enregistrées en PDF dans le dossier choisi
    (Paramètres > Plateforme agréée), pour que l'analyse du dossier des factures les lise comme les autres."""
    params = params_courants(c)
    fp = params.get("facture") or {}
    dossier = (fp.get("superpdp_reception_dossier") or "").strip().strip('"')
    if not dossier:
        raise ErreurUtilisateur(
            "Choisissez d'abord le dossier où enregistrer les factures reçues (Paramètres > Plateforme agréée)."
        )
    if not os.path.isdir(dossier):
        raise ErreurUtilisateur("Le dossier des factures reçues n'existe pas : %s" % dossier)
    cid, sec = (fp.get("superpdp_client_id") or "").strip(), secret_superpdp()
    # (rangé à part des paramètres : l'enregistrement de la page Paramètres ne le remet pas en arrière)
    ligne = c.execute("SELECT valeur FROM parametres WHERE cle='superpdp_dernier_recu'").fetchone()
    try:
        dernier = int(json.loads(ligne["valeur"])) if ligne else None
    except (TypeError, ValueError):
        dernier = None
    try:
        liste = superpdp.recues(cid, sec, dernier)
    except superpdp.ErreurSuperPdp as e:
        raise ErreurUtilisateur(str(e))
    faits = []
    for inv in liste:
        en = inv.get("en_invoice") or {}
        vendeur = en.get("seller") or {}
        nom_v = vendeur.get("name") or vendeur.get("trading_name") or vendeur.get("legal_registration_name") or "Fournisseur"
        num = en.get("number") or str(inv.get("id"))
        base = re.sub(r'[\\/:*?"<>|\r\n]+', " ", "%s - %s" % (nom_v, num)).strip()[:120] or str(inv.get("id"))
        chemin = os.path.join(dossier, base + ".pdf")
        n = 2
        while os.path.exists(chemin):
            chemin = os.path.join(dossier, "%s (%d).pdf" % (base, n))
            n += 1
        try:
            octets = superpdp.pdf_facture(cid, sec, inv["id"])
        except superpdp.ErreurSuperPdp as e:
            raise ErreurUtilisateur("%s (déjà enregistrées : %d)" % (e, len(faits)))
        with open(chemin, "wb") as f:
            f.write(octets)
        try:  # nom du fournisseur, n° et date lus dans le fichier Factur-X ; rangement dans le dossier de l'année
            from suivi import extract as _fx, service as _sv, db as _sdb

            if suivi_web.base_existe():
                suivi_web.base()  # (règle le début d'exercice de la comptabilité)
            fx = _fx.lire_facturx(chemin) or {}
            cible = dossier
            annees = _sv.dossiers_annees(dossier) if fx.get("date") else []
            if annees:  # dossier qui regroupe les années : « Année - Facture client et fournisseur » / « Facture fournisseur »
                ex = _sdb.exercice_de_mois(fx["date"][:7])
                mois_f = fx["date"][:7]

                def four_de(rep):  # sous-dossier des factures fournisseurs d'un dossier d'année
                    return next(
                        (
                            x
                            for x in sorted(os.listdir(rep))
                            if os.path.isdir(os.path.join(rep, x)) and "fournisseur" in x.lower() and "client" not in x.lower()
                        ),
                        None,
                    )

                def a_le_mois(rep):  # ce dossier d'année contient-il déjà le dossier du mois de la facture ?
                    sf = four_de(rep)
                    if not sf:
                        return False
                    base_f = os.path.join(rep, sf)
                    return any(
                        _sv.mois_du_dossier(os.path.join(base_f, x, "f.pdf")) == mois_f
                        for x in os.listdir(base_f)
                        if os.path.isdir(os.path.join(base_f, x))
                    )

                avec_an = [p for p, e in annees if e or re.search(r"\b20\d\d\b", os.path.basename(p))]
                # 1) celui qui a déjà le dossier du mois ; 2) l'exercice (« 2026-2027 ») ; 3) l'année seule (« 2026 - … »)
                rep_an = (
                    next((p for p in avec_an if a_le_mois(p)), None)
                    or next((p for p, e in annees if e == ex), None)
                    or next(
                        (
                            p
                            for p in avec_an
                            if not _sv.exercice_du_dossier(os.path.basename(p))
                            and re.search(r"\b%s\b" % mois_f[:4], os.path.basename(p))
                        ),
                        None,
                    )
                )
                if rep_an:
                    sous = four_de(rep_an)
                    cible = os.path.join(rep_an, sous or "Facture fournisseur")
                    os.makedirs(cible, exist_ok=True)
                    # sous-dossiers par mois (« 11 Novembre 2026 »…) : celui du mois de la facture, créé s'il manque
                    reps = [x for x in sorted(os.listdir(cible)) if os.path.isdir(os.path.join(cible, x))]
                    par_mois = {x: _sv.mois_du_dossier(os.path.join(cible, x, "f.pdf")) for x in reps}
                    deja = next((x for x, m in par_mois.items() if m == mois_f), None)
                    if deja:
                        cible = os.path.join(cible, deja)
                    elif any(par_mois.values()):
                        modele = next(x for x, m in par_mois.items() if m)  # même forme que les dossiers existants
                        nom_m = _sdb.MOIS_NOMS[int(mois_f[5:7]) - 1]
                        nom_m = nom_m.lower() if re.search(r"\b[a-zé]+\b", modele) and not re.search(r"[A-Z]", modele) else nom_m
                        rep_m = ("%s %s" % (mois_f[5:7], nom_m) if re.match(r"\d", modele) else nom_m) + (
                            " " + mois_f[:4] if re.search(r"20\d\d", modele) else ""
                        )
                        cible = os.path.join(cible, rep_m)
                        os.makedirs(cible, exist_ok=True)
            # nom du fichier selon le modèle choisi (Paramètres > Plateforme agréée), « {fournisseur} - {numero} » par défaut
            d_f = fx.get("date") or ""
            valeurs = {
                "fournisseur": fx.get("vendeur") or nom_v,
                "numero": fx.get("numero") or num,
                "date": d_f,
                "jour": d_f[8:10],
                "mois": d_f[5:7],
                "annee": d_f[:4],
                "ttc": ("%.2f" % fx["ttc"]).replace(".", ",") if fx.get("ttc") is not None else "",
            }
            modele_nom = (fp.get("superpdp_nom_fichier") or "").strip() or "{fournisseur} - {numero}"
            texte_nom = re.sub(r"\{(\w+)\}", lambda m: str(valeurs.get(m.group(1), m.group(0))), modele_nom)
            base2 = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|\r\n]+', " ", texte_nom)).strip(" .-")[:150] or base
            if cible != dossier or base2 != base:
                nouveau = os.path.join(cible, base2 + ".pdf")
                n = 2
                while os.path.exists(nouveau):
                    nouveau = os.path.join(cible, "%s (%d).pdf" % (base2, n))
                    n += 1
                os.replace(chemin, nouveau)
                chemin = nouveau
        except Exception:
            journal_erreur("Factures reçues : " + traceback.format_exc())
        faits.append(os.path.relpath(chemin, dossier))
        c.execute(
            "INSERT OR REPLACE INTO parametres(cle, valeur) VALUES ('superpdp_dernier_recu', ?)", (json.dumps(inv["id"]),)
        )  # (après chaque facture : une coupure ne fait rien perdre ni doubler)
        c.commit()
    return {"n": len(faits), "fichiers": faits, "dossier": dossier}


@route("POST", r"/api/superpdp/secret")
def r_superpdp_secret(c, corps, q):
    """Secret de l'application SUPER PDP : chiffré dans ce PC, jamais renvoyé à la page."""
    s = str(corps.get("secret") or "").strip()
    if not s:
        db.ecrire_securite(c, {"superpdp_secret": None})
        return {"defini": False}
    sec = db.lire_securite()
    cle = bytes.fromhex(sec["cle_envoi"]) if sec.get("cle_envoi") else _secrets.token_bytes(32)
    db.ecrire_securite(c, {"cle_envoi": cle.hex(), "superpdp_secret": securite.chiffrer_octets(cle, s.encode("utf-8")).hex()})
    return {"defini": True}


@route("POST", r"/api/superpdp/essai")
def r_superpdp_essai(c, corps, q):
    """Essai de connexion avec l'identifiant de la page (pas encore enregistré) et le secret enregistré."""
    try:
        s = superpdp.societe(str(corps.get("superpdp_client_id") or "").strip(), secret_superpdp())
    except superpdp.ErreurSuperPdp as e:
        raise ErreurUtilisateur(str(e))
    nom = s.get("formal_name") or s.get("name") or s.get("legal_name") or ""
    num = s.get("number") or s.get("siren") or s.get("siret") or ""
    return {"ok": True, "societe": ("%s %s" % (nom, ("(%s)" % num) if num else "")).strip() or "société reconnue"}


@route("POST", r"/api/documents/(\d+)/statut-pa")
def r_document_statut_pa(c, corps, q, did):
    """Dernier statut de la facture chez SUPER PDP (déposée, mise à disposition, approuvée, refusée…)."""
    d = document_complet(c, int(did))
    fp = params_courants(c).get("facture") or {}
    if not d.get("envoi_pa_ref"):
        raise ErreurUtilisateur("Cette facture n'a pas été envoyée par l'API de la plateforme.")
    if canal_pa(fp) == "afnor":
        texte = statut_afnor(fp, d)
        if texte:
            c.execute("UPDATE documents SET envoi_pa_statut=? WHERE id=?", (texte, int(did)))
            c.commit()
        return document_complet(c, int(did))
    try:
        code, lib, quand, raison = superpdp.dernier_statut(
            (fp.get("superpdp_client_id") or "").strip(), secret_superpdp(), d["envoi_pa_ref"]
        )
    except superpdp.ErreurSuperPdp as e:
        raise ErreurUtilisateur(str(e))
    if lib:
        texte = lib + (" (%s)" % fmt_date(str(quand)[:10]) if quand else "") + (" — " + raison if raison else "")
        c.execute(
            "UPDATE documents SET envoi_pa_statut=? WHERE id=?",
            (("⚠ " if code in superpdp.STATUTS_ERREUR else "") + texte, int(did)),
        )
        if code == "fr:212" and not d.get(
            "envoi_pa_encaisse"
        ):  # encaissement signalé ailleurs (site SUPER PDP) : pas de second envoi
            c.execute("UPDATE documents SET envoi_pa_encaisse=? WHERE id=?", (str(quand or maintenant()), int(did)))
        c.commit()
    return document_complet(c, int(did))


@route("POST", r"/api/envoi/mot-de-passe")
def r_envoi_mdp(c, corps, q):
    """Mot de passe d'application de l'adresse d'envoi : chiffré dans ce PC, jamais renvoyé à la page."""
    mdp = str(corps.get("mot_de_passe") or "").strip()
    if not mdp:
        db.ecrire_securite(c, {"smtp_mdp": None})
        return {"mdp_defini": False}
    sec = db.lire_securite()
    cle = bytes.fromhex(sec["cle_envoi"]) if sec.get("cle_envoi") else _secrets.token_bytes(32)
    db.ecrire_securite(c, {"cle_envoi": cle.hex(), "smtp_mdp": securite.chiffrer_octets(cle, mdp.encode("utf-8")).hex()})
    return {"mdp_defini": True}


@route("POST", r"/api/envoi/essai")
def r_envoi_essai(c, corps, q):
    """E-mail d'essai à sa propre adresse, avec les paramètres de la page (pas encore enregistrés)."""
    r = reglages_smtp(corps)
    envoyer_email(
        r,
        mdp_smtp(),
        [r["expediteur"]],
        "Essai d'envoi - DF artisan",
        "Cet e-mail d'essai confirme que DF artisan peut envoyer vos factures depuis %s.\n\n"
        "Adresse de la plateforme agréée : %s" % (r["expediteur"], corps.get("envoi_pa_adresse") or "(pas encore indiquée)"),
    )
    return {"ok": True, "a": r["expediteur"]}


@route("POST", r"/api/documents/(\d+)/envoyer-pa")
def r_document_envoyer_pa(c, corps, q, did):
    """Envoi (ou nouvel envoi) à la plateforme agréée, à la demande : on attend le résultat."""
    c.execute("UPDATE documents SET envoi_pa_etat='en_cours', envoi_pa_message=NULL WHERE id=?", (int(did),))
    c.commit()
    envoyer_facture_pa(int(did))
    d = document_complet(c, int(did))
    if d.get("envoi_pa_etat") == "erreur":
        raise ErreurUtilisateur(d.get("envoi_pa_message") or "Envoi impossible.")
    return d


@route("POST", r"/api/export/donnees")
def r_export_donnees(c, corps, q):
    """Toutes les données dans un classeur Excel (Paramètres > Général > Exporter les données)."""
    import datetime as _dt
    import export_donnees

    chemin = str(corps.get("chemin") or "").strip()
    if not chemin:
        docs = os.path.join(os.path.expanduser("~"), "Documents")
        nom = "DF artisan - données %s.xlsx" % _dt.date.today().isoformat()
        chemin = fenetre_choix(
            {
                "titre": "Exporter les données de DF artisan",
                "types": [["Classeur Excel", "*.xlsx"]],
                "initial": os.path.join(docs if os.path.isdir(docs) else os.path.expanduser("~"), nom),
                "enregistrer": True,
                "ext": ".xlsx",
            }
        )
        if not chemin:
            return {"annule": True}
    if not chemin.lower().endswith(".xlsx"):
        chemin += ".xlsx"
    params = params_courants(c)
    try:
        n = export_donnees.exporter(c, chemin, params, api_ouvrages_liste(c, "", taux_horaire(c)))
    except PermissionError:
        raise ErreurUtilisateur("Impossible d'écrire %s (fichier ouvert dans Excel ?)." % chemin)
    return {"chemin": chemin, "nombres": n}


@route("POST", r"/api/fichier/ouvrir")
def r_fichier_ouvrir(c, corps, q):
    """Ouvre un classeur exporté par DF artisan."""
    chemin = str(corps.get("chemin") or "")
    if not chemin.lower().endswith(".xlsx") or not os.path.isfile(chemin):
        raise ErreurUtilisateur("Fichier introuvable : %s" % chemin)
    ouvrir_fichier(chemin)
    return {"ok": True}


@route("POST", r"/api/pdf/ouvrir")
def r_pdf_ouvrir(c, corps, q):
    """Ouvre un PDF qui vient d'être créé (Paramètres : « demander s'il faut l'ouvrir »)."""
    chemin = str(corps.get("chemin") or "")
    if not chemin.lower().endswith(".pdf") or not os.path.isfile(chemin):
        raise ErreurUtilisateur("PDF introuvable : %s" % chemin)
    ouvrir_fichier(chemin)
    return {"ok": True}


@route("POST", r"/api/sauvegarde")
def r_sauvegarde(c, corps, q):
    # « Enregistrer une copie dans… » : un dossier choisi (clé USB, OneDrive…)
    if corps.get("dossier"):
        try:
            return {"ok": True, "fichier": db.sauvegarder("copie", corps["dossier"])}
        except OSError as e:
            raise ErreurUtilisateur("Impossible d'écrire dans ce dossier : %s" % e)
    chemin = db.sauvegarder("manuelle")
    copie = db.copier_vers(params_courants(c).get("general", {}).get("dossier_copie"))
    return {"ok": True, "fichier": chemin, "copie": copie}


def infos_sauvegarde(chemin):
    """Ce que contient une sauvegarde (pour la reconnaître) ; None si ce n'est pas une base DF artisan."""
    try:
        s = sqlite3.connect(pathlib.Path(os.path.abspath(chemin)).as_uri() + "?mode=ro", uri=True)
        try:
            tables = {r[0] for r in s.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not {"documents", "parametres", "clients"} <= tables:
                return None
            n_devis = s.execute("SELECT COUNT(*) FROM documents WHERE type='devis'").fetchone()[0]
            n_clients = s.execute("SELECT COUNT(*) FROM clients").fetchone()[0]
            dernier = s.execute("SELECT MAX(modifie_le) FROM documents").fetchone()[0] or ""
            cols = {r[1] for r in s.execute("PRAGMA table_info(documents)")}
            factures = (
                [
                    r[0]
                    for r in s.execute("SELECT numero FROM documents WHERE type IN ('facture', 'avoir') AND emise_le IS NOT NULL")
                ]
                if "emise_le" in cols
                else []
            )
            return {"devis": n_devis, "clients": n_clients, "dernier_devis": dernier, "factures": factures}
        finally:
            s.close()
    except Exception:
        return None


@route("GET", r"/api/sauvegardes")
def r_sauvegardes(c, corps, q):
    """Sauvegardes du dossier « sauvegardes » (les plus récentes d'abord)."""
    out = []
    d = db.DOSSIER_SAUVEGARDES
    if os.path.isdir(d):
        for f in sorted(os.listdir(d), reverse=True):
            if not (f.startswith("batidevis_") and f.endswith(".db")):
                continue
            p = os.path.join(d, f)
            m = re.match(r"batidevis_(\d{4}-\d{2}-\d{2})_(\d{2})(\d{2})(\d{2})_(.*)\.db$", f)
            ps = os.path.join(d, "suivi_" + f[len("batidevis_") :])  # le suivi sauvegardé au même moment
            out.append(
                {
                    "chemin": p,
                    "nom": f,
                    "taille": os.path.getsize(p),
                    "chiffree": securite.est_chiffre(p),
                    "suivi": ps if os.path.isfile(ps) else None,
                    "date": "%s %s:%s" % (m.group(1), m.group(2), m.group(3)) if m else "",
                    "motif": m.group(5) if m else "",
                }
            )
    return {"dossier": d, "sauvegardes": out}


@route("POST", r"/api/sauvegardes/infos")
def r_sauvegarde_infos(c, corps, q):
    chemin = corps.get("chemin") or ""
    if os.path.isfile(chemin) and securite.est_chiffre(chemin):
        try:
            lisible, tmp = fichier_lisible(chemin, corps.get("secret"))
        except ErreurUtilisateur as e:
            return {"chiffre": True, "message": str(e).replace("CHIFFRE: ", "")}
        try:
            infos = infos_sauvegarde(lisible)
        finally:
            os.remove(lisible)
        if infos:
            infos["chiffree"] = True
    else:
        infos = infos_sauvegarde(chemin)
    if not infos:
        if est_sauvegarde_suivi(chemin, corps.get("secret")):
            return {"suivi_seul": True}
        raise ErreurUtilisateur("Ce fichier n'est pas une sauvegarde de DF artisan.")
    # factures validées depuis cette sauvegarde : elles disparaîtraient et leurs numéros seraient redonnés
    dans = set(infos.pop("factures"))
    infos["factures_perdues"] = [
        r["numero"]
        for r in c.execute(
            "SELECT numero FROM documents WHERE type IN ('facture', 'avoir') AND emise_le IS NOT NULL AND COALESCE(origine, '') NOT IN ('batifree', 'import') "
            "ORDER BY date_doc, numero"
        )
        if r["numero"] not in dans
    ]
    return infos


@route("POST", r"/api/sauvegardes/restaurer")
def r_sauvegarde_restaurer(c, corps, q):
    """Remplace toutes les données par celles d'une sauvegarde (une sauvegarde de l'état actuel est faite avant)."""
    chemin = corps.get("chemin") or ""
    if not os.path.isfile(chemin):
        raise ErreurUtilisateur("Ce fichier n'est pas une sauvegarde de DF artisan.")
    if os.path.abspath(chemin) == os.path.abspath(db.CHEMIN_DB):
        raise ErreurUtilisateur("C'est le fichier des données actuelles.")
    # (sauvegarde chiffrée : déchiffrée à part, avec la clé de ce PC ou le mot de passe / code donné)
    sec_avant = db.lire_securite()
    lisible, tmp = fichier_lisible(chemin, corps.get("secret"))
    try:
        if not infos_sauvegarde(lisible):
            raise ErreurUtilisateur("Ce fichier n'est pas une sauvegarde de DF artisan.")
        avant = db.sauvegarder("avant_restauration")
        c.commit()
        src = sqlite3.connect(lisible)
        try:
            src.backup(c)  # copie complète de la sauvegarde dans la base actuelle
        finally:
            src.close()
    finally:
        if tmp:
            os.remove(lisible)
    db.initialiser()  # une sauvegarde d'une ancienne version est mise à jour (colonnes, paramètres)
    # la sécurité d'aujourd'hui est gardée (mot de passe, code, clé) : une ancienne sauvegarde ne la remet pas en arrière
    c2 = db.connexion()
    try:
        c2.execute("DELETE FROM securite")
        db.ecrire_securite(c2, sec_avant)
        c2.commit()
    finally:
        c2.close()
    return {"ok": True, "avant": avant}


def est_sauvegarde_suivi(chemin, secret=None):
    """Sauvegarde du suivi des factures (comptabilite.db) ?"""
    try:
        lisible, tmp = fichier_lisible(chemin, secret)
    except Exception:
        return False
    try:
        s = sqlite3.connect(pathlib.Path(os.path.abspath(lisible)).as_uri() + "?mode=ro", uri=True)
        try:
            tables = {r[0] for r in s.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            s.close()
        return {"ecritures", "mensuel", "operations"} <= tables
    except Exception:
        return False
    finally:
        if tmp:
            os.remove(lisible)


@route("POST", r"/api/sauvegardes/restaurer-suivi")
def r_sauvegarde_restaurer_suivi(c, corps, q):
    """Remet le suivi des factures comme dans une sauvegarde « suivi_… » (l'état actuel est sauvegardé avant,
    sauf si DF artisan vient d'être restauré : sa sauvegarde « avant_restauration » contient déjà le suivi)."""
    chemin = corps.get("chemin") or ""
    if not os.path.isfile(chemin) or not est_sauvegarde_suivi(chemin, corps.get("secret")):
        raise ErreurUtilisateur("Ce fichier n'est pas une sauvegarde du suivi des factures.")
    if suivi_web.ANALYSE.get("en_cours"):
        raise ErreurUtilisateur("Analyse du dossier en cours : réessayez dans un instant.")
    if not corps.get("sans_avant"):
        db.sauvegarder("avant_restauration")
    cible = suivi_web.chemin_base()
    os.makedirs(os.path.dirname(cible), exist_ok=True)
    lisible, tmp = fichier_lisible(chemin, corps.get("secret"))
    try:
        with suivi_web.VERROU:
            suivi_web.fermer_bases()
            src = sqlite3.connect(lisible)
            dst = sqlite3.connect(cible)
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
    finally:
        if tmp:
            os.remove(lisible)
    return {"ok": True}


# ---------------------------------------------------------------------------
# API AFNOR XP Z12-013 (voir afnor.py) — NON TESTÉE avec une vraie plateforme
# ---------------------------------------------------------------------------
def statut_afnor(fp, d):
    """Accusé de réception du dépôt, puis dernier statut de cycle de vie reçu pour ce numéro de facture."""
    cfg, sec = config_afnor(fp), secret_afnor()
    ref = d.get("envoi_pa_ref") if d.get("envoi_pa_ref") != d.get("numero") else None
    try:
        etat, details = afnor.accuse(cfg, sec, ref, d["numero"])
        texte = {
            "Pending": "Déposée (contrôles de la plateforme en cours)",
            "Ok": "Acceptée par la plateforme",
            "Error": "⚠ Refusée par la plateforme",
        }.get(etat or "", "Déposée")
        if details:
            texte += " — " + details
        depuis = (str(d.get("envoi_pa_le") or "")[:10] or "2026-01-01") + "T00:00:00Z"
        cycles = [x for x in afnor.cycles_de_vie(cfg, sec, depuis) if x[0] == d["numero"]]
    except afnor.ErreurAfnor as e:
        raise ErreurUtilisateur(str(e))
    if cycles:
        num, code, quand, _ = cycles[-1]
        lib = afnor.libelle_statut(code)
        texte = (
            ("⚠ " if code in afnor.STATUTS_ERREUR else "")
            + lib
            + (" (%s)" % fmt_date(quand[:4] + "-" + quand[4:6] + "-" + quand[6:8]) if quand and quand[:8].isdigit() else "")
        )
    return texte


@route("POST", r"/api/afnor/secret")
def r_afnor_secret(c, corps, q):
    """Secret (client_secret) de l'API AFNOR : chiffré dans ce PC, jamais renvoyé à la page."""
    s = str(corps.get("secret") or "").strip()
    if not s:
        db.ecrire_securite(c, {"afnor_secret": None})
        return {"defini": False}
    sec = db.lire_securite()
    cle = bytes.fromhex(sec["cle_envoi"]) if sec.get("cle_envoi") else _secrets.token_bytes(32)
    db.ecrire_securite(c, {"cle_envoi": cle.hex(), "afnor_secret": securite.chiffrer_octets(cle, s.encode("utf-8")).hex()})
    return {"defini": True}


@route("POST", r"/api/afnor/essai")
def r_afnor_essai(c, corps, q):
    """Essai de connexion à l'API AFNOR avec les réglages de la page (pas encore enregistrés) et le secret enregistré."""
    try:
        r = afnor.essai(config_afnor(corps), secret_afnor())
    except afnor.ErreurAfnor as e:
        raise ErreurUtilisateur(str(e))
    return {"ok": True, "message": "service joignable et connexion acceptée (%d flux ces dernières 24 h)" % r["flux_recents"]}


@route("POST", r"/api/afnor/annuaire")
def r_afnor_annuaire(c, corps, q):
    """Fiche de l'annuaire (Directory Service) pour un SIREN."""
    try:
        return {"fiche": afnor.annuaire_siren(config_afnor(corps), secret_afnor(), corps.get("siren"))}
    except afnor.ErreurAfnor as e:
        raise ErreurUtilisateur(str(e))
