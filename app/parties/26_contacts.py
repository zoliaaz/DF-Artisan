# Partie de serveur.py : chargée dans le même espace de noms que serveur.py (voir PARTIES dans serveur.py).
# Les fonctions et constantes des autres parties sont donc utilisables directement.

# ---------------------------------------------------------------------------
# Contacts : import et export manuels (Google Contacts, Outlook, téléphone…) en vCard (.vcf) ou CSV.
# Pas de connexion à Google : on exporte un fichier d'un côté, on l'importe de l'autre.
# ---------------------------------------------------------------------------
import csv
import io


def _sans_acc(t):
    import unicodedata

    return "".join(ch for ch in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(ch) != "Mn").lower().strip()


def _chiffres(t):
    d = re.sub(r"\D", "", str(t or ""))
    if d.startswith("33") and len(d) == 11:
        d = "0" + d[2:]
    return d


def _est_portable(t):
    return _chiffres(t)[:2] in ("06", "07")


def _vcard_valeur(v):
    return v.replace("\\n", "\n").replace("\\N", "\n").replace("\\,", ",").replace("\\;", ";").replace("\\\\", "\\")


def lire_vcard(texte):
    """Fiches vCard (2.1, 3.0, 4.0) -> contacts {nom, prenom, societe, civilite, adresse, cp, ville, email, telephone, portable, notes}."""
    # lignes repliées (une ligne qui commence par un espace continue la précédente)
    lignes = []
    for l in texte.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if l[:1] in (" ", "\t") and lignes:
            lignes[-1] += l[1:]
        elif l.strip():
            lignes.append(l)
    out, cur = [], None
    for l in lignes:
        if ":" not in l:
            continue
        cle, val = l.split(":", 1)
        nom = cle.split(";")[0].split(".")[-1].upper()
        params = cle.upper()
        if "ENCODING=QUOTED-PRINTABLE" in params:
            import quopri

            val = quopri.decodestring(val.encode("latin-1", "replace")).decode("utf-8", "replace")
        if nom == "BEGIN":
            cur = {"tels": []}
        elif nom == "END" and cur is not None:
            out.append(cur)
            cur = None
        elif cur is None:
            continue
        elif nom == "N":
            p = [_vcard_valeur(x) for x in re.split(r"(?<!\\);", val)] + [""] * 5
            cur["nom"], cur["prenom"], cur["civilite"] = p[0], (p[1] + " " + p[2]).strip(), p[3]
        elif nom == "FN":
            cur["fn"] = _vcard_valeur(val)
        elif nom == "ORG":
            cur["societe"] = _vcard_valeur(val.split(";")[0])
        elif nom == "EMAIL" and not cur.get("email"):
            cur["email"] = val.strip()
        elif nom == "TEL":
            cur["tels"].append((params, val.strip()))
        elif nom == "ADR" and not cur.get("adresse"):
            p = [_vcard_valeur(x) for x in re.split(r"(?<!\\);", val)] + [""] * 7
            cur["adresse"] = "\n".join(x for x in (p[1], p[2]) if x.strip()).strip()
            cur["ville"], cur["cp"] = p[3].strip(), p[5].strip()
        elif nom == "NOTE":
            cur["notes"] = _vcard_valeur(val)
    for c in out:
        for params, t in c.pop("tels"):
            cle = "portable" if ("CELL" in params or _est_portable(t)) else "telephone"
            if not c.get(cle):
                c[cle] = t
        fn = c.pop("fn", "")
        if not c.get("nom") and not c.get("societe") and fn:
            c["nom"] = fn
    return out


# en-têtes reconnus dans les CSV (Google Contacts ancien et nouveau format, Outlook en français et en anglais)
_COLONNES_CSV = {
    "prenom": ["first name", "given name", "prenom"],
    "deuxieme": ["middle name", "additional name", "deuxieme prenom"],
    "nom": ["last name", "family name", "nom"],
    "fn": ["name", "nom complet", "display name"],
    "civilite": ["name prefix", "title", "titre", "civilite"],
    "societe": ["organization name", "organization 1 - name", "company", "societe", "entreprise"],
    "email": [
        "e-mail 1 - value",
        "e-mail address",
        "email address",
        "adresse de messagerie",
        "e-mail",
        "email",
        "adresse e-mail",
    ],
    "adresse": ["address 1 - street", "home street", "business street", "rue (domicile)", "rue (bureau)", "adresse"],
    "ville": ["address 1 - city", "home city", "business city", "ville (domicile)", "ville (bureau)", "ville"],
    "cp": [
        "address 1 - postal code",
        "home postal code",
        "business postal code",
        "code postal (domicile)",
        "code postal (bureau)",
        "code postal",
        "cp",
    ],
    "adresse_complete": ["address 1 - formatted"],
    "notes": ["notes", "remarques"],
}


