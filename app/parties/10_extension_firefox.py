# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Extension Firefox « Import Prix DF artisan » : mêmes commandes que l'ancien pont de Batifree
# (list, update, get_choices, save_choice, record_price, get_history, export_history, clear_history, ping),
# mais sur le catalogue de DF artisan. Choix et historique : dossier « prix_fournisseurs » du profil.
# ---------------------------------------------------------------------------
import extension_prix as _ext  # noqa: E402

_EXT_SAUVEGARDE = {"t": 0.0}


def _ext_sources_batifree(c):
    """Fichiers de l'ancienne extension (pont de Batifree) : choix et historique, s'ils existent."""
    cands = []
    p = (lire_parametres(c).get("catalogue") or {}).get("batifree_choix_extension")
    if p:
        cands.append(os.path.dirname(p))
    cands.append(r"C:\BatifreePont")
    choix = hist = None
    for d in cands:
        cfg = {}
        try:
            with open(os.path.join(d, "native_host_config.json"), encoding="utf-8") as f:
                cfg = json.loads(f.read().replace("\\", "/").replace("//", "/")) or {}
        except Exception:
            pass
        for chemin in (cfg.get("choices_path"), os.path.join(d, "extension_choices.json")):
            if not choix and chemin and os.path.isfile(chemin):
                choix = chemin
        for chemin in (cfg.get("history_path"), os.path.join(d, "price_history.json")):
            if not hist and chemin and os.path.isfile(chemin):
                hist = chemin
    if p and os.path.isfile(p) and not choix:
        choix = p
    return choix, hist


def _ext_fusionner(source, cible):
    """Ajoute à `cible` (JSON {ref: …}) ce qui manque, depuis `source` ; rend le nombre de références ajoutées."""
    try:
        with open(source, encoding="utf-8") as f:
            src = json.load(f) or {}
    except Exception:
        return 0
    try:
        with open(cible, encoding="utf-8") as f:
            dst = json.load(f) or {}
    except Exception:
        dst = {}
    vide = lambda x: x in (None, "", "none", False, 0) or x == {} or x == []
    n = 0
    for k, v in src.items():
        if k not in dst:
            dst[k] = v
            n += 1
            continue
        # référence déjà présente (ex. ligne affichée dans la nouvelle extension avant la reprise, restée « aucune
        # source ») : chaque information encore vide est complétée (fournisseur, EAN, ÷, liens…) ; rien de rempli n'est remplacé
        a, b = dst[k], v
        if not isinstance(a, dict) or not isinstance(b, dict):
            continue
        change = False
        for champ, val in b.items():
            if isinstance(val, dict) and isinstance(a.get(champ), dict):
                for sk, sv in val.items():
                    if sk not in a[champ] or vide(a[champ][sk]):
                        if not vide(sv):
                            a[champ][sk] = sv
                            change = True
            elif vide(a.get(champ)) and not vide(val):
                a[champ] = val
                change = True
        if change:
            n += 1
    if n:
        with open(cible, "w", encoding="utf-8") as f:
            json.dump(dst, f, ensure_ascii=False, indent=1)
    return n


def _ext_dossier(c, reprendre=False):
    """Dossier des fichiers de l'extension (profil actif). Les choix et l'historique de l'ancienne extension
    (C:\\BatifreePont) sont repris tant que ceux de DF artisan sont vides, ou à la demande (rien n'est écrasé)."""
    d = os.path.join(db.dossier_profil(db.PROFIL_ACTIF), "prix_fournisseurs")
    os.makedirs(d, exist_ok=True)
    _ext.HERE = d
    _ext.LOG_PATH = os.path.join(d, "extension.log")
    _ext.DEFAULT_CHOICES_PATH = os.path.join(d, "extension_choices.json")
    _ext.DEFAULT_HISTORY_PATH = os.path.join(d, "price_history.json")
    repris = {"choix": 0, "historique": 0}
    vide = lambda f: not os.path.isfile(f) or os.path.getsize(f) < 5
    if reprendre or vide(_ext.DEFAULT_CHOICES_PATH) or vide(_ext.DEFAULT_HISTORY_PATH):
        choix, hist = _ext_sources_batifree(c)
        if choix and (reprendre or vide(_ext.DEFAULT_CHOICES_PATH)):
            repris["choix"] = _ext_fusionner(choix, _ext.DEFAULT_CHOICES_PATH)
        if hist and (reprendre or vide(_ext.DEFAULT_HISTORY_PATH)):
            repris["historique"] = _ext_fusionner(hist, _ext.DEFAULT_HISTORY_PATH)
    _ext.REPRIS = repris
    return d


