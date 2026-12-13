# -*- coding: utf-8 -*-
"""
Calculs des montants (HT, TVA, TTC, acompte, solde).

Règles :
  - tous les calculs se font en Decimal (jamais en nombres à virgule flottante, qui
    donnent des erreurs du genre 162,825 -> 162,82 au lieu de 162,83) ;
  - arrondi au centime « commercial » : 0,005 et plus -> centime supérieur ;
  - total HT d'une ligne = arrondi(quantité x prix unitaire HT) ;
  - la TVA est calculée PAR TAUX sur la somme des lignes de ce taux (comme sur vos
    devis Batifree : base 452,29 x 20 % = 90,46), pas ligne par ligne ;
  - TTC = HT + TVA ; acompte = arrondi(TTC x %) ; solde = TTC - acompte.
"""

from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def dec(x):
    """Convertit n'importe quelle valeur (texte avec virgule, nombre, None) en Decimal."""
    if x is None or x == "":
        return Decimal("0")
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        # repr() d'un float donne le plus court texte qui le représente (149.84 -> "149.84")
        return Decimal(repr(x))
    s = str(x).strip().replace(" ", "").replace(" ", "").replace(",", ".")
    try:
        return Decimal(s)
    except Exception:
        return Decimal("0")


def arrondi(x):
    return dec(x).quantize(CENT, rounding=ROUND_HALF_UP)


def taux_tva(ligne, autoliquidation=False):
    if autoliquidation:
        return Decimal("0")
    return dec(ligne.get("tva"))


TYPES_CHIFFRES = ("ligne", "tache")


def avancement(ligne):
    """Facture de situation : pourcentage d'avancement cumulé de la ligne (None = ligne entière)."""
    v = ligne.get("avancement")
    return None if v is None or v == "" else dec(v)


def qte_effective(ligne):
    """Quantité facturée : la quantité, ou sur une situation la part réalisée (quantité x avancement)."""
    a = avancement(ligne)
    q = dec(ligne.get("quantite"))
    # (au dix-millième : une quantité faite saisie, enregistrée en %, retombe juste)
    return q if a is None else (q * a / Decimal("100")).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)


def total_ligne(ligne):
    if ligne.get("type", "ligne") not in TYPES_CHIFFRES:
        return Decimal("0")
    return arrondi(qte_effective(ligne) * dec(ligne.get("prix_unitaire")))


# ---------------------------------------------------------------------------
# Structure en lots : niveaux, numéros, options héritées
# ---------------------------------------------------------------------------
NIVEAU_MAX = 5  # lignes : jusqu'au contenu d'un lot de 5e niveau
NIVEAU_MAX_LOT = 4  # 5 niveaux de lot : lot, sous-lot, sous-sous-lot, 4e, 5e


def normaliser_niveaux(lignes):
    """Un élément ne peut être qu'un niveau sous le dernier lot qui le précède (max 5 niveaux)."""
    pile = []  # niveaux des lots ouverts
    for l in lignes:
        n = max(0, min(int(l.get("niveau") or 0), NIVEAU_MAX_LOT if l.get("type") == "lot" else NIVEAU_MAX))
        while pile and pile[-1] >= n:
            pile.pop()
        maxi = (pile[-1] + 1) if pile else 0
        n = min(n, maxi)
        l["niveau"] = n
        if l.get("type") == "lot":
            pile.append(n)
    return lignes


def ancetres(lignes):
    """Pour chaque ligne : liste des index des lots qui la contiennent (du plus haut au plus bas)."""
    res, pile = [], []
    for i, l in enumerate(lignes):
        n = int(l.get("niveau") or 0)
        while pile and lignes[pile[-1]].get("niveau", 0) >= n:
            pile.pop()
        res.append(list(pile))
        if l.get("type") == "lot":
            pile.append(i)
    return res


