"""Lecture automatique des factures PDF (texte du PDF + nom du fichier)."""

from __future__ import annotations

import difflib
import logging
import hashlib
import os
import re
import unicodedata
from datetime import date

try:
    import pypdf
except ImportError:  # pragma: no cover
    pypdf = None

TAUX_STANDARD = [20.0, 10.0, 5.5, 2.1]
SIREN_ENTREPRISE = ""  # SIREN de l'entreprise (repris des paramètres de DF artisan au démarrage du suivi)

# ------------------------------------------------------------------ utilitaires


def sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if unicodedata.category(c) != "Mn")


def cle_nom(s: str) -> str:
    """Clé de comparaison d'un nom : minuscules, sans accents ni ponctuation."""
    return re.sub(r"[^a-z0-9]", "", sans_accents(s).lower())


def nom_proche(nom: str, connus: list[str], seuil: float = 0.82) -> tuple[str | None, float]:
    """Cherche dans `connus` un nom identique ou très proche. Renvoie (nom, score)."""
    k = cle_nom(nom)
    if not k:
        return None, 0.0
    meilleur, score = None, 0.0
    for c in connus:
        kc = cle_nom(c)
        if not kc:
            continue
        if kc == k:
            return c, 1.0
        s = difflib.SequenceMatcher(None, k, kc).ratio()
        if len(k) >= 4 and len(kc) >= 4 and (kc.startswith(k) or k.startswith(kc)):
            s = max(s, 0.9)
        if s > score:
            meilleur, score = c, s
    return (meilleur, score) if score >= seuil else (None, score)


def empreinte_fichier(chemin: str) -> str:
    h = hashlib.sha1()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 16), b""):
            h.update(bloc)
    return h.hexdigest()


def texte_pdf(chemin: str) -> str:
    if pypdf is None:
        return ""
    try:
        lecteur = pypdf.PdfReader(chemin)
    except Exception:
        return ""
    pages = []
    for p in lecteur.pages:
        _reparer_polices(p)
        try:
            pages.append(p.extract_text(extraction_mode="layout"))
        except Exception:
            try:
                pages.append(p.extract_text())
            except Exception:
                pages.append("")
    return "\n".join(pages).replace("␣", " ").replace("/Hsingle", "-").replace(" ", " ")


logging.getLogger("pypdf").setLevel(logging.ERROR)  # pas de messages techniques dans la console


def _reparer_polices(page):
    """Certains logiciels (ex. wPDF, utilisé par des logiciels de comptabilité) écrivent des tables de caractères
    invalides (« <0043#0> ») : on les corrige pour que le texte soit lisible."""
    try:
        polices = page["/Resources"]["/Font"]
    except Exception:
        return
    try:
        for _, ref in polices.items():
            f = ref.get_object()
            tu = f.get("/ToUnicode")
            if tu is None:
                continue
            tu = tu.get_object()
            data = tu.get_data()
            if b"#" in data:
                tu.set_data(re.sub(rb"<([0-9A-Fa-f]+)#[0-9]+>", rb"<\1>", data))
    except Exception:
        pass


# « 1 234,56 », « 1.234,56 », « 85,00 », et format anglais « 1,335.20 » (factures Sonepar…)
RE_MONTANT = re.compile(
    r"(?<![\d.,])(-?\d{1,3}(?:[ .]\d{3})+|-?\d{1,3}(?:,\d{3})+(?=\.\d{2}(?!\d))|-?\d+)" r"[,.](\d{2})(?![\d])"
)


def montants(ligne: str) -> list[float]:
    res = []
    for m in RE_MONTANT.finditer(ligne):
        ent = m.group(1).replace(" ", "").replace(".", "").replace(",", "")
        try:
            res.append(float(f"{ent}.{m.group(2)}"))
        except ValueError:
            pass
    return res


def parse_montant(s: str) -> float | None:
    if s is None:
        return None
    s = str(s).strip().replace("€", "").replace(" ", "").replace(" ", "")
    if not s:
        return None
    if s.count(",") == 1 and s.count(".") >= 1:
        s = s.replace(".", "")
    s = s.replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError:
        return None


RE_DATE = re.compile(r"(?<!\d)(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4}|\d{2})(?!\d)")


