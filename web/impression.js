"use strict";
/* Mise en page d'impression d'un devis (fichier impression.html?id=...) */

function h(tag, attrs, ...enfants) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") el.className = v;
    else el.setAttribute(k, v);
  }
  for (const e of enfants.flat()) {
    if (e === null || e === undefined || e === false || e === "") continue;
    el.append(e instanceof Node ? e : document.createTextNode(String(e)));
  }
  return el;
}

const nb = (x, dec = 2) => Number(x || 0).toLocaleString("fr-FR", { minimumFractionDigits: dec, maximumFractionDigits: dec });
const eur = x => nb(x) + " €";
const taux = t => String(Number(t)).replace(".", ",");
function dateFr(iso) {
  if (!iso) return "";
  const [a, m, j] = iso.slice(0, 10).split("-");
  return `${j}/${m}/${a}`;
}

/** **gras** dans une ligne de texte */
function echapperHtml(t) {
  return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
/* marques de mise en forme : **gras** [u]souligné[/u] [i]italique[/i] [couleur=#…]…[/couleur] [grand]…[/grand] */
const RE_MARQUE = /(\*\*|\[\/?(?:u|i|grand|petit)\]|\[couleur=#[0-9a-fA-F]{3,6}\]|\[\/couleur\]|\[taille=\d{2,3}\]|\[\/taille\])/;
function ligneMarquageVersHtml(ligne) {
  ligne = String(ligne).replace(/^\[(centre|droite)\]/, "");
  const pile = [];
  let out = "";
  const ouvre = {
    "**": "<b>",
    "[u]": "<u>",
    "[i]": "<i>",
    "[grand]": '<span style="font-size:1.25em">',
    "[petit]": '<span style="font-size:0.85em">',
  };
  const ferme = {
    "**": "</b>",
    "[u]": "</u>",
    "[i]": "</i>",
    "[grand]": "</span>",
    "[petit]": "</span>",
    couleur: "</span>",
    taille: "</span>",
  };
  for (const m of String(ligne).split(RE_MARQUE)) {
    if (!m) continue;
    if (m === "**") {
      if (pile.includes("**")) {
        while (pile.length) {
          const t = pile.pop();
          out += ferme[t];
          if (t === "**") break;
        }
      } else {
        pile.push("**");
        out += ouvre["**"];
      }
    } else if (/^\[(u|i|grand|petit)\]$/.test(m)) {
      pile.push(m);
      out += ouvre[m];
    } else if (/^\[\/(u|i|grand|petit)\]$/.test(m)) {
      const t = "[" + m.slice(2);
      if (pile.includes(t))
        while (pile.length) {
          const x = pile.pop();
          out += ferme[x];
          if (x === t) break;
        }
    } else if (m.startsWith("[couleur=")) {
      pile.push("couleur");
      out += `<span style="color:${m.slice(9, -1)}">`;
    } else if (m.startsWith("[taille=")) {
      pile.push("taille");
      out += `<span style="font-size:${Number(m.slice(8, -1)) / 100}em">`;
    } else if (m === "[/taille]") {
      if (pile.includes("taille"))
        while (pile.length) {
          const x = pile.pop();
          out += ferme[x];
          if (x === "taille") break;
        }
    } else if (m === "[/couleur]") {
      if (pile.includes("couleur"))
        while (pile.length) {
          const x = pile.pop();
          out += ferme[x];
          if (x === "couleur") break;
        }
    } else out += echapperHtml(m);
  }
  while (pile.length) out += ferme[pile.pop()];
  return out;
}
function enLigne(texte) {
  const t = document.createElement("template");
  t.innerHTML = ligneMarquageVersHtml(texte);
  return t.content;
}

/** texte sur plusieurs lignes : « - » ou « • » en début de ligne = puce, ligne vide = espace */
/** [centre] / [droite] en début de ligne -> ["center"|"right"|"", reste] */
function alignementLigne(l) {
  const m = String(l).match(/^\[(centre|droite)\]/);
  return m ? [m[1] === "centre" ? "center" : "right", String(l).slice(m[0].length)] : ["", String(l)];
}
const styleAlign = a => (a ? "text-align:" + a : null);
function texteRiche(texte, classeLigne) {
  const frag = document.createDocumentFragment();
  for (const brute of String(texte || "")
    .replace(/\r/g, "")
    .split("\n")) {
    const [a, ligne] = alignementLigne(brute);
    const m = ligne.match(/^\s*(?:-\s+|[•·\uf0b7]+\s*)(.*)$/);
    if (m) frag.append(h("div", { class: "puce", style: styleAlign(a) }, enLigne(m[1])));
    else if (!ligne.trim()) frag.append(h("div", { class: "vide" }));
    else frag.append(h("div", { class: classeLigne || "", style: styleAlign(a) }, enLigne(ligne)));
  }
  return frag;
}

function paragraphes(texte) {
  // pour les zones de texte du bas : chaque ligne = un paragraphe, « - » = puce
  const frag = document.createDocumentFragment();
  for (const brute of String(texte || "")
    .replace(/\r/g, "")
    .split("\n")) {
    const [a, ligne] = alignementLigne(brute);
    const m = ligne.match(/^\s*(?:-\s+|[•·\uf0b7]+\s*)(.*)$/);
    frag.append(
      m
        ? h("div", { class: "p puce", style: styleAlign(a) }, enLigne(m[1]))
        : h("div", { class: "p", style: styleAlign(a) }, enLigne(ligne))
    );
  }
  return frag;
}

/** facture payée : tampon « PAYÉE le … · par … » et signature (Paramètres > Personnalisation > Factures) */
function tamponPaye(t) {
  if (!t || SANS_PRIX) return null;
  const img = t.signature ? h("img", { class: "signature-img", src: t.signature, alt: "" }) : null;
  return h(
    "div",
    { class: "tampon-zone" },
    h(
      "div",
      { class: "tampon-paye", style: `color:${t.couleur};border-color:${t.couleur}` },
      h("div", { class: "t1" }, t.texte),
      t.details ? h("div", { class: "t2" }, t.details) : null
    ),
    img
  );
}

function nomFichier(d, client) {
  const brut = `${d.date_doc} [${d.numero}] - ${client} - ${d.objet || ""}`;
  return brut
    .replace(/[\\/:*?"<>|]/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/ -$/, "")
    .slice(0, 150);
}

/* Découpe en pages A4 : le tableau est refermé en bas de chaque page et son en-tête répété,
   chaque page porte « Devis: DE… · Page x/n » ; un titre de lot n'est jamais laissé seul en bas de page. */
/* version sans prix (suivi de chantier) : ?sans_prix=1 */
const SANS_PRIX = new URLSearchParams(location.search).get("sans_prix") === "1";
/** ligne du devis -> ligne de la version sans prix (même numéro, description, unité, quantité) */
function versSansPrix(tr) {
  if (tr.classList.contains("sous-total")) return null;
  const td = [...tr.children];
  const lot = tr.classList.contains("lot"),
    texte = tr.classList.contains("texte");
  return h(
    "tr",
    { class: tr.className, style: tr.getAttribute("style") || "" },
    td[0],
    td[1],
    lot || texte ? h("td") : td[2],
    lot ? h("td", { class: "d arial" }, Number(tr.dataset.qte || 1) !== 1 ? nb(Number(tr.dataset.qte)) : "") : texte ? h("td") : td[3],
    h("td")
  );
}

async function paginer(zone, reference, debut, lignes, nouvelleTable, fin) {
  try {
    await document.fonts.ready;
  } catch (e) {
    /* */
  }
  await Promise.all(
    [...document.images].map(i =>
      i.complete
        ? null
        : new Promise(r => {
            i.onload = i.onerror = r;
          })
    )
  );
  const pages = [];
  let contenu = null,
    table = null;
  const nouvellePage = () => {
    contenu = h("div", { class: "contenu" });
    const page = h("div", { class: "page" }, contenu, h("div", { class: "num-page" }));
    zone.append(page);
    pages.push(page);
    table = null;
  };
  const deborde = () => contenu.scrollHeight > contenu.clientHeight + 1;
  nouvellePage();
  debut.forEach(e => contenu.append(e));
  for (const tr of lignes) {
    if (!table) {
      table = nouvelleTable();
      contenu.append(table.t);
    }
    table.tb.append(tr);
    if (!deborde() || table.tb.children.length === 1) continue;
    tr.remove();
    // ne pas laisser un titre de lot seul en bas de page
    const reporter = [];
    while (table.tb.children.length > 1 && table.tb.lastElementChild.classList.contains("lot")) {
      const x = table.tb.lastElementChild;
      x.remove();
      reporter.unshift(x);
    }
    nouvellePage();
    table = nouvelleTable();
    contenu.append(table.t);
    reporter.forEach(x => table.tb.append(x));
    table.tb.append(tr);
  }
  for (const bloc of fin) {
    contenu.append(bloc);
    if (deborde()) {
      bloc.remove();
      nouvellePage();
      contenu.append(bloc);
    }
  }
  // montant trop long pour sa colonne (prix, total, total de lot) : la taille est réduite jusqu'à ce qu'il tienne
  zone.querySelectorAll("table.lignes td.d").forEach(td => {
    let pt = parseFloat(getComputedStyle(td).fontSize) * 0.75; // px -> pt
    while (td.scrollWidth > td.clientWidth + 0.5 && pt > 7) {
      pt -= 0.5;
      td.style.fontSize = pt + "pt";
    }
  });
  // bas de chaque page : rappel du n° et numéro de page (Paramètres > Personnalisation des documents > Pages)
  pages.forEach((p, i) => {
    const morceaux = [
      OPTIONS_PAGES.rappel ? (i === 0 && OPTIONS_PAGES.referencePage1 !== undefined ? OPTIONS_PAGES.referencePage1 : reference) : "",
      OPTIONS_PAGES.pagination ? `Page ${i + 1}/${pages.length}` : "",
    ].filter(Boolean);
    p.querySelector(".num-page").textContent = morceaux.join("  ·  ");
  });
}
const OPTIONS_PAGES = { rappel: true, pagination: true };
/* tableau des lignes (Paramètres > Personnalisation des documents) : colonnes, ordre, traits ; sans réglage = modèle actuel */
const COLONNES_TABLEAU = ["num", "desc", "u", "q", "pu", "tot", "tva", "ttc", "av"]; // (av : % d'avancement, factures de situation)
const COLONNES_DEFAUT = ["num", "desc", "u", "q", "pu", "tot", "tva"]; // le Total TTC par ligne est en option
function ordonnerColonnes(el, opt) {
  let cols = opt && Array.isArray(opt.colonnes) ? opt.colonnes.filter(c => COLONNES_TABLEAU.includes(c)) : null;
  if (!cols || !cols.includes("desc")) cols = COLONNES_DEFAUT;
  if (!el) return el;
  const enfants = [...el.children];
  if (enfants.length !== COLONNES_TABLEAU.length) return el;
  el.replaceChildren(...cols.map(c => enfants[COLONNES_TABLEAU.indexOf(c)]));
  return el;
}
function habillerTableau(t, opt) {
  if (!opt) return;
  if (opt.trait !== undefined && opt.trait !== null && opt.trait !== "") t.style.setProperty("--trait", Number(opt.trait) + "pt");
  if (opt.couleur) t.style.setProperty("--couleur-tableau", opt.couleur);
  if (opt.fond_titres) t.style.setProperty("--fond-titres", opt.fond_titres);
  if (opt.verticales === false) t.classList.add("sans-verticales");
  if (Number(opt.arrondi) > 0) {
    t.classList.add("arrondi");
    t.style.setProperty("--arrondi-tableau", Number(opt.arrondi) + "mm");
  }
  if (opt.separateurs === "trait" || opt.separateurs === "pointille") {
    t.classList.add("avec-separateurs");
    t.style.setProperty(
      "--separateur",
      `0.5pt ${opt.separateurs === "pointille" ? "dotted" : "solid"} ${opt.couleur_separateurs || "#9a9a9a"}`
    );
  }
}
/** cadre d'une zone (trait, couleur, arrondi, fond) ; sans réglage, la zone reste comme le modèle actuel */
function appliquerCadre(el, c, sansMarge) {
  if (!el || !c) return;
  const trait = Number(c.trait) || 0,
    arrondi = Math.max(0, Number(c.arrondi) || 0);
  if (el.classList.contains("cartouche")) {
    // le contour du cartouche est dessiné par-dessus (bande verte de l'objet)
    el.style.setProperty("--cadre-trait", trait ? trait + "pt" : "0");
    el.style.setProperty("--cadre-couleur", c.couleur || "#000");
    el.style.setProperty("--cadre-arrondi", arrondi + "mm");
    el.style.borderRadius = arrondi + "mm";
  } else {
    el.style.border = trait ? `${trait}pt solid ${c.couleur || "#000"}` : "none";
    el.style.borderRadius = arrondi + "mm";
  }
  if (c.fond) el.style.background = c.fond;
  // une zone sans cadre d'origine reçoit un peu de marge intérieure, pour que le texte ne touche pas le trait
  if (!sansMarge && (trait || c.fond)) el.style.padding = "1.6mm 2.4mm";
}

/* ---------- en-tête et pied de page personnalisés (Paramètres > Personnalisation des documents > éditeur) ----------
   mp = { entete: { hauteur, zones: [...] }, pied: { hauteur, zones: [...] } }
   zone = { id, type: logo | emetteur | destinataire | cartouche | mentions | banque | trait | legal | texte,
            x, y, l, h (mm, depuis le coin de la zone), masque, cadre: { trait, couleur, arrondi, fond }, html (texte) } */
const ZONES_DE_BASE = {
  logo: "Logo",
  emetteur: "Coordonnées de l'entreprise",
  destinataire: "Adresse du client",
  cartouche: "N°, date, objet, chantier",
  mentions: "Mentions",
  banque: "Coordonnées bancaires",
  trait: "Trait de séparation",
  legal: "Assurance et mentions légales",
  ligne: "Trait",
};
/** trait ajouté dans l'éditeur : horizontal (largeur l) ou vertical (hauteur h) */
const estLigneH = z => z.type === "trait" || (z.type === "ligne" && !z.vertical);
const estLigneV = z => z.type === "ligne" && !!z.vertical;
/** {{champ}} d'une zone de texte remplacé par sa valeur (devis, client, entreprise…) */
function remplirChamps(html, champs) {
  return String(html || "").replace(/\{\{\s*([a-z_0-9]+)\s*\}\}/gi, (m, k) =>
    champs && champs[k] !== undefined ? echapperHtml(champs[k]).replace(/\n/g, "<br>") : ""
  );
}
/** éléments du modèle actuel rangés par zone (pour les replacer selon la mise en page) */
function piecesDeBase(base) {
  const e = base.entete,
    p = base.pied;
  const petits = [...p.querySelectorAll(":scope > .petit")];
  return {
    logo: e.querySelector(".logo, .nom-texte"),
    emetteur: e.querySelector(".emetteur"),
    destinataire: e.querySelector(".destinataire"),
    cartouche: e.querySelector(".cartouche"),
    mentions: p.querySelector(".mentions"),
    banque: p.querySelector(".banque"),
    trait: p.querySelector(".trait"),
    legal: petits.length ? h("div", { class: "legal" }, petits) : null,
  };
}
function placerZone(el, z) {
  el.style.position = "absolute";
  el.style.left = z.x + "mm";
  el.style.top = z.y + "mm";
  el.style.width = (estLigneV(z) ? 0 : z.l) + "mm";
  if (!estLigneH(z)) el.style.height = z.h + "mm";
  el.style.margin = "0";
  el.dataset.zone = z.id;
  // pas de marge ajoutée : le texte reste à sa place, c'est le cadre qu'on agrandit s'il le touche
  if (z.cadre) appliquerCadre(el, z.cadre, true);
  return el;
}
function appliquerMiseEnPage(base, mp, r) {
  const pieces = piecesDeBase(base);
  const construire = (partie, classe) => {
    const conf = mp[partie] || { hauteur: 0, zones: [] };
    const boite = h("div", { class: classe }, []);
    boite.style.height = (Number(conf.hauteur) || 0) + "mm";
    for (let z of conf.zones || []) {
      if (z.masque) continue;
      let el;
      if (z.type === "texte") {
        el = h("div", { class: "zone-texte" });
        el.innerHTML = remplirChamps(z.html, r.champs);
      } else if (z.type === "ligne") {
        el = h("div", { class: "trait-ajoute" });
        const trait = `${Number(z.epaisseur) || 1}pt solid ${z.couleur || "#000"}`;
        if (z.vertical) el.style.borderLeft = trait;
        else el.style.borderTop = trait;
      } else {
        el = pieces[z.type];
        if (!el) continue;
        pieces[z.type] = null; // chaque zone de base n'est placée qu'une fois
        if (z.type === "logo" && el.tagName === "IMG") {
          el.style.objectFit = "contain";
          el.style.objectPosition = "left top";
        }
        if (z.type === "cartouche") {
          // adresse de chantier sur plusieurs lignes : le cartouche s'agrandit comme dans le modèle actuel
          const n = el.querySelectorAll(".lignes-chantier > div").length;
          if (n > 1) z = Object.assign({}, z, { h: Number(z.h) + 4.3 * (n - 1) });
        }
      }
      boite.append(placerZone(el, z));
    }
    if (conf.cadre) appliquerCadre(boite, conf.cadre, true);
    return boite;
  };
  return { entete: construire("entete", "entete entete-perso"), pied: construire("pied", "pied pied-perso") };
}

/** en-tête et pied de page du modèle actuel (aussi utilisés par l'éditeur de mise en page) */
/** factures et avoirs (v0.7) */
const estFacturation = d => d && (d.type === "facture" || d.type === "avoir");
const libelleDoc = d => (d.type === "avoir" ? "Avoir" : d.type === "facture" ? "Facture" : "Devis");
const numeroDoc = d => (estFacturation(d) && !d.emise_le ? "BROUILLON" : d.numero);
function construireEntetePied(r) {
  const d = r.document,
    E = r.entreprise,
    cl = r.client || {};
  const libelleType = libelleDoc(d),
    fact = estFacturation(d);
  // bande colorée du cartouche : objet ; acompte : le devis ; avoir : la facture corrigée
  // (facture d'acompte : le devis est toujours rappelé, même s'il est resté en brouillon dans DF artisan)
  const bande =
    d.type === "avoir" && d.facture_origine
      ? "Avoir sur la facture: " + d.facture_origine.numero
      : d.genre === "acompte" && d.devis_origine
        ? "Acompte sur le devis: " + d.devis_origine.numero
        : d.genre === "situation" && d.devis_origine
          ? (d.situation_no ? `Situation n° ${d.situation_no} sur le devis: ` : "Situation sur le devis: ") + d.devis_origine.numero
          : "Objet: " + (d.objet || "");
  /* ---- en-tête ---- */
  const legal = [
    ["N° TVA", E.tva_intra],
    ["SIRET", E.siret],
    ["RM", E.rm],
    ["SIREN", E.siren],
  ].filter(x => x[1]);
  const emetteur = h(
    "div",
    { class: "emetteur" },
    h("div", { class: "activite" }, E.activite),
    h("div", { class: "dirigeant" }, E.dirigeant),
    (E.adresse || "").split("\n").map(l => h("div", {}, l)),
    h("div", {}, [E.cp, E.ville].filter(Boolean).join(" ")),
    E.telephone ? h("div", { class: "tel" }, h("b", {}, "Tél: "), E.telephone) : null,
    E.email ? h("div", {}, E.email) : null,
    legal.length
      ? h(
          "div",
          { class: "legal" },
          legal.map(([k, v]) => h("div", {}, h("b", {}, k + ": "), v))
        )
      : null
  );

  const lignesClient = [];
  if (cl.type === "professionnel" && cl.societe && (cl.nom || cl.prenom)) {
    lignesClient.push(h("div", {}, [cl.civilite, cl.nom, cl.prenom].filter(Boolean).join(" ")));
  }
  (cl.adresse || "")
    .split("\n")
    .filter(l => l.trim())
    .forEach(l => lignesClient.push(h("div", {}, l)));
  lignesClient.push(h("div", {}, [cl.cp, cl.ville].filter(Boolean).join(" ")));
  // client professionnel : SIREN et n° TVA affichés automatiquement
  // (affichés même vides, pour voir qu'il manque quelque chose)
  const ident =
    cl.type === "professionnel"
      ? [
          (String(cl.siren || "").replace(/\D/g, "").length === 14 ? "SIRET : " : "SIREN : ") + (cl.siren || "\u00a0".repeat(14)),
          "N° TVA : " + (cl.tva_intra || ""),
        ]
      : [];
  if (ident.length) lignesClient.push(h("div", { class: "ident" }, ident.join("   ·   ")));
  if ((d.interlocuteur || "").trim()) lignesClient.push(h("div", { class: "interlocuteur" }, "Interlocuteur: " + d.interlocuteur.trim()));

  // adresse du chantier : le nom (résidence…) sur la 1re ligne, l'adresse sur la 2e
  let lignesChantier = String(d.chantier_adresse || "")
    .split("\n")
    .map(l => l.trim())
    .filter(Boolean);
  if (lignesChantier.length === 1 && (lignesChantier[0].match(/,/g) || []).length >= 2) {
    const i = lignesChantier[0].indexOf(",");
    lignesChantier = [lignesChantier[0].slice(0, i).trim(), lignesChantier[0].slice(i + 1).trim()];
  }
  lignesChantier = lignesChantier.slice(0, 3);
  const entete = h(
    "div",
    { class: "entete" },
    E.logo ? h("img", { class: "logo", src: E.logo, alt: "" }) : h("div", { class: "nom-texte" }, E.nom_commercial),
    emetteur,
    h(
      "div",
      {
        class:
          "destinataire" +
          (ident.length || (d.interlocuteur || "").trim() ? " avec-ident" : "") +
          (lignesClient.length > 3 ? " serre" : ""),
      },
      h("div", { class: "nom" }, r.client_nom),
      lignesClient
    ),
    h(
      "div",
      { class: "cartouche" + (fact ? " facture" : "") + (d.type === "avoir" ? " avoir" : "") },
      h("div", { class: "numero" }, `${libelleType}: ${numeroDoc(d)}`),
      h("div", { class: "date" }, h("b", {}, "Délivré le:"), dateFr(d.date_doc)),
      d.mention_gratuit && !fact ? h("div", { class: "gratuit" }, "Devis gratuit") : null,
      h("div", { class: "objet" }, bande), // toujours écrit, pour penser à le remplir
      lignesChantier.length
        ? h(
            "div",
            { class: "chantier" },
            h("b", {}, "Adresse du chantier:"),
            h(
              "div",
              { class: "lignes-chantier" },
              lignesChantier.map(l => h("div", {}, l))
            )
          )
        : null
    )
  );
  if (lignesChantier.length > 1) entete.querySelector(".cartouche").style.height = 23.3 + 4.3 * (lignesChantier.length - 1) + "mm";

  /* ---- pied ---- */
  const banque = E.iban ? `Coordonnée bancaire : IBAN: ${E.iban}${E.bic ? " BIC – SWIFT : " + E.bic : ""}` : "";
  const pied = h(
    "div",
    { class: "pied" },
    h(
      "div",
      { class: "mentions" },
      ((fact ? E.mentions_pied_facture : E.mentions_pied) || "")
        .split("\n")
        .filter(l => alignementLigne(l)[1].trim())
        .map(l => h("div", { class: "p", style: styleAlign(alignementLigne(l)[0]) }, enLigne(l)))
    ),
    banque ? h("div", { class: "banque" }, banque) : null,
    h("div", { class: "trait" }),
    E.assurance ? h("div", { class: "petit" }, texteRiche(E.assurance)) : null,
    fact
      ? E.mention_penalites
        ? h("div", { class: "petit" }, texteRiche(E.mention_penalites))
        : null
      : E.mention_avenant
        ? h("div", { class: "petit" }, E.mention_avenant)
        : null,
    E.mention_forme ? h("div", { class: "petit" }, E.mention_forme) : null
  );

  return { entete, pied };
}

async function charger() {
  const id = new URLSearchParams(location.search).get("id");
  const zone = document.getElementById("zone");
  let r;
  try {
    const modele = new URLSearchParams(location.search).get("modele"); // aperçu d'un modèle de mise en page précis
    // (page ouverte par DF artisan pour le PDF, logiciel protégé par mot de passe : laissez-passer dans l'adresse)
    const jeton = new URLSearchParams(location.search).get("jeton");
    const rep = await fetch(
      "/api/documents/" + id + "/rendu" + (modele ? "?modele=" + encodeURIComponent(modele) : ""),
      jeton ? { headers: { "X-Jeton": jeton } } : {}
    );
    r = await rep.json();
    if (!rep.ok) throw new Error(r.erreur || "Erreur");
  } catch (e) {
    zone.append(h("div", { class: "erreur" }, "Impossible d'afficher ce document : " + e.message));
    return;
  }
  const d = r.document,
    E = r.entreprise,
    cl = r.client || {},
    T = d.totaux,
    X = r.textes;
  const libelleType = libelleDoc(d),
    fact = estFacturation(d);
  // page ouverte par DF artisan pour fabriquer le PDF (Edge en arrière-plan) : rien n'est masqué
  const POUR_PDF = new URLSearchParams(location.search).get("pdf") === "1";
  if (fact && !window.EDITEUR_MISE_EN_PAGE && !POUR_PDF) {
    // facture : pas de version sans prix ; une facture validée faite ici ne s'imprime pas directement
    // (le PDF Factur-X est la vraie facture) ; une facture reprise de Batifree s'imprime normalement
    const facturx = d.emise_le && d.origine !== "batifree";
    ["sans-prix"].concat(facturx ? ["imprimer"] : []).forEach(id => {
      const b = document.getElementById(id);
      if (b) b.remove();
    });
    if (facturx) document.body.classList.add("facture-apercu"); // (Ctrl+P : un message à la place de la facture, voir impression.css)
    const info = document.querySelector(".outils span.info");
    if (info)
      info.textContent =
        d.origine === "batifree"
          ? "Facture reprise de Batifree : « Imprimer » ou « Créer le PDF » (sans Factur-X, elle a déjà été envoyée)."
          : d.emise_le
            ? "Aperçu. « Créer le PDF » fait la facture au format Factur-X : c'est ce fichier qu'il faut envoyer au client ou déposer sur la plateforme."
            : "Aperçu du brouillon. La facture reçoit son numéro et son PDF Factur-X une fois validée.";
  }
  document.title = r.nom_fichier || nomFichier(Object.assign({}, d, { numero: numeroDoc(d) }), r.client_nom); // (nom du PDF : modèle des Paramètres)
  // bas de chaque page : « Devis d'origine: DE034 · Facture: FAC012 » (le devis seulement s'il a été envoyé)
  const dvOrig = d.devis_origine && (d.devis_origine.statut !== "brouillon" || d.genre === "acompte") ? d.devis_origine : null;
  const reference = fact
    ? [dvOrig ? "Devis d'origine: " + dvOrig.numero : "", `${libelleType}: ${numeroDoc(d)}`].filter(Boolean).join("  ·  ")
    : `${libelleType}: ${d.numero}`;
  OPTIONS_PAGES.rappel = r.rappel_numero !== false;
  OPTIONS_PAGES.pagination = r.pagination !== false;
  // facture : sur la 1re page, seulement le devis d'origine (le n° de facture est déjà dans l'en-tête)
  OPTIONS_PAGES.referencePage1 = fact ? (dvOrig ? "Devis d'origine: " + dvOrig.numero : "") : undefined;

  /* ---- en-tête (1re page) et pied de page (dernière page) ---- */
  let { entete, pied } = construireEntetePied(r);
  const MP = r.mise_en_page && r.mise_en_page.entete ? r.mise_en_page : null;
  if (MP) ({ entete, pied } = appliquerMiseEnPage({ entete, pied }, MP, r));

  // facture d'acompte : seulement la description et le montant HT (comme vos factures d'acompte)
  let tableauDoc = d.genre === "acompte" ? Object.assign({}, r.tableau || {}, { colonnes: ["desc", "tot"] }) : r.tableau;
  // facture de situation : colonne « Avanc. » (% cumulé) avant le total, qui est la part réalisée
  const situation = d.genre === "situation";
  if (situation) {
    let cols = r.tableau && Array.isArray(r.tableau.colonnes) ? r.tableau.colonnes.filter(c => COLONNES_TABLEAU.includes(c)) : null;
    if (!cols || !cols.includes("desc")) cols = COLONNES_DEFAUT.slice();
    cols = cols.filter(c => c !== "av");
    const k = cols.indexOf("tot");
    cols.splice(k >= 0 ? k : cols.length, 0, "av");
    tableauDoc = Object.assign({}, r.tableau || {}, { colonnes: cols });
  }
  /* ---- lignes (lots, tâches, options) ---- */
  const corps = h("tbody");
  const vide = () => [h("td"), h("td"), h("td"), h("td"), h("td"), h("td"), h("td")]; // (U, Qté, P.U., total, TVA, TTC, avancement)
  const L = d.lignes;
  // retrait sous les lots : les titres de sous-lots seulement (les ouvrages restent alignés à gauche), sauf réglage
  const retrait = l => "padding-left:" + (0.2 + (l.type === "lot" || r.retrait_lots ? (l.niveau || 0) * 4 : 0)) + "mm";
  document.documentElement.style.setProperty("--taille-desc", (Number(r.taille_lignes) || 11) + "pt");
  document.documentElement.style.setProperty("--espace-lignes", (r.espace_lignes === undefined ? 1.2 : Number(r.espace_lignes)) + "mm");
  // couleurs des lots et sous-lots (Paramètres > Devis), comme les devis Batifree
  const couleurs = r.couleurs_lots || [];
  const tailles = r.tailles_lots || [];
  const couleurLot = l => {
    const n = l.niveau || 0,
      c = couleurs[Math.min(n, couleurs.length - 1)],
      t = Number(tailles[Math.min(n, tailles.length - 1)]);
    return (c ? "--couleur-lot:" + c + ";" : "") + (t > 0 ? "--taille-lot:" + t + "pt" : "");
  };
  // sous-totaux : une ligne « Total … » à la fin de chaque lot
  const pileLots = [];
  const fermerLots = jusqua => {
    while (pileLots.length && (L[pileLots[pileLots.length - 1]].niveau || 0) >= jusqua) {
      const k = pileLots.pop(),
        lot = L[k];
      const st = T.totaux_lots[k];
      const q0 = (T.quantites_lots || {})[k] ?? 1;
      if (!st && q0 !== 0) continue;
      const opt = T.options[k];
      const q = (T.quantites_lots || {})[k] ?? 1;
      corps.append(
        h(
          "tr",
          { class: "sous-total" + (opt ? " option" : ""), style: couleurLot(lot) },
          h("td"),
          h(
            "td",
            { class: "desc", style: retrait(lot) },
            (opt ? "Total de l'option " : "Total ") +
              lot.designation
                .replace(/\*\*|\[\/?(u|i|grand|petit)\]|\[couleur=#[0-9a-f]+\]|\[\/couleur\]|\[taille=\d+\]|\[\/taille\]/gi, "")
                .split("\n")[0] +
              (q0 === 0 ? " (non compté)" : "")
          ),
          // lot en plusieurs exemplaires : quantité et montant pour un, comme Batifree
          h("td"),
          q !== 1 ? h("td", { class: "d arial" }, nb(q)) : h("td"),
          q !== 1 ? h("td", { class: "d" }, nb((T.totaux_lots_unitaires || {})[k])) : h("td"),
          h("td", { class: "d arial" }, nb(st)),
          h("td"),
          h("td", { class: "d arial" }, (T.totaux_lots_ttc || {})[k] !== undefined ? nb(T.totaux_lots_ttc[k]) : ""),
          h("td")
        )
      );
    }
  };
  L.forEach((l, i) => {
    fermerLots(l.niveau || 0);
    const opt = T.options[i];
    const num = T.numeros[i] || "";
    if (l.type === "lot") {
      corps.append(
        h(
          "tr",
          { class: "lot" + (opt ? " option" : ""), style: couleurLot(l), "data-qte": (T.quantites_lots || {})[i] ?? 1 },
          h("td", { class: "arial" + (num.split(".").length > 3 ? " num-long" : "") }, num),
          h(
            "td",
            { class: "desc", style: retrait(l) },
            enLigne(l.designation),
            l.option ? h("div", { class: "mention-option" }, "Option : non comptée dans le total du devis") : null
          ),
          ...vide()
        )
      );
      pileLots.push(i);
      return;
    }
    if (l.type === "texte") {
      corps.append(
        h("tr", { class: "texte" }, h("td", {}), h("td", { class: "desc", style: retrait(l) }, texteRiche(l.designation)), ...vide())
      );
      return;
    }
    const av = l.avancement === null || l.avancement === undefined || l.avancement === "" ? null : Number(l.avancement);
    const total =
      Math.round(
        Number(
          (
            (av === null ? Number(l.quantite) : Math.round(((Number(l.quantite) * av) / 100) * 10000) / 10000) *
            Number(l.prix_unitaire) *
            100
          ).toFixed(6)
        )
      ) / 100;
    corps.append(
      h(
        "tr",
        { class: (opt ? "option" : "") + (l.type === "tache" && r.premiere_ligne_gras ? " ouvrage-gras" : "") },
        h("td", { class: "arial" + (num.split(".").length > 3 ? " num-long" : "") }, num),
        h(
          "td",
          { class: "desc", style: retrait(l) },
          texteRiche(l.designation),
          l.option ? h("div", { class: "mention-option" }, "En option : non comptée dans le total du devis") : null
        ),
        h("td", { class: "u arial" }, l.unite),
        h("td", { class: "d arial" }, nb(l.quantite)),
        h("td", { class: "d" }, nb(l.prix_unitaire)),
        h("td", { class: "d arial" }, nb(total)),
        h("td", { class: "d" }, d.autoliquidation ? "0" : taux(l.tva)),
        // total TTC de la ligne (colonne au choix dans les Paramètres)
        h("td", { class: "d arial" }, nb(d.autoliquidation ? total : Math.round(total * (100 + Number(l.tva || 0))) / 100)),
        h("td", { class: "d arial" }, av === null ? "" : nb(Math.round(av * 100) / 100, Math.round(av * 100) % 100 ? 2 : 0) + " %")
      )
    );
  });
  fermerLots(0);
  const nouvelleTable = () => {
    const tb = h("tbody");
    if (SANS_PRIX) {
      const t = h(
        "table",
        { class: "lignes" },
        h(
          "colgroup",
          {},
          h("col", { class: "c-num" }),
          h("col", {}),
          h("col", { class: "c-u" }),
          h("col", { class: "c-q" }),
          h("col", { class: "c-notes" })
        ),
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            h("th", {}, "N°"),
            h("th", {}, "Description"),
            h("th", { class: "u" }, "U"),
            h("th", { class: "d" }, "Qté"),
            h("th", {}, "Notes")
          )
        ),
        tb
      );
      habillerTableau(t, r.tableau);
      return { tb, t };
    }
    const t = h(
      "table",
      { class: "lignes" },
      h(
        "colgroup",
        {},
        h("col", { class: "c-num" }),
        h("col", {}),
        h("col", { class: "c-u" }),
        h("col", { class: "c-q" }),
        h("col", { class: "c-pu" }),
        h("col", { class: "c-tot" }),
        h("col", { class: "c-tva" }),
        h("col", { class: "c-tot" }),
        h("col", { class: "c-av" })
      ),
      h(
        "thead",
        {},
        h(
          "tr",
          {},
          h("th", {}, "N°"),
          h("th", {}, "Description"),
          h("th", { class: "u" }, "U"),
          h("th", { class: "d" }, "Qté"),
          h("th", { class: "d" }, "P.U.HT"),
          h("th", { class: "d" }, situation ? "Réalisé HT" : "Total HT"),
          h("th", { class: "d" }, "TVA"),
          h("th", { class: "d" }, "Total TTC"),
          h("th", { class: "d" }, "Avanc.")
        )
      ),
      tb
    );
    habillerTableau(t, r.tableau);
    ordonnerColonnes(t.querySelector("colgroup"), tableauDoc);
    ordonnerColonnes(t.querySelector("thead tr"), tableauDoc);
    if (d.genre === "acompte") {
      t.classList.add("acompte");
      t.querySelectorAll("thead th").forEach(th => {
        if (th.textContent === "Total HT") th.textContent = "Montant HT";
      });
    }
    return { t, tb };
  };

  /* ---- totaux ---- */
  const lignesTva = T.detail_tva.length ? T.detail_tva : [{ taux: 20, base: 0, montant: 0 }];
  const recap = h(
    "div",
    { class: "recap" },
    h(
      "table",
      { class: "tva" },
      h("colgroup", {}, h("col", { style: "width:25.4mm" }), h("col", { style: "width:25.1mm" }), h("col", { style: "width:26.3mm" })),
      h("thead", {}, h("tr", {}, h("th", {}, "Taux TVA"), h("th", {}, "Base"), h("th", {}, "Montant"))),
      h(
        "tbody",
        {},
        lignesTva.map(v =>
          h(
            "tr",
            {},
            h("td", {}, d.autoliquidation ? "Autoliquidation" : `Tva à ${taux(v.taux)} %`),
            h("td", {}, nb(v.base)),
            h("td", {}, nb(v.montant))
          )
        )
      )
    ),
    h(
      "table",
      { class: "totaux" },
      h(
        "tbody",
        {},
        // postes (+/-) : remise, plus-value, arrondi… entre le total HT des lignes et le total HT net
        (T.postes || []).length
          ? [
              h("tr", {}, h("td", {}, "Total H.T."), h("td", {}, eur(T.total_lignes_ht))),
              ...T.postes.map(p =>
                h(
                  "tr",
                  { class: "poste" },
                  h("td", {}, (p.designation || "Poste") + (p.mode === "pct" ? ` (${taux(p.pct)} %)` : "")),
                  h("td", {}, eur(p.montant))
                )
              ),
              h("tr", {}, h("td", {}, "Total H.T. net"), h("td", {}, eur(T.total_ht))),
            ]
          : h("tr", {}, h("td", {}, "Total H.T."), h("td", {}, eur(T.total_ht))),
        h("tr", {}, h("td", {}, "TVA"), h("td", {}, eur(T.total_tva))),
        h("tr", {}, h("td", {}, "Total T.T.C."), h("td", {}, eur(T.total_ttc)))
      )
    )
  );
  const nbTotaux = 3 + ((T.postes || []).length ? T.postes.length + 1 : 0);
  recap.style.height = Math.max(lignesTva.length + 1, nbTotaux) * 6.35 + 3 + "mm";
  if (T.total_options_ht) {
    recap.append(h("div", { class: "note-options" }, `Options non comprises dans le total : ${eur(T.total_options_ht)} HT`));
    recap.style.height = Math.max(lignesTva.length + 1, nbTotaux) * 6.35 + 8 + "mm";
  }

  // facture d'acompte : où en est le devis (montant total, acomptes, reste à facturer), comme sur vos factures Batifree
  const A = d.acompte_resume;
  const resumeAcompte =
    fact && A
      ? h(
          "table",
          { class: "resume-acompte" },
          h(
            "tbody",
            {},
            h("tr", {}, h("td", {}, `Montant total des travaux ${A.ht ? "HT" : "TTC"}:`), h("td", {}, eur(A.total))),
            A.precedents
              ? h(
                  "tr",
                  {},
                  h(
                    "td",
                    {},
                    `Acompte${A.precedentes.length > 1 ? "s" : ""} déjà facturé${A.precedentes.length > 1 ? "s" : ""} (${A.precedentes.join(", ")}):`
                  ),
                  h("td", {}, eur(A.precedents))
                )
              : null,
            h("tr", {}, h("td", {}, `Cet acompte ${A.ht ? "HT" : "TTC"}:`), h("td", {}, eur(A.acompte))),
            h("tr", {}, h("td", {}, `Reste ${A.ht ? "HT" : "TTC"} à facturer:`), h("td", {}, eur(A.reste)))
          )
        )
      : null;
  // facture finale (ou situation) : montant total des travaux, acomptes déjà facturés, reste à payer
  const S = d.solde_resume;
  // libellé sur deux lignes : « Acompte (FAC223) TTC: » puis, en petit, « du 12/09/2026 »
  const libelle2 = (lib, dates) =>
    h("td", {}, lib, dates && dates.length ? h("div", { class: "sous-libelle" }, "du " + dates.map(dateFr).join(", ")) : null);
  const resumeSolde =
    fact && S && !A
      ? h(
          "table",
          { class: "resume-acompte" },
          h(
            "tbody",
            {},
            h("tr", {}, h("td", {}, `Montant total des travaux ${S.ht ? "HT" : "TTC"}:`), h("td", {}, eur(S.total))),
            S.acomptes || !S.situations
              ? h(
                  "tr",
                  {},
                  libelle2(
                    `${S.situations ? "Reste de l'acompte" : "Acompte"}${S.noms.length > 1 ? "s" : ""}${S.noms.length ? " (" + S.noms.join(", ") + ")" : ""} ${S.ht ? "HT" : "TTC"}:`,
                    S.dates
                  ),
                  h("td", {}, eur(S.acomptes))
                )
              : null,
            S.situations
              ? h(
                  "tr",
                  {},
                  libelle2(
                    `Situation${(S.noms_situations || []).length > 1 ? "s" : ""}${(S.noms_situations || []).length ? " (" + S.noms_situations.join(", ") + ")" : ""} ${S.ht ? "HT" : "TTC"}:`,
                    S.dates_situations
                  ),
                  h("td", {}, eur(S.situations))
                )
              : null,
            // (montant de cette facture, puis ce qui reste à payer après elle)
            h("tr", {}, h("td", {}, `Cette facture ${S.ht ? "HT" : "TTC"}:`), h("td", {}, eur(S.ici ?? S.reste))),
            h("tr", {}, h("td", {}, `Reste ${S.ht ? "HT" : "TTC"} à payer:`), h("td", {}, eur(S.ici === undefined ? 0 : S.reste)))
          )
        )
      : null;
  // facture de situation : les lignes de votre conclusion Batifree « Situation », sur une seule colonne en TTC (en HT en
  // autoliquidation) ; en soustraction : le montant total, chaque acompte et situation déjà facturés (la date en 2e ligne),
  // la facture actuelle, et ce qui reste à facturer
  const SI = d.situation_resume;
  const ligneSit = (lib, v, sous) =>
    h(
      "tr",
      {},
      h("td", {}, lib + (SI.ht_seul ? " HT:" : " TTC:"), sous ? h("div", { class: "sous-libelle" }, sous) : null),
      h("td", {}, eur(Array.isArray(v) ? v[SI.ht_seul ? 0 : 1] : v))
    );
  const resumeSituation =
    fact && SI
      ? h(
          "table",
          { class: "resume-acompte resume-situation" },
          h(
            "tbody",
            {},
            ligneSit("Montant total des travaux", SI.marche),
            (SI.deja_detail || []).map(x =>
              ligneSit(
                x.sorte === "acompte" ? `Acompte (${x.numero})` : `Situation n° ${x.n} (${x.numero})`,
                x.montant,
                "du " + dateFr(x.date)
              )
            ),
            ligneSit("Facture actuelle", SI.ici, `situation n° ${SI.numero} · travaux réalisés à ${nb(SI.pct, SI.pct % 1 ? 2 : 0)} %`),
            ligneSit("Reste à facturer", SI.reste)
          )
        )
      : null;
  const encadreTva = X.tva_reduite
    ? h(
        "div",
        { class: "encadre-tva" + (fact ? " a-droite" : "") },
        X.titre_tva_reduite ? h("div", { class: "titre" }, X.titre_tva_reduite) : null,
        paragraphes(X.tva_reduite)
      )
    : null;
  // facture : deux colonnes sous le tableau des lignes (comme vos factures Batifree) ; à gauche le détail de la TVA,
  // le récapitulatif et la conclusion ; à droite les totaux et l'encadré TVA réduite — sans vide entre la TVA et la conclusion
  const bas = fact
    ? h(
        "div",
        { class: "bas bas-facture" },
        h(
          "div",
          { class: "gauche" },
          recap.querySelector("table.tva"),
          resumeAcompte,
          resumeSolde,
          resumeSituation,
          h(
            "div",
            { class: "conditions" },
            X.autoliquidation ? h("div", { class: "autoliq" }, paragraphes(X.autoliquidation)) : null,
            paragraphes(X.texte_conditions)
          ),
          X.texte_libre ? h("div", { class: "texte-libre" }, paragraphes(X.texte_libre)) : null
        ),
        h("div", { class: "droite" }, recap.querySelector("table.totaux"), recap.querySelector(".note-options"), encadreTva),
        // tampon « Payée » : dans l'espace libre entre les tableaux de gauche et les totaux (placé après la mise en page)
        tamponPaye(r.tampon)
      )
    : h(
        "div",
        { class: "bas" },
        h(
          "div",
          { class: "gauche" },
          resumeAcompte,
          h(
            "div",
            { class: "conditions" },
            X.autoliquidation ? h("div", { class: "autoliq" }, paragraphes(X.autoliquidation)) : null,
            paragraphes(X.texte_conditions)
          ),
          X.texte_libre ? h("div", { class: "texte-libre" }, paragraphes(X.texte_libre)) : null
        ),
        h(
          "div",
          { class: "signature" },
          texteRiche(r.texte_signature || `Date, "Bon pour accord" et signature pour valider le ${libelleType.toLowerCase()}:`)
        )
      );

  const note = h("div", { class: "note-rouge" });
  note.innerHTML = X.note_entete || "";
  if (SANS_PRIX) {
    document.body.classList.add("sans-prix");
    document.title = document.title.replace(/\.pdf$/, "") + " - suivi de chantier";
    await paginer(
      zone,
      `${reference}  ·  suivi de chantier`,
      [entete, h("div", { class: "mention-suivi" }, "Suivi de chantier — document sans prix"), note],
      [...corps.children].map(versSansPrix).filter(Boolean),
      nouvelleTable,
      []
    );
    return;
  }
  // cadres réglés dans Paramètres > Personnalisation des documents
  const CAD = r.cadres || {};
  if (!MP) {
    // (en-tête personnalisé : chaque zone a son propre cadre, réglé dans l'éditeur)
    appliquerCadre(entete.querySelector(".emetteur"), CAD.emetteur);
    appliquerCadre(entete.querySelector(".destinataire"), CAD.destinataire, true);
    appliquerCadre(entete.querySelector(".cartouche"), CAD.cartouche, true);
  }
  appliquerCadre(note, CAD.intro);
  appliquerCadre(bas.querySelector(".conditions"), fact && CAD.conclusion_facture ? CAD.conclusion_facture : CAD.conclusion);
  appliquerCadre(bas.querySelector(".texte-libre"), CAD.texte_libre);
  appliquerCadre(bas.querySelector(".signature"), CAD.signature, true);
  appliquerCadre(encadreTva, CAD.tva_reduite, true);
  if (!MP) appliquerCadre(pied, CAD.pied);
  await paginer(
    zone,
    reference,
    [entete, note],
    [...corps.children].map(tr => ordonnerColonnes(tr, tableauDoc)),
    nouvelleTable,
    (fact ? [bas, pied] : [recap, encadreTva, bas, pied]).filter(Boolean)
  );
  // tampon « Payée » : à droite des tableaux de gauche (TVA, récapitulatif), sous le niveau des totaux ; il ne prend pas de place
  zone.querySelectorAll(".bas-facture > .tampon-zone").forEach(t => {
    const bas = t.parentElement,
      mm = 3.7795;
    const gauches = [...bas.querySelectorAll(".gauche table")];
    const tot = bas.querySelector("table.totaux"),
      tva = bas.querySelector("table.tva");
    const bord = gauches.length
      ? Math.max(...gauches.map(x => x.offsetLeft + x.offsetWidth))
      : tot
        ? tot.offsetLeft - t.offsetWidth - 4 * mm
        : 0;
    const haut = Math.max(tva ? tva.offsetTop + tva.offsetHeight : 0, tot ? tot.offsetTop + tot.offsetHeight : 0) + 2 * mm;
    // encadré à droite (TVA réduite) sous les totaux : le tampon reste à sa gauche
    const enc = bas.querySelector(".droite .encadre-tva");
    const limite = (enc && enc.offsetTop < haut + t.offsetHeight ? enc.offsetLeft - 2 * mm : bas.clientWidth) - t.offsetWidth;
    t.style.left = Math.max(0, Math.min(bord + 5 * mm, limite)) + "px";
    t.style.top = haut + "px";
  });
  // textes du bas de page : remontés juste sous la conclusion (Paramètres > Devis) — par défaut quand ils sont
  // sur une 2e page (ou plus), pour ne pas laisser une page presque vide avec les mentions tout en bas
  if (pied && pied.closest) {
    const mode = r.bas_sous_conclusion || "auto";
    const pagesDoc = [...zone.querySelectorAll(".page")],
      ip = pagesDoc.indexOf(pied.closest(".page"));
    if (mode === "toujours" || (mode === "auto" && ip > 0)) pied.style.marginTop = "6mm";
  }

  // feuille d'information TVA réduite en dernière page
  if (X.tva_reduite && r.annexe_tva_reduite) {
    try {
      // texte personnalisé dans les Paramètres, sinon la feuille d'origine
      const rep = r.annexe_html ? null : await fetch("annexe-tva-reduite.html");
      if (r.annexe_html || rep.ok) {
        const corpsAnnexe = h("div", { class: "corps" });
        corpsAnnexe.innerHTML = r.annexe_html || (await rep.text());
        const titre = corpsAnnexe.querySelector("h1");
        zone.append(
          h(
            "div",
            { class: "page annexe" },
            h(
              "div",
              { class: "contenu" },
              h("div", { class: "haut" }, E.logo ? h("img", { class: "logo-annexe", src: E.logo, alt: "" }) : null, titre),
              corpsAnnexe,
              h("div", { class: "ref-doc" }, reference)
            )
          )
        );
        // feuille trop longue pour une page (texte ajouté dans les Paramètres) : le texte est un peu réduit
        const cont = corpsAnnexe.parentNode;
        let pt = 11;
        while (cont.scrollHeight > cont.clientHeight + 1 && pt > 8) {
          pt -= 0.5;
          corpsAnnexe.style.fontSize = pt + "pt";
          corpsAnnexe.style.lineHeight = pt * 0.4636 + "mm";
        }
      }
    } catch (e) {
      console.error(e);
    }
  }
  // facture pas encore validée : « BROUILLON » en travers de chaque page ; profil d'essai : « ESSAI »
  const filigrane = r.essai ? "ESSAI" : fact && !d.emise_le ? "BROUILLON" : "";
  if (filigrane) zone.querySelectorAll(".page").forEach(p => p.append(h("div", { class: "filigrane" }, filigrane)));
}

/* ---------- document libre (attestation, formulaire…) : ?libre=1&modele=…&client=…&devis=…&facture=… ---------- */
const LIBRE_IMP = new URLSearchParams(location.search).get("libre");
function choixLibre() {
  const q = new URLSearchParams(location.search),
    out = {};
  ["modele", "client", "devis", "facture"].forEach(k => {
    if (q.get(k)) out[k] = q.get(k);
  });
  return out;
}
async function chargerLibre() {
  const zone = document.getElementById("zone");
  let r;
  try {
    const jeton = new URLSearchParams(location.search).get("jeton");
    const rep = await fetch(
      "/api/documents-libres/rendu?" + new URLSearchParams(choixLibre()).toString(),
      jeton ? { headers: { "X-Jeton": jeton } } : {}
    );
    r = await rep.json();
    if (!rep.ok) throw new Error(r.erreur || "Erreur");
  } catch (e) {
    zone.append(h("div", { class: "erreur" }, "Impossible d'afficher ce document : " + e.message));
    return;
  }
  document.title = r.nom_fichier || (r.libre || {}).nom || "Document";
  ["sans-prix"].forEach(id => {
    const b = document.getElementById(id);
    if (b) b.remove();
  });
  const info = document.querySelector(".outils span.info");
  if (info)
    info.textContent =
      (r.libre || {}).nom + (r.client_nom ? " · " + r.client_nom : "") + (r.document && r.document.numero ? " · " + r.document.numero : "");
  const mp = (r.libre || {}).mp || {};
  const corpsHtml = remplirChamps((mp.corps || {}).html || "", r.champs);
  try {
    await document.fonts.ready;
  } catch (e) {
    /* */
  }
  // une page : en-tête, corps, pied (le même en-tête et le même pied sur chaque page)
  const pages = [];
  const nouvellePage = () => {
    const { entete, pied } = appliquerMiseEnPage(construireEntetePied(r), mp, r);
    const corps = h("div", { class: "zone-texte corps-libre", style: "flex:1;min-height:0;overflow:hidden;margin:3mm 0" });
    const page = h("div", { class: "page" }, h("div", { class: "contenu" }, entete, corps, pied), h("div", { class: "num-page" }));
    zone.append(page);
    pages.push(page);
    return corps;
  };
  let corps = nouvellePage();
  const tmp = h("div");
  tmp.innerHTML = corpsHtml;
  await Promise.all(
    [...document.images].map(i =>
      i.complete
        ? null
        : new Promise(res => {
            i.onload = i.onerror = res;
          })
    )
  );
  for (const bloc of [...tmp.childNodes]) {
    corps.append(bloc);
    if (corps.scrollHeight > corps.clientHeight + 1 && corps.childNodes.length > 1) {
      bloc.remove();
      corps = nouvellePage();
      corps.append(bloc);
    }
  }
  if ((mp.pages || {}).pagination !== false && pages.length)
    pages.forEach((p, i) => {
      p.querySelector(".num-page").textContent = `Page ${i + 1}/${pages.length}`;
    });
  if (r.essai) zone.querySelectorAll(".page").forEach(p => p.append(h("div", { class: "filigrane" }, "ESSAI")));
}

if (!window.EDITEUR_MISE_EN_PAGE) {
  document.getElementById("imprimer").addEventListener("click", () => window.print());
  document.getElementById("pdf").addEventListener("click", async e => {
    const b = e.currentTarget,
      id = new URLSearchParams(location.search).get("id");
    if (LIBRE_IMP) {
      // (document libre : son PDF à lui)
      b.disabled = true;
      const t = b.textContent;
      b.textContent = "Choisissez où l'enregistrer…";
      try {
        const rep = await fetch("/api/documents-libres/pdf", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-BatiDevis": "1" },
          body: JSON.stringify(choixLibre()),
        });
        const r = await rep.json();
        if (!rep.ok) throw new Error(r.erreur || "Erreur");
        if (!r.annule) {
          b.textContent = "✓ PDF créé";
          b.title = r.chemin;
          setTimeout(() => {
            b.textContent = t;
          }, 4000);
        } else b.textContent = t;
      } catch (er) {
        alert(er.message);
        b.textContent = t;
      }
      b.disabled = false;
      return;
    }
    b.disabled = true;
    const t = b.textContent;
    b.textContent = "Choisissez où l'enregistrer…";
    try {
      // ouvrir le PDF : tout de suite, après avoir demandé, ou pas (Paramètres > Général > PDF)
      let choix = "ouvrir";
      try {
        choix = ((await (await fetch("/api/parametres")).json()).general || {}).ouvrir_pdf || "ouvrir";
      } catch (er) {
        /* */
      }
      const rep = await fetch(`/api/documents/${id}/pdf`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-BatiDevis": "1" },
        body: JSON.stringify({ sans_prix: SANS_PRIX, ouvrir: choix === "ouvrir" }),
      });
      const r = await rep.json();
      if (!rep.ok) throw new Error(r.erreur || "Erreur");
      if (r.annule) {
        b.textContent = t;
        b.disabled = false;
        return;
      }
      b.textContent = r.facturx ? "✓ PDF Factur-X créé" : "✓ PDF créé";
      b.title = r.chemin;
      setTimeout(() => {
        b.textContent = t;
      }, 4000);
      if (choix === "demander" && confirm(`PDF${r.facturx ? " Factur-X" : ""} enregistré :\n${r.chemin}\n\nL'ouvrir ?`))
        await fetch("/api/pdf/ouvrir", {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-BatiDevis": "1" },
          body: JSON.stringify({ chemin: r.chemin }),
        });
    } catch (er) {
      alert(er.message);
      b.textContent = t;
    }
    b.disabled = false;
  });
  // zoom de l'aperçu à l'écran (le PDF et l'impression restent en taille réelle)
  (() => {
    const zone = document.getElementById("zone"),
      lib = document.getElementById("zoom-ajuster");
    if (!zone || !lib) return;
    const largeurPage = () => 822; // (page A4 de 210 mm et ses marges, en taille réelle)
    let z = 1;
    try {
      z = Number(localStorage.getItem("zoom_apercu")) || 1;
    } catch (e) {
      /* */
    }
    const appliquer = v => {
      z = Math.min(3, Math.max(0.3, Math.round(v * 100) / 100));
      zone.style.zoom = z;
      lib.textContent = Math.round(z * 100) + " %";
      try {
        localStorage.setItem("zoom_apercu", String(z));
      } catch (e) {
        /* */
      }
    };
    const ajuste = () => (document.documentElement.clientWidth - 20) / largeurPage();
    appliquer(z);
    document.getElementById("zoom-moins").addEventListener("click", () => appliquer(z - 0.1));
    document.getElementById("zoom-plus").addEventListener("click", () => appliquer(z + 0.1));
    lib.addEventListener("click", () => appliquer(Math.abs(z - ajuste()) < 0.02 ? 1 : ajuste()));
    // Ctrl + molette : zoom de l'aperçu
    window.addEventListener(
      "wheel",
      e => {
        if (!e.ctrlKey) return;
        e.preventDefault();
        appliquer(z + (e.deltaY < 0 ? 0.1 : -0.1));
      },
      { passive: false }
    );
  })();
  // bascule version complète / version sans prix
  (() => {
    const b = document.getElementById("sans-prix");
    if (!b) return;
    b.textContent = SANS_PRIX ? "Version complète (avec prix)" : "Version sans prix (suivi de chantier)";
    b.addEventListener("click", () => {
      const u = new URL(location.href);
      if (SANS_PRIX) u.searchParams.delete("sans_prix");
      else u.searchParams.set("sans_prix", "1");
      location.href = u.toString();
    });
  })();
  if (LIBRE_IMP) chargerLibre();
  else charger();
}