def qte_lot(l):
    """Quantité d'un lot (comme dans Batifree : « 3 appartements identiques ») ; vide = 1,
    0 = lot non compté (ex. propositions remplacées par un avenant)."""
    v = l.get("quantite")
    if v is None or v == "":
        return Decimal("1")
    q = dec(v)
    return q if q >= 0 else Decimal("1")


def facteurs_lots(lignes):
    """Pour chaque ligne : produit des quantités des lots qui la contiennent."""
    anc = ancetres(lignes)
    out = []
    for i in range(len(lignes)):
        f = Decimal("1")
        for a in anc[i]:
            f *= qte_lot(lignes[a])
        out.append(f)
    return out


def montant_ligne(l, facteur):
    """Montant d'une ligne dans le devis : son total x les quantités de ses lots."""
    t = total_ligne(l)
    return t if facteur == 1 else arrondi(t * facteur)


def options_effectives(lignes):
    """True si la ligne est en option, elle-même ou par un lot parent."""
    anc = ancetres(lignes)
    return [bool(l.get("option")) or any(lignes[a].get("option") for a in anc[i]) for i, l in enumerate(lignes)]


def numeros(lignes):
    """1, 2, 2.1, 2.2, 2.2.1… pour les lots et les lignes chiffrées ; rien pour les textes."""
    compteurs = [0] * (NIVEAU_MAX + 1)
    out = []
    for l in lignes:
        if l.get("type") == "texte":
            out.append("")
            continue
        n = int(l.get("niveau") or 0)
        compteurs[n] += 1
        for k in range(n + 1, NIVEAU_MAX + 1):
            compteurs[k] = 0
        out.append(".".join(str(c) for c in compteurs[: n + 1]))
    return out


def totaux_lots(lignes, unitaires=False, ttc=False, autoliquidation=False):
    """Sous-total HT de chaque lot (index -> montant), quantité du lot comprise (unitaires=True :
    pour une unité du lot). Les options à l'intérieur d'un lot ne comptent pas ; pour un lot
    lui-même en option, c'est la valeur de l'option."""
    anc = ancetres(lignes)
    res = {i: Decimal("0") for i, l in enumerate(lignes) if l.get("type") == "lot"}
    for i, l in enumerate(lignes):
        if l.get("type") not in TYPES_CHIFFRES or l.get("option"):
            continue
        chaine = anc[i]
        for k, a in enumerate(chaine):
            # un lot en option plus bas dans la chaîne (entre a et la ligne) exclut la ligne du total de a
            if any(lignes[b].get("option") for b in chaine[k + 1 :]):
                continue
            f = Decimal("1")
            for b in chaine[k + (1 if unitaires else 0) :]:
                f *= qte_lot(lignes[b])
            m = montant_ligne(l, f)
            if ttc and not autoliquidation:
                # TTC du lot (colonne « Total TTC » de l'impression) : chaque ligne avec sa TVA
                m = arrondi(m * (Decimal("1") + dec(l.get("tva")) / Decimal("100")))
            res[a] += m
    return {i: float(arrondi(v)) for i, v in res.items()}


# ---------------------------------------------------------------------------
# Tâches : prix à partir de la composition
# ---------------------------------------------------------------------------
def prix_composition(composition):
    """Pour UNE unité de tâche : déboursé, prix de vente et heures de main d'œuvre."""
    deb = vente = heures = mat = Decimal("0")
    for e in composition or []:
        q = dec(e.get("quantite"))
        deb += q * dec(e.get("prix_achat"))
        if e.get("type") == "fourniture":
            mat += q * dec(e.get("prix_achat"))  # matériel au prix d'achat (sans la main d'œuvre)
        vente += arrondi(q * dec(e.get("prix_vente")))  # chaque ligne arrondie, comme Batifree
        if e.get("type") == "main_oeuvre":
            heures += q
    return {
        "debourse": float(arrondi(deb)),
        "vente": float(arrondi(vente)),
        "heures": float(heures),
        "materiel": float(arrondi(mat)),
    }


