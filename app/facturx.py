# -*- coding: utf-8 -*-
"""
Factur-X (profil EN 16931) : la facture PDF contient aussi ses données, dans un fichier
« factur-x.xml » (syntaxe UN/CEFACT CII), pour être lue par les logiciels et les
plateformes agréées (réforme de la facturation électronique, 2026-2027).

  construire_xml(doc, client, entreprise, params_facture) -> octets du XML
  pdf_facturx(pdf, xml, infos)                            -> octets du PDF/A-3 avec le XML joint

Références : Factur-X 1.09.2 (FNFE-MPE / FeRD), norme EN 16931, règles de la réforme
française (XP Z12-012) pour le cadre de facturation, les notes et l'adresse électronique.
"""

import datetime
import hashlib
import io
import os
import re
import sys
from decimal import Decimal, ROUND_HALF_UP
from xml.sax.saxutils import escape

from calcul import dec, arrondi, facteurs_lots, montant_ligne, options_effectives, montants_postes, qte_effective, avancement

ICI = os.path.dirname(os.path.abspath(__file__))
PROFIL = "urn:cen.eu:en16931:2017"
NOM_XML = "factur-x.xml"

# unités (recommandation UN/CEFACT n° 20)
UNITES = {
    "u": "C62",
    "un": "C62",
    "unite": "C62",
    "unité": "C62",
    "pce": "C62",
    "pc": "C62",
    "p": "C62",
    "pièce": "C62",
    "piece": "C62",
    "ff": "LS",
    "forfait": "LS",
    "ens": "LS",
    "ensemble": "LS",
    "lot": "LS",
    "h": "HUR",
    "heure": "HUR",
    "heures": "HUR",
    "hr": "HUR",
    "j": "DAY",
    "jour": "DAY",
    "jours": "DAY",
    "m": "MTR",
    "ml": "MTR",
    "mètre": "MTR",
    "metre": "MTR",
    "m2": "MTK",
    "m²": "MTK",
    "m3": "MTQ",
    "m³": "MTQ",
    "kg": "KGM",
    "t": "TNE",
    "l": "LTR",
    "litre": "LTR",
    "km": "KMT",
    "cm": "CMT",
    "mm": "MMT",
}
RE_MARQUES = re.compile(
    r"\*\*|\[(?:centre|droite)\]|\[/?(?:u|i|grand|petit)\]|\[couleur=#[0-9a-fA-F]{3,6}\]|\[/couleur\]|\[taille=\d{2,3}\]|\[/taille\]"
)


def texte_simple(t):
    """Texte sans marques de mise en forme ni puces, lignes vides retirées."""
    lignes = []
    for l in RE_MARQUES.sub("", str(t or "")).replace("\r", "").split("\n"):
        l = re.sub(r"^\s*(?:-\s+|[•·]+\s*)", "- ", l).strip()
        if l:
            lignes.append(l)
    return lignes


def montant(x):
    return str(arrondi(x))


def quantite(x):
    d = dec(x).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP).normalize()
    s = format(d, "f")
    return s if "." in s else s + ".0"


def prix(x):
    d = dec(x).quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
    s = format(d.normalize(), "f")
    if "." not in s:
        s += ".00"
    elif len(s.split(".")[1]) < 2:
        s += "0"
    return s


def date102(iso):
    return str(iso or "")[:10].replace("-", "")


def chiffres(x):
    return re.sub(r"\D", "", str(x or ""))


def adresse(lignes_adr, cp, ville):
    """Bloc PostalTradeAddress (BG-5, BG-8, BG-15)."""
    lignes_adr = [l.strip() for l in lignes_adr if l and l.strip()][:3]
    x = ""
    if cp:
        x += "<ram:PostcodeCode>%s</ram:PostcodeCode>" % escape(cp)
    for nom, l in zip(("LineOne", "LineTwo", "LineThree"), lignes_adr):
        x += "<ram:%s>%s</ram:%s>" % (nom, escape(l), nom)
    if ville:
        x += "<ram:CityName>%s</ram:CityName>" % escape(ville)
    x += "<ram:CountryID>FR</ram:CountryID>"
    return "<ram:PostalTradeAddress>%s</ram:PostalTradeAddress>" % x


