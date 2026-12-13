"""Mise en forme / lecture des valeurs affichées (format français)."""

from __future__ import annotations

from .extract import parse_date, parse_montant


def fmt_montant(v, vide="") -> str:
    if v is None or v == "":
        return vide
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    s = f"{v:,.2f}".replace(",", " ").replace(".", ",")
    return s


def fmt_nombre(v) -> str:
    if v is None or v == "":
        return ""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return str(v)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:g}".replace(".", ",")


def fmt_date(iso) -> str:
    if not iso:
        return ""
    s = str(iso)
    if len(s) >= 10 and s[4] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[:4]}"
    return s


def lire_date(txt) -> str | None:
    if txt is None or str(txt).strip() == "":
        return ""
    s = str(txt).strip()
    d = parse_date(s)
    if d:
        return d
    # « 12/10 » → année courante de la feuille non connue ici : on renvoie None
    return None


def lire_nombre(txt):
    if txt is None or str(txt).strip() == "":
        return None
    return parse_montant(str(txt).replace(" ", "").replace("%", ""))