@route("POST", r"/api/extension")
def r_extension(c, corps, q):
    """Extension Firefox « Import Prix DF artisan » : une commande par appel, dans « cmd ».
    ping (état et profil), list (articles du catalogue, filter / limit), update (prix choisis -> articles),
    add_article (nouvel article depuis une fiche Sonepar : ref, designation, ean, source, prix, url),
    get_choices / save_choice (fournisseur coché, EAN, ÷ par référence), record_price / get_history /
    export_history / clear_history (historique des prix), reprendre_batifree, get_config / set_config."""
    cmd = corps.get("cmd")
    d = _ext_dossier(c)
    cfg = {"choices_path": os.path.join(d, "extension_choices.json"), "history_path": os.path.join(d, "price_history.json")}
    try:
        if cmd == "ping":
            n = c.execute("SELECT COUNT(*) FROM articles").fetchone()[0]
            prof = next((x for x in db.lire_profils()["profils"] if x["id"] == db.PROFIL_ACTIF), {})
            nom_prof = prof.get("nom") or ((lire_parametres(c).get("entreprise") or {}).get("nom_commercial")) or db.PROFIL_ACTIF
            cible = "DF artisan %s — port %d — profil « %s »%s — %d articles — données : %s" % (
                VERSION,
                PORT,
                nom_prof,
                " (essai)" if db.PROFIL_ESSAI else "",
                n,
                db.DOSSIER_DONNEES,
            )
            return {
                "ok": True,
                "python": sys.version.split()[0],
                "bits": 64 if sys.maxsize > 2**32 else 32,
                "pilotes_access": [],
                "mdb_existe": True,
                "mdb_path": cible,
                "cible": cible,
                "mode": "écriture dans le catalogue de DF artisan",
                "config": d,
                "choices_path": cfg["choices_path"],
                "choices_existe": os.path.exists(cfg["choices_path"]),
                "history_path": cfg["history_path"],
                "history_existe": os.path.exists(cfg["history_path"]),
            }
        if cmd == "reprendre_batifree":
            # fichier choisi à la main (bouton « Choisir le fichier… ») ou trouvé tout seul
            if corps.get("choisir"):
                choix = fenetre_choix(
                    {
                        "titre": "Fichier des choix de l'ancienne extension (extension_choices.json)",
                        "types": [["Fichier JSON", "*.json"]],
                        "dossier": False,
                        "initial": r"C:\BatifreePont",
                        "enregistrer": False,
                    }
                )
                if not choix:
                    return {"annule": True}
                hist = os.path.join(os.path.dirname(choix), "price_history.json")
                hist = hist if os.path.isfile(hist) else None
            else:
                choix, hist = _ext_sources_batifree(c)
            if not choix and not hist:
                return {
                    "error": "Fichiers de l'ancienne extension introuvables (cherchés dans C:\\BatifreePont et à l'emplacement réglé "
                    "dans le catalogue). Utilisez « Choisir le fichier… »."
                }
            avant = len(_ext.load_choices_file(cfg))
            n_c = _ext_fusionner(choix, cfg["choices_path"]) if choix else 0
            n_h = _ext_fusionner(hist, cfg["history_path"]) if hist else 0
            try:
                with open(choix, encoding="utf-8") as f:
                    total = len(json.load(f) or {})
            except Exception as ex:
                return {"error": "Le fichier %s n'a pas pu être lu : %s" % (choix, ex)}
            return {
                "ok": True,
                "choix": n_c,
                "historique": n_h,
                "source": choix or hist,
                "dans_fichier": total,
                "deja": avant,
                "apres": len(_ext.load_choices_file(cfg)),
            }
        if cmd == "get_config":
            return {"config": {"logiciel": "DF artisan", "dossier": d, "confirmed": True}, "config_path": d}
        if cmd == "set_config":
            return {"ok": True, "config": {"logiciel": "DF artisan", "dossier": d, "confirmed": True}}
        if cmd == "list":
            limite = max(1, min(int(corps.get("limit") or 20), 5000))
            filtre = str(corps.get("filter") or "").strip()
            sql, par = "SELECT ref, designation, ean, prix_tarif, remise, frais_generaux, actif FROM articles", []
            if filtre:
                sql += " WHERE ref LIKE ? OR designation LIKE ?"
                par = ["%" + filtre + "%"] * 2
            sql += " ORDER BY ref LIMIT ?"
            # article archivé dans DF artisan : montré « à supprimer » dans l'extension (bouton 🗑 déjà enfoncé)
            return {
                "products": [
                    {
                        "CodeProduit": r["ref"],
                        "DescriptionProduit": ("(ARTICLE A SUPPRIMER) " if not r["actif"] else "") + (r["designation"] or ""),
                        "BarCode": r["ean"] or "",
                        "PrixTarif": r["prix_tarif"],
                        "Remise": r["remise"] or 0,
                        "FraisGeneraux": r["frais_generaux"] or 1,
                    }
                    for r in c.execute(sql, par + [limite])
                ]
            }
        if cmd == "update":
            return ext_maj_prix(c, corps.get("rows") or [])
        if cmd == "add_article":
            return ext_ajouter_article(c, cfg, corps)
        if cmd == "save_choice":
            res = _ext.cmd_save_choice(cfg, corps.get("ref"), corps.get("data") or {})
            ean = str((corps.get("data") or {}).get("ean") or "").strip()
            if res.get("ok") and ean:  # l'EAN choisi va aussi dans la fiche de l'article
                c.execute("UPDATE articles SET ean=? WHERE ref=? AND COALESCE(ean,'')<>?", (ean, str(corps.get("ref")), ean))
                c.commit()
            return res
        if cmd == "get_choices":
            return _ext.cmd_get_choices(cfg)
        if cmd == "record_price":
            return _ext.cmd_record_price(cfg, corps.get("ref"), corps.get("source"), corps.get("price"), corps.get("date"))
        if cmd == "get_history":
            return _ext.cmd_get_history(cfg, corps.get("ref"))
        if cmd == "export_history":
            return _ext.cmd_export_history(cfg, corps.get("items"))
        if cmd == "clear_history":
            return _ext.cmd_clear_history(cfg, corps.get("ref"), corps.get("source"))
        return {"error": "commande inconnue : %s" % cmd}
    except Exception as e:
        _ext.log("ERREUR:\n" + traceback.format_exc())
        return {"error": "Erreur dans DF artisan : %s" % e}


