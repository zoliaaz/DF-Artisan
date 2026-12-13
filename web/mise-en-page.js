"use strict";
/* Éditeur de l'en-tête (1re page) et du pied de page (dernière page) des devis.
   La feuille à droite est dessinée par le même code que l'impression (impression.js) :
   ce qu'on voit ici est ce qui sera imprimé. Les zones se déplacent et se redimensionnent à la souris. */

/** comme h() de impression.js, avec les gestionnaires d'événements (onclick: fonction…) */
function hh(tag, attrs, ...enfants) {
  const ev = {},
    autres = {};
  for (const [k, v] of Object.entries(attrs || {})) (k.startsWith("on") && typeof v === "function" ? ev : autres)[k] = v;
  const el = h(tag, autres, ...enfants);
  for (const [k, f] of Object.entries(ev)) el.addEventListener(k.slice(2), f);
  return el;
}
const PX_MM = 96 / 25.4; // pixels CSS par millimètre (échelle 1)
const LARGEUR_UTILE = 201.5; // largeur de la zone imprimable (mm)
const HAUTEUR_UTILE = 279;
const PAS = 0.5; // aimantation (mm)
const arr = v => Math.round(v / PAS) * PAS;
const mm1 = px => Math.round((px / PX_MM) * 100) / 100; // mesures au centième de mm : le modèle mesuré tombe pile

/* mode « document libre » (?libre=<id> ou ?libre=nouveau) : attestation, formulaire… — en-tête, corps et pied
   entièrement libres ; le modèle est rangé dans le catalogue (onglet Documents), pas avec ceux des devis */
const LIBRE = new URLSearchParams(location.search).get("libre");
let LIBRE_ID = LIBRE && LIBRE !== "nouveau" ? LIBRE : "",
  LIBRE_NOM = "Nouveau document";
let R = null; // données du devis montré (rendu du dernier devis, ou exemple)
let MP = null; // mise en page en cours de modification
let SEL = null; // id de la zone sélectionnée
let ECHELLE = 1;
let modifie = false;
let PARAMS = null;
let LOGO_RATIO = null; // hauteur / largeur du logo

async function api(methode, url, corps) {
  const r = await fetch(url, {
    method: methode,
    headers: { "Content-Type": "application/json", "X-BatiDevis": "1" },
    body: corps === undefined ? undefined : JSON.stringify(corps),
  });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.erreur || "Erreur " + r.status);
  return j;
}
function toast(msg, err) {
  const t = hh("div", { class: "toast" + (err ? " erreur" : "") }, msg);
  document.body.append(t);
  setTimeout(() => t.remove(), err ? 5000 : 2600);
}
/* ---------- annuler / rétablir (Ctrl+Z / Ctrl+Y) : copies successives de la mise en page ---------- */
let HISTO = [],
  HPOS = -1,
  HDERNIER = 0,
  ENREGISTRE = "";
function histoDepart() {
  // modèle ouvert ou enregistré : l'historique repart de là
  const etat = JSON.stringify(MP);
  HISTO = [etat];
  HPOS = 0;
  ENREGISTRE = etat;
  HDERNIER = 0;
  majBoutonsHisto();
}
function memoriser() {
  if (!MP || HPOS < 0) return;
  const etat = JSON.stringify(MP);
  if (etat === HISTO[HPOS]) return;
  const maintenant = Date.now();
  // frappe ou réglage continu (moins d'une demi-seconde) : une seule étape
  if (HPOS > 0 && maintenant - HDERNIER < 500 && HPOS === HISTO.length - 1) HISTO[HPOS] = etat;
  else {
    HISTO = HISTO.slice(0, HPOS + 1);
    HISTO.push(etat);
    if (HISTO.length > 150) HISTO.shift();
    HPOS = HISTO.length - 1;
  }
  HDERNIER = maintenant;
  majBoutonsHisto();
}
function allerHisto(sens) {
  const p = HPOS + sens;
  if (p < 0 || p >= HISTO.length) return;
  if (document.activeElement && document.activeElement.isContentEditable) document.activeElement.blur();
  HPOS = p;
  HDERNIER = 0;
  MP = JSON.parse(HISTO[HPOS]);
  if (SEL && SEL !== "tableau" && SEL !== "corps" && !trouver(SEL)) SEL = null;
  modifie = HISTO[HPOS] !== ENREGISTRE;
  document.getElementById("etat").textContent = modifie ? "● modifications non enregistrées" : "";
  if (!modifie) majBarre();
  dessiner();
  majPanneau();
  majBoutonsHisto();
}
function majBoutonsHisto() {
  const a = document.getElementById("b-annuler"),
    r = document.getElementById("b-retablir");
  if (a) a.disabled = HPOS <= 0;
  if (r) r.disabled = HPOS >= HISTO.length - 1;
}
document.addEventListener("keydown", e => {
  if (!(e.ctrlKey || e.metaKey) || e.altKey) return;
  const k = e.key.toLowerCase();
  if (k !== "z" && k !== "y") return;
  // dans un champ ou en écrivant un texte : l'annulation du champ lui-même
  if (e.target.closest("input, select, textarea, [contenteditable=true]")) return;
  e.preventDefault();
  allerHisto(k === "y" || e.shiftKey ? 1 : -1);
});

function marquerModifie(oui = true) {
  if (oui) memoriser();
  modifie = oui;
  document.getElementById("etat").textContent = oui ? "● modifications non enregistrées" : "";
  if (!oui && typeof majBarre === "function" && MODELES !== undefined)
    try {
      majBarre();
    } catch (e) {
      /* */
    }
}
window.addEventListener("beforeunload", e => {
  if (modifie) {
    e.preventDefault();
    e.returnValue = "";
  }
});

/* ---------- données d'exemple quand il n'y a encore aucun devis ---------- */
function rendu_exemple(P) {
  return {
    document: {
      numero: "DE001",
      date_doc: new Date().toISOString().slice(0, 10),
      objet: "Objet du devis",
      chantier_adresse: "Résidence exemple\n1 rue du Chantier, 12345 VILLE-EXEMPLE",
      mention_gratuit: (P.devis || {}).mention_gratuit !== false,
      interlocuteur: "",
      lignes: [],
      totaux: {},
    },
    client: {
      type: "particulier",
      civilite: "Monsieur",
      nom: "Client",
      prenom: "Exemple",
      adresse: "2 rue de l'Exemple",
      cp: "12345",
      ville: "VILLE-EXEMPLE",
    },
    client_nom: "Monsieur Exemple Client",
    entreprise: P.entreprise || {},
    champs: { numero: "DE001", client_nom: "Monsieur Exemple Client" },
  };
}

/* ---------- mise en page de départ : mesurée sur le modèle actuel (rien ne bouge en passant à l'éditeur) ---------- */
function modeleDepuisActuel() {
  const base = construireEntetePied(R);
  const page = hh(
    "div",
    { class: "page", style: "position:absolute;left:-10000px;top:0" },
    hh("div", { class: "contenu" }, base.entete, hh("div", { style: "flex:1" }), base.pied)
  );
  document.body.append(page);
  const rel = (el, cont) => {
    const a = el.getBoundingClientRect(),
      b = cont.getBoundingClientRect();
    return { x: mm1(a.left - b.left), y: mm1(a.top - b.top), l: mm1(a.width), h: mm1(a.height) };
  };
  const cad = (PARAMS.devis || {}).cadres || {};
  const zone = (id, el, cont, extra) => (el ? Object.assign({ id, type: id }, rel(el, cont), extra || {}) : null);
  const e = base.entete,
    p = base.pied;
  const cartouche = e.querySelector(".cartouche");
  const nChantier = cartouche ? cartouche.querySelectorAll(".lignes-chantier > div").length : 0;
  const zc = zone("cartouche", cartouche, e, cad.cartouche ? { cadre: cad.cartouche } : null);
  if (zc && nChantier > 1) zc.h = Math.round((zc.h - 4.3 * (nChantier - 1)) * 10) / 10;
  const zLogo = zone("logo", e.querySelector(".logo, .nom-texte"), e);
  if (zLogo && LOGO_RATIO && e.querySelector("img.logo")) zLogo.h = Math.round(zLogo.l * LOGO_RATIO * 10) / 10; // (image pas encore affichée)
  const zonesEntete = [
    zLogo,
    zone("emetteur", e.querySelector(".emetteur"), e, cad.emetteur ? { cadre: cad.emetteur } : null),
    zone("destinataire", e.querySelector(".destinataire"), e, cad.destinataire ? { cadre: cad.destinataire } : null),
    zc,
  ].filter(Boolean);
  // pied : les mentions légales du bas (assurance, avenant, forme) forment une seule zone
  const petits = [...p.querySelectorAll(":scope > .petit")];
  let legal = null;
  if (petits.length) {
    const a = petits[0].getBoundingClientRect(),
      b = petits[petits.length - 1].getBoundingClientRect(),
      c = p.getBoundingClientRect();
    legal = { id: "legal", type: "legal", x: mm1(a.left - c.left), y: mm1(a.top - c.top), l: mm1(a.width), h: mm1(b.bottom - a.top) };
  }
  const zonesPied = [
    zone("mentions", p.querySelector(".mentions"), p),
    zone("banque", p.querySelector(".banque"), p),
    zone("trait", p.querySelector(".trait"), p),
    legal,
  ].filter(Boolean);
  const res = {
    entete: { hauteur: mm1(e.getBoundingClientRect().height), zones: zonesEntete },
    pied: Object.assign({ hauteur: mm1(p.getBoundingClientRect().height), zones: zonesPied }, cad.pied ? { cadre: cad.pied } : {}),
  };
  page.remove();
  return res;
}

