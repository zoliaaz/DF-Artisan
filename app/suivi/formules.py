"""Formules de calcul modifiables (onglet ⚙ Paramètres → Formules).

Langage simple, proche d'Excel en français :
    SOMME(ht; sens="débit"; nature="Carburant")
    ca_ht - (marchandises_ht + frais_fixe_ht + cotisations)
    salaire_net * coef_salaire_brut

- SOMME(champ; filtres…) additionne une colonne des lignes du mois : ht, ttc, tva ou km.
  Filtres possibles : sens, nature, tiers, objet, type, mode, autoliq, tva
  (« * » = n'importe quel texte, « ! » devant = « différent de », « | » = « ou »).
  Ex. tiers="*comptable*", objet="banque*", nature="!Prévoyance santé", nature="Encre|Outillage".
- Les autres indicateurs s'utilisent par leur nom (ex. ca_ht), ainsi que les paramètres
  (coef_salaire_brut, montant_simulation_salaire, taux_cotisation_annee_suivante) et les valeurs
  saisies à la main dans le mois (salaire_saisi, remb_tva, paiement_tva, remb_apport).
- Opérations : + - * / et parenthèses ; nombres avec virgule (1,5) ; MAX(a; b), MIN(a; b), ABS(a).
"""

from __future__ import annotations

import ast
import json
import re
from fnmatch import fnmatchcase

from .extract import sans_accents

