"""
Prix fournisseurs (extension Firefox « Import Prix DF artisan ») : choix par référence et historique
des prix — repris tel quel du pont de l'extension Import Prix Batifree (native_host.py).
Dans DF artisan, ce module n'est plus lancé par Firefox : le serveur de DF artisan l'appelle
(POST /api/extension) et lui donne les chemins des fichiers (dossier « prix_fournisseurs » du profil).
La lecture et l'écriture du catalogue (list / update / ping) sont faites par serveur.py.
"""

import decimal
import json
import os
import shutil
import struct
import sys
import datetime
import traceback
from pathlib import Path

try:
    import pyodbc  # (inutile dans DF artisan : le catalogue est dans sa propre base)
except ImportError:
    pyodbc = None

HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG_PATH = os.path.join(HERE, "native_host_config.json")
LOG_PATH = os.path.join(HERE, "native_host.log")
DEFAULT_CHOICES_PATH = os.path.join(HERE, "extension_choices.json")
DEFAULT_HISTORY_PATH = os.path.join(HERE, "price_history.json")


def log(text):
    """Journal simple à côté du script (utile car Firefox cache les erreurs du pont)."""
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")
    except Exception:
        pass


def _json_default(o):
    # Access renvoie souvent des Decimal (monnaie) ou des dates : JSON ne sait pas les envoyer tels quels
    if isinstance(o, decimal.Decimal):
        return float(o)
    if isinstance(o, (datetime.datetime, datetime.date)):
        return o.isoformat()
    if isinstance(o, bytes):
        return None
    return str(o)


def diagnose_missing_path(path):
    p = Path(path)
    try:
        cur = Path(p.anchor) if p.anchor else Path(".")
        rest = p.relative_to(p.anchor).parts if p.anchor else p.parts
    except Exception:
        return f"Chemin illisible (repr = {path!r})."
    for part in rest:
        nxt = cur / part
        if not nxt.exists():
            try:
                siblings = sorted(os.listdir(cur))
            except Exception as e:
                siblings = [f"(impossible de lister {cur} : {e})"]
            return f"'{part}' introuvable dans '{cur}'. Contenu réel : {siblings[:25]}"
        cur = nxt
    return "Chemin trouvé (incohérence inattendue)."


def _repair_backslashes(raw):
    """Corrige les antislashs simples (chemins Windows collés tels quels)
    en les doublant, sauf s'ils font déjà partie d'un échappement JSON valide."""
    out = []
    i = 0
    valid_next = set('"\\/bfnrtu')
    while i < len(raw):
        c = raw[i]
        if c == "\\" and (i + 1 >= len(raw) or raw[i + 1] not in valid_next):
            out.append("\\\\")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def load_config():
    if not os.path.exists(CONFIG_PATH):
        default = {"mdb_path": "", "table": "Produits", "confirmed": False}
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(default, f, indent=2, ensure_ascii=False)
        return default

    with open(CONFIG_PATH, encoding="utf-8") as f:
        raw = f.read()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Repli : tentative de réparation des antislashs Windows non échappés
    try:
        cfg = json.loads(_repair_backslashes(raw))
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)  # ré-écrit une version valide
        return cfg
    except json.JSONDecodeError as e:
        return {
            "_config_error": f"native_host_config.json invalide (JSON incorrect) : {e}. "
            f"Vérifie les antislashs (double-les : \\\\) ou utilise des / dans le chemin."
        }


CONFIG_FIELDS = ("mdb_path", "table", "confirmed", "choices_path", "history_path")


def cmd_get_config(cfg):
    """Renvoie la configuration actuelle pour la page d'options de l'extension (jamais
    _config_error, qui est un diagnostic interne, pas un champ éditable)."""
    safe = {k: cfg.get(k) for k in CONFIG_FIELDS if k in cfg}
    safe.setdefault("mdb_path", "")
    safe.setdefault("table", "Produits")
    safe.setdefault("confirmed", False)
    return {"config": safe, "config_path": CONFIG_PATH}