/* ---------- dessin de la feuille ---------- */
const echelle = document.getElementById("echelle");
const zoneFeuille = document.getElementById("feuille-zone");
/* zoom de la feuille (indépendant du zoom du navigateur) : null = ajusté à la largeur */
let ZOOM = null;
try {
  const z = Number(localStorage.getItem("mep_zoom"));
  if (z >= 0.3 && z <= 3) ZOOM = z;
} catch (e) {
  /* */
}
function calculerEchelle() {
  const dispo = zoneFeuille.clientWidth - 40;
  ECHELLE = ZOOM || Math.max(0.5, Math.min(1.5, dispo / (210 * PX_MM)));
  const lib = document.getElementById("zoom-val");
  if (lib) lib.textContent = Math.round(ECHELLE * 100) + " %";
  echelle.style.transform = `scale(${ECHELLE})`;
  echelle.style.width = 210 * PX_MM + "px";
  echelle.style.height = 297 * PX_MM + "px";
  echelle.style.marginBottom = 297 * PX_MM * (ECHELLE - 1) + 30 + "px";
  echelle.style.marginLeft = Math.max(20, (zoneFeuille.clientWidth - 210 * PX_MM * ECHELLE) / 2) + "px";
}
window.addEventListener("resize", () => {
  calculerEchelle();
});
function zoomer(z, garderPoint) {
  const avant = ECHELLE;
  ZOOM = z === null ? null : Math.max(0.3, Math.min(3, Math.round(z * 100) / 100));
  try {
    localStorage.setItem("mep_zoom", ZOOM || "");
  } catch (e) {
    /* */
  }
  calculerEchelle();
  // garder sous la souris le même point de la feuille
  if (garderPoint) {
    const r = zoneFeuille.getBoundingClientRect(),
      k = ECHELLE / avant;
    const px = garderPoint.x - r.left + zoneFeuille.scrollLeft,
      py = garderPoint.y - r.top + zoneFeuille.scrollTop;
    zoneFeuille.scrollLeft = px * k - (garderPoint.x - r.left);
    zoneFeuille.scrollTop = py * k - (garderPoint.y - r.top);
  }
}
document.getElementById("zoom-moins").addEventListener("click", () => zoomer(ECHELLE / 1.15));
document.getElementById("zoom-plus").addEventListener("click", () => zoomer(ECHELLE * 1.15));
document.getElementById("zoom-val").addEventListener("click", () => zoomer(null));
// Ctrl + molette sur la feuille : zoom de la feuille seulement (pas du navigateur)
zoneFeuille.addEventListener(
  "wheel",
  e => {
    if (!e.ctrlKey) return;
    e.preventDefault();
    zoomer(ECHELLE * (e.deltaY < 0 ? 1.1 : 1 / 1.1), { x: e.clientX, y: e.clientY });
  },
  { passive: false }
);
document.addEventListener("keydown", e => {
  if (!e.ctrlKey || e.altKey) return;
  if (e.key === "+" || e.key === "=") {
    e.preventDefault();
    zoomer(ECHELLE * 1.15);
  } else if (e.key === "-") {
    e.preventDefault();
    zoomer(ECHELLE / 1.15);
  } else if (e.key === "0") {
    e.preventDefault();
    zoomer(null);
  }
});

function trouver(id) {
  for (const partie of ["entete", "pied"]) {
    const z = ((MP[partie] || {}).zones || []).find(x => x.id === id);
    if (z) return { z, partie };
  }
  return null;
}