# (clé, libellé, formule par défaut, explication) — ordre d'affichage
INDICATEURS = [
    (
        "ca_ht",
        "Chiffre d'affaires HT",
        'SOMME(ht; sens="crédit") - SOMME(ht; sens="crédit"; nature="Cotisation sociale")',
        "Lignes au crédit (factures clients, avoirs fournisseurs), sans les remboursements de cotisations. "
        "Une ligne ni au débit ni au crédit (ex. facture pas encore à compter) n'est comptée nulle part.",
    ),
    (
        "ca_ttc",
        "Chiffre d'affaires TTC",
        'SOMME(ttc; sens="crédit") - SOMME(ttc; sens="crédit"; nature="Cotisation sociale")',
        "",
    ),
    (
        "encaissements_ttc",
        "Encaissements TTC (trésorerie)",
        'SOMME(ttc; sens="crédit")',
        "Ce qui entre sur le compte : utilisé pour la trésorerie.",
    ),
    (
        "cotisations",
        "Cotisation sociale",
        'SOMME(ht; sens="débit"; nature="Cotisation sociale") - SOMME(ht; sens="crédit"; nature="Cotisation sociale")',
        "Cotisations payées moins les remboursements de cotisations.",
    ),
    ("ordures", "Ordure ménagère", 'SOMME(ht; sens="débit"; nature="Ordure ménagère")', ""),
    (
        "frais_fixe_ht",
        "Frais fixes HT",
        'SOMME(ht; sens="débit"; nature="Frais fixe") + ordures',
        "Lignes « Frais fixe » + ordures ménagères.",
    ),
    (
        "frais_fixe_ttc",
        "Frais fixes TTC",
        'SOMME(ttc; sens="débit"; nature="Frais fixe") + SOMME(ttc; sens="débit"; nature="Ordure ménagère")',
        "",
    ),
    (
        "marchandises_ht",
        "Marchandises HT",
        'SOMME(ht; sens="débit") - frais_fixe_ht - SOMME(ht; sens="débit"; nature="Cotisation sociale")',
        "Toutes les dépenses, moins les frais fixes et les cotisations.",
    ),
    ("marchandises_ttc", "Marchandises TTC", 'SOMME(ttc; sens="débit") - frais_fixe_ttc', ""),
    ("salaire_net", "Salaire net", "salaire_saisi", "Valeur saisie dans le mois (ou reprise du virement « salaire » du relevé)."),
    ("salaire_brut", "Salaire brut", "salaire_net * coef_salaire_brut", ""),
    ("ca_moins_marchandises", "CA − marchandises", "ca_ht - marchandises_ht", ""),
    (
        "benefice_ht",
        "Bénéfice HT",
        "ca_ht - (marchandises_ht + frais_fixe_ht + cotisations)",
        "CA − marchandises − frais fixes − cotisations (salaire non retiré).",
    ),
    ("benefice_simule", "Bénéfice simulé (salaire net 2000)", "benefice_ht - montant_simulation_salaire", ""),
    (
        "tva_a_payer",
        "TVA à payer à l'État",
        'SOMME(tva; sens="crédit") - SOMME(tva; sens="débit")',
        "TVA des lignes au crédit − TVA des lignes au débit.",
    ),
    ("ca_autoliquidation", "CA en autoliquidation de TVA", 'SOMME(ht; sens="crédit"; autoliq="oui"; tva="0")', ""),
    ("carburant_ht", "Carburant HT", 'SOMME(ht; sens="débit"; nature="Carburant")', ""),
    ("km", "Total km", 'SOMME(km; nature="Carburant")', ""),
    ("encre", "Encre d'imprimante", 'SOMME(ht; sens="débit"; nature="Encre")', ""),
    ("fourniture_electrique", "Fourniture électrique", 'SOMME(ht; sens="débit"; nature="Fourniture électrique")', ""),
    ("outillage", "Outillage", 'SOMME(ht; sens="débit"; nature="Outillage")', ""),
    (
        "comptable",
        "Comptable",
        'SOMME(ht; sens="débit"; nature="Comptable")',
        "Lignes de nature « Comptable » (ou modifiez la formule, ex. tiers=\"*nom du cabinet*\").",
    ),
    ("banque", "Banque", 'SOMME(ht; sens="débit"; objet="banque*")', ""),
    ("prevoyance", "Prévoyance santé", 'SOMME(ht; sens="débit"; nature="Prévoyance santé")', ""),
    (
        "sorties_ttc",
        "Sorties TTC (trésorerie)",
        'SOMME(ttc; sens="débit") + salaire_net',
        "Ce qui sort du compte : utilisé pour la trésorerie.",
    ),
    ("marge_brute", "Marge brute (synthèse annuelle)", "ca_ht - fourniture_electrique", ""),
    ("charges_total", "Charges total (synthèse annuelle)", "marchandises_ht + cotisations + frais_fixe_ht + salaire_net", ""),
    (
        "cotis_annee_suivante",
        "Cotisation à payer l'année suivante (synthèse)",
        "salaire_net * taux_cotisation_annee_suivante",
        "",
    ),
]
DEFAUT = {k: f for k, _, f, _ in INDICATEURS}
LIBELLE = {k: l for k, l, _, _ in INDICATEURS}
EXPLICATION = {k: x for k, _, _, x in INDICATEURS}
PARAMETRES = ("coef_salaire_brut", "montant_simulation_salaire", "taux_cotisation_annee_suivante")
SAISIES = {"salaire_saisi": "salaire_net", "remb_tva": "remb_tva", "remb_apport": "remb_apport", "paiement_tva": "paiement_tva"}
CHAMPS = {"ht", "ttc", "tva", "km"}
FILTRES = {
    "sens": "sens",
    "nature": "nature",
    "tiers": "tiers",
    "objet": "objet",
    "type": "type_tiers",
    "mode": "mode_paiement",
    "autoliq": "autoliq",
    "tva": "tva",
}


class ErreurFormule(ValueError):
    pass


def formules(base) -> dict:
    """Formules en vigueur : celles modifiées par l'utilisateur, sinon celles par défaut."""
    try:
        perso = json.loads(base.param("formules_perso", "") or "{}")
    except ValueError:
        perso = {}
    return {k: (perso.get(k) or DEFAUT[k]) for k in DEFAUT}


