"""Fabrique « Plans électriques », la version autonome du module de plans de DF artisan :
une page web sans serveur ni installation (plans gardés dans le navigateur, hors connexion possible,
installable sur une tablette), pour les personnes qui n'utilisent pas DF artisan.

    python3 outils/fabriquer_plans_web.py        →  dist/plans-electriques/  et  dist/plans-electriques-<version>.zip

Le dossier se met en ligne tel quel (GitHub Pages : .github/workflows/plans-web.yml le fait tout seul) ou
s'ouvre depuis un serveur web quelconque. Le code du module (web/js/plan.js, plan_photo.js, base.js, style.css)
est recopié tel quel : les seuls fichiers propres à cette version sont dans plans-web/.
"""

import json
import os
import re
import shutil
import zipfile

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(RACINE, "web")
SORTIE = os.path.join(RACINE, "dist", "plans-electriques")


def version():
    t = open(os.path.join(RACINE, "app", "serveur.py"), encoding="utf-8").read()
    return re.search(r'^VERSION = "([^"]+)"', t, re.M).group(1)


def main():
    v = version()
    shutil.rmtree(SORTIE, ignore_errors=True)
    os.makedirs(os.path.join(SORTIE, "js"))
    for f in (
        "index.html",
        "sans-serveur.js",
        "autonome.js",
        "manifest.webmanifest",
        "LISEZ-MOI.txt",
        "auteur.json",
        "mot-auteur.md",
        "nouveautes.md",
        "videos.md",
    ):
        shutil.copy(os.path.join(RACINE, "plans-web", f), SORTIE)
    # (base.js s'appuie sur quelques outils des listes et des devis : recopiés aussi, même s'ils servent peu ici)
    for f in ("base.js", "listes.js", "devis.js", "etude_clavier.js", "plan.js", "plan_photo.js"):
        shutil.copy(os.path.join(WEB, "js", f), os.path.join(SORTIE, "js"))
    for f in ("style.css", "riche.js"):
        shutil.copy(os.path.join(WEB, f), SORTIE)
    shutil.copytree(os.path.join(WEB, "vendor", "pdfjs"), os.path.join(SORTIE, "vendor", "pdfjs"))  # (fond de plan en PDF)
    shutil.copy(os.path.join(RACINE, "LICENCE.txt"), SORTIE)
    # (vidéos en fichiers, si vous en mettez : dossier plans-web/videos, gardé tel quel — pas dans le hors connexion)
    if os.path.isdir(os.path.join(RACINE, "plans-web", "videos")):
        shutil.copytree(os.path.join(RACINE, "plans-web", "videos"), os.path.join(SORTIE, "videos"))
    # icônes : celle de DF artisan, aux tailles demandées par les tablettes
    shutil.copy(os.path.join(RACINE, "app", "icone.png"), os.path.join(SORTIE, "icone.png"))
    try:
        from PIL import Image

        im = Image.open(os.path.join(RACINE, "app", "icone.png")).convert("RGBA")
        for n in (192, 512):
            fond = Image.new("RGBA", (n, n), (255, 255, 255, 255))
            k = im.resize((int(n * 0.8), int(n * 0.8)), Image.LANCZOS)
            fond.alpha_composite(k, ((n - k.width) // 2, (n - k.height) // 2))
            fond.save(os.path.join(SORTIE, "icone-%d.png" % n))
    except ImportError:
        for n in (192, 512):
            shutil.copy(os.path.join(RACINE, "app", "icone.png"), os.path.join(SORTIE, "icone-%d.png" % n))
    # version affichée et fichiers gardés hors connexion
    idx = os.path.join(SORTIE, "index.html")
    t = open(idx, encoding="utf-8").read().replace("(voir LICENCE.txt).", "(voir LICENCE.txt). Version %s." % v)
    t = re.sub(r'(src|href)="((?:js/)?[a-z_]+\.(?:js|css))"', lambda m: '%s="%s?v=%s"' % (m.group(1), m.group(2), v), t)
    # (version de la page, comparée à version.json pour annoncer une nouvelle version mise en ligne)
    t = t.replace(
        '<script src="sans-serveur.js', '<script>window.VERSION_PLANS = "%s";</script>\n<script src="sans-serveur.js' % v, 1
    )
    open(idx, "w", encoding="utf-8").write(t)
    with open(os.path.join(SORTIE, "version.json"), "w", encoding="utf-8") as f:
        json.dump({"version": v}, f)
    fichiers = ["./"] + sorted(
        os.path.relpath(os.path.join(b, f), SORTIE).replace(os.sep, "/")
        for b, _, l in os.walk(SORTIE)
        for f in l
        if not f.endswith(".txt") and not os.path.relpath(b, SORTIE).replace(os.sep, "/").startswith("videos")
    )
    sw = open(os.path.join(RACINE, "plans-web", "sw.js"), encoding="utf-8").read()
    sw = sw.replace("__VERSION__", "plans-" + v).replace("__FICHIERS__", json.dumps(fichiers + ["sw.js"]))
    open(os.path.join(SORTIE, "sw.js"), "w", encoding="utf-8").write(sw)
    z = os.path.join(os.path.dirname(SORTIE), "plans-electriques-%s.zip" % v)
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for b, _, l in os.walk(SORTIE):
            for f in l:
                zf.write(os.path.join(b, f), os.path.join("plans-electriques", os.path.relpath(os.path.join(b, f), SORTIE)))
    print("Terminé : %s et %s" % (SORTIE, z))


if __name__ == "__main__":
    main()