function dessiner() {
  if (LIBRE) return dessinerLibre();
  const base = construireEntetePied(R);
  const { entete, pied } = appliquerMiseEnPage(base, MP, R);
  const tableau = tableauExemple();
  const milieu = hh(
    "div",
    { class: "corps-apercu" },
    tableau,
    hh(
      "div",
      { class: "milieu" },
      hh(
        "div",
        {},
        "Suite du devis",
        hh(
          "div",
          { style: "font-size:9.5pt;margin-top:2mm" },
          "autres lignes, totaux, conclusion, signature",
          hh("br"),
          "(sur autant de pages que nécessaire)"
        )
      )
    )
  );
  const pages = MP.pages || {};
  const basPage = [pages.rappel_numero !== false ? "Devis: " + R.document.numero : "", pages.pagination !== false ? "Page 1/1" : ""]
    .filter(Boolean)
    .join("  ·  ");
  const page = hh(
    "div",
    { class: "page" },
    hh("div", { class: "contenu" }, entete, milieu, pied),
    hh("div", { class: "num-page" }, basPage)
  );
  echelle.replaceChildren(page);
  const cadreTab = hh(
    "div",
    { class: "ed-cadre ed-tableau" + (SEL === "tableau" ? " sel" : ""), "data-id": "tableau" },
    hh("span", { class: "etiquette" }, "Tableau des lignes")
  );
  cadreTab.addEventListener("mousedown", ev => {
    if (ev.button === 0) {
      ev.preventDefault();
      ev.stopPropagation();
      selectionner("tableau");
    }
  });
  tableau.append(cadreTab);
  // cadres de sélection, dans le même repère que les zones
  for (const [partie, boite] of [
    ["entete", entete],
    ["pied", pied],
  ]) {
    for (const z of MP[partie].zones) {
      if (z.masque) continue;
      const el = boite.querySelector(`[data-zone="${z.id}"]`);
      const hReel = el ? el.getBoundingClientRect().height / ECHELLE / PX_MM : z.h;
      const poignees = estLigneH(z) ? ["e"] : estLigneV(z) ? ["s"] : ["se", "e", "s"];
      const c = hh(
        "div",
        { class: "ed-cadre" + (SEL === z.id ? " sel" : "") + (estLigneH(z) || estLigneV(z) ? " ed-trait" : ""), "data-id": z.id },
        hh("span", { class: "etiquette" }, nomZone(z)),
        ...poignees.map(p => hh("span", { class: "ed-poignee " + p, "data-sens": p }))
      );
      positionner(c, z, true);
      if (!estLigneH(z) && !estLigneV(z)) c.style.height = Math.max(2, z.h, hReel) + "mm";
      c.addEventListener("mousedown", ev => debutGlisser(ev, z, ev.target.dataset.sens || "deplacer"));
      // double-clic : écrire dans une zone de texte, ou modifier le texte d'une zone de base (coordonnées, mentions…)
      c.addEventListener("dblclick", ev => {
        ev.preventDefault();
        if (z.type === "texte") editerSurPlace(z, ev);
        else modifierZoneDeBase(z);
      });
      c.title =
        z.type === "texte" ? "Double-clic pour écrire dans la zone" : CHAMPS_ZONES[z.type] ? "Double-clic pour modifier ce texte" : "";
      boite.append(c);
    }
  }
  // limites : bas de l'en-tête, haut du pied de page (glisser pour changer leur hauteur)
  const limEntete = hh(
    "div",
    { class: "ed-limite", title: "Glisser pour changer la hauteur de l'en-tête" },
    hh("span", {}, `en-tête : ${MP.entete.hauteur} mm`)
  );
  limEntete.style.top = MP.entete.hauteur - 1.2 + "mm";
  limEntete.addEventListener("mousedown", ev => debutHauteur(ev, "entete"));
  entete.append(limEntete);
  const limPied = hh(
    "div",
    { class: "ed-limite", title: "Glisser pour changer la hauteur du pied de page" },
    hh("span", {}, `pied de page : ${MP.pied.hauteur} mm`)
  );
  limPied.style.top = "-1.2mm";
  limPied.addEventListener("mousedown", ev => debutHauteur(ev, "pied"));
  pied.append(limPied);
}
/** document libre : en-tête, corps (texte libre avec les {{champs}}), pied de page */
function dessinerLibre() {
  const base = construireEntetePied(R);
  const { entete, pied } = appliquerMiseEnPage(base, MP, R);
  MP.corps = Object.assign({ id: "corps", type: "texte", html: "" }, MP.corps || {}, { id: "corps", type: "texte" });
  const texte = hh("div", { class: "zone-texte corps-libre", "data-zone": "corps" });
  texte.innerHTML = remplirChamps(MP.corps.html, R.champs) || "";
  const cadre = hh(
    "div",
    {
      class: "ed-cadre ed-tableau" + (SEL === "corps" ? " sel" : ""),
      "data-id": "corps",
      title: "Double-clic pour écrire dans le corps du document",
    },
    hh("span", { class: "etiquette" }, "Corps du document")
  );
  cadre.addEventListener("mousedown", ev => {
    if (ev.button === 0) {
      ev.preventDefault();
      ev.stopPropagation();
      selectionner("corps");
    }
  });
  cadre.addEventListener("dblclick", ev => {
    ev.preventDefault();
    editerSurPlace(MP.corps, ev);
  });
  const milieu = hh(
    "div",
    { class: "corps-apercu corps-libre-boite" },
    hh("div", { class: "tableau-apercu", style: "flex:1" }, texte, cadre)
  );
  const basPage = (MP.pages || {}).pagination !== false ? "Page 1/1" : "";
  const page = hh(
    "div",
    { class: "page" },
    hh("div", { class: "contenu" }, entete, milieu, pied),
    hh("div", { class: "num-page" }, basPage)
  );
  echelle.replaceChildren(page);
  for (const [partie, boite] of [
    ["entete", entete],
    ["pied", pied],
  ]) {
    for (const z of MP[partie].zones) {
      if (z.masque) continue;
      const el = boite.querySelector(`[data-zone="${z.id}"]`);
      const hReel = el ? el.getBoundingClientRect().height / ECHELLE / PX_MM : z.h;
      const poignees = estLigneH(z) ? ["e"] : estLigneV(z) ? ["s"] : ["se", "e", "s"];
      const c = hh(
        "div",
        { class: "ed-cadre" + (SEL === z.id ? " sel" : "") + (estLigneH(z) || estLigneV(z) ? " ed-trait" : ""), "data-id": z.id },
        hh("span", { class: "etiquette" }, nomZone(z)),
        ...poignees.map(p => hh("span", { class: "ed-poignee " + p, "data-sens": p }))
      );
      positionner(c, z, true);
      if (!estLigneH(z) && !estLigneV(z)) c.style.height = Math.max(2, z.h, hReel) + "mm";
      c.addEventListener("mousedown", ev => debutGlisser(ev, z, ev.target.dataset.sens || "deplacer"));
      c.addEventListener("dblclick", ev => {
        ev.preventDefault();
        if (z.type === "texte") editerSurPlace(z, ev);
        else modifierZoneDeBase(z);
      });
      boite.append(c);
    }
  }
  const limEntete = hh(
    "div",
    { class: "ed-limite", title: "Glisser pour changer la hauteur de l'en-tête" },
    hh("span", {}, `en-tête : ${MP.entete.hauteur} mm`)
  );
  limEntete.style.top = MP.entete.hauteur - 1.2 + "mm";
  limEntete.addEventListener("mousedown", ev => debutHauteur(ev, "entete"));
  entete.append(limEntete);
  const limPied = hh(
    "div",
    { class: "ed-limite", title: "Glisser pour changer la hauteur du pied de page" },
    hh("span", {}, `pied de page : ${MP.pied.hauteur} mm`)
  );
  limPied.style.top = "-1.2mm";
  limPied.addEventListener("mousedown", ev => debutHauteur(ev, "pied"));
  pied.append(limPied);
}
/** nouveau document libre : logo, coordonnées de l'entreprise et du client en haut, mentions légales en bas, un texte d'exemple */
function modeleLibreDepart() {
  const mp = modeleDepuisActuel();
  mp.entete.zones = mp.entete.zones.filter(z => ["logo", "emetteur", "destinataire"].includes(z.type));
  mp.pied.zones = mp.pied.zones.filter(z => ["trait", "legal"].includes(z.type));
  const yTrait = (mp.pied.zones.find(z => z.type === "trait") || { y: 0 }).y;
  mp.pied.zones.forEach(z => {
    z.y = Math.max(0, z.y - yTrait + 2);
  });
  mp.pied.hauteur = Math.max(10, Math.ceil(Math.max(...mp.pied.zones.map(z => z.y + (z.h || 2)), 8) + 2));
  mp.corps = {
    id: "corps",
    type: "texte",
    html:
      '<div style="text-align:center"><span style="font-size:16pt"><b>ATTESTATION</b></span></div><div><br></div>' +
      "<div>Je soussigné(e) {{entreprise_dirigeant}}, de l'entreprise {{entreprise_nom}}, atteste avoir réalisé chez {{client_nom}}, {{client_adresse}} {{client_cp}} {{client_ville}}, les travaux suivants :</div><div><br></div><div>…</div><div><br></div>" +
      '<div style="text-align:right">Fait à {{entreprise_ville}}, le {{date_jour}}</div><div style="text-align:right">Signature</div>',
  };
  mp.pages = { pagination: false };
  return mp;
}
/* ---------- tableau des lignes : exemple dessiné avec les paramètres du modèle (mêmes fonctions que l'impression) ---------- */
const TAB_DEF = {
  colonnes: COLONNES_DEFAUT.slice(),
  separateurs: "aucun",
  trait: 0.9,
  couleur: "#000000",
  verticales: true,
  fond_titres: "#e0e0e0",
  couleur_separateurs: "#9a9a9a",
  arrondi: 0,
};
const COLS_LIB = { num: "N°", desc: "Description", u: "U (unité)", q: "Qté", pu: "P.U.HT", tot: "Total HT", tva: "TVA", ttc: "Total TTC" };
function tableauExemple() {
  const couleurs = R.couleurs_lots || ["#1f3f8f", "#228b22"],
    tailles = R.tailles_lots || [14, 13];
  const styleLot = n => `--couleur-lot:${couleurs[n] || couleurs[0]};--taille-lot:${tailles[n] || 12}pt`;
  const nbf = v => Number(v).toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const ligne = (num, desc, u, q, pu, niv) =>
    hh(
      "tr",
      {},
      hh("td", { class: "arial" }, num),
      hh("td", { class: "desc", style: `padding-left:${0.2 + niv * 4}mm` }, desc),
      hh("td", { class: "u arial" }, u),
      hh("td", { class: "d arial" }, nbf(q)),
      hh("td", { class: "d" }, nbf(pu)),
      hh("td", { class: "d arial" }, nbf(q * pu)),
      hh("td", { class: "d" }, "10"),
      hh("td", { class: "d arial" }, nbf(Math.round(q * pu * 110) / 100))
    );
  const vide = () => [1, 2, 3, 4, 5, 6].map(() => hh("td"));
  const lot = (num, nom, niv) =>
    hh(
      "tr",
      { class: "lot", style: styleLot(niv) },
      hh("td", { class: "arial" }, num),
      hh("td", { class: "desc", style: `padding-left:${0.2 + niv * 4}mm` }, nom),
      ...vide()
    );
  const total = (nom, ht, niv) =>
    hh(
      "tr",
      { class: "sous-total", style: styleLot(niv) },
      hh("td"),
      hh("td", { class: "desc", style: `padding-left:${0.2 + niv * 4}mm` }, "Total " + nom),
      hh("td"),
      hh("td"),
      hh("td"),
      hh("td", { class: "d arial" }, nbf(ht)),
      hh("td"),
      hh("td", { class: "d arial" }, nbf(ht * 1.1))
    );
  const lignes = [
    lot("1", "Salle de bain", 0),
    ligne("1.1", "Prise 16 A + T encastrée", "U", 3, 41.26, 1),
    ligne("1.2", "Point lumineux en plafond, compris boîte DCL", "U", 2, 65.17, 1),
    ligne("1.3", "Liaison équipotentielle", "FF", 1, 120, 1),
    total("Salle de bain", 3 * 41.26 + 2 * 65.17 + 120, 0),
    lot("2", "Cuisine", 0),
    ligne("2.1", "Circuit spécialisé plaque de cuisson 32 A", "U", 1, 87.46, 1),
  ];
  const t = hh(
    "table",
    { class: "lignes" },
    hh(
      "colgroup",
      {},
      hh("col", { class: "c-num" }),
      hh("col", {}),
      hh("col", { class: "c-u" }),
      hh("col", { class: "c-q" }),
      hh("col", { class: "c-pu" }),
      hh("col", { class: "c-tot" }),
      hh("col", { class: "c-tva" }),
      hh("col", { class: "c-tot" })
    ),
    hh(
      "thead",
      {},
      hh(
        "tr",
        {},
        ["N°", "Description", "U", "Qté", "P.U.HT", "Total HT", "TVA", "Total TTC"].map((x, i) =>
          hh("th", { class: i === 2 ? "u" : i > 2 ? "d" : "" }, x)
        )
      )
    ),
    hh(
      "tbody",
      {},
      lignes.map(tr => ordonnerColonnes(tr, MP.tableau))
    )
  );
  habillerTableau(t, MP.tableau);
  ordonnerColonnes(t.querySelector("colgroup"), MP.tableau);
  ordonnerColonnes(t.querySelector("thead tr"), MP.tableau);
  return hh("div", { class: "tableau-apercu" }, t);
}
function blocTableau() {
  const tab = Object.assign({}, TAB_DEF, MP.tableau || {});
  let ordre = (Array.isArray(tab.colonnes) ? tab.colonnes : TAB_DEF.colonnes).filter(k => COLS_LIB[k]);
  const ranger = redessinerPanneau => {
    const v = {
      colonnes: ordre.slice(),
      separateurs: sep.value,
      couleur_separateurs: sepCouleur.value,
      trait: Number(trait.value),
      couleur: traitCouleur.value,
      verticales: verticales.checked,
      fond_titres: fondTitres.value,
      arrondi: Math.max(0, nombreFr(arrondi.value)),
    };
    const parDefaut = Object.keys(TAB_DEF).every(k => JSON.stringify(v[k]) === JSON.stringify(TAB_DEF[k]));
    if (parDefaut) delete MP.tableau;
    else MP.tableau = v;
    marquerModifie();
    dessiner();
    if (redessinerPanneau) majPanneau();
  };
  const cols = hh("div", { class: "cols-tableau" });
  const tous = ordre.concat(Object.keys(COLS_LIB).filter(k => !ordre.includes(k)));
  tous.forEach(k => {
    const vis = ordre.includes(k),
      i = ordre.indexOf(k);
    const cb = hh("input", {
      type: "checkbox",
      checked: vis,
      disabled: k === "desc",
      title: k === "desc" ? "La description est toujours imprimée" : "",
    });
    cb.addEventListener("change", () => {
      ordre = cb.checked ? ordre.concat(k) : ordre.filter(x => x !== k);
      ranger(true);
    });
    const fleche = (lib, titre, j, off) =>
      hh(
        "button",
        {
          class: "icone",
          title: titre,
          disabled: off,
          onclick: () => {
            [ordre[i], ordre[j]] = [ordre[j], ordre[i]];
            ranger(true);
          },
        },
        lib
      );
    cols.append(
      hh(
        "div",
        { class: "zone-ligne" + (vis ? "" : " masquee"), style: "cursor:default" },
        hh("label", { class: "nom", style: "display:flex;gap:6px;align-items:center" }, cb, COLS_LIB[k]),
        vis ? fleche("↑", "Plus à gauche", i - 1, i === 0) : null,
        vis ? fleche("↓", "Plus à droite", i + 1, i === ordre.length - 1) : null
      )
    );
  });
  const sep = hh(
    "select",
    {},
    hh("option", { value: "aucun" }, "Aucun"),
    hh("option", { value: "trait" }, "Trait fin"),
    hh("option", { value: "pointille" }, "Pointillés")
  );
  sep.value = tab.separateurs;
  const sepCouleur = hh("input", { type: "color", value: tab.couleur_separateurs || "#9a9a9a" });
  const trait = hh(
    "select",
    {},
    [
      [0.5, "Fin"],
      [0.9, "Normal"],
      [1.5, "Épais"],
    ].map(([v, l]) => hh("option", { value: v }, l))
  );
  trait.value = String(tab.trait);
  const traitCouleur = hh("input", { type: "color", value: tab.couleur || "#000000" });
  const fondTitres = hh("input", { type: "color", value: tab.fond_titres || "#e0e0e0" });
  const arrondi = hh("input", { type: "text", value: String(tab.arrondi || 0).replace(".", ","), style: "width:60px" });
  const verticales = hh("input", { type: "checkbox", checked: tab.verticales !== false });
  [sep, sepCouleur, trait, traitCouleur, fondTitres, arrondi, verticales].forEach(x =>
    x.addEventListener(x.tagName === "SELECT" || x.type === "checkbox" ? "change" : "input", () => ranger(false))
  );
  return hh(
    "div",
    {},
    hh("h2", { class: "titre-zone" }, "Tableau des lignes"),
    hh("p", { class: "aide" }, "Colonnes imprimées et leur ordre (↑ ↓ pour déplacer) :"),
    cols,
    hh("div", { class: "ligne" }, hh("span", { style: "width:120px" }, "Traits entre lignes"), sep, sepCouleur),
    hh("div", { class: "ligne" }, hh("span", { style: "width:120px" }, "Cadre du tableau"), trait, traitCouleur),
    hh("div", { class: "ligne" }, hh("span", { style: "width:120px" }, "Fond des titres"), fondTitres),
    hh(
      "div",
      { class: "ligne" },
      hh("span", { style: "width:120px" }, "Coins arrondis"),
      arrondi,
      hh("span", { class: "aide", style: "margin:0" }, "mm")
    ),
    hh("label", { class: "ligne" }, verticales, "Traits verticaux entre les colonnes"),
    hh(
      "div",
      { class: "ligne" },
      hh(
        "button",
        {
          class: "btn",
          onclick: () => {
            delete MP.tableau;
            marquerModifie();
            dessiner();
            majPanneau();
          },
        },
        "↺ Tableau d'origine"
      )
    ),
    hh(
      "p",
      { class: "aide" },
      "L'exemple sur la feuille montre le résultat. La version sans prix (suivi de chantier) garde ses colonnes ; les traits s'y appliquent aussi."
    )
  );
}

/** place un élément (zone ou cadre de sélection) ; les traits ont un cadre fin, centré sur le trait */
function positionner(el, z, cadre) {
  if (estLigneH(z)) {
    Object.assign(el.style, { left: z.x + "mm", top: (cadre ? z.y - 0.7 : z.y) + "mm", width: z.l + "mm" });
    if (cadre) el.style.height = "1.5mm";
  } else if (estLigneV(z)) {
    Object.assign(el.style, { left: (cadre ? z.x - 0.7 : z.x) + "mm", top: z.y + "mm", width: cadre ? "1.5mm" : "0", height: z.h + "mm" });
  } else {
    Object.assign(el.style, { left: z.x + "mm", top: z.y + "mm", width: z.l + "mm", height: z.h + "mm" });
  }
}
const largeurZone = z => (estLigneV(z) ? 0 : z.l);
function nomZone(z) {
  if (z.type === "ligne") return z.vertical ? "Trait vertical" : "Trait";
  if (z.type === "texte") {
    const t = hh("div");
    t.innerHTML = z.html || "";
    const txt = (t.textContent || "").trim();
    return "Texte : " + (txt ? txt.slice(0, 28) + (txt.length > 28 ? "…" : "") : "(vide)");
  }
  return ZONES_DE_BASE[z.type] || z.type;
}