def modifiees(base) -> set[str]:
    f = formules(base)
    return {k for k in DEFAUT if _norm(f[k]) != _norm(DEFAUT[k])}


def _norm(s: str) -> str:
    return re.sub(r"\s+", "", s or "")


_cache: dict[str, ast.AST] = {}


def compiler(texte: str) -> ast.AST:
    if texte in _cache:
        return _cache[texte]
    t = texte.strip().lstrip("=")
    # chaînes protégées, virgule décimale → point, « ; » → séparateur d'arguments
    morceaux = re.split(r'("[^"]*")', t)
    for i in range(0, len(morceaux), 2):
        morceaux[i] = morceaux[i].replace(",", ".").replace(";", ",")
    t = "".join(morceaux)
    try:
        arbre = ast.parse(t, mode="eval")
    except SyntaxError as ex:
        raise ErreurFormule(f"formule mal écrite ({ex.msg})") from None
    _verifier(arbre.body)
    _cache[texte] = arbre
    return arbre


def _verifier(n):
    if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
        _verifier(n.left), _verifier(n.right)
    elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
        _verifier(n.operand)
    elif isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool):
        pass
    elif isinstance(n, ast.Name):
        if n.id not in DEFAUT and n.id not in PARAMETRES and n.id not in SAISIES:
            raise ErreurFormule(f"nom inconnu : « {n.id} »")
    elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name):
        f = n.func.id.upper()
        if f == "SOMME":
            if len(n.args) != 1 or not isinstance(n.args[0], ast.Name) or n.args[0].id not in CHAMPS:
                raise ErreurFormule("SOMME( ) commence par la colonne à additionner : ht, ttc, tva ou km")
            for kw in n.keywords:
                if kw.arg not in FILTRES:
                    raise ErreurFormule(f"filtre inconnu dans SOMME : « {kw.arg} » " f"(possibles : {', '.join(FILTRES)})")
                if not (isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str)):
                    raise ErreurFormule(f"le filtre {kw.arg} doit être un texte entre guillemets")
        elif f in ("MAX", "MIN", "ABS"):
            if n.keywords or not n.args:
                raise ErreurFormule(f"{f}( ) mal écrit")
            for a in n.args:
                _verifier(a)
        else:
            raise ErreurFormule(f"fonction inconnue : {n.func.id} (possibles : SOMME, MAX, MIN, ABS)")
    else:
        raise ErreurFormule("élément non autorisé dans la formule")


def _txt(v) -> str:
    return sans_accents(str(v if v is not None else "")).lower().strip()


def _filtre_ok(valeur, motif: str) -> bool:
    neg = motif.startswith("!")
    motif = motif[1:] if neg else motif
    if motif.strip() == "0" and not isinstance(valeur, str):  # tva="0"
        ok = abs(float(valeur or 0)) < 0.005
    else:
        v = _txt(valeur)
        ok = any(fnmatchcase(v, _txt(m)) for m in motif.split("|"))
    return ok != neg


_motifs: dict = {}


def _motif(m: str):
    """« !a|b* » → (négation, test « = 0 », [(motif, joker?)…]) — mis en cache."""
    if m not in _motifs:
        neg = m.startswith("!")
        corps = m[1:] if neg else m
        zero = corps.strip() == "0"
        _motifs[m] = (neg, zero, [(_txt(x), any(c in x for c in "*?[")) for x in corps.split("|")])
    return _motifs[m]


def _num(v) -> float:
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


