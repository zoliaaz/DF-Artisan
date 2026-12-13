# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Correcteur Grammalecte (orthographe, grammaire, conjugaison) : programme SÉPARÉ, sous licence GPL v3
# (Olivier R., https://grammalecte.net), téléchargé à part par l'utilisateur et rangé dans le dossier
# « grammalecte » du programme. DF artisan ne l'inclut pas : il lance son serveur (grammalecte-server.py)
# dans un autre processus, sur le PC, et lui envoie les textes à vérifier.
# ---------------------------------------------------------------------------
import atexit

URL_GRAMMALECTE = "https://www.grammalecte.net/zip/Grammalecte-fr-v2.3.0.zip"
_GL = {"proc": None, "port": None, "verrou": threading.Lock(), "suggestions": {}}


def dossier_grammalecte():
    return os.path.join(db.RACINE, "grammalecte")


def etat_grammalecte():
    d = dossier_grammalecte()
    ok = os.path.isfile(os.path.join(d, "grammalecte-server.py"))
    version = ""
    if ok:
        try:
            with open(os.path.join(d, "grammalecte", "fr", "gc_engine.py"), encoding="utf-8") as f:
                m = re.search(r'^version\s*=\s*"([^"]+)"', f.read(), re.M)
                version = m.group(1) if m else ""
        except OSError:
            pass
    return {"installe": ok, "version": version, "dossier": d, "url": URL_GRAMMALECTE}


@route("GET", r"/api/grammalecte/etat")
def r_grammalecte_etat(c, corps, q):
    return etat_grammalecte()


@route("POST", r"/api/grammalecte/installer")
def r_grammalecte_installer(c, corps, q):
    """Installe Grammalecte depuis grammalecte.net, ou depuis un fichier .zip déjà téléchargé (« chemin »)."""
    import io
    import shutil
    import urllib.request
    import zipfile
    chemin = str(corps.get("chemin") or "").strip().strip('"')
    try:
        if chemin:
            with open(chemin, "rb") as f:
                brut = f.read()
        else:
            req = urllib.request.Request(URL_GRAMMALECTE, headers={"User-Agent": "DF-artisan"})
            with urllib.request.urlopen(req, timeout=180) as r:
                brut = r.read()
    except OSError as e:
        raise ErreurUtilisateur("Téléchargement impossible (%s). Téléchargez le fichier vous-même (%s), puis « Installer depuis un fichier .zip »." % (e, URL_GRAMMALECTE))
    try:
        z = zipfile.ZipFile(io.BytesIO(brut))
    except zipfile.BadZipFile:
        raise ErreurUtilisateur("Ce fichier n'est pas un .zip valide.")
    noms = z.namelist()
    serv = [n for n in noms if n.replace("\\", "/").split("/")[-1] == "grammalecte-server.py"]
    if not serv:
        raise ErreurUtilisateur("Ce .zip ne contient pas grammalecte-server.py : prenez la version « serveur / CLI » de Grammalecte.")
    prefixe = serv[0][:-len("grammalecte-server.py")]
    arreter_grammalecte()
    d = dossier_grammalecte()
    tmp = d + ".nouveau"
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    for n in noms:
        if not n.startswith(prefixe) or n.endswith("/"):
            continue
        rel = n[len(prefixe):]
        if ".." in rel.replace("\\", "/").split("/"):
            continue
        cible = os.path.join(tmp, *rel.replace("\\", "/").split("/"))
        os.makedirs(os.path.dirname(cible), exist_ok=True)
        with z.open(n) as src, open(cible, "wb") as dst:
            shutil.copyfileobj(src, dst)
    arreter_orphelin()
    shutil.rmtree(d, ignore_errors=True)
    try:
        os.replace(tmp, d)
    except OSError:
        # dossier encore utilisé (Windows : un ancien Grammalecte lancé depuis ce dossier) : on écrase les fichiers
        shutil.copytree(tmp, d, dirs_exist_ok=True)
        shutil.rmtree(tmp, ignore_errors=True)
    return etat_grammalecte()


def _fichier_lance():
    """« pid port » du Grammalecte lancé par DF artisan : retrouvé au prochain démarrage s'il tourne encore
    (DF artisan arrêté brutalement), pour le réutiliser ou l'arrêter au lieu d'en lancer un de plus."""
    return os.path.join(db.DOSSIER_DONNEES, "grammalecte_lance.txt")


def _lance_precedent():
    try:
        with open(_fichier_lance(), encoding="utf-8") as f:
            pid, port = (int(x) for x in f.read().split()[:2])
        return pid, port
    except (OSError, ValueError):
        return None, None


def _repond(port):
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/get_options/fr" % port, timeout=2) as r:
            return b"values" in r.read()
    except Exception:
        return False


def _tuer_arbre(pid):
    """Arrête Grammalecte et ses sous-processus (il en lance pour la vérification)."""
    try:
        if os.name == "nt":
            import subprocess
            subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=0x08000000, timeout=15)
        else:
            import signal
            os.killpg(pid, signal.SIGTERM)   # (lancé dans son propre groupe de processus)
    except Exception:
        try:
            import signal
            os.kill(pid, signal.SIGTERM)
        except Exception:
            pass