/* ---------- souris : déplacer, redimensionner ---------- */
function debutGlisser(ev, z, sens) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  ev.stopPropagation();
  selectionner(z.id, false);
  const x0 = ev.clientX,
    y0 = ev.clientY,
    dep = { x: z.x, y: z.y, l: z.l, h: z.h };
  const cadre = echelle.querySelector(`.ed-cadre[data-id="${z.id}"]`);
  const elZone = echelle.querySelector(`[data-zone="${z.id}"]`);
  let bouge = false;
  document.body.classList.add("glisse");
  // guides d'alignement : bords et milieux des autres zones de la même partie, bords et milieu de la page
  const parent = cadre ? cadre.parentNode : null;
  const partie = (trouver(z.id) || {}).partie;
  const hauteurAffichee = c => c.offsetHeight / PX_MM;
  const ciblesX = [0, LARGEUR_UTILE / 2, LARGEUR_UTILE],
    ciblesY = [0];
  if (partie) ciblesY.push(MP[partie].hauteur);
  if (parent)
    parent.querySelectorAll(".ed-cadre").forEach(c => {
      if (c.dataset.id === z.id) return;
      const t = trouver(c.dataset.id);
      if (!t) return;
      const o = t.z,
        ho = estLigneH(o) ? 0 : hauteurAffichee(c),
        lo = largeurZone(o);
      ciblesX.push(o.x, o.x + lo / 2, o.x + lo);
      ciblesY.push(o.y, o.y + ho / 2, o.y + ho);
    });
  const SEUIL = 1.2; // mm : en dessous, la zone se colle sur le guide
  const aimant = (bords, cibles) => {
    let mieux = null;
    for (const b of bords)
      for (const c of cibles) {
        const d = c - b;
        if (Math.abs(d) <= SEUIL && (!mieux || Math.abs(d) < Math.abs(mieux.d))) mieux = { d, c };
      }
    return mieux;
  };
  const effacerGuides = () => {
    if (parent) parent.querySelectorAll(".ed-guide").forEach(g => g.remove());
  };
  const guide = (sensG, pos) => {
    if (!parent) return;
    const g = hh("div", { class: "ed-guide " + sensG });
    if (sensG === "v") {
      g.style.left = pos + "mm";
      g.style.top = "-3mm";
      g.style.height = (partie ? MP[partie].hauteur : 0) + 6 + "mm";
    } else {
      g.style.top = pos + "mm";
      g.style.left = "-3mm";
      g.style.width = LARGEUR_UTILE + 6 + "mm";
    }
    parent.append(g);
  };
  const bouger = e => {
    const dx = (e.clientX - x0) / ECHELLE / PX_MM,
      dy = (e.clientY - y0) / ECHELLE / PX_MM;
    if (!bouge && Math.abs(dx) + Math.abs(dy) < 0.6) return;
    bouge = true;
    effacerGuides();
    const H = () => (estLigneH(z) ? 0 : estLigneV(z) ? z.h : Math.max(z.h, cadre ? hauteurAffichee(cadre) : z.h));
    const libre = e.altKey; // Alt enfoncé : pas d'aimantation
    if (sens === "deplacer") {
      z.x = arr(dep.x + dx);
      z.y = arr(dep.y + dy);
      if (!libre) {
        const lz = largeurZone(z),
          ax = aimant([z.x, z.x + lz / 2, z.x + lz], ciblesX);
        if (ax) {
          z.x = Math.round((z.x + ax.d) * 100) / 100;
          guide("v", ax.c);
        }
        const hz = H(),
          ay = aimant([z.y, z.y + hz / 2, z.y + hz], ciblesY);
        if (ay) {
          z.y = Math.round((z.y + ay.d) * 100) / 100;
          guide("h", ay.c);
        }
      }
    }
    if ((sens === "se" || sens === "e") && !estLigneV(z)) {
      z.l = Math.max(3, arr(dep.l + dx));
      const a = libre ? null : aimant([z.x + z.l], ciblesX);
      if (a) {
        z.l = Math.round((z.l + a.d) * 100) / 100;
        guide("v", a.c);
      }
    }
    if ((sens === "se" || sens === "s") && !estLigneH(z)) {
      z.h = Math.max(2, arr(dep.h + dy));
      const a = libre ? null : aimant([z.y + z.h], ciblesY);
      if (a) {
        z.h = Math.round((z.h + a.d) * 100) / 100;
        guide("h", a.c);
      }
    }
    if (cadre) positionner(cadre, z, true);
    if (elZone) {
      positionner(elZone, z, false);
      if (estLigneH(z)) elZone.style.height = "";
    }
    majChampsPosition(z);
  };
  const lacher = () => {
    document.removeEventListener("mousemove", bouger);
    document.removeEventListener("mouseup", lacher);
    document.body.classList.remove("glisse");
    effacerGuides();
    if (bouge) {
      marquerModifie();
      dessiner();
    }
  };
  document.addEventListener("mousemove", bouger);
  document.addEventListener("mouseup", lacher);
}
function debutHauteur(ev, partie) {
  if (ev.button !== 0) return;
  ev.preventDefault();
  ev.stopPropagation();
  const y0 = ev.clientY,
    h0 = MP[partie].hauteur;
  document.body.classList.add("glisse");
  const bouger = e => {
    const dy = (e.clientY - y0) / ECHELLE / PX_MM;
    MP[partie].hauteur = Math.max(5, Math.min(140, arr(partie === "entete" ? h0 + dy : h0 - dy)));
    dessiner();
    majPanneau();
  };
  const lacher = () => {
    document.removeEventListener("mousemove", bouger);
    document.removeEventListener("mouseup", lacher);
    document.body.classList.remove("glisse");
    marquerModifie();
  };
  document.addEventListener("mousemove", bouger);
  document.addEventListener("mouseup", lacher);
}
// clic dans le vide : plus de sélection
zoneFeuille.addEventListener("mousedown", e => {
  if (!e.target.closest(".ed-cadre, .ed-limite, [contenteditable=true]")) selectionner(null);
});
// clic ailleurs pendant qu'on écrit dans une zone de la feuille : on termine l'écriture (même sur une autre zone)
document.addEventListener(
  "mousedown",
  e => {
    const a = document.activeElement;
    if (a && a.classList && a.classList.contains("en-edition") && !a.contains(e.target) && !e.target.closest(".barre-flottante")) a.blur();
  },
  true
);
// flèches : déplacer la zone sélectionnée (Maj : 5 mm) ; Suppr : retirer une zone de texte
document.addEventListener("keydown", e => {
  if (!SEL || e.target.closest("input, select, textarea, [contenteditable=true]")) return;
  const t = trouver(SEL);
  if (!t) return;
  const pas = e.shiftKey ? 5 : PAS;
  const d = { ArrowLeft: [-pas, 0], ArrowRight: [pas, 0], ArrowUp: [0, -pas], ArrowDown: [0, pas] }[e.key];
  if (d) {
    e.preventDefault();
    t.z.x = arr(t.z.x + d[0]);
    t.z.y = arr(t.z.y + d[1]);
    marquerModifie();
    dessiner();
    majChampsPosition(t.z);
    return;
  }
  if ((e.key === "Delete" || e.key === "Backspace") && (t.z.type === "texte" || t.z.type === "ligne")) {
    e.preventDefault();
    supprimerZone(t);
  }
});

/* ---------- panneau de gauche ---------- */
const panneau = document.getElementById("panneau");
let champsPosition = null;
function majChampsPosition(z) {
  if (!champsPosition || champsPosition.id !== z.id) return;
  for (const k of ["x", "y", "l", "h"])
    if (document.activeElement !== champsPosition[k]) champsPosition[k].value = String(z[k]).replace(".", ",");
}
function selectionner(id, redessiner = true) {
  SEL = id;
  echelle.querySelectorAll(".ed-cadre").forEach(c => c.classList.toggle("sel", c.dataset.id === id));
  majPanneau();
  if (id) montrerReglagesZone();
}
/** la colonne de gauche descend jusqu'aux paramètres de la zone choisie (ou créée) */
function montrerReglagesZone() {
  const t = panneau.querySelector(".titre-zone");
  if (t) panneau.scrollTop = Math.max(0, t.offsetTop - panneau.offsetTop - 10);
}
function supprimerZone(t) {
  if (!confirm(t.z.type === "ligne" ? "Retirer ce trait ?" : "Retirer cette zone de texte ?")) return;
  MP[t.partie].zones = MP[t.partie].zones.filter(x => x !== t.z);
  SEL = null;
  marquerModifie();
  dessiner();
  majPanneau();
}
function nombreFr(v) {
  const n = Number(String(v).replace(",", ".").replace(/\s/g, ""));
  return isNaN(n) ? 0 : n;
}
function champNombre(valeur, change, attrs) {
  const i = hh("input", Object.assign({ type: "text", value: String(valeur ?? "").replace(".", ",") }, attrs || {}));
  i.addEventListener("input", () => change(nombreFr(i.value)));
  return i;
}
function ajouterTexte(partie) {
  const conf = MP[partie];
  const z = {
    id: "t" + Date.now(),
    type: "texte",
    x: 5,
    y: partie === "entete" ? Math.max(0, conf.hauteur - 12) : 2,
    l: 80,
    h: 8,
    html: "Nouveau texte",
  };
  conf.zones.push(z);
  SEL = z.id;
  marquerModifie();
  dessiner();
  majPanneau();
  montrerReglagesZone();
  setTimeout(() => editerSurPlace(z, null, true), 30);
}
function ajouterTrait(partie) {
  const conf = MP[partie];
  const z = {
    id: "l" + Date.now(),
    type: "ligne",
    x: 0,
    y: partie === "entete" ? Math.max(0, conf.hauteur - 2) : 1,
    l: LARGEUR_UTILE,
    h: 15,
    epaisseur: 1,
    couleur: "#000000",
  };
  conf.zones.push(z);
  SEL = z.id;
  marquerModifie();
  dessiner();
  majPanneau();
  montrerReglagesZone();
}

