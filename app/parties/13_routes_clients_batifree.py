# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


@route("GET", r"/api/clients")
def r_clients(c, corps, q):
    return api_clients_liste(c, q.get("q", ""))


@route("POST", r"/api/clients")
def r_client_creer(c, corps, q):
    return api_client_enregistrer(c, corps)


@route("GET", r"/api/clients/(\d+)")
def r_client(c, corps, q, cid):
    return client_complet(c, int(cid))


@route("POST", r"/api/import/batifree-clients")
def r_import_clients(c, corps, q):
    cat = params_courants(c).get("catalogue", {})
    chemin = str(corps.get("chemin") or cat.get("batifree_clients_mdb") or "").strip().strip('"')
    cat["batifree_clients_mdb"] = chemin
    # correspondance des codes de civilité / d'activité choisie dans la fenêtre d'import (retenue)
    if isinstance(corps.get("civilites"), dict):
        cat["batifree_civilites"] = {str(k): str(v) for k, v in corps["civilites"].items()}
    if isinstance(corps.get("activites"), dict):
        cat["batifree_activites"] = {str(k): str(v) for k, v in corps["activites"].items()}
    ecrire_parametres(c, {"catalogue": cat})
    c.commit()
    # Parametres.mdb du même dossier : ce que veulent dire les numéros (civilités, activités, types de contact)
    pb = parametres_batifree(chemin)
    try:
        if corps.get("analyse"):
            r = import_batifree.importer_clients_depuis_batifree(c, chemin, analyse=True, parametres=pb)
            r["civilites_choisies"] = cat.get("batifree_civilites") or {
                str(k): v for k, v in import_batifree.CIVILITES_BATIFREE.items()
            }
            r["activites_choisies"] = cat.get("batifree_activites") or {}
            if pb:
                # libellés de Batifree : proposés d'office (ce fichier fait foi pour cette installation de Batifree)
                r["parametres"] = pb["fichier"]
                for code, info in r["civilites"].items():
                    lib = pb["civilites"].get(int(code))
                    if lib:
                        info["libelle"] = lib
                        r["civilites_choisies"][code] = lib
                for code, info in r["activites"].items():
                    lib = pb["activites"].get(int(code))
                    if lib:
                        info["libelle"] = lib
                        r["activites_choisies"][code] = "particulier" if "particulier" in lib.lower() else "professionnel"
            return r
        db.sauvegarder("avant_import_clients")
        r = import_batifree.importer_clients_depuis_batifree(
            c, chemin, cat.get("batifree_civilites"), cat.get("batifree_activites"), parametres=pb
        )
        # civilités de Batifree absentes de la liste des Paramètres : ajoutées
        g = params_courants(c).get("general", {})
        liste = list(g.get("civilites") or [])
        if liste:
            nouvelles = [v for v in dict.fromkeys((cat.get("batifree_civilites") or {}).values()) if v and v not in liste]
            if nouvelles:
                ecrire_parametres(c, {"general": {"civilites": liste + nouvelles}})
                r["civilites_ajoutees"] = nouvelles
        return r
    except RuntimeError as e:
        raise ErreurUtilisateur(str(e))


def parametres_batifree(*chemins):
    """Parametres.mdb de Batifree trouvé à côté des fichiers indiqués (sinon ceux des Paramètres) : lu, ou None."""
    ch = import_batifree.trouver_parametres(*chemins)
    if not ch:
        return None
    try:
        return import_batifree.lire_parametres_batifree(ch)
    except Exception:
        journal_erreur("Lecture de %s : %s" % (ch, traceback.format_exc()))
        return None


@route("POST", r"/api/import/batifree-entreprise")
def r_import_entreprise(c, corps, q):
    """Coordonnées et logo de l'entreprise depuis Parametres.mdb de Batifree (table InfoGenerales).
    analyse : ce qui serait repris ; sinon les champs vides des Paramètres sont remplis (tous si « remplacer »)."""
    cat = params_courants(c).get("catalogue", {})
    chemin = str(corps.get("chemin") or "").strip().strip('"')
    if not chemin:
        chemin = import_batifree.trouver_parametres(cat.get("batifree_clients_mdb"), cat.get("batifree_mdb")) or ""
    if not chemin or not os.path.exists(chemin):
        raise ErreurUtilisateur(
            "Parametres.mdb de Batifree introuvable : indiquez-le (il est dans le dossier de Batifree, à côté de Clients.mdb)."
        )
    try:
        pb = import_batifree.lire_parametres_batifree(chemin)
    except RuntimeError as e:
        raise ErreurUtilisateur(str(e))
    valeurs, logo, non_repris = import_batifree.coordonnees_entreprise(pb.get("entreprise") or {}, os.path.dirname(chemin))
    actuel = params_courants(c).get("entreprise", {})
    if corps.get("analyse"):
        return {
            "fichier": chemin,
            "valeurs": valeurs,
            "logo": logo,
            "non_repris": non_repris,
            "actuel": {k: actuel.get(k) or "" for k in valeurs},
            "logo_actuel": bool(actuel.get("logo")),
        }
    remplacer = bool(corps.get("remplacer"))
    maj = {k: v for k, v in valeurs.items() if remplacer or not str(actuel.get(k) or "").strip()}
    if logo and (remplacer or not actuel.get("logo")):
        maj["logo"] = logo
    if maj:
        ecrire_parametres(c, {"entreprise": maj})
        c.execute(
            "INSERT OR REPLACE INTO parametres(cle, valeur) VALUES ('maj_parametres', ?)",
            (json.dumps(maintenant() + "." + os.urandom(3).hex()),),
        )
    c.commit()
    return {"repris": sorted(maj), "fichier": chemin}