def cmd_set_config(new_cfg):
    if not isinstance(new_cfg, dict):
        return {"error": "Configuration invalide (objet attendu)"}
    cleaned = {k: new_cfg[k] for k in CONFIG_FIELDS if k in new_cfg and new_cfg[k] not in (None, "")}
    cleaned.setdefault("table", "Produits")
    cleaned.setdefault("confirmed", False)
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cleaned, f, indent=2, ensure_ascii=False)
    except Exception as e:
        return {"error": f"Écriture de native_host_config.json impossible : {e}"}
    return {"ok": True, "config": cleaned}


def choices_path(cfg):
    """Chemin du fichier qui garde les choix (source/EAN/prix) par référence, côté extension.
    Séparé de Catalogue.mdb exprès : ce fichier n'est jamais lu ni écrit par Batifree, il ne sert
    qu'à ce que l'extension retrouve ses paramètres après un redémarrage de Firefox (ce qu'un simple
    stockage interne à l'extension ne garantit pas tant qu'elle est chargée en module temporaire).
    "choices_path" dans native_host_config.json permet de choisir un autre dossier/fichier."""
    p = cfg.get("choices_path") or DEFAULT_CHOICES_PATH
    return p


def load_choices_file(cfg):
    path = choices_path(cfg)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.loads(f.read())
        return data if isinstance(data, dict) else {}
    except Exception as e:
        log(f"extension_choices.json illisible ({path}) : {e}")
        return {}


def save_choices_file(cfg, data):
    path = choices_path(cfg)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)  # écriture atomique : jamais de fichier à moitié écrit


def cmd_get_choices(cfg):
    return {"choices": load_choices_file(cfg), "path": choices_path(cfg)}


def cmd_save_choice(cfg, ref, data):
    ref = str(ref or "").strip()
    if not ref:
        return {"error": "Référence manquante"}
    choices = load_choices_file(cfg)
    choices[ref] = data
    save_choices_file(cfg, choices)
    return {"ok": True, "ref": ref}


# ---------------------------------------------------------------------------
# Historique des prix (compacté), SÉPARÉ PAR FOURNISSEUR :
#   price_history.json = { "<CodeProduit>": { "sonepar": {...}, "rexel": {...}, ... } }
# Pour chaque (référence, fournisseur) :
#   - "min"/"max" : le prix le plus bas et le plus haut jamais vus chez ce fournisseur
#   - "years"     : au plus 2 points (min, max) par année passée
#   - "months"    : au plus 1 point par mois pour l'ANNÉE EN COURS seulement (le dernier prix
#                   vu ce mois-ci, écrasé à chaque nouvelle recherche dans le même mois) ;
#                   dès que l'année change, ces points sont compactés en 2 points dans "years"
#                   et "months" repart de zéro pour la nouvelle année.
# Séparer par fournisseur évite qu'un changement de source donne l'impression d'une variation
# de prix. Ça borne quand même la taille du fichier quel que soit le nombre de recherches :
# pour ~1000 références (même suivies chez plusieurs fournisseurs), même après des années
# d'utilisation, ça reste de l'ordre de quelques Mo au grand maximum.
# ---------------------------------------------------------------------------


def history_path(cfg):
    p = cfg.get("history_path") or DEFAULT_HISTORY_PATH
    return p


def load_history_file(cfg):
    path = history_path(cfg)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.loads(f.read())
        return data if isinstance(data, dict) else {}
    except Exception as e:
        log(f"price_history.json illisible ({path}) : {e}")
        return {}


def save_history_file(cfg, data):
    path = history_path(cfg)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, path)


def _latest_known_price(entry):
    """Dernier prix connu pour cette référence AVANT la mise à jour en cours (pour détecter
    une fluctuation importante). On regarde d'abord les points du mois en cours (année en
    cours), puis les points d'années passées, puis min/max en dernier recours."""
    months = entry.get("months") or {}
    if months:
        last_key = sorted(months.keys())[-1]
        return months[last_key]["price"]
    years = entry.get("years") or {}
    if years:
        last_year = sorted(years.keys())[-1]
        pts = years.get(last_year) or []
        if pts:
            return sorted(pts, key=lambda d: d["date"])[-1]["price"]
    candidates = [p for p in (entry.get("min"), entry.get("max")) if p]
    if candidates:
        return sorted(candidates, key=lambda d: d["date"])[-1]["price"]
    return None


