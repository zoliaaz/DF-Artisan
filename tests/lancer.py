"""Lance tous les tests de DF artisan :  python tests/lancer.py  (développement : vérifier qu'une mise à jour ne casse rien).
Ils travaillent sur des données vides, dans un dossier temporaire : vos vraies données ne sont jamais touchées.

Les tests sont répartis sur plusieurs processus en même temps (chacun a son propre serveur de test, son dossier temporaire
et son navigateur) : c'est 2 à 3 fois plus rapide.
  python tests/lancer.py --sequentiel   tout dans un seul processus, l'un après l'autre (comme avant)
  python tests/lancer.py --processus 3  nombre de processus (par défaut : selon la machine)
"""

import os
import re
import subprocess
import sys
import time
import unittest

ici = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ici)


def tests_un_par_un(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from tests_un_par_un(t)
        else:
            yield t


def sequentiel():
    import outils

    suite = unittest.defaultTestLoader.discover(ici, pattern="test_*.py")
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    outils.arreter()
    return res.wasSuccessful(), res.testsRun, len(res.skipped), len(res.failures), len(res.errors)


def parallele(n):
    suite = unittest.defaultTestLoader.discover(ici, pattern="test_*.py")
    ids = [t.id() for t in tests_un_par_un(suite)]
    # Répartition : chaque test va au processus le moins chargé (les tests dans le navigateur comptent plus)
    lots, poids = [[] for _ in range(n)], [0.0] * n
    for i in ids:
        k = poids.index(min(poids))
        lots[k].append(i)
        poids[k] += 5 if ("plan" in i or "editeur" in i or "tableau" in i) else 1
    procs = []
    for lot in lots:
        if lot:
            procs.append(
                subprocess.Popen(
                    [sys.executable, "-m", "unittest", "-q"] + lot,
                    cwd=ici,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                )
            )
    total = sautes = echecs = erreurs = 0
    ok = True
    for p in procs:
        sortie = p.communicate()[0]
        m = re.search(r"Ran (\d+) test", sortie)
        total += int(m.group(1)) if m else 0
        for nom, val in re.findall(r"(skipped|failures|errors)=(\d+)", sortie):
            if nom == "skipped":
                sautes += int(val)
            elif nom == "failures":
                echecs += int(val)
            else:
                erreurs += int(val)
        if p.returncode != 0:
            ok = False
            print(sortie)
            if not m:
                erreurs += 1
    return ok, total, sautes, echecs, erreurs


debut = time.time()
args = sys.argv[1:]
if "--sequentiel" in args:
    ok, total, sautes, echecs, erreurs = sequentiel()
else:
    n = int(args[args.index("--processus") + 1]) if "--processus" in args else min(4, 2 * (os.cpu_count() or 1))
    print("Tests sur %d processus en même temps…" % n)
    ok, total, sautes, echecs, erreurs = parallele(n)
print()
if ok:
    print(
        "TOUT VA BIEN : %d test(s) réussi(s)%s, en %d s."
        % (total, (", %d sauté(s)" % sautes) if sautes else "", time.time() - debut)
    )
else:
    print("PROBLÈME : %d échec(s), %d erreur(s) sur %d test(s) (détail ci-dessus)." % (echecs, erreurs, total))
sys.exit(0 if ok else 1)