TYPES_FACTURE_BATIFREE = {"F": "", "A": "acompte", "S": "situation"}


def txt_type(a):
    return import_batifree._txt(a.get("Type"))


def lignes_acompte_sans_fichier(a, code, tables, dv_code):
    """Facture d'acompte de Batifree sans fichier F<code>.mdb : une seule ligne, au montant HT de l'en-tête (table Affaire)
    et au taux de TVA de l'affaire dans la table Tva de Clients.mdb (colonnes Type, CodeID, CodeAffaire, Taux,
    MontantTva, MontantHT ; Taux = code du taux de Batifree). Les acomptes de Batifree n'ont qu'un taux."""
    txt = import_batifree._txt
    lib = "Facture d'acompte" + (" sur le devis %s" % dv_code if dv_code else "")
    ht = idb.arrondi(a.get("MontantHtNet") or 0)
    ttc = idb.arrondi(a.get("MontantTtcNet") or 0)
    redonne_ttc = lambda t: not ttc or abs(idb.arrondi(ht * (Decimal("1") + Decimal(str(t)) / Decimal("100"))) - ttc) < Decimal(
        "0.011"
    )
    taux = None
    for r in import_batifree._dicts(tables["Tva"]) if tables.get("Tva") else []:
        if txt(r.get("CodeAffaire")) != code:
            continue
        tr, ta = txt(r.get("Type")), txt(a.get("Type"))
        if tr.isalpha() and ta and tr != ta:
            continue
        base = idb.arrondi(r.get("MontantHT") or 0)
        if taux is None or base:
            # (taux du code, d'après les montants de toutes les affaires : voir codes_tva)
            taux = idb.taux_tva(r.get("Taux"))
        if base:
            break
    if taux is None or not redonne_ttc(taux):
        # pas de ligne dans la table Tva (ou taux qui ne redonne pas le TTC) : le taux qui redonne le TTC de Batifree
        taux = next(
            (t for t in (20.0, 10.0, 5.5, 0.0) if redonne_ttc(t)), taux if taux is not None else idb.taux_tva(a.get("TVADefaut"))
        )
    return [{"type": "ligne", "designation": lib, "unite": "FF", "quantite": 1, "prix_unitaire": float(ht), "tva": taux}]