def cmd_record_price(cfg, ref, source, price, date_str=None):
    ref = str(ref or "").strip()
    source = str(source or "").strip()
    if not ref or not source:
        return {"error": "Référence ou fournisseur manquant"}
    try:
        price = float(price)
    except (TypeError, ValueError):
        return {"error": "Prix invalide"}

    today = date_str or datetime.date.today().isoformat()
    year = today[:4]
    month_key = today[:7]

    data = load_history_file(cfg)
    ref_entry = data.get(ref) or {}
    entry = ref_entry.get(source) or {}
    entry.setdefault("months", {})
    entry.setdefault("years", {})

    prev_price = _latest_known_price(entry)

    # Année(s) révolue(s) encore présentes dans "months" : on les compacte en 2 points
    # (min, max) dans "years" puis on les retire de "months".
    stale_years = sorted({mk[:4] for mk in entry["months"] if mk[:4] != year})
    for y in stale_years:
        pts = [entry["months"].pop(mk) for mk in list(entry["months"].keys()) if mk.startswith(y)]
        if not pts:
            continue
        pts_sorted = sorted(pts, key=lambda d: d["price"])
        compact = [pts_sorted[0], pts_sorted[-1]] if len(pts_sorted) > 1 else [pts_sorted[0]]
        bucket = entry["years"].setdefault(y, [])
        bucket.extend(compact)
        if len(bucket) > 2:
            bucket_sorted = sorted(bucket, key=lambda d: d["price"])
            entry["years"][y] = [bucket_sorted[0], bucket_sorted[-1]]

    entry["months"][month_key] = {"price": price, "date": today}
    if "min" not in entry or price < entry["min"]["price"]:
        entry["min"] = {"price": price, "date": today}
    if "max" not in entry or price > entry["max"]["price"]:
        entry["max"] = {"price": price, "date": today}

    ref_entry[source] = entry
    data[ref] = ref_entry
    save_history_file(cfg, data)

    significant = prev_price is not None and prev_price > 0 and abs(price - prev_price) / prev_price >= 0.10
    return {"ok": True, "ref": ref, "source": source, "prev_price": prev_price, "significant": significant}


def _flatten_entry_points(entry):
    points = []
    if entry.get("min"):
        points.append(entry["min"])
    if entry.get("max"):
        points.append(entry["max"])
    for pts in (entry.get("years") or {}).values():
        points.extend(pts)
    points.extend((entry.get("months") or {}).values())

    seen = set()
    uniq = []
    for p in points:
        key = (p.get("date"), p.get("price"))
        if key in seen:
            continue
        seen.add(key)
        uniq.append(p)
    uniq.sort(key=lambda d: d["date"])
    return uniq


def cmd_get_history(cfg, ref):
    ref = str(ref or "").strip()
    if not ref:
        return {"error": "Référence manquante"}
    data = load_history_file(cfg)
    ref_entry = data.get(ref) or {}
    sources = {source: _flatten_entry_points(entry) for source, entry in ref_entry.items()}
    return {"sources": sources, "path": history_path(cfg)}


def cmd_clear_history(cfg, ref, source=None):
    """Repart de zéro pour une référence (tous les fournisseurs, ou un seul si précisé). Sert
    à nettoyer les références touchées par l'ancienne case "prix à l'unité" Sonepar, qui pouvait
    mélanger deux prix différents (lot / à l'unité) sous le même fournisseur."""
    ref = str(ref or "").strip()
    if not ref:
        return {"error": "Référence manquante"}
    data = load_history_file(cfg)
    if ref not in data:
        return {"ok": True, "ref": ref, "cleared": False}
    if source:
        data[ref].pop(str(source), None)
        if not data[ref]:
            data.pop(ref, None)
    else:
        data.pop(ref, None)
    save_history_file(cfg, data)
    return {"ok": True, "ref": ref, "cleared": True}