def preparer_lignes(lignes):
    """Avant enregistrement : niveaux cohérents, prix des tâches recalculés (sauf prix imposé)."""
    normaliser_niveaux(lignes)
    for l in lignes:
        if l.get("type") == "tache" and l.get("composition") and not l.get("prix_impose"):
            l["prix_unitaire"] = prix_composition(l["composition"])["vente"]
        if l.get("type") == "texte":
            l["quantite"], l["prix_unitaire"] = 0, 0
        elif l.get("type") == "lot":
            l["quantite"], l["prix_unitaire"] = float(qte_lot(l)), 0
    return lignes


# ---------------------------------------------------------------------------
# Totaux et échéancier
# ---------------------------------------------------------------------------
def calculer_echeances(total_ttc, echeancier):
    """[{pct, libelle}, …, {solde, libelle}] -> montants. Chaque acompte est arrondi ; le solde est
    ce qui reste, pour que la somme tombe juste."""
    out = []
    reste = dec(total_ttc)
    for e in echeancier or []:
        if e.get("solde"):
            continue
        pct = dec(e.get("pct"))
        m = arrondi(dec(total_ttc) * pct / Decimal("100"))
        reste -= m
        out.append({"libelle": e.get("libelle") or "", "pct": float(pct), "montant": float(m), "solde": False})
    soldes = [e for e in (echeancier or []) if e.get("solde")]
    if out or soldes:
        lib = soldes[0].get("libelle") if soldes else "à la réception"
        out.append({"libelle": lib or "", "pct": None, "montant": float(arrondi(reste)), "solde": True})
    return out


def montants_postes(postes, total_lignes_ht):
    """Postes (+/-) du pied de devis (remise, plus-value, frais, arrondi…) : un montant HT, ou un
    pourcentage du total HT des lignes ; négatif pour une remise."""
    out = []
    for p in postes or []:
        if isinstance(p.get("prorata"), dict):
            m = montant_prorata(p["prorata"], total_lignes_ht)
        elif isinstance(p.get("plafond"), dict):
            # acompte déduit en entier sur une situation, sans dépasser ce que la situation facture (sa part, à ce taux)
            pl = p["plafond"]
            dispo = max(Decimal("0"), (dec(total_lignes_ht) - dec(pl.get("deja"))) * dec(pl.get("part") or 1))
            m = -arrondi(min(dec(pl.get("montant")), dispo))
        elif p.get("mode") == "pct":
            m = arrondi(dec(total_lignes_ht) * dec(p.get("pct")) / Decimal("100"))
        else:
            m = arrondi(dec(p.get("montant")))
        if m == 0 and not (p.get("designation") or "").strip():
            continue
        x = {
            "designation": (p.get("designation") or "").strip(),
            "mode": "pct" if p.get("mode") == "pct" else "montant",
            "pct": float(dec(p.get("pct"))),
            "montant": float(m),
            "tva": float(dec(p.get("tva") if p.get("tva") not in (None, "") else 20)),
            "arrondi": bool(p.get("arrondi")),
        }
        for k in ("acompte_id", "situation_id", "prorata", "plafond", "deduction"):
            if p.get(k):
                x[k] = p[k]
        out.append(x)
    return out


def est_deduction(p):
    """Acompte ou situation précédente déduits : ce n'est ni une remise ni des frais."""
    return bool(
        p.get("acompte_id")
        or p.get("situation_id")
        or p.get("deduction")
        or str(p.get("designation") or "").lower().startswith(("acompte", "situation"))
    )


def montant_prorata(pr, total_lignes_ht):
    """Poste au prorata de l'avancement (facture de situation) : montant x (travaux cumulés - déjà comptés) / marché.
    Sert pour une remise du devis (déja = 0) et pour l'acompte déduit de chaque situation (déjà = situation précédente)."""
    marche = dec(pr.get("marche"))
    if marche == 0:
        return Decimal("0")
    fait = min(dec(total_lignes_ht), marche) if marche > 0 else dec(total_lignes_ht)
    deja = min(dec(pr.get("deja")), marche) if marche > 0 else dec(pr.get("deja"))
    return arrondi(dec(pr.get("montant")) * (fait - deja) / marche)