def parse_date(s: str) -> str | None:
    """Renvoie une date ISO AAAA-MM-JJ à partir de jj/mm/aa(aa) ou AAAA-MM-JJ."""
    if not s:
        return None
    s = str(s).strip()
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", s)
    if m:
        a, mo, j = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = RE_DATE.search(s)
        if not m:
            return None
        j, mo, a = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a < 100:
            a += 2000
    try:
        return date(a, mo, j).isoformat()
    except ValueError:
        return None


def taux_proche(ht: float, tva: float) -> float | None:
    if not ht:
        return None
    r = tva / ht * 100
    for t in TAUX_STANDARD:
        # tolérance d'arrondi : 1 centime sur la TVA (plus une marge relative)
        if abs(tva - ht * t / 100) <= max(0.015, ht * t / 100 * 0.004):
            return t
    if abs(tva) < 0.005:
        return 0.0
    return round(r, 2)


# -------------------------------------------------------------- nom du fichier


def analyser_nom_fichier(nom: str) -> dict:
    """« Facture - 2026-08-28 - Leclerc - Carburant.pdf »
    « 2026-09-23- Facture 213 - M. Blanchot - Contrôle de fuite.pdf »"""
    base = os.path.splitext(os.path.basename(nom))[0]
    res: dict = {}
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", base)
    if m:
        res["date"] = parse_date(m.group(0))
        base = base[: m.start()] + " - " + base[m.end() :]
    m = re.search(r"\bFacture\s*(?:n°|N°|no)?\s*(\d+)\b", base, re.I)
    if m:
        res["numero"] = m.group(1)
        base = base[: m.start()] + " - " + base[m.end() :]
    segs = [s.strip(" _.") for s in re.split(r"\s+-\s*|\s*-\s+|_-_", base)]
    if any(re.fullmatch(r"(?i)avoirs?", s.strip(" _.()")) for s in segs):
        res["avoir"] = True
    segs = [s.strip() for s in segs]
    segs = [s for s in segs if s and not re.fullmatch(r"(?i)\(?\s*(factures?|avoirs?)\s*\)?", s)]
    segs = [s[1:-1].strip() if s.startswith("(") and s.endswith(")") else s for s in segs]
    if segs:
        res["tiers"] = segs[0]
    if len(segs) > 1:
        res["objet"] = " - ".join(segs[1:])
    return res


# ------------------------------------------------------------------- contenu

MOTS_TTC = r"(?:total\s*t\.?t\.?c\.?|net\s*t\.?t\.?c\.?|montant\s*t\.?t\.?c|t\.?t\.?c\.?|total\s*ttc|montant\s*reel|net\s*a\s*payer|net\s*à\s*payer)"
MOTS_HT = r"(?:total\s*h\.?t\.?|net\s*h\.?t\.?|montant\s*h\.?t|total\s*ht)"
MOTS_TVA = r"(?:total\s*t\.?v\.?a\.?|montant\s*tva|\btva\b|t\.v\.a\.)"


def _valeur_apres(texte: str, motif: str) -> list[float]:
    vals = []
    for m in re.finditer(motif, texte, re.I):
        reste = texte[m.end() : m.end() + 160].split("\n")[0]
        v = montants(reste)
        if v:
            vals.append(v[0])
    return vals


# Totaux « finaux » d'une facture (après déduction d'un acompte éventuel)
FINAL_TTC = [
    r"total\s*t[.,]?\s*t[.,]?\s*c[.,]?",
    r"net\s*[àa]\s*payer",
    r"net\s*t[.,]?t[.,]?c",
    r"total\s*[àa]\s*payer",
    r"montant\s*total\s*t[.,]?t[.,]?c",
    r"facture\s*total",
    r"montant\s*net\s*t[.,]?t[.,]?c",
    r"reste\s*(?:t[.,]?t[.,]?c\s*)?[àa]\s*(?:payer|r[ée]gler)",
]
FINAL_HT = [r"total\s*h[.,]?\s*t[.,]?\s*net", r"net\s*h[.,]?\s*t[.,]?", r"total\s*h[.,]?\s*t[.,]?"]


def _valeurs_lignes(texte: str, motif: str) -> list[float]:
    """Montants qui suivent le motif sur la même ligne (lignes d'acompte exclues)."""
    vals = []
    for l in texte.split("\n"):
        for m in re.finditer(motif, l, re.I):
            # libellé situé juste avant le mot-clé (une ligne peut contenir deux colonnes)
            avant = re.split(r"\s{3,}|\|", l[: m.start()])[-1]
            if re.search(r"(?i)acompte|travaux|d[ée]j[àa]", avant + l[m.start() : m.end()]):
                continue
            v = montants(l[m.end() :])
            if v:
                vals.append(v[0])
    return vals


