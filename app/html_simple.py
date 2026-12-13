# -*- coding: utf-8 -*-
"""Nettoyage du texte mis en forme (zone d'introduction du devis) : on ne garde que gras,
italique, souligné, couleur, taille et retours à la ligne. Tout le reste est retiré."""

import html
import re
from html.parser import HTMLParser

BALISES = {"b", "strong", "i", "em", "u", "br", "div", "p", "span", "font"}
STYLES = {
    "color",
    "font-weight",
    "font-style",
    "text-decoration",
    "text-decoration-line",
    "font-size",
    "background-color",
    "text-align",
}
RE_VALEUR = re.compile(r"^[#\w\s,.%()-]{1,40}$")
# feuille d'information (document complet) : titres, listes et tableaux en plus
BALISES_DOCUMENT = BALISES | {"h1", "h2", "h3", "ul", "ol", "li", "table", "thead", "tbody", "tr", "th", "td", "colgroup", "col"}
RE_CLASSE = re.compile(r"^[\w -]{1,60}$")


class _Nettoyeur(HTMLParser):
    def __init__(self, document=False):
        super().__init__(convert_charrefs=True)
        self.out, self.pile, self.ignore = [], [], 0
        self.document = document
        self.balises = BALISES_DOCUMENT if document else BALISES

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignore += 1
            return
        if tag not in self.balises:
            return
        a = dict(attrs)
        garde = []
        if self.document:
            if a.get("class") and RE_CLASSE.match(a["class"]):
                garde.append('class="%s"' % html.escape(a["class"]))
            for k in ("colspan", "rowspan"):
                if (a.get(k) or "").isdigit():
                    garde.append('%s="%s"' % (k, a[k]))
        if a.get("style"):
            styles = []
            for decl in a["style"].split(";"):
                if ":" in decl:
                    k, v = (x.strip().lower() for x in decl.split(":", 1))
                    if k in STYLES and RE_VALEUR.match(v):
                        styles.append("%s:%s" % (k, v))
            if styles:
                garde.append('style="%s"' % html.escape(";".join(styles)))
        if tag == "font" and a.get("color") and RE_VALEUR.match(a["color"]):
            garde.append('color="%s"' % html.escape(a["color"]))
        if tag == "font" and (a.get("size") or "") in ("1", "2", "3", "4", "5", "6", "7"):
            garde.append('size="%s"' % a["size"])
        if tag in ("br", "col"):
            self.out.append("<%s%s>" % (tag, (" " + " ".join(garde)) if garde else ""))
            return
        self.out.append("<%s%s>" % (tag, (" " + " ".join(garde)) if garde else ""))
        self.pile.append(tag)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.ignore = max(0, self.ignore - 1)
            return
        if tag in self.balises and tag not in ("br", "col") and tag in self.pile:
            while self.pile:
                t = self.pile.pop()
                self.out.append("</%s>" % t)
                if t == tag:
                    break

    def handle_data(self, data):
        if self.ignore:
            return
        self.out.append(html.escape(data, quote=False))


def nettoyer_html(texte, document=False):
    p = _Nettoyeur(document)
    p.feed(texte or "")
    p.close()
    return "".join(p.out) + "".join("</%s>" % t for t in reversed(p.pile))


def est_html(texte):
    return bool(re.search(r"<(b|strong|i|em|u|br|div|p|span|font)\b", texte or "", re.I))


def texte_vers_html(texte):
    """ancienne remarque (texte simple, imprimée en rouge gras) -> même aspect en HTML"""
    if not (texte or "").strip():
        return ""
    return '<div><span style="color:#ff0000;font-weight:bold">%s</span></div>' % html.escape(texte).replace("\n", "<br>")


def texte_brut(texte_html):
    t = re.sub(r"<br\s*/?>|</(div|p)>", "\n", texte_html or "", flags=re.I)
    return html.unescape(re.sub(r"<[^>]+>", "", t)).strip()