def importer_devis_batifree(c, dossier, chemin_clients, analyse=False, remplacer=False, interlocuteurs=None, sorte="devis"):
    """Reprise des anciens devis (sorte="devis") ou des anciennes factures (sorte="factures") de Batifree :
    en-tête depuis Clients.mdb (table Affaire), lignes depuis les fichiers D<code>.mdb / F<code>.mdb du dossier
    des affaires. Les prix de Batifree sont gardés ; le total recalculé est comparé à celui de Batifree.
    Les factures reprises sont « émises » (verrouillées), avec leur numéro, leur devis d'origine et ce qui a été payé."""
    fact = sorte == "factures"
    if not dossier or not os.path.isdir(dossier):
        raise ErreurUtilisateur("Dossier des affaires introuvable : %s" % dossier)
    tables = import_batifree.lire_tables(
        chemin_clients, ["Affaire", "Tva"] + (["Echeancier", "Reglement", "LienReglEche", "LienAffaire"] if fact else [])
    )
    # codes TVA de Batifree -> taux, d'après les montants enregistrés (un taux à 5 % ajouté par erreur, etc.)
    idb.TVA_BATIFREE = idb.codes_tva(import_batifree._dicts(tables["Tva"]) if tables.get("Tva") else [])
    # Parametres.mdb de cette installation de Batifree : taux exact de chaque code TVA, noms des auteurs (interlocuteurs)
    pb = parametres_batifree(chemin_clients, dossier)
    if pb and pb.get("tva"):
        idb.TVA_BATIFREE = {**idb.TVA_BATIFREE, **pb["tva"]}  # (codes numériques : pas dict(..., **x))
    toutes = import_batifree._dicts(tables["Affaire"])
    affaires = [
        a
        for a in toutes
        if (import_batifree._txt(a.get("Type")) in TYPES_FACTURE_BATIFREE if fact else import_batifree._txt(a.get("Type")) == "D")
        and import_batifree._txt(a.get("CodeAffaire"))
    ]
    affaires.sort(key=lambda a: import_batifree._txt(a.get("CodeAffaire")))
    rapport = {
        "devis": len(affaires),
        "sorte": sorte,
        "importes": 0,
        "deja": 0,
        "sans_fichier": [],
        "conflits": [],
        "ecarts": [],
        "erreurs": [],
        "lignes": 0,
        "taches_prix_different": 0,
        "non_imprimees": 0,
        "types_inconnus": {},
        "tva_inhabituelle": [],
        "interlocuteurs": {},
        "interlocuteurs_exemples": {},
        "champs_inconnus": {},
    }
    # interlocuteur : Batifree n'enregistre qu'un numéro (colonne ChargeAff) ; les noms sont donnés dans la fenêtre
    interlocuteurs = {str(k): str(v).strip() for k, v in (interlocuteurs or {}).items()}
    if pb:
        # le numéro de la colonne ChargeAff renvoie à la liste des auteurs de Batifree (table Auteur),
        # sinon (pas d'auteurs) à celle des chargés d'affaire
        noms_bf = pb.get("auteurs") or pb.get("charges") or {}
        rapport["interlocuteurs_noms"] = {str(k): v for k, v in noms_bf.items()}
        rapport["parametres"] = pb["fichier"]
        for k, v in noms_bf.items():
            if not interlocuteurs.get(str(k)):
                interlocuteurs[str(k)] = v
    for a in affaires:
        n = a.get("ChargeAff")
        if n not in (None, "", 0):
            k = str(int(n)) if str(n).replace(".0", "").isdigit() else str(n)
            rapport["interlocuteurs"][k] = rapport["interlocuteurs"].get(k, 0) + 1
            # exemples de devis (les plus récents) pour retrouver l'interlocuteur dans Batifree
            ex = rapport["interlocuteurs_exemples"].setdefault(k, [])
            ex.append(
                {
                    "code": import_batifree._txt(a.get("CodeAffaire")),
                    "date": import_batifree._txt(a.get("DateCreation"))[:10],
                    "client": import_batifree._txt(a.get("NomSociete1")),
                    "objet": import_batifree._txt(a.get("Descriptif"))[:60],
                }
            )
    for k, ex in rapport["interlocuteurs_exemples"].items():
        ex.sort(key=lambda e: e["date"], reverse=True)
        del ex[4:]
    articles = {r["ref"]: r["id"] for r in c.execute("SELECT id, ref FROM articles")}
    clients = {r["code"]: r["id"] for r in c.execute("SELECT id, code FROM clients WHERE code<>''")}
    params = params_courants(c)
    a_faire = []
    for a in affaires:
        code = import_batifree._txt(a["CodeAffaire"])
        f = idb.fichier_affaire(dossier, "F" if fact else "D", code)
        if not f and not (fact and txt_type(a) == "A"):
            rapport["sans_fichier"].append(code)
            continue
        # (facture d'acompte sans fichier F… : Batifree n'a gardé que l'en-tête, dans Clients.mdb ; elle est refaite avec)
        ex = c.execute(
            "SELECT id, origine FROM documents WHERE %s AND numero=?"
            % ("type IN ('facture', 'avoir')" if fact else "type='devis'"),
            (code,),
        ).fetchone()
        if ex and ex["origine"] != "batifree":
            rapport["conflits"].append(code)  # un devis fait ici porte déjà ce numéro
            continue
        if ex and not remplacer:
            rapport["deja"] += 1
            continue
        a_faire.append((a, code, f, ex))
    rapport["a_importer"] = len(a_faire)
    if analyse:
        return rapport
    db.sauvegarder("avant_import_factures" if fact else "avant_import_devis")
    if fact:
        paiements = paiements_batifree(tables)
        origines = origines_batifree(toutes, tables)
    for a, code, f, ex in a_faire:
        if not f:
            try:
                lignes, postes, postes_ttc = lignes_acompte_sans_fichier(a, code, tables, origines.get(code)), [], []
                tva_def = idb.taux_tva(a.get("TVADefaut"))
                rl = {"taches_prix_different": 0, "non_imprimees": 0, "types_inconnus": {}}
                rapport["acomptes_sans_fichier"] = rapport.get("acomptes_sans_fichier", 0) + 1
            except Exception as e:
                rapport["erreurs"].append("%s : %s" % (code, e))
                continue
        else:
            try:
                t = import_batifree.lire_tables(f, ["Etude", "ComplementHT", "ComplementTTC", "Parametre"])
                etude = import_batifree._dicts(t["Etude"])
                comp = import_batifree._dicts(t["ComplementHT"]) if t.get("ComplementHT") else []
                par = import_batifree._dicts(t["Parametre"]) if t.get("Parametre") else []
                tva_def = (
                    idb.taux_tva(par[0].get("TvaDefaut"))
                    if par and par[0].get("TvaDefaut") is not None
                    else idb.taux_tva(a.get("TVADefaut"))
                )
                lignes, rl = idb.lignes_depuis_etude(etude, articles)
                postes = idb.postes_depuis_complement(comp[0] if comp else None, tva_def)
                comp_ttc = import_batifree._dicts(t["ComplementTTC"]) if t.get("ComplementTTC") else []
                postes_ttc = idb.postes_ttc_depuis_complement(comp_ttc[0] if comp_ttc else None)
                # remise sur le TTC gardée dans l'en-tête de Batifree (2e « remise pour arrondi », sur le total TTC)
                rem_ttc = float(idb.arrondi(a.get("TotalRemiseTTC") or 0))
                if rem_ttc and not postes_ttc:
                    postes_ttc = [
                        {"designation": "Remise pour arrondi" if rem_ttc < 0 else "Arrondi", "ttc": rem_ttc, "tva": None}
                    ]
            except Exception as e:
                rapport["erreurs"].append("%s : %s" % (code, e))
                continue
        for k in ("taches_prix_different", "non_imprimees"):
            rapport[k] += rl[k]
        for k, v in rl["types_inconnus"].items():
            rapport["types_inconnus"][str(k)] = rapport["types_inconnus"].get(str(k), 0) + v
        rapport["lignes"] += len(lignes)
        inhab = sorted(
            {l.get("tva") for l in lignes if l.get("type") in ("ligne", "tache") and l.get("tva") not in (20.0, 10.0, 5.5, 0.0)}
        )
        if inhab:
            rapport["tva_inhabituelle"].append({"code": code, "taux": inhab})
        # facture finale ou situation : Batifree déduit les acomptes (et les situations précédentes) dans l'en-tête,
        # en HT (TotalAcompte, TotalSitPrec) ; ici ce sont des postes (+/-), comme pour une facture faite dans DF artisan
        if fact and txt_type(a) in ("F", "S"):
            try:
                net_b = a.get("MontantHtNet")
                lg = [dict(l) for l in lignes]
                preparer_lignes(lg)
                manque = (
                    float(idb.arrondi(float(idb.arrondi(net_b)) - calculer_totaux(lg, postes=postes)["total_ht"]))
                    if net_b not in (None, "")
                    else 0.0
                )
                acp = float(idb.arrondi(a.get("TotalAcompte") or 0))
                sit = float(idb.arrondi(a.get("TotalSitPrec") or 0))
                dv_code = origines.get(code)
                noms_ac = [
                    import_batifree._txt(x.get("CodeAffaire"))
                    for x in toutes
                    if import_batifree._txt(x.get("Type")) == "A"
                    and dv_code
                    and import_batifree._txt(x.get("CodeTransfert")) == dv_code
                    and import_batifree._txt(x.get("DateCreation"))[:19] <= import_batifree._txt(a.get("DateCreation"))[:19]
                ]
                lib_ac = (
                    ("Acompte %s déduit" % noms_ac[0])
                    if len(noms_ac) == 1
                    else ("Acomptes déduits (%s)" % ", ".join(noms_ac)) if noms_ac else "Acomptes déduits"
                )
                for choix in ([("ac", acp)], [("sit", sit)], [("ac", acp), ("sit", sit)]):
                    total = sum(v for _, v in choix)
                    if manque and all(v for _, v in choix) and abs(manque + total) < 0.02:
                        for k, v in choix:
                            postes = postes + [
                                {
                                    "designation": lib_ac if k == "ac" else "Situations précédentes déduites",
                                    "mode": "montant",
                                    "montant": -v,
                                    "pct": 0,
                                    "tva": tva_def,
                                }
                            ]
                        rapport["acomptes_deduits"] = rapport.get("acomptes_deduits", 0) + 1
                        break
            except Exception:
                pass
        # remise pour arrondi : Batifree la garde dans l'en-tête (MontantRemise), pas avec les postes (+/-)
        try:
            remise_b = float(idb.arrondi(a.get("MontantRemise") or 0))
            net_b = a.get("MontantHtNet")
            if net_b not in (None, "") and not postes_ttc:
                lg = [dict(l) for l in lignes]
                preparer_lignes(lg)
                manque = float(idb.arrondi(float(idb.arrondi(net_b)) - calculer_totaux(lg, postes=postes)["total_ht"]))
                # MontantRemise de Batifree = toutes ses remises : le total, ou ce qui n'est pas déjà dans les postes (+/-)
                deja = sum(
                    float(p.get("montant") or 0) for p in postes if "acompte" not in str(p.get("designation") or "").lower()
                )
                # (sans remise notée dans l'en-tête : un petit écart de moins de 1 € HT est un arrondi oublié)
                if manque and (
                    (remise_b and (abs(manque - remise_b) < 0.02 or abs(manque - (remise_b - deja)) < 0.02))
                    or (not remise_b and abs(manque) < 1.0)
                ):
                    postes = postes + [
                        {
                            "designation": "Remise pour arrondi" if manque < 0 else "Arrondi",
                            "mode": "montant",
                            "montant": manque,
                            "pct": 0,
                            "tva": tva_def,
                            "arrondi": True,
                        }
                    ]
                    rapport["arrondis"] = rapport.get("arrondis", 0) + 1
        except Exception:
            pass
        # TVA des postes (+/-) : le code de Batifree n'est pas toujours celui des lignes ; on garde le taux
        # qui redonne le TTC de Batifree (sinon la TVA par défaut du devis)
        if postes:
            ttc_b = a.get("MontantTtcNet")
            essais = [[dict(p, tva=tva_def) for p in postes], postes]
            taux_lignes = sorted({l.get("tva") for l in lignes if l.get("type") in ("ligne", "tache")})
            essais += [[dict(p, tva=t) for p in postes] for t in taux_lignes]
            choisi = essais[0]
            if ttc_b not in (None, "") and float(idb.arrondi(ttc_b)):
                for e in essais:
                    lg = [dict(l) for l in lignes]
                    preparer_lignes(lg)
                    if abs(calculer_totaux(lg, postes=e)["total_ttc"] - float(idb.arrondi(ttc_b))) < 0.011:
                        choisi = e
                        break
            postes = choisi
        # postes en TTC (2e arrondi sur le total TTC…) : changés en HT à leur taux de TVA, au centime près pour
        # retomber sur le TTC de Batifree
        if postes_ttc:
            ttc_b = a.get("TotalTTCNet") if a.get("TotalTTCNet") not in (None, "", 0) else a.get("MontantTtcNet")
            lg = [dict(l) for l in lignes]
            preparer_lignes(lg)
            taux_l = sorted({float(l.get("tva") or 0) for l in lg if l.get("type") in ("ligne", "tache")}) or [tva_def]
            for pt in postes_ttc:
                taux = pt["tva"] if pt["tva"] is not None else (tva_def if tva_def in taux_l else taux_l[-1])
                ht = idb.arrondi(Decimal(str(pt["ttc"])) / (Decimal("1") + Decimal(str(taux)) / Decimal("100")))
                choix = None
                for delta in ("0", "-0.01", "0.01", "-0.02", "0.02"):
                    p = {
                        "designation": pt["designation"],
                        "mode": "montant",
                        "montant": float(ht + Decimal(delta)),
                        "pct": 0,
                        "tva": taux,
                        "arrondi": "arrondi" in pt["designation"].lower(),
                    }
                    if choix is None:
                        choix = p
                    if (
                        pt is postes_ttc[-1]
                        and ttc_b not in (None, "")
                        and abs(calculer_totaux(lg, postes=postes + [p])["total_ttc"] - float(idb.arrondi(ttc_b))) < 0.005
                    ):
                        choix = p
                        break
                postes = postes + [choix]
        # facture : le TTC final de Batifree (TotalTTCNet) peut déduire l'acompte et un arrondi seulement en TTC,
        # sans toucher à son HT. On retrouve ces déductions : l'acompte (HT ou TTC), puis le reste comme arrondi.
        ttc_corrige = False
        if fact and a.get("TotalTTCNet") not in (None, "", 0):
            try:
                lg = [dict(l) for l in lignes]
                preparer_lignes(lg)
                cible = float(idb.arrondi(a.get("TotalTTCNet")))
                t0 = calculer_totaux(lg, postes=postes)
                ecart = round(cible - t0["total_ttc"], 2)
                if abs(ecart) > 0.011:
                    taux_l = [x["taux"] for x in t0["detail_tva"] if x["base"]] or [tva_def]
                    taux = taux_l[0] if len(taux_l) == 1 else tva_def
                    k = Decimal("1") + Decimal(str(taux)) / Decimal("100")
                    ajout = []
                    acp = float(idb.arrondi(a.get("TotalAcompte") or 0))
                    if acp:
                        dv_code = origines.get(code)
                        noms_ac = [
                            import_batifree._txt(x.get("CodeAffaire"))
                            for x in toutes
                            if import_batifree._txt(x.get("Type")) == "A"
                            and dv_code
                            and import_batifree._txt(x.get("CodeTransfert")) == dv_code
                        ]
                        lib_ac = (
                            ("Acompte %s déduit" % noms_ac[0])
                            if len(noms_ac) == 1
                            else ("Acomptes déduits (%s)" % ", ".join(noms_ac)) if noms_ac else "Acomptes déduits"
                        )
                        # l'acompte noté par Batifree est en HT, ou en TTC : celui qui laisse un petit reste (un arrondi)
                        for ht_ac in (Decimal(str(acp)), idb.arrondi(Decimal(str(acp)) / k)):
                            reste = Decimal(str(ecart)) + idb.arrondi(ht_ac * k)
                            if abs(reste) < 2:
                                ajout.append(
                                    {"designation": lib_ac, "mode": "montant", "montant": -float(ht_ac), "pct": 0, "tva": taux}
                                )
                                ecart = float(reste)
                                break
                    if (ajout or not acp) and 0.011 < abs(ecart) < 2:
                        ht = idb.arrondi(Decimal(str(ecart)) / k)
                        for delta in ("0", "-0.01", "0.01"):
                            p = {
                                "designation": "Remise pour arrondi" if ecart < 0 else "Arrondi",
                                "mode": "montant",
                                "montant": float(ht + Decimal(delta)),
                                "pct": 0,
                                "tva": taux,
                                "arrondi": True,
                            }
                            if abs(calculer_totaux(lg, postes=postes + ajout + [p])["total_ttc"] - cible) < 0.005:
                                break
                        ajout.append(p)
                    if ajout and abs(calculer_totaux(lg, postes=postes + ajout)["total_ttc"] - cible) < 0.011:
                        postes = postes + ajout
                        ttc_corrige = True
            except Exception:
                pass
        # facture d'acompte dont les lignes ne retombent pas sur le montant de Batifree (ex. lignes du devis au %,
        # sans la remise du devis) : refaite sur une ligne, au montant et au taux de TVA de Batifree (comme sans fichier)
        if fact and txt_type(a) == "A" and f and a.get("MontantHtNet") not in (None, ""):
            try:
                lg = [dict(l) for l in lignes]
                preparer_lignes(lg)
                if abs(calculer_totaux(lg, postes=postes)["total_ht"] - float(idb.arrondi(a.get("MontantHtNet")))) > 0.011:
                    lignes, postes, postes_ttc = lignes_acompte_sans_fichier(a, code, tables, origines.get(code)), [], []
                    ttc_corrige = False
                    rapport["acomptes_une_ligne"] = rapport.get("acomptes_une_ligne", []) + [code]
            except Exception:
                pass
        if ex:
            c.execute("DELETE FROM documents WHERE id=?", (ex["id"],))
        ancien_id = ex["id"] if ex else None
        txt = import_batifree._txt
        cid = clients.get(txt(a.get("CodeClient")))
        fige = ligne_client(c, cid) if cid else {"type": "particulier", "nom": txt(a.get("NomSociete1"))}
        fige = dict(fige or {})
        # l'adresse du client telle qu'elle était sur le devis
        if txt(a.get("Rue1")) or txt(a.get("Ville1")):
            fige.update(
                adresse="\n".join(x for x in (txt(a.get("Rue1")), txt(a.get("Complement1"))) if x),
                cp=txt(a.get("CP1")),
                ville=txt(a.get("Ville1")),
            )
        chantier = ""
        if a.get("AdresseChantier"):
            l2 = ", ".join(
                x for x in (txt(a.get("Rue2")), " ".join(x for x in (txt(a.get("CP2")), txt(a.get("Ville2"))) if x)) if x
            )
            chantier = "\n".join(x for x in (txt(a.get("NomSociete2")), l2) if x)
        date = (txt(a.get("DateCreation")) or maintenant())[:10]
        # champs automatiques de Batifree ([MontantTtcNet*%30]…) remplacés par leur valeur
        intro, inc1 = idb.remplir_champs_batifree(idb.rtf_en_marquage(a.get("LettreEnTete")), a)
        conclusion, inc2 = idb.remplir_champs_batifree(idb.rtf_en_marquage(a.get("LettrePied")), a)
        if fact:
            conclusion = idb.sans_recap_batifree(conclusion)
        for n in inc1 + inc2:
            rapport["champs_inconnus"][n] = rapport["champs_inconnus"].get(n, 0) + 1
        # devis sans TVA (0 €) = autoliquidation (sous-traitance)
        chiffrees = [l for l in lignes if l.get("type") in ("ligne", "tache") and float(l.get("prix_unitaire") or 0)]
        autoliq = 1 if chiffrees and all(float(l.get("tva") or 0) == 0 for l in chiffrees) else 0
        if (
            not autoliq
            and float(idb.arrondi(a.get("MontantHtNet"))) > 0
            and a.get("TotalTVA") is not None
            and float(idb.arrondi(a.get("TotalTVA"))) == 0
        ):
            autoliq = 1
        doc = {
            "type": "devis",
            "numero": code,
            "date_doc": date,
            "client_id": cid,
            "client_fige": json.dumps(fige, ensure_ascii=False),
            "objet": txt(a.get("Descriptif")),
            "chantier_adresse": chantier,
            "statut": idb.statut_affaire(a),
            "validite_jours": 30,
            "acompte_pct": 0,
            "autoliquidation": autoliq,
            "interlocuteur": interlocuteurs.get(
                str(int(a["ChargeAff"])) if str(a.get("ChargeAff") or "").replace(".0", "").isdigit() else "", ""
            )
            or txt(a.get("Utilisateur")),
            "mention_gratuit": 1 if params.get("devis", {}).get("mention_gratuit", True) else 0,
            "note_entete": idb.marquage_vers_html(intro),
            "texte_conditions": conclusion,
            "texte_libre": "",
            "echeancier": "[]",
            "postes": json.dumps(postes, ensure_ascii=False),
            "ref_libre": txt(a.get("Reference")),
            "origine": "batifree",
            "cree_le": (txt(a.get("DateCreation")) or maintenant())[:19],
            "modifie_le": (txt(a.get("DateMAJ")) or txt(a.get("DateCreation")) or maintenant())[:19],
        }
        if fact:
            # facture reprise : émise (verrouillée), avec son devis d'origine, sa date limite de paiement et ses règlements
            dv_code = origines.get(code)
            dv = c.execute("SELECT id FROM documents WHERE type='devis' AND numero=?", (dv_code,)).fetchone() if dv_code else None
            doc.update(
                {
                    "type": "facture",
                    "genre": TYPES_FACTURE_BATIFREE[txt(a.get("Type"))],
                    "statut": "emise",
                    "emise_le": doc["cree_le"],
                    "mention_gratuit": 0,
                    "validite_jours": 0,
                    "origine_id": dv["id"] if dv else None,
                    "date_echeance": (paiements.get(code) or {}).get("echeance") or "",
                    "rendu_fige": json.dumps({k: params.get(k) for k in ("entreprise", "devis", "facture")}, ensure_ascii=False),
                }
            )
            if dv_code and not dv:
                rapport.setdefault("sans_devis", []).append("%s (%s)" % (code, dv_code))
        cur = c.execute("INSERT INTO documents(%s) VALUES (%s)" % (", ".join(doc), ", ".join("?" * len(doc))), list(doc.values()))
        did = cur.lastrowid
        enregistrer_lignes(c, did, lignes)
        if ancien_id:  # (reprise refaite : les documents liés suivent)
            c.execute("UPDATE documents SET origine_id=? WHERE origine_id=?", (did, ancien_id))
        if doc["statut"] in ("accepte", "emise"):
            db.verrouiller_document(c, did)
        if fact:
            ttc_b = float(idb.arrondi(a.get("MontantTtcNet") or 0))
            regs = (paiements.get(code) or {}).get("reglements") or []
            if not regs:
                # pas de règlement détaillé dans Batifree : ce qui n'est plus dû a été payé
                solde = a.get("SoldeDu")
                ttc_ici = document_complet(c, did)["totaux"]["total_ttc"]
                deja = max(0.0, float(idb.arrondi(ttc_ici - float(idb.arrondi(solde))))) if solde not in (None, "") else 0.0
                if deja and ttc_b > 0 and ttc_ici > 0:
                    regs = [
                        {
                            "date": (txt(a.get("DateMAJ")) or doc["date_doc"])[:10],
                            "montant": deja,
                            "mode": "autre",
                            "notes": "Repris de Batifree",
                        }
                    ]
            for r in regs:
                c.execute(
                    "INSERT INTO reglements(document_id, date_reglement, montant, mode, notes, cree_le) VALUES (?,?,?,?,?,?)",
                    (did, r["date"], r["montant"], r["mode"], r["notes"], maintenant()),
                )
        d = document_complet(c, did)
        tot = d["totaux"]
        c.execute("UPDATE documents SET total_ht=?, total_ttc=? WHERE id=?", (tot["total_ht"], tot["total_ttc"], did))
        # vérification : totaux HT net et TTC de Batifree
        ht_b = a.get("MontantHtNet")
        # (TTC après une remise sur le TTC : TotalTTCNet ; sinon MontantTtcNet)
        ttc_b = a.get("TotalTTCNet") if a.get("TotalTTCNet") not in (None, "", 0) else a.get("MontantTtcNet")
        ecart_ttc = (
            ttc_b is not None and float(idb.arrondi(ttc_b)) != 0 and abs(float(idb.arrondi(ttc_b)) - tot["total_ttc"]) > 0.011
        )
        # avec une remise sur le TTC, Batifree ne recalcule pas toujours son HT : le TTC fait foi
        ecart_ht = (
            ht_b is not None
            and abs(float(idb.arrondi(ht_b)) - tot["total_ht"]) > 0.011
            and not ((postes_ttc or ttc_corrige) and not ecart_ttc)
        )
        if ecart_ht or ecart_ttc:
            rapport["ecarts"].append(
                {
                    "code": code,
                    "ht_batifree": float(idb.arrondi(ht_b)),
                    "ht": tot["total_ht"],
                    "ttc_batifree": float(idb.arrondi(ttc_b)),
                    "ttc": tot["total_ttc"],
                }
            )
        rapport["importes"] += 1
    # numérotation : le prochain devis (ou la prochaine facture) fait ici suit le dernier numéro repris
    tcpt = "facture" if fact else "devis"
    cpt = c.execute("SELECT prefixe, prochain FROM compteurs WHERE type=?", (tcpt,)).fetchone()
    if cpt:
        nums = [
            int(m.group(1))
            for (n,) in c.execute(
                "SELECT numero FROM documents WHERE %s" % ("type IN ('facture', 'avoir')" if fact else "type='devis'")
            )
            for m in [re.match(r"^%s(\d+)$" % re.escape(cpt["prefixe"] or ""), n or "")]
            if m
        ]
        if nums and max(nums) + 1 > cpt["prochain"]:
            c.execute("UPDATE compteurs SET prochain=? WHERE type=?", (max(nums) + 1, tcpt))
            rapport["prochain_numero"] = (cpt["prefixe"] or "") + str(max(nums) + 1)
    return rapport