def calculer_totaux(lignes, acompte_pct=0, autoliquidation=False, echeancier=None, postes=None):
    """Renvoie un dict avec les totaux, en nombres à 2 décimales (float) pour l'affichage.
    Les lignes en option (elles-mêmes ou par leur lot) ne comptent pas.
    Les postes (+/-) s'ajoutent au total HT des lignes (total HT net), avec leur taux de TVA."""
    bases = {}
    total_ht = Decimal("0")
    total_options = Decimal("0")
    opts = options_effectives(lignes)
    fl = facteurs_lots(lignes)
    for i, l in enumerate(lignes):
        if l.get("type", "ligne") not in TYPES_CHIFFRES:
            continue
        t = montant_ligne(l, fl[i])
        if opts[i]:
            total_options += t
            continue
        total_ht += t
        taux = taux_tva(l, autoliquidation)
        bases[taux] = bases.get(taux, Decimal("0")) + t

    total_lignes = total_ht
    postes_calc = montants_postes(postes, total_lignes)
    for p in postes_calc:
        m = dec(p["montant"])
        total_ht += m
        taux = Decimal("0") if autoliquidation else dec(p["tva"])
        bases[taux] = bases.get(taux, Decimal("0")) + m

    detail_tva = []
    total_tva = Decimal("0")
    for taux in sorted(bases.keys(), reverse=True):
        if bases[taux] == 0 and len(bases) > 1:
            continue  # taux présent seulement sur des lignes à 0 €
        montant = arrondi(bases[taux] * taux / Decimal("100"))
        total_tva += montant
        detail_tva.append({"taux": float(taux), "base": float(arrondi(bases[taux])), "montant": float(montant)})

    total_ttc = arrondi(total_ht + total_tva)
    if echeancier is None:  # ancien fonctionnement : un seul pourcentage
        pct = dec(acompte_pct)
        echeancier = (
            [{"pct": float(pct), "libelle": "avant le début des travaux"}, {"solde": True, "libelle": "à la réception"}]
            if pct > 0
            else []
        )
    echeances = calculer_echeances(total_ttc, echeancier)
    acomptes = [e for e in echeances if not e["solde"]]
    premier = acomptes[0] if acomptes else None
    return {
        "total_ht": float(arrondi(total_ht)),
        "total_lignes_ht": float(arrondi(total_lignes)),
        "postes": postes_calc,
        "total_postes_ht": float(arrondi(total_ht - total_lignes)),
        "total_tva": float(arrondi(total_tva)),
        "total_ttc": float(total_ttc),
        "total_options_ht": float(arrondi(total_options)),
        "detail_tva": detail_tva,
        "echeances": echeances,
        "acompte_pct": premier["pct"] if premier else 0.0,
        "acompte": premier["montant"] if premier else 0.0,
        "solde": echeances[-1]["montant"] if echeances else float(total_ttc),
        "totaux_lots": totaux_lots(lignes),
        "totaux_lots_unitaires": totaux_lots(lignes, unitaires=True),
        "totaux_lots_ttc": totaux_lots(lignes, ttc=True, autoliquidation=autoliquidation),
        "quantites_lots": {i: float(qte_lot(l)) for i, l in enumerate(lignes) if l.get("type") == "lot"},
        "numeros": numeros(lignes),
        "options": opts,
    }


