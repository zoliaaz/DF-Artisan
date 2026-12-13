"""Fabrique le site de présentation de DF artisan :  python outils/fabriquer_site.py
Lit site-presentation/ (site.json, pages/*.md, modele/) et les captures de presentation/captures, écrit un site
statique dans dist/site/ : une page HTML par menu de la colonne bleue, à mettre en ligne tel quel (GitHub Pages ou
n'importe quel hébergement). La documentation du logiciel est jointe (dossier documentation/).

Format d'une page (pages/NN-nom.md ; NN range le menu, une dizaine de plus = un trait de séparation) :
    ---
    menu: Devis              (nom dans la colonne bleue)
    icone: devis             (accueil, info, devis, factures, clients, catalogue, suivi, rentabilite, plans,
                              tableaux, eclairage, schemas, parametres)
    fichier: devis.html      (index.html pour l'accueil)
    titre: Les devis         (titre de la barre du haut)
    ---
    ## Liste des devis        (une fonctionnalité = un bouton de la barre du haut)
    image: 01-devis-liste.png (capture de presentation/captures, ou de site-presentation/images)
    Texte d'explication…
    - [36,4] **Recherche** : … (point numéroté, avec son repère sur la capture : x et y en % de l'image)
    - Point sans repère
    bouton: Texte | {lien_plans}   (bouton ; {nom} : valeur de site.json ; caché si le lien est vide)
    style: cartes            (accueil : les points en cartes)
  En tête de page, aussi : « bandeau: texte » (encadré bleu sous la barre du haut, sur toute la page) et
  « groupe: texte » (petit titre au-dessus de ce menu, dans la colonne : début d'un groupe, ex. un module).
"""

import html
import json
import os
import re
import shutil
import sys

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(RACINE, "site-presentation")
CAPTURES = [os.path.join(SOURCE, "images"), os.path.join(RACINE, "presentation", "captures")]
SORTIE = os.path.join(RACINE, "dist", "site")

_A = 'viewBox="0 0 20 20" width="17" height="17" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"'
ICONES = {
    "accueil": '<path d="M2.5 9.5 10 3l7.5 6.5"/><path d="M4.5 8v9h11V8"/><path d="M8.5 17v-5h3v5"/>',
    "info": '<circle cx="10" cy="10" r="7.6"/><path d="M10 9v5M10 6.2v0"/>',
    "devis": '<path d="M3.6 14.2c0-4 2.9-7.2 6.4-7.2s6.4 3.2 6.4 7.2"/><path d="M10 7v3.6M7 8v2.8M13 8v2.8"/><path d="M1.6 14.2h16.8v2H1.6z"/>',
    "factures": '<rect x="1.8" y="5" width="16.4" height="10" rx="1.5"/><circle cx="10" cy="10" r="2.4"/>',
    "clients": '<circle cx="7.2" cy="6.5" r="2.7"/><path d="M2 16.5c.4-3 2.6-4.8 5.2-4.8s4.8 1.8 5.2 4.8"/><circle cx="14" cy="7.2" r="2.2"/><path d="M13.4 11.7c2.3 0 4 1.5 4.5 4.3"/>',
    "catalogue": '<path d="M3 4.2C5 3 7.6 3 10 4.4c2.4-1.4 5-1.4 7-.2V16c-2-1.2-4.6-1.2-7 .2-2.4-1.4-5-1.4-7-.2z"/><path d="M10 4.4V16.2"/>',
    "suivi": '<path d="M6 16V4M2.8 7.2 6 4l3.2 3.2"/><path d="M14 4v12M10.8 12.8 14 16l3.2-3.2"/>',
    "rentabilite": '<path d="M2.5 17.5h15"/><path d="M4.5 14.5v-3M8.5 14.5v-6M12.5 14.5v-4M16.5 14.5V5"/>',
    "plans": '<path d="M2.5 2.5h15v15h-15z"/><path d="M2.5 9.5h7v8M9.5 2.5v4M13 9.5h4.5"/>',
    "tableaux": '<rect x="5" y="1.5" width="10" height="17" rx="1.5"/><rect x="7.5" y="6" width="5" height="8" rx="1" fill="currentColor"/>',
    "eclairage": '<path d="M10 1.8a5.6 5.6 0 0 0-3.3 10.1c.7.5 1.1 1.3 1.1 2.1v.6h4.4V14c0-.8.4-1.6 1.1-2.1A5.6 5.6 0 0 0 10 1.8z"/><path d="M8 17h4M8.7 19h2.6"/>',
    "schemas": '<rect x="1.5" y="4" width="6" height="12" rx="1"/><rect x="12.5" y="4" width="6" height="12" rx="1"/><path d="M7.5 8h5M7.5 12h5"/>',
    # (engrenage du logiciel, dessiné sur 24 : ramené à 20)
    "parametres": '<g transform="scale(0.8333)"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z"/></g>',
    "documentation": '<path d="M4 2.5h9l3 3v12H4z"/><path d="M7 8h6M7 11h6M7 14h4"/>',
}