/* ---------- écrire directement dans une zone de texte de la feuille (double-clic) ---------- */
function editerSurPlace(z, ev, toutSelectionner) {
  const el = echelle.querySelector(`[data-zone="${z.id}"]`),
    cadre = echelle.querySelector(`.ed-cadre[data-id="${z.id}"]`);
  if (!el) return;
  if (SEL !== z.id) selectionner(z.id);
  if (cadre) cadre.classList.add("edition");
  el.innerHTML = z.html || ""; // les {{champs}} restent visibles pendant qu'on écrit
  el.contentEditable = "true";
  el.classList.add("en-edition");
  el.focus();
  const sel = getSelection();
  if (toutSelectionner) {
    const r = document.createRange();
    r.selectNodeContents(el);
    sel.removeAllRanges();
    sel.addRange(r);
  } else if (ev) {
    let r = null;
    if (document.caretPositionFromPoint) {
      const p = document.caretPositionFromPoint(ev.clientX, ev.clientY);
      if (p && el.contains(p.offsetNode)) {
        r = document.createRange();
        r.setStart(p.offsetNode, p.offset);
      }
    } else if (document.caretRangeFromPoint) {
      const p = document.caretRangeFromPoint(ev.clientX, ev.clientY);
      if (p && el.contains(p.startContainer)) r = p;
    }
    if (!r) {
      r = document.createRange();
      r.selectNodeContents(el);
      r.collapse(false);
    }
    sel.removeAllRanges();
    sel.addRange(r);
  }
  const panneauTexte = () => panneau.querySelector(".editeur-texte");
  const saisie = () => {
    z.html = el.innerHTML;
    marquerModifie();
    const p = panneauTexte();
    if (p) p.innerHTML = z.html;
  };
  const touche = e => {
    if (e.key === "Escape") {
      e.preventDefault();
      el.blur();
      barre.remove();
      fin();
    }
  };
  // barre de mise en forme au-dessus de la zone, pendant qu'on écrit
  let plage = null;
  const garder = () => {
    const s = getSelection();
    if (s.rangeCount && el.contains(s.anchorNode)) plage = s.getRangeAt(0).cloneRange();
  };
  document.addEventListener("selectionchange", garder);
  const reprendre = () => {
    el.focus();
    if (plage) {
      const s = getSelection();
      s.removeAllRanges();
      s.addRange(plage);
    }
  };
  const cmd = (c, v) => {
    reprendre();
    try {
      document.execCommand("styleWithCSS", false, true);
    } catch (e) {
      /* */
    }
    document.execCommand(c, false, v);
    saisie();
  };
  const bouton = (lib, titre, action) =>
    hh(
      "button",
      {
        type: "button",
        title: titre,
        onmousedown: e => {
          e.preventDefault();
          action();
        },
      },
      lib
    );
  const taille = hh(
    "select",
    { title: "Taille du texte sélectionné" },
    hh("option", { value: "" }, "Taille"),
    [8, 9, 10, 11, 12, 14, 16, 18, 20, 24].map(t => hh("option", { value: t }, t + " pt"))
  );
  taille.addEventListener("change", () => {
    const t = taille.value;
    taille.value = "";
    if (!t) return;
    reprendre();
    document.execCommand("styleWithCSS", false, false);
    document.execCommand("fontSize", false, "7");
    el.querySelectorAll('font[size="7"]').forEach(f => {
      const sp = hh("span", { style: `font-size:${t}pt` });
      sp.append(...f.childNodes);
      f.replaceWith(sp);
    });
    saisie();
  });
  const groupes = {};
  ((PARAMS && PARAMS.champs) || []).forEach(c => {
    (groupes[c.groupe] = groupes[c.groupe] || []).push(c);
  });
  const champ = hh(
    "select",
    { title: "Insérer une valeur du devis (remplie à l'impression)" },
    hh("option", { value: "" }, "Champ…"),
    Object.entries(groupes).map(([g, l]) =>
      hh(
        "optgroup",
        { label: g },
        l.map(c => hh("option", { value: c.nom }, c.libelle))
      )
    )
  );
  champ.addEventListener("change", () => {
    const n = champ.value;
    champ.value = "";
    if (n) cmd("insertText", "{{" + n + "}}");
  });
  const barre = hh(
    "div",
    { class: "barre-flottante" },
    bouton(hh("b", {}, "G"), "Gras (Ctrl+B)", () => cmd("bold")),
    bouton(hh("i", {}, "I"), "Italique (Ctrl+I)", () => cmd("italic")),
    bouton(hh("u", {}, "S"), "Souligné (Ctrl+U)", () => cmd("underline")),
    hh("span", { class: "sep" }),
    bouton("⯇", "Aligner à gauche", () => cmd("justifyLeft")),
    bouton("≡", "Centrer", () => cmd("justifyCenter")),
    bouton("⯈", "Aligner à droite", () => cmd("justifyRight")),
    hh("span", { class: "sep" }),
    ...COULEURS_TEXTE.map(([c, nom]) =>
      bouton(hh("span", { class: "pastille", style: "background:" + c }), "Couleur : " + nom, () => cmd("foreColor", c))
    ),
    hh("span", { class: "sep" }),
    taille,
    champ,
    bouton("⌫", "Retirer la mise en forme", () => cmd("removeFormat")),
    bouton("✓", "Terminer (Échap)", () => {
      el.blur();
      barre.remove();
      fin();
    })
  );
  document.body.append(barre);
  const placer = () => {
    const r = el.getBoundingClientRect(),
      hb = barre.offsetHeight;
    barre.style.left = Math.max(4, Math.min(r.left, window.innerWidth - barre.offsetWidth - 8)) + "px";
    barre.style.top = (r.top - hb - 8 > 50 ? r.top - hb - 8 : r.bottom + 8) + "px";
  };
  placer();
  zoneFeuille.addEventListener("scroll", placer);
  let fini = false;
  const fin = () => {
    if (fini) return;
    fini = true;
    document.removeEventListener("selectionchange", garder);
    zoneFeuille.removeEventListener("scroll", placer);
    barre.remove();
    el.removeEventListener("input", saisie);
    el.removeEventListener("keydown", touche);
    el.contentEditable = "false";
    dessiner();
    majPanneau();
  };
  // on termine quand le curseur quitte la zone et sa barre (pas en cliquant dans la barre)
  const sortie = e => {
    const v = e.relatedTarget;
    if (v && (barre.contains(v) || el.contains(v))) return;
    setTimeout(() => {
      const a = document.activeElement;
      if (a && (barre.contains(a) || el.contains(a))) return;
      fin();
    }, 0);
  };
  el.addEventListener("focusout", sortie);
  barre.addEventListener("focusout", sortie);
  // après un choix dans une liste de la barre, le curseur revient dans le texte
  [taille, champ].forEach(x => x.addEventListener("change", () => setTimeout(reprendre, 0)));
  el.addEventListener("input", saisie);
  el.addEventListener("keydown", touche);
}

/* ---------- double-clic sur une zone de base : modifier son texte (enregistré dans les Paramètres) ---------- */
const CHAMPS_ZONES = {
  emetteur: {
    titre: "Coordonnées de l'entreprise",
    champs: [
      ["activite", "Activité (sous le logo)"],
      ["dirigeant", "Dirigeant"],
      ["adresse", "Adresse", true],
      ["cp", "Code postal"],
      ["ville", "Ville"],
      ["telephone", "Téléphone"],
      ["email", "E-mail"],
      ["tva_intra", "N° TVA"],
      ["siret", "SIRET"],
      ["rm", "RM"],
      ["siren", "SIREN"],
    ],
  },
  mentions: { titre: "Mentions en bas du devis", champs: [["mentions_pied", "Mentions (une ligne = un paragraphe)", true]] },
  banque: {
    titre: "Coordonnées bancaires",
    champs: [
      ["iban", "IBAN"],
      ["bic", "BIC"],
    ],
  },
  legal: {
    titre: "Assurance et mentions légales",
    champs: [
      ["assurance", "Assurance décennale", true],
      ["mention_avenant", "Mention avenant"],
      ["mention_forme", "Mention forme juridique"],
    ],
  },
  logo: { titre: "Logo", logo: true },
};
/** document montré sur la feuille : le dernier devis, ou la dernière facture (?doc=facture) */
let SORTE_DOC = new URLSearchParams(location.search).get("doc") === "facture" ? "facture" : "devis";
async function documentMontre() {
  if (SORTE_DOC === "facture") {
    const l = (await api("GET", "/api/documents?type=factures")).filter(x => x.type === "facture");
    return l.find(x => x.emise_le) || l[0] || null;
  }
  return (await api("GET", "/api/documents?type=devis"))[0] || null;
}
async function chargerR() {
  const d = await documentMontre();
  if (!d && SORTE_DOC === "facture") toast("Aucune facture pour l'instant : la feuille montre un devis.", true);
  R = d ? await api("GET", `/api/documents/${d.id}/rendu`) : rendu_exemple(PARAMS);
}
async function rechargerDonnees() {
  PARAMS = await api("GET", "/api/parametres");
  await chargerR();
}
function modifierZoneDeBase(z) {
  // (montré sur une facture : ses mentions à elle)
  const def =
    SORTE_DOC === "facture" && z.type === "mentions"
      ? { titre: "Mentions en bas des factures", champs: [["mentions_pied_facture", "Mentions (une ligne = un paragraphe)", true]] }
      : SORTE_DOC === "facture" && z.type === "legal"
        ? {
            titre: "Assurance et mentions légales",
            champs: [
              ["assurance", "Assurance décennale", true],
              ["mention_penalites", "Escompte, indemnité de recouvrement et pénalités de retard", true],
              ["mention_forme", "Mention forme juridique"],
            ],
          }
        : CHAMPS_ZONES[z.type];
  if (!def) {
    if (z.type === "destinataire" || z.type === "cartouche")
      toast("Ce contenu vient de chaque devis (client, n°, date, objet) : il se modifie dans le devis.");
    return;
  }
  const E = Object.assign({}, (PARAMS && PARAMS.entreprise) || {});
  const fond = hh("div", { class: "modale-fond" });
  const fermer = () => {
    fond.remove();
    document.removeEventListener("keydown", echap, true);
  };
  const echap = e => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      fermer();
    }
  };
  document.addEventListener("keydown", echap, true);
  const champs = {};
  let nouveauLogo = null;
  const corps = hh("div", { class: "modale-corps" });
  if (def.logo) {
    const img = hh("img", { src: E.logo || "", style: "max-width:100%;max-height:120px;display:" + (E.logo ? "block" : "none") });
    const fichier = hh("input", { type: "file", accept: "image/png,image/jpeg" });
    fichier.addEventListener("change", () => {
      const f = fichier.files[0];
      if (!f) return;
      if (f.size > 3e6) {
        toast("Image trop lourde (3 Mo maximum)", true);
        return;
      }
      const lec = new FileReader();
      lec.onload = () => {
        nouveauLogo = lec.result;
        img.src = nouveauLogo;
        img.style.display = "block";
      };
      lec.readAsDataURL(f);
    });
    corps.append(img, hh("label", { class: "ch" }, "Choisir une autre image (PNG ou JPEG)", fichier));
  } else {
    for (const [cle, lib, zone] of def.champs) {
      // mentions et assurance : mise en forme (gras, couleurs…) comme dans les Paramètres ; adresse : texte simple
      const riche = cle === "mentions_pied" || cle === "assurance";
      const inp = riche ? zoneRiche() : zone ? hh("textarea", { rows: 2 }) : hh("input", { type: "text" });
      inp.value = E[cle] || "";
      champs[cle] = inp;
      corps.append(hh("label", { class: "ch" }, lib, inp));
    }
  }
  const enregistrer = async () => {
    const vals = {};
    if (def.logo) {
      if (!nouveauLogo) {
        fermer();
        return;
      }
      vals.logo = nouveauLogo;
    } else for (const k in champs) vals[k] = champs[k].value;
    try {
      await api("PUT", "/api/parametres", { entreprise: vals });
      await rechargerDonnees();
      // modèle d'origine pas encore modifié : on le remesure avec le nouveau texte
      if (!COURANT && !modifie) {
        MP = depuisModele(null);
        histoDepart();
      }
      fermer();
      dessiner();
      majPanneau();
      toast("Enregistré (aussi dans les Paramètres)");
    } catch (e) {
      toast(e.message, true);
    }
  };
  fond.append(
    hh(
      "div",
      { class: "modale" },
      hh("h2", {}, def.titre),
      corps,
      hh("p", { class: "aide" }, "Enregistré tout de suite dans les Paramètres : tous les devis l'impriment."),
      hh(
        "div",
        { class: "modale-boutons" },
        hh("button", { class: "btn", onclick: fermer }, "Annuler"),
        hh("button", { class: "btn principal", onclick: enregistrer }, "Enregistrer")
      )
    )
  );
  fond.addEventListener("mousedown", e => {
    if (e.target === fond) fermer();
  });
  document.body.append(fond);
  const premier = corps.querySelector("input, textarea, .editeur-riche");
  if (premier && !def.logo) premier.focus();
}