def _sheet_title(ref, used):
    """Nom d'onglet Excel valide (31 caractères max, sans []:*?/\\) et unique."""
    base = "".join("_" if c in '[]:*?/\\' else c for c in str(ref)).strip() or "ref"
    base = base[:28]
    name, n = base, 2
    while name.lower() in used:
        name = f"{base[:26]}_{n}"
        n += 1
    used.add(name.lower())
    return name


SOURCE_COLORS = {"sonepar": "1976D2", "rexel": "D97706", "materielelectrique": "7C3AED", "bricomarche": "15803D"}
SOURCE_LABELS = {"sonepar": "Sonepar", "rexel": "Rexel", "materielelectrique": "Matériel-Elec.", "bricomarche": "Bricomarché"}


def cmd_export_history(cfg, items):
    """Exporte l'historique des prix des références demandées dans un classeur Excel :
    un onglet « Récapitulatif » + un onglet par référence (tableau date x fournisseur + courbe).
    Le fichier est écrit dans le dossier « exports » à côté de ce script, puis ouvert."""
    try:
        from openpyxl import Workbook
        from openpyxl.chart import Reference
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
    except ImportError:
        return {
            "error": "Le module openpyxl n'est pas installé : relance installer_dependances.bat "
            "(il l'installe), puis réessaie."
        }
    items = [i for i in (items or []) if isinstance(i, dict) and str(i.get("ref") or "").strip()]
    if not items:
        return {"error": "Aucune référence à exporter."}

    data = load_history_file(cfg)
    wb = Workbook()
    summary = wb.active
    summary.title = "Récapitulatif"
    head = [
        "Réf.",
        "Désignation",
        "Fournisseur",
        "Dernier prix",
        "Date",
        "Prix mini",
        "Date mini",
        "Prix maxi",
        "Date maxi",
        "Variation depuis le 1er relevé",
        "Nb de relevés",
    ]
    summary.append(head)
    bold = Font(bold=True)
    fill = PatternFill("solid", fgColor="DDEBF7")
    for c in summary[1]:
        c.font = bold
        c.fill = fill
        c.alignment = Alignment(wrap_text=True, vertical="center")

    used = {"récapitulatif"}
    exported, empty = 0, []
    for it in items:
        ref = str(it["ref"]).strip()
        desig = str(it.get("designation") or "")
        entry = data.get(ref) or {}
        series = {}
        for source, e in entry.items():
            pts = _flatten_entry_points(e)
            if pts:
                series[source] = pts
        if not series:
            empty.append(ref)
            continue

        ws = wb.create_sheet(_sheet_title(ref, used))
        ws["A1"] = ref
        ws["A1"].font = Font(bold=True, size=13)
        ws["A2"] = desig
        sources = sorted(series.keys())
        header_row = 4
        # Un bloc de 2 colonnes (Date | Prix) par fournisseur : chaque fournisseur a ses propres
        # dates de relevé, la courbe (nuage de points relié) n'a donc aucun « trou » à combler.
        from openpyxl.chart import ScatterChart, Series
        from openpyxl.worksheet.properties import PageSetupProperties

        ch = ScatterChart()
        ch.title = f"{ref} — prix HT par fournisseur"
        ch.height, ch.width = 9, 20
        ch.y_axis.title = "€ HT"
        ch.y_axis.number_format = "#,##0.00"
        ch.x_axis.number_format = "dd/mm/yyyy"
        ch.x_axis.delete = False
        ch.y_axis.delete = False
        ch.legend.position = "b"
        max_len = 0
        for k, s in enumerate(sources):
            c0 = 1 + 3 * k
            pts = series[s]
            max_len = max(max_len, len(pts))
            ws.cell(row=header_row - 1, column=c0, value=SOURCE_LABELS.get(s, s)).font = bold
            ws.cell(row=header_row, column=c0, value="Date")
            ws.cell(row=header_row, column=c0 + 1, value="Prix HT")
            for c in (ws.cell(row=header_row, column=c0), ws.cell(row=header_row, column=c0 + 1)):
                c.font = bold
                c.fill = fill
            for i, pt in enumerate(pts, start=header_row + 1):
                try:
                    ws.cell(row=i, column=c0, value=datetime.date.fromisoformat(pt["date"])).number_format = "dd/mm/yyyy"
                except ValueError:
                    ws.cell(row=i, column=c0, value=pt["date"])
                ws.cell(row=i, column=c0 + 1, value=pt["price"]).number_format = '#,##0.00 "€"'
            ws.column_dimensions[get_column_letter(c0)].width = 13
            ws.column_dimensions[get_column_letter(c0 + 1)].width = 12
            ws.column_dimensions[get_column_letter(c0 + 2)].width = 3
            last_row = header_row + len(pts)
            xs = Reference(ws, min_col=c0, min_row=header_row + 1, max_row=last_row)
            ys = Reference(ws, min_col=c0 + 1, min_row=header_row + 1, max_row=last_row)
            ser = Series(ys, xs, title=SOURCE_LABELS.get(s, s))
            col = SOURCE_COLORS.get(s)
            ser.marker.symbol = "circle"
            ser.marker.size = 6
            ser.smooth = False
            if col:  # mêmes couleurs que la courbe de l'extension
                ser.graphicalProperties.line.solidFill = col
                ser.graphicalProperties.line.width = 22000
                ser.marker.graphicalProperties.solidFill = col
                ser.marker.graphicalProperties.line.solidFill = col
            ch.series.append(ser)
        if max_len >= 2:
            ws.add_chart(ch, f"A{header_row + max_len + 3}")  # la courbe sous les tableaux
        ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 1

        for s in sources:
            pts = series[s]
            first, last = pts[0], pts[-1]
            mn = min(pts, key=lambda p: p["price"])
            mx = max(pts, key=lambda p: p["price"])
            var = (last["price"] - first["price"]) / first["price"] if first["price"] else None
            summary.append(
                [
                    ref,
                    desig,
                    SOURCE_LABELS.get(s, s),
                    last["price"],
                    last["date"],
                    mn["price"],
                    mn["date"],
                    mx["price"],
                    mx["date"],
                    var,
                    len(pts),
                ]
            )
            r = summary.max_row
            for col in (4, 6, 8):
                summary.cell(row=r, column=col).number_format = '#,##0.00 "€"'
            summary.cell(row=r, column=10).number_format = "+0.0%;-0.0%;0.0%"
            if var is not None and abs(var) >= 0.10:
                summary.cell(row=r, column=10).fill = PatternFill("solid", fgColor="FCE4D6" if var > 0 else "E2EFDA")
        exported += 1

    if not exported:
        return {"error": "Aucun historique enregistré pour les références choisies " "(lance d'abord une recherche de prix)."}
    for j, w in enumerate([14, 44, 16, 13, 12, 12, 12, 12, 12, 18, 12], start=1):
        summary.column_dimensions[get_column_letter(j)].width = w
    summary.freeze_panes = "A2"
    summary.auto_filter.ref = summary.dimensions

    out_dir = os.path.join(HERE, "exports")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "historique_prix_" + datetime.datetime.now().strftime("%Y%m%d_%H%M%S") + ".xlsx")
    wb.save(path)
    opened = False
    try:
        os.startfile(path)  # Windows : ouvre le classeur dans Excel
        opened = True
    except Exception as e:
        log(f"ouverture du classeur impossible : {e}")
    return {"ok": True, "path": path, "exported": exported, "empty": empty, "opened": opened}