class Calcul:
    """Évalue les indicateurs d'un mois."""

    def __init__(self, ecritures: list[dict], mensuel: dict, base, formules_: dict | None = None):
        self.ecr = ecritures
        self.men = mensuel or {}
        self.base = base
        self.f = formules_ or formules(base)
        self.val: dict[str, float] = {}
        self.en_cours: set[str] = set()
        self._lignes: dict = {}
        self._norm = None

    def indicateur(self, k: str) -> float:
        if k in self.val:
            return self.val[k]
        if k in self.en_cours:
            raise ErreurFormule(f"formule circulaire autour de « {k} »")
        self.en_cours.add(k)
        try:
            v = self._eval(compiler(self.f[k]).body)
        except ErreurFormule as ex:
            raise ErreurFormule(f"{LIBELLE.get(k, k)} : {ex}") from None
        finally:
            self.en_cours.discard(k)
        self.val[k] = v
        return v

    def lignes_somme(self, n: ast.Call) -> list[dict]:
        cle = tuple((kw.arg, kw.value.value) for kw in n.keywords)
        if cle in self._lignes:
            return self._lignes[cle]
        if self._norm is None:  # textes des lignes mis en minuscules sans accents une seule fois
            self._norm = [{c: _txt(e.get(c)) for c in FILTRES.values() if c != "tva"} for e in self.ecr]
        res = []
        tests = [(FILTRES[a], _motif(m)) for a, m in cle]
        for e, ne in zip(self.ecr, self._norm):
            ok = True
            for col, (neg, zero, motifs) in tests:
                if zero:
                    r = abs(_num(e.get(col))) < 0.005
                else:
                    v = ne[col]
                    r = any((v == m) if not joker else fnmatchcase(v, m) for m, joker in motifs)
                if r == neg:
                    ok = False
                    break
            if ok:
                res.append(e)
        self._lignes[cle] = res
        return res

    def _eval(self, n) -> float:
        if isinstance(n, ast.Constant):
            return float(n.value)
        if isinstance(n, ast.UnaryOp):
            v = self._eval(n.operand)
            return -v if isinstance(n.op, ast.USub) else v
        if isinstance(n, ast.BinOp):
            a, b = self._eval(n.left), self._eval(n.right)
            if isinstance(n.op, ast.Add):
                return a + b
            if isinstance(n.op, ast.Sub):
                return a - b
            if isinstance(n.op, ast.Mult):
                return a * b
            return a / b if b else 0.0
        if isinstance(n, ast.Name):
            if n.id in PARAMETRES:
                return self.base.param_float(n.id)
            if n.id in SAISIES:
                return _num(self.men.get(SAISIES[n.id]))
            return self.indicateur(n.id)
        if isinstance(n, ast.Call):
            f = n.func.id.upper()
            if f == "SOMME":
                champ = n.args[0].id
                return sum(_num(e.get(champ)) for e in self.lignes_somme(n))
            vals = [self._eval(a) for a in n.args]
            return max(vals) if f == "MAX" else min(vals) if f == "MIN" else abs(vals[0])
        raise ErreurFormule("élément non autorisé")

    def tout(self) -> dict:
        return {k: round(self.indicateur(k) + 0.0, 2) for k in DEFAUT}


def lignes_utilisees(k: str, ecritures: list[dict], mensuel: dict, base) -> list[dict]:
    """Lignes du mois qui entrent dans le calcul d'un indicateur (directement ou via un autre)."""
    f = formules(base)
    c = Calcul(ecritures, mensuel, base, f)
    vus, ids, res = set(), set(), []

    def parcourir(key):
        if key in vus or key not in f:
            return
        vus.add(key)
        for n in ast.walk(compiler(f[key]).body):
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id.upper() == "SOMME":
                for e in c.lignes_somme(n):
                    if e["id"] not in ids and _num(e.get(n.args[0].id)):
                        ids.add(e["id"])
                        res.append(e)
            elif isinstance(n, ast.Name) and n.id in f:
                parcourir(n.id)

    parcourir(k)
    return res


def verifier_tout(f: dict) -> str | None:
    """Erreur éventuelle (syntaxe, nom inconnu, formule circulaire) — None si tout va bien."""
    try:
        for k in DEFAUT:
            compiler(f[k])

        class _B:
            def param_float(self, _):
                return 1.0

        Calcul([], {}, _B(), f).tout()
    except ErreurFormule as ex:
        return str(ex)
    return None
