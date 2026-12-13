"""Contrôles rapides des fichiers : tout le code Python se compile, les scripts du navigateur se lisent (si Node.js est là)."""

import os
import shutil
import subprocess
import unittest

import outils


class Fichiers(unittest.TestCase):
    def test_python_compile(self):
        for base, dirs, fichiers in os.walk(outils.APP):
            dirs[:] = [d for d in dirs if d not in ("vendor", "__pycache__")]
            for f in fichiers:
                if f.endswith(".py"):
                    with self.subTest(fichier=f):
                        with open(os.path.join(base, f), encoding="utf-8") as src:
                            compile(src.read(), f, "exec")

    @unittest.skipUnless(shutil.which("node"), "Node.js absent : contrôle des scripts du navigateur sauté")
    def test_javascript_syntaxe(self):
        web = os.path.join(outils.RACINE, "web")
        for base, dirs, fichiers in os.walk(web):
            for f in sorted(fichiers):
                if not f.endswith(".js"):
                    continue
                with self.subTest(fichier=f):
                    r = subprocess.run(["node", "--check", os.path.join(base, f)], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 0, r.stderr[-800:])

    def test_version_dans_l_historique(self):
        import re

        with open(os.path.join(outils.APP, "serveur.py"), encoding="utf-8") as f:
            v = re.search(r'^VERSION = "([^"]+)"', f.read(), re.M).group(1)
        with open(os.path.join(outils.RACINE, "HISTORIQUE.md"), encoding="utf-8") as f:
            self.assertIn("**%s**" % v, f.read(), "la version %s n'a pas sa ligne dans HISTORIQUE.md" % v)

    def test_doc_api_a_jour(self):
        """API.md correspond aux routes du code (sinon : python tests/doc_api.py)"""
        import doc_api

        with open(doc_api.SORTIE, encoding="utf-8") as f:
            self.assertEqual(f.read(), doc_api.generer(), "API.md n'est plus à jour : lancez « python tests/doc_api.py »")


if __name__ == "__main__":
    unittest.main()


class CodeQR(unittest.TestCase):
    """QR code de l'accès tablette (app/qr.py) : correction d'erreur conforme à l'exemple de la norme, tailles."""

    def test_qr(self):
        import sys

        sys.path.insert(0, outils.APP)
        import qr

        # « HELLO WORLD », version 1-M : codes de correction attendus
        self.assertEqual(
            qr._reed_solomon([32, 91, 11, 120, 209, 114, 220, 77, 67, 64, 236, 17, 236, 17, 236, 17], 10),
            [196, 35, 39, 119, 235, 215, 231, 226, 93, 23],
        )
        self.assertEqual(len(qr.matrice("http://192.168.1.20:8765/")), 25)  # version 2
        self.assertIn("<svg", qr.svg("http://10.0.0.5:8765/"))