def read_message():
    raw_len = sys.stdin.buffer.read(4)
    if len(raw_len) == 0:
        sys.exit(0)
    length = struct.unpack("<I", raw_len)[0]
    data = sys.stdin.buffer.read(length)
    return json.loads(data.decode("utf-8"))


def send_message(obj):
    data = json.dumps(obj, ensure_ascii=False, default=_json_default).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(data)))
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def connect(mdb_path):
    conn_str = r"DRIVER={Microsoft Access Driver (*.mdb, *.accdb)};" + f"DBQ={mdb_path};"
    return pyodbc.connect(conn_str, autocommit=False)


def cmd_list(cfg, filter_text, limit):
    if cfg.get("_config_error"):
        return {"error": cfg["_config_error"]}
    if not cfg["mdb_path"]:
        return {"error": "mdb_path non renseigné dans native_host_config.json"}
    if not os.path.exists(cfg["mdb_path"]):
        return {"error": f"Introuvable (repr={cfg['mdb_path']!r}). {diagnose_missing_path(cfg['mdb_path'])}"}
    limit = max(1, min(int(limit or 20), 5000))
    conn = connect(cfg["mdb_path"])
    cur = conn.cursor()
    table = cfg.get("table", "Produits")
    sql = f"SELECT TOP {limit} CodeProduit, DescriptionProduit, BarCode, PrixTarif, Remise, FraisGeneraux FROM [{table}]"
    params = []
    if filter_text:
        sql += " WHERE CodeProduit LIKE ? OR DescriptionProduit LIKE ?"
        like = f"%{filter_text}%"
        params = [like, like]
    cur.execute(sql, params) if params else cur.execute(sql)
    rows = cur.fetchall()
    conn.close()
    products = [
        {
            "CodeProduit": r[0],
            "DescriptionProduit": r[1],
            "BarCode": r[2],
            "PrixTarif": r[3],
            "Remise": r[4] or 0,
            "FraisGeneraux": r[5] or 1,
        }
        for r in rows
    ]
    return {"products": products}