def adresse_chantier(texte):
    """Adresse du chantier (texte libre) -> nom, lignes d'adresse, code postal, ville."""
    lignes = [l.strip() for l in str(texte or "").replace("\r", "").split("\n") if l.strip()]
    if not lignes:
        return None
    nom = lignes[0] if len(lignes) > 1 else ""
    reste = ", ".join(lignes[1:] if len(lignes) > 1 else lignes)
    m = re.search(r"(?:,\s*)?(\d{5})\s+([^,]+)$", reste)
    cp, ville = (m.group(1), m.group(2).strip()) if m else ("", "")
    rue = reste[: m.start()].strip(" ,") if m else reste
    return {"nom": nom, "lignes": [rue] if rue else [], "cp": cp, "ville": ville}


def categorie_tva(taux, autoliquidation):
    """(code catégorie, taux, motif d'exonération, code motif)"""
    if autoliquidation:
        return "AE", Decimal("0"), "Autoliquidation", "VATEX-EU-AE"
    t = dec(taux)
    if t == 0:
        return "E", Decimal("0"), "Exonération de TVA", ""
    return "S", t, "", ""


def taxe(cat, taux, motif="", code="", base=None, montant_tva=None):
    x = ""
    if montant_tva is not None:
        x += "<ram:CalculatedAmount>%s</ram:CalculatedAmount>" % montant(montant_tva)
    x += "<ram:TypeCode>VAT</ram:TypeCode>"
    if motif and base is not None:
        x += "<ram:ExemptionReason>%s</ram:ExemptionReason>" % escape(motif)
    if base is not None:
        x += "<ram:BasisAmount>%s</ram:BasisAmount>" % montant(base)
    x += "<ram:CategoryCode>%s</ram:CategoryCode>" % cat
    if code and base is not None:
        x += "<ram:ExemptionReasonCode>%s</ram:ExemptionReasonCode>" % code
    x += "<ram:RateApplicablePercent>%s</ram:RateApplicablePercent>" % quantite(taux)
    return x