function majPanneau() {
  panneau.replaceChildren();
  champsPosition = null;
  const liste = (partie, titre) => {
    panneau.append(hh("h2", {}, titre));
    const conf = MP[partie];
    panneau.append(
      hh(
        "div",
        { class: "ligne" },
        hh("span", {}, "Hauteur"),
        champNombre(
          conf.hauteur,
          v => {
            conf.hauteur = Math.max(5, Math.min(140, v));
            marquerModifie();
            dessiner();
          },
          { style: "width:70px" }
        ),
        hh("span", { class: "aide", style: "margin:0" }, "mm")
      )
    );
    for (const z of conf.zones) {
      const ligne = hh(
        "div",
        { class: "zone-ligne" + (SEL === z.id ? " sel" : "") + (z.masque ? " masquee" : "") },
        hh("span", { class: "nom" }, nomZone(z)),
        z.type === "texte" || z.type === "ligne"
          ? hh(
              "button",
              {
                class: "icone",
                title: z.type === "ligne" ? "Retirer ce trait" : "Retirer cette zone de texte",
                onclick: ev => {
                  ev.stopPropagation();
                  supprimerZone({ z, partie });
                },
              },
              "✕"
            )
          : hh(
              "button",
              {
                class: "icone",
                title: z.masque ? "Afficher cette zone" : "Masquer cette zone (elle n'est plus imprimée)",
                onclick: ev => {
                  ev.stopPropagation();
                  z.masque = !z.masque;
                  if (z.masque && SEL === z.id) SEL = null;
                  marquerModifie();
                  dessiner();
                  majPanneau();
                },
              },
              z.masque ? "🚫" : "👁"
            )
      );
      ligne.addEventListener("click", () => {
        if (!z.masque) selectionner(z.id);
      });
      panneau.append(ligne);
    }
    panneau.append(
      hh(
        "div",
        { class: "ligne" },
        hh("button", { class: "btn", onclick: () => ajouterTexte(partie) }, "+ Zone de texte"),
        hh("button", { class: "btn", title: "Ajouter un trait (horizontal ou vertical)", onclick: () => ajouterTrait(partie) }, "+ Trait")
      )
    );
  };
  liste("entete", LIBRE ? "En-tête" : "En-tête (1re page)");
  liste("pied", LIBRE ? "Pied de page" : "Pied de page (dernière page)");
  if (LIBRE) return majPanneauLibre();
  panneau.append(hh("h2", {}, "Corps du devis"));
  const lt = hh(
    "div",
    { class: "zone-ligne" + (SEL === "tableau" ? " sel" : "") },
    hh("span", { class: "nom" }, "Tableau des lignes" + (MP.tableau ? " (personnalisé)" : ""))
  );
  lt.addEventListener("click", () => selectionner("tableau"));
  panneau.append(lt);
  // pages : numéro de page et rappel du n° en bas de chaque page
  MP.pages = MP.pages || {};
  const casePage = (cle, lib) => {
    const cb = hh("input", { type: "checkbox", checked: MP.pages[cle] !== false });
    cb.addEventListener("change", () => {
      MP.pages[cle] = cb.checked;
      marquerModifie();
      dessiner();
    });
    return hh("label", { class: "ligne", style: "margin:3px 0" }, cb, lib);
  };
  panneau.append(
    hh("h2", {}, "Bas de chaque page"),
    casePage("pagination", "Numéro de page (« Page 2/3 »)"),
    casePage("rappel_numero", "Rappel du n° du devis (« Devis: DE151 »)")
  );

  const t = SEL && SEL !== "tableau" ? trouver(SEL) : null;
  if (SEL === "tableau") panneau.append(blocTableau());
  else if (t) {
    const z = t.z;
    panneau.append(hh("h2", { class: "titre-zone" }, "Zone : " + nomZone(z)));
    champsPosition = { id: z.id };
    const pos = (cle, lib) => {
      const i = champNombre(z[cle], v => {
        z[cle] = v;
        marquerModifie();
        dessiner();
      });
      champsPosition[cle] = i;
      return hh("label", { class: "ch" }, lib, i);
    };
    panneau.append(
      hh(
        "div",
        { class: "grille2" },
        pos("x", "Gauche (mm)"),
        pos("y", "Haut (mm)"),
        estLigneV(z) ? hh("span") : pos("l", estLigneH(z) ? "Longueur (mm)" : "Largeur (mm)"),
        estLigneH(z) ? hh("span") : pos("h", estLigneV(z) ? "Longueur (mm)" : "Hauteur (mm)")
      )
    );
    panneau.append(
      hh(
        "p",
        { class: "aide" },
        "À la souris : glisser la zone pour la déplacer, ses poignées pour la redimensionner. Elle se colle aux bords et aux milieux des autres zones (trait rose) ; Alt enfoncé pour la placer librement. Au clavier : flèches (Maj = 5 mm)." +
          (z.type === "texte"
            ? " Double-clic sur la zone pour écrire directement dedans."
            : CHAMPS_ZONES[z.type]
              ? " Double-clic sur la zone pour modifier son texte."
              : "")
      )
    );
    // superposition : la liste va de l'arrière-plan (en haut) au premier plan (en bas)
    const zs = MP[t.partie].zones,
      rang = zs.indexOf(z);
    const plan = vers => {
      zs.splice(zs.indexOf(z), 1);
      zs.splice(vers, 0, z);
      marquerModifie();
      dessiner();
      majPanneau();
    };
    panneau.append(
      hh("h2", {}, "Superposition"),
      hh(
        "div",
        { class: "ligne", style: "flex-wrap:wrap" },
        hh(
          "button",
          {
            class: "btn",
            disabled: rang === zs.length - 1,
            title: "Par-dessus toutes les autres zones",
            onclick: () => plan(zs.length - 1),
          },
          "⤒ Premier plan"
        ),
        hh(
          "button",
          { class: "btn", disabled: rang === zs.length - 1, title: "Un cran au-dessus", onclick: () => plan(rang + 1) },
          "↑ Avancer"
        ),
        hh("button", { class: "btn", disabled: rang === 0, title: "Un cran en dessous", onclick: () => plan(rang - 1) }, "↓ Reculer"),
        hh(
          "button",
          { class: "btn", disabled: rang === 0, title: "Sous toutes les autres zones", onclick: () => plan(0) },
          "⤓ Arrière-plan"
        )
      ),
      hh(
        "p",
        { class: "aide" },
        "Quand deux zones se chevauchent, celle du dessus cache l'autre (si elle a un fond). Dans la liste, la plus haute est à l'arrière-plan, la plus basse au premier plan."
      )
    );
    if (z.type === "texte") panneau.append(editeurTexte(z));
    if (z.type === "ligne") panneau.append(blocTrait(z));
    else if (z.type !== "trait") panneau.append(blocCadre(z));
    if (CHAMPS_ZONES[z.type])
      panneau.append(
        hh(
          "div",
          { class: "ligne" },
          hh("button", { class: "btn", onclick: () => modifierZoneDeBase(z) }, "✎ Modifier le texte de cette zone…")
        )
      );
  } else {
    panneau.append(
      hh(
        "p",
        { class: "aide", style: "margin-top:16px" },
        "Cliquez sur une zone de la feuille (ou dans la liste) pour la régler. Les traits orange en pointillés délimitent l'en-tête et le pied de page : glissez-les pour changer leur hauteur."
      )
    );
  }
  panneau.append(
    hh("h2", {}, "Tout reprendre"),
    hh(
      "button",
      {
        class: "btn",
        onclick: () => {
          if (
            !confirm(
              "Tout remettre comme le modèle d'origine : en-tête, pied de page, tableau des lignes et bas des pages ? (Vos zones de texte seront retirées.)"
            )
          )
            return;
          MP = modeleDepuisActuel();
          SEL = null;
          marquerModifie();
          dessiner();
          majPanneau();
        },
      },
      "↺ Repartir du modèle d'origine"
    )
  );
  panneau.append(blocModele());
}

/** document libre : nom, corps (texte avec {{champs}}), pages ; réglages de la zone choisie */
function majPanneauLibre() {
  const nom = hh("input", { type: "text", value: LIBRE_NOM });
  nom.addEventListener("input", () => {
    LIBRE_NOM = nom.value;
    document.title = (LIBRE_NOM || "Document") + " — DF artisan";
    marquerModifie();
  });
  panneau.prepend(
    hh("h2", {}, "Nom du document"),
    hh("label", { class: "ch" }, nom),
    hh("p", { class: "aide" }, "Rangé dans le catalogue, onglet des documents libres, sous ce nom.")
  );
  panneau.append(hh("h2", {}, "Corps du document"));
  const lt = hh("div", { class: "zone-ligne" + (SEL === "corps" ? " sel" : "") }, hh("span", { class: "nom" }, "Texte du corps"));
  lt.addEventListener("click", () => selectionner("corps"));
  panneau.append(lt);
  MP.pages = MP.pages || {};
  const cb = hh("input", { type: "checkbox", checked: MP.pages.pagination !== false });
  cb.addEventListener("change", () => {
    MP.pages.pagination = cb.checked;
    marquerModifie();
    dessiner();
  });
  panneau.append(
    hh("h2", {}, "Pages"),
    hh("label", { class: "ligne", style: "margin:3px 0" }, cb, "Numéro de page en bas (« Page 2/3 »)"),
    hh("p", { class: "aide" }, "Texte plus long qu'une page : il continue sur les pages suivantes, avec le même en-tête et le même pied.")
  );
  if (SEL === "corps") {
    panneau.append(
      editeurTexte(MP.corps),
      hh(
        "p",
        { class: "aide" },
        "Double-clic sur le corps de la feuille pour écrire directement dedans. Les {{champs}} sont remplis à l'impression avec le client, le devis ou la facture choisis (sur la feuille : le dernier devis, pour l'exemple)."
      )
    );
    return;
  }
  const t = SEL ? trouver(SEL) : null;
  if (t) {
    const z = t.z;
    panneau.append(hh("h2", { class: "titre-zone" }, "Zone : " + nomZone(z)));
    champsPosition = { id: z.id };
    const pos = (cle, lib) => {
      const i = champNombre(z[cle], v => {
        z[cle] = v;
        marquerModifie();
        dessiner();
      });
      champsPosition[cle] = i;
      return hh("label", { class: "ch" }, lib, i);
    };
    panneau.append(
      hh(
        "div",
        { class: "grille2" },
        pos("x", "Gauche (mm)"),
        pos("y", "Haut (mm)"),
        estLigneV(z) ? hh("span") : pos("l", estLigneH(z) ? "Longueur (mm)" : "Largeur (mm)"),
        estLigneH(z) ? hh("span") : pos("h", estLigneV(z) ? "Longueur (mm)" : "Hauteur (mm)")
      )
    );
    if (z.type === "texte") panneau.append(editeurTexte(z));
    if (z.type === "ligne") panneau.append(blocTrait(z));
    else if (z.type !== "trait") panneau.append(blocCadre(z));
    if (CHAMPS_ZONES[z.type])
      panneau.append(
        hh(
          "div",
          { class: "ligne" },
          hh("button", { class: "btn", onclick: () => modifierZoneDeBase(z) }, "✎ Modifier le texte de cette zone…")
        )
      );
  } else
    panneau.append(
      hh(
        "p",
        { class: "aide", style: "margin-top:16px" },
        "Cliquez sur une zone de la feuille (ou dans la liste) pour la régler ; double-clic pour écrire. Les traits orange délimitent l'en-tête et le pied de page : glissez-les pour changer leur hauteur. Zones « Adresse du client » et « Coordonnées de l'entreprise » : remplies à l'impression."
      )
    );
  panneau.append(
    hh("h2", {}, "Tout reprendre"),
    hh(
      "button",
      {
        class: "btn",
        onclick: () => {
          if (!confirm("Repartir du modèle de départ (logo, coordonnées, texte d'exemple) ? Le contenu actuel sera remplacé.")) return;
          MP = modeleLibreDepart();
          SEL = null;
          marquerModifie();
          dessiner();
          majPanneau();
        },
      },
      "↺ Repartir du modèle de départ"
    )
  );
}