def totaux_finaux(texte: str) -> dict | None:
    """HT et TTC lus à côté de « Total HT (net) » / « Total TTC » et cohérents entre eux
    (TTC = HT + TVA à un taux normal). La TVA est déduite : elle peut être illisible."""
    ttcs = []
    for mo in FINAL_TTC:
        ttcs += _valeurs_lignes(texte, mo)
    if not ttcs:
        return None
    for mo in FINAL_HT:  # « Total HT net » prioritaire sur « Total HT »
        hts = _valeurs_lignes(texte, mo)
        for ttc in reversed(ttcs):  # le dernier total TTC du document est le montant dû
            for ht in reversed(hts):
                if 0 < ht <= ttc:
                    t = taux_proche(ht, round(ttc - ht, 2))
                    if t in TAUX_STANDARD or (t == 0.0 and abs(ttc - ht) < 0.005):
                        return {"ht": ht, "tva": round(ttc - ht, 2), "ttc": ttc, "taux": t}
    return None


def totaux_tableau(texte: str) -> dict | None:
    """Tableau de totaux en colonnes (ex. Sonepar) : une ligne de titres « Montant H.T / T.V.A. / Montant TTC »
    suivie de la ligne des valeurs. On garde le dernier tableau du document où HT + TVA = TTC."""
    lignes = texte.split("\n")
    res = None
    for i, l in enumerate(lignes):
        if not (
            re.search(r"(?i)h\.?\s*t\.?", l) and re.search(r"(?i)t\.?\s*v\.?\s*a", l) and re.search(r"(?i)t\.?\s*t\.?\s*c", l)
        ):
            continue
        suivantes = [x for x in lignes[i + 1 : i + 4] if x.strip()][:2]
        for x in suivantes:
            v = [m for m in montants(RE_DATE.sub(" ", x)) if m > 0]
            trouve = None
            for a in range(len(v)):
                for b in range(len(v)):
                    for c in range(len(v)):
                        if len({a, b, c}) == 3 and abs(v[a] + v[b] - v[c]) < 0.015 and v[a] > v[b]:
                            t = taux_proche(v[a], v[b])
                            if t in TAUX_STANDARD and (trouve is None or v[c] > trouve["ttc"]):
                                trouve = {"ht": v[a], "tva": v[b], "ttc": v[c], "taux": t}
            if trouve:
                res = trouve
                break
    return res


RE_EXONERE = re.compile(
    r"(?i)exon[ée]r|art(?:icle)?\.?\s*(?:261|259|293\s*B|138)|tva\s*non\s*applicable|"
    r"total\s*t[.,]?v[.,]?a[.,]?\s*:?\s*0[.,]00|(?<![\d,.])0(?:[.,]0+)?\s*%"
)


def totaux_sans_tva(texte: str) -> dict | None:
    """Factures sans TVA (exonération, vente intracommunautaire, cotisation…) : HT = TTC."""
    sans_mention_tva = not re.search(r"(?i)\btva\b|t\.v\.a", texte)  # ex. avis d'échéance d'assurance
    if not RE_EXONERE.search(texte) and not sans_mention_tva:
        return None
    vals = []
    for mo in FINAL_TTC:
        vals += _valeurs_lignes(texte, mo)
    if not vals:
        for l in texte.split("\n"):  # ligne « TOTAL … 22,92 »
            if re.match(r"(?i)\s*total\b", l) and not re.search(r"(?i)total\s*t[.,]?v[.,]?a", l):
                v = montants(l)
                if v:
                    vals.append(v[-1])
    if not vals:
        return None
    ttc = vals[-1]
    # si une TVA non nulle apparaît à côté d'un total, ce n'est pas une facture sans TVA
    for v in _valeurs_lignes(texte, r"total\s*t[.,]?v[.,]?a|montant\s*tva"):
        if v > 0.005:
            return None
    res = {"ht": ttc, "tva": 0.0, "ttc": ttc, "taux": 0.0}
    if sans_mention_tva:
        res["note"] = "Aucune TVA indiquée sur le document : HT = TTC"
    return res