def lire_csv_contacts(texte):
    texte = texte.lstrip("﻿")
    try:
        dialecte = csv.Sniffer().sniff(texte[:4000], delimiters=",;\t")
    except csv.Error:
        dialecte = csv.excel
    lignes = list(csv.reader(io.StringIO(texte), dialecte))
    if not lignes:
        return []
    entetes = [_sans_acc(x) for x in lignes[0]]
    idx = {}
    for cle, noms in _COLONNES_CSV.items():
        for n in noms:
            if n in entetes:
                idx[cle] = entetes.index(n)
                break
    # téléphones : toutes les colonnes « Phone n - Value », « Téléphone… », « Mobile… »
    tels = [
        (i, e)
        for i, e in enumerate(entetes)
        if re.match(r"(phone \d+ - value|.*telephone.*|mobile.*|.*phone$)", e) and "type" not in e and "label" not in e
    ]
    out = []
    for l in lignes[1:]:
        if not any(x.strip() for x in l):
            continue
        g = lambda k: (l[idx[k]].strip() if k in idx and idx[k] < len(l) else "")
        c = {k: g(k) for k in ("prenom", "nom", "civilite", "societe", "email", "adresse", "ville", "cp", "notes")}
        if g("deuxieme"):
            c["prenom"] = (c["prenom"] + " " + g("deuxieme")).strip()
        if not c["nom"] and not c["societe"] and g("fn"):
            c["nom"] = g("fn")
        if not c["adresse"] and g("adresse_complete"):
            m = re.search(r"(\d{5})\s+(.+)$", g("adresse_complete").replace("\n", " "))
            c["adresse"] = g("adresse_complete").split("\n")[0]
            if m and not c["cp"]:
                c["cp"], c["ville"] = m.group(1), m.group(2).strip()
        c["email"] = c["email"].split(":::")[0].strip()
        for i, e in tels:
            for t in (l[i] if i < len(l) else "").split(":::"):
                t = t.strip()
                if not t:
                    continue
                cle = "portable" if ("mobile" in e or "cell" in e or _est_portable(t)) else "telephone"
                if not c.get(cle):
                    c[cle] = t
        out.append(c)
    return out


def _vers_client(k):
    """Contact lu -> champs d'un client DF artisan."""
    v = {
        f: str(k.get(f) or "").strip()
        for f in ("civilite", "nom", "prenom", "societe", "adresse", "cp", "ville", "email", "telephone", "portable", "notes")
    }
    v["adresse"] = str(k.get("adresse") or "").strip()
    v["type"] = "professionnel" if v["societe"] and not v["prenom"] else "particulier"
    if not v["nom"] and not v["societe"] and v["email"]:
        v["nom"] = v["email"].split("@")[0]
    return v


def _cle_nom(v):
    return _sans_acc(" ".join(x for x in (v.get("societe") or "", v.get("nom") or "", v.get("prenom") or "") if x))


def _client_correspondant(clients, v):
    """Client déjà là : même e-mail, même téléphone, ou même nom (et prénom / société)."""
    em = (v.get("email") or "").lower()
    tels = {t[-9:] for t in (_chiffres(v.get("telephone")), _chiffres(v.get("portable"))) if len(t) >= 9}
    nomv = _cle_nom(v)
    for cl in clients:
        if em and em == (cl.get("email") or "").lower():
            return cl
        tc = {t[-9:] for t in (_chiffres(cl.get("telephone")), _chiffres(cl.get("portable"))) if len(t) >= 9}
        if tels & tc:
            return cl
        if nomv and nomv == _cle_nom(cl):
            return cl
    return None


@route("POST", r"/api/contacts/analyser")
def r_contacts_analyser(c, corps, q):
    """texte du fichier (.vcf ou .csv) -> liste : nouveau client, ou client existant et ce qui lui serait ajouté."""
    texte = str(corps.get("texte") or "")
    nomf = str(corps.get("nom_fichier") or "").lower()
    contacts = lire_vcard(texte) if (nomf.endswith(".vcf") or "BEGIN:VCARD" in texte[:2000].upper()) else lire_csv_contacts(texte)
    if not contacts:
        raise ErreurUtilisateur("Aucun contact trouvé dans ce fichier (vCard .vcf ou CSV de Google Contacts / Outlook).")
    clients = [dict(r) for r in c.execute("SELECT * FROM clients")]
    out = []
    for k in contacts:
        v = _vers_client(k)
        if not (v["nom"] or v["societe"]):
            continue
        cl = _client_correspondant(clients, v)
        ajouts = (
            {
                f: v[f]
                for f in ("civilite", "prenom", "societe", "adresse", "cp", "ville", "email", "telephone", "portable", "notes")
                if v.get(f) and cl and not str(cl.get(f) or "").strip()
            }
            if cl
            else {}
        )
        out.append(
            {"client": v, "existant_id": cl["id"] if cl else None, "existant_nom": nom_client(cl) if cl else "", "ajouts": ajouts}
        )
    return {"contacts": out}