function blocTrait(z) {
  const ep = hh(
    "select",
    {},
    [
      [0.5, "Fin (0,5 pt)"],
      [0.75, "0,75 pt"],
      [1, "Normal (1 pt)"],
      [1.5, "Épais (1,5 pt)"],
      [2, "2 pt"],
      [3, "Très épais (3 pt)"],
    ].map(([v, l]) => hh("option", { value: v }, l))
  );
  ep.value = String(z.epaisseur || 1);
  ep.addEventListener("change", () => {
    z.epaisseur = Number(ep.value);
    marquerModifie();
    dessiner();
  });
  const coul = hh("input", { type: "color", value: z.couleur || "#000000" });
  coul.addEventListener("input", () => {
    z.couleur = coul.value;
    marquerModifie();
    dessiner();
  });
  const sens = hh("select", {}, hh("option", { value: "" }, "Horizontal"), hh("option", { value: "v" }, "Vertical"));
  sens.value = z.vertical ? "v" : "";
  sens.addEventListener("change", () => {
    const v = sens.value === "v";
    if (v === !!z.vertical) return;
    // vertical : toute la hauteur de sa partie (en-tête ou pied), à modifier ensuite
    const partie = (trouver(z.id) || {}).partie,
      H = partie ? MP[partie].hauteur : 30;
    if (v) {
      z.y = 1;
      z.h = Math.max(3, Math.round((H - 2) * 2) / 2);
    } else {
      z.l = Math.max(z.h, 20);
    }
    z.vertical = v;
    marquerModifie();
    dessiner();
    majPanneau();
  });
  return hh("div", {}, hh("h2", {}, "Trait"), hh("div", { class: "ligne" }, sens, ep, coul));
}

function blocCadre(z) {
  const defaut = { destinataire: { trait: 0.9, arrondi: 4 }, cartouche: { trait: 0.9, arrondi: 4 } }[z.type] || { trait: 0, arrondi: 0 };
  const c = Object.assign({ trait: defaut.trait, couleur: "#000000", arrondi: defaut.arrondi, fond: "" }, z.cadre || {});
  const maj = () => {
    z.cadre = Object.assign({}, c);
    marquerModifie();
    dessiner();
  };
  const trait = hh(
    "select",
    {},
    [
      [0, "Aucun"],
      [0.5, "Fin"],
      [0.9, "Normal"],
      [1.5, "Épais"],
      [2.2, "Très épais"],
    ].map(([v, l]) => hh("option", { value: v }, l))
  );
  trait.value = String(c.trait);
  trait.addEventListener("change", () => {
    c.trait = Number(trait.value);
    maj();
  });
  const couleur = hh("input", { type: "color", value: c.couleur || "#000000" });
  couleur.addEventListener("input", () => {
    c.couleur = couleur.value;
    maj();
  });
  const arrondi = champNombre(
    c.arrondi,
    v => {
      c.arrondi = Math.max(0, v);
      maj();
    },
    { style: "width:60px" }
  );
  const avecFond = hh("input", { type: "checkbox", checked: !!c.fond });
  const fond = hh("input", { type: "color", value: c.fond || "#f2f2f2" });
  avecFond.addEventListener("change", () => {
    c.fond = avecFond.checked ? fond.value : "";
    maj();
  });
  fond.addEventListener("input", () => {
    avecFond.checked = true;
    c.fond = fond.value;
    maj();
  });
  return hh(
    "div",
    {},
    hh("h2", {}, "Cadre"),
    hh(
      "div",
      { class: "ligne" },
      trait,
      couleur,
      hh("span", {}, "arrondi"),
      arrondi,
      hh("span", { class: "aide", style: "margin:0" }, "mm")
    ),
    hh("div", { class: "ligne" }, hh("label", { class: "ligne", style: "margin:0" }, avecFond, "Fond"), fond)
  );
}

function editeurTexte(z) {
  const ed = hh("div", { class: "editeur-texte", contenteditable: "true" });
  ed.innerHTML = z.html || "";
  const sauver = () => {
    z.html = ed.innerHTML;
    marquerModifie();
    dessiner();
  };
  ed.addEventListener("input", sauver);
  const cmd = (c, v) => {
    ed.focus();
    try {
      document.execCommand("styleWithCSS", false, true);
    } catch (e) {
      /* */
    }
    document.execCommand(c, false, v);
    sauver();
  };
  const bouton = (lib, titre, action) =>
    hh(
      "button",
      {
        type: "button",
        title: titre,
        onmousedown: e => {
          e.preventDefault();
          action();
        },
      },
      lib
    );
  const taille = hh(
    "select",
    { title: "Taille du texte sélectionné" },
    hh("option", { value: "" }, "Taille"),
    [8, 9, 10, 11, 12, 14, 16, 18, 20, 24].map(t => hh("option", { value: t }, t + " pt"))
  );
  taille.addEventListener("change", () => {
    const t = taille.value;
    taille.value = "";
    if (!t) return;
    ed.focus();
    document.execCommand("styleWithCSS", false, false);
    document.execCommand("fontSize", false, "7");
    ed.querySelectorAll('font[size="7"]').forEach(f => {
      const s = hh("span", { style: `font-size:${t}pt` });
      s.append(...f.childNodes);
      f.replaceWith(s);
    });
    sauver();
  });
  const couleur = hh("input", { type: "color", value: "#000000", title: "Couleur du texte sélectionné" });
  couleur.addEventListener("input", () => cmd("foreColor", couleur.value));
  // champs rangés par groupe (Document, Client, Entreprise…)
  const groupes = {};
  ((PARAMS && PARAMS.champs) || []).forEach(c => {
    (groupes[c.groupe] = groupes[c.groupe] || []).push(c);
  });
  const champ = hh(
    "select",
    { title: "Insérer une valeur du devis (remplie à l'impression)" },
    hh("option", { value: "" }, "Insérer un champ…"),
    Object.entries(groupes).map(([g, l]) =>
      hh(
        "optgroup",
        { label: g },
        l.map(c => hh("option", { value: c.nom }, c.libelle))
      )
    )
  );
  champ.addEventListener("change", () => {
    const n = champ.value;
    champ.value = "";
    if (n) cmd("insertText", "{{" + n + "}}");
  });
  return hh(
    "div",
    {},
    hh("h2", {}, "Texte"),
    hh(
      "div",
      { class: "outils-riches" },
      bouton(hh("b", {}, "G"), "Gras", () => cmd("bold")),
      bouton(hh("i", {}, "I"), "Italique", () => cmd("italic")),
      bouton(hh("u", {}, "S"), "Souligné", () => cmd("underline")),
      bouton("⯇", "Aligner à gauche", () => cmd("justifyLeft")),
      bouton("≡", "Centrer", () => cmd("justifyCenter")),
      bouton("⯈", "Aligner à droite", () => cmd("justifyRight")),
      taille,
      couleur
    ),
    ed,
    hh("div", { class: "ligne" }, champ),
    hh("p", { class: "aide" }, "Les {{champs}} sont remplacés à l'impression (n° du devis, client, date…).")
  );
}