def chercher_totaux(texte: str) -> dict:
    """Trouve HT / TVA / TTC.  1) totaux finaux « Total HT (net) » + « Total TTC » cohérents ;
    2) sinon trois montants cohérents (HT + TVA = TTC avec un taux de TVA normal), en
    privilégiant ceux situés près des mots « Total », « TTC », « Net »…"""
    fin = totaux_finaux(texte)
    if not fin:
        fin = totaux_tableau(texte)
    if not fin:
        fin = totaux_sans_tva(texte)
    if fin:
        note = fin.pop("note", None)
        res = dict(fin, doutes={"taux": note} if note else {})
        if re.search(r"(?i)acompte\s*(?:h[.,]?t|t[.,]?t[.,]?c|vers|d[ée]duit|r[ée]gl|d[ée]j)", texte):
            res["doutes"]["ht"] = "Facture avec acompte : montants après déduction de l'acompte"
        return res
    lignes = texte.split("\n")
    tous: dict[float, int] = {}
    for i, l in enumerate(lignes):
        if RE_DATE.search(l) and len(montants(l)) == 0:
            continue
        for v in montants(RE_DATE.sub(" ", l)):
            if v > 0:
                tous.setdefault(v, i)
    ttc_kw = _valeur_apres(texte, MOTS_TTC)
    ht_kw = _valeur_apres(texte, MOTS_HT)
    tva_kw = _valeur_apres(texte, MOTS_TVA)
    valeurs = sorted(tous)
    ens = set(valeurs)
    candidats = []
    for i, ht in enumerate(valeurs):
        for tva in valeurs[:i]:
            ttc = round(ht + tva, 2)
            if ttc in ens or round(ttc + 0.01, 2) in ens or round(ttc - 0.01, 2) in ens:
                ttc_reel = ttc if ttc in ens else (round(ttc + 0.01, 2) if round(ttc + 0.01, 2) in ens else round(ttc - 0.01, 2))
                t = taux_proche(ht, tva)
                if t in TAUX_STANDARD:
                    score = ttc_reel
                    if ttc_reel in ttc_kw:
                        score += 1e6
                    if ht in ht_kw:
                        score += 1e5
                    if tva in tva_kw:
                        score += 1e4
                    candidats.append((score, ht, tva, ttc_reel, t))
    res: dict = {"doutes": {}}
    if candidats:
        candidats.sort(reverse=True)
        _, ht, tva, ttc, t = candidats[0]
        res.update(ht=ht, tva=tva, ttc=ttc, taux=t)
        confirme = ttc in ttc_kw or ht in ht_kw
        if not confirme:
            autres = {c[3] for c in candidats[1:] if c[3] != ttc}
            if autres:
                res["doutes"]["ttc"] = "Montants trouvés sans certitude, à vérifier"
        # plusieurs taux de TVA ?
        taux_txt = {float(x.replace(",", ".")) for x in re.findall(r"(?i)tva\s*(?:à|a)?\s*(\d{1,2}(?:[,.]\d{1,2})?)\s*%", texte)}
        if len({x for x in taux_txt if x in TAUX_STANDARD}) > 1:
            res["doutes"]["taux"] = "Plusieurs taux de TVA sur la facture"
        return res
    # pas de triplet cohérent : on se rabat sur le TTC seul
    ttc = None
    if ttc_kw:
        ttc = max(ttc_kw)
    else:
        m = re.search(r"(?i)(?:EUR|TTC|TOTAL)[^\d\n]{0,12}(\d{1,5})(?:[,.]\s?|\s{1,4})(\d{2})(?!\d)", texte)
        if m:
            ttc = float(f"{m.group(1)}.{m.group(2)}")
    if ttc:
        if ht_kw and tva_kw and abs(ht_kw[0] + tva_kw[0] - ttc) < 0.02:
            res.update(ht=ht_kw[0], tva=tva_kw[0], ttc=ttc, taux=taux_proche(ht_kw[0], tva_kw[0]))
        else:
            ht = round(ttc / 1.2, 2)
            res.update(ttc=ttc, ht=ht, tva=round(ttc - ht, 2), taux=20.0)
            res["doutes"]["ht"] = "HT et TVA calculés à 20 % depuis le TTC (lecture difficile)"
            res["doutes"]["ttc"] = "TTC lu sur un document peu lisible, à vérifier"
    else:
        res["doutes"]["ttc"] = "Montants non trouvés : à saisir"
    return res


MOTIFS_NUMERO = [
    r"Facture\s*:\s*(FAC\s?\d+)",
    r"Document\s*No\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"FACTURE\s+N[°o]\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"N[°o]\s*(?:de\s*)?facture\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"Facture\s*N[°o]\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"Invoice\s*(?:number|n[°o])\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"Num[ée]ro\s*de\s*(?:la\s*)?facture\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"Pi[èe]ce\s*n[°o]\s*:?\s*([A-Z0-9][A-Z0-9\-/]{3,})",
    r"FACTURE\s+(\d{4}\s*/\s*\d+)\b",
]


