"""Les fichiers des symboles du schéma (web/symboles/schema/*.svg), que le logiciel charge, suivent les dessins de
web/js/schema_symboles.js : un symbole changé dans le .js sans refaire les fichiers ne changeait rien à l'écran
(python3 outils/fabriquer_symboles.py pour les refaire)."""

import os
import shutil
import subprocess
import sys
import unittest

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@unittest.skipUnless(shutil.which("node"), "Node.js absent : test sauté")
class SymbolesAJour(unittest.TestCase):
    def test_fichiers_a_jour(self):
        r = subprocess.run(
            [sys.executable, os.path.join(RACINE, "outils", "fabriquer_symboles.py"), "--verifier"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