MODES_BATIFREE = {"VIR": "virement", "CHQ": "cheque", "CHE": "cheque", "ESP": "especes", "CB": "carte", "CAR": "carte"}


def paiements_batifree(tables):
    """Par facture Batifree : date limite (échéancier) et règlements détaillés (s'il y en a)."""
    txt = import_batifree._txt
    out = {}
    eches = {}
    for e in import_batifree._dicts(tables.get("Echeancier") or ([], [])) if tables.get("Echeancier") else []:
        code = txt(e.get("CodeAffaire"))
        if not code:
            continue
        eches[e.get("CodeID")] = code
        d = txt(e.get("Date"))[:10]
        o = out.setdefault(code, {"echeance": "", "reglements": []})
        if d and d > o["echeance"]:
            o["echeance"] = d
    regs = {r.get("IDReglement"): r for r in import_batifree._dicts(tables["Reglement"])} if tables.get("Reglement") else {}
    for l in import_batifree._dicts(tables["LienReglEche"]) if tables.get("LienReglEche") else []:
        code = eches.get(l.get("IDEcheancier"))
        r = regs.get(l.get("IDReglement"))
        if not code or not r or not l.get("Montant"):
            continue
        type_r = txt(r.get("TypeRegl")).upper()[:3]
        notes = " ".join(
            x
            for x in (
                "Repris de Batifree",
                txt(r.get("Banque")),
                ("chèque n° " + txt(r.get("NumCheque"))) if txt(r.get("NumCheque")) else "",
            )
            if x
        )
        out.setdefault(code, {"echeance": "", "reglements": []})["reglements"].append(
            {
                "date": (txt(r.get("DateRegl")) or "")[:10] or "2000-01-01",
                "montant": float(idb.arrondi(l.get("Montant"))),
                "mode": MODES_BATIFREE.get(type_r, "autre"),
                "notes": notes,
            }
        )
    return out