def chercher_numero(texte: str) -> str | None:
    for mo in MOTIFS_NUMERO:
        m = re.search(mo, texte, re.I)
        if m:
            return m.group(1).replace(" ", "")
    # en-tête « No Piece » puis valeur sur la ligne suivante
    lignes = texte.split("\n")
    for i, l in enumerate(lignes):
        if re.search(r"(?i)\bN[o°]\s*Pi[eè]ce", l):
            for l2 in lignes[i + 1 : i + 3]:
                m = re.search(r"\b([A-Z]{0,3}\d{4,})\b", l2)
                if m:
                    return m.group(1)
    return None


MOTIFS_DATE = [
    r"D[ée]livr[ée]e?\s*le\s*:?\s*",
    r"Date\s*de\s*facturation\s*:?\s*",
    r"Date\s*(?:de\s*)?facture\s*:?\s*",
    r"\bDu\s*:\s*",
    r"Factur[ée]e?\s*le\s*:?\s*",
    r"\bDate\s*:\s*",
    r"\bLe\s+",
    r"Date\s*:?\s*",
]


def chercher_date(texte: str) -> str | None:
    for mo in MOTIFS_DATE:
        for m in re.finditer(mo, texte, re.I):
            avant = sans_accents(texte[max(0, m.start() - 25) : m.start()]).lower()
            if re.search(r"echeance|tard|limite|avant|livraison|commande|valable", avant):
                continue
            d = parse_date(texte[m.end() : m.end() + 12])
            if d:
                return d
    return None


def chercher_echeance(texte: str) -> str | None:
    for mo in [
        r"[ÉE]ch[ée]ance(?:\s*de\s*facture)?\s*:?\s*",
        r"au\s*plus\s*tard\s*le\s*",
        r"date\s*limite\s*de\s*paiement\s*:?\s*",
    ]:
        m = re.search(mo, texte, re.I)
        if m:
            d = parse_date(texte[m.end() : m.end() + 12])
            if d:
                return d
    return None


def chercher_mode_paiement(texte: str) -> str | None:
    t = sans_accents(texte).lower()
    if re.search(
        r"carte\s*bleue|reglement\s*cb|paye\s*en\s*ligne\s*par\s*carte|carte\s*bancaire|paiement\s*cb|\bcb\s*comptant", t
    ):
        return "CB"
    if re.search(r"\blcr\b|lettre\s*de\s*change", t):
        return "LCR"
    if re.search(r"prelevement", t):
        return "Prélèvement"
    return None


def chercher_commande(texte: str) -> str | None:
    m = re.search(r"(?i)Votre\s*(?:n[°o]\s*de\s*)?(?:cde|commande)\s*:\s*([^\n]{2,40})", texte)
    if m:
        v = re.split(r"\s{3,}", m.group(1).strip())[0].strip()
        return v or None
    return None


def chercher_objet(texte: str) -> str | None:
    m = re.search(r"(?i)\bObjet\s*:\s*([^\n]{3,90})", texte)
    if m:
        return re.split(r"\s{3,}", m.group(1).strip())[0].strip()
    return None


# ----------------------------------------------------------------- principal


def type_depuis_chemin(chemin: str) -> str | None:
    p = sans_accents(chemin).lower().replace("\\", "/")
    parts = p.split("/")
    for part in reversed(parts[:-1]):
        if "client" in part and "fournisseur" not in part:
            return "client"
        if "fournisseur" in part and "client" not in part:
            return "fournisseur"
    return None


def _xml_cii_brut(chemin: str) -> bytes | None:
    """Cherche le XML CII (Factur-X) dans les flux du PDF, sans passer par la lecture des pièces jointes."""
    import zlib

    try:
        with open(chemin, "rb") as f:
            brut = f.read()
    except OSError:
        return None
    for m in re.finditer(rb"stream\r?\n", brut):
        debut = m.end()
        fin = brut.find(b"endstream", debut)
        if fin < 0:
            continue
        bloc = brut[debut:fin]
        for essai in (bloc, None):
            try:
                donnees = (
                    essai
                    if essai is not None and b"CrossIndustryInvoice" in essai[:4000]
                    else zlib.decompressobj().decompress(bloc)
                )
            except zlib.error:
                donnees = b""
            if b"CrossIndustryInvoice" in donnees[:4000]:
                i = donnees.find(b"<")
                return donnees[i:].rstrip(b"\r\n") if i >= 0 else None
            if essai is None:
                break
    return None