def construire_xml(doc, client, entreprise, params_facture=None, devis_origine=None):
    """XML Factur-X EN 16931 d'une facture, d'une facture d'acompte ou d'un avoir émis."""
    pf = params_facture or {}
    E = entreprise or {}
    cl = client or {}
    autoliq = bool(doc.get("autoliquidation"))
    type_code = "381" if doc["type"] == "avoir" else "386" if doc.get("genre") == "acompte" else "380"
    lignes = doc["lignes"]
    opts = options_effectives(lignes)
    fl = facteurs_lots(lignes)

    # ---- lignes (BG-25) ----
    xl = []
    bases = {}
    total_lignes = Decimal("0")
    n = 0
    for i, l in enumerate(lignes):
        if l.get("type") not in ("ligne", "tache") or opts[i]:
            continue
        n += 1
        m = montant_ligne(l, fl[i])
        q = qte_effective(l) * fl[i]  # (situation : la part réalisée, quantité x avancement)
        pu = dec(l.get("prix_unitaire"))
        if pu < 0:  # le prix net ne peut pas être négatif : c'est la quantité qui l'est
            pu, q = -pu, -q
        cat, taux, motif, code = categorie_tva(l.get("tva"), autoliq)
        total_lignes += m
        cle = (cat, taux)
        bases[cle] = bases.get(cle, Decimal("0")) + m
        txt = texte_simple(l.get("designation")) or ["Article"]
        nom = txt[0][:250]
        desc = "\n".join(txt[1:])
        if avancement(l) is not None:
            desc = (desc + "\n" if desc else "") + "Avancement cumulé : %s %% de %s %s" % (
                ("%g" % float(avancement(l))).replace(".", ","),
                ("%g" % float(dec(l.get("quantite")) * fl[i])).replace(".", ","),
                l.get("unite") or "",
            )
        unite = UNITES.get(str(l.get("unite") or "").strip().lower(), "C62")
        xl.append(
            "<ram:IncludedSupplyChainTradeLineItem>"
            "<ram:AssociatedDocumentLineDocument><ram:LineID>%d</ram:LineID></ram:AssociatedDocumentLineDocument>"
            "<ram:SpecifiedTradeProduct>%s<ram:Name>%s</ram:Name>%s</ram:SpecifiedTradeProduct>"
            "<ram:SpecifiedLineTradeAgreement><ram:NetPriceProductTradePrice><ram:ChargeAmount>%s</ram:ChargeAmount>"
            "</ram:NetPriceProductTradePrice></ram:SpecifiedLineTradeAgreement>"
            "<ram:SpecifiedLineTradeDelivery><ram:BilledQuantity unitCode=\"%s\">%s</ram:BilledQuantity></ram:SpecifiedLineTradeDelivery>"
            "<ram:SpecifiedLineTradeSettlement><ram:ApplicableTradeTax>%s</ram:ApplicableTradeTax>"
            "<ram:SpecifiedTradeSettlementLineMonetarySummation><ram:LineTotalAmount>%s</ram:LineTotalAmount>"
            "</ram:SpecifiedTradeSettlementLineMonetarySummation></ram:SpecifiedLineTradeSettlement>"
            "</ram:IncludedSupplyChainTradeLineItem>"
            % (
                n,
                ("<ram:SellerAssignedID>%s</ram:SellerAssignedID>" % escape(str(l.get("ref"))[:100])) if l.get("ref") else "",
                escape(nom),
                ("<ram:Description>%s</ram:Description>" % escape(desc)) if desc else "",
                prix(pu),
                unite,
                quantite(q),
                taxe(cat, taux),
                montant(m),
            )
        )

    # ---- remises et frais du pied (BG-20, BG-21) : postes, acomptes déduits ----
    xac = []
    remises = frais = Decimal("0")
    for p in montants_postes(doc.get("postes") or [], total_lignes):
        m = dec(p["montant"])
        if m == 0:
            continue
        cat, taux, motif, code = categorie_tva(p.get("tva"), autoliq)
        bases[(cat, taux)] = bases.get((cat, taux), Decimal("0")) + m
        frais_ = m > 0
        if frais_:
            frais += m
        else:
            remises += -m
        raison = texte_simple(p.get("designation")) or (["Frais"] if frais_ else ["Remise"])
        xac.append(
            "<ram:SpecifiedTradeAllowanceCharge><ram:ChargeIndicator><udt:Indicator>%s</udt:Indicator></ram:ChargeIndicator>"
            "<ram:ActualAmount>%s</ram:ActualAmount><ram:Reason>%s</ram:Reason>"
            "<ram:CategoryTradeTax>%s</ram:CategoryTradeTax></ram:SpecifiedTradeAllowanceCharge>"
            % ("true" if frais_ else "false", montant(abs(m)), escape(" ".join(raison)[:250]), taxe(cat, taux))
        )

    # ---- TVA (BG-23) ----
    xtva = []
    total_tva = Decimal("0")
    total_ht = total_lignes + frais - remises
    for cat, taux in sorted(bases, key=lambda k: (-k[1], k[0])):
        base = bases[(cat, taux)]
        mt = arrondi(base * taux / Decimal("100"))
        total_tva += mt
        _, _, motif, code = categorie_tva(taux, cat == "AE")
        xtva.append("<ram:ApplicableTradeTax>%s</ram:ApplicableTradeTax>" % taxe(cat, taux, motif, code, base, mt))
    if not xtva:
        cat, taux, motif, code = categorie_tva(20, autoliq)
        xtva.append(
            "<ram:ApplicableTradeTax>%s</ram:ApplicableTradeTax>" % taxe(cat, taux, motif, code, Decimal("0"), Decimal("0"))
        )
    ttc = arrondi(total_ht + total_tva)
    # contrôle : mêmes montants que la facture imprimée
    t = doc.get("totaux") or {}
    if t and (arrondi(t.get("total_ht")) != arrondi(total_ht) or arrondi(t.get("total_ttc")) != ttc):
        raise ValueError("Factur-X : totaux différents de la facture (%s / %s)" % (total_ht, ttc))

    # déjà payé à la date de la facture (BT-113)
    paye = sum(
        (dec(r["montant"]) for r in doc.get("reglements") or [] if str(r.get("date_reglement") or "") <= str(doc["date_doc"])),
        Decimal("0"),
    )
    if doc["type"] == "avoir" or paye < 0:
        paye = Decimal("0")
    paye = min(paye, ttc) if ttc > 0 else Decimal("0")
    du = ttc - paye

    # ---- cadre de facturation (BT-23, réforme française) : B/S/M + 1 dépôt, 2 déjà payée, 4 définitive après acompte ----
    nature = {"biens": "B", "services": "S"}.get(doc.get("nature_operation") or "", "M")
    apres_acompte = any(p.get("acompte_id") for p in doc.get("postes") or []) and doc.get("genre") != "situation"
    cadre = nature + ("4" if apres_acompte else "2" if (paye >= ttc and ttc > 0) else "1")

    # ---- notes (BG-1) : mentions obligatoires de paiement ----
    notes = [
        ("AAB", "Aucun escompte pour paiement anticipé."),
        ("PMT", "Indemnité forfaitaire pour frais de recouvrement en cas de retard de paiement : 40 €."),
        ("PMD", " ".join(texte_simple(E.get("mention_penalites"))) or "Pénalités de retard : taux légal en vigueur."),
    ]
    if pf.get("tva_debits"):
        notes.append(
            (
                "TXD",
                " ".join(texte_simple(pf.get("mention_tva_debits"))) or "Option pour le paiement de la taxe d'après les débits.",
            )
        )
    if autoliq:
        notes.append(("TXD", "Autoliquidation : TVA due par le preneur (article 283-2 nonies du CGI)."))
    if cl.get("type") != "professionnel":
        notes.append(("BAR", "B2C"))  # client particulier : facture B2C (e-reporting, pas d'acheminement)
    nature_txt = {"biens": "livraison de biens", "services": "prestation de services", "mixte": "opération mixte"}.get(
        doc.get("nature_operation") or ""
    )
    if nature_txt:
        notes.append(("AAI", "Type d'opération : " + nature_txt))
    if E.get("forme"):
        notes.append(("ABL", " ".join(x for x in (E.get("forme"), E.get("rm") and "RM " + E["rm"]) if x)))
    xnotes = "".join(
        "<ram:IncludedNote><ram:Content>%s</ram:Content><ram:SubjectCode>%s</ram:SubjectCode></ram:IncludedNote>" % (escape(c), s)
        for s, c in notes
    )

    # ---- vendeur (BG-4) ----
    siren_v = chiffres(E.get("siren")) or chiffres(E.get("siret"))[:9]
    vendeur = "<ram:Name>%s</ram:Name>" % escape(E.get("nom_commercial") or E.get("dirigeant") or "Entreprise")
    if siren_v:
        vendeur += (
            "<ram:SpecifiedLegalOrganization><ram:ID schemeID=\"0002\">%s</ram:ID></ram:SpecifiedLegalOrganization>" % siren_v
        )
    vendeur += adresse(str(E.get("adresse") or "").split("\n"), E.get("cp") or "", E.get("ville") or "")
    adr_v = re.sub(r"^0225:", "", re.sub(r"\s", "", str(E.get("adresse_fe") or "")))
    if adr_v or siren_v:  # adresse électronique (BT-34) : celle indiquée, sinon le SIREN, comme le prévoit la réforme
        vendeur += (
            "<ram:URIUniversalCommunication><ram:URIID schemeID=\"0225\">%s</ram:URIID></ram:URIUniversalCommunication>"
            % escape(adr_v or siren_v)
        )
    if E.get("tva_intra"):
        vendeur += "<ram:SpecifiedTaxRegistration><ram:ID schemeID=\"VA\">%s</ram:ID></ram:SpecifiedTaxRegistration>" % escape(
            re.sub(r"\s", "", E["tva_intra"])
        )

    # ---- acheteur (BG-7) ----
    pro = cl.get("type") == "professionnel"
    nom_cl = doc.get("client_nom") or cl.get("societe") or " ".join(x for x in (cl.get("nom"), cl.get("prenom")) if x) or "Client"
    siren_c = chiffres(cl.get("siren"))[:9] if pro else ""
    acheteur = "<ram:Name>%s</ram:Name>" % escape(nom_cl)
    if siren_c and len(siren_c) == 9:
        acheteur += (
            "<ram:SpecifiedLegalOrganization><ram:ID schemeID=\"0002\">%s</ram:ID></ram:SpecifiedLegalOrganization>" % siren_c
        )
    acheteur += adresse(str(cl.get("adresse") or "").split("\n"), cl.get("cp") or "", cl.get("ville") or "")
    # adresse électronique de l'acheteur (BT-49, obligatoire dans la réforme) : son SIREN (entreprise), sinon son e-mail
    email_cl = str(cl.get("email") or "").strip().split()[0] if str(cl.get("email") or "").strip() else ""
    adr_fe = re.sub(r"^0225:", "", re.sub(r"\s", "", str(cl.get("adresse_fe") or ""))) if pro else ""
    if adr_fe:  # adresse donnée par le client (ex. SIREN_SUFFIXE, ou 315143296_XXX en bac à sable SUPER PDP)
        acheteur += (
            "<ram:URIUniversalCommunication><ram:URIID schemeID=\"0225\">%s</ram:URIID></ram:URIUniversalCommunication>"
            % escape(adr_fe)
        )
    elif siren_c and len(siren_c) == 9:
        acheteur += (
            "<ram:URIUniversalCommunication><ram:URIID schemeID=\"0225\">%s</ram:URIID></ram:URIUniversalCommunication>" % siren_c
        )
    elif "@" in email_cl:
        acheteur += (
            "<ram:URIUniversalCommunication><ram:URIID schemeID=\"EM\">%s</ram:URIID></ram:URIUniversalCommunication>"
            % escape(email_cl)
        )
    if pro and cl.get("tva_intra"):
        acheteur += "<ram:SpecifiedTaxRegistration><ram:ID schemeID=\"VA\">%s</ram:ID></ram:SpecifiedTaxRegistration>" % escape(
            re.sub(r"\s", "", cl["tva_intra"])
        )

    accord = ""
    if doc.get("ref_libre"):
        accord += "<ram:BuyerReference>%s</ram:BuyerReference>" % escape(str(doc["ref_libre"])[:100])
    accord += "<ram:SellerTradeParty>%s</ram:SellerTradeParty><ram:BuyerTradeParty>%s</ram:BuyerTradeParty>" % (vendeur, acheteur)
    if devis_origine and devis_origine.get("numero"):
        # le devis accepté fait office de contrat (BT-12)
        accord += (
            "<ram:ContractReferencedDocument><ram:IssuerAssignedID>%s</ram:IssuerAssignedID></ram:ContractReferencedDocument>"
            % escape(devis_origine["numero"])
        )

    # ---- livraison (BG-13) : adresse du chantier, date de fin des travaux ----
    livraison = ""
    ch = adresse_chantier(doc.get("chantier_adresse"))
    if ch and (ch["cp"] or ch["lignes"]):
        livraison += "<ram:ShipToTradeParty>%s%s</ram:ShipToTradeParty>" % (
            ("<ram:Name>%s</ram:Name>" % escape(ch["nom"])) if ch["nom"] else "",
            adresse(ch["lignes"], ch["cp"], ch["ville"]),
        )
    elif cl.get("cp") or cl.get("adresse"):
        # pas d'adresse de chantier : les travaux sont chez le client
        livraison += "<ram:ShipToTradeParty><ram:Name>%s</ram:Name>%s</ram:ShipToTradeParty>" % (
            escape(nom_cl),
            adresse(str(cl.get("adresse") or "").split("\n"), cl.get("cp") or "", cl.get("ville") or ""),
        )
    if not livraison and not (doc.get("date_travaux") and doc.get("genre") != "acompte"):
        # le bloc livraison ne doit jamais être vide (règle PEPPOL-EN16931-R008) : au moins le pays (BT-80)
        livraison = "<ram:ShipToTradeParty><ram:PostalTradeAddress><ram:CountryID>FR</ram:CountryID></ram:PostalTradeAddress></ram:ShipToTradeParty>"
    if doc.get("date_travaux") and doc.get("genre") != "acompte":
        livraison += (
            "<ram:ActualDeliverySupplyChainEvent><ram:OccurrenceDateTime><udt:DateTimeString format=\"102\">%s"
            "</udt:DateTimeString></ram:OccurrenceDateTime></ram:ActualDeliverySupplyChainEvent>" % date102(doc["date_travaux"])
        )

    # ---- règlement (BG-16, BG-22) ----
    reglement = "<ram:InvoiceCurrencyCode>EUR</ram:InvoiceCurrencyCode>"
    iban = re.sub(r"\s", "", E.get("iban") or "")
    if iban and doc["type"] != "avoir":
        reglement += (
            "<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>"
            "<ram:PayeePartyCreditorFinancialAccount><ram:IBANID>%s</ram:IBANID></ram:PayeePartyCreditorFinancialAccount>%s"
            "</ram:SpecifiedTradeSettlementPaymentMeans>"
            % (
                escape(iban),
                (
                    (
                        "<ram:PayeeSpecifiedCreditorFinancialInstitution><ram:BICID>%s</ram:BICID>"
                        "</ram:PayeeSpecifiedCreditorFinancialInstitution>" % escape(re.sub(r"\s", "", E["bic"]))
                    )
                    if E.get("bic")
                    else ""
                ),
            )
        )
    reglement += "".join(xtva) + "".join(xac)
    if doc["type"] == "avoir":
        conditions = "Avoir à déduire de la facture %s." % ((doc.get("facture_origine") or {}).get("numero") or "")
        echeance = ""
    else:
        echeance = doc.get("date_echeance") or ""
        conditions = (
            ("Règlement au plus tard le %s par chèque ou virement." % "/".join(reversed(echeance.split("-"))))
            if echeance
            else "Règlement à réception."
        )
    reglement += "<ram:SpecifiedTradePaymentTerms><ram:Description>%s</ram:Description>%s</ram:SpecifiedTradePaymentTerms>" % (
        escape(conditions),
        (
            (
                "<ram:DueDateDateTime><udt:DateTimeString format=\"102\">%s</udt:DateTimeString></ram:DueDateDateTime>"
                % date102(echeance)
            )
            if echeance
            else ""
        ),
    )
    reglement += (
        "<ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
        "<ram:LineTotalAmount>%s</ram:LineTotalAmount>%s%s"
        "<ram:TaxBasisTotalAmount>%s</ram:TaxBasisTotalAmount>"
        "<ram:TaxTotalAmount currencyID=\"EUR\">%s</ram:TaxTotalAmount>"
        "<ram:GrandTotalAmount>%s</ram:GrandTotalAmount>%s"
        "<ram:DuePayableAmount>%s</ram:DuePayableAmount>"
        "</ram:SpecifiedTradeSettlementHeaderMonetarySummation>"
        % (
            montant(total_lignes),
            ("<ram:ChargeTotalAmount>%s</ram:ChargeTotalAmount>" % montant(frais)) if xac else "",
            ("<ram:AllowanceTotalAmount>%s</ram:AllowanceTotalAmount>" % montant(remises)) if xac else "",
            montant(total_ht),
            montant(total_tva),
            montant(ttc),
            ("<ram:TotalPrepaidAmount>%s</ram:TotalPrepaidAmount>" % montant(paye)) if paye else "",
            montant(du),
        )
    )
    # facture antérieure (BG-3) : la facture corrigée par l'avoir, ou la facture d'acompte déduite
    ant = None
    if doc["type"] == "avoir" and doc.get("facture_origine"):
        ant = doc["facture_origine"]
    else:
        acs = {p.get("acompte_id"): p for p in doc.get("postes") or [] if p.get("acompte_id")}
        if len(acs) == 1 and doc.get("_acomptes"):
            ant = doc["_acomptes"][0]
    if ant and ant.get("numero"):
        reglement += (
            "<ram:InvoiceReferencedDocument><ram:IssuerAssignedID>%s</ram:IssuerAssignedID>"
            "<ram:FormattedIssueDateTime><qdt:DateTimeString format=\"102\">%s</qdt:DateTimeString></ram:FormattedIssueDateTime>"
            "</ram:InvoiceReferencedDocument>" % (escape(ant["numero"]), date102(ant.get("date_doc")))
        )

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100" '
        'xmlns:qdt="urn:un:unece:uncefact:data:standard:QualifiedDataType:100" '
        'xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100" '
        'xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100">'
        '<rsm:ExchangedDocumentContext>'
        '<ram:BusinessProcessSpecifiedDocumentContextParameter><ram:ID>%s</ram:ID></ram:BusinessProcessSpecifiedDocumentContextParameter>'
        '<ram:GuidelineSpecifiedDocumentContextParameter><ram:ID>%s</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter>'
        '</rsm:ExchangedDocumentContext>'
        '<rsm:ExchangedDocument><ram:ID>%s</ram:ID><ram:TypeCode>%s</ram:TypeCode>'
        '<ram:IssueDateTime><udt:DateTimeString format="102">%s</udt:DateTimeString></ram:IssueDateTime>%s</rsm:ExchangedDocument>'
        '<rsm:SupplyChainTradeTransaction>%s'
        '<ram:ApplicableHeaderTradeAgreement>%s</ram:ApplicableHeaderTradeAgreement>'
        '<ram:ApplicableHeaderTradeDelivery>%s</ram:ApplicableHeaderTradeDelivery>'
        '<ram:ApplicableHeaderTradeSettlement>%s</ram:ApplicableHeaderTradeSettlement>'
        '</rsm:SupplyChainTradeTransaction></rsm:CrossIndustryInvoice>\n'
    ) % (
        cadre,
        PROFIL,
        escape(doc["numero"]),
        type_code,
        date102(doc["date_doc"]),
        xnotes,
        "".join(xl),
        accord,
        livraison,
        reglement,
    )
    return xml.encode("utf-8")