@route("POST", r"/api/contacts/importer")
def r_contacts_importer(c, corps, q):
    """Crée les nouveaux clients ; pour les clients existants, ne remplit que les champs vides (rien n'est écrasé)."""
    crees = completes = 0
    for x in corps.get("contacts") or []:
        v = x.get("client") or {}
        if x.get("existant_id"):
            cl = ligne_client(c, int(x["existant_id"]))
            if not cl:
                continue
            ajouts = {
                f: str(v.get(f) or "").strip()
                for f in ("civilite", "prenom", "societe", "adresse", "cp", "ville", "email", "telephone", "portable", "notes")
                if str(v.get(f) or "").strip() and not str(cl.get(f) or "").strip()
            }
            if ajouts:
                c.execute(
                    "UPDATE clients SET %s, modifie_le=? WHERE id=?" % ", ".join("%s=?" % k for k in ajouts),
                    list(ajouts.values()) + [maintenant(), cl["id"]],
                )
                completes += 1
        else:
            api_client_enregistrer(
                c,
                {
                    k: v.get(k, "")
                    for k in (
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
                        "notes",
                    )
                },
            )
            crees += 1
    c.commit()
    return {"crees": crees, "completes": completes}


def _vcard_echapper(t):
    return str(t or "").replace("\\", "\\\\").replace("\n", "\\n").replace(",", "\\,").replace(";", "\\;")


@route("GET", r"/api/contacts/export")
def r_contacts_export(c, corps, q):
    """Tous les clients en vCard 3.0 (.vcf : Google Contacts, Outlook, téléphone) ou en CSV au format de Google Contacts."""
    fmt = (q.get("format") or "vcf").lower()
    clients = [dict(r) for r in c.execute("SELECT * FROM clients ORDER BY COALESCE(NULLIF(societe,''), nom) COLLATE NOCASE")]
    if fmt == "csv":
        f = io.StringIO()
        w = csv.writer(f)
        w.writerow(
            [
                "First Name",
                "Last Name",
                "Name Prefix",
                "Organization Name",
                "E-mail 1 - Label",
                "E-mail 1 - Value",
                "Phone 1 - Label",
                "Phone 1 - Value",
                "Phone 2 - Label",
                "Phone 2 - Value",
                "Address 1 - Label",
                "Address 1 - Street",
                "Address 1 - City",
                "Address 1 - Postal Code",
                "Address 1 - Country",
                "Notes",
                "Labels",
            ]
        )
        for cl in clients:
            w.writerow(
                [
                    cl.get("prenom") or "",
                    cl.get("nom") or "",
                    cl.get("civilite") or "",
                    cl.get("societe") or "",
                    "Work" if cl.get("email") else "",
                    cl.get("email") or "",
                    "Work" if cl.get("telephone") else "",
                    cl.get("telephone") or "",
                    "Mobile" if cl.get("portable") else "",
                    cl.get("portable") or "",
                    "Work" if (cl.get("adresse") or cl.get("ville")) else "",
                    cl.get("adresse") or "",
                    cl.get("ville") or "",
                    cl.get("cp") or "",
                    "France" if (cl.get("adresse") or cl.get("ville")) else "",
                    cl.get("notes") or "",
                    "DF artisan ::: * myContacts",
                ]
            )
        return {"nom": "clients_DF_artisan.csv", "contenu": "﻿" + f.getvalue(), "type": "text/csv"}
    blocs = []
    for cl in clients:
        l = [
            "BEGIN:VCARD",
            "VERSION:3.0",
            "N:%s;%s;;%s;"
            % (_vcard_echapper(cl.get("nom")), _vcard_echapper(cl.get("prenom")), _vcard_echapper(cl.get("civilite"))),
            "FN:%s" % _vcard_echapper(nom_client(cl)),
        ]
        if cl.get("societe"):
            l.append("ORG:%s" % _vcard_echapper(cl["societe"]))
        if cl.get("email"):
            l.append("EMAIL;TYPE=INTERNET:%s" % cl["email"])
        if cl.get("telephone"):
            l.append("TEL;TYPE=WORK,VOICE:%s" % cl["telephone"])
        if cl.get("portable"):
            l.append("TEL;TYPE=CELL:%s" % cl["portable"])
        if cl.get("adresse") or cl.get("ville"):
            l.append(
                "ADR;TYPE=WORK:;;%s;%s;;%s;France"
                % (_vcard_echapper(cl.get("adresse")), _vcard_echapper(cl.get("ville")), _vcard_echapper(cl.get("cp")))
            )
        if cl.get("notes"):
            l.append("NOTE:%s" % _vcard_echapper(cl["notes"]))
        l.append("CATEGORIES:DF artisan")
        l.append("END:VCARD")
        blocs.append("\r\n".join(l))
    return {"nom": "clients_DF_artisan.vcf", "contenu": "\r\n".join(blocs) + "\r\n", "type": "text/vcard"}