# ---------------------------------------------------------------------------
# Analyse et achats
# ---------------------------------------------------------------------------
def analyser(lignes, temps_passe=None, postes=None, temps_devis=None, temps_trajets=None):
    """Ventilation des déboursés et marge (lignes en option exclues).
    Fournitures au prix d'achat, main d'œuvre au taux horaire.
    Marge brute = prix de vente - fournitures - autres achats (ce qui reste pour payer le temps passé) ;
    taux horaire réel = marge brute / heures réellement passées."""
    opts = options_effectives(lignes)
    fl = facteurs_lots(lignes)
    four = mo = autre = heures = vente = sans_deb = Decimal("0")
    for i, l in enumerate(lignes):
        if l.get("type") not in TYPES_CHIFFRES or opts[i]:
            continue
        q = qte_effective(l) * fl[i]
        v = montant_ligne(l, fl[i])
        vente += v
        comp = l.get("composition") or []
        if l.get("type") == "tache" and comp:
            for e in comp:
                m = q * dec(e.get("quantite")) * dec(e.get("prix_achat"))
                if e.get("type") == "main_oeuvre":
                    mo += m
                    heures += q * dec(e.get("quantite"))
                elif e.get("type") == "fourniture":
                    four += m
                else:
                    autre += m
        elif l.get("prix_achat") not in (None, ""):
            four += q * dec(l.get("prix_achat"))
        else:
            sans_deb += v
    # remises / plus-values du pied de devis : comptées dans le prix de vente
    # (pas les acomptes ni les situations précédentes déduits : ce ne sont pas des remises)
    if postes:
        vente += sum((dec(p["montant"]) for p in montants_postes(postes, vente) if not est_deduction(p)), Decimal("0"))
    # lignes sans prix d'achat (lignes libres…) : comptées comme main d'œuvre (pas d'heures connues)
    mo_heures = mo
    mo += sans_deb
    deb = four + mo + autre
    benef = vente - deb
    return {
        "fourniture": float(arrondi(four)),
        "main_oeuvre": float(arrondi(mo)),
        "autre": float(arrondi(autre)),
        "debourse": float(arrondi(deb)),
        "heures": float(heures),
        "taux_moyen": float(arrondi(mo_heures / heures)) if heures else 0.0,
        "vente_ht": float(arrondi(vente)),
        "benefice": float(arrondi(benef)),
        "marge_sur_debourse": float(arrondi(benef / deb * 100)) if deb else 0.0,
        "marge_sur_vente": float(arrondi(benef / vente * 100)) if vente else 0.0,
        "vente_sans_debourse": float(arrondi(sans_deb)),
        "marge_brute": float(arrondi(vente - four - autre)),
        "taux_horaire_prevu": float(arrondi((vente - four - autre) / heures)) if heures else 0.0,
        "temps_passe": float(dec(temps_passe)) if temps_passe not in (None, "") else None,
        "temps_devis": float(dec(temps_devis)) if temps_devis not in (None, "") else None,
        "temps_trajets": float(dec(temps_trajets)) if temps_trajets not in (None, "") else None,
        # (taux horaire réel : sur le temps d'intervention, celui du relevé et de la réalisation du devis, et les trajets)
        "taux_horaire_reel": (
            float(arrondi((vente - four - autre) / (dec(temps_passe or 0) + dec(temps_devis or 0) + dec(temps_trajets or 0))))
            if temps_passe not in (None, "") and dec(temps_passe or 0) + dec(temps_devis or 0) + dec(temps_trajets or 0) > 0
            else None
        ),
    }