# ---------------------------------------------------------------------------
# PDF/A-3 avec le XML joint
# ---------------------------------------------------------------------------
def _pypdf():
    dossier = os.path.join(ICI, "vendor")
    if dossier not in sys.path:
        sys.path.append(dossier)  # (en dernier : une version installée de pypdf ou typing_extensions passe avant)
    import pypdf

    return pypdf


def date_pdf(d):
    return d.strftime("D:%Y%m%d%H%M%S+00'00'")


def xmp(titre, auteur, sujet, producteur, outil, date_iso, niveau="EN 16931"):
    e = lambda x: escape(str(x or ""))
    return (
        '<?xpacket begin="﻿" id="W5M0MpCehiHzreSzNTczkc9d"?>\n'
        '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">\n'
        '<rdf:Description xmlns:pdfaid="http://www.aiim.org/pdfa/ns/id/" rdf:about=""><pdfaid:part>3</pdfaid:part><pdfaid:conformance>B</pdfaid:conformance></rdf:Description>\n'
        '<rdf:Description xmlns:dc="http://purl.org/dc/elements/1.1/" rdf:about="">'
        '<dc:format>application/pdf</dc:format>'
        '<dc:title><rdf:Alt><rdf:li xml:lang="x-default">%s</rdf:li></rdf:Alt></dc:title>'
        '<dc:creator><rdf:Seq><rdf:li>%s</rdf:li></rdf:Seq></dc:creator>'
        '<dc:description><rdf:Alt><rdf:li xml:lang="x-default">%s</rdf:li></rdf:Alt></dc:description></rdf:Description>\n'
        '<rdf:Description xmlns:pdf="http://ns.adobe.com/pdf/1.3/" rdf:about=""><pdf:Producer>%s</pdf:Producer></rdf:Description>\n'
        '<rdf:Description xmlns:xmp="http://ns.adobe.com/xap/1.0/" rdf:about=""><xmp:CreatorTool>%s</xmp:CreatorTool>'
        '<xmp:CreateDate>%s</xmp:CreateDate><xmp:ModifyDate>%s</xmp:ModifyDate></rdf:Description>\n'
        '<rdf:Description xmlns:pdfaExtension="http://www.aiim.org/pdfa/ns/extension/" xmlns:pdfaSchema="http://www.aiim.org/pdfa/ns/schema#" '
        'xmlns:pdfaProperty="http://www.aiim.org/pdfa/ns/property#" rdf:about=""><pdfaExtension:schemas><rdf:Bag>'
        '<rdf:li rdf:parseType="Resource"><pdfaSchema:schema>Factur-X PDFA Extension Schema</pdfaSchema:schema>'
        '<pdfaSchema:namespaceURI>urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#</pdfaSchema:namespaceURI>'
        '<pdfaSchema:prefix>fx</pdfaSchema:prefix><pdfaSchema:property><rdf:Seq>'
        '<rdf:li rdf:parseType="Resource"><pdfaProperty:name>DocumentFileName</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType>'
        '<pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The name of the embedded XML document</pdfaProperty:description></rdf:li>'
        '<rdf:li rdf:parseType="Resource"><pdfaProperty:name>DocumentType</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType>'
        '<pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The type of the hybrid document in capital letters, e.g. INVOICE or ORDER</pdfaProperty:description></rdf:li>'
        '<rdf:li rdf:parseType="Resource"><pdfaProperty:name>Version</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType>'
        '<pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The actual version of the standard applying to the embedded XML document</pdfaProperty:description></rdf:li>'
        '<rdf:li rdf:parseType="Resource"><pdfaProperty:name>ConformanceLevel</pdfaProperty:name><pdfaProperty:valueType>Text</pdfaProperty:valueType>'
        '<pdfaProperty:category>external</pdfaProperty:category><pdfaProperty:description>The conformance level of the embedded XML document</pdfaProperty:description></rdf:li>'
        '</rdf:Seq></pdfaSchema:property></rdf:li></rdf:Bag></pdfaExtension:schemas></rdf:Description>\n'
        '<rdf:Description xmlns:fx="urn:factur-x:pdfa:CrossIndustryDocument:invoice:1p0#" rdf:about="">'
        '<fx:DocumentType>INVOICE</fx:DocumentType><fx:DocumentFileName>factur-x.xml</fx:DocumentFileName>'
        '<fx:Version>1.0</fx:Version><fx:ConformanceLevel>%s</fx:ConformanceLevel></rdf:Description>\n'
        '</rdf:RDF></x:xmpmeta>\n<?xpacket end="w"?>'
    ) % (e(titre), e(auteur), e(sujet), e(producteur), e(outil), date_iso, date_iso, e(niveau))