/* ---------- modèles : bibliothèque, modèle d'origine (intégré), modèle par défaut des devis ---------- */
let MODELES = []; // [{ id, nom, mp }]
let COURANT = ""; // modèle ouvert ("" = modèle d'origine, qui ne se modifie pas)
let DEFAUT = ""; // modèle utilisé par les devis
let DEFAUT_FACT = ""; // modèle utilisé par les factures (pas encore choisi = celui des devis)
let FACT_CHOISI = false;
const cloner = o => JSON.parse(JSON.stringify(o));
const nomModele = id => (id ? (MODELES.find(m => m.id === id) || {}).nom || "?" : "Modèle d'origine");
const choixModele = document.getElementById("choix-modele");
function majBarre() {
  if (LIBRE) return;
  const marques = id => (DEFAUT === id ? "★ " : "") + (DEFAUT_FACT === id ? "◆ " : "");
  choixModele.replaceChildren(
    hh("option", { value: "" }, marques("") + "Modèle d'origine (intégré)"),
    ...MODELES.map(m => hh("option", { value: m.id }, marques(m.id) + m.nom))
  );
  const bf = document.getElementById("b-defaut-fact");
  bf.disabled = COURANT === DEFAUT_FACT;
  bf.textContent = COURANT === DEFAUT_FACT ? "◆ Modèle des factures" : "◇ Utiliser pour les factures";
  bf.title = COURANT === DEFAUT_FACT ? "Les factures s'impriment avec ce modèle" : "Les factures s'imprimeront avec ce modèle";
  choixModele.value = COURANT;
  const b = document.getElementById("b-defaut");
  b.disabled = COURANT === DEFAUT;
  b.textContent = COURANT === DEFAUT ? "★ Modèle des devis" : "☆ Utiliser pour les devis";
  b.title = COURANT === DEFAUT ? "Les devis s'impriment avec ce modèle" : "Les devis s'imprimeront avec ce modèle";
  const be = document.getElementById("b-enregistrer");
  be.textContent = COURANT ? "Enregistrer" : "Enregistrer sous…";
  be.title = COURANT
    ? "Enregistrer les modifications de ce modèle"
    : "Enregistrer comme un nouveau modèle (le modèle d'origine ne se modifie pas)";
  const etat = document.getElementById("etat");
  if (!modifie) {
    etat.textContent = COURANT ? "" : "modèle d'origine : vos changements deviendront un nouveau modèle";
    etat.title = etat.textContent;
  }
}
async function sauverModeles(extra) {
  await api("PUT", "/api/parametres", { devis: Object.assign({ modeles_mise_en_page: MODELES }, extra || {}) });
}
async function enregistrerSous() {
  const nom = prompt("Nom du nouveau modèle de mise en page :", COURANT ? nomModele(COURANT) + " (copie)" : "Ma mise en page");
  if (!nom || !nom.trim()) return false;
  const id = "m" + Date.now();
  MODELES.push({ id, nom: nom.trim(), mp: cloner(MP) });
  await sauverModeles();
  COURANT = id;
  marquerModifie(false);
  majBarre();
  majPanneau();
  ENREGISTRE = JSON.stringify(MP);
  majBoutonsHisto(); // on peut encore annuler ce qui précède
  history.replaceState(null, "", "?modele=" + id);
  toast("Modèle « " + nom.trim() + " » enregistré");
  return true;
}
async function enregistrer() {
  if (LIBRE) {
    const corps = { nom: (LIBRE_NOM || "").trim() || "Document", mp: cloner(MP) };
    if (LIBRE_ID) await api("PUT", "/api/documents-libres/" + LIBRE_ID, corps);
    else {
      const m = await api("POST", "/api/documents-libres", corps);
      LIBRE_ID = m.id;
      history.replaceState(null, "", "?libre=" + m.id);
    }
    marquerModifie(false);
    ENREGISTRE = JSON.stringify(MP);
    try {
      if (window.opener && window.opener.postMessage) window.opener.postMessage({ dfa: "documents-libres" }, location.origin);
    } catch (e) {
      /* */
    }
    toast("Document « " + corps.nom + " » enregistré");
    return true;
  }
  if (!COURANT) return enregistrerSous();
  const m = MODELES.find(x => x.id === COURANT);
  m.mp = cloner(MP);
  await sauverModeles();
  marquerModifie(false);
  majBarre();
  ENREGISTRE = JSON.stringify(MP);
  toast("Modèle « " + m.nom + " » enregistré" + (COURANT === DEFAUT ? " : il sert pour les devis" : ""));
  return true;
}
function ouvrirModele(id) {
  if (modifie && !confirm("Les modifications de ce modèle ne sont pas enregistrées. Les abandonner ?")) {
    choixModele.value = COURANT;
    return;
  }
  COURANT = id;
  const m = MODELES.find(x => x.id === id);
  MP = depuisModele(m);
  SEL = null;
  marquerModifie(false);
  dessiner();
  majPanneau();
  majBarre();
  histoDepart();
  history.replaceState(null, "", "?modele=" + (id || "origine"));
}
/** mise en page d'un modèle ; sans en-tête enregistré, celui du modèle d'origine (même rendu) */
function depuisModele(m) {
  const mp = m && m.mp ? cloner(m.mp) : {};
  return mp.entete
    ? mp
    : Object.assign(modeleDepuisActuel(), mp.tableau ? { tableau: mp.tableau } : {}, mp.pages ? { pages: mp.pages } : {});
}
choixModele.addEventListener("change", () => ouvrirModele(choixModele.value));
document.getElementById("b-annuler").addEventListener("click", () => allerHisto(-1));
document.getElementById("b-retablir").addEventListener("click", () => allerHisto(1));
document.getElementById("b-enregistrer").addEventListener("click", () => enregistrer().catch(e => toast(e.message, true)));
document.getElementById("b-defaut").addEventListener("click", async () => {
  try {
    if (modifie) {
      if (!confirm("Enregistrer d'abord les modifications de ce modèle ?")) return;
      if (!(await enregistrer())) return;
    }
    await api("PUT", "/api/parametres", { devis: { mise_en_page_defaut: COURANT } });
    DEFAUT = COURANT;
    if (!FACT_CHOISI) DEFAUT_FACT = COURANT; // (factures sans modèle à elles : elles suivent les devis)
    majBarre();
    toast("Les devis utilisent maintenant : " + nomModele(COURANT));
  } catch (e) {
    toast(e.message, true);
  }
});
document.getElementById("b-defaut-fact").addEventListener("click", async () => {
  try {
    if (modifie) {
      if (!confirm("Enregistrer d'abord les modifications de ce modèle ?")) return;
      if (!(await enregistrer())) return;
    }
    await api("PUT", "/api/parametres", { devis: { mise_en_page_facture: COURANT } });
    DEFAUT_FACT = COURANT;
    FACT_CHOISI = true;
    majBarre();
    toast("Les factures utilisent maintenant : " + nomModele(COURANT));
  } catch (e) {
    toast(e.message, true);
  }
});
document.getElementById("choix-doc").addEventListener("change", async e => {
  SORTE_DOC = e.target.value;
  const u = new URL(location.href);
  if (SORTE_DOC === "facture") u.searchParams.set("doc", "facture");
  else u.searchParams.delete("doc");
  history.replaceState(null, "", u.toString());
  try {
    await chargerR();
    dessiner();
    majPanneau();
  } catch (er) {
    toast(er.message, true);
  }
});
document.getElementById("b-apercu").addEventListener("click", async () => {
  try {
    if (modifie && !(await enregistrer())) return;
    if (LIBRE) {
      if (!LIBRE_ID && !(await enregistrer())) return;
      window.open("/impression.html?libre=1&modele=" + LIBRE_ID, "_blank");
      return;
    }
    const d = await documentMontre();
    if (d) window.open("/impression.html?id=" + d.id + "&modele=" + (COURANT || "origine"), "_blank");
    else toast(SORTE_DOC === "facture" ? "Aucune facture pour l'aperçu" : "Aucun devis pour l'aperçu", true);
  } catch (e) {
    toast(e.message, true);
  }
});
/** fin du panneau : renommer, supprimer ce modèle */
function blocModele() {
  const bloc = hh("div", {}, hh("h2", {}, "Ce modèle : " + nomModele(COURANT)));
  if (!COURANT) {
    bloc.append(
      hh(
        "p",
        { class: "aide" },
        "Le modèle d'origine (votre mise en page Batifree) reste toujours disponible et ne se modifie pas. Vos changements s'enregistrent comme un nouveau modèle."
      )
    );
    return bloc;
  }
  bloc.append(
    hh(
      "div",
      { class: "ligne", style: "flex-wrap:wrap" },
      hh(
        "button",
        {
          class: "btn",
          onclick: async () => {
            const m = MODELES.find(x => x.id === COURANT);
            const nom = prompt("Nouveau nom du modèle :", m.nom);
            if (!nom || !nom.trim()) return;
            m.nom = nom.trim();
            try {
              await sauverModeles();
              majBarre();
              majPanneau();
            } catch (e) {
              toast(e.message, true);
            }
          },
        },
        "Renommer"
      ),
      hh("button", { class: "btn", onclick: () => enregistrerSous().catch(e => toast(e.message, true)) }, "Dupliquer"),
      hh(
        "button",
        {
          class: "btn",
          onclick: async () => {
            if (
              !confirm(
                `Supprimer le modèle « ${nomModele(COURANT)} » ?` +
                  (COURANT === DEFAUT || COURANT === DEFAUT_FACT ? "\nLes documents qui l'utilisent reprendront le modèle d'origine." : "")
              )
            )
              return;
            MODELES = MODELES.filter(x => x.id !== COURANT);
            try {
              await sauverModeles(
                Object.assign(
                  {},
                  COURANT === DEFAUT ? { mise_en_page_defaut: "" } : {},
                  COURANT === DEFAUT_FACT ? { mise_en_page_facture: "" } : {}
                )
              );
              if (COURANT === DEFAUT) DEFAUT = "";
              if (COURANT === DEFAUT_FACT) DEFAUT_FACT = "";
              marquerModifie(false);
              ouvrirModele("");
              toast("Modèle supprimé");
            } catch (e) {
              toast(e.message, true);
            }
          },
        },
        "Supprimer"
      )
    )
  );
  return bloc;
}

/** ouverture d'un document libre (ou d'un nouveau) */
async function demarrerLibre() {
  document.body.classList.add("mode-libre");
  ["choix-modele", "choix-doc", "b-defaut", "b-defaut-fact"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = "none";
  });
  document.querySelector(".barre h1").textContent = "Document libre";
  document.getElementById("b-apercu").title =
    "Enregistre, puis montre le document (sans client ; on choisit le client, le devis ou la facture depuis le catalogue)";
  document.getElementById("b-enregistrer").textContent = "Enregistrer";
  if (LIBRE_ID) {
    const m = await api("GET", "/api/documents-libres/" + LIBRE_ID);
    LIBRE_NOM = m.nom || "Document";
    MP = m.mp && m.mp.entete ? m.mp : modeleLibreDepart();
  } else MP = modeleLibreDepart();
  document.title = LIBRE_NOM + " — DF artisan";
  dessiner();
  majPanneau();
  histoDepart();
  if (!LIBRE_ID) marquerModifie();
}
/* ---------- démarrage ---------- */
(async () => {
  try {
    PARAMS = await api("GET", "/api/parametres");
    document.getElementById("choix-doc").value = SORTE_DOC;
    await chargerR();
    try {
      await document.fonts.ready;
    } catch (e) {
      /* */
    }
    calculerEchelle();
    // proportions du logo (pour mesurer le modèle d'origine avant que l'image soit affichée)
    const logo = (R.entreprise || {}).logo;
    if (logo)
      await new Promise(res => {
        const i = new Image();
        i.onload = () => {
          LOGO_RATIO = i.naturalHeight / i.naturalWidth;
          res();
        };
        i.onerror = res;
        i.src = logo;
      });
    if (LIBRE) {
      await demarrerLibre();
      return;
    }
    const dv = PARAMS.devis || {};
    MODELES = Array.isArray(dv.modeles_mise_en_page) ? dv.modeles_mise_en_page.filter(m => m && m.id) : [];
    DEFAUT = MODELES.some(m => m.id === dv.mise_en_page_defaut) ? dv.mise_en_page_defaut : "";
    FACT_CHOISI = !(dv.mise_en_page_facture === undefined || dv.mise_en_page_facture === null);
    DEFAUT_FACT = !FACT_CHOISI ? DEFAUT : MODELES.some(m => m.id === dv.mise_en_page_facture) ? dv.mise_en_page_facture : "";
    const demande = new URLSearchParams(location.search).get("modele");
    const id = demande === "origine" ? "" : MODELES.some(m => m.id === demande) ? demande : SORTE_DOC === "facture" ? DEFAUT_FACT : DEFAUT;
    COURANT = id;
    const m = MODELES.find(x => x.id === id);
    MP = depuisModele(m);
    dessiner();
    majPanneau();
    majBarre();
    histoDepart();
    // ?zone=mentions : la zone demandée est choisie et montrée (ex. depuis les Paramètres)
    const zoneDemandee = new URLSearchParams(location.search).get("zone");
    if (zoneDemandee && trouver(zoneDemandee)) {
      selectionner(zoneDemandee);
      const c = echelle.querySelector(`.ed-cadre[data-id="${zoneDemandee}"]`);
      if (c) c.scrollIntoView({ block: "center" });
    }
  } catch (e) {
    toast("Impossible d'ouvrir l'éditeur : " + e.message, true);
    console.error(e);
  }
})();