def origines_batifree(affaires, tables):
    """Facture Batifree -> code du devis d'origine (transfert du devis, ou lien des situations)."""
    txt = import_batifree._txt
    out = {}
    for a in affaires:
        code, tr = txt(a.get("CodeAffaire")), txt(a.get("CodeTransfert"))
        if not tr:
            continue
        if txt(a.get("Type")) == "D":
            out.setdefault(tr, code)  # devis transformé en facture
        elif txt(a.get("Type")) in TYPES_FACTURE_BATIFREE:
            out.setdefault(code, tr)  # acompte : son devis
    for l in import_batifree._dicts(tables["LienAffaire"]) if tables.get("LienAffaire") else []:
        if txt(l.get("TypeAffOrg")) == "D" and txt(l.get("CodeAffaireSit")) and txt(l.get("CodeAffOrg")):
            out.setdefault(txt(l.get("CodeAffaireSit")), txt(l.get("CodeAffOrg")))
    types = {txt(a.get("CodeAffaire")): txt(a.get("Type")) for a in affaires}
    return {k: v for k, v in out.items() if types.get(v) == "D"}


@route("POST", r"/api/import/batifree-factures")
def r_import_factures(c, corps, q):
    return r_import_devis(c, dict(corps, sorte="factures"), q)


@route("POST", r"/api/import/batifree-devis")
def r_import_devis(c, corps, q):
    cat = params_courants(c).get("catalogue", {})
    dossier = str(corps.get("dossier") or cat.get("batifree_affaires") or "").strip().strip('"')
    chemin = str(cat.get("batifree_clients_mdb") or "").strip()
    if not chemin:
        raise ErreurUtilisateur("Importez d'abord les clients de Batifree (Clients.mdb) : l'en-tête des devis s'y trouve.")
    if not dossier and chemin:
        dossier = os.path.dirname(chemin)
    cat["batifree_affaires"] = dossier
    if isinstance(corps.get("interlocuteurs"), dict):
        cat["batifree_interlocuteurs"] = {str(k): str(v) for k, v in corps["interlocuteurs"].items()}
    ecrire_parametres(c, {"catalogue": cat})
    c.commit()
    try:
        r = importer_devis_batifree(
            c,
            dossier,
            chemin,
            bool(corps.get("analyse")),
            bool(corps.get("remplacer")),
            cat.get("batifree_interlocuteurs") or {},
            corps.get("sorte") or "devis",
        )
        r["interlocuteurs_choisis"] = cat.get("batifree_interlocuteurs") or {}
        return r
    except RuntimeError as e:
        raise ErreurUtilisateur(str(e))


@route("PUT", r"/api/clients/(\d+)")
def r_client_maj(c, corps, q, cid):
    return api_client_enregistrer(c, corps, int(cid))


@route("DELETE", r"/api/clients/(\d+)")
def r_client_suppr(c, corps, q, cid):
    return api_client_supprimer(c, int(cid))