EXT_FOURNISSEURS = {"sonepar": "Sonepar", "rexel": "Rexel", "materielelectrique": "Matériel-Elec"}


def ext_ajouter_article(c, cfg, corps):
    """Fiche produit Sonepar, case « Ajouter au catalogue » : nouvel article (référence fabricant, désignation, EAN,
    fournisseur choisi, son prix s'il est connu) et le fournisseur coché pour lui dans la page de revue.
    Une référence déjà au catalogue n'est pas touchée."""
    ref = str(corps.get("ref") or "").strip()
    designation = str(corps.get("designation") or "").strip()
    source = str(corps.get("source") or "")
    if not ref:
        return {"error": "Référence fabricant manquante."}
    if source not in EXT_FOURNISSEURS:
        return {"error": "Fournisseur inconnu : %s" % source}
    deja = c.execute("SELECT designation, actif FROM articles WHERE ref=?", (ref,)).fetchone()
    if deja:
        return {"exists": True, "ref": ref, "designation": deja["designation"], "actif": deja["actif"]}
    ean = str(corps.get("ean") or "").strip()
    coef = (lire_parametres(c).get("catalogue") or {}).get("coef_marge_defaut") or 1.3
    api_article_enregistrer(
        c,
        {"ref": ref, "designation": designation or ref, "ean": ean, "fournisseur": EXT_FOURNISSEURS[source], "coef_marge": coef},
    )
    prix = corps.get("prix")
    try:
        prix = float(str(prix).replace(",", ".")) if prix not in (None, "") else None
    except ValueError:
        prix = None
    if prix and prix > 0:
        ext_maj_prix(c, [{"CodeProduit": ref, "PrixTarif": prix}])
    c.commit()
    url = str(corps.get("url") or "")
    _ext.cmd_save_choice(
        cfg,
        ref,
        {"source": source, "note": "", "ean": ean, "diviseur": "", "supprimer": False, "urls": {source: url} if url else {}},
    )
    if prix and prix > 0:
        _ext.cmd_record_price(cfg, ref, source, prix)
    a = dict(c.execute("SELECT ref, designation, prix_tarif, prix_vente FROM articles WHERE ref=?", (ref,)).fetchone())
    return {"ok": True, "article": a}