def liste_achats(lignes):
    """Matériel à commander pour tout le devis (options exclues), regroupé par référence,
    et heures de main d'œuvre par taux."""
    opts = options_effectives(lignes)
    fl = facteurs_lots(lignes)
    mat, mo, autres = {}, {}, {}

    def ajouter(dico, cle, base, q):
        if cle not in dico:
            dico[cle] = dict(base, quantite=Decimal("0"))
        elif base.get("article_id") and not dico[cle].get("article_id"):
            dico[cle]["article_id"] = base["article_id"]
        dico[cle]["quantite"] += q

    for i, l in enumerate(lignes):
        if l.get("type") not in TYPES_CHIFFRES or opts[i]:
            continue
        q = qte_effective(l) * fl[i]
        comp = l.get("composition") or []
        if l.get("type") == "tache" and comp:
            for e in comp:
                qe = q * dec(e.get("quantite"))
                if qe == 0:
                    continue
                if e.get("type") == "main_oeuvre":
                    code = e.get("code_mo") or e.get("ref") or "MO"
                    ajouter(mo, code, {"code": code, "taux": float(dec(e.get("prix_achat")))}, qe)
                else:
                    cle = (e.get("ref") or "").strip() or (e.get("designation") or "").strip()
                    base = {
                        "ref": e.get("ref") or "",
                        "designation": e.get("designation") or "",
                        "unite": e.get("unite") or "",
                        "prix_achat": float(dec(e.get("prix_achat"))),
                        "fournisseur": e.get("fournisseur") or "",
                        "article_id": e.get("article_id"),
                    }
                    ajouter(mat if e.get("type") == "fourniture" else autres, cle, base, qe)
        elif l.get("article_id") or l.get("prix_achat") not in (None, ""):
            if q == 0:
                continue
            cle = (l.get("ref") or "").strip() or (l.get("designation") or "").strip()
            ajouter(
                mat,
                cle,
                {
                    "ref": l.get("ref") or "",
                    "designation": l.get("designation") or "",
                    "unite": l.get("unite") or "",
                    "prix_achat": float(dec(l.get("prix_achat"))),
                    "fournisseur": l.get("fournisseur") or "",
                    "article_id": l.get("article_id"),
                },
                q,
            )

    def fin(dico, cle_tri):
        out = []
        for v in dico.values():
            v["quantite"] = float(v["quantite"])
            if "prix_achat" in v:
                v["total"] = float(arrondi(dec(v["prix_achat"]) * dec(v["quantite"])))
            out.append(v)
        return sorted(out, key=cle_tri)

    materiel = fin(mat, lambda v: (v["ref"] or v["designation"]).lower())
    return {
        "materiel": materiel,
        "autres": fin(autres, lambda v: (v["ref"] or v["designation"]).lower()),
        "main_oeuvre": [
            dict(v, total=float(arrondi(dec(v["taux"]) * dec(v["quantite"]))))
            for v in sorted(mo.values(), key=lambda v: v["code"])
            for v in [dict(v, quantite=float(v["quantite"]))]
        ],
        "total_materiel": float(arrondi(sum((dec(v["total"]) for v in materiel), Decimal("0")))),
    }


def prix_vente_coefs(prix_achat, fg, bn):
    """Prix de vente unitaire d'un élément de tâche Batifree : (achat x frais généraux) x bénéfice,
    arrondi au centime à chaque étape (même résultat que Batifree)."""
    return arrondi(arrondi(dec(prix_achat) * dec(fg)) * dec(bn))


def prix_ouvrage(elements, taux_horaire):
    """Prix de vente HT d'un ouvrage = somme de ses éléments :
       - article : prix de vente de l'article x quantité
       - main d'œuvre : taux horaire (selon son code) x nombre d'heures
       - libre : prix saisi x quantité
    taux_horaire : un nombre, ou un dict {code: taux}."""
    total = Decimal("0")
    for e in elements:
        q = dec(e.get("quantite"))
        if e.get("type") == "main_oeuvre":
            if isinstance(taux_horaire, dict):
                pu = dec(taux_horaire.get(e.get("code_mo") or "", taux_horaire.get("", 0)))
            else:
                pu = dec(taux_horaire)
        else:
            pu = dec(e.get("prix_unitaire"))
        total += arrondi(q * pu)
    return float(arrondi(total))


def format_euros(x):
    """1234.5 -> '1 234,50 €' (espace insécable fine comme séparateur de milliers)."""
    d = arrondi(x)
    signe = "-" if d < 0 else ""
    d = abs(d)
    entier, decimales = ("%.2f" % d).split(".")
    groupes = []
    while len(entier) > 3:
        groupes.insert(0, entier[-3:])
        entier = entier[:-3]
    groupes.insert(0, entier)
    return signe + " ".join(groupes) + "," + decimales + " €"
