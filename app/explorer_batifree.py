# -*- coding: utf-8 -*-
"""
Explorateur de la base Batifree (lecture seule).

Liste tous les fichiers .mdb / .accdb du dossier de données Batifree, et pour chacun :
les tables, leurs colonnes (avec le type) et le nombre de lignes, plus UNE ligne d'exemple
par table (valeurs coupées à 60 caractères). Le résultat est écrit dans
rapport_batifree.txt, à côté de ce programme : c'est ce fichier qu'il faut m'envoyer pour
que je prépare l'import des clients, des ouvrages et des anciens devis/factures.

Rien n'est modifié dans Batifree.
"""

import os
import sys
import datetime

DOSSIER_DEFAUT = os.path.join(os.environ.get("APPDATA", ""), "Batifree Devis", "Data")
ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(os.path.dirname(ICI), "rapport_batifree.txt")


def court(v, n=60):
    if v is None:
        return "NULL"
    if isinstance(v, (bytes, bytearray)):
        return "<binaire %d octets>" % len(v)
    s = str(v).replace("\r", " ").replace("\n", " ")
    return s if len(s) <= n else s[: n - 1] + "…"


def main():
    dossier = sys.argv[1] if len(sys.argv) > 1 else DOSSIER_DEFAUT
    lignes = ["Rapport Batifree — %s" % datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), "Dossier : %s" % dossier, ""]
    try:
        import pyodbc
    except ImportError:
        print("pyodbc manquant : lancez d'abord installer.bat")
        input("Entrée pour fermer...")
        return
    pilotes = [d for d in pyodbc.drivers() if "Access" in d]
    if not pilotes:
        print("Pilote Access introuvable (il faut Python 32 bits).")
        input("Entrée pour fermer...")
        return
    if not os.path.isdir(dossier):
        print("Dossier introuvable : %s" % dossier)
        input("Entrée pour fermer...")
        return

    fichiers = sorted(f for f in os.listdir(dossier) if f.lower().endswith((".mdb", ".accdb")))
    lignes.append("Fichiers trouvés : %s" % ", ".join(fichiers))
    for nom in fichiers:
        chemin = os.path.join(dossier, nom)
        lignes += ["", "=" * 78, "FICHIER %s  (%d Ko)" % (nom, os.path.getsize(chemin) // 1024), "=" * 78]
        try:
            conn = pyodbc.connect(r"DRIVER={%s};DBQ=%s;ReadOnly=1;" % (pilotes[0], chemin), autocommit=True)
        except Exception as e:
            lignes.append("  Ouverture impossible : %s" % e)
            continue
        try:
            cur = conn.cursor()
            tables = [t.table_name for t in cur.tables(tableType="TABLE")]
            for t in tables:
                lignes.append("")
                try:
                    n = cur.execute("SELECT COUNT(*) FROM [%s]" % t).fetchone()[0]
                except Exception as e:
                    n = "? (%s)" % e
                lignes.append("  TABLE %s — %s ligne(s)" % (t, n))
                try:
                    cols = [(c.column_name, c.type_name, c.column_size) for c in cur.columns(table=t)]
                except Exception as e:
                    cols = []
                    lignes.append("    colonnes illisibles : %s" % e)
                exemple = None
                try:
                    exemple = cur.execute("SELECT TOP 1 * FROM [%s]" % t).fetchone()
                except Exception:
                    pass
                for i, (cn, ct, cs) in enumerate(cols):
                    ex = ""
                    if exemple is not None and i < len(exemple):
                        ex = "   ex: " + court(exemple[i])
                    lignes.append("    - %-28s %-12s %s%s" % (cn, ct, cs, ex))
        finally:
            conn.close()

    with open(SORTIE, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes))
    print("\n".join(lignes[:40]))
    print("...\nRapport écrit dans : %s" % SORTIE)
    try:
        os.startfile(SORTIE)
    except Exception:
        pass
    input("Entrée pour fermer...")


if __name__ == "__main__":
    main()
