# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.


def ouvrir_interface(url=None):
    """Ouvre DF artisan : dans sa propre fenêtre (Edge ou Chrome en « mode application » : sans onglets ni barre
    d'adresse, barre des tâches visible, profil à part sans extensions ni historique) si c'est coché dans Paramètres > Général, sinon dans Firefox (ou le
    navigateur par défaut)."""
    import subprocess

    url = url or "http://localhost:%d/" % PORT
    try:
        c = connexion()
        try:
            general = lire_parametres(c).get("general", {})
        finally:
            c.close()
    except Exception:
        general = {}
    if general.get("fenetre_application"):
        exe = None
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            for rel in (("Microsoft", "Edge", "Application", "msedge.exe"), ("Google", "Chrome", "Application", "chrome.exe")):
                if base and not exe and os.path.isfile(os.path.join(base, *rel)):
                    exe = os.path.join(base, *rel)
        if not exe and os.name != "nt":
            import shutil

            exe = next(
                (shutil.which(n) for n in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser") if shutil.which(n)),
                None,
            )
        if exe:
            try:
                # profil à part : ni les extensions, ni l'historique, ni les mots de passe du navigateur habituel
                base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".config")
                profil = os.path.join(base, "DF artisan", "fenetre")
                os.makedirs(profil, exist_ok=True)
                # (?fenetre=1 : la page met le numéro de version dans le titre de la fenêtre)
                url_app = url + ("&" if "?" in url else "?") + "fenetre=1"
                subprocess.Popen(
                    [
                        exe,
                        "--app=" + url_app,
                        "--start-maximized",
                        "--user-data-dir=" + profil,
                        "--disable-extensions",
                        "--no-first-run",
                        "--no-default-browser-check",
                        "--disable-sync",
                    ],
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                return
            except OSError:
                pass
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            ff = os.path.join(base or "", "Mozilla Firefox", "firefox.exe")
            if base and os.path.isfile(ff):
                try:
                    subprocess.Popen([ff, url])
                    return
                except OSError:
                    pass
    webbrowser.open(url)


# ---------------------------------------------------------------------------
# Suivi des factures (entrées / sorties) : routes /api/suivi/… (suivi_web.py)
# ---------------------------------------------------------------------------
def _document_par_id(did):
    cx = connexion()
    try:
        return document_complet(cx, int(did))
    finally:
        cx.close()


suivi_web.installer(route, ErreurUtilisateur, fenetre_choix, _document_par_id)


class Gestionnaire(BaseHTTPRequestHandler):
    server_version = "DF-artisan/" + VERSION

    def log_message(self, fmt, *args):  # console silencieuse (sauf erreurs)
        pass

    def _hote_valide(self):
        hote = (self.headers.get("Host") or "").split(":")[0]
        if requete_distante(self):  # autre appareil du réseau : seulement si l'accès est ouvert (bouton du PC)
            return hote_reseau_valide(hote)
        return hote in ("localhost", "127.0.0.1")

    def _envoyer(self, code, corps, type_mime="application/json; charset=utf-8", cookie=None):
        if not isinstance(corps, (bytes, bytearray)):
            corps = json.dumps(corps, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.send_header("Content-Type", type_mime)
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(corps)

    def _api(self, methode):
        if not self._hote_valide():
            return self._envoyer(403, {"erreur": "Accès refusé"})
        # protection : une page web extérieure ne peut pas envoyer cet en-tête à notre serveur
        if methode != "GET" and self.headers.get("X-BatiDevis") != "1":
            return self._envoyer(403, {"erreur": "Requête refusée"})
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        REQUETE.distant = requete_distante(self)
        if REQUETE.distant:
            # autre appareil : jamais ce qui agit sur le PC lui-même ; connecté si un mot de passe existe
            if any(url.path == p or (p.endswith("/") and url.path.startswith(p)) for p in ROUTES_PC_SEULEMENT) and not (
                url.path == "/api/reseau" and methode == "GET"
            ):
                return self._envoyer(403, {"erreur": "Possible seulement sur le PC où DF artisan est lancé."})
            if url.path not in ROUTES_LIBRES and db.lire_securite().get(
                "emballages"
            ):  # (mot de passe défini : connexion obligatoire)
                cookie = dict(x.strip().split("=", 1) for x in (self.headers.get("Cookie") or "").split(";") if "=" in x)
                if not jeton_valide(cookie.get("dfa_session")):
                    return self._envoyer(401, {"erreur": "Mot de passe DF artisan demandé.", "verrou": True})
        # logiciel protégé par mot de passe : il faut être connecté (cookie), ou le laissez-passer de la page du PDF
        if url.path not in ROUTES_LIBRES and verrou_actif():
            cookie = dict(x.strip().split("=", 1) for x in (self.headers.get("Cookie") or "").split(";") if "=" in x)
            if not (jeton_valide(cookie.get("dfa_session")) or jeton_valide(self.headers.get("X-Jeton"))):
                return self._envoyer(401, {"erreur": "DF artisan est verrouillé : mot de passe demandé.", "verrou": True})
        corps = {}
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            try:
                corps = json.loads(self.rfile.read(n).decode("utf-8"))
            except ValueError:
                return self._envoyer(400, {"erreur": "Données illisibles"})
        for m, motif, f in ROUTES:
            if m != methode:
                continue
            ok = motif.match(url.path)
            if ok:
                c = connexion()
                ENVOIS_APRES.ids = []
                try:
                    res = f(c, corps, q, *ok.groups())
                    try:
                        c.commit()
                    except sqlite3.ProgrammingError:
                        pass  # (connexion déjà fermée par la route : changement de base)
                    # factures validées à envoyer à la plateforme agréée (mode automatique) : une fois enregistrées
                    for did in ENVOIS_APRES.ids:
                        threading.Thread(target=envoyer_facture_pa, args=(did,), daemon=True).start()
                    if isinstance(res, tuple):  # (octets, type) : fichier (XML Factur-X…)
                        return self._envoyer(200, res[0], res[1])
                    if isinstance(res, dict) and res.get("_jeton"):
                        return self._envoyer(
                            200,
                            {k: v for k, v in res.items() if k != "_jeton"},
                            cookie="dfa_session=%s; Path=/; HttpOnly; SameSite=Strict" % res["_jeton"],
                        )
                    return self._envoyer(200, res)
                except ErreurUtilisateur as e:
                    c.rollback()
                    return self._envoyer(400, {"erreur": str(e)})
                except Exception as e:
                    c.rollback()
                    traceback.print_exc()
                    journal_erreur(traceback.format_exc())
                    return self._envoyer(500, {"erreur": "Erreur interne : %s" % e})
                finally:
                    c.close()
        return self._envoyer(404, {"erreur": "Adresse inconnue : %s" % url.path})

    def _statique(self):
        if not self._hote_valide():
            return self._envoyer(403, b"Acces refuse", "text/plain")
        chemin = urlparse(self.path).path
        if chemin == "/":
            chemin = "/index.html"
        base = WEB
        fichier = os.path.normpath(os.path.join(base, chemin.lstrip("/")))
        if not fichier.startswith(base) or not os.path.isfile(fichier):
            return self._envoyer(404, b"Introuvable", "text/plain")
        with open(fichier, "rb") as f:
            data = f.read()
        self._envoyer(200, data, TYPES_MIME.get(os.path.splitext(fichier)[1].lower(), "application/octet-stream"))

    def do_GET(self):
        if self.path.startswith("/api/"):
            return self._api("GET")
        return self._statique()

    def do_POST(self):
        return self._api("POST")

    def do_PUT(self):
        return self._api("PUT")

    def do_DELETE(self):
        return self._api("DELETE")


def journal_erreur(texte):
    try:
        with open(os.path.join(db.DOSSIER_DONNEES, "erreurs.log"), "a", encoding="utf-8") as f:
            f.write("---- %s\n%s\n" % (maintenant(), texte))
    except Exception:
        pass


def main():
    if sys.stdout is None or sys.stderr is None:
        # lancé sans fenêtre (pythonw) : les messages vont dans donnees\journal.txt
        try:
            os.makedirs(db.DOSSIER_DONNEES, exist_ok=True)
            f = open(os.path.join(db.DOSSIER_DONNEES, "journal.txt"), "a", encoding="utf-8", buffering=1)
            sys.stdout = sys.stdout or f
            sys.stderr = sys.stderr or f
        except OSError:
            pass
    db.initialiser()
    sauvegarde = db.sauvegarde_auto("demarrage")
    copie = None
    if sauvegarde:  # (la copie supplémentaire suit la même case)
        c = connexion()
        try:
            copie = db.copier_vers(lire_parametres(c).get("general", {}).get("dossier_copie"))
        finally:
            c.close()
    serveur = None
    if "--relance" in sys.argv:
        # après une mise à jour : l'ancienne version libère le port dans un instant
        import time

        for _ in range(60):
            try:
                serveur = ThreadingHTTPServer(("127.0.0.1", PORT), Gestionnaire)
                break
            except OSError:
                time.sleep(0.25)
    try:
        serveur = serveur or ThreadingHTTPServer(("127.0.0.1", PORT), Gestionnaire)
    except OSError:
        # déjà lancé (deuxième double-clic) : on ouvre simplement la page
        print("DF artisan tourne déjà : ouverture de la page.")
        ouvrir_interface()
        return
    print("DF artisan %s — http://localhost:%d/" % (VERSION, PORT))
    print("Base de données : %s" % db.CHEMIN_DB)
    if sauvegarde:
        print("Sauvegarde du jour : %s" % sauvegarde)
    if copie:
        print("Copie supplémentaire : %s" % copie)
    # icône dans la zone de notification (Windows, réglage activé par défaut)
    c = connexion()
    try:
        icone_ok = lire_parametres(c).get("general", {}).get("icone_notification", True) is not False
    finally:
        c.close()
    if icone_ok:
        url = "http://localhost:%d/" % PORT
        zone_notif.demarrer(
            "DF artisan %s" % VERSION,
            lambda: ouvrir_interface(url),
            lambda: arreter_logiciel(0),
            os.path.join(os.path.dirname(os.path.abspath(__file__)), "icone.ico"),
        )
    threading.Thread(target=communes_au_demarrage, daemon=True).start()
    if "--sans-navigateur" not in sys.argv:
        threading.Timer(0.8, ouvrir_interface).start()
    try:
        serveur.serve_forever()
    except KeyboardInterrupt:
        pass