def lire_facturx(chemin: str) -> dict | None:
    """Données structurées d'un PDF Factur-X (fichier XML CII joint) : n°, dates, vendeur, acheteur, montants.
    Bien plus sûr que la lecture du texte : les factures électroniques reçues en sont toutes munies."""
    if not str(chemin).lower().endswith(".pdf"):
        return None
    xml = None
    try:
        pj = pypdf.PdfReader(chemin).attachments if pypdf is not None else {}
        for nom, contenus in (pj or {}).items():
            if str(nom).lower() in ("factur-x.xml", "zugferd-invoice.xml", "xrechnung.xml") and contenus:
                xml = contenus[0]
                break
    except Exception:
        xml = None
    if not xml:
        xml = _xml_cii_brut(chemin)  # secours : fichier XML cherché directement dans les flux du PDF
    if not xml:
        return None
    import xml.etree.ElementTree as ET

    try:
        racine = ET.fromstring(xml)
    except ET.ParseError:
        return None
    loc = lambda el: el.tag.rsplit("}", 1)[-1]

    def chemin_(el, *noms):
        for n in noms:
            if el is None:
                return None
            el = next((x for x in el if loc(x) == n), None)
        return el

    def texte_(el, *noms):
        x = chemin_(el, *noms)
        return (x.text or "").strip() if x is not None and x.text else ""

    def date_(v):
        v = re.sub(r"\D", "", v or "")
        return "%s-%s-%s" % (v[:4], v[4:6], v[6:8]) if len(v) >= 8 else ""

    def nombre_(v):
        try:
            return round(float(v), 2) if v not in (None, "") else None
        except ValueError:
            return None

    doc = chemin_(racine, "ExchangedDocument")
    tr = chemin_(racine, "SupplyChainTradeTransaction")
    accord = chemin_(tr, "ApplicableHeaderTradeAgreement")
    regl = chemin_(tr, "ApplicableHeaderTradeSettlement")
    somme = chemin_(regl, "SpecifiedTradeSettlementHeaderMonetarySummation")
    if doc is None or somme is None:
        return None
    tva_tot = [x for x in somme if loc(x) == "TaxTotalAmount"]
    taxes = [x for x in (regl if regl is not None else []) if loc(x) == "ApplicableTradeTax"]
    taux = sorted({nombre_(texte_(t, "RateApplicablePercent")) for t in taxes if texte_(t, "RateApplicablePercent")} - {None})
    vendeur, acheteur = chemin_(accord, "SellerTradeParty"), chemin_(accord, "BuyerTradeParty")
    return {
        "numero": texte_(doc, "ID"),
        "type_code": texte_(doc, "TypeCode"),
        "date": date_(texte_(doc, "IssueDateTime", "DateTimeString")),
        "echeance": date_(texte_(regl, "SpecifiedTradePaymentTerms", "DueDateDateTime", "DateTimeString")),
        "vendeur": texte_(vendeur, "Name"),
        "vendeur_siren": texte_(vendeur, "SpecifiedLegalOrganization", "ID"),
        "acheteur": texte_(acheteur, "Name"),
        "ht": nombre_(texte_(somme, "TaxBasisTotalAmount")),
        "tva": nombre_((tva_tot[0].text or "").strip()) if tva_tot else None,
        "ttc": nombre_(texte_(somme, "GrandTotalAmount")),
        "taux": taux[0] if len(taux) == 1 else None,
        "plusieurs_taux": len(taux) > 1,
        "autoliq": any(texte_(t, "CategoryCode") == "AE" for t in taxes),
    }