def cmd_update(cfg, rows):
    if cfg.get("_config_error"):
        return {"error": cfg["_config_error"]}
    if not cfg["mdb_path"]:
        return {"error": "mdb_path non renseigné dans native_host_config.json"}
    if not os.path.exists(cfg["mdb_path"]):
        return {"error": f"Introuvable (repr={cfg['mdb_path']!r}). {diagnose_missing_path(cfg['mdb_path'])}"}
    if not rows:
        return {"updated": 0, "skipped": 0}

    if not cfg.get("confirmed"):
        return {
            "error": "Mode simulation : passe \"confirmed\": true dans native_host_config.json "
            "une fois que tu as vérifié le résultat sur un fichier de test.",
            "updated": 0,
            "skipped": len(rows),
        }

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    shutil.copy2(cfg["mdb_path"], f"{cfg['mdb_path']}.backup_{ts}")

    table = cfg.get("table", "Produits")
    conn = connect(cfg["mdb_path"])
    cur = conn.cursor()
    updated, skipped = 0, 0
    for row in rows:
        ref = row.get("CodeProduit")
        prix_tarif = row.get("PrixTarif")
        prix_tarif = float(prix_tarif) if prix_tarif is not None else None
        # Mise à jour de la désignation seule (ex. marquer "(ARTICLE A SUPPRIMER)") : aucun prix
        # n'est touché, DateMAJ non plus.
        if ref is not None and prix_tarif is None and row.get("DescriptionProduit") is not None:
            cur.execute(f"UPDATE [{table}] SET DescriptionProduit=? WHERE CodeProduit=?", [row["DescriptionProduit"], ref])
            if cur.rowcount:
                updated += 1
            else:
                skipped += 1
            continue
        if ref is None or prix_tarif is None:
            skipped += 1
            continue
        cur.execute(f"SELECT Remise, FraisGeneraux FROM [{table}] WHERE CodeProduit = ?", [ref])
        r = cur.fetchone()
        if not r:
            skipped += 1
            continue
        remise, fg = float(r[0] or 0), float(r[1] or 1)
        prix_unitaire = round(prix_tarif * (1 - remise / 100), 2)
        prix_revient = round(prix_unitaire * fg, 2)
        benefice = 1.3
        prix_vente = round(prix_revient * benefice, 2)

        set_parts = ["PrixTarif=?", "PrixUnitaire=?", "PrixRevient=?", "Benefice=?", "PrixVente=?"]
        vals = [prix_tarif, prix_unitaire, prix_revient, benefice, prix_vente]
        # Préfixe (S)/(R)/(M) : optionnel, envoyé par l'extension pour identifier d'un coup
        # d'œil le fournisseur dans Batifree. Absent -> la désignation n'est pas touchée.
        description = row.get("DescriptionProduit")
        if description is not None:
            set_parts.append("DescriptionProduit=?")
            vals.append(description)
        set_clause = ", ".join(set_parts)

        try:
            cur.execute(
                f"UPDATE [{table}] SET {set_clause}, DateMAJ=? WHERE CodeProduit=?", vals + [datetime.datetime.now(), ref]
            )
        except pyodbc.Error as e:
            log(f"MAJ avec DateMAJ refusee pour {ref} ({e}), nouvel essai sans DateMAJ")
            cur.execute(f"UPDATE [{table}] SET {set_clause} WHERE CodeProduit=?", vals + [ref])
        updated += 1
    conn.commit()
    conn.close()
    return {"updated": updated, "skipped": skipped}


