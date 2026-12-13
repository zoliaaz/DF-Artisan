# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Accès depuis les autres appareils du réseau local (tablette, téléphone…), à la demande :
# - fermé à chaque démarrage ; ouvert ou fermé par le bouton de la colonne de gauche, depuis le PC seulement ;
# - si un mot de passe DF artisan existe, un appareil du réseau doit toujours se connecter (sinon : le bouton seul protège) ;
# - depuis un autre appareil, rien qui agisse sur le PC lui-même (fenêtres, fichiers, quitter, sécurité).
# Le serveur principal reste sur 127.0.0.1 ; l'accès réseau ajoute un serveur sur chaque adresse privée du PC.
# ---------------------------------------------------------------------------
import ipaddress as _ip  # noqa: E402
import socket as _socket  # noqa: E402
import qr as _qr  # noqa: E402

ACCES_RESEAU = {"serveurs": [], "adresses": []}
REQUETE = threading.local()

# routes refusées aux autres appareils (elles agissent sur le PC, ou sur la sécurité)
ROUTES_PC_SEULEMENT = (
    "/api/quitter",
    "/api/choisir-fichier",
    "/api/fichier/ouvrir",
    "/api/pdf/ouvrir",
    "/api/reseau",
    "/api/donnees/",
    "/api/securite/recuperer",
    "/api/securite/definir",
    "/api/securite/changer",
    "/api/securite/code",
    "/api/securite/options",
    "/api/securite/retirer",
    "/api/symboles/ouvrir",
    "/api/grammalecte/installer",
    "/api/profils/",
    "/api/import/excel",
    "/api/import/excel/",
    "/api/tableau/pdf",
)


def adresses_locales():
    """Adresses IPv4 privées du PC sur le réseau local (192.168…, 10…, 172.16-31…)."""
    ips = set()
    try:
        s = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
        s.connect(("192.0.2.1", 80))  # (aucun envoi : sert seulement à connaître l'adresse de sortie)
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        ips.update(_socket.gethostbyname_ex(_socket.gethostname())[2])
    except OSError:
        pass
    out = []
    for a in ips:
        try:
            x = _ip.ip_address(a)
        except ValueError:
            continue
        if x.version == 4 and x.is_private and not x.is_loopback and not x.is_link_local:
            out.append(a)
    return sorted(out)


def types_connexions():
    """{adresse IPv4: (genre, nom de la connexion)} ; genre = "wifi", "cable" ou "" (inconnu).
    Windows : PowerShell (Get-NetIPAddress / Get-NetAdapter) ; Linux : /sys/class/net."""
    import subprocess

    out = {}
    try:
        if os.name == "nt":
            cmd = (
                "Get-NetIPAddress -AddressFamily IPv4 | ForEach-Object { $a = Get-NetAdapter -InterfaceIndex $_.InterfaceIndex -ErrorAction SilentlyContinue; "
                "'{0}|{1}|{2}|{3}' -f $_.IPAddress, $a.PhysicalMediaType, $a.InterfaceDescription, $_.InterfaceAlias }"
            )
            r = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            for ligne in (r.stdout or "").splitlines():
                p = ligne.strip().split("|")
                if len(p) < 4:
                    continue
                media, desc, nom = p[1].lower(), p[2].lower(), p[3]
                if (
                    "802.11" in media
                    or "wireless" in desc
                    or "wi-fi" in desc
                    or "wifi" in desc
                    or "wlan" in nom.lower()
                    or "wi-fi" in nom.lower()
                ):
                    genre = "wifi"
                elif "802.3" in media or "ethernet" in desc or "ethernet" in nom.lower():
                    genre = "cable"
                else:
                    genre = ""
                out[p[0]] = (genre, nom)
        else:
            r = subprocess.run(["ip", "-o", "-4", "addr", "show"], capture_output=True, text=True, timeout=5)
            for ligne in (r.stdout or "").splitlines():
                p = ligne.split()
                if len(p) < 4:
                    continue
                nom, ip = p[1], p[3].split("/")[0]
                genre = (
                    "wifi"
                    if os.path.isdir("/sys/class/net/%s/wireless" % nom)
                    else "cable" if os.path.exists("/sys/class/net/%s/device" % nom) else ""
                )
                out[ip] = (genre, nom)
    except Exception:
        pass
    return out


def requete_distante(handler):
    return handler.client_address[0] not in ("127.0.0.1", "::1", "::ffff:127.0.0.1")


def hote_reseau_valide(hote):
    return bool(ACCES_RESEAU["serveurs"]) and hote in ACCES_RESEAU["adresses"]


def etat_reseau():
    return {
        "actif": bool(ACCES_RESEAU["serveurs"]),
        "port": PORT,
        "adresses": ["http://%s:%d/" % (a, PORT) for a in ACCES_RESEAU["adresses"]],
        # (QR code de chaque adresse : la tablette la lit avec son appareil photo)
        "qr": [_qr.svg("http://%s:%d/" % (a, PORT)) for a in ACCES_RESEAU["adresses"]],
        # (Wi-Fi ou câble réseau, pour chaque adresse : relevé à l'ouverture de l'accès)
        "connexions": [ACCES_RESEAU.get("types", {}).get(a, ("", "")) for a in ACCES_RESEAU["adresses"]],
        "mot_de_passe": bool(db.lire_securite().get("emballages")),
        "distant": bool(getattr(REQUETE, "distant", False)),
    }


def fermer_acces_reseau():
    for s in ACCES_RESEAU["serveurs"]:
        try:
            s.shutdown()
            s.server_close()
        except Exception:
            pass
    ACCES_RESEAU.update(serveurs=[], adresses=[])


def ouvrir_acces_reseau():
    fermer_acces_reseau()
    adresses = adresses_locales()
    if not adresses:
        raise ErreurUtilisateur("Ce PC n'a pas d'adresse sur un réseau local (Wi-Fi ou câble) : pas d'accès possible.")
    ouverts, erreurs = [], []
    for a in adresses:
        try:
            s = ThreadingHTTPServer((a, PORT), Gestionnaire)
        except OSError as e:
            erreurs.append("%s : %s" % (a, e))
            continue
        threading.Thread(target=s.serve_forever, daemon=True).start()
        ACCES_RESEAU["serveurs"].append(s)
        ouverts.append(a)
    ACCES_RESEAU["adresses"] = ouverts
    ACCES_RESEAU["types"] = types_connexions()
    if not ouverts:
        raise ErreurUtilisateur("Ouverture impossible : " + "; ".join(erreurs))


@route("GET", r"/api/reseau")
def r_reseau_etat(c, corps, q):
    return etat_reseau()


@route("POST", r"/api/reseau")
def r_reseau(c, corps, q):
    """Ouvrir ou fermer l'accès des autres appareils du réseau local (depuis le PC seulement)."""
    if corps.get("actif"):
        ouvrir_acces_reseau()
    else:
        fermer_acces_reseau()
    return etat_reseau()
