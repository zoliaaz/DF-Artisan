# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


@route("GET", r"/api/parametres")
def r_params(c, corps, q):
    p = params_courants(c)
    p["champs"] = [{"groupe": g, "nom": n, "libelle": l, "exemple": e} for g, n, l, e in LISTE_CHAMPS]
    # champs libres nommés dans les Paramètres : {{libre1}} … {{libre5}}
    noms = (p.get("devis") or {}).get("champs_libres") or []
    for i in range(NB_CHAMPS_LIBRES):
        nom = str(noms[i]).strip() if i < len(noms) and noms[i] else ""
        if nom:
            p["champs"].append({"groupe": "Champs libres", "nom": "libre%d" % (i + 1), "libelle": nom, "exemple": ""})
    p["chemin_base"] = db.CHEMIN_DB
    p["profil_essai"] = db.PROFIL_ESSAI
    return p


@route("PUT", r"/api/parametres")
def r_params_ecrire(c, corps, q):
    # page Paramètres ouverte dans un autre onglet avec des paramètres plus anciens : on n'écrase pas
    connue = corps.pop("_maj_connue", None)
    actuelle = c.execute("SELECT valeur FROM parametres WHERE cle='maj_parametres'").fetchone()
    actuelle = json.loads(actuelle["valeur"]) if actuelle else ""
    if connue is not None and actuelle and connue != actuelle:
        raise ErreurUtilisateur(
            "Les paramètres ont été modifiés dans un autre onglet (ou une autre fenêtre) depuis l'ouverture de cette page : "
            "ils ne sont pas enregistrés ici, pour ne pas écraser ces changements. Rechargez la page (F5), puis refaites vos modifications."
        )
    # civilités renommées dans les Paramètres : les clients qui avaient l'ancienne prennent la nouvelle
    g = corps.get("general") if isinstance(corps.get("general"), dict) else {}
    for ancien, nouveau in g.pop("_civilites_renommees", None) or []:
        if ancien and nouveau and ancien != nouveau:
            for table in ("clients", "client_contacts"):
                c.execute("UPDATE %s SET civilite=? WHERE civilite=?" % table, (str(nouveau), str(ancien)))
    for cle in ("texte_conditions", "texte_libre", "mention_autoliquidation", "mention_tva_reduite"):
        txt = (corps.get("devis") or {}).get(cle)
        inconnus = champs_inconnus(txt)
        if inconnus:
            raise ErreurUtilisateur("Champ inconnu dans le texte : {{%s}}" % "}}, {{".join(inconnus))
    # modèles des documents libres : enregistrés par leurs propres routes (la page Paramètres en a une copie peut-être ancienne)
    if isinstance(corps.get("catalogue"), dict):
        corps["catalogue"].pop("documents_libres", None)
    dv = corps.get("devis") or {}
    # en-tête / pied de page personnalisés : le texte des zones est nettoyé (mises en forme simples seulement)
    for m in dv.get("modeles_mise_en_page") or []:
        mp = m.get("mp") if isinstance(m, dict) else None
        if isinstance(mp, dict):
            for partie in ("entete", "pied"):
                for z in (mp.get(partie) or {}).get("zones") or []:
                    if isinstance(z, dict) and z.get("type") == "texte":
                        z["html"] = nettoyer_html(z.get("html") or "")
    if "feuille_tva_html" in dv:
        # feuille d'information TVA réduite modifiée dans les Paramètres ("" = texte d'origine)
        dv["feuille_tva_html"] = nettoyer_html(dv["feuille_tva_html"] or "", document=True).strip()
    for cle in ("mention_tva_reduite", "mention_tva_debits"):
        inconnus = champs_inconnus((corps.get("facture") or {}).get(cle))
        if inconnus:
            raise ErreurUtilisateur("Champ inconnu dans le texte : {{%s}}" % "}}, {{".join(inconnus))
    ecrire_parametres(c, corps)
    # (largeurs et tris des colonnes des listes, notés tout seuls : pas un changement de paramètres)
    if not (set(corps) <= {"general"} and set(corps.get("general") or {}) <= {"colonnes", "largeurs", "tris"}):
        c.execute(
            "INSERT OR REPLACE INTO parametres(cle, valeur) VALUES ('maj_parametres', ?)",
            (json.dumps(maintenant() + "." + os.urandom(3).hex()),),
        )
    return r_params(c, {}, q)