def icone(nom):
    return "<svg %s>%s</svg>" % (_A, ICONES.get(nom, ""))


def en_ligne(t):
    """gras, italique, liens, [À compléter : …]"""
    t = html.escape(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r"\[(À compléter[^\]]*)\]", r'<span class="a-completer">\1</span>', t)
    return t


def ancre(t):
    t = t.lower()
    for a, b in (("àâä", "a"), ("éèêë", "e"), ("îï", "i"), ("ôö", "o"), ("ùûü", "u"), ("ç", "c"), ("œ", "oe")):
        for x in a:
            t = t.replace(x, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def lire_page(chemin):
    texte = open(chemin, encoding="utf-8").read()
    m = re.match(r"---\n(.*?)\n---\n", texte, re.S)
    entete = {}
    if m:
        for ligne in m.group(1).splitlines():
            if ":" in ligne:
                k, v = ligne.split(":", 1)
                entete[k.strip()] = v.strip()
        texte = texte[m.end() :]
    sections = []
    for bloc in re.split(r"^## ", texte, flags=re.M)[1:]:
        titre, _, corps = bloc.partition("\n")
        sections.append(lire_section(titre.strip(), corps))
    return entete, sections


def lire_section(titre, corps):
    s = {"titre": titre, "id": ancre(titre), "image": None, "style": "", "elements": []}
    paragraphe = []
    for ligne in corps.splitlines():
        brut = ligne.strip()
        m = re.match(r"(image|style|bouton):\s*(.*)$", brut)
        if m and not paragraphe:
            if m.group(1) == "bouton":
                lib, _, url = m.group(2).partition("|")
                s["elements"].append(("bouton", lib.strip(), url.strip()))
            else:
                s[m.group(1)] = m.group(2).strip()
            continue
        p = re.match(r"-\s+(?:\[([\d.]+)\s*,\s*([\d.]+)\]\s*)?(.*)$", brut)
        if p:
            if paragraphe:
                s["elements"].append(("p", " ".join(paragraphe)))
                paragraphe = []
            s["elements"].append(("point", p.group(3), (float(p.group(1)), float(p.group(2))) if p.group(1) else None))
        elif not brut:
            if paragraphe:
                s["elements"].append(("p", " ".join(paragraphe)))
                paragraphe = []
        elif ligne.startswith("  ") and s["elements"] and s["elements"][-1][0] == "point" and not paragraphe:
            e = s["elements"][-1]
            s["elements"][-1] = ("point", e[1] + " " + brut, e[2])
        elif m:
            if m.group(1) == "bouton":
                s["elements"].append(("p", " ".join(paragraphe)))
                paragraphe = []
                lib, _, url = m.group(2).partition("|")
                s["elements"].append(("bouton", lib.strip(), url.strip()))
            else:
                s[m.group(1)] = m.group(2).strip()
        else:
            paragraphe.append(brut)
    if paragraphe:
        s["elements"].append(("p", " ".join(paragraphe)))
    return s


def remplacer(t, reglages):
    return re.sub(r"\{(\w+)\}", lambda m: str(reglages.get(m.group(1), "")), t)


def section_html(s, reglages, images):
    morceaux, reperes, n = [], [], 0
    liste, type_liste = [], None

    def fermer_liste():
        nonlocal liste, type_liste
        if liste:
            morceaux.append("<%s>%s</%s>" % (type_liste, "".join(liste), type_liste))
        liste, type_liste = [], None

    boutons = []
    for e in s["elements"]:
        if e[0] == "point":
            if e[2]:
                n += 1
                reperes.append((n, e[2]))
                item = '<li data-repere="%d"><span class="num">%d</span>%s</li>' % (n, n, en_ligne(e[1]))
            else:
                item = "<li>%s</li>" % en_ligne(e[1])
            liste.append(item)
            type_liste = "ol" if any("data-repere" in x for x in liste) else "ul"
            continue
        fermer_liste()
        if e[0] == "p":
            morceaux.append("<p>%s</p>" % en_ligne(e[1]))
        elif e[0] == "bouton":
            url = remplacer(e[2], reglages)
            if url:
                cible = ' target="_blank" rel="noopener"' if url.startswith("http") else ""
                morceaux.append(
                    '<p class="boutons"><a class="bouton" href="%s"%s>%s</a></p>' % (html.escape(url), cible, html.escape(e[1]))
                )
            boutons.append(e[1])
    fermer_liste()
    # (deux boutons à la suite : sur la même ligne)
    corps = "".join(morceaux).replace('</a></p><p class="boutons">', "</a>")
    capture = ""
    if s["image"]:
        nom = images(s["image"])
        if nom:
            pts = "".join(
                '<span class="repere" data-repere="%d" style="left:%s%%;top:%s%%">%d</span>' % (k, x, y, k)
                for k, (x, y) in reperes
            )
            capture = (
                '<figure class="capture"><a href="images/%s" target="_blank"><img src="images/%s" alt="%s" loading="lazy"></a>%s</figure>'
                % (
                    nom,
                    nom,
                    html.escape(s["titre"]),
                    pts,
                )
            )
    classes = ["fonction"]
    if s["style"] == "cartes":
        # (cartes : le titre en gras de chaque point, puis son texte ; pas de titre de section, la barre du haut le donne)
        classes.append("cartes")
        corps = re.sub(r"<li><b>(.*?)</b>\s*:\s*", r"<li><b>\1</b>", corps)
        return '<section class="%s" id="%s"><div class="explication">%s</div>%s</section>' % (
            " ".join(classes),
            s["id"],
            corps,
            capture,
        )
    if capture:
        classes.append("avec-image")
        return '<section class="%s" id="%s"><h2>%s</h2>%s<div class="explication">%s</div></section>' % (
            " ".join(classes),
            s["id"],
            en_ligne(s["titre"]),
            capture,
            corps,
        )
    return '<section class="%s" id="%s"><h2>%s</h2><div class="explication">%s</div></section>' % (
        " ".join(classes),
        s["id"],
        en_ligne(s["titre"]),
        corps,
    )


MODELE = """<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(titre_page)s</title>
<meta name="description" content="%(description)s">
<link rel="stylesheet" href="style.css?v=%(v)s">
</head>
<body>
<div class="mise">
<aside class="colonne">
  <a class="marque" href="index.html">%(site)s</a>
  <div class="marque-sous">%(sous_titre)s</div>
  <nav>%(menu)s</nav>
  <nav class="pied"><a href="documentation/">%(icone_doc)s Documentation</a></nav>
</aside>
<div class="page">
  <header class="barre-haut"><h1>%(titre)s</h1>%(onglets)s</header>
  <main>%(sections)s</main>
</div>
</div>
<script src="site.js?v=%(v)s"></script>
</body>
</html>
"""


def version():
    t = open(os.path.join(RACINE, "app", "serveur.py"), encoding="utf-8").read()
    m = re.search(r'VERSION = "([^"]+)"', t)
    return m.group(1) if m else "0"


def main():
    reglages = json.load(open(os.path.join(SOURCE, "site.json"), encoding="utf-8"))
    if os.path.isdir(SORTIE):
        shutil.rmtree(SORTIE)
    os.makedirs(os.path.join(SORTIE, "images"))
    v = version()
    copiees = {}

    def image(nom):
        # (copiée une fois ; en JPEG si Pillow est là, plus léger que le PNG des captures)
        if nom in copiees:
            return copiees[nom]
        src = next((os.path.join(d, nom) for d in CAPTURES if os.path.isfile(os.path.join(d, nom))), None)
        if not src:
            print("  ! image introuvable :", nom)
            copiees[nom] = None
            return None
        dest = nom
        try:
            from PIL import Image

            if nom.lower().endswith(".png"):
                dest = nom[:-4] + ".jpg"
                Image.open(src).convert("RGB").save(os.path.join(SORTIE, "images", dest), "JPEG", quality=86, optimize=True)
            else:
                shutil.copy(src, os.path.join(SORTIE, "images", dest))
        except ImportError:
            shutil.copy(src, os.path.join(SORTIE, "images", dest))
        copiees[nom] = dest
        return dest

    pages = []
    for f in sorted(os.listdir(os.path.join(SOURCE, "pages"))):
        if f.endswith(".md"):
            entete, sections = lire_page(os.path.join(SOURCE, "pages", f))
            groupe = int(f[:2]) // 10 if f[:2].isdigit() else 9
            pages.append((groupe, entete, sections))
    for _, entete, sections in pages:
        menu, dernier = [], None
        for groupe, e, _s in pages:
            if dernier is not None and groupe != dernier:
                menu.append('<div class="sep"></div>')
            dernier = groupe
            actif = ' class="actif"' if e is entete else ""
            if e.get("groupe"):
                menu.append('<div class="nav-groupe">%s</div>' % html.escape(e["groupe"]))
            menu.append('<a href="%s"%s>%s %s</a>' % (e["fichier"], actif, icone(e.get("icone", "")), html.escape(e["menu"])))
        onglets = ""
        if len(sections) > 1:
            onglets = '<div class="onglets">%s</div>' % "".join(
                '<a href="#%s">%s</a>' % (s["id"], en_ligne(s["titre"])) for s in sections
            )
        titre = entete.get("titre") or entete["menu"]
        contenu = MODELE % {
            "titre_page": html.escape(titre if entete["fichier"] == "index.html" else "%s — %s" % (titre, reglages["titre"])),
            "description": html.escape(reglages.get("sous_titre", "")),
            "v": v,
            "site": html.escape(reglages["titre"]),
            "sous_titre": html.escape(reglages.get("sous_titre", "")),
            "menu": "".join(menu),
            "icone_doc": icone("documentation"),
            "titre": html.escape(titre),
            "onglets": onglets,
            "sections": ('<p class="bandeau">%s</p>' % en_ligne(entete["bandeau"]) if entete.get("bandeau") else "")
            + "".join(section_html(s, reglages, image) for s in sections),
        }
        with open(os.path.join(SORTIE, entete["fichier"]), "w", encoding="utf-8") as sortie:
            sortie.write(contenu)
    for f in ("style.css", "site.js"):
        shutil.copy(os.path.join(SOURCE, "modele", f), SORTIE)
    # la documentation du logiciel, telle quelle (sa page sait lire documentation.md)
    os.makedirs(os.path.join(SORTIE, "documentation"))
    for f in ("index.html", "documentation.md"):
        shutil.copy(os.path.join(RACINE, "web", "aide", f), os.path.join(SORTIE, "documentation"))
    open(os.path.join(SORTIE, ".nojekyll"), "w").close()  # (GitHub Pages : servir les fichiers tels quels)
    print("Site fabriqué :", SORTIE, "(%d pages, %d images)" % (len(pages), len([x for x in copiees.values() if x])))


if __name__ == "__main__":
    sys.exit(main())
