"""Fabrique « Schémas interphone », la version autonome du module de schémas de DF artisan :
une page web sans serveur ni installation (schémas gardés dans le navigateur, hors connexion possible,
installable sur une tablette), pour les personnes qui n'utilisent pas DF artisan.

    python3 outils/fabriquer_schemas_web.py        →  dist/schemas-interphone/  et  dist/schemas-interphone-<version>.zip

Le dossier se met en ligne tel quel (GitHub Pages, ou n'importe quel hébergement de pages web), ou s'ouvre depuis un
serveur web quelconque. Le code du module (web/js/schemas.js, base.js, style.css…) est recopié tel quel : les seuls
fichiers propres à cette version sont dans schemas-web/ (le service de mise en cache, sw.js, est celui de plans-web/).
"""

import json
import os
import re
import shutil
import zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(RACINE, "web")
SORTIE = os.path.join(RACINE, "dist", "schemas-interphone")


def lire(f):
    with open(f, encoding="utf-8") as x:
        return x.read()


def ecrire(f, t):
    with open(f, "w", encoding="utf-8") as x:
        x.write(t)


def version():
    t = lire(os.path.join(RACINE, "app", "serveur.py"))
    return re.search(r'^VERSION = "([^"]+)"', t, re.M).group(1)


def main(sortie=SORTIE, zipper=True):
    v = version()
    shutil.rmtree(sortie, ignore_errors=True)
    os.makedirs(os.path.join(sortie, "js"))
    for f in ("index.html", "sans-serveur.js", "autonome.js", "manifest.webmanifest", "LISEZ-MOI.txt", "nouveautes.md"):
        shutil.copy(os.path.join(RACINE, "schemas-web", f), sortie)
    # (base.js s'appuie sur quelques outils des listes, des devis et des menus : recopiés aussi)
    for f in ("base.js", "listes.js", "devis.js", "etude_clavier.js", "schemas.js"):
        shutil.copy(os.path.join(WEB, "js", f), os.path.join(sortie, "js"))
    for f in ("style.css", "riche.js"):
        shutil.copy(os.path.join(WEB, f), sortie)
    shutil.copy(os.path.join(RACINE, "LICENCE.txt"), sortie)
    # icônes : celle de DF artisan, aux tailles demandées par les tablettes
    shutil.copy(os.path.join(RACINE, "app", "icone.png"), os.path.join(sortie, "icone.png"))
    try:
        from PIL import Image

        im = Image.open(os.path.join(RACINE, "app", "icone.png")).convert("RGBA")
        for n in (192, 512):
            fond = Image.new("RGBA", (n, n), (255, 255, 255, 255))
            k = im.resize((int(n * 0.8), int(n * 0.8)), Image.LANCZOS)
            fond.alpha_composite(k, ((n - k.width) // 2, (n - k.height) // 2))
            fond.save(os.path.join(sortie, "icone-%d.png" % n))
    except ImportError:
        for n in (192, 512):
            shutil.copy(os.path.join(RACINE, "app", "icone.png"), os.path.join(sortie, "icone-%d.png" % n))
    # version affichée, fichiers rechargés à chaque version, version de la page (comparée à version.json)
    idx = os.path.join(sortie, "index.html")
    t = lire(idx).replace("(voir LICENCE.txt).", "(voir LICENCE.txt). Version %s." % v)
    t = re.sub(r'(src|href)="((?:js/)?[a-z_-]+\.(?:js|css))"', lambda m: '%s="%s?v=%s"' % (m.group(1), m.group(2), v), t)
    t = t.replace(
        '<script src="sans-serveur.js', '<script>window.VERSION_SCHEMAS = "%s";</script>\n<script src="sans-serveur.js' % v, 1
    )
    ecrire(idx, t)
    with open(os.path.join(sortie, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": v}, f)
    fichiers = ["./"] + sorted(
        os.path.relpath(os.path.join(b, f), sortie).replace(os.sep, "/")
        for b, _, l in os.walk(sortie)
        for f in l
        if not f.endswith(".txt")
    )
    sw = lire(os.path.join(RACINE, "plans-web", "sw.js"))
    sw = sw.replace("Plans électriques", "Schémas interphone").replace("__VERSION__", "schemas-" + v)
    sw = sw.replace("__FICHIERS__", json.dumps(fichiers + ["sw.js"]))
    ecrire(os.path.join(sortie, "sw.js"), sw)
    z = None
    if zipper:
        z = os.path.join(os.path.dirname(sortie), "schemas-interphone-%s.zip" % v)
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
            for b, _, l in os.walk(sortie):
                for f in l:
                    zf.write(os.path.join(b, f), os.path.join("schemas-interphone", os.path.relpath(os.path.join(b, f), sortie)))
    print("Terminé : %s%s" % (sortie, " et " + z if z else ""))
    return sortie


if __name__ == "__main__":
    main()