def pdf_facturx(pdf, xml, titre="", auteur="", sujet="", outil="DF artisan"):
    """Ajoute au PDF (créé par Edge) : le XML joint, les métadonnées PDF/A-3 et le profil de couleurs."""
    pypdf = _pypdf()
    from pypdf.generic import (
        ArrayObject,
        DecodedStreamObject,
        DictionaryObject,
        NameObject,
        NumberObject,
        ByteStringObject,
        create_string_object,
    )

    lecteur = pypdf.PdfReader(io.BytesIO(pdf))
    w = pypdf.PdfWriter(clone_from=lecteur)
    maintenant = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)
    iso = maintenant.strftime("%Y-%m-%dT%H:%M:%S+00:00")
    producteur = "DF artisan (pypdf)"

    # fichier joint factur-x.xml
    fichier = DecodedStreamObject()
    fichier.set_data(xml)
    fichier.update(
        {
            NameObject("/Type"): NameObject("/EmbeddedFile"),
            NameObject("/Subtype"): NameObject("/text#2Fxml"),
            NameObject("/Params"): DictionaryObject(
                {
                    NameObject("/ModDate"): create_string_object(date_pdf(maintenant)),
                    NameObject("/Size"): NumberObject(len(xml)),
                    NameObject("/CheckSum"): ByteStringObject(hashlib.md5(xml).digest()),
                }
            ),
        }
    )
    fichier = fichier.flate_encode()
    ref_fichier = w._add_object(fichier)
    spec = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/Filespec"),
            NameObject("/F"): create_string_object(NOM_XML),
            NameObject("/UF"): create_string_object(NOM_XML),
            NameObject("/Desc"): create_string_object("Factur-X : données de la facture (EN 16931)"),
            NameObject("/AFRelationship"): NameObject("/Data"),
            NameObject("/EF"): DictionaryObject({NameObject("/F"): ref_fichier, NameObject("/UF"): ref_fichier}),
        }
    )
    ref_spec = w._add_object(spec)
    racine = w._root_object
    arbre = DictionaryObject({NameObject("/Names"): ArrayObject([create_string_object(NOM_XML), ref_spec])})
    if racine.get("/Names") is not None:
        racine["/Names"].get_object()[NameObject("/EmbeddedFiles")] = arbre
    else:
        racine[NameObject("/Names")] = DictionaryObject({NameObject("/EmbeddedFiles"): arbre})
    racine[NameObject("/AF")] = ArrayObject([ref_spec])

    # profil de couleurs (sRGB) : le PDF/A doit dire dans quel espace sont ses couleurs
    with open(os.path.join(ICI, "sRGB.icc"), "rb") as f:
        icc = DecodedStreamObject()
        icc.set_data(f.read())
    icc[NameObject("/N")] = NumberObject(3)
    icc = icc.flate_encode()
    intention = DictionaryObject(
        {
            NameObject("/Type"): NameObject("/OutputIntent"),
            NameObject("/S"): NameObject("/GTS_PDFA1"),
            NameObject("/OutputConditionIdentifier"): create_string_object("sRGB IEC61966-2.1"),
            NameObject("/Info"): create_string_object("sRGB IEC61966-2.1"),
            NameObject("/RegistryName"): create_string_object("http://www.color.org"),
            NameObject("/DestOutputProfile"): w._add_object(icc),
        }
    )
    racine[NameObject("/OutputIntents")] = ArrayObject([w._add_object(intention)])

    # métadonnées XMP (identiques au dictionnaire Info)
    meta = DecodedStreamObject()
    meta.set_data(xmp(titre, auteur, sujet, producteur, outil, iso).encode("utf-8"))
    meta.update({NameObject("/Type"): NameObject("/Metadata"), NameObject("/Subtype"): NameObject("/XML")})
    racine[NameObject("/Metadata")] = w._add_object(meta)
    if "/MarkInfo" not in racine:
        racine[NameObject("/MarkInfo")] = DictionaryObject({NameObject("/Marked"): pypdf.generic.BooleanObject(False)})
    w._info = None
    w.add_metadata(
        {
            "/Title": titre,
            "/Author": auteur,
            "/Subject": sujet,
            "/Creator": outil,
            "/Producer": producteur,
            "/CreationDate": date_pdf(maintenant),
            "/ModDate": date_pdf(maintenant),
        }
    )
    w.pdf_header = b"%PDF-1.7"
    if not w._ID:  # identifiant du fichier (obligatoire en PDF/A)
        empreinte = ByteStringObject(hashlib.md5(xml + iso.encode()).digest())
        w._ID = ArrayObject([empreinte, ByteStringObject(bytes(empreinte))])
    sortie = io.BytesIO()
    w.write(sortie)
    return sortie.getvalue()