def cmd_ping(cfg):
    info = {
        "ok": True,
        "python": sys.version.split()[0],
        "bits": 64 if sys.maxsize > 2**32 else 32,
        "pilotes_access": [d for d in pyodbc.drivers() if "Access" in d],
        "config": CONFIG_PATH,
        "mdb_path": cfg.get("mdb_path"),
        "mdb_existe": bool(cfg.get("mdb_path")) and os.path.exists(cfg.get("mdb_path", "")),
        "mode": "ecriture reelle" if cfg.get("confirmed") else "simulation (rien n'est ecrit)",
        "choices_path": choices_path(cfg),
        "choices_existe": os.path.exists(choices_path(cfg)),
        "history_path": history_path(cfg),
        "history_existe": os.path.exists(history_path(cfg)),
    }
    if cfg.get("_config_error"):
        info["erreur_config"] = cfg["_config_error"]
    return info


def main():
    log("pont demarre")
    while True:
        try:
            msg = read_message()
        except SystemExit:
            raise
        except Exception:
            log("lecture message impossible:\n" + traceback.format_exc())
            return
        try:
            cmd = msg.get("cmd")
            cfg = load_config()
            log(f"commande recue: {cmd}")
            if cmd == "ping":
                send_message(cmd_ping(cfg))
            elif cmd == "list":
                send_message(cmd_list(cfg, msg.get("filter", ""), msg.get("limit", 20)))
            elif cmd == "update":
                send_message(cmd_update(cfg, msg.get("rows", [])))
            elif cmd == "get_choices":
                send_message(cmd_get_choices(cfg))
            elif cmd == "save_choice":
                send_message(cmd_save_choice(cfg, msg.get("ref"), msg.get("data") or {}))
            elif cmd == "get_config":
                send_message(cmd_get_config(cfg))
            elif cmd == "set_config":
                send_message(cmd_set_config(msg.get("config") or {}))
            elif cmd == "record_price":
                send_message(cmd_record_price(cfg, msg.get("ref"), msg.get("source"), msg.get("price"), msg.get("date")))
            elif cmd == "get_history":
                send_message(cmd_get_history(cfg, msg.get("ref")))
            elif cmd == "export_history":
                send_message(cmd_export_history(cfg, msg.get("items")))
            elif cmd == "clear_history":
                send_message(cmd_clear_history(cfg, msg.get("ref"), msg.get("source")))
            else:
                send_message({"error": f"commande inconnue: {cmd}"})
        except Exception as e:
            log("ERREUR:\n" + traceback.format_exc())
            send_message({"error": f"Erreur dans le pont : {e} (details dans native_host.log)"})


if __name__ == "__main__":
    main()