def analyser_facture(
    chemin: str,
    tiers_connus: list[str],
    memoire: dict[str, dict],
    clients_connus: list[str] | None = None,
    texte: str | None = None,
    alias: dict[str, str] | None = None,
) -> dict:
    """Renvoie une écriture pré-remplie + `doutes` {champ: explication}."""
    if texte is None:
        texte = texte_pdf(chemin)
    nf = analyser_nom_fichier(chemin)
    doutes: dict[str, str] = {}
    e: dict = {"fichier": chemin}

    lisible = len(re.sub(r"\s", "", texte)) > 40
    type_t = type_depuis_chemin(chemin)
    if not type_t:
        if re.search(r"Facture\s*:\s*FAC\s?\d+", texte) or (
            SIREN_ENTREPRISE and SIREN_ENTREPRISE in texte.replace(" ", "") and re.search(r"(?i)d[ée]livr[ée] le", texte)
        ):
            type_t = "client"
        else:
            type_t = "fournisseur"
        doutes["type_tiers"] = "Type déduit du contenu (dossier non reconnu)"
    e["type_tiers"] = type_t
    e["sens"] = "crédit" if type_t == "client" else "débit"

    # tiers
    tiers = nf.get("tiers")
    if tiers and alias and cle_nom(tiers) in alias:
        tiers = alias[cle_nom(tiers)]  # correction déjà faite par l'utilisateur
    elif tiers:
        proche, score = nom_proche(tiers, tiers_connus)
        if proche:
            if cle_nom(proche) != cle_nom(tiers):
                doutes["tiers"] = f"Nom du fichier « {tiers} » rapproché de « {proche} »"
            tiers = proche
        else:
            doutes["tiers"] = "Nouveau tiers (pas encore dans la liste)"
    else:
        tl = cle_nom(texte[:3000])
        for c in sorted(tiers_connus, key=len, reverse=True):
            if len(cle_nom(c)) >= 4 and cle_nom(c) in tl:
                tiers = c
                break
        doutes["tiers"] = "Tiers deviné depuis le contenu" if tiers else "Tiers non trouvé : à saisir"
    e["tiers"] = tiers or ""

    # numéro
    num = chercher_numero(texte) if lisible else None
    if type_t == "client" and nf.get("numero"):
        n_fichier = "FAC" + nf["numero"]
        if num and cle_nom(num) != cle_nom(n_fichier):
            doutes["numero"] = f"N° dans le PDF ({num}) différent du nom de fichier ({n_fichier})"
        num = num or n_fichier
    if not num:
        doutes["numero"] = "N° de facture non trouvé"
    e["numero"] = num or ""

    # dates
    d_txt = chercher_date(texte) if lisible else None
    d_nom = nf.get("date")
    fr = lambda d: f"{d[8:10]}/{d[5:7]}/{d[:4]}"
    if d_nom:
        # la date du nom de fichier fait foi ; on signale si la facture indique autre chose
        if d_txt and d_txt != d_nom:
            doutes["date_facture"] = (
                f"Date du nom de fichier ({fr(d_nom)}) différente de celle " f"lue sur la facture ({fr(d_txt)})"
            )
    elif d_txt:
        doutes["date_facture"] = "Pas de date dans le nom du fichier : date lue sur la facture"
    e["date_facture"] = d_nom or d_txt or ""
    if not e["date_facture"]:
        doutes["date_facture"] = "Date non trouvée"
    ech = chercher_echeance(texte) if lisible else None
    e["echeance"] = ech or ""

    # montants
    # avoir : les montants peuvent être imprimés en négatif (« -10.97 ») ; on les lit sans le signe
    est_avoir = nf.get("avoir") or bool(
        re.search(r"(?im)^\s*(?:facture\s*d.)?avoir\b|\bavoir\s*n[°o]|\bavoir\s+sur\s+facture", texte[:3000])
    )
    texte_montants = re.sub(r"(?<![\w.,])-\s?(?=\d)", "", texte) if est_avoir else texte
    tot = chercher_totaux(texte_montants) if lisible else {"doutes": {"ttc": "Document sans texte lisible : saisir les montants"}}
    doutes.update(tot.pop("doutes", {}))
    for k in ("ht", "tva", "ttc", "taux"):
        e[k] = tot.get(k)
    if re.search(r"(?i)auto[\s-]?liquidation", texte):
        e["autoliq"] = "oui"
        if e.get("tva"):
            doutes["autoliq"] = "Mention d'autoliquidation mais TVA présente"
    else:
        e["autoliq"] = "non"

    # objet / chantier
    objet = nf.get("objet") or (chercher_objet(texte) if lisible else None) or chercher_commande(texte) or ""
    e["objet"] = objet
    chantier = ""
    if type_t == "client":
        chantier = tiers or ""
    else:
        cmd = (chercher_commande(texte) or "") + " " + objet
        for c in clients_connus or []:
            mots = [
                w
                for w in re.split(r"[\s.]+", sans_accents(c).lower())
                if len(w) >= 4 and w not in ("monsieur", "madame", "mme", "mr")
            ]
            if any(re.search(r"\b" + re.escape(w) + r"\b", sans_accents(cmd).lower()) for w in mots):
                chantier = c
                break
    e["chantier"] = chantier

    # nature
    nature = ""
    if tiers:
        for t, m in memoire.items():
            if cle_nom(t) == cle_nom(tiers) and m.get("nature"):
                nature = m["nature"]
                break
    if not nature:
        tx = sans_accents(texte + " " + objet).lower()
        if type_t == "client":
            nature = "prestation de service"
        elif re.search(r"gasoil|gazole|sp ?95|sp ?98|carburant|e10\b|diesel", tx):
            nature = "Carburant"
        elif re.search(r"cotisation|urssaf", tx):
            nature = "Cotisation sociale"
        else:
            doutes["nature"] = "Nature à choisir"
    e["nature"] = nature
    if nature == "Carburant":
        doutes["km"] = "Km à saisir"

    e["mode_paiement"] = (chercher_mode_paiement(texte) if lisible else None) or ""
    # AVOIR : nom de fichier « AVOIR - … » ou document intitulé « Avoir » / « Facture d'avoir »
    avoir = est_avoir
    if avoir:
        # comme dans l'Excel : avoir fournisseur au CRÉDIT (avoir client au débit), montants positifs
        e["avoir"] = True
        for k in ("ht", "tva", "ttc"):
            if e.get(k) is not None:
                e[k] = abs(e[k])
        e["sens"] = "crédit" if type_t == "fournisseur" else "débit"
        e["objet"] = ("AVOIR - " + (e.get("objet") or "")).rstrip(" -")
        if not nf.get("avoir"):
            doutes["ttc"] = "Document reconnu comme un AVOIR : enregistré au " + e["sens"] + " (à vérifier)"
    # facture électronique (Factur-X) : les données du fichier XML joint remplacent la lecture du texte
    try:
        fx = lire_facturx(chemin)
    except Exception:
        fx = None  # (en cas de souci, on garde la lecture du texte, comme avant)
    if fx and not (fx.get("numero") or fx.get("ttc") is not None):
        fx = None
    if fx:
        avant_e, avant_d = dict(e), dict(doutes)
        try:
            nom = fx["vendeur"] if type_t == "fournisseur" else fx["acheteur"]
            if nom and (not nf.get("tiers") or "tiers" in doutes):
                proche, _ = nom_proche(nom, tiers_connus)
                if alias and cle_nom(nom) in alias:
                    proche = alias[cle_nom(nom)]
                e["tiers"] = proche or nom
                doutes.pop("tiers", None)
                if not proche:
                    doutes["tiers"] = "Nouveau tiers (pas encore dans la liste)"
            for k_fx, k in (("numero", "numero"), ("date", "date_facture"), ("echeance", "echeance")):
                if fx[k_fx]:
                    e[k] = fx[k_fx]
                    doutes.pop(k, None)
            if fx["ttc"] is not None:
                e["ht"], e["tva"], e["ttc"] = fx["ht"], fx["tva"], fx["ttc"]
                e["taux"] = fx["taux"]
                for k in ("ht", "tva", "ttc", "taux"):
                    doutes.pop(k, None)
                if fx["plusieurs_taux"]:
                    doutes["taux"] = "Facture à plusieurs taux de TVA (montants totaux repris du fichier Factur-X)"
            e["autoliq"] = "oui" if fx["autoliq"] else e.get("autoliq", "non")
            if fx["type_code"] == "381" and not e.get("avoir"):
                e["avoir"] = True
                e["sens"] = "crédit" if type_t == "fournisseur" else "débit"
                e["objet"] = ("AVOIR - " + (e.get("objet") or "")).rstrip(" -")
            if not e.get("nature") and e["tiers"]:
                for t, m in memoire.items():
                    if cle_nom(t) == cle_nom(e["tiers"]) and m.get("nature"):
                        e["nature"] = m["nature"]
                        doutes.pop("nature", None)
                        break
            if e.get("objet") == fx["numero"] or (nf.get("objet") and nf["objet"] == fx["numero"]):
                e["objet"] = ""
            e["facturx"] = True
        except Exception:  # (lecture Factur-X incomplète : on garde la lecture du texte)
            e.clear()
            e.update(avant_e)
            doutes.clear()
            doutes.update(avant_d)
    e["doutes"] = doutes
    e["mois"] = e["date_facture"][:7] if e["date_facture"] else None
    return e