def arreter_orphelin():
    """Arrête un Grammalecte resté d'un lancement précédent (seulement s'il répond bien comme Grammalecte)."""
    pid, port = _lance_precedent()
    p = _GL.get("proc")
    if pid and port and not (p and p.pid == pid) and _repond(port):
        _tuer_arbre(pid)
    try:
        os.remove(_fichier_lance())
    except OSError:
        pass


def arreter_grammalecte():
    p = _GL.get("proc")
    if p and p.poll() is None:
        _tuer_arbre(p.pid)
        try:
            p.wait(5)
        except Exception:
            pass
        try:
            os.remove(_fichier_lance())
        except OSError:
            pass
    _GL.update(proc=None, port=None)


atexit.register(arreter_grammalecte)


def _gl_appel(chemin, donnees=None, delai=30):
    import urllib.parse
    import urllib.request
    url = "http://127.0.0.1:%d%s" % (_GL["port"], chemin)
    data = urllib.parse.urlencode(donnees).encode("utf-8") if donnees is not None else None
    with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=delai) as r:
        return json.loads(r.read().decode("utf-8"))


def demarrer_grammalecte():
    """Lance le serveur de Grammalecte (une fois), dans son propre processus, et attend qu'il réponde."""
    with _GL["verrou"]:
        p = _GL.get("proc")
        if p and p.poll() is None and _GL.get("port"):
            return
        d = dossier_grammalecte()
        if not os.path.isfile(os.path.join(d, "grammalecte-server.py")):
            raise ErreurUtilisateur("Le correcteur Grammalecte n'est pas installé (Paramètres > Général > Correcteur).")
        import socket
        import subprocess
        s = socket.socket()
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
        s.close()
        python = sys.executable
        if os.name == "nt" and python.lower().endswith("pythonw.exe"):
            python = python[:-len("pythonw.exe")] + "python.exe"
        # (lancé depuis le dossier du programme, pas depuis celui de Grammalecte : ce dossier reste remplaçable)
        opts = {"cwd": db.RACINE, "stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        if os.name == "nt":
            opts["creationflags"] = 0x08000000   # CREATE_NO_WINDOW
        else:
            opts["start_new_session"] = True
        arreter_orphelin()
        _GL["proc"] = subprocess.Popen([python, os.path.join(d, "grammalecte-server.py"), "-ht", "127.0.0.1", "-p", str(port), "-mp", "1"], **opts)
        _GL["port"] = port
        try:
            with open(_fichier_lance(), "w", encoding="utf-8") as f:
                f.write("%d %d" % (_GL["proc"].pid, port))
        except OSError:
            pass
        import time
        for _ in range(120):
            if _GL["proc"].poll() is not None:
                _GL.update(proc=None, port=None)
                raise ErreurUtilisateur("Grammalecte n'a pas pu démarrer (réinstallez-le depuis Paramètres > Général).")
            try:
                _gl_appel("/get_options/fr", delai=2)
                return
            except Exception:
                time.sleep(0.5)
        arreter_grammalecte()
        raise ErreurUtilisateur("Grammalecte ne répond pas.")


def _gl_suggestions(mot):
    cache = _GL["suggestions"]
    if mot not in cache:
        import urllib.parse
        try:
            cache[mot] = (_gl_appel("/suggest/fr/" + urllib.parse.quote(mot), delai=10).get("suggestions") or [])[:6]
        except Exception:
            cache[mot] = []
    return cache[mot]


@route("POST", r"/api/grammalecte/verifier")
def r_grammalecte_verifier(c, corps, q):
    """textes : liste de textes (lignes séparées par \\n) ; renvoie pour chacun ses fautes :
    {debut, fin, type: orthographe | grammaire, message, suggestions} (positions dans le texte envoyé)."""
    demarrer_grammalecte()
    out = []
    for texte in corps.get("textes") or []:
        texte = str(texte or "")
        fautes = []
        if texte.strip():
            debuts, n = [], 0
            for ligne in texte.split("\n"):
                debuts.append(n)
                n += len(ligne) + 1
            try:
                r = _gl_appel("/gc_text/fr", {"text": texte, "tf": "false"})
            except Exception:
                arreter_grammalecte()
                demarrer_grammalecte()
                r = _gl_appel("/gc_text/fr", {"text": texte, "tf": "false"})
            for p in r.get("data") or []:
                base = debuts[p["iParagraph"] - 1] if 0 < p.get("iParagraph", 0) <= len(debuts) else 0
                for e in p.get("lGrammarErrors") or []:
                    fautes.append({"debut": base + e["nStart"], "fin": base + e["nEnd"], "type": "grammaire",
                                   "message": e.get("sMessage") or "", "suggestions": (e.get("aSuggestions") or [])[:6]})
                for e in p.get("lSpellingErrors") or []:
                    mot = e.get("sValue") or texte[base + e["nStart"]:base + e["nEnd"]]
                    fautes.append({"debut": base + e["nStart"], "fin": base + e["nEnd"], "type": "orthographe",
                                   "message": "Mot inconnu du dictionnaire : « %s »." % mot, "suggestions": _gl_suggestions(mot)})
        # les champs automatiques {{echeancier}}, {{debut_travaux}}… ne sont pas des fautes
        champs = [(m.start(), m.end()) for m in re.finditer(r"\{\{[^{}]*\}\}", texte)]
        if champs:
            fautes = [f for f in fautes if not any(f["debut"] < fin and f["fin"] > deb for deb, fin in champs)]
        fautes.sort(key=lambda f: f["debut"])
        out.append(fautes)
    return {"resultats": out}