def ext_maj_prix(c, rows):
    """Prix fournisseurs choisis dans l'extension -> articles du catalogue (achat, revient, vente recalculés
    avec la remise, les frais généraux et la marge de chaque article). Une sauvegarde avant (au plus une par heure)."""
    if not rows:
        return {"updated": 0, "skipped": 0}
    if _time.time() - _EXT_SAUVEGARDE["t"] > 3600:
        db.sauvegarder("avant_prix_fournisseurs")
        _EXT_SAUVEGARDE["t"] = _time.time()
    coef_def = (lire_parametres(c).get("catalogue") or {}).get("coef_marge_defaut") or 1.3
    PREFIXES = {"(S)": "Sonepar", "(R)": "Rexel", "(M)": "Matériel-Elec", "(B)": "Bricomarché"}
    faits = sautes = 0
    for row in rows:
        ref = row.get("CodeProduit")
        a = c.execute("SELECT * FROM articles WHERE ref=?", (ref,)).fetchone() if ref is not None else None
        if not a:
            sautes += 1
            continue
        a = dict(a)
        desc = row.get("DescriptionProduit")
        champs = {}
        if desc is not None:
            # « (ARTICLE A SUPPRIMER) » en tête : l'article est archivé (et réactivé si la mention est retirée) ;
            # préfixe (S)/(R)/(M)/(B) : le fournisseur de l'article. La désignation garde son texte, sans ces mentions.
            champs["actif"] = 0 if "A SUPPRIMER" in sans_accents_maj(desc) else 1
            propre = re.sub(r"^\s*\(\s*ARTICLE A SUPPRIMER\s*\)\s*", "", desc, flags=re.I)
            m = re.match(r"^\s*(\([SRMB]\))\s*", propre)
            if m:
                champs["fournisseur"] = PREFIXES[m.group(1)]
                propre = propre[m.end() :]
            if propre.strip():
                champs["designation"] = propre
        if row.get("PrixTarif") is not None:
            tarif = float(row["PrixTarif"])
            achat = round(tarif * (1 - float(a.get("remise") or 0) / 100), 2)
            if not a.get("coef_marge"):
                a["coef_marge"] = coef_def
            champs.update(prix_tarif=tarif, prix_achat=achat, prix_vente=vente_article(a, achat), coef_marge=a["coef_marge"])
        if not champs:
            sautes += 1
            continue
        champs["maj_le"] = maintenant()
        c.execute("UPDATE articles SET %s WHERE id=?" % ", ".join("%s=?" % k for k in champs), list(champs.values()) + [a["id"]])
        faits += 1
    c.commit()
    return {"updated": faits, "skipped": sautes}


def sans_accents_maj(t):
    import unicodedata

    return "".join(ch for ch in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(ch) != "Mn").upper()
