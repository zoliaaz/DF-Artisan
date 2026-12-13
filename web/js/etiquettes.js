"use strict";
/* Module Électricien > Étiquettes de tableau (BÊTA) — module maison, écrit pour DF artisan (sans code ni dessin
   repris d'un autre logiciel) : les étiquettes des rangées d'un tableau électrique, à l'échelle, avec des thèmes dont la
   disposition se règle (zones empilées : repère, pictogramme, texte, calibre…), et leur impression.
   Les étiquettes sont des lignes de la table des plans (genre « etiquettes ») : client, devis, adresse comme les plans.
   Données : { format: { pas, hauteur, modules }, theme, installation (mono | tri | tetra), rangees: [ { modules: [ module ] } ] }
   module : { genre: general | diff | disj | autre | vide, rep, texte (retours à la ligne gardés), desc, calibre, poles,
              section (vide : d'après le calibre), sens, type, phase, picto, couleur, largeur (en modules, par demi) } */

const ET_FORMAT = { pas: 18, hauteur: 30, modules: 13 }; // mm : largeur d'un module, hauteur de l'étiquette ; modules par rangée
const ET_GENRES = {
  general: "Interrupteur / disjoncteur général",
  diff: "Interrupteur différentiel",
  disj: "Disjoncteur (départ)",
  autre: "Autre appareil (télérupteur, contacteur, parafoudre…)",
  vide: "Place libre (réserve)",
};
const ET_LARGEUR = { general: 2, diff: 2, disj: 1, autre: 1, vide: 1 };
/** largeur par défaut de certains appareils (en modules) : prise de courant modulaire 2,5 */
const ET_LARGEUR_APPAREIL = { prise: 2.5 };
/** l'appareil précis (symbole du schéma, nomenclature), selon la fonction ; le premier est celui par défaut */
const ET_APPAREILS = {
  general: {
    disj_differentiel: "Disjoncteur différentiel",
    inter_sectionneur: "Interrupteur-sectionneur",
    sectionneur: "Sectionneur",
    agcp: "Disjoncteur de branchement (AGCP)",
    disjoncteur: "Disjoncteur",
    inter_differentiel: "Interrupteur différentiel",
  },
  // (tête de groupe : un différentiel, ou un disjoncteur, un interrupteur-sectionneur qui protège ou coupe les départs qui suivent)
  diff: {
    inter_differentiel: "Interrupteur différentiel",
    disj_differentiel: "Disjoncteur différentiel",
    disjoncteur: "Disjoncteur",
    inter_sectionneur: "Interrupteur-sectionneur",
  },
  disj: {
    disjoncteur: "Disjoncteur",
    disj_differentiel: "Disjoncteur différentiel",
    fusible: "Coupe-circuit à fusible",
    porte_fusible: "Coupe-circuit sectionneur (porte-fusible)",
    sectionneur: "Sectionneur",
    inter_sectionneur: "Interrupteur-sectionneur",
  },
  autre: {
    contacteur: "Contacteur (heures creuses, délestage…)",
    telerupteur: "Télérupteur",
    minuterie: "Minuterie",
    horloge: "Interrupteur horaire",
    bobine_mn: "Bobine à manque de tension (MN)",
    bobine_mx: "Bobine à émission de courant (MX)",
    arret_urgence: "Arrêt d'urgence (bouton, contact NF)",
    poussoir: "Bouton-poussoir modulaire (contact NO)",
    contact: "Contact (thermostat, pressostat, délesteur, contact sec…)",
    voyant: "Voyant modulaire",
    prise: "Prise de courant modulaire",
    transformateur: "Transformateur",
    parafoudre: "Parafoudre",
    interrupteur: "Interrupteur",
    sectionneur: "Sectionneur",
    compteur: "Compteur",
    repartiteur: "Répartiteur",
    autre: "Autre appareil",
    etiquette: "Étiquette seule (pas d'appareil)",
  },
  vide: {},
};
/** appareil d'une étiquette : le sien, sinon deviné (pictogramme, texte), sinon celui par défaut de sa fonction */
function etAppareil(m) {
  const liste = ET_APPAREILS[m.genre] || {};
  if (m.appareil && liste[m.appareil]) return m.appareil;
  const txt = ((m.texte || "") + " " + (m.desc || "")).toLowerCase();
  if (m.genre === "general" && /agcp|branchement/.test(txt + (m.sens || ""))) return "agcp";
  if (m.genre === "diff" && /disj/.test(txt)) return "disj_differentiel";
  if (m.genre === "autre") {
    if (m.picto === "telerupteur" || /télérupteur|telerupteur/.test(txt)) return "telerupteur";
    if (m.picto === "contacteur" || /contacteur|heures creuses|délest/.test(txt)) return "contacteur";
    if (m.picto === "horloge" || /horloge|horaire/.test(txt)) return "horloge";
    if (m.picto === "parafoudre" || /parafoudre/.test(txt)) return "parafoudre";
    if (m.picto === "arret_urgence" || /arr[êe]t d.urgence/.test(txt)) return "arret_urgence";
    if (m.picto === "transformateur" || /transfo|transformateur/.test(txt)) return "transformateur";
    if (/minuterie/.test(txt)) return "minuterie";
    return "autre";
  }
  return Object.keys(liste)[0] || "";
}
const ET_A_CONTACTS = ["contacteur", "telerupteur", "minuterie", "horloge", "bobine_mn", "bobine_mx"];
/** bobines de déclenchement (MN à manque de tension, MX à émission) : liées mécaniquement à l'appareil qu'elles
 *  déclenchent (« Associée à »), avec des contacts auxiliaires (signalisation) */
const ET_BOBINES_DECL = ["bobine_mn", "bobine_mx"];
/** organes de commande (arrêt d'urgence, bouton-poussoir) : pas des départs ; choisis dans « Bobine commandée par »,
 *  ils sont dessinés en contact juste avant la bobine qu'ils commandent */
const ET_ORGANES = ["arret_urgence", "poussoir", "contact"];
/** symbole du contact d'un appareil sur une ligne (départ commandé, avant une bobine) ; nf : contact à ouverture */
function etSymboleContact(cmd, nf) {
  const ap = etAppareil(cmd);
  if (ap === "horloge") return "horloge";
  if (ap === "contact") return cmd.nf ? "contact_nf_simple" : "contact_simple";
  if (ET_ORGANES.includes(ap)) return ap;
  if (nf) return "contact_nf";
  return ["telerupteur", ...ET_BOBINES_DECL].includes(ap) ? "contact_telerupteur" : "contacteur";
}
/** symboles des ajouts dessinés à la main sur la ligne d'un départ */
const ET_AJOUTS = [
  ["contact_simple", "Contact NO"],
  ["contact_nf_simple", "Contact NF"],
  ["poussoir", "Bouton-poussoir"],
  ["interrupteur", "Interrupteur"],
  ["voyant", "Voyant"],
  ["fusible", "Fusible"],
  ["bobine", "Bobine"],
  ["rectangle", "Rectangle (texte)"],
];
/** liste unique des appareils, rangés par catégorie : le choix donne la fonction (couleur, largeur, place dans le
 *  schéma) et l'appareil (symbole, repère) — [catégorie, [[fonction, appareil, libellé], …]] */
const ET_CATALOGUE = [
  [
    "Coupure, sectionnement",
    [
      ["disj", "inter_sectionneur", "Interrupteur-sectionneur"],
      ["autre", "sectionneur", "Sectionneur"],
      ["autre", "interrupteur", "Interrupteur"],
    ],
  ],
  [
    "Différentiel",
    [
      ["general", "agcp", "Disjoncteur de branchement (AGCP)"],
      ["diff", "inter_differentiel", "Interrupteur différentiel"],
      ["disj", "disj_differentiel", "Disjoncteur différentiel"],
    ],
  ],
  [
    "Protection",
    [
      ["disj", "disjoncteur", "Disjoncteur"],
      ["disj", "fusible", "Coupe-circuit à fusible"],
      ["disj", "porte_fusible", "Coupe-circuit sectionneur"],
      ["autre", "parafoudre", "Parafoudre"],
    ],
  ],
  [
    "Commande",
    [
      ["autre", "contacteur", "Contacteur (heures creuses, délestage…)"],
      ["autre", "telerupteur", "Télérupteur"],
      ["autre", "minuterie", "Minuterie"],
      ["autre", "horloge", "Interrupteur horaire"],
      ["autre", "bobine_mn", "Bobine à manque de tension (MN, U<)"],
      ["autre", "bobine_mx", "Bobine à émission de courant (MX, U>)"],
      ["autre", "arret_urgence", "Arrêt d'urgence (bouton coup de poing, contact NF)"],
      ["autre", "poussoir", "Bouton-poussoir modulaire (contact NO)"],
      ["autre", "contact", "Contact (thermostat, pressostat, délesteur, contact sec…)"],
      ["autre", "voyant", "Voyant modulaire"],
    ],
  ],
  [
    "Autre",
    [
      ["autre", "compteur", "Compteur"],
      ["autre", "prise", "Prise de courant modulaire (2,5 modules)"],
      ["autre", "transformateur", "Transformateur"],
      ["autre", "repartiteur", "Répartiteur"],
      ["autre", "autre", "Autre appareil"],
      ["autre", "etiquette", "Étiquette seule (rien au schéma ni à la nomenclature)"],
      ["vide", "", "Place libre (réserve)"],
    ],
  ],
];
// (général ou tête de groupe : une option du panneau, pas un autre appareil de la liste)
const ET_GENRE_BASE = {
  disjoncteur: "disj",
  inter_sectionneur: "disj",
  sectionneur: "autre",
  inter_differentiel: "diff",
  disj_differentiel: "disj",
};
const etChoix = m => {
  if (m.genre === "vide") return "vide|";
  const ap = etAppareil(m);
  if ((m.genre === "general" || m.genre === "diff") && ap !== "agcp" && ET_GENRE_BASE[ap]) return ET_GENRE_BASE[ap] + "|" + ap;
  return m.genre + "|" + ap;
};
const etLibelleAppareil = m => {
  for (const [, l] of ET_CATALOGUE) for (const [g, a, lib] of l) if (g + "|" + a === etChoix(m)) return lib;
  return (ET_APPAREILS[m.genre] || {})[etAppareil(m)] || ET_GENRES[m.genre] || "";
};
/** liste déroulante des appareils, par catégorie */
function etSelectAppareil(m, style) {
  const s = h(
    "select",
    style ? { style } : {},
    ET_CATALOGUE.map(([cat, l]) =>
      h(
        "optgroup",
        { label: cat },
        l.map(([g, a, lib]) => h("option", { value: g + "|" + a }, lib))
      )
    )
  );
  s.value = etChoix(m);
  return s;
}
/** applique un choix de la liste : fonction, appareil, repère, pictogramme et pôles par défaut */
function etAppliquerChoix(d, m, choix) {
  let [g, a] = choix.split("|");
  const avant = etPrefixe(m);
  const largeurAvant = m.largeur || ET_LARGEUR_APPAREIL[m.appareil] || ET_LARGEUR[m.genre] || 1;
  const largeurDefautAvant = largeurAvant === (ET_LARGEUR_APPAREIL[m.appareil] || ET_LARGEUR[m.genre] || 1);
  // (l'option « appareil général » / « tête de groupe » est gardée quand l'appareil le permet)
  if (m.genre === "general" && a && ET_APPAREILS.general[a]) g = "general";
  else if (m.genre === "diff" && a === "disj_differentiel") g = "diff";
  m.genre = g;
  if (a) m.appareil = a;
  else delete m.appareil;
  if (g === "vide") {
    delete m.rep;
    return;
  }
  if (a === "etiquette") {
    // (étiquette seule : pas d'appareil, donc ni repère ni pôles ; son texte, son pictogramme restent)
    if (!m.rep || new RegExp("^" + avant + "\\d+$").test(m.rep)) delete m.rep;
    delete m.poles;
    delete m.poles_manuel;
    return;
  }
  etMajRepere(d, m, avant);
  // (largeur laissée par défaut : celle du nouvel appareil, ex. 2,5 modules pour une prise modulaire)
  if (largeurDefautAvant) {
    if (ET_LARGEUR_APPAREIL[a]) m.largeur = ET_LARGEUR_APPAREIL[a];
    else delete m.largeur;
  }
  if (a === "prise") {
    // (prise de courant modulaire : 2,5 modules, « Prise modulaire » en annotation)
    m.largeur = ET_LARGEUR_APPAREIL.prise;
    if (!m.desc) m.desc = "Prise modulaire";
  }
  if (!m.largeur || m.largeur === ET_LARGEUR[g]) delete m.largeur;
  // (pictogramme de l'appareil mis tout seul : à la place d'un autre pictogramme d'appareil, jamais d'un type de circuit)
  const PICTOS_APPAREILS = [
    "general",
    "differentiel",
    "telerupteur",
    "contacteur",
    "parafoudre",
    "horloge",
    "coupure",
    "arret_urgence",
    "compteur",
  ];
  const pa =
    g === "diff"
      ? "differentiel"
      : g === "general"
        ? "general"
        : {
            telerupteur: "telerupteur",
            contacteur: "contacteur",
            horloge: "horloge",
            minuterie: "horloge",
            parafoudre: "parafoudre",
            arret_urgence: "arret_urgence",
            compteur: "compteur",
            prise: "prise",
          }[a];
  if (pa && ET_PICTOS[pa] && (!m.picto || PICTOS_APPAREILS.includes(m.picto))) m.picto = pa;
  if (!m.poles && etPolesDefaut(d, g)) m.poles = etPolesDefaut(d, g);
} // (appareils qui commandent des départs)
const ET_CHAMPS = {
  rep: "Repère (Q1, ID1…)",
  picto: "Pictogramme",
  texte: "Type de circuit (désignation)",
  desc: "Annotation (pièces)",
  calibre: "Calibre (et 30 mA type A pour un différentiel)",
  detail: "Calibre · pôles · section",
  section: "Section",
  phase: "Phase (L1, L2, L3)",
  vide: "Espace vide",
};

/* pictogrammes (dessins maison, carré 24 × 24, trait) */
const ET_PICTOS = {
  aucun: ["Aucun", ""],
  lumiere: [
    "Éclairage",
    '<path d="M12 3a6 6 0 0 0-3.6 10.8c.8.6 1.2 1.4 1.2 2.3V17h4.8v-.9c0-.9.4-1.7 1.2-2.3A6 6 0 0 0 12 3z"/><path d="M9.8 19.5h4.4M10.6 21.5h2.8"/>',
  ],
  exterieur: [
    "Éclairage extérieur",
    '<path d="M7 21h6M10 21V8"/><path d="M10 8h7l-1.5 4h-4"/><path d="M15 14.5l.8 1.6M12.6 14.6l-.6 1.7M17.4 13.6l1.3 1.1"/>',
  ],
  prise: [
    "Prises",
    '<rect x="2.5" y="2.5" width="19" height="19" rx="4"/><circle cx="12" cy="12" r="6.5"/><circle cx="9.2" cy="12.6" r="1.2" fill="currentColor"/><circle cx="14.8" cy="12.6" r="1.2" fill="currentColor"/><path d="M12 5.5v2.6"/>',
  ],
  cuisson: [
    "Plaque de cuisson",
    '<rect x="3" y="4" width="18" height="16" rx="1.5"/><circle cx="8.5" cy="9.5" r="2.6"/><circle cx="15.5" cy="9.5" r="2"/><circle cx="8.5" cy="15.5" r="2"/><circle cx="15.5" cy="15.5" r="2.6"/>',
  ],
  four: [
    "Four",
    '<rect x="2.5" y="3" width="19" height="18" rx="1.5"/><path d="M2.5 7.5h19"/><circle cx="6" cy="5.3" r=".9" fill="currentColor"/><circle cx="9" cy="5.3" r=".9" fill="currentColor"/><path d="M14 5.3h4.5"/><rect x="5" y="10" width="14" height="8.5" rx="1"/><path d="M9 16.5c-.8-1 .8-1.6 0-2.6M12 16.5c-.8-1 .8-1.6 0-2.6M15 16.5c-.8-1 .8-1.6 0-2.6"/>',
  ],
  micro_ondes: [
    "Micro-ondes",
    '<rect x="2.5" y="5" width="19" height="14" rx="1.5"/><rect x="5" y="7.5" width="10" height="9" rx="1"/><path d="M18 8.5v1M18 12v1M18 15.5v1"/>',
  ],
  lave_linge: [
    "Lave-linge",
    '<rect x="3.5" y="2.5" width="17" height="19" rx="1.5"/><path d="M3.5 6.5h17"/><circle cx="7" cy="4.5" r=".8" fill="currentColor"/><path d="M11 4.5h6"/><circle cx="12" cy="14" r="5.2"/><path d="M7.3 14.2c1.6-1.2 3.1 1.2 4.7 0s3.1 1.2 4.7 0"/><path d="M8 16.6c1.3.9 2.6.9 4 0s2.7-.9 4 0"/>',
  ],
  lave_vaisselle: [
    "Lave-vaisselle",
    '<rect x="3.5" y="2.5" width="17" height="19" rx="1.5"/><path d="M3.5 6.5h17"/><path d="M9 5h6"/><circle cx="8.3" cy="13.5" r="3.2"/><circle cx="8.3" cy="13.5" r="1.2"/><path d="M13.5 10h4l-.6 3.6a1.4 1.4 0 0 1-2.8 0z"/><path d="M15.5 15v2.5M14 18h3"/>',
  ],
  seche_linge: [
    "Sèche-linge",
    '<rect x="3.5" y="2.5" width="17" height="19" rx="1.5"/><path d="M3.5 6.5h17"/><path d="M6 4.5h2M9.5 4.5h2"/><circle cx="16.5" cy="4.5" r=".8" fill="currentColor"/><circle cx="12" cy="14" r="5.2"/><path d="M9.7 16.2c-.8-1 .8-1.4 0-2.2s.8-1.4 0-2.2M12 16.6c-.8-1 .8-1.4 0-2.2s.8-1.4 0-2.2M14.3 16.2c-.8-1 .8-1.4 0-2.2s.8-1.4 0-2.2"/>',
  ],
  froid: [
    "Congélateur",
    '<rect x="2.5" y="8" width="19" height="13" rx="1.5"/><path d="M2.5 11h19M9 9.5h6"/><path d="M12 12.8v6.6M9.1 14.4l5.8 3.4M9.1 17.8l5.8-3.4"/><path d="M5 5.5l1.2-2.5M12 5V2.5M19 5.5l-1.2-2.5"/>',
  ],
  frigo: [
    "Réfrigérateur",
    '<rect x="5" y="2" width="14" height="20" rx="2"/><path d="M5 9h14"/><path d="M8.2 4.5v2.5M8.2 11.5v4.5"/><path d="M7 22v-.5M17 22v-.5"/>',
  ],
  chauffe_eau: [
    "Chauffe-eau",
    '<rect x="6" y="2.5" width="12" height="19" rx="5"/><path d="M12 8.5c-1.8 2.4-2.6 3.7-2.6 4.9a2.6 2.6 0 0 0 5.2 0c0-1.2-.8-2.5-2.6-4.9z"/>',
  ],
  chaudiere: [
    "Chaudière",
    '<rect x="4.5" y="2.5" width="15" height="17" rx="1.5"/><path d="M4.5 6.5h15M7.5 4.5h1.5M15 4.5h1.5"/><path d="M12 9c-2.3 2.6-3.2 4.1-3.2 5.6a3.2 3.2 0 0 0 6.4 0c0-.7-.3-1.5-.8-2.3-.4 1-1 1.4-1.6 1.4.3-1.6 0-3-.8-4.7z"/><path d="M8 19.5v2M16 19.5v2"/>',
  ],
  chauffage: [
    "Chauffage (radiateurs)",
    '<rect x="3" y="9" width="4" height="10" rx="2"/><rect x="7" y="9" width="4" height="10" rx="2"/><rect x="11" y="9" width="4" height="10" rx="2"/><rect x="15" y="9" width="4" height="10" rx="2"/><path d="M19 11h2.5M5 19v2M17 19v2"/><path d="M7 7c-.8-1 .8-1.6 0-2.6M11 7c-.8-1 .8-1.6 0-2.6M15 7c-.8-1 .8-1.6 0-2.6"/>',
  ],
  seche_serviettes: ["Sèche-serviettes", '<path d="M6 2.5v19M18 2.5v19"/><path d="M6 6h12M6 9h12M6 12h12M6 15h12M6 18h12"/>'],
  vmc: [
    "VMC",
    '<rect x="2.5" y="2.5" width="19" height="19" rx="3"/><circle cx="12" cy="12" r="1.5"/><path d="M12 10.5C10 8.5 10.3 5.6 12.6 5c2 .6 1.4 3.6-.6 5.5zM13.5 12c2-2 4.9-1.7 5.5.6-.6 2-3.6 1.4-5.5-.6zM12 13.5c2 2 1.7 4.9-.6 5.5-2-.6-1.4-3.6.6-5.5zM10.5 12c-2 2-4.9 1.7-5.5-.6.6-2 3.6-1.4 5.5.6z"/>',
  ],
  volet: [
    "Volets roulants",
    '<rect x="3.5" y="3" width="17" height="18" rx="1"/><path d="M3.5 7h17M3.5 10.5h17M3.5 14h17"/><path d="M12 15.5v4M10.3 17.8l1.7 1.7 1.7-1.7"/>',
  ],
  borne: [
    "Borne de recharge",
    '<path d="M3.5 15.5l1.6-4.6a2 2 0 0 1 1.9-1.4h10a2 2 0 0 1 1.9 1.4l1.6 4.6v3h-17z"/><circle cx="7.5" cy="18.5" r="1.6"/><circle cx="16.5" cy="18.5" r="1.6"/><path d="M12.8 2.5l-2.6 3.9h3.4l-2.4 3.4"/>',
  ],
  sonnette: ["Sonnette, carillon", '<path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 2h-15z"/><path d="M10 20.5a2 2 0 0 0 4 0"/>'],
  communication: [
    "Communication (box, réseau)",
    '<rect x="3" y="7" width="18" height="11" rx="1.5"/><path d="M8.5 11h7v3.5h-1.5v1.5h-4v-1.5H8.5z"/>',
  ],
  informatique: ["Informatique", '<rect x="3" y="4" width="18" height="12" rx="1.5"/><path d="M9 20.5h6M12 16v4.5"/>'],
  portail_battant: [
    "Portail",
    '<path d="M2.5 21V6M21.5 21V6M2 21h20"/><path d="M2.5 9.5c3 0 6.5-1.6 9-3 2.5 1.4 6 3 9 3M2.5 9.5v11.5M12 6.5V21M21.5 9.5V21"/><path d="M5.5 9.2V21M8.5 8.2V21M15.5 8.2V21M18.5 9.2V21"/>',
  ],
  interphone: [
    "Interphone, visiophone",
    '<rect x="5" y="2" width="14" height="20" rx="2"/><rect x="7.5" y="4.5" width="9" height="6.5" rx="1"/><path d="M8.5 14h1M11.5 14h1M14.5 14h1M8.5 16.5h1M11.5 16.5h1M14.5 16.5h1"/><circle cx="12" cy="19.4" r="1"/>',
  ],
  jour_nuit: [
    "Jour / nuit (heures creuses)",
    '<circle cx="7.5" cy="7.5" r="2.8"/><path d="M7.5 2v1.3M7.5 11.7V13M2 7.5h1.3M11.7 7.5H13M3.6 3.6l.9.9M10.5 10.5l.9.9M3.6 11.4l.9-.9M10.5 4.5l.9-.9"/><path d="M21 18.5a5.5 5.5 0 1 1-5.6-8 4.4 4.4 0 0 0 5.6 8z"/>',
  ],
  portail: ["Porte de garage", '<path d="M3 20.5V8l9-5 9 5v12.5"/><path d="M6.5 20.5V11h11v9.5M6.5 14h11M6.5 17h11"/>'],
  pompe: [
    "Pompe, piscine",
    '<path d="M3 15c1.5 1.2 3 1.2 4.5 0s3-1.2 4.5 0 3 1.2 4.5 0 3-1.2 4.5 0M3 19c1.5 1.2 3 1.2 4.5 0s3-1.2 4.5 0 3 1.2 4.5 0 3-1.2 4.5 0"/><circle cx="12" cy="7" r="3.5"/>',
  ],
  alarme: ["Alarme", '<path d="M12 2.5l8 3v6c0 5-3.4 8.6-8 10-4.6-1.4-8-5-8-10v-6z"/><path d="M12 8v5M12 15.8v.4"/>'],
  general: [
    "Général, coupure",
    '<circle cx="5" cy="17" r="1.6"/><circle cx="19" cy="17" r="1.6"/><path d="M6.4 16.2L17 8"/><path d="M19 15.4V12"/>',
  ],
  compteur: [
    "Compteur (kWh)",
    '<rect x="3.5" y="2.5" width="17" height="19" rx="2"/><rect x="6" y="5.5" width="12" height="5" rx=".6"/><path d="M9 5.5v5M12 5.5v5M15 5.5v5"/><text x="12" y="17.8" text-anchor="middle" font-family="Arial, sans-serif" font-size="5.6" font-weight="700" fill="currentColor" stroke="none">kWh</text>',
  ],
  differentiel: ["Différentiel", '<path d="M12 4l8.5 15h-17z"/><path d="M12 9.5v5.5"/>'],
  parafoudre: ["Parafoudre", '<path d="M13.5 2.5L6 13h5l-1.5 8.5L18 11h-5z"/>'],
  horloge: ["Heures creuses, horloge", '<circle cx="12" cy="12" r="9"/><path d="M12 6.5V12l3.8 2.4"/>'],
  telerupteur: ["Télérupteur", '<rect x="3" y="5" width="18" height="14" rx=".5"/><path d="M6 15.5h6V8.5h6"/>'],
  contacteur: ["Contacteur (bobine)", '<rect x="5" y="6" width="14" height="12" rx="1"/><path d="M12 2v4M12 18v4"/><path d="M5 18L19 6"/>'],
  coupure: ["Coupure générale, arrêt", '<path d="M12 3v8"/><path d="M7.1 6.2a7.5 7.5 0 1 0 9.8 0"/>'],
  arret_urgence: [
    "Arrêt d'urgence",
    '<circle cx="12" cy="12" r="9.5"/><path d="M6.5 10.5a5.5 3.2 0 0 1 11 0v1.5h-11z" fill="currentColor"/><path d="M8.5 12v4.5h7V12"/>',
  ],
};
const etPicto = (cle, taille) => {
  const s = svgEl("svg", { viewBox: "0 0 24 24", width: taille || 22, height: taille || 22 });
  s.innerHTML =
    '<g fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">' +
    ((ET_PICTOS[cle] || [])[1] || "") +
    "</g>";
  return s;
};

/* -- couleurs : par fonction (général, différentiel…), ou par type de circuit (d'après le pictogramme) ; une couleur
 *    donnée à une étiquette passe avant (zones « couleur » du thème) -- */
const ET_COULEURS = {
  general: { fond: "#dc2626", texte: "#ffffff" },
  diff: { fond: "#2563eb", texte: "#ffffff" },
  disj: { fond: "#16a34a", texte: "#ffffff" },
  autre: { fond: "#6b7280", texte: "#ffffff" },
  vide: { fond: "#e5e7eb", texte: "#6b7280" },
};
const ET_TYPES = {
  eclairage: "Éclairage",
  prises: "Prises",
  cuisson: "Cuisson, électroménager",
  chauffage: "Chauffage, eau chaude",
  autres: "Autres départs",
};
const ET_COULEURS_TYPE = {
  eclairage: { fond: "#f59e0b", texte: "#000000" },
  prises: { fond: "#2563eb", texte: "#ffffff" },
  cuisson: { fond: "#ea580c", texte: "#ffffff" },
  chauffage: { fond: "#dc2626", texte: "#ffffff" },
  autres: { fond: "#6b7280", texte: "#ffffff" },
};
const ET_TYPE_PICTO = {
  lumiere: "eclairage",
  exterieur: "eclairage",
  prise: "prises",
  cuisson: "cuisson",
  four: "cuisson",
  micro_ondes: "cuisson",
  lave_linge: "cuisson",
  lave_vaisselle: "cuisson",
  seche_linge: "cuisson",
  froid: "cuisson",
  frigo: "cuisson",
  chauffage: "chauffage",
  chaudiere: "chauffage",
  seche_serviettes: "chauffage",
  chauffe_eau: "chauffage",
};
/** texte noir ou blanc selon la clarté du fond */
const etContraste = c => {
  const m = /^#?([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(c || "");
  if (!m) return "#000000";
  const [r, g, b] = m.slice(1).map(x => parseInt(x, 16));
  return 0.299 * r + 0.587 * g + 0.114 * b > 150 ? "#000000" : "#ffffff";
};
function etCouleur(m, T) {
  if (m.couleur) return { fond: m.couleur, texte: etContraste(m.couleur) };
  // (couleur automatique du thème décochée : les zones « couleur » prennent le fond de l'étiquette)
  if (T.couleurAuto === false) return { fond: T.fond || "#ffffff", texte: etContraste(T.fond || "#ffffff") };
  if (T.couleurPar === "type" && (m.genre === "disj" || m.genre === "autre"))
    return (T.couleursType || ET_COULEURS_TYPE)[ET_TYPE_PICTO[m.picto] || "autres"] || ET_COULEURS_TYPE.autres;
  return (T.couleurs || ET_COULEURS)[m.genre] || ET_COULEURS.disj;
}

/* -- calibre conseillé d'après le pictogramme, section d'après le calibre (cas courants, à vérifier) -- */
const ET_CALIBRE_PICTO = {
  lumiere: 10,
  exterieur: 10,
  prise: 16,
  cuisson: 32,
  four: 20,
  micro_ondes: 16,
  lave_linge: 20,
  lave_vaisselle: 20,
  seche_linge: 20,
  froid: 20,
  frigo: 20,
  chauffe_eau: 20,
  vmc: 2,
  volet: 16,
  sonnette: 2,
  alarme: 2,
  communication: 16,
  informatique: 16,
  chaudiere: 10,
};
/** section habituelle par type de circuit (prises en 2,5 mm², gros électroménager en 2,5, plaque en 6…) */
const ET_SECTION_PICTO = {
  lumiere: 1.5,
  exterieur: 1.5,
  vmc: 1.5,
  volet: 1.5,
  prise: 2.5,
  four: 2.5,
  micro_ondes: 2.5,
  lave_linge: 2.5,
  lave_vaisselle: 2.5,
  seche_linge: 2.5,
  froid: 2.5,
  frigo: 2.5,
  chauffe_eau: 2.5,
  cuisson: 6,
};
/** section du câble d'un départ : celle de son type de circuit, au moins celle qu'impose le calibre du disjoncteur
 *  (cuivre, cas domestiques courants : à vérifier pour un circuit long) */
function etSectionAuto(m) {
  const a = parseFloat(String((m && m.calibre) || "").replace(",", "."));
  const parCal = !a ? 0 : a <= 16 ? 1.5 : a <= 20 ? 2.5 : a <= 25 ? 4 : a <= 32 ? 6 : a <= 50 ? 10 : a <= 63 ? 16 : 0,
    parType = ET_SECTION_PICTO[(m && m.picto) || ""] || 0;
  const v = Math.max(parCal, parType);
  return v ? String(v).replace(".", ",") : "";
}
const etSection = m => (m.section ? String(m.section).replace(".", ",") : m.genre === "disj" ? etSectionAuto(m) : "");

/* -- installation : monophasée, triphasée (sans neutre) ou tétrapolaire (3 phases + neutre) -- */
const ET_INSTALLATIONS = {
  mono: ["Monophasée", { general: "2P", diff: "2P", disj: "1P+N" }],
  tri: ["Triphasée (3 phases)", { general: "3P", diff: "3P", disj: "2P" }],
  tetra: ["Tétrapolaire (3 phases + neutre)", { general: "4P", diff: "4P", disj: "1P+N" }],
};
const etPolesDefaut = (d, genre) => (ET_INSTALLATIONS[d.installation || "mono"] || ET_INSTALLATIONS.mono)[1][genre] || "";
/** pôles d'après la largeur : disjoncteur 1 module → celui de l'installation, 2 → 2P, 3 → 3P, 4 → 3P+N ;
 *  différentiel ou appareil général 2 modules → celui de l'installation, 4 → 4P (à corriger à la main au besoin) */
function etPolesLargeur(d, m) {
  const l = Math.round(m.largeur || ET_LARGEUR_APPAREIL[m.appareil] || ET_LARGEUR[m.genre] || 1);
  if (m.genre === "disj" && ["disjoncteur", "disj_differentiel"].includes(etAppareil(m)))
    return { 1: etPolesDefaut(d, "disj"), 2: "2P", 3: "3P", 4: "3P+N" }[l] || "";
  if (m.genre === "diff" || m.genre === "general") return { 2: etPolesDefaut(d, m.genre), 3: "3P", 4: "4P" }[l] || "";
  return "";
}
/** largeur changée : les pôles suivent, tant qu'on ne les a pas tapés soi-même */
function etMajPolesLargeur(d, m) {
  if (m.poles_manuel) return;
  const p = etPolesLargeur(d, m);
  if (p) m.poles = p;
}

/* -- thèmes : la disposition d'une étiquette = des zones empilées de haut en bas --
 * zone : { champ, h (part de la hauteur, en %), taille (pt, au plus), gras, italique, maj, align (g | c | d),
 *          fond ("" : aucun, "genre" : la couleur de l'étiquette — la sienne, celle de sa fonction ou de son type —, ou #couleur),
 *          couleur ("" : auto, "genre" : la couleur de l'étiquette, ou #couleur), trait (trait dessous) }
 * theme : { id, nom, zones, fond, bord: { couleur, ep }, couleurPar: fonction | type, couleurs, couleursType } */
const ET_THEMES = [
  {
    id: "classique",
    nom: "Classique",
    fond: "#ffffff",
    bord: { couleur: "#000000", ep: 0.25 },
    couleurs: ET_COULEURS,
    zones: [
      { champ: "rep", h: 15, taille: 6.5, gras: true, align: "c", trait: true },
      { champ: "picto", h: 33 },
      { champ: "texte", h: 36, taille: 6.5, gras: true, align: "c" },
      { champ: "calibre", h: 16, taille: 6, align: "c" },
    ],
  },
  {
    id: "bandeau",
    nom: "Bandeau de couleur",
    fond: "#ffffff",
    bord: { couleur: "#374151", ep: 0.25 },
    couleurs: ET_COULEURS,
    zones: [
      { champ: "rep", h: 17, taille: 7, gras: true, align: "c", fond: "genre" },
      { champ: "picto", h: 31 },
      { champ: "texte", h: 36, taille: 6.5, gras: true, align: "c" },
      { champ: "calibre", h: 16, taille: 6, align: "c", fond: "#f3f4f6" },
    ],
  },
  {
    id: "compact",
    nom: "Compact (sans repère)",
    fond: "#ffffff",
    bord: { couleur: "#000000", ep: 0.25 },
    couleurs: ET_COULEURS,
    zones: [
      { champ: "picto", h: 42 },
      { champ: "texte", h: 58, taille: 7, gras: true, align: "c" },
    ],
  },
  // (dans l'esprit des étiquettes de grandes marques ; non officiels, à ajuster)
  {
    id: "facon_trait",
    nom: "Façon Legrand (trait de couleur)",
    fond: "#ffffff",
    bord: { couleur: "#9ca3af", ep: 0.2 },
    couleurs: {
      ...ET_COULEURS,
      disj: { fond: "#dc2626", texte: "#ffffff" },
      diff: { fond: "#dc2626", texte: "#ffffff" },
      general: { fond: "#dc2626", texte: "#ffffff" },
    },
    zones: [
      { champ: "rep", h: 11, taille: 5, gras: true, align: "c" },
      { champ: "picto", h: 28 },
      { champ: "vide", h: 3, fond: "genre" },
      { champ: "texte", h: 34, taille: 5.5, gras: true, maj: true, align: "c" },
      { champ: "desc", h: 12, taille: 5, align: "c" },
      { champ: "calibre", h: 12, taille: 5, align: "c", couleur: "#6b7280" },
    ],
  },
];
const ET_THEMES_RETIRES = ["facon_bande", "facon_gris"]; // (0.42.0 : retirés ensuite)
const etThemes = () => {
  const t = ((PARAMS.etiquettes || {}).themes || []).filter(x => x && x.id && Array.isArray(x.zones) && !ET_THEMES_RETIRES.includes(x.id));
  return t.length ? t : JSON.parse(JSON.stringify(ET_THEMES));
};
const etTheme = id => etThemes().find(t => t.id === id) || etThemes()[0];
async function etEnregistrerThemes(themes, defaut) {
  const etiquettes = { ...(PARAMS.etiquettes || {}), themes };
  if (defaut) etiquettes.theme_defaut = defaut; // (thème des nouveaux tableaux, gardé aux mises à jour)
  majVersionParams(await api("PUT", "/api/parametres", { etiquettes }));
  PARAMS.etiquettes = etiquettes;
}

/* -- dessin d'une étiquette (SVG en mm) -- */
const PT_MM = 0.3528;
/** texte coupé en lignes pour tenir dans la largeur (retours à la ligne tapés gardés) ; la taille choisie est un
 *  maximum : elle baisse (jusqu'à 55 %) si les lignes dépassent la hauteur de la zone */
function etLignes(texte, larg, haut, taillePt, gras) {
  const paras = String(texte || "")
    .split(/\r?\n/)
    .map(p =>
      // (coupure possible après un trait d'union collé : « Sèche- / serviettes » ; le morceau d'après se recolle sans
      //  espace — « colle » ; un tiret entre deux espaces, « Cuisine - Salon », garde ses espaces)
      p
        .split(/[ \t]+/)
        .filter(Boolean)
        .flatMap(mot =>
          mot
            .replace(/-(?=\S)/g, "-\u0001")
            .split("\u0001")
            .filter(Boolean)
            .map((t, i) => Object.assign(new String(t), { colle: i > 0 }))
        )
    );
  // (ligne vide entre deux lignes : gardée, elle espace ; au début ou à la fin : retirée)
  while (paras.length && !paras[0].length) paras.shift();
  while (paras.length && !paras[paras.length - 1].length) paras.pop();
  const coller = (a, b) => (b.colle ? a + b : a + " " + b);
  if (!paras.length) return { lignes: [], fs: taillePt * PT_MM };
  for (let pas = 0; pas <= 9; pas++) {
    // (de 100 % à 55 %, par 5 % : en entiers — « k -= 0,05 » passait sous 0,55 sans jamais rendre de lignes)
    const k = 1 - pas * 0.05;
    const fs = taillePt * PT_MM * k,
      cw = fs * (gras ? 0.58 : 0.53),
      maxc = Math.max(1, Math.floor(larg / cw)),
      lignes = [];
    let coupe = false; // (un mot plus long que la largeur : on réduit d'abord la taille avant de le couper)
    for (const mots of paras) {
      let cur = "";
      for (const tok of mots) {
        let m = String(tok);
        while (m.length > maxc) {
          coupe = true;
          if (cur) {
            lignes.push(cur);
            cur = "";
          }
          lignes.push(m.slice(0, maxc - 1) + "-");
          m = m.slice(maxc - 1);
        }
        const mm = tok.colle && m === String(tok) ? tok : m;
        if (!cur) cur = m;
        else if (coller(cur, mm).length <= maxc) cur = coller(cur, mm);
        else {
          lignes.push(cur);
          cur = m;
        }
      }
      if (cur || !mots.length) lignes.push(cur);
    }
    // (au plus petit, si ça ne tient pas : les lignes vides sont retirées avant de couper le texte)
    if (pas === 9 && lignes.length * fs * 1.12 > haut && lignes.some(l => l === ""))
      return etLignes(
        String(texte)
          .replace(/\n[ \t]*(?=\n)/g, "")
          .replace(/\n{2,}/g, "\n"),
        larg,
        haut,
        taillePt,
        gras
      );
    if ((lignes.length * fs * 1.12 <= haut && (!coupe || k <= 0.71)) || pas === 9) {
      const maxL = Math.max(1, Math.floor(haut / (fs * 1.12)));
      if (lignes.length > maxL) {
        lignes.length = maxL;
        lignes[maxL - 1] = lignes[maxL - 1].replace(/.?$/, "…");
      }
      return { lignes, fs };
    }
  }
}
/** pictogrammes d'une étiquette : un seul, ou plusieurs pour un circuit mixte (m.pictos ; m.picto = le premier) */
const etPictosDe = m => (Array.isArray(m.pictos) && m.pictos.length > 1 ? m.pictos.filter(k => ET_PICTOS[k]) : m.picto ? [m.picto] : []);
const etValeur = (m, champ) => {
  const sec = etSection(m);
  switch (champ) {
    case "rep":
      return m.rep || "";
    case "texte":
      return m.texte || "";
    case "desc":
      return m.desc || "";
    case "section":
      return sec ? sec + " mm²" : "";
    case "phase":
      return m.phase || "";
    case "calibre":
      return [
        (m.courbe && m.calibre ? m.courbe : "") + (m.calibre || ""),
        m.genre === "diff" ? [m.sens, m.type ? "type " + m.type : ""].filter(Boolean).join(" ") : "",
      ]
        .filter(Boolean)
        .join(" · ");
    case "detail":
      return [m.calibre, m.poles, sec ? sec + " mm²" : "", m.phase].filter(Boolean).join(" · ");
    default:
      return "";
  }
};
/** hachures d'une étiquette (pour distinguer les couleurs sans les voir : daltoniens) — en plus de la couleur */
const ET_HACHURES = {
  "": "aucune",
  legere: "légère",
  droite: "inclinée à droite ( / )",
  gauche: "inclinée à gauche ( \\ )",
  croisee: "croisée ( X )",
  horizontale: "horizontale",
  verticale: "verticale",
  points: "points",
};
/** motif du thème pour une couleur (« #rrggbb ») */
const etMotif = (T, couleur) => ((T && T.motifs) || {})[String(couleur || "").toLowerCase()] || "";
/** tracé des hachures dans le rectangle (x, y, w, h), en mm : segments coupés au bord du rectangle */
function etHachures(type, x, y, w, h, couleur) {
  if (!type || !ET_HACHURES[type] || w <= 0 || h <= 0) return null;
  const pas = type === "legere" ? 2.6 : 1.7,
    ep = type === "legere" ? 0.18 : 0.28;
  const seg = [];
  const lignes = (dx, dy) => {
    // droites de direction (dx, dy), espacées de « pas » perpendiculairement, coupées au rectangle
    const nx = -dy,
      ny = dx,
      cs = [x * nx + y * ny, (x + w) * nx + y * ny, x * nx + (y + h) * ny, (x + w) * nx + (y + h) * ny];
    for (let c = Math.ceil(Math.min(...cs) / pas) * pas; c <= Math.max(...cs); c += pas) {
      const pts = [];
      // points de la droite nx*X + ny*Y = c sur les 4 bords
      if (ny)
        for (const X of [x, x + w]) {
          const Y = (c - nx * X) / ny;
          if (Y >= y - 1e-9 && Y <= y + h + 1e-9) pts.push([X, Y]);
        }
      if (nx)
        for (const Y of [y, y + h]) {
          const X = (c - ny * Y) / nx;
          if (X >= x - 1e-9 && X <= x + w + 1e-9) pts.push([X, Y]);
        }
      if (pts.length >= 2) {
        pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
        const a = pts[0],
          b = pts[pts.length - 1];
        if (Math.hypot(b[0] - a[0], b[1] - a[1]) > 0.05)
          seg.push(`M${a[0].toFixed(2)} ${a[1].toFixed(2)}L${b[0].toFixed(2)} ${b[1].toFixed(2)}`);
      }
    }
  };
  const g = svgEl("g", { "pointer-events": "none" });
  if (type === "points") {
    for (let yy = y + pas / 2; yy < y + h; yy += pas)
      for (let xx = x + pas / 2 + ((Math.round((yy - y) / pas) % 2) * pas) / 2; xx < x + w; xx += pas)
        g.append(svgEl("circle", { cx: xx.toFixed(2), cy: yy.toFixed(2), r: 0.28, fill: couleur }));
    return g;
  }
  const r2 = Math.SQRT1_2;
  if (type === "legere" || type === "droite") lignes(r2, -r2);
  if (type === "gauche") lignes(r2, r2);
  if (type === "croisee") (lignes(r2, -r2), lignes(r2, r2));
  if (type === "horizontale") lignes(1, 0);
  if (type === "verticale") lignes(0, 1);
  g.append(svgEl("path", { d: seg.join(""), stroke: couleur, "stroke-width": ep, fill: "none", "stroke-opacity": 0.55 }));
  return g;
}
/** une étiquette : groupe SVG en mm, coin haut gauche en (x, 0) */
function etDessinModule(m, T, f, x) {
  const L = (m.largeur || ET_LARGEUR[m.genre] || 1) * f.pas,
    H = f.hauteur,
    g = svgEl("g", { transform: `translate(${x} 0)` }),
    coul = etCouleur(m, T);
  g.append(svgEl("rect", { x: 0, y: 0, width: L, height: H, fill: T.fond || "#fff" }));
  // (motifs, pour reconnaître les couleurs sans les voir — daltoniens — : choisis dans le thème pour chaque couleur ;
  //  sur toute la case si le thème le dit, sinon sur les zones de couleur)
  const motif = m.genre !== "vide" ? etMotif(T, coul.fond) : "";
  if (motif && T.motifTout) {
    const hh = etHachures(motif, 0, 0, L, H, coul.fond && coul.fond !== (T.fond || "#ffffff") ? coul.fond : "#64748b");
    if (hh) g.append(hh);
  }
  if (m.genre !== "vide") {
    let y = 0;
    const tot = T.zones.reduce((t, z) => t + (Number(z.h) || 0), 0) || 100;
    for (const z of T.zones) {
      const hz = (H * (Number(z.h) || 0)) / tot;
      // (couleur « choisie » dans le thème : la couleur par défaut ; une étiquette qui a la sienne la remplace)
      const propre = m.couleur || "";
      const fondChoisi = z.fond && z.fond !== "genre";
      const fond = z.fond === "genre" ? coul.fond : fondChoisi && propre ? propre : z.fond || "";
      if (fond) g.append(svgEl("rect", { x: 0, y, width: L, height: hz, fill: fond }));
      // (motif du thème pour cette couleur : sur les zones de la couleur de l'étiquette)
      if (fond && motif && !T.motifTout && (z.fond === "genre" || (fondChoisi && propre))) {
        const hh = etHachures(motif, 0, y, L, hz, etContraste(fond));
        if (hh) g.append(hh);
      }
      const couleur =
        z.couleur === "genre"
          ? coul.fond
          : z.couleur
            ? propre && fond !== propre
              ? propre
              : z.couleur
            : z.fond === "genre" || (fondChoisi && propre)
              ? etContraste(fond)
              : fondChoisi
                ? etContraste(z.fond)
                : "#000";
      if (z.champ === "picto") {
        // (circuit mixte : plusieurs pictogrammes côte à côte, chacun dans sa part de la largeur)
        const cles = (etPictosDe(m).length ? etPictosDe(m) : [""]).filter(k => ET_PICTOS[k] && k !== "aucun");
        cles.forEach((cle, n) => {
          const lp = L / cles.length,
            c = Math.min(lp * (cles.length > 1 ? 0.92 : 1), hz) * 0.82,
            p = svgEl("g", {
              transform: `translate(${n * lp + (lp - c) / 2} ${y + (hz - c) / 2}) scale(${c / 24})`,
              fill: "none",
              stroke: couleur,
              "stroke-width": 1.6,
              "stroke-linecap": "round",
              "stroke-linejoin": "round",
              color: couleur,
            });
          p.innerHTML = ET_PICTOS[cle][1];
          g.append(p);
        });
      } else if (z.champ !== "vide") {
        let t = etValeur(m, z.champ);
        if (z.maj) t = t.toUpperCase();
        // (annotation mise en valeur sur cette étiquette : couleur, taille, gras)
        const enValeur = z.champ === "desc";
        const grasZ = z.gras || (enValeur && !!m.desc_gras);
        let r = etLignes(t, L - 1.2, hz - 0.6, Number(z.taille) || 6, grasZ);
        if (enValeur && m.desc_taille) {
          // (plus grande : seulement si elle tient plus grande — un texte long dans une petite zone garderait sinon une
          //  taille plus petite qu'avant)
          const r2 = etLignes(t, L - 1.2, hz - 0.6, (Number(z.taille) || 6) * m.desc_taille, grasZ);
          if (r2 && (m.desc_taille < 1 || !r || r2.fs >= r.fs)) r = r2;
        }
        if (r && r.lignes.length) {
          const x0 = z.align === "g" ? 0.6 : z.align === "d" ? L - 0.6 : L / 2,
            ancre = z.align === "g" ? "start" : z.align === "d" ? "end" : "middle",
            y0 = y + hz / 2 - ((r.lignes.length - 1) * r.fs * 1.12) / 2 + r.fs * 0.35;
          const te = svgEl("text", {
            x: x0,
            y: y0,
            "font-size": r.fs.toFixed(2),
            "font-family": "Arial, Helvetica, sans-serif",
            "font-weight": grasZ ? 700 : 400,
            "font-style": z.italique ? "italic" : "normal",
            "text-anchor": ancre,
            fill: enValeur && m.desc_couleur ? m.desc_couleur : couleur,
          });
          r.lignes.forEach((l, i) => {
            const ts = svgEl("tspan", { x: x0, dy: i ? (r.fs * 1.12).toFixed(2) : 0 });
            ts.textContent = l || "\u00a0"; // (ligne vide : une espace insécable, sinon le navigateur l'ignore)
            te.append(ts);
          });
          g.append(te);
        }
      }
      y += hz;
      if (z.trait && y < H - 0.1)
        g.append(svgEl("line", { x1: 0, y1: y, x2: L, y2: y, stroke: (T.bord || {}).couleur || "#000", "stroke-width": 0.15 }));
    }
  }
  const b = T.bord || {};
  if (Number(b.ep) > 0)
    g.append(
      svgEl("rect", {
        x: b.ep / 2,
        y: b.ep / 2,
        width: L - b.ep,
        height: H - b.ep,
        fill: "none",
        stroke: b.couleur || "#000",
        "stroke-width": b.ep,
      })
    );
  return { g, L };
}
/** une rangée (ou un morceau) : SVG en mm */
function etDessinRangee(modules, T, f, k) {
  let x = 0;
  const parts = modules.map(m => {
    const r = etDessinModule(m, T, f, x);
    x += r.L;
    return r.g;
  });
  const s = svgEl("svg", { viewBox: `0 0 ${Math.max(x, 1)} ${f.hauteur}`, width: Math.max(x, 1) * k, height: f.hauteur * k });
  s.append(...parts);
  return s;
}

/* -- liste -- */
async function sectionEtiquettes(zone, arg) {
  if (arg && arg.id) return ouvrirEtiquettes(zone, arg.id, arg);
  const liste = await api("GET", "/api/plans?genre=etiquettes");
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  fiche.append(
    entetePage(
      h("span", {}, "Tableaux électriques ", h("span", { class: "puce-beta", title: "Module en cours d'écriture" }, "BÊTA")),
      h("button", { class: "btn principal", onclick: () => nouvellesEtiquettes({}, true).catch(erreur) }, "+ Nouveau tableau"),
      h("span", { class: "espace" }),
      h("span", { class: "sous" }, liste.length + " tableau(x)")
    ),
    h(
      "p",
      { class: "aide", style: "margin:0 0 10px" },
      "Version BÊTA : un tableau électrique avec ses étiquettes (à l'échelle, thèmes réglables), son schéma unifilaire, son synoptique et sa nomenclature, tirés des mêmes données. Depuis un plan : liste des plans, « → Tableau »."
    ),
    liste.length
      ? h(
          "table",
          { class: "resultats" },
          h(
            "thead",
            {},
            h(
              "tr",
              {},
              ["Étiquettes", "Client", "Devis", "Adresse", "Modifié le"].map(t => h("th", {}, t))
            )
          ),
          h(
            "tbody",
            {},
            // (installations à plusieurs tableaux : regroupées, de la tête vers les divisionnaires)
            installationsDe(liste)
              .sort(
                (a, b) => Math.max(...b.map(x => +new Date(x.t.modifie_le || 0))) - Math.max(...a.map(x => +new Date(x.t.modifie_le || 0)))
              )
              .flatMap(g => [
                g.length > 1
                  ? h(
                      "tr",
                      {},
                      h(
                        "td",
                        { colspan: 5, class: "sous", style: "font-weight:700;padding-top:10px" },
                        "🏢 Installation de " + g.length + " tableaux",
                        boutonSupprimerInstallation(g, "tableaux", () => aller("etiquettes"))
                      )
                    )
                  : null,
                ...g.map(({ t, prof }) => [t, g.length > 1 ? prof : -1]),
              ])
              .filter(Boolean)
              .map(x => (x.tagName ? x : ligneListe(...x)))
          )
        )
      : h("p", { class: "aide" }, "Aucun tableau. « + Nouveau tableau » : un tableau vide de deux rangées, à remplir.")
  );
  function ligneListe(p, prof) {
    return h(
      "tr",
      { class: "cliquable", onclick: () => aller("etiquettes", { id: p.id }) },
      h("td", { style: prof > 0 ? "padding-left:" + (8 + prof * 18) + "px" : "" }, prof > 0 ? "↳ " : "", h("b", {}, p.nom || "Étiquettes")),
      h("td", {}, p.client_nom || ""),
      h("td", {}, p.document_numero ? p.document_numero + (p.document_objet ? " · " + p.document_objet : "") : ""),
      h("td", { class: "sous" }, (p.adresse || "").split("\n")[0]),
      h("td", { class: "sous" }, dateFr((p.modifie_le || "").slice(0, 10)))
    );
  }
}
const etVide = () => ({
  format: { ...ET_FORMAT },
  theme: (PARAMS.etiquettes || {}).theme_defaut || "classique",
  installation: "mono",
  rangees: [{ modules: [] }, { modules: [] }],
});
async function nouvellesEtiquettes(vals, rattacher) {
  const p = await api("POST", "/api/plans", Object.assign({ genre: "etiquettes", nom: "Étiquettes du tableau", donnees: etVide() }, vals));
  await aller("etiquettes", { id: p.id, rattacher });
}
/** repères d'usage selon l'appareil : Q (disjoncteur, interrupteur), ID (interrupteur différentiel), DD (disjoncteur
 *  différentiel), F (fusible), PF (parafoudre), KM (contacteur), TL (télérupteur), KT (minuterie), IH (interrupteur
 *  horaire), P (compteur) ; le général : Q0 */
const ET_PREFIXES = {
  inter_sectionneur: "Q",
  agcp: "Q",
  disjoncteur: "Q",
  interrupteur: "Q",
  sectionneur: "Q",
  inter_differentiel: "ID",
  disj_differentiel: "DD",
  fusible: "F",
  porte_fusible: "F",
  parafoudre: "PF",
  contacteur: "KM",
  telerupteur: "TL",
  minuterie: "KT",
  horloge: "IH",
  bobine_mn: "MN",
  bobine_mx: "MX",
  arret_urgence: "AU",
  poussoir: "S",
  contact: "S",
  voyant: "H",
  compteur: "P",
  repartiteur: "XR",
  autre: "E", // (« E » comme équipement : « A » se confondait avec une bobine)
  transformateur: "T",
  prise: "X", // (prise de courant : ne prend pas un numéro de disjoncteur)
};
const etPrefixe = m => ET_PREFIXES[etAppareil(m)] || "Q";
/** repère suivant libre pour ce préfixe (le général : Q0 s'il est libre) */
function etRepereSuivant(d, pre, m) {
  const pris = new Set(
    d.rangees
      .flatMap(r => r.modules)
      .filter(o => o !== m && o.genre !== "vide") // (un espace vide qui a gardé son ancien repère ne compte pas)
      .map(o => o.rep)
  );
  if (m && m.genre === "general" && pre === "Q" && !pris.has("Q0")) return "Q0";
  let n = 1;
  while (pris.has(pre + n)) n++;
  return pre + n;
}
/** renuméroter : tous les repères dans l'ordre des rangées, d'après l'appareil ; les liens suivent */
function etRenumeroter(d) {
  const sansRep = o => o.genre === "vide" || etAppareil(o) === "etiquette"; // (étiquette seule : pas de repère)
  const tous = d.rangees.flatMap(r => r.modules).filter(o => !sansRep(o));
  for (const o of d.rangees.flatMap(r => r.modules)) if (sansRep(o)) delete o.rep; // (numéros qui sautaient)
  const ancien = new Map(tous.map(o => [o, o.rep]));
  tous.forEach(o => delete o.rep);
  for (const o of tous) o.rep = etRepereSuivant(d, etPrefixe(o), o);
  const nouv = new Map(tous.filter(o => ancien.get(o)).map(o => [ancien.get(o), o.rep]));
  for (const o of tous) {
    if (o.parent && nouv.has(o.parent)) o.parent = nouv.get(o.parent);
    if (o.commande && nouv.has(o.commande)) o.commande = nouv.get(o.commande);
    if (o.associe && nouv.has(o.associe)) o.associe = nouv.get(o.associe);
    if (Array.isArray(o.contacts)) for (const c of o.contacts) if (c.dep && nouv.has(c.dep)) c.dep = nouv.get(c.dep);
    if (Array.isArray(o.compte)) o.compte = o.compte.map(x => nouv.get(x) || x);
  }
}
/** un repère changé à la main : les liens qui le visaient le suivent (alimenté par, commandé par, contacts,
 *  circuits comptés…) */
function etRenommerRepere(d, ancien, nouveau) {
  if (!ancien || !nouveau || ancien === nouveau) return;
  for (const o of d.rangees.flatMap(r => r.modules)) {
    if (o.parent === ancien) o.parent = nouveau;
    if (o.commande === ancien) o.commande = nouveau;
    if (o.associe === ancien) o.associe = nouveau;
    if (Array.isArray(o.contacts)) for (const c of o.contacts) if (c.dep === ancien) c.dep = nouveau;
    if (Array.isArray(o.compte)) o.compte = o.compte.map(x => (x === ancien ? nouveau : x));
  }
}
/** l'appareil a changé : un repère automatique (préfixe + numéro) prend le préfixe du nouvel appareil */
function etMajRepere(d, m, ancienPrefixe) {
  if (!m.rep || new RegExp("^" + ancienPrefixe + "\\d+$").test(m.rep)) {
    const pre = etPrefixe(m);
    if (pre !== ancienPrefixe || !m.rep) m.rep = etRepereSuivant(d, pre, m);
  }
}
/** nouveau module : repère suivant d'après son appareil, pôles d'après l'installation */
function etNouveauModule(genre, d) {
  const m = { genre };
  m.rep = etRepereSuivant(d, etPrefixe(m), m);
  const po = etPolesDefaut(d, genre);
  if (po) m.poles = po;
  if (genre === "diff") Object.assign(m, { picto: "differentiel", calibre: "40 A", sens: "30 mA", type: "AC" });
  if (genre === "general") m.picto = "general";
  return m;
}

/* -- symboles en fichiers .svg (web/symboles, et ceux de l'utilisateur dans ses données, qui l'emportent) -- */
let etSymbolesCharges = null;
/** contenu d'un fichier .svg ramené au cadre voulu (40 × 60, 24 × 24) : le noir devient la couleur du programme */
function etSvgVersDessin(texte, tw, th) {
  const doc = new DOMParser().parseFromString(String(texte || ""), "image/svg+xml");
  const svg = doc.documentElement;
  if (!svg || svg.nodeName !== "svg" || doc.querySelector("parsererror")) return "";
  // (rien d'actif : ni script, ni objet étranger, ni « on… », ni lien javascript)
  svg.querySelectorAll("script, foreignObject, metadata").forEach(n => n.remove());
  [...svg.querySelectorAll("*")].forEach(n => {
    if (/namedview$/i.test(n.nodeName)) return n.remove();
    for (const a of [...n.attributes]) if (/^on/i.test(a.name) || /^\s*javascript:/i.test(a.value)) n.removeAttribute(a.name);
  });
  const vb = (svg.getAttribute("viewBox") || "")
    .trim()
    .split(/[\s,]+/)
    .map(Number);
  const [x, y, w, hh] =
    vb.length === 4 && vb.every(v => !isNaN(v))
      ? vb
      : [0, 0, parseFloat(svg.getAttribute("width")) || tw, parseFloat(svg.getAttribute("height")) || th];
  const ser = new XMLSerializer();
  let inner = [...svg.childNodes].map(n => ser.serializeToString(n)).join("");
  inner = inner
    .replace(/\s+xmlns(:\w+)?="[^"]*"/g, "")
    .replace(/(stroke|fill)(\s*[:=]\s*"?)(#000000|#000(?![0-9a-f])|black)/gi, "$1$2currentColor");
  if (Math.abs(w - tw) < 0.01 && Math.abs(hh - th) < 0.01 && !x && !y) return inner;
  const k = Math.min(tw / w, th / hh);
  return `<g transform="translate(${((tw - w * k) / 2 - x * k).toFixed(3)} ${((th - hh * k) / 2 - y * k).toFixed(3)}) scale(${k.toFixed(5)})">${inner}</g>`;
}
/** charge une fois les symboles .svg : ils remplacent les dessins intégrés du même nom (un pictogramme d'un nouveau
 *  nom s'ajoute) */
function etChargerSymboles() {
  if (!etSymbolesCharges)
    etSymbolesCharges = api("GET", "/api/symboles")
      .then(r => {
        for (const [cle, t] of Object.entries(r.schema || {})) {
          const des = etSvgVersDessin(t, 40, 60);
          if (des) SCHEMA_SYMBOLES[cle] = [(SCHEMA_SYMBOLES[cle] || [cle])[0], des];
        }
        for (const [cle, t] of Object.entries(r.pictos || {})) {
          const des = etSvgVersDessin(t, 24, 24);
          if (des) ET_PICTOS[cle] = [(ET_PICTOS[cle] || [cle.replace(/_/g, " ")])[0], des];
        }
      })
      .catch(() => {
        /* (sans les fichiers : les dessins intégrés) */
      });
  return etSymbolesCharges;
}

/** colonnes de la nomenclature en saisie rapide : [clé, titre, largeur en px, genre de case] */
const ET_COLONNES_SAISIE = [
  ["rep", "Repère", 64],
  ["appareil", "Appareil", 180, "choix"],
  ["largeur", "Modules", 58],
  ["texte", "Type de circuit", 200],
  ["desc", "Annotation (pièces)", 200],
  ["calibre", "Calibre", 64],
  ["poles", "Pôles", 58],
  ["section", "Section", 58],
  ["recepteurs", "Récept.", 52],
  ["perso", "Note personnelle", 160],
];
/* -- éditeur -- */
async function ouvrirEtiquettes(zone, id, arg) {
  await etChargerSymboles();
  const p = await api("GET", "/api/plans/" + id);
  const d = Object.assign(etVide(), p.donnees || {});
  d.format = { ...ET_FORMAT, ...(d.format || {}) };
  if (!Array.isArray(d.rangees) || !d.rangees.length) d.rangees = [{ modules: [] }];
  // px par mm à l'écran : la rangée la plus large tient dans la place, entre 3,2 et 5
  const K = Math.max(3.2, Math.min(5, Math.max(600, window.innerWidth - 640) / ((d.format.modules || 13) * (d.format.pas || 18)) || 4));
  let sel = null; // { r, i }
  const multi = new Set(); // (étiquettes choisies ensemble, Ctrl+clic : modifiées d'un coup)
  let pres = false; // panneau près de l'étiquette (sinon à droite des rangées)
  try {
    pres = localStorage.getItem("dfa_et_panneau") === "pres";
  } catch (e) {
    /* */
  }
  const statut = h("span", { class: "sous" });
  // annuler / rétablir : états successifs (JSON) ; un état est retenu à chaque enregistrement
  let dernier = JSON.stringify(d);
  const annulables = [],
    retablis = [];
  const retenir = () => {
    const cur = JSON.stringify(d);
    if (cur !== dernier) {
      annulables.push(dernier);
      if (annulables.length > 200) annulables.shift();
      retablis.length = 0;
      dernier = cur;
    }
  };
  let minuterie = null;
  const ecrire = async () => {
    try {
      const r = await api("PUT", "/api/plans/" + p.id, { nom: nom.value.trim() || "Étiquettes", donnees: d });
      p.modifie_le = r.modifie_le;
      statut.textContent = "Enregistré ✓";
    } catch (e) {
      statut.textContent = "";
      erreur(e);
    }
    majBoutonsHisto();
  };
  const enregistrer = () => {
    clearTimeout(minuterie);
    statut.textContent = "…";
    minuterie = setTimeout(() => {
      retenir();
      ecrire();
    }, 500);
  };
  const remettre = json => {
    const v = JSON.parse(json);
    for (const k of Object.keys(d)) delete d[k];
    Object.assign(d, v);
    dernier = json;
    sel = null;
    dessiner();
    majBarre();
    clearTimeout(minuterie);
    statut.textContent = "…";
    ecrire();
  };
  const annuler = () => {
    clearTimeout(minuterie);
    retenir();
    if (!annulables.length) return;
    retablis.push(dernier);
    remettre(annulables.pop());
  };
  const retablir = () => {
    clearTimeout(minuterie);
    retenir();
    if (!retablis.length) return;
    annulables.push(dernier);
    remettre(retablis.pop());
  };
  const bAnnuler = h("button", { class: "btn", title: "Annuler (Ctrl+Z)", onclick: annuler }, "↶");
  const bRetablir = h("button", { class: "btn", title: "Rétablir (Ctrl+Y)", onclick: retablir }, "↷");
  function majBoutonsHisto() {
    bAnnuler.disabled = !annulables.length && JSON.stringify(d) === dernier;
    bRetablir.disabled = !retablis.length;
  }

  const nom = h("input", { type: "text", value: p.nom || "Étiquettes", style: "flex:0 1 300px;min-width:140px;font-weight:600" });
  nom.addEventListener("change", enregistrer);
  const infos = h("span", { class: "sous" });
  const majInfos = () => {
    infos.textContent =
      [p.client_nom, p.document_numero && "devis " + p.document_numero, (p.adresse || "").split("\n")[0]].filter(Boolean).join(" · ") ||
      "rattaché à aucun client ni devis";
    infos.title = infos.textContent;
  };
  majInfos();
  const theme = () => etTheme(d.theme);
  // (onglets des tableaux : afficher par quoi chacun est alimenté — réglage de ce PC)
  let ongletAlim = true;
  try {
    ongletAlim = localStorage.getItem("dfa_et_onglet_alim") !== "0";
  } catch (e) {
    /* */
  }
  const rangeesZone = h("div", { class: "et-rangees" });
  const panneau = h("div", { class: "et-panneau" });
  const gauche = h("div", { class: "et-gauche" }, rangeesZone);
  // (les rangées défilent dans leur cadre, qui remplit l'écran sous les barres — mise en page CSS « et-vue-etiquettes » :
  //  sa barre horizontale, toujours là, reste en bas de l'écran sans rien recouvrir)
  // (panneau « à côté » : il suit le module quand les rangées défilent)
  gauche.addEventListener("scroll", () => pres && sel && placerPanneau());
  const colonne = h("div", { class: "et-colonne" }, gauche);
  const largeurDe = m => m.largeur || ET_LARGEUR[m.genre] || 1;
  const occupe = r => r.modules.reduce((t, m) => t + largeurDe(m), 0);
  const changer = () => {
    dessiner();
    enregistrer();
  };

  // barre : thème, format, installation
  // (le thème se choisit dans sa fenêtre : le bouton donne celui du tableau)
  const bTheme = h(
    "button",
    {
      class: "btn petit",
      title: "Choisir le thème des étiquettes, régler sa disposition",
      onclick: () =>
        fenetreThemes(
          d.theme,
          idChoisi => ((d.theme = idChoisi), majBarre(), changer()),
          d.format.hauteur,
          // (couleurs propres données aux étiquettes de ce tableau : chacune peut avoir son motif)
          d.rangees.flatMap(x => x.modules.map(o => o.couleur)).filter(c => /^#[0-9a-f]{6}$/i.test(c || ""))
        ),
    },
    ""
  );
  const selInstall = h(
    "select",
    {},
    Object.entries(ET_INSTALLATIONS).map(([k, [l]]) => h("option", { value: k }, l))
  );
  const champsFormat = {};
  function majBarre() {
    bTheme.textContent = "🎨 Thème";
    selInstall.value = d.installation || "mono";
    for (const [k, i] of Object.entries(champsFormat)) i.value = d.format[k];
  }
  selInstall.addEventListener("change", async () => {
    d.installation = selInstall.value;
    const nb = d.rangees.reduce((t, r) => t + r.modules.filter(m => ["general", "diff", "disj"].includes(m.genre)).length, 0);
    if (
      nb &&
      (await demanderOui(
        "Mettre les pôles d'après l'installation (" +
          ET_INSTALLATIONS[d.installation][0].toLowerCase() +
          ") : général et différentiels en " +
          etPolesDefaut(d, "diff") +
          ", disjoncteurs en " +
          etPolesDefaut(d, "disj") +
          " ?"
      ))
    )
      for (const r of d.rangees)
        for (const m of r.modules)
          if (["general", "diff", "disj"].includes(m.genre)) {
            m.poles = etPolesDefaut(d, m.genre);
            if (d.installation === "mono") delete m.phase;
          }
    changer();
  });
  let montrerReperes = false;
  try {
    montrerReperes = localStorage.getItem("dfa_et_reperes") === "1";
  } catch (e) {
    /* */
  }
  const caseReperes = h("input", { type: "checkbox", checked: montrerReperes });
  caseReperes.addEventListener("change", () => {
    montrerReperes = caseReperes.checked;
    try {
      localStorage.setItem("dfa_et_reperes", montrerReperes ? "1" : "0");
    } catch (e) {
      /* */
    }
    dessiner();
  });
  const nombre = (cle, min, max, pas) => {
    const i = h("input", { type: "number", min, max, step: pas, value: d.format[cle], style: "width:70px" });
    i.addEventListener("change", () => {
      const v = Math.max(min, Math.min(max, parseFloat(String(i.value).replace(",", ".")) || ET_FORMAT[cle]));
      d.format[cle] = v;
      i.value = v;
      changer();
    });
    champsFormat[cle] = i;
    return i;
  };
  // (hauteurs d'étiquette enregistrées avec un nom — référence du coffret, marque… — : pour tous les tableaux)
  function hauteursNommees() {
    const liste = () => (Array.isArray((PARAMS.etiquettes || {}).hauteurs) ? PARAMS.etiquettes.hauteurs : []);
    const garder = async l => {
      const etiquettes = { ...(PARAMS.etiquettes || {}), hauteurs: l };
      majVersionParams(await api("PUT", "/api/parametres", { etiquettes }));
      PARAMS.etiquettes = etiquettes;
    };
    const sel = h("select", { class: "et-hauteurs", style: "flex:1;min-width:0" });
    const remplir = () => {
      const l = liste();
      sel.replaceChildren(
        h("option", { value: "" }, l.length ? "Hauteur enregistrée…" : "(aucune hauteur enregistrée)"),
        ...l.map((x, k) =>
          h(
            "option",
            { value: String(k), selected: Number(x.h) === Number(d.format.hauteur) },
            `${x.nom} — ${String(x.h).replace(".", ",")} mm`
          )
        )
      );
      sup.disabled = !sel.value;
    };
    sel.addEventListener("change", () => {
      const x = liste()[Number(sel.value)];
      sup.disabled = !x;
      if (!x || sel.value === "") return;
      d.format.hauteur = Number(x.h);
      if (champsFormat.hauteur) champsFormat.hauteur.value = d.format.hauteur;
      changer();
    });
    const ajout = h(
      "button",
      { type: "button", class: "btn petit", title: "Garder la hauteur ci-dessus avec un nom (référence du coffret, marque…)" },
      "+ Enregistrer…"
    );
    ajout.addEventListener("click", async () => {
      const n = await demanderTexte(
        "Nom de cette hauteur (" + String(d.format.hauteur).replace(".", ",") + " mm) : référence du coffret, marque…",
        ""
      );
      if (!n || !n.trim()) return;
      const l = liste().filter(x => x.nom.toLowerCase() !== n.trim().toLowerCase());
      l.push({ nom: n.trim(), h: d.format.hauteur });
      l.sort((u, v) => u.nom.localeCompare(v.nom, "fr", { numeric: true }));
      await garder(l).catch(erreur);
      remplir();
    });
    const sup = h("button", { type: "button", class: "btn petit", title: "Retirer la hauteur choisie de la liste" }, "🗑");
    sup.addEventListener("click", async () => {
      const k = Number(sel.value);
      const x = liste()[k];
      if (!x || !(await demanderOui("Retirer « " + x.nom + " » des hauteurs enregistrées ?"))) return;
      await garder(liste().filter((_, i) => i !== k)).catch(erreur);
      remplir();
    });
    remplir();
    return h(
      "div",
      { class: "champ" },
      h("span", {}, "Hauteurs enregistrées (coffret, marque)"),
      h("div", { style: "display:flex;gap:6px;align-items:center" }, sel, ajout, sup)
    );
  }
  const barre = h(
    "div",
    { class: "et-barre et-barre-compacte" },
    bTheme,
    h(
      "button",
      {
        class: "btn petit",
        title: "Hauteur des étiquettes, largeur d'un module, modules par rangée, installation",
        onclick: () => fenetreReglages(),
      },
      "⚙ Réglages"
    ),
    h(
      "label",
      { class: "sous", style: "white-space:nowrap", title: "Repère et calibre sous chaque étiquette, à l'écran (pas à l'impression)" },
      caseReperes,
      " Repères"
    )
  );
  // (réglages du tableau dans une fenêtre : appliqués à chaque changement)
  const reglages = h(
    "div",
    { class: "pile" },
    h("label", { class: "champ" }, h("span", {}, "Hauteur des étiquettes (mm)"), nombre("hauteur", 10, 80, 0.5)),
    hauteursNommees(),
    h("label", { class: "champ" }, h("span", {}, "Largeur d'un module (mm, 18 en général)"), nombre("pas", 9, 27, 0.1)),
    h("label", { class: "champ" }, h("span", {}, "Modules par rangée"), nombre("modules", 4, 36, 1)),
    h("label", { class: "champ" }, h("span", {}, "Installation"), selInstall),
    (() => {
      const c = h("input", { type: "checkbox", checked: ongletAlim });
      c.addEventListener("change", () => {
        ongletAlim = c.checked;
        try {
          localStorage.setItem("dfa_et_onglet_alim", ongletAlim ? "1" : "0");
        } catch (e) {
          /* */
        }
        majArmoires().catch(erreur);
      });
      return h(
        "label",
        { class: "case", title: "Plusieurs tableaux : « ← TD 1 Q5 » à côté du nom de chaque tableau, en haut (réglage de ce PC)" },
        c,
        " Onglets des tableaux : afficher par quoi ils sont alimentés"
      );
    })()
  );
  const fenetreReglages = () => {
    majBarre();
    ouvrirModale("Réglages du tableau", reglages, [h("button", { class: "btn principal", onclick: fermerModale }, "Fermer")], {
      largeur: "min(420px, 96vw)",
    });
  };
  majBarre();

  // glisser une étiquette à la souris (ou au doigt) : vers une autre place, dans la même rangée ou une autre
  let glisse = null,
    sansClic = false;
  const marque = h("div", { class: "et-insertion" });
  const viserPlace = (cx, cy) => {
    const el = document.elementFromPoint(cx, cy),
      bande = el && el.closest(".et-bande");
    if (!bande) return null;
    const r = Number(bande.dataset.r),
      rect = bande.getBoundingClientRect(),
      x = cx - rect.left;
    let acc = 0,
      i = 0;
    const mods = d.rangees[r].modules;
    for (; i < mods.length; i++) {
      const w = largeurDe(mods[i]) * d.format.pas * K;
      if (x < acc + w / 2) break;
      acc += w;
    }
    return { r, i, bande, x: acc };
  };
  const debutGlisse = (e, ri, i) => {
    if (e.button !== 0) return;
    glisse = { ri, i, sx: e.clientX, sy: e.clientY, actif: false, fantome: null };
    const bouger = ev => {
      if (!glisse) return;
      if (!glisse.actif) {
        if (Math.hypot(ev.clientX - glisse.sx, ev.clientY - glisse.sy) < 6) return;
        glisse.actif = true;
        const src = e.currentTarget || e.target.closest(".et-module");
        glisse.fantome = src ? src.cloneNode(true) : h("div");
        glisse.fantome.classList.add("et-fantome");
        document.body.append(glisse.fantome);
      }
      glisse.fantome.style.left = ev.clientX + 8 + "px";
      glisse.fantome.style.top = ev.clientY + 8 + "px";
      const v = viserPlace(ev.clientX, ev.clientY);
      if (v) {
        marque.style.left = v.x - 2 + "px";
        marque.style.height = d.format.hauteur * K + "px";
        v.bande.append(marque);
      } else marque.remove();
    };
    const fin = ev => {
      document.removeEventListener("pointermove", bouger);
      document.removeEventListener("pointerup", fin);
      const g = glisse;
      glisse = null;
      marque.remove();
      if (!g || !g.actif) return;
      g.fantome.remove();
      sansClic = true;
      setTimeout(() => (sansClic = false), 0);
      const v = viserPlace(ev.clientX, ev.clientY);
      if (!v) return;
      const src = d.rangees[g.ri].modules,
        [m] = src.splice(g.i, 1);
      let j = v.i;
      if (v.r === g.ri && g.i < j) j--;
      d.rangees[v.r].modules.splice(j, 0, m);
      sel = { r: v.r, i: j };
      changer();
    };
    document.addEventListener("pointermove", bouger);
    document.addEventListener("pointerup", fin);
  };

  // (case de la nomenclature validée — Tab, flèches : le navigateur a déjà quitté la case — : la table n'est pas refaite,
  //  sinon le curseur partait dans les menus)
  let nomenEnSaisie = false;
  const sansRefaireNomen = f => {
    nomenEnSaisie = true;
    try {
      f();
    } finally {
      nomenEnSaisie = false;
    }
  };
  function dessiner() {
    if (typeof vue !== "undefined" && vue === "schema" && schemaZone.isConnected) dessinerSchema();
    if (
      typeof vue !== "undefined" &&
      vue === "nomenclature" &&
      schemaZone.isConnected &&
      !nomenEnSaisie &&
      !schemaZone.contains(document.activeElement)
    )
      dessinerNomenclature();
    const T = theme(),
      f = d.format;
    // (la page ne bouge pas pendant qu'on redessine : sinon elle montait et descendait, ex. au + des modules)
    const fiche = rangeesZone.closest(".et-page"),
      haut = fiche ? fiche.scrollTop : 0;
    if (rangeesZone.isConnected) rangeesZone.style.minHeight = rangeesZone.offsetHeight + "px";
    rangeesZone.replaceChildren(
      ...d.rangees.map((r, ri) => {
        const pris = occupe(r),
          trop = pris > f.modules;
        const bande = h("div", {
          class: "et-bande",
          "data-r": ri,
          style: `width:${Math.max(f.modules, pris) * f.pas * K + 2}px;height:${f.hauteur * K + 2}px`,
        });
        let x = 0;
        // (option : repère et calibre sous chaque étiquette, à l'écran seulement)
        const reperes = montrerReperes
          ? h("div", { class: "et-reperes", style: `width:${Math.max(f.modules, pris) * f.pas * K + 2}px` })
          : null;
        r.modules.forEach((m, i) => {
          const L = largeurDe(m) * f.pas;
          if (reperes && m.genre !== "vide") {
            const cal = [
              (m.courbe && m.calibre ? m.courbe : "") + String(m.calibre || "").replace(/\s+/g, ""),
              m.sens ? String(m.sens).replace(/\s+/g, "") : "",
            ]
              .filter(Boolean)
              .join(" ");
            reperes.append(
              h(
                "div",
                {
                  class: "et-repere",
                  style: `left:${x * K}px;width:${L * K}px`,
                  title: (ET_APPAREILS[m.genre] || {})[etAppareil(m)] || "",
                },
                h("b", {}, m.rep || ""),
                cal ? h("span", {}, cal) : null
              )
            );
          }
          const b = h(
            "button",
            {
              type: "button",
              class:
                "et-module" +
                ((sel && sel.r === ri && sel.i === i) || multi.has(m) ? " choisi" : "") +
                (m.genre === "vide" ? " vide" : "") +
                (m.invisible ? " invisible" : ""),
              style: `left:${x * K}px;width:${L * K}px;height:${f.hauteur * K}px`,
              title:
                ([m.rep, (m.texte || "").replace(/\n/g, " ")].filter(Boolean).join(" · ") || ET_GENRES[m.genre]) +
                (m.picto && ET_PICTOS[m.picto] ? " — pictogramme : " + ET_PICTOS[m.picto][0] : "") +
                " — glisser pour déplacer ; Ctrl+clic : en choisir plusieurs",
              onclick: e => {
                if (sansClic) return;
                // (Ctrl ou Maj + clic : plusieurs étiquettes, pour les changer d'un coup)
                if (e.ctrlKey || e.metaKey || e.shiftKey) {
                  const cur = sel && d.rangees[sel.r] && d.rangees[sel.r].modules[sel.i];
                  if (cur && !multi.size) multi.add(cur);
                  if (multi.has(m) && multi.size > 1) multi.delete(m);
                  else multi.add(m);
                } else multi.clear();
                sel = { r: ri, i };
                dessiner();
              },
            },
            etDessinRangee([m], T, f, K)
          );
          b.addEventListener("pointerdown", e => debutGlisse(e, ri, i));
          bande.append(b);
          x += L;
        });
        // places libres : un appui ajoute un disjoncteur
        for (let k = pris; k < f.modules; k++)
          bande.append(
            h(
              "button",
              {
                type: "button",
                class: "et-libre",
                title: "Ajouter un disjoncteur ici",
                style: `left:${(x + (k - pris) * f.pas) * K}px;width:${f.pas * K}px;height:${f.hauteur * K}px`,
                onclick: () => {
                  // (à l'endroit cliqué : les places d'avant restent libres, en réserve)
                  for (let v = pris; v < k; v++) r.modules.push({ genre: "vide" });
                  r.modules.push(etNouveauModule("disj", d));
                  sel = { r: ri, i: r.modules.length - 1 };
                  changer();
                },
              },
              "+"
            )
          );
        return h(
          "div",
          { class: "et-rangee" + (r.invisible ? " et-invisible" : "") },
          h(
            "div",
            { class: "et-rangee-titre" },
            h("b", {}, "Rangée " + (ri + 1)),
            // (rangée invisible, comme dans Tiquettes : des appareils dans le tableau qui ne dépassent pas du plastron —
            //  au schéma et à la nomenclature, sans étiquette imprimée)
            (() => {
              const c = h("input", { type: "checkbox", checked: !!r.invisible });
              c.addEventListener("change", () => {
                if (c.checked) r.invisible = true;
                else delete r.invisible;
                changer();
              });
              return h(
                "label",
                {
                  class: "sous",
                  title: "Appareils qui ne dépassent pas du plastron : au schéma et à la nomenclature, sans étiquette imprimée",
                },
                c,
                " invisible"
              );
            })(),
            h(
              "span",
              { class: trop ? "erreur" : "sous" },
              " " + String(pris).replace(".", ",") + " / " + f.modules + " modules" + (trop ? " : trop large" : "")
            ),
            h(
              "button",
              {
                class: "btn petit",
                title: "Monter la rangée",
                disabled: !ri,
                onclick: () => {
                  [d.rangees[ri - 1], d.rangees[ri]] = [d.rangees[ri], d.rangees[ri - 1]];
                  sel = null;
                  changer();
                },
              },
              "↑"
            ),
            h(
              "button",
              {
                class: "btn petit",
                title: "Descendre la rangée",
                disabled: ri === d.rangees.length - 1,
                onclick: () => {
                  [d.rangees[ri + 1], d.rangees[ri]] = [d.rangees[ri], d.rangees[ri + 1]];
                  sel = null;
                  changer();
                },
              },
              "↓"
            ),
            h(
              "button",
              {
                class: "btn petit",
                title: "Supprimer la rangée",
                onclick: async () => {
                  if (r.modules.length && !(await demanderOui("Supprimer la rangée " + (ri + 1) + " et ses étiquettes ?"))) return;
                  d.rangees.splice(ri, 1);
                  if (!d.rangees.length) d.rangees.push({ modules: [] });
                  sel = null;
                  changer();
                },
              },
              "✕"
            )
          ),
          bande,
          reperes
        );
      }),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            d.rangees.push({ modules: [] });
            changer();
          },
        },
        "+ Rangée"
      )
    );
    rangeesZone.style.minHeight = "";
    if (fiche && fiche.scrollTop !== haut) fiche.scrollTop = haut;
    majPanneau();
    majBoutonsHisto();
  }

  const champ = (lib, el, aide) => h("label", { class: "champ" }, h("span", {}, lib), el, aide ? h("span", { class: "sous" }, aide) : null);
  let figerPanneau = false;
  let panneauDansFenetre = false; // (panneau montré dans une fenêtre, depuis la nomenclature)
  // panneau près de l'étiquette : à droite du module, avec un écart (la place libre d'après reste cliquable), entier à
  // l'écran ; sinon à droite des rangées
  function placerPanneau() {
    if (panneauDansFenetre) {
      panneau.classList.remove("pres", "cache");
      panneau.style.left = panneau.style.top = panneau.style.width = panneau.style.maxHeight = "";
      return;
    }
    panneau.classList.toggle("pres", pres && !!sel);
    panneau.classList.toggle("cache", pres && !sel);
    if (panneau.parentNode !== corps) corps.append(panneau);
    if (pres && sel) {
      // (dans le cadre de la page, pas dans la zone des rangées qui défile : rien n'est rogné)
      const b = rangeesZone.querySelector(".et-module.choisi");
      if (!b) return;
      const rc = corps.getBoundingClientRect(),
        rb = b.getBoundingClientRect(),
        lp = Math.min(380, corps.clientWidth - 8),
        ecart = Math.max(40, d.format.pas * K * 1.6); // (un peu plus d'un module : le « + » d'après reste à portée)
      panneau.style.width = lp + "px";
      panneau.style.maxHeight = "";
      // (à droite du module ; s'il n'y a pas la place, à sa gauche)
      let x = rb.right - rc.left + ecart;
      if (x + lp > corps.clientWidth) x = rb.left - rc.left - lp - ecart;
      panneau.style.left = Math.max(0, x) + "px";
      // (en hauteur : entier dans la partie visible, sous l'en-tête de la fiche, au plus près du module)
      const fiche = panneau.closest(".et-page");
      const ent = fiche && fiche.querySelector(".entete-fiche");
      const hautVisible = Math.max(ent ? ent.getBoundingClientRect().bottom : 0, fiche ? fiche.getBoundingClientRect().top : 0) + 8,
        basVisible = innerHeight - 8;
      const hp = Math.min(panneau.scrollHeight, basVisible - hautVisible);
      panneau.style.maxHeight = hp + "px";
      let y = rb.top;
      if (y + hp > basVisible) y = basVisible - hp;
      if (y < hautVisible) y = hautVisible;
      panneau.style.top = y - rc.top + "px";
    } else panneau.style.left = panneau.style.top = panneau.style.width = "";
    hauteurPanneau();
  }
  // (panneau à droite des rangées : sur PC, entièrement affiché (resserré pour tenir) ; sur tablette, il défile s'il le faut)
  function hauteurPanneau() {
    if (!panneau.isConnected && !document.body.contains(rangeesZone)) {
      window.removeEventListener("scroll", hauteurPanneau, true);
      return window.removeEventListener("resize", hauteurPanneau);
    }
    if (!panneau.isConnected) return;
    // (panneau dans une fenêtre, depuis la nomenclature : c'est la fenêtre qui défile — il rétrécissait en défilant)
    if (panneauDansFenetre) return (panneau.style.maxHeight = "");
    if (pres) return; // (panneau « à côté » : sa hauteur est réglée en le plaçant)
    // (vue Étiquettes : la page ne défile pas, le panneau tient dans sa colonne et défile en lui-même — CSS)
    if (panneau.closest(".et-vue-etiquettes")) return (panneau.style.maxHeight = panneau.style.top = "");
    // (pas plus haut que la partie visible de la page : sinon, collé en haut, il remontait avec le bas des rangées et
    //  on ne voyait plus son haut ; il défile alors en lui-même)
    const fiche = panneau.closest(".et-page") || document.documentElement;
    const rf = fiche.getBoundingClientRect(),
      haut = Math.max(0, rf.top);
    // (et la place sous les rangées, en bas de la page : le panneau ne descend pas plus bas que les rangées)
    const sous = Math.max(0, fiche.scrollHeight - (corps.getBoundingClientRect().bottom - rf.top + fiche.scrollTop));
    // (sous l'en-tête de la fiche, qui reste collé en haut)
    const ent = fiche.querySelector(".entete-fiche");
    const dessus = ent ? Math.max(0, ent.getBoundingClientRect().bottom - Math.max(0, rf.top)) : 0;
    panneau.style.top = dessus + 8 + "px";
    panneau.style.maxHeight = Math.max(260, innerHeight - haut - dessus - 16 - sous) + "px";
  }
  window.addEventListener("scroll", hauteurPanneau, true);
  window.addEventListener("resize", hauteurPanneau);
  // (plusieurs étiquettes choisies : les supprimer d'un coup, après confirmation)
  async function supprimerMulti() {
    const mods = [...multi];
    if (!(await demanderOui("Supprimer ces " + mods.length + " étiquettes (" + mods.map(o => o.rep || "?").join(", ") + ") ?"))) return;
    for (const rg of d.rangees) rg.modules = rg.modules.filter(o => !multi.has(o));
    multi.clear();
    sel = null;
    changer();
  }
  function panneauMulti() {
    const mods = [...multi];
    const ap = etAppareil(mods[0]);
    const meme = mods.every(o => o.genre === mods[0].genre && etAppareil(o) === ap);
    const titre = h(
      "div",
      { class: "et-panneau-titre" },
      h("h4", {}, mods.length + " étiquettes choisies"),
      h("button", { class: "btn petit danger", title: "Supprimer ces étiquettes (Suppr)", onclick: () => supprimerMulti() }, "🗑"),
      h("button", { class: "btn petit", title: "Ne plus en choisir plusieurs (Échap)", onclick: () => (multi.clear(), dessiner()) }, "✕")
    );
    if (!meme) {
      panneau.replaceChildren(
        titre,
        h(
          "p",
          { class: "sous" },
          "Ce ne sont pas toutes le même appareil : pour les changer d'un coup, choisissez (Ctrl+clic) des étiquettes du même appareil."
        )
      );
      return placerPanneau();
    }
    // (valeur commune, sinon vide « (différents) » ; une valeur tapée va à toutes, un champ laissé vide ne change rien)
    const commun = cle => {
      const v = mods.map(o => o[cle] || "");
      return v.every(x => x === v[0]) ? v[0] : null;
    };
    const appliquer = (cle, v) => {
      for (const o of mods) {
        if (v === "" || v === null || v === undefined) delete o[cle];
        else o[cle] = v;
      }
      figerPanneau = true;
      dessiner();
      figerPanneau = false;
      enregistrer();
    };
    const champTexte = (lib, cle, ex) => {
      const c = commun(cle);
      const i = h("input", { type: "text", value: c || "", placeholder: c === null ? "(différents)" : ex || "" });
      i.addEventListener("change", () => {
        if (cle === "poles") for (const o of mods) i.value.trim() ? (o.poles_manuel = true) : delete o.poles_manuel;
        if (i.value.trim() || c !== null) appliquer(cle, i.value.trim());
      });
      return champ(lib, i);
    };
    const cc = commun("couleur");
    const coul = h("input", {
      type: "color",
      value: cc || etCouleur({ ...mods[0], couleur: "" }, theme()).fond,
      style: "width:46px;height:28px;padding:0",
    });
    coul.addEventListener("input", () => appliquer("couleur", coul.value));
    const diff = mods[0].genre === "diff" || ap === "disj_differentiel";
    panneau.replaceChildren(
      titre,
      h(
        "p",
        { class: "sous", style: "margin:0" },
        (ET_APPAREILS[mods[0].genre] || {})[ap] || ap,
        " : ",
        mods.map(o => o.rep || "?").join(", ")
      ),
      h(
        "div",
        { class: "pile" },
        champTexte("Type de circuit, désignation", "texte", "Prises, Éclairage…"),
        champTexte("Calibre", "calibre", "16 A"),
        mods[0].genre === "disj" || mods[0].genre === "general" ? champTexte("Courbe", "courbe", "C") : null,
        diff ? champTexte("Sensibilité", "sens", "30 mA") : null,
        diff ? champTexte("Type", "type", "AC, A, F…") : null,
        champTexte("Pôles", "poles", "1P+N"),
        mods[0].genre === "disj" ? champTexte("Section (mm²)", "section", "auto") : null,
        h(
          "div",
          { style: "display:flex;gap:8px;align-items:center;flex-wrap:wrap" },
          h("span", { class: "sous" }, "Couleur"),
          coul,
          h("button", { class: "btn petit", onclick: () => appliquer("couleur", "") }, "Couleur du thème")
        )
      ),
      h("p", { class: "sous" }, "Un champ laissé vide ne change rien. Ctrl+clic sur une étiquette : l'ajouter ou la retirer.")
    );
    placerPanneau();
  }
  function majPanneau() {
    if (figerPanneau) return;
    // (plusieurs étiquettes choisies : le panneau des changements en une fois)
    const tousModules = new Set(d.rangees.flatMap(x => x.modules));
    for (const o of [...multi]) if (!tousModules.has(o)) multi.delete(o);
    if (multi.size > 1) return panneauMulti();
    const r = sel && d.rangees[sel.r],
      m = r && r.modules[sel.i];
    const bascule = h(
      "button",
      {
        class: "btn petit",
        title: pres ? "Afficher ce panneau à droite des rangées" : "Afficher ce panneau juste à côté de l'étiquette choisie",
        onclick: () => {
          pres = !pres;
          try {
            localStorage.setItem("dfa_et_panneau", pres ? "pres" : "droite");
          } catch (e) {
            /* */
          }
          majPanneau();
        },
      },
      pres ? "⇥ À droite" : "⇲ À côté"
    );
    if (panneauDansFenetre) bascule.style.display = "none"; // (dans la fenêtre : pas de choix de place)
    if (!m) {
      sel = null;
      panneau.replaceChildren(
        h("div", { class: "et-panneau-titre" }, h("h4", {}, "Étiquette"), bascule),
        h(
          "p",
          { class: "sous" },
          "Cliquez une étiquette pour la modifier (glissez-la pour la déplacer), ou un « + » pour ajouter un disjoncteur. Les étiquettes sont à l'échelle de l'impression. Ctrl+Z : annuler."
        )
      );
      placerPanneau();
      return;
    }
    const maj = (cle, v) => {
      if (v === "" || v === null || v === undefined) delete m[cle];
      else m[cle] = v;
      dessiner();
      enregistrer();
    };
    // (annotation mise en valeur sur l'étiquette — coupure générale… — : un bouton « Style », comme le thème, ouvre une
    //  petite bulle : couleur, taille, gras ; le panneau garde sa place)
    const boutonStyleAnnotation = mo => {
      const actif = () => !!(mo.desc_couleur || mo.desc_taille || mo.desc_gras);
      const b = h("button", {
        type: "button",
        class: "btn petit et-style-annot",
        title: "Mettre l'annotation en valeur sur l'étiquette : couleur, taille, gras",
      });
      const majBouton = () =>
        b.replaceChildren(
          h("span", {
            style: `display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px;vertical-align:-1px;background:${mo.desc_couleur || "transparent"};border:1px solid var(--bord)`,
          }),
          actif() ? "Style ●" : "Style…"
        );
      majBouton();
      const appliquer = () => {
        figerPanneau = true;
        dessiner();
        figerPanneau = false;
        enregistrer();
        majBouton();
      };
      b.addEventListener("click", e => {
        e.preventDefault();
        e.stopPropagation();
        const vieille = document.querySelector(".et-bulle-annot");
        if (vieille) {
          vieille.remove();
          return;
        }
        const coul = h("input", { type: "color", value: mo.desc_couleur || "#000000", style: "width:42px;height:26px;padding:0" });
        coul.addEventListener("input", () => {
          mo.desc_couleur = coul.value;
          appliquer();
        });
        const taille = h(
          "select",
          { title: "Taille de l'annotation sur l'étiquette (au plus : un texte trop long est réduit pour tenir)" },
          ...[
            ["", "taille normale"],
            ["0.8", "plus petite"],
            ["1.25", "plus grande"],
            ["1.5", "grande"],
            ["2", "très grande"],
          ].map(([v, l]) => h("option", { value: v, selected: String(mo.desc_taille || "") === v }, l))
        );
        taille.addEventListener("change", () => {
          if (taille.value) mo.desc_taille = Number(taille.value);
          else delete mo.desc_taille;
          appliquer();
        });
        const gras = h("input", { type: "checkbox", checked: !!mo.desc_gras });
        gras.addEventListener("change", () => {
          if (gras.checked) mo.desc_gras = true;
          else delete mo.desc_gras;
          appliquer();
        });
        const bulle = h(
          "div",
          { class: "et-bulle-annot" },
          h("div", { class: "sous", style: "font-weight:600" }, "Style de l'annotation"),
          h("label", { class: "sous", style: "display:flex;gap:6px;align-items:center" }, coul, "couleur"),
          taille,
          h("label", { class: "sous", style: "display:flex;gap:4px;align-items:center" }, gras, "gras"),
          h(
            "button",
            {
              type: "button",
              class: "btn petit",
              onclick: () => {
                delete mo.desc_couleur;
                delete mo.desc_taille;
                delete mo.desc_gras;
                coul.value = "#000000";
                taille.value = "";
                gras.checked = false;
                appliquer();
              },
            },
            "Normale"
          )
        );
        document.body.append(bulle);
        const r = b.getBoundingClientRect();
        bulle.style.left = Math.max(8, Math.min(innerWidth - bulle.offsetWidth - 8, r.left)) + "px";
        bulle.style.top = Math.min(innerHeight - bulle.offsetHeight - 8, r.bottom + 4) + "px";
        const fermer = ev => {
          if (ev.type === "keydown" ? ev.key !== "Escape" : bulle.contains(ev.target)) return;
          bulle.remove();
          document.removeEventListener("mousedown", fermer, true);
          document.removeEventListener("keydown", fermer, true);
        };
        setTimeout(() => {
          document.addEventListener("mousedown", fermer, true);
          document.addEventListener("keydown", fermer, true);
        });
      });
      return b;
    };
    // (pendant la frappe : les étiquettes sont redessinées, pas le panneau, qui garde le curseur)
    // (repère tapé : les liens le suivent à chaque touche — tant que le nouveau n'est pas pris par un autre appareil — ;
    //  à la sortie du champ, les autres tableaux de l'installation alimentés par ce départ suivent aussi)
    let repLiens = m.rep || "",
      repDebut = m.rep || "";
    const surFrappe = (cle, el) => {
      if (cle === "rep") {
        el.addEventListener("focus", () => (repDebut = repLiens = m.rep || ""));
        el.addEventListener("change", () => {
          if (repDebut && repLiens && repDebut !== repLiens) renommerAilleurs(repDebut, repLiens).catch(erreur);
          repDebut = repLiens;
        });
      }
      el.addEventListener("input", () => {
        if (el.value) m[cle] = el.value;
        else delete m[cle];
        if (cle === "rep" && m.rep) {
          const pris = d.rangees.some(r => r.modules.some(o => o !== m && o.genre !== "vide" && o.rep === m.rep));
          if (!pris) {
            etRenommerRepere(d, repLiens, m.rep);
            repLiens = m.rep;
          }
        }
        if (cle === "texte") {
          // (type de circuit tapé : il ne suit plus le pictogramme ; le pictogramme suit le texte tant qu'on ne l'a pas choisi)
          delete m.texte_auto;
          if (m.genre === "disj" && (!m.picto || m.picto_auto)) {
            const pg = etPictoDuTexte(el.value);
            if (pg) Object.assign(m, { picto: pg, picto_auto: true });
            else if (m.picto_auto) {
              delete m.picto;
              delete m.picto_auto;
            }
          }
        }
        figerPanneau = true;
        dessiner();
        figerPanneau = false;
        enregistrer();
      });
    };
    const texte = (cle, ph) => {
      const i = h("input", { type: "text", value: m[cle] || "", placeholder: ph || "" });
      surFrappe(cle, i);
      return i;
    };
    const zoneTexte = (cle, ph, lignes) => {
      const i = h("textarea", { rows: lignes || 2, placeholder: ph || "", style: "resize:vertical" });
      i.value = m[cle] || "";
      surFrappe(cle, i);
      return i;
    };
    const liste = (cle, valeurs, ph) => {
      const i = h("input", { type: "text", value: m[cle] || "", placeholder: ph || "", style: "width:100%;min-width:0" });
      if (typeof listeDeroulante === "function") listeDeroulante(i, valeurs);
      i.addEventListener("change", () => {
        if (cle === "calibre") delete m.calibre_auto; // (tapé : il ne suit plus le pictogramme)
        if (cle === "poles") {
          // (pôles tapés : ils ne suivent plus la largeur ; effacés : ils la suivent de nouveau)
          if (i.value.trim()) m.poles_manuel = true;
          else delete m.poles_manuel;
        }
        maj(cle, i.value.trim());
      });
      return i;
    };
    const genre = etSelectAppareil(m);
    genre.addEventListener("change", () => {
      etAppliquerChoix(d, m, genre.value);
      dessiner();
      enregistrer();
    });
    const largeur = h("span", { style: "font-weight:600;min-width:40px;text-align:center" }, String(largeurDe(m)).replace(".", ","));
    // (largeur du module : souvent changée, en haut du panneau, à droite des options)
    const largeurCtl = h(
      "div",
      { style: "display:flex;gap:6px;align-items:center;margin-left:auto" },
      h("span", { class: "sous" }, "Largeur"),
      h(
        "button",
        {
          class: "btn petit",
          onclick: () => {
            m.largeur = Math.max(0.5, largeurDe(m) - 0.5);
            etMajPolesLargeur(d, m);
            changer();
          },
        },
        "−"
      ),
      largeur,
      h(
        "button",
        {
          class: "btn petit",
          onclick: () => {
            m.largeur = Math.min(8, largeurDe(m) + 0.5);
            etMajPolesLargeur(d, m);
            changer();
          },
        },
        "+"
      )
    );
    const pictos = h(
      "div",
      { class: "et-pictos" },
      Object.entries(ET_PICTOS).map(([k, [lib]]) =>
        h(
          "button",
          {
            type: "button",
            class: "et-picto" + ((Array.isArray(m.pictos) ? m.pictos.includes(k) : (m.picto || "aucun") === k) ? " choisi" : ""),
            title: lib + (ET_CALIBRE_PICTO[k] ? " (" + ET_CALIBRE_PICTO[k] + " A conseillé)" : ""),
            onclick: () => {
              if (Array.isArray(m.pictos)) {
                // (circuit mixte : chaque clic ajoute ou retire un pictogramme, 3 au plus ; type de circuit et calibre
                //  ne changent pas)
                if (k === "aucun") m.pictos = [];
                else if (m.pictos.includes(k)) m.pictos = m.pictos.filter(x => x !== k);
                else if (m.pictos.length < 3) m.pictos.push(k);
                if (m.pictos.length) m.picto = m.pictos[0];
                else delete m.picto;
                delete m.picto_auto;
                dessiner();
                enregistrer();
                return;
              }
              if (k === "aucun") delete m.picto;
              else m.picto = k;
              delete m.picto_auto;
              // (type de circuit d'après le pictogramme, tant qu'il n'a pas été tapé : « Prises », « Éclairage »…)
              if (m.genre === "disj" && (!m.texte || m.texte_auto)) {
                if (k === "aucun") {
                  delete m.texte;
                  delete m.texte_auto;
                } else Object.assign(m, { texte: ET_PICTOS[k][0], texte_auto: true });
              }
              // (calibre conseillé pour ce genre d'appareil, s'il n'y en a pas encore)
              // (calibre conseillé : tant qu'il n'a pas été tapé, il suit le pictogramme)
              if (m.genre === "disj" && (!m.calibre || m.calibre_auto)) {
                if (ET_CALIBRE_PICTO[k]) {
                  m.calibre = ET_CALIBRE_PICTO[k] + " A";
                  m.calibre_auto = true;
                } else if (m.calibre_auto) {
                  delete m.calibre;
                  delete m.calibre_auto;
                }
              }
              dessiner();
              enregistrer();
            },
          },
          k === "aucun" ? "∅" : etPicto(k, 22)
        )
      )
    );
    // couleur de l'étiquette (zones « couleur » du thème) : la sienne, sinon celle de sa fonction ou de son type
    const coul = h("input", {
      type: "color",
      value: m.couleur || etCouleur({ ...m, couleur: "" }, theme()).fond,
      style: "width:46px;height:28px;padding:0",
    });
    coul.addEventListener("input", () => {
      m.couleur = coul.value;
      figerPanneau = true;
      dessiner();
      figerPanneau = false;
      enregistrer();
    });
    // (pastilles : les couleurs déjà données à d'autres étiquettes de ce tableau, pour reprendre exactement la même)
    const dejaVues = [
      ...new Set(
        d.rangees
          .flatMap(x => x.modules.map(o => o.couleur))
          .filter(c => /^#[0-9a-f]{6}$/i.test(c || ""))
          .map(c => c.toLowerCase())
      ),
    ].slice(0, 16);
    const pastilles = h(
      "div",
      { class: "et-pastilles" },
      dejaVues.map(c =>
        h("button", {
          type: "button",
          class: "et-pastille" + (m.couleur && m.couleur.toLowerCase() === c ? " choisi" : ""),
          title: c,
          style: "background:" + c,
          onclick: () => maj("couleur", c),
        })
      )
    );
    const deplacer = dir => {
      const j = sel.i + dir;
      if (j < 0 || j >= r.modules.length) return;
      [r.modules[j], r.modules[sel.i]] = [r.modules[sel.i], r.modules[j]];
      sel = { r: sel.r, i: j };
      changer();
    };
    const versRangee = dir => {
      const k = sel.r + dir;
      if (k < 0 || k >= d.rangees.length) return;
      r.modules.splice(sel.i, 1);
      if (dir > 0) d.rangees[k].modules.unshift(m);
      else d.rangees[k].modules.push(m);
      sel = { r: k, i: dir > 0 ? 0 : d.rangees[k].modules.length - 1 };
      changer();
    };
    const secAuto = m.genre === "disj" ? etSectionAuto(m) : "";
    const tri = (d.installation || "mono") !== "mono";
    panneau.replaceChildren(
      h(
        "div",
        { class: "et-panneau-titre" },
        h("h4", {}, (m.rep || "Étiquette") + " · rangée " + (sel.r + 1)),
        bascule,
        pres ? h("button", { class: "btn petit", title: "Fermer (Échap)", onclick: () => ((sel = null), dessiner()) }, "✕") : null
      ),
      champ("Appareil", genre),
      (() => {
        // (option : appareil général, en tête du tableau ; tête d'un groupe de départs pour un disjoncteur différentiel)
        const ap = m.genre === "vide" ? "" : etAppareil(m);
        const peutGeneral = ap && ap !== "agcp" && ET_APPAREILS.general[ap];
        const peutTete = ap === "disj_differentiel" && m.genre !== "general";
        if (m.genre === "vide") return "";
        const ligne = (lib, coche, changer, aide) => {
          const c = h("input", { type: "checkbox", checked: coche });
          c.addEventListener("change", () => changer(c.checked));
          return h("label", { class: "et-impr-sous", title: aide || "" }, c, " " + lib);
        };
        // (module invisible : dans le tableau sans dépasser du plastron — au schéma et à la nomenclature, étiquette
        //  imprimée vierge, sa place gardée)
        const invisible = ligne(
          "Pas d'étiquette",
          !!m.invisible,
          c => {
            if (c) m.invisible = true;
            else delete m.invisible;
            dessiner();
            enregistrer();
          },
          "L'appareil ne dépasse pas du plastron : il est au schéma et à la nomenclature ; son étiquette est imprimée vierge, sa place gardée"
        );
        const vers = g => {
          const avant = etPrefixe(m);
          m.genre = g;
          etMajRepere(d, m, avant);
          if (!m.largeur || m.largeur === ET_LARGEUR[g]) delete m.largeur;
          if (etPolesDefaut(d, g)) m.poles = etPolesDefaut(d, g);
          dessiner();
          enregistrer();
        };
        return h(
          "div",
          { style: "display:flex;flex-direction:column;gap:4px" },
          // (« Pas d'étiquette » et la largeur du module sur la même ligne, la largeur à droite)
          h("div", { style: "display:flex;gap:10px;align-items:center" }, invisible, largeurCtl),
          peutGeneral
            ? ligne("Appareil général (en tête du tableau)", m.genre === "general", c => vers(c ? "general" : ET_GENRE_BASE[ap] || "disj"))
            : "",
          peutTete ? ligne("Tête de groupe (protège les départs qui suivent)", m.genre === "diff", c => vers(c ? "diff" : "disj")) : ""
        );
      })(),
      m.genre === "vide"
        ? h("p", { class: "sous" }, "Place libre : étiquette vierge (réserve).")
        : h(
            "div",
            { class: "pile" },
            h(
              "div",
              { style: "display:grid;grid-template-columns:1fr 2fr;gap:6px 10px" },
              champ("Repère", texte("rep", "Q1")),
              champ("Type de circuit, désignation", zoneTexte("texte", "Prises", 1))
            ),
            h(
              "div",
              { style: "display:grid;grid-template-columns:3fr 2fr;gap:6px 10px" },
              h(
                "div",
                { class: "champ" },
                h("span", { style: "display:flex;align-items:center;gap:6px" }, "Annotation (pièces…)", boutonStyleAnnotation(m)),
                zoneTexte("desc", "Séjour, entrée…", 3)
              ),
              h(
                "label",
                { class: "champ", title: "Écrite à côté du symbole dans le schéma : tension d'une bobine…" },
                h("span", {}, "Note au schéma"),
                texte("note", "230 V…")
              )
            ),
            m.genre === "autre" && etSymboleSchema(m) === "autre"
              ? champ("Texte dans le symbole (schéma : un rectangle, 2 lignes au plus)", texte("sym_texte", "ex. PAC, VE, Prise mod."))
              : null,
            h(
              "div",
              { style: "display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px 10px" },
              champ(
                "Calibre" + (m.calibre_auto ? " (conseillé)" : ""),
                liste("calibre", ["2 A", "6 A", "10 A", "16 A", "20 A", "25 A", "32 A", "40 A", "63 A"])
              ),
              champ("Pôles", liste("poles", ["1P", "1P+N", "2P", "3P", "3P+N", "4P"], etPolesDefaut(d, m.genre))),
              champ("Section (mm²)", liste("section", ["1,5", "2,5", "4", "6", "10", "16", "-"], secAuto ? "auto : " + secAuto : ""))
            ),
            // (appareil différentiel — interrupteur, disjoncteur différentiel, AGCP —, quelle que soit sa place)
            ["inter_differentiel", "disj_differentiel", "agcp"].includes(etAppareil(m))
              ? h(
                  "div",
                  { style: "display:grid;grid-template-columns:1fr 1fr;gap:6px 10px" },
                  champ("Sensibilité", liste("sens", ["30 mA", "300 mA", "500 mA"])),
                  champ("Type", liste("type", ["AC", "A", "F", "B", "Hpi"]))
                )
              : null,
            (() => {
              // (appareil précis : symbole du schéma et nomenclature ; courbe ; contacts d'un contacteur…)
              const ap = etAppareil(m),
                liste2 = ET_APPAREILS[m.genre] || {};
              const sAp = h(
                "select",
                {},
                Object.entries(liste2).map(([k, l]) => h("option", { value: k }, l))
              );
              sAp.value = ap;
              sAp.addEventListener("change", () => {
                const avant = etPrefixe(m);
                m.appareil = sAp.value;
                etMajRepere(d, m, avant);
                dessiner();
                enregistrer();
              });
              const avecCourbe = ap === "disjoncteur" || ap === "disj_differentiel" || ap === "agcp";
              const avecContacts = ET_A_CONTACTS.includes(ap);
              // (récepteurs, courbe, phase : sur une ligne, sous calibre, pôles, section — rien que ce qui sert)
              const cases = [
                (m.genre === "disj" || m.genre === "autre") && !avecContacts
                  ? (() => {
                      const i = h("input", { type: "number", min: 0, max: 99, step: 1, value: m.recepteurs ?? "" });
                      i.addEventListener("change", () => maj("recepteurs", i.value === "" ? "" : Math.max(0, parseInt(i.value, 10) || 0)));
                      return champ("Récepteurs", i);
                    })()
                  : null,
                avecCourbe ? champ("Courbe", liste("courbe", ["B", "C", "D"], "C")) : null,
                tri && m.genre === "disj" ? champ("Phase", liste("phase", ["L1", "L2", "L3", "L1 L2 L3"])) : null,
              ].filter(Boolean);
              return cases.length ? h("div", { style: "display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px 10px" }, ...cases) : null;
            })(),
            m.genre !== "general"
              ? (() => {
                  // (schéma : de quel appareil part ce départ ; « auto » : le dernier différentiel avant lui)
                  const amont = d.rangees.flatMap(x => x.modules).filter(o => o !== m && o.genre !== "vide" && o.rep);
                  const sa = h(
                    "select",
                    {},
                    h("option", { value: "" }, m.genre === "diff" ? "auto (le général)" : "auto (le différentiel qui le précède)"),
                    amont.map(o => h("option", { value: o.rep }, etLibelleChoix(o))),
                    // (bobine alimentée d'ailleurs — un disjoncteur d'un autre tableau, d'un autre bâtiment — : un trait libre
                    //  au schéma, avec la provenance tapée)
                    ET_A_CONTACTS.includes(etAppareil(m)) ? h("option", { value: "__ext" }, "Autre (hors de ce tableau)…") : null
                  );
                  sa.value = m.alim_ext ? "__ext" : m.parent || "";
                  const prov = h("input", {
                    type: "text",
                    value: m.alim_ext || "",
                    placeholder: "Provenance, ex. TD bâtiment B · Q5",
                    style: "margin-top:4px;" + (m.alim_ext ? "" : "display:none"),
                  });
                  prov.addEventListener("change", () => {
                    m.alim_ext = prov.value.trim() || "Autre tableau";
                    prov.value = m.alim_ext;
                    dessiner();
                    enregistrer();
                  });
                  sa.addEventListener("change", () => {
                    if (sa.value === "__ext") {
                      delete m.parent;
                      m.alim_ext = prov.value.trim() || "Autre tableau";
                      prov.value = m.alim_ext;
                      prov.style.display = "";
                      prov.focus();
                      prov.select();
                      dessiner();
                      enregistrer();
                      return;
                    }
                    delete m.alim_ext;
                    prov.style.display = "none";
                    maj("parent", sa.value);
                  });
                  return champ(
                    etAppareil(m) === "horloge"
                      ? "Alimentation de l'horloge (moteur)"
                      : ET_A_CONTACTS.includes(etAppareil(m))
                        ? "Alimentation de la bobine (circuit de commande)"
                        : "Alimenté par",
                    h("div", { style: "display:flex;flex-direction:column" }, sa, prov)
                  );
                })()
              : null,
            etAppareil(m) === "compteur"
              ? (() => {
                  // (compteur de sous-comptage : les circuits qu'il compte — au schéma, un tore et son repère sur leur ligne)
                  const deps = d.rangees
                    .flatMap(x => x.modules)
                    .filter(o => o !== m && o.rep && ["disj", "diff", "general"].includes(o.genre));
                  const pris = new Set(Array.isArray(m.compte) ? m.compte : []);
                  const cases = deps.map(o => {
                    const c = h("input", { type: "checkbox", checked: pris.has(o.rep) });
                    c.addEventListener("change", () => {
                      const l = new Set(Array.isArray(m.compte) ? m.compte : []);
                      if (c.checked) l.add(o.rep);
                      else l.delete(o.rep);
                      // (dans l'ordre des rangées)
                      const ordre = deps.map(x => x.rep).filter(x => l.has(x));
                      if (ordre.length) m.compte = ordre;
                      else delete m.compte;
                      figerPanneau = true;
                      dessiner();
                      figerPanneau = false;
                      enregistrer();
                    });
                    return h("label", { class: "sous", style: "display:flex;gap:6px;align-items:center" }, c, etLibelleChoix(o));
                  });
                  return champ(
                    "Circuits comptés (au schéma : un tore et " + (m.rep || "le repère") + " sur leur ligne)",
                    h("div", { style: "display:flex;flex-direction:column;gap:2px;max-height:180px;overflow:auto" }, ...cases)
                  );
                })()
              : null,
            ET_A_CONTACTS.includes(etAppareil(m))
              ? (() => {
                  // (circuit de puissance : le départ dont la ligne passe par les contacts de cet appareil)
                  const deps = d.rangees
                    .flatMap(x => x.modules)
                    .filter(o => o !== m && o.rep && (o.genre === "disj" || o.genre === "autre") && etAppareil(o) !== "horloge");
                  // (une ligne par contact : à fermeture (NO) ou à ouverture (NF), et le départ qui passe par lui)
                  const contacts = etContactsListe(d, m);
                  const perePanneau = etPeres(d);
                  const appliquer = () => {
                    // (une bobine alimentée par un départ qui passe par un contact de m reste commandée par m)
                    const pere = etPeres(d);
                    deps.forEach(o => {
                      if (
                        o.commande === m.rep &&
                        !(ET_A_CONTACTS.includes(etAppareil(o)) && contacts.some(c => c.dep && c.dep === pere.get(o)))
                      )
                        delete o.commande;
                    });
                    for (const c of contacts) {
                      const o = deps.find(x => x.rep === c.dep);
                      if (o) o.commande = m.rep;
                      else c.dep = "";
                    }
                    m.contacts = contacts.map(c => ({ t: c.t, dep: c.dep || "", ...(c.lib && c.dep ? { lib: c.lib } : {}) }));
                    m.contacts_no = contacts.filter(c => c.t !== "NF").length;
                    m.contacts_nf = contacts.filter(c => c.t === "NF").length;
                    dessiner();
                    enregistrer();
                  };
                  const lignesC = contacts.map((c, k) => {
                    const st = h("select", { style: "width:72px" }, h("option", { value: "NO" }, "NO"), h("option", { value: "NF" }, "NF"));
                    st.value = c.t === "NF" ? "NF" : "NO";
                    st.title = "NO : contact à fermeture ; NF : à ouverture";
                    st.addEventListener("change", () => ((c.t = st.value), appliquer()));
                    const sd = h(
                      "select",
                      { style: "flex:1;min-width:0" },
                      h("option", { value: "" }, "— aucun départ —"),
                      // (une bobine commandée par ce contact : le contact est sur le départ qui alimente la bobine —
                      //  « Q1 → bobine de KM1 » —, pas alimenté par le contacteur)
                      deps.map(o =>
                        h(
                          "option",
                          { value: o.rep },
                          ET_A_CONTACTS.includes(etAppareil(o)) && etAppareil(o) !== "horloge"
                            ? (perePanneau.get(o) ? perePanneau.get(o) + " → " : "") + "bobine de " + o.rep
                            : etLibelleChoix(o)
                        )
                      )
                    );
                    sd.value = c.dep || "";
                    sd.addEventListener("change", () => {
                      // (un même départ peut passer par plusieurs contacts — ex. NO voyant vert, NF voyant rouge)
                      c.dep = sd.value;
                      appliquer();
                    });
                    // (plusieurs contacts sur un même départ : ce que chacun alimente, écrit sous son contact au schéma)
                    const partage = c.dep && contacts.some(x => x !== c && x.dep === c.dep);
                    const lib =
                      partage || c.lib
                        ? h("input", {
                            type: "text",
                            value: c.lib || "",
                            placeholder: "ex. voyant vert",
                            style: "flex:1 1 100%;min-width:0",
                          })
                        : null;
                    if (lib)
                      lib.addEventListener("change", () => {
                        c.lib = lib.value.trim();
                        if (!c.lib) delete c.lib;
                        appliquer();
                      });
                    const sup = h("button", { class: "btn petit", title: "Retirer ce contact", disabled: contacts.length < 2 }, "✕");
                    sup.addEventListener("click", () => (contacts.splice(k, 1), appliquer()));
                    return h(
                      "div",
                      { style: "display:flex;gap:6px;align-items:center;flex-wrap:wrap" },
                      h("span", { class: "sous" }, String(k + 1)),
                      st,
                      sd,
                      sup,
                      lib
                    );
                  });
                  const plus = h(
                    "button",
                    { class: "btn petit", onclick: () => (contacts.push({ t: "NO", dep: "" }), appliquer()) },
                    "+ Contact"
                  );
                  // (« tout le circuit passe par le contact » : maintenant la case « N'alimente que… » du disjoncteur)
                  const seul = null;
                  return champ(
                    "Contacts alimentés par",
                    h("div", { style: "display:flex;flex-direction:column;gap:4px" }, ...lignesC, h("div", {}, plus), seul)
                  );
                })()
              : null,
            m.genre === "disj" && m.rep
              ? (() => {
                  // (disjoncteur qui alimente d'autres appareils du tableau : n'alimente-t-il qu'eux, ou garde-t-il sa
                  //  propre ligne de départ, avec son repère, à côté ?)
                  const peres = etPeres(d);
                  const enf = d.rangees.flatMap(x => x.modules).filter(o => o !== m && o.genre !== "vide" && peres.get(o) === m.rep);
                  if (!enf.length) return null;
                  const BOB = ["telerupteur", "minuterie", "contacteur", ...ET_BOBINES_DECL];
                  const casContact = enf.some(
                    o =>
                      BOB.includes(etAppareil(o)) &&
                      ((Array.isArray(o.contacts) && o.contacts.some(c => c.dep === m.rep)) || m.commande === o.rep)
                  );
                  const effectif = m.alimente_seul !== undefined ? !!m.alimente_seul : casContact ? enf.some(o => o.seul_circuit) : true;
                  const cs = h("input", { type: "checkbox", checked: effectif });
                  cs.addEventListener("change", () => {
                    m.alimente_seul = cs.checked;
                    for (const o of enf) delete o.seul_circuit; // (l'ancienne case du contacteur : remplacée)
                    dessiner();
                    enregistrer();
                  });
                  return h(
                    "label",
                    {
                      class: "sous",
                      style: "display:flex;gap:6px;align-items:center",
                      title:
                        "Coché : au schéma, " +
                        m.rep +
                        " n'a pas de départ à lui, tout passe par ce qu'il alimente. Décoché : il garde sa ligne de départ (son type de circuit, ses pièces) à côté.",
                    },
                    cs,
                    "N'alimente que " + enf.map(o => o.rep).join(", ") + " (pas de départ à lui)"
                  );
                })()
              : null,
            m.genre === "disj" || m.genre === "autre"
              ? (() => {
                  // (départ commandé par un contacteur, un télérupteur, une horloge… : son contact est dessiné sur le départ)
                  const cmds = d.rangees
                    .flatMap(x => x.modules)
                    .filter(o => o !== m && o.rep && (ET_A_CONTACTS.includes(etAppareil(o)) || ET_ORGANES.includes(etAppareil(o))));
                  const estBobine = ET_A_CONTACTS.includes(etAppareil(m)) && etAppareil(m) !== "horloge";
                  if (!estBobine) {
                    const cm = m.commande && cmds.find(o => o.rep === m.commande);
                    if (cm && ET_A_CONTACTS.includes(etAppareil(cm)))
                      return h(
                        "p",
                        { class: "sous", style: "margin:0" },
                        "Contact de " + m.commande + " sur ce départ (il se règle dans " + m.commande + ")."
                      );
                    // (un départ coupé par un contact générique, un poussoir… : « Alimenté par » ce contact)
                    return null;
                  }
                  if (!cmds.length) return null;
                  const sc = h(
                    "select",
                    {},
                    h("option", { value: "" }, "— aucun —"),
                    cmds.map(o => h("option", { value: o.rep }, etLibelleChoix(o)))
                  );
                  sc.value = m.commande || "";
                  sc.addEventListener("change", () => maj("commande", sc.value));
                  return champ(
                    estBobine ? "Bobine commandée par (horloge, autre contacteur…)" : "Commandé par (contact sur ce départ)",
                    sc
                  );
                })()
              : null,
            etAppareil(m) === "contact"
              ? (() => {
                  const sn = h(
                    "select",
                    {},
                    h("option", { value: "" }, "NO (à fermeture)"),
                    h("option", { value: "1" }, "NF (à ouverture)")
                  );
                  sn.value = m.nf ? "1" : "";
                  sn.addEventListener("change", () => maj("nf", sn.value ? true : ""));
                  return champ("Contact", sn);
                })()
              : null,
            (m.genre === "disj" || m.genre === "autre" || m.genre === "diff") && !ET_ORGANES.includes(etAppareil(m))
              ? (() => {
                  // (ajouts dessinés à la main — aussi sous un différentiel, avant son jeu de barres — sur la ligne du départ : pour un montage que le schéma ne sait pas
                  //  faire seul ; le repère peut être celui d'un appareil du tableau)
                  const aj = Array.isArray(m.ajouts) ? m.ajouts : [];
                  const garder = () => {
                    if (aj.length) m.ajouts = aj;
                    else delete m.ajouts;
                    dessiner();
                    enregistrer();
                  };
                  const lignesA = aj.map((a, k) => {
                    const ss = h(
                      "select",
                      { style: "width:120px" },
                      ET_AJOUTS.map(([v, l]) => h("option", { value: v }, l))
                    );
                    ss.value = a.s;
                    ss.addEventListener("change", () => ((a.s = ss.value), garder()));
                    const rr = h("input", { type: "text", value: a.rep || "", placeholder: "Repère", style: "width:58px" });
                    rr.addEventListener("change", () => ((a.rep = rr.value.trim()), garder()));
                    const tt = h("input", { type: "text", value: a.t || "", placeholder: "Texte", style: "flex:1;min-width:0" });
                    tt.addEventListener("change", () => ((a.t = tt.value.trim()), garder()));
                    const sup = h("button", { class: "btn petit", title: "Retirer" }, "✕");
                    sup.addEventListener("click", () => (aj.splice(k, 1), garder()));
                    return h("div", { style: "display:flex;gap:6px;align-items:center" }, ss, rr, tt, sup);
                  });
                  const plus = h(
                    "button",
                    { class: "btn petit", title: "Un symbole dessiné en série sur la ligne de ce départ, au schéma" },
                    "+ Ajout au schéma"
                  );
                  plus.addEventListener("click", () => (aj.push({ s: "contact_simple", rep: "", t: "" }), garder()));
                  return aj.length
                    ? champ(
                        "Ajouts au schéma (sur la ligne, dans l'ordre)",
                        h("div", { style: "display:flex;flex-direction:column;gap:4px" }, ...lignesA, h("div", {}, plus))
                      )
                    : h("div", {}, plus);
                })()
              : null,
            ET_BOBINES_DECL.includes(etAppareil(m))
              ? (() => {
                  // (bobine MN / MX : l'appareil qu'elle déclenche — au schéma, « - - - Q2 » à côté de la bobine)
                  const apps = d.rangees
                    .flatMap(x => x.modules)
                    .filter(o => o !== m && o.rep && ["general", "diff", "disj"].includes(o.genre));
                  const sa = h(
                    "select",
                    {},
                    h("option", { value: "" }, "— aucun —"),
                    apps.map(o => h("option", { value: o.rep }, etLibelleChoix(o)))
                  );
                  sa.value = m.associe || "";
                  sa.addEventListener("change", () => maj("associe", sa.value));
                  return champ("Associée à (liaison mécanique)", sa);
                })()
              : null,
            h(
              "div",
              { class: "champ" },
              h(
                "span",
                { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" },
                "Pictogramme",
                (() => {
                  // (circuit mixte — prises et éclairage… — : plusieurs pictogrammes côte à côte sur l'étiquette)
                  const c = h("input", { type: "checkbox", checked: Array.isArray(m.pictos) });
                  c.addEventListener("change", () => {
                    if (c.checked) m.pictos = m.picto && m.picto !== "aucun" ? [m.picto] : [];
                    else delete m.pictos;
                    dessiner();
                    enregistrer();
                  });
                  return h(
                    "label",
                    {
                      class: "sous",
                      style: "display:flex;gap:4px;align-items:center;font-weight:400",
                      title: "Plusieurs pictogrammes sur l'étiquette (3 au plus) : cliquez chacun pour l'ajouter ou le retirer",
                    },
                    c,
                    "circuit mixte (plusieurs)"
                  );
                })()
              ),
              pictos
            ),
            h(
              "div",
              { style: "display:flex;gap:8px;align-items:center;flex-wrap:wrap" },
              h("span", { class: "sous" }, "Couleur"),
              coul,
              pastilles,
              m.couleur
                ? h(
                    "button",
                    { class: "btn petit", title: "Reprendre la couleur de sa fonction ou de son type", onclick: () => maj("couleur", "") },
                    "Couleur du thème"
                  )
                : null
            ),
            h(
              "label",
              {
                class: "champ",
                title: "Pour vous : seulement dans la nomenclature (colonne « Note personnelle », à cocher pour l'imprimer)",
              },
              h("span", {}, "Note personnelle (nomenclature seulement)"),
              texte("perso", "référence, emplacement, remarque…")
            )
          ),
      m.genre === "vide" ? largeurCtl : "",
      h(
        "div",
        { style: "display:flex;gap:6px;flex-wrap:wrap" },
        h("button", { class: "btn petit", title: "Vers la gauche", onclick: () => deplacer(-1) }, "◀"),
        h("button", { class: "btn petit", title: "Vers la droite", onclick: () => deplacer(1) }, "▶"),
        h(
          "button",
          { class: "btn petit", title: "Au bout de la rangée du dessus", disabled: !sel.r, onclick: () => versRangee(-1) },
          "↑ Rangée"
        ),
        h(
          "button",
          {
            class: "btn petit",
            title: "Au début de la rangée du dessous",
            disabled: sel.r >= d.rangees.length - 1,
            onclick: () => versRangee(1),
          },
          "↓ Rangée"
        ),
        h(
          "button",
          {
            class: "btn petit",
            title: "Une étiquette pareille juste après",
            onclick: () => {
              // (la copie prend le repère suivant libre de son appareil — elle gardait le même)
              const copie = JSON.parse(JSON.stringify(m));
              delete copie.rep;
              r.modules.splice(sel.i + 1, 0, copie);
              copie.rep = etRepereSuivant(d, etPrefixe(copie), copie);
              sel = { r: sel.r, i: sel.i + 1 };
              changer();
            },
          },
          "⧉ Dupliquer"
        ),
        h(
          "button",
          {
            class: "btn petit",
            title: "Insérer une place libre avant",
            onclick: () => {
              r.modules.splice(sel.i, 0, { genre: "vide" });
              sel = { r: sel.r, i: sel.i + 1 };
              changer();
            },
          },
          "+ Place libre avant"
        ),
        h(
          "button",
          {
            class: "btn petit danger",
            onclick: () => {
              r.modules.splice(sel.i, 1);
              sel = null;
              changer();
            },
          },
          "✕ Supprimer"
        )
      )
    );
    placerPanneau();
  }

  // installation à plusieurs tableaux (armoires) : à activer (☰), sinon rien n'est affiché
  const barreArmoires = h("div", { class: "armoires", style: "display:none" });
  // (+ Tableau, Alimentation…, Synoptique : sur la ligne des vues — Étiquettes, Schéma… —, ils ne bougent plus avec le
  //  nombre de tableaux)
  const actionsArmoires = h("span", { class: "et-actions-armoires", style: "display:none" });
  // (bouton Synoptique, avec + Tableau et Alimentation… : le synoptique dans la page, à la place des étiquettes —
  //  pas de fenêtre — ; seulement pour une installation à plusieurs tableaux)
  const ongletSyn = h(
    "button",
    {
      class: "btn petit",
      "data-vue": "synoptique",
      style: "display:none",
      title: "Les tableaux de l'installation, de la tête vers les divisionnaires",
      onclick: () => {
        vue = "synoptique";
        try {
          localStorage.setItem("dfa_et_vue", vue);
        } catch {
          /* (stockage indisponible) */
        }
        majVue();
      },
    },
    "🔗 Synoptique"
  );
  const vider = async () => {
    clearTimeout(minuterie);
    retenir();
    await ecrire();
  };
  const multiActif = () => etMultiTableaux(d);
  // (repère d'un départ de ce tableau changé : les tableaux qu'il alimente, et ceux dont il est la source — compteur,
  //  disjoncteur de branchement —, gardent leur lien)
  async function renommerAilleurs(ancien, nouveau) {
    if (!multiActif() || !p || !p.id) return;
    let fait = false;
    for (const t of groupeArmoires) {
      if (t.id === p.id) continue;
      const a = t.armoire || {};
      const parDepart = a.parent === p.id && a.depart === ancien;
      const parSource = a.source && a.source.tableau === p.id && a.source.id === ancien;
      if (!parDepart && !parSource) continue;
      const q = await api("GET", "/api/plans/" + t.id);
      const dq = q.donnees || {};
      const aq = dq.armoire || {};
      if (parDepart && aq.depart === ancien) {
        aq.depart = nouveau;
        if (aq.libelle) aq.libelle = String(aq.libelle).replace(ancien, nouveau);
      }
      if (parSource && aq.source && aq.source.id === ancien) {
        aq.source.id = nouveau;
        if (aq.source.nom)
          aq.source.nom = String(aq.source.nom).replace(new RegExp("\\b" + ancien.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + "$"), nouveau);
      }
      dq.armoire = aq;
      await api("PUT", "/api/plans/" + t.id, { donnees: dq });
      fait = true;
    }
    if (fait) {
      await vider();
      await majArmoires();
    }
  }
  let groupeArmoires = [];
  async function majArmoires() {
    if (!multiActif()) {
      barreArmoires.style.display = "none";
      barreArmoires.replaceChildren();
      actionsArmoires.style.display = "none";
      actionsArmoires.replaceChildren();
      ongletSyn.style.display = "none";
      if (vue === "synoptique") {
        vue = "etiquettes";
        majVue();
      }
      groupeArmoires = [];
      return;
    }
    const pp = { ...p, genre: "etiquettes", armoire: d.armoire || null };
    const groupe = await armoiresDe(pp);
    groupeArmoires = groupe;
    const parId = new Map(groupe.map(t => [t.id, t]));
    const bats = [...new Set(groupe.map(t => batimentDe(t)))];
    barreArmoires.style.display = "";
    barreArmoires.replaceChildren(
      ...bats.flatMap(bat => [
        ...(bats.length > 1 || bat ? [h("span", { class: "armoires-bat" }, bat || "Sans bâtiment")] : []),
        ...groupe
          .filter(t => batimentDe(t) === bat)
          .map(t => {
            const par = t.armoire && parId.get(t.armoire.parent),
              src = !par && t.armoire && t.armoire.source;
            return h(
              "button",
              {
                class: "armoire" + (t.id === p.id ? " actif" : ""),
                title: par
                  ? "Alimenté par " + (par.nom || "Tableau") + (t.armoire.libelle ? " › " + t.armoire.libelle : "")
                  : src
                    ? "Alimenté par « " + src.nom + " »"
                    : "Tableau de tête",
                onclick: async () => {
                  if (t.id === p.id) return;
                  await vider();
                  aller("etiquettes", { id: t.id });
                },
              },
              (t.armoire && t.armoire.sans_coffret ? "⚡ " : "") + (t.nom || "Tableau"),
              !ongletAlim
                ? null
                : par
                  ? h("span", { class: "sous" }, " ← " + (par.nom || "") + (t.armoire.libelle ? " " + t.armoire.libelle : ""))
                  : src
                    ? h("span", { class: "sous" }, " ← " + src.nom)
                    : null
            );
          }),
      ])
    );
    actionsArmoires.style.display = "";
    ongletSyn.style.display = "";
    actionsArmoires.replaceChildren(
      h(
        "button",
        {
          class: "btn petit",
          title: "Un autre tableau (divisionnaire…) de la même installation : même client, devis et adresse",
          onclick: async () => {
            const n = await demanderTexte("Nom du nouveau tableau (ex. TD garage, TD étage) :", "TD " + groupe.length);
            if (!n) return;
            await vider();
            const grp = (d.armoire && d.armoire.groupe) || "t" + p.id;
            if (!d.armoire || !d.armoire.groupe) {
              d.armoire = { ...(d.armoire || {}), groupe: grp };
              await ecrire();
            }
            const q = await api("POST", "/api/plans", {
              genre: "etiquettes",
              nom: n.trim(),
              client_id: p.client_id || null,
              document_id: p.document_id || null,
              adresse: p.adresse || "",
              donnees: {
                ...etVide(),
                format: { ...d.format },
                theme: d.theme,
                installation: d.installation,
                multi_tableaux: true,
                armoire: { parent: p.id, batiment: batimentDe(groupe.find(t => t.id === p.id) || {}), groupe: grp },
              },
            });
            aller("etiquettes", { id: q.id });
          },
        },
        "+ Tableau"
      ),
      h(
        "button",
        {
          class: "btn petit",
          title: "Nom, bâtiment, et par quel tableau (quel départ) celui-ci est alimenté",
          onclick: async () => {
            await vider();
            fenetreAlimentation(pp, groupe, async () => aller("etiquettes", { id: p.id })).catch(erreur);
          },
        },
        "Alimentation…"
      ),
      ongletSyn
    );
  }
  // menu ☰
  const menu = e => {
    const r = e.currentTarget.getBoundingClientRect();
    ouvrirMenuContextuel(r.right - 270, r.bottom + 4, [
      {
        libelle: "📤 Exporter le tableau (.json : DF artisan et Tiquettes)…",
        action: () => exporterTiquettes(nom.value || "Tableau", d),
      },
      {
        libelle: multiActif() ? "🏢 Installation à plusieurs tableaux : désactiver" : "🏢 Installation à plusieurs tableaux…",
        action: async () => {
          if (multiActif()) {
            if (groupeArmoires.length > 1)
              return toast(
                "Ce tableau fait partie d'une installation de " + groupeArmoires.length + " tableaux : retirez d'abord les autres.",
                true
              );
            delete d.multi_tableaux;
            if (d.armoire && !d.armoire.parent && !d.armoire.source) delete d.armoire;
          } else d.multi_tableaux = true;
          enregistrer();
          await majArmoires();
        },
      },
      { libelle: "📏 Régler l'échelle d'impression…", action: () => fenetreEchelle(d) },
      {
        libelle: "🖌 Mes symboles et pictogrammes (fichiers .svg)…",
        action: async () => {
          try {
            const r = await api("POST", "/api/symboles/ouvrir");
            toast("Dossier ouvert : " + r.chemin + " (voir LISEZ-MOI.txt ; puis Ctrl+F5).");
          } catch (e) {
            erreur(e);
          }
        },
      },
      {
        libelle: "🔢 Renuméroter les repères (Q, ID, DD, KM, TL…)",
        action: async () => {
          if (
            !(await demanderOui(
              "Redonner tous les repères dans l'ordre des rangées, d'après l'appareil (Q1, Q2…, ID1…, KM1…) ? Les « Alimenté par » et « Commandé par » suivent."
            ))
          )
            return;
          etRenumeroter(d);
          sel = null;
          changer();
        },
      },
      {
        libelle: "📥 Importer un tableau (.json : DF artisan ou Tiquettes)…",
        action: () => {
          // (fichier enregistré depuis tiquettes.fr ou la version pour DF artisan : ses rangées remplacent celles-ci)
          const f = h("input", { type: "file", accept: ".json,application/json", style: "display:none" });
          f.addEventListener("change", async () => {
            const fic = f.files && f.files[0];
            f.remove();
            if (!fic) return;
            try {
              const j = JSON.parse(await fic.text());
              // (exporté par DF artisan : le tableau complet, tous ses choix, est dans « dfartisan »)
              const df = j && j.dfartisan && j.dfartisan.donnees;
              if (df && Array.isArray(df.rangees)) {
                const plein = d.rangees.some(x => x.modules.length);
                if (plein && !(await demanderOui("Ce fichier remplace ce tableau (rangées, appareils, schéma, thème). Continuer ?")))
                  return;
                retenir(); // (Ctrl+Z revient au tableau d'avant)
                for (const k of Object.keys(d)) delete d[k];
                Object.assign(d, etVide(), JSON.parse(JSON.stringify(df)));
                d.format = { ...ET_FORMAT, ...(df.format || {}) };
                const nomF = j.dfartisan.nom || j.prjname || "";
                if (nomF && (!nom.value || ["Étiquettes du tableau", "Étiquettes"].includes(nom.value))) {
                  nom.value = nomF;
                  p.nom = nomF;
                  await api("PUT", "/api/plans/" + p.id, { nom: nomF }).catch(() => {});
                }
                sel = null;
                majBarre();
                changer();
                toast("Tableau importé : " + d.rangees.flatMap(x => x.modules).filter(m => m.genre !== "vide").length + " appareils.");
                return;
              }
              const sw = j && Array.isArray(j.rows) ? j : j && j.switchboard && Array.isArray(j.switchboard.rows) ? j.switchboard : null;
              if (!sw) return toast("Ce fichier n'est pas un tableau Tiquettes.", true);
              const r = etDepuisSwitchboard(sw);
              if (!r.length) return toast("Ce tableau Tiquettes est vide.", true);
              const plein = d.rangees.some(x => x.modules.length);
              if (plein && !(await demanderOui("Les rangées de ce fichier remplacent celles de ces étiquettes. Continuer ?"))) return;
              d.rangees = r;
              if (sw.stepsPerRows) d.format = { ...d.format, modules: Number(sw.stepsPerRows) || d.format.modules };
              const nomF = sw.prjname || j.prjname || "";
              if (nomF && (!nom.value || ["Étiquettes du tableau", "Étiquettes"].includes(nom.value))) {
                nom.value = nomF;
                p.nom = nomF;
                await api("PUT", "/api/plans/" + p.id, { nom: nomF }).catch(() => {});
              }
              sel = null;
              majBarre();
              changer();
              toast("Tableau Tiquettes importé : " + r.flatMap(x => x.modules).filter(m => m.genre !== "vide").length + " appareils.");
            } catch (e) {
              toast("Fichier illisible : " + e.message, true);
            }
          });
          document.body.append(f);
          f.click();
        },
      },
      {
        libelle: "⧉ Dupliquer",
        action: async () => {
          try {
            const n = await api("POST", `/api/plans/${p.id}/dupliquer`, {});
            aller("etiquettes", { id: n.id });
          } catch (e) {
            erreur(e);
          }
        },
      },
      {
        libelle: "🗑 Supprimer…",
        action: async () => {
          if (!(await demanderOui("Supprimer ces étiquettes ?"))) return;
          await api("DELETE", "/api/plans/" + p.id);
          aller("etiquettes");
        },
      },
    ]);
  };
  const rattacher = () =>
    rattacherPlan(p, "Rattacher les étiquettes", () => {
      majInfos();
    });
  const corps = h("div", { class: "et-corps" }, colonne, panneau);
  // onglets : les étiquettes (rangées), ou le schéma unifilaire tiré des mêmes données
  let vue = "etiquettes";
  try {
    const v = localStorage.getItem("dfa_et_vue");
    if (v === "schema" || v === "nomenclature" || v === "synoptique") vue = v;
  } catch (e) {
    /* */
  }
  const schemaZone = h("div", { class: "et-schema" });
  const onglet = (cle, lib) =>
    h(
      "button",
      {
        class: "btn petit" + (vue === cle ? " principal" : ""),
        "data-vue": cle,
        onclick: () => {
          vue = cle;
          try {
            localStorage.setItem("dfa_et_vue", cle);
          } catch (e) {
            /* */
          }
          majVue();
        },
      },
      lib
    );
  const onglets = h(
    "div",
    { class: "et-onglets" },
    onglet("etiquettes", "🏷 Étiquettes"),
    onglet("schema", "⚡ Schéma unifilaire"),
    onglet("nomenclature", "📋 Nomenclature")
  );
  function majVue() {
    onglets.querySelectorAll("button").forEach(b => b.classList.toggle("principal", b.dataset.vue === vue));
    ongletSyn.classList.toggle("principal", vue === "synoptique");
    corps.style.display = vue === "etiquettes" ? "" : "none";
    const fiche = corps.closest(".et-page");
    if (fiche) fiche.classList.toggle("et-vue-etiquettes", vue === "etiquettes");
    if (fiche) fiche.classList.toggle("et-vue-nomenclature", vue === "nomenclature");
    barre.style.display = vue === "etiquettes" ? "" : "none";
    schemaZone.style.display = vue === "etiquettes" ? "none" : "";
    if (vue === "schema") dessinerSchema();
    if (vue === "nomenclature") dessinerNomenclature();
    if (vue === "synoptique") dessinerSynoptique().catch(erreur);
    // (retour aux étiquettes : rangées et panneau refaits — ce qui a changé dans la nomenclature y est)
    if (vue === "etiquettes") dessiner();
  }
  // nomenclature en saisie rapide : un appareil par ligne, chaque case se tape ; Tab : case suivante, Entrée : même
  // colonne, ligne suivante (une nouvelle ligne au bout) ; les étiquettes et le schéma suivent
  // (fenêtre : choisir les colonnes de la saisie rapide)
  function fenetreColonnesSaisie() {
    let cachees = [];
    try {
      cachees = JSON.parse(localStorage.getItem("dfa_et_nomen_cachees") || "[]");
    } catch (e) {
      /* */
    }
    const cases = ET_COLONNES_SAISIE.map(([cle, lib]) => {
      const c = h("input", { type: "checkbox", checked: !cachees.includes(cle) });
      c.addEventListener("change", () => {
        cachees = ET_COLONNES_SAISIE.map(x => x[0]).filter((k, i) => !cases[i].querySelector("input").checked);
        try {
          localStorage.setItem("dfa_et_nomen_cachees", JSON.stringify(cachees));
        } catch (e) {
          /* */
        }
        dessinerNomenclature();
      });
      return h("label", { class: "case" }, c, " " + lib);
    });
    ouvrirModale(
      "Colonnes affichées",
      h("div", { class: "pile" }, ...cases),
      [h("button", { class: "btn principal", onclick: fermerModale }, "Fermer")],
      {
        largeur: "min(360px, 96vw)",
      }
    );
  }
  // (panneau d'une étiquette dans une fenêtre, depuis la nomenclature : réglages particuliers — alimentation de la
  //  bobine, contacts… — sans quitter la saisie)
  function fenetreModule(ri, m) {
    sel = { r: ri, i: d.rangees[ri].modules.indexOf(m) };
    multi.clear();
    panneauDansFenetre = true;
    majPanneau();
    ouvrirModale("Étiquette " + (m.rep || ""), panneau, [h("button", { class: "btn principal", onclick: fermerModale }, "Fermer")], {
      largeur: "min(440px, 96vw)",
    });
    // (fenêtre fermée — Fermer, Échap, clic à côté — : le panneau revient à sa place, la nomenclature est refaite ; une
    //  question posée par-dessus, elle, ne compte pas)
    const boite = document.getElementById("modale-boite");
    const obs = new MutationObserver(() => {
      if (boite.contains(panneau) || PILE_MODALES.some(x => x.noeuds.some(n => n === panneau || (n.contains && n.contains(panneau)))))
        return;
      obs.disconnect();
      panneauDansFenetre = false;
      sel = null;
      corps.append(panneau);
      majPanneau();
      if (vue === "nomenclature") dessinerNomenclature();
    });
    obs.observe(boite, { childList: true, subtree: true });
  }
  function dessinerNomenclature(focus) {
    // (l'essentiel, comme la nomenclature de Tiquettes ; courbe, différentiel, alimentation, commande… : 🏷 l'étiquette)
    // (colonnes affichées : choisies, retenues sur ce PC)
    let cachees = [];
    try {
      cachees = JSON.parse(localStorage.getItem("dfa_et_nomen_cachees") || "[]");
    } catch (e) {
      /* */
    }
    const colonnes = ET_COLONNES_SAISIE.filter(c => !cachees.includes(c[0]));
    // (places vides aussi, pour concevoir le tableau ; pas à l'impression)
    const lignes = [];
    d.rangees.forEach((r, ri) => r.modules.forEach((m, i) => lignes.push({ m, ri, i })));
    const reps = () => d.rangees.flatMap(r => r.modules).filter(o => o.genre !== "vide" && o.rep);
    const tbody = h("tbody", {});
    const allerA = (li, ci) => {
      const tr = tbody.children[li];
      const el = tr && tr.querySelectorAll("input, select")[ci];
      if (el) {
        el.focus();
        if (el.select) el.select();
      }
    };
    const nouvelleLigne = ci => {
      const r = d.rangees[d.rangees.length - 1];
      r.modules.push(etNouveauModule("disj", d));
      enregistrer();
      dessinerNomenclature({ li: lignes.length, ci });
    };
    lignes.forEach(({ m, ri }, li) => {
      const cases = colonnes.map(([cle, , larg, genreCase], ci) => {
        let el;
        if (m.genre === "vide" && cle !== "largeur") {
          // (place vide : seulement sa largeur ; l'appareil se choisit pour la remplir)
          if (cle !== "appareil") return h("td", { class: "sous" }, "");
          el = etSelectAppareil(m, `width:${larg}px`);
          el.addEventListener("change", () => {
            etAppliquerChoix(d, m, el.value);
            enregistrer();
            dessinerNomenclature({ li, ci });
          });
          return h("td", {}, el);
        }
        if (cle === "largeur") {
          el = h("input", { type: "number", min: 0.5, max: 12, step: 0.5, value: largeurDe(m), style: `width:${larg}px` });
          el.addEventListener("change", () => {
            const v = Math.max(0.5, Math.min(12, Math.round((parseFloat(String(el.value).replace(",", ".")) || 1) * 2) / 2));
            if (v === (ET_LARGEUR_APPAREIL[m.appareil] || ET_LARGEUR[m.genre] || 1)) delete m.largeur;
            else m.largeur = v;
            etMajPolesLargeur(d, m);
            sansRefaireNomen(changer);
          });
        } else if (genreCase === "choix" && cle === "appareil") {
          el = etSelectAppareil(m, `width:${larg}px`);
          el.addEventListener("change", () => {
            etAppliquerChoix(d, m, el.value);
            enregistrer();
            dessinerNomenclature({ li, ci });
          });
        } else if (genreCase === "choix") {
          const opts = [
            ["", cle === "parent" ? "auto" : "—"],
            ...reps()
              .filter(o => o !== m && (cle === "parent" || ET_A_CONTACTS.includes(etAppareil(o))))
              .map(o => [o.rep, o.rep]),
          ];
          el = h(
            "select",
            { style: `width:${larg}px` },
            opts.map(([k, l]) => h("option", { value: k }, l))
          );
          el.value = m[cle] || "";
          el.addEventListener("change", () => {
            if (el.value) m[cle] = el.value;
            else delete m[cle];
            enregistrer();
            dessinerNomenclature({ li, ci });
          });
        } else {
          el = h("input", {
            type: "text",
            value: cle === "texte" || cle === "desc" ? (m[cle] || "").replace(/\n/g, " / ") : (m[cle] ?? ""),
            style: `width:${larg}px`,
            placeholder: cle === "section" ? etSection({ ...m, section: "" }) : cle === "poles" ? etPolesDefaut(d, m.genre) : "",
          });
          el.addEventListener("change", () => {
            let v = el.value.trim();
            if (cle === "texte" || cle === "desc") v = v.replace(/\s*\/\s*/g, "\n");
            if (cle === "calibre") delete m.calibre_auto;
            if (cle === "poles") {
              if (v) m.poles_manuel = true;
              else delete m.poles_manuel;
            }
            const avant = m[cle];
            if (v) m[cle] = v;
            else delete m[cle];
            // (repère changé : les liens le suivent, ici et dans les autres tableaux de l'installation)
            if (cle === "rep" && avant && v && avant !== v && !reps().some(o => o !== m && o.rep === v)) {
              etRenommerRepere(d, avant, v);
              renommerAilleurs(avant, v).catch(erreur);
            }
            if (cle === "texte") {
              // (comme dans le panneau : le pictogramme suit le type de circuit tant qu'on ne l'a pas choisi)
              delete m.texte_auto;
              if (m.genre === "disj" && (!m.picto || m.picto_auto)) {
                const pg = etPictoDuTexte(v);
                if (pg) Object.assign(m, { picto: pg, picto_auto: true });
                else if (m.picto_auto) {
                  delete m.picto;
                  delete m.picto_auto;
                }
              }
            }
            // (comme une saisie dans le panneau : annulable, et étiquettes, schéma, panneau à jour)
            sansRefaireNomen(changer);
          });
        }
        el.addEventListener("keydown", e => {
          if (e.key === "Enter") {
            e.preventDefault();
            el.dispatchEvent(new Event("change"));
            if (li + 1 < lignes.length) allerA(li + 1, ci);
            else nouvelleLigne(ci);
            return;
          }
          // flèches : ← → d'une case à l'autre (dans un texte, au bout du texte), ↑ ↓ d'une ligne à l'autre
          const texteEl = el.tagName === "INPUT",
            debut = !texteEl || (el.selectionStart === 0 && el.selectionEnd === 0),
            fin = !texteEl || (el.selectionStart === el.value.length && el.selectionEnd === el.value.length) || el.selectionStart === null;
          const vers = (l, c) => {
            e.preventDefault();
            if (texteEl) el.dispatchEvent(new Event("change")); // (une liste a déjà pris son choix : elle redessinerait)
            allerA(l, c);
          };
          // (une liste : Espace, Alt+↓ ou F4 l'ouvrent ; ↑ ↓ seuls ne changent pas son choix, ils changent de ligne)
          if (!texteEl && (e.key === " " || e.key === "F4" || (e.altKey && e.key === "ArrowDown"))) {
            e.preventDefault();
            try {
              el.showPicker();
            } catch {
              /* (navigateur sans showPicker : l'ouverture d'origine) */
            }
            return;
          }
          if (!texteEl && (e.key === "ArrowUp" || e.key === "ArrowDown")) e.preventDefault();
          if (e.key === "ArrowLeft" && debut && ci > 0) vers(li, ci - 1);
          else if (e.key === "ArrowRight" && fin && ci < colonnes.length - 1) vers(li, ci + 1);
          else if (e.key === "ArrowUp" && !e.altKey && li > 0) vers(li - 1, ci);
          else if (e.key === "ArrowDown" && !e.altKey && li + 1 < lignes.length) vers(li + 1, ci);
        });
        return h("td", {}, el);
      });
      tbody.append(
        h(
          "tr",
          { class: m.genre === "vide" ? "et-nomen-vide" : "" },
          h("td", { class: "sous", title: "Rangée " + (ri + 1) }, String(ri + 1)),
          ...cases,
          h(
            "td",
            { style: "white-space:nowrap" },
            m.genre !== "vide"
              ? h(
                  "button",
                  {
                    class: "btn petit",
                    title: "Tous les réglages de cette étiquette (alimentation de la bobine, contacts, couleur…), dans une fenêtre",
                    onclick: () => fenetreModule(ri, m),
                  },
                  "⚙"
                )
              : null,
            h(
              "button",
              {
                class: "btn petit",
                title: "Voir l'étiquette",
                onclick: () => {
                  sel = { r: ri, i: d.rangees[ri].modules.indexOf(m) };
                  vue = "etiquettes";
                  majVue();
                  dessiner();
                },
              },
              "🏷"
            ),
            h(
              "button",
              {
                class: "btn petit danger",
                title: "Supprimer cette ligne (Ctrl+Z : annuler)",
                onclick: () => {
                  const r = d.rangees[ri],
                    k = r.modules.indexOf(m);
                  if (k < 0) return;
                  r.modules.splice(k, 1);
                  sel = null;
                  changer();
                  dessinerNomenclature({ li: Math.min(li, lignes.length - 2), ci: 0 });
                },
              },
              "✕"
            )
          )
        )
      );
    });
    schemaZone.replaceChildren(
      h(
        "div",
        { class: "et-barre" },
        h(
          "span",
          { class: "sous" },
          "Saisie rapide : chaque case se tape (Tab ou flèches : case suivante ; une liste s'ouvre avec Espace ou Alt+↓ ; Entrée : ligne suivante, une nouvelle ligne au bout ; « / » dans un texte : à la ligne). Courbe, différentiel, alimentation, commande : 🏷 ouvre l'étiquette. Les étiquettes et le schéma suivent."
        ),
        h("span", { class: "espace" }),
        h(
          "button",
          {
            class: "btn petit",
            onclick: () =>
              nouvelleLigne(
                Math.max(
                  0,
                  colonnes.findIndex(c => c[0] === "texte")
                )
              ),
          },
          "+ Ligne"
        ),
        h(
          "button",
          {
            class: "btn petit",
            title: "Les colonnes de la nomenclature imprimée (retenues sur ce PC)",
            onclick: fenetreColonnesNomenclature,
          },
          "☷ Colonnes imprimées…"
        ),
        h(
          "button",
          { class: "btn petit", title: "Les colonnes de cette saisie (retenues sur ce PC)", onclick: fenetreColonnesSaisie },
          "☷ Colonnes affichées…"
        ),
        h(
          "button",
          { class: "btn petit principal", onclick: () => fenetreImpressionTableau(nom.value || "Tableau", d, p, "nomenclature") },
          iconeImprimante(),
          "Imprimer la nomenclature…"
        )
      ),
      h(
        "div",
        { class: "et-nomenclature-cadre" },
        h(
          "table",
          { class: "resultats et-nomenclature et-saisie" },
          h("thead", {}, h("tr", {}, h("th", {}, "Rg"), ...colonnes.map(c => h("th", {}, c[1])), h("th", {}, ""))),
          tbody
        )
      )
    );
    if (focus) allerA(focus.li, focus.ci);
  }
  // synoptique de l'installation, comme le schéma : zoom − +, Ctrl + molette ; clic sur un tableau : il s'ouvre
  let zoomSyn = 1;
  async function dessinerSynoptique() {
    await vider(); // (ce tableau enregistré : le synoptique le lit à jour)
    const groupe = await armoiresDe({ ...p, genre: "etiquettes", armoire: d.armoire || null });
    if (vue !== "synoptique") return;
    const { svg, W, HT } = synoptiqueDessin(groupe);
    const boite = h("div");
    boite.innerHTML = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${HT}" font-family="Arial, sans-serif">${svg}</svg>`;
    const sv = boite.firstChild;
    sv.style.display = "block";
    const cadre = h("div", { class: "et-schema-cadre et-synoptique-cadre" }, sv);
    // (clic sur un tableau : sa page s'ouvre)
    sv.addEventListener("click", e => {
      const c = e.target.closest && e.target.closest("[data-tableau]");
      if (!c) return;
      const id = Number(c.dataset.tableau);
      if (!id) return;
      vue = "etiquettes"; // (le tableau s'ouvre sur ses étiquettes)
      try {
        localStorage.setItem("dfa_et_vue", vue);
      } catch {
        /* (stockage indisponible) */
      }
      if (id !== p.id) aller("etiquettes", { id });
      else majVue();
    });
    const niveau = h("span", { class: "sous", style: "min-width:44px;text-align:center" });
    const ajuster = () => {
      const ratio = W / HT;
      const base = Math.min((cadre.clientWidth || 1000) - 24, W * 1.6, (innerHeight - 220) * ratio);
      sv.style.width = Math.round(Math.max(150, base) * zoomSyn) + "px";
      sv.style.margin = zoomSyn <= 1 ? "0 auto" : "0";
      niveau.textContent = Math.round(zoomSyn * 100) + " %";
    };
    const zoomer = (k, ev) => {
      const avant = { l: cadre.scrollLeft, t: cadre.scrollTop, w: sv.clientWidth || 1 };
      zoomSyn = Math.max(0.25, Math.min(6, Math.round(zoomSyn * k * 100) / 100));
      ajuster();
      const r = cadre.getBoundingClientRect(),
        mx = ev ? ev.clientX - r.left : cadre.clientWidth / 2,
        my = ev ? ev.clientY - r.top : cadre.clientHeight / 2,
        f = sv.clientWidth / avant.w;
      cadre.scrollLeft = (avant.l + mx) * f - mx;
      cadre.scrollTop = (avant.t + my) * f - my;
    };
    cadre.addEventListener(
      "wheel",
      e => {
        if (!e.ctrlKey) return;
        e.preventDefault();
        zoomer(e.deltaY < 0 ? 1.2 : 1 / 1.2, e);
      },
      { passive: false }
    );
    schemaZone.replaceChildren(
      h(
        "div",
        { class: "et-barre" },
        h(
          "span",
          { class: "sous" },
          "Les tableaux de l'installation, de la tête vers les divisionnaires, avec le départ qui alimente chacun (bouton « Alimentation… »). Cliquez un tableau pour l'ouvrir. Zoom : − + ou Ctrl + molette."
        ),
        h("span", { class: "espace" }),
        h("button", { class: "btn petit", title: "Zoom arrière", onclick: () => zoomer(1 / 1.25) }, "−"),
        niveau,
        h("button", { class: "btn petit", title: "Zoom avant", onclick: () => zoomer(1.25) }, "+"),
        h("button", { class: "btn petit", title: "Ajuster à la place", onclick: () => ((zoomSyn = 1), ajuster()) }, "Ajuster"),
        h(
          "button",
          { class: "btn petit principal", onclick: () => fenetreImprimerSynoptique(groupe, svg, W, HT).catch(erreur) },
          iconeImprimante(),
          "Imprimer le synoptique…"
        )
      ),
      cadre
    );
    ajuster();
  }
  // (zoom du schéma à l'écran : 1 = ajusté à la place ; boutons, ou Ctrl + molette)
  let zoomSchema = 1;
  function dessinerSchema() {
    const sv = etSchemaSvg(d, nom.value || "Tableau", p);
    const cadre = h("div", { class: "et-schema-cadre" }, sv);
    const ajuster = () => {
      const ratio = Number(sv.dataset.l) / Number(sv.dataset.h);
      if (zoomSchema === 1) {
        // (ajusté à la largeur, sans dépasser 3,2 px par mm ni la hauteur de la fenêtre)
        sv.style.width = `min(100%, ${Math.round(Number(sv.dataset.l) * 3.2)}px, calc((100vh - 220px) * ${ratio.toFixed(3)}))`;
        sv.style.margin = "0 auto";
      } else {
        const base = Math.min(cadre.clientWidth - 24, Number(sv.dataset.l) * 3.2, (innerHeight - 220) * ratio);
        sv.style.width = Math.round(Math.max(200, base) * zoomSchema) + "px";
        sv.style.margin = zoomSchema < 1 ? "0 auto" : "0"; // (dézoomé sous 100 % : le schéma entier, au milieu)
        sv.style.minWidth = zoomSchema < 1 ? "0" : ""; // (la largeur minimale du style n'empêche pas de dézoomer)
      }
      niveau.textContent = Math.round(zoomSchema * 100) + " %";
    };
    const zoomer = (k, ev) => {
      const avant = { l: cadre.scrollLeft, t: cadre.scrollTop, w: sv.clientWidth || 1 };
      zoomSchema = Math.max(0.25, Math.min(6, Math.round(zoomSchema * k * 100) / 100));
      ajuster();
      // (le point sous la souris reste en place)
      const r = cadre.getBoundingClientRect(),
        mx = ev ? ev.clientX - r.left : cadre.clientWidth / 2,
        my = ev ? ev.clientY - r.top : cadre.clientHeight / 2,
        f = sv.clientWidth / avant.w;
      cadre.scrollLeft = (avant.l + mx) * f - mx;
      cadre.scrollTop = (avant.t + my) * f - my;
    };
    const niveau = h("span", { class: "sous", style: "min-width:44px;text-align:center" });
    cadre.addEventListener(
      "wheel",
      e => {
        if (!e.ctrlKey) return;
        e.preventDefault();
        zoomer(e.deltaY < 0 ? 1.2 : 1 / 1.2, e);
      },
      { passive: false }
    );
    // (clic sur un appareil du schéma : son étiquette s'ouvre, avec son panneau)
    sv.addEventListener("click", e => {
      const c = e.target.closest && e.target.closest("[data-rep]");
      if (!c) return;
      for (let ri = 0; ri < d.rangees.length; ri++) {
        const i = d.rangees[ri].modules.findIndex(o => o.rep === c.dataset.rep);
        if (i >= 0) {
          sel = { r: ri, i };
          vue = "etiquettes";
          try {
            localStorage.setItem("dfa_et_vue", vue);
          } catch {
            /* (stockage indisponible) */
          }
          majVue();
          dessiner();
          return;
        }
      }
    });
    schemaZone.replaceChildren(
      h(
        "div",
        { class: "et-barre" },
        h("span", { class: "sous" }, "Tiré des étiquettes. Cliquez un appareil pour ouvrir son étiquette. Zoom : − + ou Ctrl + molette."),
        h("span", { class: "espace" }),
        h("button", { class: "btn petit", title: "Zoom arrière", onclick: () => zoomer(1 / 1.25) }, "−"),
        niveau,
        h("button", { class: "btn petit", title: "Zoom avant", onclick: () => zoomer(1.25) }, "+"),
        h("button", { class: "btn petit", title: "Ajuster à la place", onclick: () => ((zoomSchema = 1), ajuster()) }, "Ajuster"),
        (() => {
          // (taille du texte en bas des départs — section, pièces, récepteurs — : à l'écran et à l'impression)
          const t = h(
            "select",
            { title: "Taille du texte en bas des départs (section, pièces, récepteurs), à l'écran et à l'impression", style: "width:auto" },
            [
              ["1", "Texte du bas : normal"],
              ["1.2", "Texte du bas : grand"],
              ["1.4", "Texte du bas : très grand"],
            ].map(([v, l]) => h("option", { value: v, selected: String(d.schema_texte || 1) === v }, l))
          );
          t.addEventListener("change", () => {
            if (t.value === "1") delete d.schema_texte;
            else d.schema_texte = Number(t.value);
            changer();
          });
          return t;
        })(),
        (() => {
          // (arrivée à l'horizontale : appareils de tête couchés sur la ligne d'arrivée — schéma moins haut)
          const c = h("input", { type: "checkbox", checked: !!d.schema_horizontal });
          c.addEventListener("change", () => {
            if (c.checked) d.schema_horizontal = true;
            else delete d.schema_horizontal;
            changer();
          });
          return h(
            "label",
            {
              class: "sous",
              style: "display:flex;gap:5px;align-items:center;white-space:nowrap",
              title:
                "Les appareils de tête en série (général, différentiel…) couchés sur la ligne d'arrivée, à gauche : le schéma est moins haut, imprimé plus grand",
            },
            c,
            "Arrivée à l'horizontale"
          );
        })(),
        h(
          "button",
          { class: "btn petit principal", onclick: () => fenetreImpressionTableau(nom.value || "Tableau", d, p, "schema") },
          iconeImprimante(),
          "Imprimer le schéma…"
        )
      ),
      cadre
    );
    ajuster();
  }
  zone.append(
    h(
      "div",
      { class: "fiche et-page" },
      h(
        "div",
        { class: "entete-fiche" },
        h("button", { class: "btn", onclick: () => aller("etiquettes") }, "← Tableaux"),
        nom,
        h("span", { class: "puce-beta", title: "Module en cours d'écriture : vos remarques sont bienvenues" }, "BÊTA"),
        infos,
        h("button", { class: "btn petit", onclick: () => rattacher().catch(erreur) }, "Client, devis, adresse…"),
        h("span", { class: "espace" }),
        statut,
        bAnnuler,
        bRetablir,
        h(
          "button",
          {
            class: "btn",
            title: "Imprimer : dossier client, étiquettes, schéma, synoptique, nomenclature (cochez les parties)",
            onclick: () => fenetreImpressionTableau(nom.value || "Tableau", d, p),
          },
          iconeImprimante(),
          "Imprimer"
        ),
        h(
          "button",
          {
            class: "btn",
            style: "font-size:18px;padding:4px 12px",
            title: "Imprimer, exporter ou importer le tableau (.json), dupliquer, supprimer",
            onclick: menu,
          },
          "☰"
        )
      ),
      barreArmoires,
      h("div", { class: "et-ligne-haut" }, onglets, actionsArmoires, barre),
      corps,
      schemaZone
    )
  );
  majVue();
  majArmoires().catch(erreur);
  // clavier : Ctrl+Z / Ctrl+Y, Suppr, ← →, Échap
  const clavier = e => {
    if (!rangeesZone.isConnected) return document.removeEventListener("keydown", clavier);
    if (document.querySelector(".modale:not(.cache)")) return;
    const dansChamp = /INPUT|SELECT|TEXTAREA/.test((e.target || {}).tagName || "");
    if ((e.ctrlKey || e.metaKey) && !e.altKey && /^[zy]$/i.test(e.key) && !dansChamp) {
      e.preventDefault();
      if (e.key.toLowerCase() === "y" || e.shiftKey) retablir();
      else annuler();
      return;
    }
    if (!sel || dansChamp) return;
    const r = d.rangees[sel.r];
    if (e.key === "Delete" && multi.size > 1) {
      e.preventDefault();
      supprimerMulti();
      return;
    }
    if (e.key === "Delete") {
      r.modules.splice(sel.i, 1);
      sel = null;
      changer();
      e.preventDefault();
    } else if (e.key === "Escape") {
      sel = null;
      multi.clear();
      dessiner();
    } else if (e.key === "ArrowRight" && sel.i < r.modules.length - 1) {
      sel = { r: sel.r, i: sel.i + 1 };
      dessiner();
      e.preventDefault();
    } else if (e.key === "ArrowLeft" && sel.i > 0) {
      sel = { r: sel.r, i: sel.i - 1 };
      dessiner();
      e.preventDefault();
    }
  };
  document.addEventListener("keydown", clavier);
  dessiner();
  if (arg && arg.rattacher) rattacher().catch(erreur);
}

/* -- fenêtre des thèmes : disposition (zones), couleurs, bord ; aperçu en direct -- */
function fenetreThemes(idCourant, apres, hauteur, couleursPropres) {
  const themes = etThemes().map(t => JSON.parse(JSON.stringify(t)));
  let t = themes.find(x => x.id === idCourant) || themes[0];
  const choix = h("select", {});
  // thème par défaut : celui des nouveaux tableaux (★ dans la liste)
  let defaut = (PARAMS.etiquettes || {}).theme_defaut || "classique";
  const caseDefaut = h("input", { type: "checkbox" });
  caseDefaut.addEventListener("change", () => {
    if (caseDefaut.checked) defaut = t.id;
    else if (defaut === t.id) defaut = "classique";
    majChoix();
  });
  const majChoix = () => {
    choix.replaceChildren(...themes.map(x => h("option", { value: x.id }, x.nom + (x.id === defaut ? " ★" : ""))));
    choix.value = t.id;
    caseDefaut.checked = t.id === defaut;
  };
  choix.addEventListener("change", () => {
    t = themes.find(x => x.id === choix.value);
    rendre();
  });
  const HT = Number(hauteur) || 30; // (hauteur des étiquettes du tableau ouvert : zones réglées en mm pour elle)
  const exemple = [
    { genre: "general", rep: "Q0", texte: "Général", calibre: "40 A", poles: "2P", picto: "general", largeur: 2, desc: "AGCP 15/45 A" },
    {
      genre: "diff",
      rep: "ID1",
      texte: "Différentiel",
      calibre: "40 A",
      sens: "30 mA",
      type: "A",
      picto: "differentiel",
      largeur: 2,
      desc: "Rangée 1",
    },
    { genre: "disj", rep: "Q1", texte: "Plaque de cuisson", calibre: "32 A", picto: "cuisson", desc: "Cuisine" },
    { genre: "disj", rep: "Q2", texte: "Prises\nséjour", calibre: "16 A", picto: "prise", desc: "6 PC" },
    { genre: "disj", rep: "Q3", texte: "Éclairage", calibre: "10 A", picto: "lumiere", desc: "Séjour, entrée", couleur: "#7c3aed" },
    { genre: "autre", rep: "KA1", texte: "Contacteur heures creuses", calibre: "20 A", picto: "horloge", desc: "Chauffe-eau" },
    { genre: "vide" },
  ];
  const apercu = h("div", { class: "et-apercu" });
  const zones = h("div", { class: "pile", style: "gap:4px" });
  const couleurs = h("div", {
    style: "display:grid;grid-template-columns:max-content 60px 60px max-content;gap:4px 10px;align-items:center;justify-content:start",
  });
  const motifsBloc = h("div", {
    style: "display:grid;grid-template-columns:max-content 60px 60px max-content;gap:4px 10px;align-items:center;justify-content:start",
  });
  const general = h("div", { style: "display:flex;gap:12px;flex-wrap:wrap;align-items:end" });
  const majApercu = () => {
    apercu.replaceChildren(
      etDessinRangee(exemple, t, { pas: 18, hauteur: HT, modules: 10 }, 3.4),
      h(
        "div",
        { class: "sous", style: "margin-top:6px" },
        "Exemple à l'échelle × 3,4, étiquettes de " +
          HT +
          " mm de haut, 18 mm par module ; Q3 a sa propre couleur (choisie dans son panneau)."
      )
    );
    const tot = t.zones.reduce((a, z) => a + (Number(z.h) || 0), 0);
    totalMm.textContent =
      "Total des zones : " +
      String(Math.round(tot * 10) / 10).replace(".", ",") +
      " mm" +
      (Math.abs(tot - HT) > 0.05
        ? " pour des étiquettes de " + String(HT).replace(".", ",") + " mm : les zones sont agrandies ou réduites d'autant."
        : " = la hauteur des étiquettes.");
  };
  const couleurChamp = (val, change) => {
    const i = h("input", {
      type: "color",
      value: /^#[0-9a-f]{6}$/i.test(val || "") ? val : "#000000",
      style: "width:42px;height:26px;padding:0",
    });
    i.addEventListener("input", () => change(i.value));
    return i;
  };
  const totalMm = h("span", { class: "sous" });
  // hauteurs des zones en mm, pour la hauteur des étiquettes du tableau (un thème venu d'une autre hauteur est ramené à celle-ci)
  const enMm = th => {
    const tot = th.zones.reduce((a, z) => a + (Number(z.h) || 0), 0) || 1;
    if (Math.abs(tot - HT) > 0.05) th.zones.forEach(z => (z.h = Math.round(((Number(z.h) || 0) * HT * 10) / tot) / 10));
  };
  // (case « Couleur automatique du thème » : suit le thème affiché)
  const autoC = h("input", { type: "checkbox" });
  const autoBloc = h("div", {}, couleurs);
  autoC.addEventListener("change", () => {
    t.couleurAuto = autoC.checked;
    autoBloc.style.display = autoC.checked ? "" : "none";
    majApercu();
  });
  function rendre() {
    autoC.checked = t.couleurAuto !== false;
    autoBloc.style.display = autoC.checked ? "" : "none";
    enMm(t);
    majChoix();
    zones.replaceChildren(
      h(
        "div",
        { class: "et-zone et-zone-titre" },
        ...["Contenu", "Hauteur (mm)", "", "Texte (pt)", "G", "I", "MAJ", "Align.", "Fond", "Couleur du texte", "Trait", ""].map(x =>
          h("span", {}, x)
        )
      ),
      ...t.zones.map((z, i) => {
        const sChamp = h(
          "select",
          {},
          Object.entries(ET_CHAMPS).map(([k, l]) => h("option", { value: k }, l))
        );
        sChamp.value = z.champ;
        sChamp.addEventListener("change", () => ((z.champ = sChamp.value), rendre()));
        const num = (cle, min, max, pas) => {
          const n = h("input", { type: "number", min, max, step: pas, value: z[cle] ?? "", style: "width:58px" });
          n.addEventListener("input", () => ((z[cle] = parseFloat(n.value) || 0), majApercu()));
          return n;
        };
        const cas = cle => {
          const c = h("input", { type: "checkbox", checked: !!z[cle] });
          c.addEventListener("change", () => ((z[cle] = c.checked), majApercu()));
          return c;
        };
        const align = h(
          "select",
          {},
          h("option", { value: "g" }, "gauche"),
          h("option", { value: "c" }, "centre"),
          h("option", { value: "d" }, "droite")
        );
        align.value = z.align || "c";
        align.addEventListener("change", () => ((z.align = align.value), majApercu()));
        // fond : aucun, couleur de l'étiquette (fonction, type ou la sienne), ou couleur choisie
        const fondSel = h(
          "select",
          {},
          h("option", { value: "" }, "aucun"),
          h("option", { value: "genre" }, "couleur de l'étiquette"),
          h("option", { value: "c" }, "choisi")
        );
        fondSel.value = !z.fond ? "" : z.fond === "genre" ? "genre" : "c";
        const fondCoul = couleurChamp(z.fond && z.fond !== "genre" ? z.fond : "#f3f4f6", v => ((z.fond = v), majApercu()));
        fondCoul.style.display = fondSel.value === "c" ? "" : "none";
        fondSel.addEventListener("change", () => {
          z.fond = fondSel.value === "c" ? fondCoul.value : fondSel.value;
          fondCoul.style.display = fondSel.value === "c" ? "" : "none";
          majApercu();
        });
        const texSel = h(
          "select",
          {},
          h("option", { value: "" }, "auto"),
          h("option", { value: "genre" }, "couleur de l'étiquette"),
          h("option", { value: "c" }, "choisi")
        );
        texSel.value = !z.couleur ? "" : z.couleur === "genre" ? "genre" : "c";
        const texCoul = couleurChamp(z.couleur && z.couleur !== "genre" ? z.couleur : "#000000", v => ((z.couleur = v), majApercu()));
        texCoul.style.display = texSel.value === "c" ? "" : "none";
        texSel.addEventListener("change", () => {
          z.couleur = texSel.value === "c" ? texCoul.value : texSel.value;
          texCoul.style.display = texSel.value === "c" ? "" : "none";
          majApercu();
        });
        const bouton = (lib, titre, f, off) =>
          h("button", { class: "btn petit", title: titre, disabled: !!off, onclick: () => (f(), rendre()) }, lib);
        const texteZone = z.champ !== "picto" && z.champ !== "vide";
        return h(
          "div",
          { class: "et-zone" },
          sChamp,
          num("h", 0.5, 80, 0.5),
          h("span"),
          texteZone ? num("taille", 3, 24, 0.5) : h("span"),
          texteZone ? cas("gras") : h("span"),
          texteZone ? cas("italique") : h("span"),
          texteZone ? cas("maj") : h("span"),
          texteZone ? align : h("span"),
          h("span", { style: "display:flex;gap:2px" }, fondSel, fondCoul),
          z.champ !== "vide" ? h("span", { style: "display:flex;gap:2px" }, texSel, texCoul) : h("span"),
          cas("trait"),
          h(
            "span",
            { style: "display:flex;gap:2px" },
            bouton("↑", "Monter", () => ([t.zones[i - 1], t.zones[i]] = [t.zones[i], t.zones[i - 1]]), !i),
            bouton("↓", "Descendre", () => ([t.zones[i + 1], t.zones[i]] = [t.zones[i], t.zones[i + 1]]), i === t.zones.length - 1),
            bouton("✕", "Retirer la zone", () => t.zones.splice(i, 1), t.zones.length < 2)
          )
        );
      }),
      h(
        "div",
        {},
        h(
          "button",
          {
            class: "btn petit",
            onclick: () => {
              t.zones.push({ champ: "desc", h: 4, taille: 5, align: "c" });
              rendre();
            },
          },
          "+ Zone"
        ),
        " ",
        totalMm,
        h(
          "p",
          { class: "sous", style: "margin:4px 0 0" },
          "Zones de haut en bas, hauteurs en mm pour des étiquettes de " +
            String(HT).replace(".", ",") +
            " mm (une autre hauteur d'étiquette les agrandit ou les réduit d'autant). Texte : taille en points, au plus : un texte trop long pour la zone est réduit (jusqu'à 55 %) puis coupé ; agrandissez la zone pour qu'il grossisse."
        )
      )
    );
    // couleurs : par fonction ou par type de circuit
    t.couleurs = t.couleurs || JSON.parse(JSON.stringify(ET_COULEURS));
    t.couleursType = t.couleursType || JSON.parse(JSON.stringify(ET_COULEURS_TYPE));
    const par = h(
      "select",
      {},
      h("option", { value: "fonction" }, "par fonction (général, différentiel, disjoncteur…)"),
      h("option", { value: "type" }, "par type de circuit (éclairage, prises… d'après le pictogramme)")
    );
    par.value = t.couleurPar === "type" ? "type" : "fonction";
    par.addEventListener("change", () => ((t.couleurPar = par.value), rendre()));
    // (motif d'une couleur : pour la reconnaître sans la voir — daltoniens ; une étiquette qui a sa propre couleur
    //  prend le motif de cette couleur)
    t.motifs = t.motifs || {};
    const choixMotif = couleurDe => {
      const sm = h(
        "select",
        { style: "width:auto;max-width:200px" },
        ...Object.entries(ET_HACHURES).map(([k, lib]) => h("option", { value: k }, lib))
      );
      sm.value = t.motifs[String(couleurDe() || "").toLowerCase()] || "";
      sm.addEventListener("change", () => {
        const k = String(couleurDe() || "").toLowerCase();
        if (sm.value) t.motifs[k] = sm.value;
        else delete t.motifs[k];
        rendre();
      });
      return sm;
    };
    const lignes = (table, libs) =>
      Object.keys(libs).flatMap(g => {
        const c = (table[g] = table[g] || { fond: "#6b7280", texte: "#ffffff" });
        return [
          h("span", {}, libs[g]),
          couleurChamp(c.fond, v => {
            // (le motif suit la couleur)
            const ancien = t.motifs[String(c.fond).toLowerCase()];
            c.fond = v;
            if (ancien && !t.motifs[v.toLowerCase()]) t.motifs[v.toLowerCase()] = ancien;
            majApercu();
          }),
          couleurChamp(c.texte, v => ((c.texte = v), majApercu())),
          choixMotif(() => c.fond),
        ];
      });
    // (couleurs propres d'étiquettes, hors de celles du thème : leur motif)
    const duTheme = new Set(
      [...Object.values(t.couleurs || {}), ...(t.couleurPar === "type" ? Object.values(t.couleursType || {}) : [])].map(c =>
        String(c.fond).toLowerCase()
      )
    );
    const autres = [...new Set([...(couleursPropres || []).map(c => c.toLowerCase()), ...Object.keys(t.motifs)])].filter(
      k => !duTheme.has(k)
    );
    const nouvelle = couleurChamp("#2563eb", () => {});
    const motifTout = h("input", { type: "checkbox", checked: !!t.motifTout });
    motifTout.addEventListener("change", () => ((t.motifTout = motifTout.checked), majApercu()));
    couleurs.replaceChildren(
      h("label", { class: "champ", style: "grid-column:1 / -1" }, h("span", {}, "Couleur des étiquettes"), par),
      h("b", {}, t.couleurPar === "type" ? "Type de circuit" : "Fonction"),
      h("b", {}, "Fond"),
      h("b", {}, "Texte"),
      h("b", { title: "Motif de la couleur, pour la reconnaître sans la voir (daltoniens)" }, "Motif"),
      ...(t.couleurPar === "type"
        ? [...lignes(t.couleursType, ET_TYPES), ...lignes(t.couleurs, { general: "Général (fonction)", diff: "Différentiel (fonction)" })]
        : lignes(t.couleurs, Object.fromEntries(Object.entries(ET_GENRES).map(([k, l]) => [k, l.replace(/ \(.*/, "")]))))
    );
    // (couleurs propres et « toute la case » : à part, visibles même sans couleur automatique)
    motifsBloc.replaceChildren(
      h("b", { style: "grid-column:1 / -1;margin-top:6px" }, "Motifs des couleurs propres aux étiquettes (daltoniens)"),
      ...autres.flatMap(k => [
        h(
          "span",
          {},
          (couleursPropres || []).some(c => c.toLowerCase() === k) ? "Couleur d'étiquettes de ce tableau" : "Couleur d'étiquette"
        ),
        h("span", { style: `display:inline-block;width:42px;height:22px;border:1px solid #94a3b8;background:${k}` }),
        t.motifs[k]
          ? h("button", { class: "btn petit", title: "Retirer ce motif", onclick: () => (delete t.motifs[k], rendre()) }, "✕")
          : h("span"),
        choixMotif(() => k),
      ]),
      h("span", {}, "Autre couleur (propre à des étiquettes)"),
      nouvelle,
      h("span"),
      (() => {
        const sm = h(
          "select",
          { style: "width:auto;max-width:200px" },
          h("option", { value: "" }, "motif…"),
          ...Object.entries(ET_HACHURES)
            .filter(([k]) => k)
            .map(([k, lib]) => h("option", { value: k }, lib))
        );
        sm.addEventListener("change", () => {
          if (sm.value) t.motifs[nouvelle.value.toLowerCase()] = sm.value;
          rendre();
        });
        return sm;
      })(),
      h(
        "label",
        { class: "sous", style: "grid-column:1 / -1;display:flex;gap:6px;align-items:center" },
        motifTout,
        "Motif sur toute la case (sinon seulement sur la partie colorée de l'étiquette)"
      ),
      h(
        "p",
        { class: "sous", style: "grid-column:1 / -1;margin:2px 0 0" },
        "Une étiquette peut aussi avoir sa propre couleur (son panneau) : elle passe avant, pour repérer d'un coup d'œil les circuits d'un même général, d'un délesteur… Elle prend le motif de sa couleur."
      )
    );
    t.bord = t.bord || { couleur: "#000000", ep: 0.25 };
    const ep = h("input", { type: "number", min: 0, max: 1.5, step: 0.05, value: t.bord.ep, style: "width:70px" });
    ep.addEventListener("input", () => ((t.bord.ep = Math.max(0, parseFloat(ep.value) || 0)), majApercu()));
    general.replaceChildren(
      h(
        "label",
        { class: "champ" },
        h("span", {}, "Fond de l'étiquette"),
        couleurChamp(t.fond || "#ffffff", v => ((t.fond = v), majApercu()))
      ),
      h(
        "label",
        { class: "champ" },
        h("span", {}, "Bord"),
        couleurChamp(t.bord.couleur, v => ((t.bord.couleur = v), majApercu()))
      ),
      h("label", { class: "champ" }, h("span", {}, "Épaisseur du bord (mm, 0 : aucun)"), ep)
    );
    majApercu();
  }
  const corps = h(
    "div",
    { class: "pile" },
    h(
      "div",
      { style: "display:flex;gap:6px;align-items:end;flex-wrap:wrap" },
      h("label", { class: "champ" }, h("span", {}, "Thème"), choix),
      h(
        "button",
        {
          class: "btn petit",
          title: "Un nouveau thème, copie de celui-ci",
          onclick: () => {
            const n = JSON.parse(JSON.stringify(t));
            n.id = "t" + Date.now().toString(36);
            n.nom = t.nom + " (copie)";
            themes.push(n);
            t = n;
            rendre();
          },
        },
        "+ Copie"
      ),
      h(
        "button",
        {
          class: "btn petit",
          title: "Changer le nom de ce thème",
          onclick: () => {
            // (le nom se tape à la place de la liste ; Entrée ou clic ailleurs : gardé, Échap : annulé)
            const champ = h("input", { type: "text", value: t.nom, style: "width:220px" });
            let fait = false;
            const finir = garder => {
              if (fait) return;
              fait = true;
              if (garder) t.nom = champ.value.trim() || t.nom;
              champ.replaceWith(choix);
              majChoix();
            };
            champ.addEventListener("keydown", e => {
              if (e.key === "Enter") (e.preventDefault(), e.stopPropagation(), finir(true));
              if (e.key === "Escape") (e.preventDefault(), e.stopPropagation(), finir(false));
            });
            champ.addEventListener("blur", () => finir(true));
            choix.replaceWith(champ);
            champ.focus();
            champ.select();
          },
        },
        "Renommer"
      ),
      h(
        "button",
        {
          class: "btn petit",
          onclick: () => {
            if (themes.length < 2) return toast("Il faut garder au moins un thème.", true);
            themes.splice(themes.indexOf(t), 1);
            t = themes[0];
            rendre();
          },
        },
        "Supprimer ce thème"
      ),
      h(
        "button",
        {
          class: "btn petit",
          title: "Remet les thèmes de départ, et ajoute ceux qui manquent (vos thèmes sont gardés)",
          onclick: () => {
            for (const o of ET_THEMES) {
              const k = themes.findIndex(x => x.id === o.id);
              if (k >= 0) themes[k] = JSON.parse(JSON.stringify(o));
              else themes.push(JSON.parse(JSON.stringify(o)));
            }
            t = themes.find(x => x.id === t.id) || themes[0];
            rendre();
          },
        },
        "Thèmes de départ"
      ),
      h(
        "label",
        {
          style: "display:flex;gap:5px;align-items:center;margin-left:6px",
          title: "Thème donné aux nouveaux tableaux (★ dans la liste) ; gardé aux mises à jour du logiciel",
        },
        caseDefaut,
        "Thème par défaut"
      )
    ),
    h("div", {}, h("b", {}, "Aperçu"), apercu),
    general,
    h("div", {}, h("b", {}, "Disposition (zones de l'étiquette, de haut en bas)"), zones),
    // (couleur automatique : d'après la fonction ou le type de circuit ; décochée, une étiquette n'a de couleur que
    //  celle qu'on lui donne dans son panneau)
    h(
      "div",
      {},
      h("label", { style: "font-weight:700;display:flex;gap:6px;align-items:center" }, autoC, "Couleur automatique du thème"),
      autoBloc,
      motifsBloc
    )
  );
  rendre();
  ouvrirModale(
    "Thèmes des étiquettes",
    corps,
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              if (!themes.some(x => x.id === defaut)) defaut = themes[0].id;
              await etEnregistrerThemes(themes, defaut);
              fermerModale();
              apres(t.id);
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Enregistrer et utiliser ce thème"
      ),
    ],
    { largeur: "min(1100px, 98vw)" }
  );
}

/* -- impression : à l'échelle, une bande par rangée (coupée en morceaux si plus large que la feuille) ;
 *    marges de page à zéro (le navigateur n'ajoute alors ni date, ni adresse, ni numéro de page) -- */
/** étiquettes à imprimer, en taille réelle : bandes d'au plus la largeur utile de la feuille ; sous chacune,
 *  au choix, la bande des calibres ; un trait de découpe (pointillé) autour */
function etPagesEtiquettes(nom, d, o) {
  const T = etTheme(d.theme),
    f = d.format,
    fx = Number((PARAMS.etiquettes || {}).correction_largeur) || 1; // (☰ > Régler l'échelle d'impression)
  const lm = m => (m.largeur || ET_LARGEUR[m.genre] || 1) * f.pas;
  const larg = r => r.modules.reduce((t, m) => t + lm(m), 0);
  const plusLarge = Math.max(0, ...d.rangees.filter(r => !r.invisible).map(larg));
  const paysage = plusLarge > 186;
  const utile = paysage ? 273 : 186;
  const bandes = [];
  d.rangees.forEach((r, ri) => {
    if (!r.modules.length || r.invisible) return; // (rangée invisible : pas d'étiquettes)
    let cur = [],
      l = 0,
      n = 1;
    for (const m0 of r.modules) {
      // (module invisible : ne dépasse pas du plastron — sa place reste, étiquette vierge, sans calibre)
      const m = m0.invisible ? { genre: "vide", largeur: m0.largeur || ET_LARGEUR[m0.genre] || 1 } : m0;
      const w = lm(m);
      if (cur.length && l + w > utile) {
        bandes.push({ titre: "Rangée " + (ri + 1) + " (" + n++ + ")", mods: cur });
        cur = [];
        l = 0;
      }
      cur.push(m);
      l += w;
    }
    bandes.push({ titre: "Rangée " + (ri + 1) + (n > 1 ? " (" + n + ")" : ""), mods: cur });
  });
  if (!bandes.length) return null;
  // (bande des calibres et traits de coupe : toujours ; c'est découpé, puis jeté après la pose)
  const html = bandes
    .map(b => {
      const s = etDessinRangee(b.mods, T, f, 1);
      const L = s.viewBox.baseVal.width;
      s.setAttribute("width", (L * fx).toFixed(2) + "mm");
      s.setAttribute("preserveAspectRatio", "none");
      s.setAttribute("height", f.hauteur + "mm");
      s.setAttribute("xmlns", "http://www.w3.org/2000/svg");
      let cal = "";
      {
        // bande des calibres : une case par appareil, à coller sous la rangée
        let x = 0;
        const cases = b.mods
          .map(m => {
            const w = lm(m),
              t = m.genre === "vide" ? "" : (m.courbe && m.calibre ? m.courbe : "") + (m.calibre || ""),
              t2 =
                m.genre === "vide" || !(m.sens || (m.genre === "diff" && m.type))
                  ? ""
                  : [m.sens, m.type ? "type " + m.type : ""].filter(Boolean).join(" ");
            const ecrit = (txt, y, taille) =>
              `<text x="${x + w / 2}" y="${y}" font-size="${Math.min(taille, (w - 1) / Math.max(3, txt.length) / 0.55).toFixed(2)}" text-anchor="middle" font-weight="700">${echapperHtml(txt)}</text>`;
            const c =
              (x ? `<path d="M${x} 0v6" stroke="#fff" stroke-width=".3"/>` : "") +
              (t2 ? (t ? ecrit(t, 2.7, 2.4) : "") + ecrit(t2, 5.3, 2.1) : t ? ecrit(t, 4.1, 3) : "");
            x += w;
            return c;
          })
          .join("");
        cal = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${L} 6" width="${(L * fx).toFixed(2)}mm" height="6mm" preserveAspectRatio="none" class="cal"><rect width="${L}" height="6" fill="#e5e7eb"/><g font-family="Arial, sans-serif" fill="#111">${cases}</g></svg>`;
      }
      // (traits de coupe en pointillé, un petit ciseau au bout de chacun)
      const ciseau = haut => `<span class="ciseau" style="top:${haut}">${SVG_CISEAU}</span>`;
      // (la bande des calibres ne fait pas partie de l'étiquette : pas de trait de coupe dessous)
      return `<div class="bande"><div class="titre">${echapperHtml(nom)} — ${b.titre}</div><div class="decoupe${cal ? " avec-cal" : ""}">${ciseau(
        "0"
      )}${s.outerHTML}${cal ? `<div class="coupe-mil" style="top:${f.hauteur}mm"></div>${ciseau(f.hauteur + "mm")}` : ciseau("100%")}${cal}</div></div>`;
    })
    .join("");
  const aide = `Étiquettes à imprimer à <b>100 %</b> (« Échelle : 100 » ou « Taille réelle », pas « Ajuster à la page ») : ${String(f.hauteur).replace(".", ",")} mm de haut, ${String(f.pas).replace(".", ",")} mm par module${fx !== 1 ? ` (largeur corrigée de ${((fx - 1) * 100).toFixed(2).replace(".", ",")} % pour cette imprimante)` : ""}.`;
  return { html, paysage, aide };
}

/* -- schéma unifilaire : tiré des étiquettes -- */
/** arbre : tête (général) → différentiels → départs ; un départ va sous le dernier différentiel qui le précède
 *  (ordre des rangées), ou sous l'appareil choisi (« Alimenté par ») */
function etHierarchie(d) {
  // (étiquette seule : une étiquette sur un module, sans appareil — rien au schéma)
  const tous = d.rangees.flatMap(r => r.modules).filter(m => m.genre !== "vide" && etAppareil(m) !== "etiquette");
  const noeud = m => ({ m, enfants: [] });
  const racine = { m: null, enfants: [] },
    parRep = new Map();
  let tete = null,
    diffCourant = null;
  const nds = tous.map(m => {
    const n = noeud(m);
    if (m.rep) parRep.set(m.rep, n);
    return n;
  });
  racine.ext = []; // (bobines alimentées hors de ce tableau : à part, sans lien avec ses jeux de barres)
  for (const n of nds) {
    const m = n.m;
    if (m.alim_ext && ET_A_CONTACTS.includes(etAppareil(m))) {
      racine.ext.push(n);
      continue;
    }
    let p = m.parent && parRep.get(m.parent) !== n ? parRep.get(m.parent) : null;
    // (pas de boucle : un appareil ne peut pas être alimenté par un de ceux qu'il alimente)
    for (let q = p, k = 0; q && k < 50; q = q.m && q.m.parent ? parRep.get(q.m.parent) : null, k++)
      if (q === n) {
        p = null;
        break;
      }
    if (!p) {
      if (m.genre === "general") p = tete || racine;
      else if (m.genre === "diff") p = tete || racine;
      else p = diffCourant || tete || racine;
    }
    p.enfants.push(n);
    if (m.genre === "general" && !tete) tete = n;
    if (m.genre === "diff") diffCourant = n;
  }
  return racine;
}
const etNbConducteurs = m => {
  const p = String(m.poles || "")
    .toUpperCase()
    .replace(/\s/g, "");
  return p === "1P" ? 1 : p === "1P+N" || p === "2P" ? 2 : p === "3P" ? 3 : p === "3P+N" || p === "4P" ? 4 : 2;
};
function etSymboleSchema(m, avecEnfants) {
  const ap = etAppareil(m);
  // (contacteur, télérupteur, minuterie alimentés par un départ : leur bobine ; leur contact va sur les départs commandés)
  if (ap === "contacteur") return "bobine";
  if (ap === "bobine_mn" || ap === "bobine_mx") return ap;
  if (ap === "voyant") return "voyant";
  if (ap === "contact") return m.nf ? "contact_nf_simple" : "contact_simple";
  if (ap === "arret_urgence" || ap === "poussoir") return ap;
  if (ap === "telerupteur") return "telerupteur";
  if (ap === "minuterie") return "minuterie";
  if (ap === "horloge") return "horloge_moteur"; // (alimentée : son moteur ; ses contacts sont sur les départs)
  if (ap === "autre") return "autre";
  if (ap === "repartiteur") return "repartiteur";
  if (ap === "parafoudre") return "parafoudre";
  if (ap === "fusible") return "fusible";
  if (ap === "porte_fusible") return "porte_fusible";
  if (ap === "compteur") return "compteur";
  if (ap === "sectionneur") return "sectionneur";
  if (ap === "interrupteur") return "interrupteur";
  if (ap === "agcp") return "agcp";
  if (ap === "inter_sectionneur") return "inter_sectionneur";
  if (ap === "inter_differentiel") return "inter_differentiel";
  if (ap === "disj_differentiel") return "disj_differentiel";
  // (prise modulaire : aucun symbole, le fil continue jusqu'à son pictogramme)
  if (ap === "prise") return "fil";
  // (appareil qui a son propre symbole dans schema_symboles.js, ex. transformateur : il suffit de l'y ajouter)
  if (SCHEMA_SYMBOLES[ap]) return ap;
  // (autre appareil sans symbole, ex. prise modulaire : le rectangle avec son nom)
  if (m.genre === "autre") return "autre";
  return avecEnfants === undefined ? "disjoncteur" : "disjoncteur";
}
/** pictogramme deviné d'après le type de circuit tapé (« prises », « radiateur »…) */
const ET_PICTO_TEXTE = [
  [/sèche[- ]?serviette|seche[- ]?serviette/, "seche_serviettes"],
  [/sèche[- ]?linge|seche[- ]?linge/, "seche_linge"],
  [/lave[- ]?linge/, "lave_linge"],
  [/lave[- ]?vaisselle/, "lave_vaisselle"],
  [/chauffe[- ]?eau|cumulus|ballon/, "chauffe_eau"],
  [/micro[- ]?onde/, "micro_ondes"],
  [/ext[ée]rieur|jardin|terrasse/, "exterieur"],
  [/[ée]clairage|lumi[èe]re|^pl\b|spot/, "lumiere"],
  [/prise|^pc\b/, "prise"],
  [/plaque|cuisson|induction/, "cuisson"],
  [/\bfour\b/, "four"],
  [/chaudi[èe]re|\bpac\b|pompe [àa] chaleur/, "chaudiere"],
  [/radiateur|chauffage|convecteur|plancher chauffant/, "chauffage"],
  [/cong[ée]l/, "froid"],
  [/frigo|r[ée]frig|cave [àa] vin/, "frigo"],
  [/vmc|ventil/, "vmc"],
  [/volet/, "volet"],
  [/borne|irve|voiture/, "borne"],
  [/sonnette|carillon/, "sonnette"],
  [/alarme/, "alarme"],
  [/portail/, "portail_battant"],
  [/garage|porte de garage/, "portail"],
  [/interphone|visiophone|portier/, "interphone"],
  [/jour[ /-]*nuit|heures? creuses?|\bhc\b/, "jour_nuit"],
  [/pompe/, "pompe"],
  [/box|internet|t[ée]l[ée]phon|communication|vdi/, "communication"],
];
const etPictoDuTexte = t => {
  const s = String(t || "")
    .toLowerCase()
    .trim();
  const r = s && ET_PICTO_TEXTE.find(([re]) => re.test(s));
  return r && ET_PICTOS[r[1]] ? r[1] : "";
};
/** texte coupé en lignes d'au plus n caractères (aux espaces ; retours à la ligne tapés gardés) */
function etCouper(texte, n) {
  const out = [];
  for (const para of String(texte || "").split(/\r?\n/)) {
    let l = "";
    for (const mot of para.split(/\s+/).filter(Boolean)) {
      if (l && (l + " " + mot).length > n) (out.push(l), (l = ""));
      l = l ? l + " " + mot : mot;
      while (l.length > n * 1.4) (out.push(l.slice(0, n)), (l = l.slice(n)));
    }
    if (l) out.push(l);
  }
  return out;
}
/** libellé d'un appareil dans une liste de choix (Alimenté par, Commandé par…) : repère, texte, et le type de
 *  circuit (pictogramme) ou l'appareil, pour s'y retrouver même sans repère sur l'étiquette */
function etLibelleChoix(o) {
  const t = String(o.texte || "")
    .replace(/\s*\n\s*/g, " ")
    .trim();
  const type =
    o.genre === "disj" && o.picto && ET_PICTOS[o.picto] && o.picto !== "aucun"
      ? ET_PICTOS[o.picto][0]
      : (etLibelleAppareil(o) || "").replace(/ \(.*\)$/, "");
  // (et l'annotation — pièces — : pour distinguer plusieurs circuits d'éclairage)
  const an = String(o.desc || "")
    .replace(/\s*\n\s*/g, ", ")
    .trim();
  return [
    o.rep,
    t.length > 34 ? t.slice(0, 33) + "…" : t,
    type && type !== t ? "(" + type + ")" : "",
    an && an !== t ? "— " + (an.length > 34 ? an.slice(0, 33) + "…" : an) : "",
  ]
    .filter(Boolean)
    .join(" · ")
    .replace(" · (", " (")
    .replace(" · — ", " — ");
}
/** contacts d'un contacteur (télérupteur, minuterie) : [{ t: NO | NF, dep: repère du départ qui passe par lui }] ;
 *  remis d'accord avec les départs « Commandé par » lui (un départ ajouté de son côté prend un contact libre) */
/** repère de l'appareil qui alimente chaque étiquette (Map étiquette → repère) */
function etPeres(d) {
  const pere = new Map();
  const tour = (n, pa) => {
    if (n.m) pere.set(n.m, n.m.parent || (pa && pa.m && pa.m.rep) || "");
    n.enfants.forEach(e => tour(e, n.m ? n : null));
  };
  tour(etHierarchie(d), null);
  return pere;
}
function etContactsListe(d, m) {
  let l =
    Array.isArray(m.contacts) && m.contacts.length
      ? m.contacts.map(c => ({ t: c.t === "NF" ? "NF" : "NO", dep: c.dep || "", ...(c.lib ? { lib: c.lib } : {}) }))
      : null;
  if (!l) {
    const no = m.contacts_no ?? 1,
      nf = m.contacts_nf ?? 0;
    l = [...Array.from({ length: no }, () => ({ t: "NO", dep: "" })), ...Array.from({ length: nf }, () => ({ t: "NF", dep: "" }))];
    if (!l.length) l = [{ t: "NO", dep: "" }];
  }
  let lies = d.rangees.flatMap(r => r.modules).filter(o => o !== m && o.rep && o.commande === m.rep && etAppareil(o) !== "horloge");
  // (bobine commandée par m, alimentée par un départ qui est lui-même sur un contact de m : c'est ce même contact qui
  //  la commande — ex. IH1 coupe Q1, KM1 est alimenté par Q1 et « commandé par IH1 » —, pas un contact de plus)
  if (lies.length > 1) {
    const pere = etPeres(d);
    const reps = new Set(lies.map(o => o.rep));
    lies = lies.filter(o => !(ET_A_CONTACTS.includes(etAppareil(o)) && reps.has(pere.get(o))));
  }
  for (const c of l) if (c.dep && !lies.some(o => o.rep === c.dep)) c.dep = "";
  for (const o of lies)
    if (!l.some(c => c.dep === o.rep)) {
      const libre = l.find(c => !c.dep);
      if (libre) libre.dep = o.rep;
      else l.push({ t: "NO", dep: o.rep });
    }
  return l;
}
/** contacts d'un contacteur : « 2 NO + 1 NF » */
const etContacts = m => {
  const l = Array.isArray(m.contacts) && m.contacts.length ? m.contacts : null;
  const no = l ? l.filter(c => c.t !== "NF").length : (m.contacts_no ?? 1),
    nf = l ? l.filter(c => c.t === "NF").length : (m.contacts_nf ?? 0);
  return [no ? no + " NO" : "", nf ? nf + " NF" : ""].filter(Boolean).join(" + ");
};
/** le schéma, en SVG (unités ≈ mm à l'impression A3) ; avec opts.colonnes : découpé en folios de ce nombre de départs, les jeux de barres coupés portant le
 *  renvoi vers le folio suivant ou précédent (→ F2, F1 ←) ; chaque folio a son cartouche */
function etSchemaSvg(d, nom, p, opts) {
  const arbre = etHierarchie(d);
  (function sansAU(n) {
    // (organe qui alimente un départ — « Alimenté par » le contact — : dessiné en série, son contact au-dessus du départ)
    n.enfants = n.enfants.filter(e => !(e.m && ET_ORGANES.includes(etAppareil(e.m)) && !e.enfants.length));
    n.enfants.forEach(sansAU);
  })(arbre);
  const CW = 22, // (largeur d'une colonne de départ)
    S = 0.62, // (échelle des symboles 40 × 60)
    HS = 60 * S;
  // (un départ qui alimente la bobine de son propre télérupteur, ou d'une minuterie, qui le commande : la bobine et le
  //  contact du départ côte à côte sous lui — « Commandé par » le télérupteur, ou seul enfant télérupteur)
  const preparer = n => {
    n.enfants.forEach(preparer);
    if (!n.m || n.m.genre !== "disj") return;
    // (télérupteur ou minuterie alimentés par ce départ, sans autre départ commandé : leur contact est sur ce même
    //  circuit, juste à côté de la bobine ; il porte le texte, les pièces, le pictogramme du télérupteur)
    const tous = d.rangees.flatMap(r => r.modules);
    const PA = ["telerupteur", "horloge", "contacteur", "general", "differentiel"];
    // (télérupteur, minuterie, contacteur dont un ou des contacts sont sur ce même disjoncteur, qui alimente aussi sa
    //  bobine : chaque contact juste à côté de la bobine, avec ce que l'appareil commande — son type de circuit, ses
    //  pièces, son pictogramme ; télérupteur ou minuterie sans contact réglé ni départ commandé : un contact d'office ;
    //  un contact alimenté par un autre départ reste dessiné sur ce départ, avec les informations de ce départ)
    for (const bob of n.enfants.filter(
      e => e.m && !e.virtuel && ["telerupteur", "minuterie", "contacteur", ...ET_BOBINES_DECL].includes(etAppareil(e.m))
    )) {
      const liste = Array.isArray(bob.m.contacts) && bob.m.contacts.some(c => c.dep) ? bob.m.contacts : null;
      let ici = liste ? liste.filter(c => c.dep === n.m.rep) : n.m.commande === bob.m.rep ? [{ t: "NO" }] : [];
      if (
        !ici.length &&
        !liste &&
        etAppareil(bob.m) !== "contacteur" &&
        !ET_BOBINES_DECL.includes(etAppareil(bob.m)) &&
        !tous.some(o => o !== bob.m && o !== n.m && o.commande === bob.m.rep)
      )
        ici = [{ t: "NO" }];
      if (!ici.length) continue;
      // (« tout le circuit passe par le contact » : le contact porte ce que le départ alimente, sans ligne en direct)
      // (case « N'alimente que… » du disjoncteur ; sinon l'ancienne case du contacteur)
      const seulC = n.m.alimente_seul !== undefined ? !!n.m.alimente_seul : !!bob.m.seul_circuit;
      if (seulC) n.seulCircuit = true;
      const leg = seulC
        ? {
            ...n.m,
            texte: n.m.texte || bob.m.texte,
            desc: n.m.desc || bob.m.desc || "",
            picto: n.m.picto && n.m.picto !== "aucun" ? n.m.picto : bob.m.picto && !PA.includes(bob.m.picto) ? bob.m.picto : n.m.picto,
            recepteurs: n.m.recepteurs || bob.m.recepteurs,
          }
        : {
            ...n.m,
            texte: bob.m.texte || n.m.texte,
            desc: bob.m.desc || "",
            picto: bob.m.picto && !PA.includes(bob.m.picto) ? bob.m.picto : n.m.picto,
            recepteurs: bob.m.recepteurs,
            alimente: "",
          };
      bob.aContact = true;
      const virtuels = ici.map(c => ({
        m: { ...n.m, commande: bob.m.rep },
        leg: c.lib ? { ...leg, desc: c.lib } : leg,
        enfants: [],
        virtuel: true,
        nf: c.t === "NF",
      }));
      n.enfants.splice(n.enfants.indexOf(bob) + 1, 0, ...virtuels);
    }
    // (départ qui passe par plusieurs contacts d'un même appareil — NO voyant vert, NF voyant rouge… — : une
    //  branche par contact, chacune avec ce qu'elle alimente)
    const cmdN = !n.enfants.length && n.m.commande && tous.find(o => o.rep === n.m.commande);
    const ses = cmdN && Array.isArray(cmdN.contacts) ? cmdN.contacts.filter(c => c.dep === n.m.rep) : [];
    if (ses.length > 1)
      n.enfants = ses.map(c => ({
        m: { ...n.m, commande: cmdN.rep },
        leg: { ...n.m, desc: c.lib || n.m.desc || "", texte: c.lib ? "" : n.m.texte },
        enfants: [],
        virtuel: true,
        nf: c.t === "NF",
      }));
    // (et à gauche, la ligne des autres pièces du disjoncteur — sauf le télérupteur seul, dessiné à part)
    const seulTL =
      n.enfants.length === 2 &&
      n.enfants.some(e => e.virtuel) &&
      n.enfants.some(e => e.m && ["telerupteur", "minuterie"].includes(etAppareil(e.m)) && !e.m.commande); // (commandé par un poussoir… : dessin ordinaire, le contact de commande avant la bobine)
    // (case « N'alimente que… » décochée : le disjoncteur garde sa ligne de départ à côté de ce qu'il alimente ;
    //  cochée : pas de ligne propre ; sans réglage : comme avant)
    const propre =
      n.m.alimente_seul === false
        ? n.enfants.length > 0
        : n.m.alimente_seul === true
          ? false
          : ses.length < 2 && n.enfants.some(e => e.virtuel) && !seulTL && !n.seulCircuit && (n.m.texte || n.m.desc || n.m.picto);
    if (propre && !n.enfants.some(e => e.ligne))
      n.enfants.unshift({ m: { ...n.m, commande: "" }, enfants: [], virtuel: true, ligne: true });
  };
  preparer(arbre);
  const largeur = n => (n.enfants.length ? n.enfants.reduce((t, e) => t + largeur(e), 0) : CW);
  const morceaux = [];
  const barres = []; // (jeux de barres : pour les renvois entre folios)
  const segs = []; // (traits : pour cadrer chaque folio en hauteur sur ce qu'il montre)
  const textesSym = []; // (repères et caractéristiques des appareils : { x de la colonne, texte SVG })
  let barreDe = ""; // (l'appareil qui alimente le jeu de barres en cours de dessin)
  const trait = (x1, y1, x2, y2, plus) => {
    if (y1 === y2 && /stroke-width="1.2"/.test(plus || ""))
      barres.push({ x1: Math.min(x1, x2), x2: Math.max(x1, x2), y: y1, rep: barreDe });
    segs.push([Math.min(x1, x2), Math.max(x1, x2), Math.min(y1, y2), Math.max(y1, y2)]);
    morceaux.push(`<path d="M${x1} ${y1}L${x2} ${y2}" ${plus || ""}/>`);
  };
  const texte = (x, y, t, taille, plus) =>
    morceaux.push(
      `<text x="${x}" y="${y}" font-size="${taille || 2.6}" ${/text-anchor/.test(plus || "") ? "" : 'text-anchor="middle"'} stroke="none" fill="#000" ${plus || ""}>${echapperHtml(t)}</text>`
    );
  // (petit texte à droite d'un symbole, coupé en lignes courtes : il ne déborde pas sur la colonne voisine)
  const texteCourt = (x, y, t, fs) => {
    const lignes = [];
    for (const mot of String(t || "")
      .split(/\s+/)
      .filter(Boolean)) {
      const der = lignes[lignes.length - 1];
      if (der !== undefined && (der + " " + mot).length <= 9) lignes[lignes.length - 1] = der + " " + mot;
      else lignes.push(mot.slice(0, 11));
    }
    lignes.slice(0, 3).forEach((l, i) => texte(x, y + i * fs * 1.15, l, fs, 'text-anchor="start"'));
  };
  // (symboles larges : bobines, compteur, horloge, autre appareil — le repère à côté, plus loin du milieu)
  const LARGES = [
    "bobine",
    "bobine_mn",
    "bobine_mx",
    "voyant",
    "telerupteur",
    "minuterie",
    "horloge_moteur",
    "compteur",
    "autre",
    "repartiteur",
    "transformateur",
  ];
  // (place de chaque symbole dessiné : pour le renvoi de liaison mécanique d'une bobine MN / MX)
  const posSym = new Map();
  const ETROITS = ["disjoncteur", "disj_differentiel", "fusible", "porte_fusible", "sectionneur", "interrupteur", "inter_sectionneur"];
  const symbole = (cle, cx, y, m) => {
    if (m && m.rep) posSym.set(m.rep, { cx, y, cle });
    if (cle === "autre" && !SCHEMA_SYMBOLES.autre) {
      // (autre appareil : un rectangle avec son nom — « Texte dans le symbole », sinon le début du texte)
      // (deux lignes au plus : « Texte dans le symbole » coupé à l'espace ou au retour à la ligne, sinon les deux premiers
      //  mots du texte)
      const lignes = String(m.sym_texte || String(m.texte || m.desc || "").split("\n")[0] || "?")
        .trim()
        .split(/\s+/)
        .reduce((acc, mot) => {
          if (acc.length < 2) acc.push(mot);
          else acc[1] += " " + mot;
          return acc;
        }, [])
        .map(x => x.slice(0, 9));
      morceaux.push(
        `<path d="M${cx} ${y}V${y + HS * 0.25}M${cx} ${y + HS * 0.75}V${y + HS}"/><rect x="${cx - 7}" y="${y + HS * 0.25}" width="14" height="${HS * 0.5}" rx=".4"/>`.replace(
          /\/>/g,
          ' stroke-width=".34"/>'
        )
      );
      const taille = Math.min(lignes.length > 1 ? 2.4 : 2.8, ...lignes.map(t => 12 / (0.56 * Math.max(3, t.length))));
      if (lignes.length > 1) {
        texte(cx, y + HS * 0.5 - 0.35, lignes[0], taille.toFixed(2));
        texte(cx, y + HS * 0.5 + taille + 0.05, lignes[1], taille.toFixed(2));
      } else texte(cx, y + HS * 0.5 + 1, lignes[0], taille.toFixed(2));
    } else morceaux.push(`<g transform="translate(${cx - 20 * S} ${y}) scale(${S})">${(SCHEMA_SYMBOLES[cle] || [])[1] || ""}</g>`);
    // (symbole étroit : repère et caractéristiques à droite ; symbole large — bobine, compteur, autre appareil — :
    //  repère collé au-dessus du rectangle, le reste collé dessous, sans ambiguïté entre deux lignes voisines)
    const large = LARGES.includes(cle);
    const [hautR, basR] = {
      compteur: [12 / 60, 48 / 60],
      autre: [0.25, 0.75],
      repartiteur: [25 / 60, 35 / 60],
      transformateur: [14 / 60, 46 / 60],
    }[cle] || [23 / 60, 37 / 60];
    const dessous = [];
    if ((m.genre === "disj" || m.genre === "autre") && ETROITS.includes(cle))
      for (const t of [
        (m.courbe && m.calibre ? m.courbe : "") + String(m.calibre || "").replace(/\s+/g, ""),
        // (disjoncteur différentiel en départ : sa sensibilité et son type)
        m.sens ? String(m.sens).replace(/\s+/g, "") + (m.type ? " " + m.type : "") : "",
        m.poles || "",
      ])
        if (t) dessous.push([t, 2.6, ""]);
    if (ET_A_CONTACTS.includes(etAppareil(m)) && etContacts(m)) dessous.push([etContacts(m), 2.3, ""]);
    if (ET_ORGANES.includes(etAppareil(m)) && m.texte) dessous.push([String(m.texte).split("\n")[0].slice(0, 12), 2.2, ""]);
    // (note au schéma : tension de bobine…)
    if (m.note && m.genre !== "diff")
      // (coupée en lignes courtes : elle ne passe pas sur la colonne voisine)
      for (const t of etCouper(m.note, Math.floor((CW - 6) / (2.4 * 0.5))).slice(0, 6)) dessous.push([t, 2.4, ' font-style="italic"']);
    // (textes à droite du symbole : à part, pour qu'un folio ne les rogne pas à sa limite — ils vont avec la colonne)
    const ecrire = (t, x, yy, fs, plus) =>
      textesSym.push({ x: cx, s: `<text x="${x}" y="${yy}" font-size="${fs}" stroke="none" fill="#000"${plus}>${echapperHtml(t)}</text>` });
    if (large) {
      ecrire(m.rep || "", cx + 1, y + hautR * HS - 1, 2.9, ' font-weight="700"');
      dessous.forEach(([t, fs, plus], i) => ecrire(t, cx + 1, y + basR * HS + 2.7 + i * 2.8, fs, plus));
    } else {
      // (contact NF : sous la lame, qui penche à droite)
      const hy = ["contact_nf_simple", "arret_urgence"].includes(cle) ? 0.8 : 0.3;
      ecrire(m.rep || "", cx + 4.5, y + HS * hy, 2.9, ' font-weight="700"');
      dessous.forEach(([t, fs, plus], i) => ecrire(t, cx + 4.5, y + HS * hy + 3.3 + i * 3, fs, plus));
    }
    // (cliquer l'appareil dans le schéma : son étiquette s'ouvre)
    if (m.rep)
      morceaux.push(
        `<rect class="sch-cible" fill="transparent" stroke="none" data-rep="${echapperHtml(m.rep)}" x="${cx - 10}" y="${y}" width="20" height="${HS}"/>`
      );
  };
  // conducteurs sous l'appareil : un trait par conducteur, le neutre terminé par un point
  const conducteurs = (m, cx, y) => {
    const bobine = ET_A_CONTACTS.includes(etAppareil(m));
    const n = bobine ? 2 : etNbConducteurs(m),
      po = bobine ? "1P+N" : String(m.poles || "").toUpperCase();
    morceaux.push(`<g transform="translate(${cx - 20} ${y})">${schConducteurs(n, 0, /N|2P|4P/.test(po) || !po)}</g>`);
  };
  const parRep = new Map(
    d.rangees
      .flatMap(r => r.modules)
      .filter(o => o.rep)
      .map(o => [o.rep, o])
  );
  // (compteurs de sous-comptage : les circuits qu'ils comptent — un tore et le repère du compteur sur leur ligne)
  const comptesDe = new Map();
  for (const o of d.rangees.flatMap(r => r.modules))
    if (o.rep && etAppareil(o) === "compteur" && Array.isArray(o.compte))
      for (const c of o.compte) comptesDe.set(c, [...(comptesDe.get(c) || []), o.rep]);
  // étiquette d'un départ : pictogramme, texte, calibre, section (lignes courtes)
  // (sous le pictogramme : les pièces — l'annotation —, à défaut le type de circuit ; le type aussi, au-dessus des
  //  pièces, quand il n'y a pas de pictogramme pour le dire)
  // (texte du bas agrandi au choix : d.schema_texte, 1,2 ou 1,4 — plus de lignes dans la même largeur)
  const kT = Math.min(1.6, Math.max(1, Number(d.schema_texte) || 1)),
    kB = Math.min(kT, 1.1); // (récepteurs, « → tableau » : sur une ligne, à peine agrandis — ils déborderaient sur la colonne voisine)
  const lignesDe = m =>
    etLignes(
      (m.desc ? (m.picto && m.picto !== "aucun" ? "" : (m.texte || "") + "\n") + m.desc : m.texte || "").trim(),
      CW - 1.5,
      24 * kT,
      8.5 * kT,
      false
    );
  // (circuit mixte : ses pictogrammes l'un sur l'autre ; la place se prend d'abord sur le trait sous son disjoncteur,
  //  raccourci — pour ce départ seulement —, ce qui manque encore est gardé sous tous les départs : textes alignés)
  const PP = 9; // (pas entre deux pictogrammes empilés, de 8 de haut)
  const nPicsDe = m => etPictosDe(m).filter(k => ET_PICTOS[k] && k !== "aucun").length;
  const besoin = m => (nPicsDe(m) > 1 ? 8 + (nPicsDe(m) - 1) * PP + 1 - 12 : 0);
  const gagne = m => Math.min(besoin(m), 6); // (le trait sous l'appareil : 10 → 4 au plus court)
  const extraPictos = Math.max(
    0,
    ...d.rangees
      .flatMap(r => r.modules)
      .filter(m => m.genre !== "vide")
      .map(m => besoin(m) - gagne(m))
  );
  const nbLignesMax = Math.min(
    kT > 1 ? 9 : 6,
    Math.max(
      0,
      ...d.rangees
        .flatMap(r => r.modules)
        .filter(m => m.genre !== "vide")
        .map(m => ((lignesDe(m) || {}).lignes || []).length)
    )
  );
  // (les étiquettes des départs sont toutes écrites à la même hauteur, sous le plus profond : les lignes descendent
  //  jusqu'à elles, comme sur les schémas d'usage ; rien ne chevauche une bobine ou un contact d'une colonne voisine)
  const aEcrire = [];
  const legende = (m, cx, y, monte) => aEcrire.push({ m, cx, y, monte: monte || 0 });
  const dessinerLegende = (m, cx, y, monte) => {
    let yy = y;
    const pics = etPictosDe(m).filter(k => ET_PICTOS[k] && k !== "aucun");
    if (pics.length > 1)
      // (circuit mixte : les pictogrammes l'un sous l'autre, un peu plus petits)
      pics.forEach((k, i) =>
        morceaux.push(`<g transform="translate(${cx - 4} ${yy + i * PP}) scale(${8 / 24})" stroke-width="1.8">${ET_PICTOS[k][1]}</g>`)
      );
    else if (pics.length)
      morceaux.push(`<g transform="translate(${cx - 5} ${yy}) scale(${10 / 24})" stroke-width="1.6">${ET_PICTOS[pics[0]][1]}</g>`);
    // (place des pictogrammes gardée : les textes et calibres alignés d'un départ à l'autre — un circuit mixte, monté
    //  d'autant que son trait a été raccourci, la reprend)
    yy += 12 + extraPictos + (monte || 0);
    // (la phase, en couleur, contre le trait du départ, juste au-dessus de l'étiquette : L1 marron, L2 noir, L3 gris)
    if (m.phase) {
      const COUL = { L1: "#8b4513", L2: "#000", L3: "#7a7a7a" };
      const parts = String(m.phase).split(/\s+/).filter(Boolean);
      morceaux.push(
        `<text x="${cx + 1}" y="${y - 3}" font-size="2.5" font-weight="700" stroke="none">${parts
          .map((t, k) => `<tspan fill="${COUL[t] || "#000"}">${(k ? " " : "") + echapperHtml(t)}</tspan>`)
          .join("")}</text>`
      );
    }
    // (d'abord la section, en gras, alignée d'un départ à l'autre ; puis le texte du départ — pièces —, réduit
    //  seulement s'il ne tient pas dans la largeur de la colonne ; puis récepteurs et alimentation)
    const sec = etSection(m);
    if (sec && sec !== "-") texte(cx, yy + 2.6 * kT, sec + " mm²", (2.8 * kT).toFixed(2), 'font-weight="700"');
    yy += 4.2 * kT;
    const lignes = lignesDe(m);
    const ls = lignes ? lignes.lignes : [],
      fs = Math.max(2.2 * kT, (lignes && lignes.fs) || 3 * kT),
      pas = fs * 1.18;
    ls.forEach((l, i) => texte(cx, yy + fs + i * pas, l, fs.toFixed(2)));
    yy += Math.max(1, ls.length, nbLignesMax) * 3.54 * kT + 3;
    const bas = [
      m.recepteurs ? [m.recepteurs + " récepteur" + (m.recepteurs > 1 ? "s" : ""), ' font-style="italic"', 2.6 * kB] : null,
      m.alimente ? ["→ " + m.alimente, 'font-weight="700"', 2.8 * kB] : null,
    ].filter(Boolean);
    const pb = 3.3 * kB;
    bas.forEach(([t, plus, fs], i) => texte(cx, yy + i * pb, t, fs.toFixed(2), plus));
    maxY = Math.max(maxY, yy + bas.length * pb + 2);
    return yy + bas.length * pb + 2;
  };
  let maxY = 0;
  // place un nœud : son symbole à (cx, y), ses enfants sur un jeu de barres en dessous
  // (en folios : un appareil dont les départs passent sur le folio suivant reste au milieu de sa partie sur le premier)
  // folios : chaque feuille se lit seule ; on coupe de préférence entre deux différentiels (un groupe entier par
  // folio tant qu'il tient), sinon entre deux départs
  const nF = opts && opts.colonnes ? Math.max(1, Math.round(opts.colonnes)) : 0;
  const coupes = [];
  // (arrivée à l'horizontale : les appareils de tête en série couchés sur la ligne d'arrivée, à gauche ; tout le reste
  //  décalé d'autant vers la droite — et le schéma en est d'autant moins haut)
  let decalH = 0;
  if (nF) {
    let g = arbre;
    while (g.enfants.length === 1 && g.enfants[0].enfants.length) g = g.enfants[0];
    let col = 0,
      dans = 0;
    for (const e of g.enfants) {
      let reste = Math.round(largeur(e) / CW);
      if (dans && dans + reste > nF) {
        coupes.push(col);
        dans = 0;
      }
      while (dans + reste > nF) {
        const pris = nF - dans;
        col += pris;
        reste -= pris;
        coupes.push(col);
        dans = 0;
      }
      col += reste;
      dans += reste;
    }
  }
  const xCoupes = () => coupes.map(c => marge + decalH + c * CW);
  const centre = (x0, L) => {
    const fin = xCoupes().find(x => x > x0 + 0.01);
    return (x0 + Math.min(x0 + L, fin === undefined ? Infinity : fin)) / 2;
  };
  const placer = (n, x0, y) => {
    const L = largeur(n),
      cx = n.virtuel ? x0 + L / 2 : centre(x0, L);
    if (n.ligne) {
      // (les autres pièces du départ : la ligne descend jusqu'à leur étiquette)
      // (circuit mixte : la ligne raccourcie, ses pictogrammes montés d'autant)
      const r = gagne(n.m);
      trait(cx, y, cx, y + HS - r);
      legende(n.m, cx, y + HS + 2 - r, r);
      return cx;
    }
    if (n.virtuel) {
      // (le contact du télérupteur, sur la ligne du départ : pas d'appareil de protection à lui)
      const cmd = parRep.get(n.m.commande);
      morceaux.push(
        `<g transform="translate(${cx - 20 * S} ${y}) scale(${S})">${(SCHEMA_SYMBOLES[etSymboleContact(cmd, n.nf)] || [])[1]}</g>`
      );
      texte(cx + 4.5, y + HS * (n.nf ? 0.86 : 0.3), cmd.rep + (n.nf ? " NF" : ""), 2.9, 'text-anchor="start" font-weight="700"');
      n.yContact = y + HS * 0.5;
      // (sous le contact d'une minuterie, d'un contacteur… : un seul pictogramme, pas ceux du circuit mixte)
      legende({ ...(n.leg || n.m), pictos: undefined }, cx, y + HS + 2);
      maxY = Math.max(maxY, y + HS + 32);
      return cx;
    }
    const estBobine = ["contacteur", "telerupteur", "minuterie", ...ET_BOBINES_DECL].includes(etAppareil(n.m));
    const cmdBob = estBobine && n.m.commande && parRep.get(n.m.commande);
    if (cmdBob) {
      const apc = etAppareil(cmdBob);
      morceaux.push(
        `<g transform="translate(${cx - 20 * S} ${y}) scale(${S})">${(SCHEMA_SYMBOLES[etSymboleContact(cmdBob)] || [])[1]}</g>`
      );
      const nfb =
        !ET_ORGANES.includes(apc) && Array.isArray(cmdBob.contacts) && cmdBob.contacts.some(c => c.dep === n.m.rep && c.t === "NF");
      if (nfb)
        morceaux[morceaux.length - 1] = `<g transform="translate(${cx - 20 * S} ${y}) scale(${S})">${SCHEMA_SYMBOLES.contact_nf[1]}</g>`;
      texte(
        cx + 4.5,
        y + HS * (nfb || apc === "arret_urgence" || (apc === "contact" && cmdBob.nf) ? 0.86 : 0.3),
        cmdBob.rep + (nfb ? " NF" : ""),
        2.6,
        'text-anchor="start" font-weight="700"'
      );
      // (contact générique, poussoir… : son nom sous le repère — « Thermostat »)
      if (ET_ORGANES.includes(apc) && cmdBob.texte)
        texteCourt(cx + 4.5, y + HS * (cmdBob.nf || apc === "arret_urgence" ? 0.86 : 0.3) + 2.8, String(cmdBob.texte).split("\n")[0], 2.2);
      y += HS;
      n.decale = true; // (bobine sous son contact de commande : plus en face de ses propres contacts)
    }
    symbole(etSymboleSchema(n.m), cx, y, n.m);
    let yb = y + HS;
    // (sous l'appareil : la ligne repart, avec ses conducteurs)
    const monte = n.enfants.length || n.aContact ? 0 : gagne(n.m);
    const apres = 10 - monte;
    trait(cx, yb, cx, yb + apres);
    conducteurs(n.m, cx, yb + apres / 2);
    yb += apres;
    // (circuit compté par un compteur : un tore sur la ligne, le repère du compteur à côté)
    const cpts = !n.virtuel && n.m.rep && comptesDe.get(n.m.rep);
    if (cpts) {
      trait(cx, yb, cx, yb + 8);
      morceaux.push(`<ellipse cx="${cx}" cy="${yb + 4}" rx="3.4" ry="1.5" fill="none" stroke-width=".34"/>`);
      texte(cx + 4.5, yb + 5, cpts.join(", "), 2.5, 'text-anchor="start" font-weight="700"');
      yb += 8;
    }
    // (en série sur la ligne : le contact de l'appareil qui le commande, puis les ajouts dessinés à la main — sur un
    //  départ, ou sur la ligne d'un appareil qui en alimente plusieurs, avant leur jeu de barres)
    const enSerie = (yb, surTete) => {
      // (départ commandé : le contact du contacteur, du télérupteur… en série, avec son repère ; sur la ligne d'un
      //  appareil qui alimente d'autres départs, seulement si ce contact n'est pas déjà dessiné sur ses départs)
      const cmd =
        !estBobine &&
        n.m.commande &&
        !(surTete && (n.enfants.some(e => e.virtuel) || n.enfants.some(e => e.m && e.m.rep === n.m.commande))) &&
        parRep.get(n.m.commande);
      if (cmd && !n.virtuel) {
        const ap = etAppareil(cmd);
        trait(cx, yb, cx, yb + 8);
        const nf =
          (Array.isArray(cmd.contacts) && cmd.contacts.some(c => c.dep === n.m.rep && c.t === "NF")) || (ap === "contact" && !!cmd.nf);
        morceaux.push(
          `<g transform="translate(${cx - 20 * S} ${yb + 8}) scale(${S})">${(SCHEMA_SYMBOLES[etSymboleContact(cmd)] || [])[1]}</g>`
        );
        if (nf && !ET_ORGANES.includes(ap))
          morceaux[morceaux.length - 1] =
            `<g transform="translate(${cx - 20 * S} ${yb + 8}) scale(${S})">${SCHEMA_SYMBOLES.contact_nf[1]}</g>`;
        // (repère toujours à droite du symbole ; contact NF : sous la lame, qui penche à droite)
        texte(
          cx + (nf ? 4.5 : 6),
          yb + 8 + HS * (nf ? 0.86 : 0.45),
          cmd.rep + (nf && !ET_ORGANES.includes(ap) ? " NF" : ""),
          2.6,
          'text-anchor="start" font-weight="700"'
        );
        if (ET_ORGANES.includes(ap) && cmd.texte)
          texteCourt(cx + (nf ? 4.5 : 6), yb + 8 + HS * (nf ? 0.86 : 0.45) + 2.8, String(cmd.texte).split("\n")[0], 2.2);
        yb += 8 + HS;
      }
      // ajouts dessinés à la main, en série sur la ligne, dans l'ordre (repère et texte à droite)
      for (const a of Array.isArray(n.m.ajouts) && !n.virtuel ? n.m.ajouts : []) {
        trait(cx, yb, cx, yb + 4);
        const y0 = yb + 4;
        if (a.s === "rectangle") {
          const t = String(a.t || "?").slice(0, 8);
          morceaux.push(
            `<path d="M${cx} ${y0}V${y0 + HS * 0.25}M${cx} ${y0 + HS * 0.75}V${y0 + HS}"/><rect x="${cx - 7}" y="${y0 + HS * 0.25}" width="14" height="${HS * 0.5}" rx=".4"/>`
          );
          texte(cx, y0 + HS * 0.5 + 1, t, Math.min(2.8, 12 / (0.56 * Math.max(3, t.length))).toFixed(2));
        } else morceaux.push(`<g transform="translate(${cx - 20 * S} ${y0}) scale(${S})">${(SCHEMA_SYMBOLES[a.s] || [])[1] || ""}</g>`);
        const large = ["voyant", "bobine", "rectangle"].includes(a.s),
          bas = a.s === "contact_nf_simple";
        const xt = cx + (large ? 8 : bas ? 4.5 : 6),
          yt = y0 + HS * (large ? 0.38 : bas ? 0.86 : 0.45);
        if (a.rep) texte(xt, yt, a.rep, 2.6, 'text-anchor="start" font-weight="700"');
        if (a.t && a.s !== "rectangle") texteCourt(xt, yt + (a.rep ? 2.8 : 0), a.t, 2.2);
        yb = y0 + HS;
      }
      return yb;
    };
    if (!n.enfants.length) {
      yb = enSerie(yb);
      if (!n.aContact) legende(n.m, cx, yb + 2, monte);
      maxY = Math.max(maxY, yb + 32);
      return cx;
    }
    if (n.m.genre === "diff") {
      // (différentiel : son nom à côté)
      const t = [n.m.texte, etValeur(n.m, "calibre"), n.m.note].filter(Boolean).join("\n");
      const lg = etLignes(t, Math.max(16, L / 2 - 10), HS * 0.6, 7.6, false);
      const fd = Math.max(2.2, (lg && lg.fs) || 2.7);
      (lg ? lg.lignes : []).forEach((l, i) => texte(cx + 8, y + HS * 0.48 + i * fd * 1.2, l, fd.toFixed(2), 'text-anchor="start"'));
    }
    yb = enSerie(yb, true);
    const barreY = yb + 3;
    trait(cx, yb, cx, barreY);
    const v = n.enfants.length === 2 && n.enfants.find(e => e.virtuel),
      bob = v && n.enfants.find(e => e !== v && ["telerupteur", "minuterie"].includes(etAppareil(e.m)));
    if (v && bob) {
      // (comme sur les schémas d'usage : à gauche, la ligne des autres pièces alimentées par le disjoncteur ; à droite,
      //  celle que le télérupteur commande, avec son contact ; la bobine entre les deux, en face du contact)
      const xg = x0 + CW * 0.5,
        xd = x0 + CW * 1.5,
        yContact = barreY + 4 + 31 * S, // (milieu de la lame du contact)
        hb = 5.5,
        lb = 9;
      // (« N'alimente que KA1 » : pas de ligne propre du disjoncteur, il alimente la bobine et le contact)
      const seulK = n.m.alimente_seul === true;
      trait(seulK ? cx : xg, barreY, xd, barreY, 'stroke-width="1.2"');
      const minut = etAppareil(bob.m) === "minuterie";
      morceaux.push(`<rect x="${cx - lb / 2}" y="${yContact - hb / 2}" width="${lb}" height="${hb}" rx=".3"/>`);
      if (minut) texte(cx, yContact + 1.4, "t", 3.6, 'font-style="italic"');
      else morceaux.push(`<path d="M${cx - 2.6} ${yContact + 1.4}h2.6V${yContact - 1.4}h2.6"/>`);
      // (repère collé au-dessus de la bobine, note collée dessous : sans ambiguïté entre les deux lignes)
      if (seulK) texte(cx - lb / 2 - 1, yContact + 0.9, bob.m.rep || "", 2.6, 'text-anchor="end" font-weight="700"');
      else texte(cx, yContact - hb / 2 - 1.2, bob.m.rep || "", 2.6, 'font-weight="700"');
      if (bob.m.note) texte(cx, yContact + hb / 2 + 2.6, String(bob.m.note).split("\n")[0], 2.2, 'font-style="italic"');
      if (bob.m.rep)
        morceaux.push(
          `<rect class="sch-cible" fill="transparent" stroke="none" data-rep="${echapperHtml(bob.m.rep)}" x="${cx - 6}" y="${yContact - 6}" width="12" height="12"/>`
        );
      if (seulK) trait(cx, barreY, cx, yContact - hb / 2);
      else {
        // gauche : le départ lui-même (ses autres pièces)
        const r = gagne(v.m);
        trait(xg, barreY, xg, barreY + 4 + HS - r);
        legende(v.m, xg, barreY + 4 + HS + 2 - r, r);
      }
      // droite : le contact, puis ce que le télérupteur commande (son texte, sa description)
      trait(xd, barreY, xd, barreY + 4);
      morceaux.push(`<g transform="translate(${xd - 20 * S} ${barreY + 4}) scale(${S})">${SCHEMA_SYMBOLES.contact_telerupteur[1]}</g>`);
      trait(cx + lb / 2, yContact, xd - 5.5, yContact, 'stroke-dasharray="1.6 1.2"');
      legende(
        {
          ...bob.m,
          picto: !bob.m.picto || bob.m.picto === "telerupteur" ? v.m.picto : bob.m.picto,
          pictos: undefined, // (côté minuterie, télérupteur : un seul pictogramme)
          calibre: "",
          section: "-",
        },
        xd,
        barreY + 4 + HS + 2
      );
      maxY = Math.max(maxY, barreY + HS + 40);
      return cx;
    }
    let x = x0;
    const centres = n.enfants.map(e => {
      const c = placer(e, x, barreY + 6);
      e.cx = c;
      x += largeur(e);
      return c;
    });
    // (bobine et contact d'un même télérupteur sous ce départ : liés en pointillé)
    for (const e of n.enfants)
      if (e.virtuel) {
        const b = n.enfants.find(o => o.m && o.m.rep === e.m.commande);
        if (b && !b.decale) trait(b.cx + 13 * S, e.yContact, e.cx - 20 * S * 0.45, e.yContact, 'stroke-dasharray="2 1.6"');
      }
    barreDe = (n.m && n.m.rep) || "";
    if (Math.max(cx, ...centres) - Math.min(cx, ...centres) > 0.5)
      trait(Math.min(cx, ...centres), barreY, Math.max(cx, ...centres), barreY, 'stroke-width="1.2"');
    centres.forEach(c => trait(c, barreY, c, barreY + 6));
    return cx;
  };
  const marge = 12,
    yHaut = 18;
  // (tête en série : appareils à un seul départ, jusqu'au premier qui en a plusieurs — lui reste debout)
  const serie = [];
  if (opts && opts.horizontal !== undefined ? opts.horizontal : d.schema_horizontal) {
    let n = arbre.enfants.length === 1 ? arbre.enfants[0] : null;
    while (n && n.m && n.enfants.length === 1 && !n.enfants[0].virtuel && etAppareil(n.m) !== "agcp" && !n.m.commande) {
      serie.push(n);
      n = n.enfants[0];
    }
    if (n && n.enfants.length > 1 && serie.length) decalH = 16 + serie.length * (HS + 14);
    else serie.length = 0;
  }
  const totalP = Math.max(CW, largeur(arbre)) + decalH,
    ext = arbre.ext || [],
    total = totalP + ext.length * CW; // (+ une colonne à droite par bobine alimentée hors de ce tableau)
  // arrivée (réseau / compteur) puis la tête, ou directement les enfants de la racine
  const xArr = centre(marge, totalP);
  if (!serie.length) texte(xArr, 8, "Arrivée", 3, 'font-weight="700"');
  // (disjoncteur de branchement en tête : pas de symbole, ses caractéristiques écrites sur la ligne d'arrivée)
  const agcp = arbre.enfants.length === 1 && etAppareil(arbre.enfants[0].m) === "agcp" ? arbre.enfants[0] : null;
  if (agcp) {
    const m = agcp.m,
      xa = xArr,
      t = [m.rep, "Disjoncteur de branchement", [m.calibre, m.sens, m.type ? "type " + m.type : ""].filter(Boolean).join(" ")].filter(
        Boolean
      );
    trait(xa, 10, xa, yHaut + 4);
    t.forEach((l, i) => texte(xa + 7, 12.5 + i * 3.2, l, 2.8, 'text-anchor="start"' + (i ? "" : ' font-weight="700"')));
    conducteurs(m, xa, yHaut);
    agcp.m = null;
    let x = marge;
    const centres = agcp.enfants.map(e => {
      const c = placer(e, x, yHaut + 12);
      x += largeur(e);
      return c;
    });
    barreDe = m.rep || "Arrivée";
    if (centres.length > 1) trait(Math.min(...centres), yHaut + 4, Math.max(...centres), yHaut + 4, 'stroke-width="1.2"');
    else if (centres.length) trait(xa, yHaut + 4, centres[0], yHaut + 4);
    centres.forEach(c => trait(c, yHaut + 4, c, yHaut + 12));
  } else if (serie.length) {
    // ligne d'arrivée horizontale, de la gauche : chaque appareil couché dessus (symbole tourné d'un quart de tour),
    // son repère et ses caractéristiques dessous ; elle aboutit en haut du premier appareil à plusieurs départs
    const yL = yHaut + 4,
      F = serie[serie.length - 1].enfants[0],
      x0F = marge + decalH,
      cxF = centre(x0F, largeur(F));
    texte(marge, yL - 2.5, "Arrivée", 3, 'text-anchor="start" font-weight="700"');
    let x = marge + 12;
    for (const n of serie) {
      const m = n.m,
        nm = morceaux.length,
        nt = textesSym.length;
      trait(x - 12, yL, x, yL);
      symbole(etSymboleSchema(m), x, yL, m);
      trait(x, yL + HS, x, yL + HS + 10);
      conducteurs(m, x, yL + HS + 5);
      textesSym.length = nt; // (textes écrits ici, à l'horizontale)
      const pris = morceaux.splice(nm);
      // (couché par un quart de tour, sans retournement : le haut du symbole — l'arrivée — à gauche ; la pièce mobile
      //  garde son sens de manœuvre, la lame passe sous la ligne ; le texte au-dessus)
      morceaux.push(`<g transform="rotate(-90 ${x} ${yL})">${pris.join("")}</g>`);
      const lignes = [
        [m.rep || "", 2.9, ' font-weight="700"'],
        [m.texte && m.genre !== "disj" ? String(m.texte).split("\n")[0] : "", 2.5, ""],
        [
          m.genre === "diff"
            ? [m.calibre, m.sens, m.type ? "type " + m.type : ""].filter(Boolean).join(" · ")
            : (m.courbe && m.genre === "disj" ? m.courbe : "") + String(m.calibre || "").replace(/\s+/g, ""),
          2.5,
          "",
        ],
        [m.poles || "", 2.4, ""],
      ].filter(l => l[0]);
      lignes.forEach(([t, fs, plus], i) => texte(x + HS / 2, yL - 3 - (lignes.length - 1 - i) * 3.1, t, fs, plus));
      x += HS + 10 + 4;
    }
    trait(x - 14, yL, cxF, yL);
    placer(F, x0F, yL);
  } else if (arbre.enfants.length === 1) {
    trait(xArr, 10, xArr, yHaut);
    placer(arbre.enfants[0], marge, yHaut);
  } else if (arbre.enfants.length) {
    trait(xArr, 10, xArr, yHaut - 4);
    let x = marge;
    const centres = arbre.enfants.map(e => {
      const c = placer(e, x, yHaut + 2);
      x += largeur(e);
      return c;
    });
    barreDe = "Arrivée";
    trait(Math.min(...centres), yHaut - 4, Math.max(...centres), yHaut - 4, 'stroke-width="1.2"');
    centres.forEach(c => trait(c, yHaut - 4, c, yHaut + 2));
  } else if (!ext.length) texte(marge + total / 2, 30, "Aucune étiquette : ajoutez un général, des différentiels et des départs.", 3.5);
  // bobines alimentées hors de ce tableau (autre tableau, autre bâtiment) : à droite, un trait libre, qui ne part
  // d'aucun appareil d'ici, avec une flèche et la provenance
  ext.forEach((n, k) => {
    // (à la hauteur du départ qu'elle commande : pas un grand vide sur la feuille)
    const deps = [
      ...(Array.isArray(n.m.contacts) ? n.m.contacts.map(c => c.dep) : []),
      ...d.rangees
        .flatMap(r => r.modules)
        .filter(o => o.commande === n.m.rep)
        .map(o => o.rep),
    ].filter(r => r && posSym.has(r));
    const x0 = marge + totalP + k * CW,
      cx = x0 + CW / 2,
      y = deps.length ? Math.max(yHaut + 30, Math.min(...deps.map(r => posSym.get(r).y))) : yHaut + 30;
    trait(cx, y - 15, cx, y);
    morceaux.push(`<path d="M${cx - 2} ${y - 17.5}h4l-2 3.2z" fill="#fff" stroke-width=".4"/>`);
    etCouper(n.m.alim_ext, 14)
      .slice(0, 4)
      .forEach((l, i, t) => texte(cx + 2.5, y - 19.5 - (t.length - 1 - i) * 3, l, 2.6, 'text-anchor="start" font-weight="700"'));
    placer(n, x0, y);
  });
  // feuille sans cadre : un petit cartouche en une ligne, en haut (« Schéma unifilaire — Folio 1 / 2 » à gauche ;
  // tableau, client, entreprise, date à droite), qui ne prend presque pas de place
  // liaison mécanique : à côté de la bobine MN / MX, un court pointillé vers le repère de l'appareil qu'elle
  // déclenche (« - - - Q2 »), sans trait à travers le schéma
  for (const m of d.rangees.flatMap(r => r.modules))
    if (ET_BOBINES_DECL.includes(etAppareil(m)) && m.associe && posSym.has(m.rep)) {
      // (à gauche de la bobine : à droite passe le pointillé vers ses propres contacts, s'ils sont juste à côté)
      const b = posSym.get(m.rep),
        yb = b.y + 30 * S,
        xb = b.cx - 13 * S;
      morceaux.push(`<path d="M${xb.toFixed(2)} ${yb.toFixed(2)}h-5.5" fill="none" stroke-dasharray="1.4 1"/>`);
      texte(xb - 6.2, yb + 1, m.associe, 2.6, 'text-anchor="end" font-weight="700"');
    }
  // et sur l'appareil déclenché : le même pointillé, à gauche de sa lame, vers le repère de la bobine (« MN1 - - - »)
  const declPar = new Map();
  for (const m of d.rangees.flatMap(r => r.modules))
    if (ET_BOBINES_DECL.includes(etAppareil(m)) && m.associe && m.rep && posSym.has(m.associe))
      declPar.set(m.associe, [...(declPar.get(m.associe) || []), m.rep]);
  for (const [rep, bobs] of declPar) {
    const a = posSym.get(rep),
      // (bas de la lame : sous les repères et calibres de la colonne voisine ; différentiel : au-dessus de son tore)
      hy = /differentiel/.test(a.cle) ? 26 : 36,
      ya = a.y + hy * S,
      xa = a.cx - ((42 - hy) / 22) * 9.5 * S; // (la lame, penchée à gauche, à cette hauteur)
    morceaux.push(`<path d="M${xa.toFixed(2)} ${ya.toFixed(2)}h-5.5" fill="none" stroke-dasharray="1.4 1"/>`);
    texte(xa - 6.2, ya + 1, bobs.join(", "), 2.6, 'text-anchor="end" font-weight="700"');
  }
  // (étiquettes des départs alignées à la même hauteur ; en folios : par folio, chacun cadré sur ce qu'il montre)
  const folioDe = x => xCoupes().filter(c => c <= x + 0.01).length;
  const basF = [];
  for (let k = 0; k <= coupes.length; k++) {
    const dans = aEcrire.filter(a => folioDe(a.cx) === k);
    // (légendes alignées ; un circuit mixte, au trait raccourci, a ses pictogrammes montés d'autant)
    const yLeg = Math.max(0, ...dans.map(a => a.y + a.monte));
    for (const a of dans) {
      const y0 = yLeg - a.monte;
      if (a.y < y0) trait(a.cx, a.y - 2, a.cx, y0 - 2);
      basF[k] = Math.max(basF[k] || 0, dessinerLegende(a.m, a.cx, y0, a.monte));
    }
  }
  const W = total + 2 * marge,
    Y0 = -9,
    H = Math.max(maxY, 60) + 4;
  const e = (typeof PARAMS !== "undefined" && PARAMS && PARAMS.entreprise) || {};
  const ent = e.nom_commercial || e.raison_sociale;
  const droiteTxt = [nom, p && p.client_nom, ent ? "schéma : " + ent : "", new Date().toLocaleDateString("fr-FR")]
    .filter(Boolean)
    .join(" · ");
  const T = (x, y, txt, taille, plus) =>
    `<text x="${x}" y="${y}" font-size="${taille}" stroke="none"${/fill=/.test(plus || "") ? "" : ' fill="#000"'}${plus || ""}>${echapperHtml(txt)}</text>`;
  const cadre = (x0, x1, folio) => {
    const g = "Schéma unifilaire" + (folio ? " — Folio " + folio : ""),
      place = x1 - x0 - 8 - g.length * 1.75;
    // (groupe « et-cartouche » : à l'impression, il s'allonge jusqu'au bord de la feuille)
    return (
      `<g class="et-cartouche">` +
      T(x0 + 2, Y0 + 5, g, 3.1, ' font-weight="700" fill="#0f766e"') +
      T(x1 - 2, Y0 + 5, droiteTxt, Math.min(2.6, Math.max(1.4, place / (0.55 * droiteTxt.length))).toFixed(2), ' text-anchor="end"') +
      `<path d="M${x0 + 2} ${Y0 + 6.8}H${x1 - 2}" stroke-width=".3"/></g>`
    );
  };
  const fabriquer = (x0, x1, ca, cb, contenu, dessus, haut, Hf, renvois, textes) => {
    // (haut : le contenu remonte d'autant, sous le cartouche ; Hf : la hauteur de ce folio)
    haut = haut || 0;
    Hf = Hf || H;
    const svg = svgEl("svg", {
      viewBox: `${x0} ${Y0} ${x1 - x0} ${Hf - Y0}`,
      class: "et-schema-svg",
      xmlns: "http://www.w3.org/2000/svg",
      preserveAspectRatio: "xMinYMin meet",
    });
    svg.dataset.l = x1 - x0;
    svg.dataset.h = Hf - Y0;
    const id = "folio" + Math.round(ca);
    svg.innerHTML =
      `<clipPath id="${id}"><rect x="${ca}" y="${Y0 + 7 + haut}" width="${cb - ca}" height="${H + haut - Y0}"/></clipPath>` +
      `<rect x="${x0}" y="${Y0}" width="${x1 - x0}" height="${Hf - Y0}" fill="#fff"/>` +
      `<g fill="none" stroke="#000" stroke-width=".55" stroke-linecap="round" stroke-linejoin="round" font-family="Arial, Helvetica, sans-serif">` +
      `<g transform="translate(0 ${-haut})"><g clip-path="url(#${id})">${contenu}</g>${textes || ""}${renvois || ""}</g>${dessus}</g>`;
    return svg;
  };
  if (!coupes.length) {
    const Wl = Math.max(W, 120);
    const svg = fabriquer(0, Wl, 0, Wl, morceaux.join(""), cadre(0, Wl, ""), 0, H, "", textesSym.map(t => t.s).join(""));
    return opts ? [svg] : svg;
  }
  // une feuille par folio, rien à assembler : un jeu de barres coupé va jusqu'au bord du cadre, avec le renvoi
  // (triangle et numéro du folio où il continue), comme sur un schéma d'usage
  const bornes = [0, ...xCoupes(), W],
    nf = bornes.length - 1,
    folios = [];
  const renvoi = (x, y, sens, num) =>
    `<path d="M${x} ${y}l${-sens * 4} -2.4v4.8z" fill="#fff" stroke-width=".4"/>` +
    T(x - sens * 5, y - 1.2, "F" + num, 2.6, (sens > 0 ? ' text-anchor="end"' : "") + ' font-weight="700"');
  for (let f = 0; f < nf; f++) {
    const xa = bornes[f],
      xb = bornes[f + 1],
      x0 = f ? xa - marge : 0,
      // (largeur du folio : ce qu'il montre — un folio de 3 départs n'est pas aussi large qu'un de 13, il s'imprime à la
      //  même échelle que les autres ; le dernier va jusqu'au bout, bobines alimentées d'ailleurs comprises)
      x1 = Math.max(x0 + 120, f === nf - 1 ? W : xb + marge);
    let dessus = "";
    for (const b of barres) {
      if (f && b.x1 < xa - 0.5 && b.x2 > xa + 0.5)
        dessus += `<path d="M${x0 + 2} ${b.y}H${Math.min(xa, b.x2)}" stroke-width="1.2"/>` + renvoi(x0 + 2, b.y, -1, f);
      if (f < nf - 1 && b.x1 < xb - 0.5 && b.x2 > xb + 0.5)
        dessus += `<path d="M${xb} ${b.y}H${x1 - 2}" stroke-width="1.2"/>` + renvoi(x1 - 2, b.y, 1, f + 2);
    }
    // (cadré en hauteur sur ce que montre le folio : un groupe alimenté plus bas ne laisse pas une feuille à moitié vide,
    //  et le dessin est imprimé plus grand)
    const ici = segs.filter(g => g[1] >= xa - 0.5 && g[0] <= xb + 0.5);
    const yh = ici.length ? Math.min(...ici.map(g => g[2])) : 0;
    const haut = Math.max(0, yh - 4);
    const yb = Math.max(basF[f] || 0, ...ici.map(g => g[3]));
    const Hf = Math.min(H, Math.max(60, yb + 4 - haut));
    const textes = textesSym
      .filter(t => folioDe(t.x) === f)
      .map(t => t.s)
      .join("");
    folios.push(fabriquer(x0, x1, f ? xa : 0, xb, morceaux.join(""), cadre(x0, x1, f + 1 + " / " + nf), haut, Hf, dessus, textes));
  }
  return folios;
}
/* -- nomenclature : un appareil par ligne, tiré des étiquettes -- */
const ET_COLONNES_NOMENCLATURE = [
  "Rangée",
  "Repère",
  "Appareil",
  "Type de circuit",
  "Calibre",
  "Pôles",
  "Différentiel",
  "Section",
  "Alimenté par",
  "Commandé par",
  "Contacts",
  "Récepteurs",
  "Annotation (pièces)",
  "Note personnelle",
];
// (colonnes imprimées par défaut ; au choix dans la fenêtre d'impression)
const ET_COLONNES_NOM_DEFAUT = [
  "Repère",
  "Appareil",
  "Type de circuit",
  "Calibre",
  "Pôles",
  "Différentiel",
  "Section",
  "Récepteurs",
  "Annotation (pièces)",
];
function etNomenclatureLignes(d) {
  // (alimenté par : celui du schéma, même deviné)
  const parent = new Map();
  const tour = (n, p) => {
    if (n.m) parent.set(n.m, p && p.m ? p.m.rep || "" : "");
    n.enfants.forEach(e => tour(e, n.m ? n : null));
  };
  const arbreN = etHierarchie(d);
  tour(arbreN, null);
  for (const n of arbreN.ext) parent.set(n.m, n.m.alim_ext); // (alimenté hors de ce tableau : la provenance tapée)
  const out = [];
  d.rangees.forEach((r, ri) =>
    r.modules.forEach((m, i) => {
      if (m.genre === "vide" || etAppareil(m) === "etiquette") return;
      const ap = etAppareil(m);
      out.push({
        r: ri,
        i,
        cells: [
          String(ri + 1),
          m.rep || "",
          etLibelleAppareil(m),
          (m.texte || "").replace(/\n/g, " "),
          (m.courbe && m.calibre ? m.courbe : "") + (m.calibre || ""),
          m.poles || "",
          m.genre === "diff" || ap === "disj_differentiel" || ap === "agcp"
            ? [m.sens, m.type ? "type " + m.type : ""].filter(Boolean).join(" ")
            : "",
          etSection(m) ? etSection(m) + " mm²" : "",
          parent.get(m) || "",
          m.commande || "",
          ET_A_CONTACTS.includes(ap) ? etContacts(m) : "",
          m.recepteurs ? String(m.recepteurs) : "",
          (m.desc || "").replace(/\n/g, " "),
          String(m.perso || ""),
        ],
      });
    })
  );
  return out;
}
/** impression du tableau : page de garde, étiquettes, schéma (en folios), nomenclature, au choix, en un seul document
 *  (chaque partie sur sa feuille : A4 portrait, A4 paysage, A3 paysage) */
const ET_IMPR_DEFAUT = {
  garde: true,
  etiquettes: true,
  calibres: false,
  decoupe: true,
  schema: true,
  synoptique: true,
  nomenclature: true,
  format: "A4",
  colonnes: "auto",
};
/** colonnes de la nomenclature imprimée, par défaut (aussi dans la fenêtre d'impression) */
function fenetreColonnesNomenclature() {
  const o = etOptionsImpression();
  const cols = Array.isArray(o.colsNom) && o.colsNom.length ? o.colsNom.slice() : ET_COLONNES_NOM_DEFAUT.slice();
  const cases = ET_COLONNES_NOMENCLATURE.map(c => {
    const i = h("input", { type: "checkbox", checked: cols.includes(c) });
    i.dataset.col = c;
    return h("label", { class: "et-impr-sous" }, i, " " + c);
  });
  ouvrirModale(
    "Colonnes de la nomenclature imprimée",
    h(
      "div",
      { class: "pile" },
      h("p", { class: "aide", style: "margin:0" }, "Les colonnes cochées sortent à l'impression de la nomenclature (gardé sur ce PC)."),
      h("div", { style: "display:grid;grid-template-columns:1fr 1fr 1fr;gap:6px 14px" }, cases)
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: () => {
            const choix = cases
              .map(l => l.querySelector("input"))
              .filter(i => i.checked)
              .map(i => i.dataset.col);
            if (!choix.length) return toast("Cochez au moins une colonne.", true);
            try {
              localStorage.setItem("dfa_et_impr", JSON.stringify({ ...etOptionsImpression(), colsNom: choix }));
            } catch {
              /* (stockage indisponible) */
            }
            fermerModale();
            toast("Colonnes enregistrées.");
          },
        },
        "Enregistrer"
      ),
    ]
  );
}
function etOptionsImpression() {
  try {
    const o = { ...ET_IMPR_DEFAUT, ...JSON.parse(localStorage.getItem("dfa_et_impr") || "{}") };
    // (anciens noms de colonnes)
    if (Array.isArray(o.colsNom))
      o.colsNom = o.colsNom.map(c => ({ Désignation: "Type de circuit", Description: "Annotation (pièces)" })[c] || c);
    return o;
  } catch {
    return { ...ET_IMPR_DEFAUT };
  }
}
/** pagination du dossier imprimé (script de la fenêtre d'impression) : chaque partie est découpée en feuilles —
 *  étiquettes par bande, nomenclature par lignes, l'en-tête du tableau répété —, puis chaque feuille porte en bas à
 *  droite « nom — page n / total » (sauf la page de garde, comptée) */
function etPaginationScript(dimSch, nom) {
  return `(function () {
  var MM = 96 / 25.4, DIM = { port: [210, 297], pay: [297, 210], sch: ${JSON.stringify(dimSch)}, schp: ${JSON.stringify([dimSch[1], dimSch[0]])} };
  var NOM = ${JSON.stringify(String(nom || "")).replace(/</g, "\\u003c")};
  function genre(s) { return s.classList.contains("schp") ? "schp" : s.classList.contains("sch") ? "sch" : s.classList.contains("pay") ? "pay" : "port"; }
  function trop(s) { return s.scrollHeight > (DIM[genre(s)][1] - 9) * MM; }
  function suite(s) { var n = s.cloneNode(false); s.after(n); return n; }
  var sections = Array.prototype.slice.call(document.querySelectorAll("section"));
  sections.forEach(function (s) {
    s.style.height = "auto";
    // étiquettes : une bande ne se coupe pas, celles en trop passent sur la feuille d'après
    var page = s;
    function bandesDe(x) { return x.querySelectorAll(":scope > .bande"); }
    while (trop(page) && bandesDe(page).length > 1) {
      var n = suite(page);
      while (trop(page) && bandesDe(page).length > 1) { var bs = bandesDe(page); n.insertBefore(bs[bs.length - 1], n.firstChild); }
      page = n;
    }
    // nomenclature : les lignes en trop sur une feuille suivante, avec l'en-tête du tableau
    var t = s.querySelector("table:not(.g-infos)");
    if (t && t.tBodies[0]) {
      var p = s;
      while (trop(p) && p.querySelector("tbody").rows.length > 1) {
        var corps = p.querySelector("tbody"), n2 = suite(p);
        var h2 = p.querySelector("h2");
        if (h2) { var h = h2.cloneNode(true); h.textContent += " (suite)"; n2.appendChild(h); }
        var t2 = p.querySelector("table").cloneNode(false);
        t2.appendChild(p.querySelector("thead").cloneNode(true));
        var c2 = document.createElement("tbody"); t2.appendChild(c2); n2.appendChild(t2);
        while (trop(p) && corps.rows.length > 1) c2.insertBefore(corps.rows[corps.rows.length - 1], c2.firstChild);
        p = n2;
      }
    }
  });
  var toutes = Array.prototype.slice.call(document.querySelectorAll("section"));
  toutes.forEach(function (s, k) {
    var g = genre(s);
    s.style.height = (DIM[g][1] - 0.6) + "mm";
    s.style.position = "relative";
    s.style.overflow = "hidden";
    if (s.classList.contains("garde")) return;
    var pied = document.createElement("div");
    pied.className = "pied-page";
    pied.textContent = (NOM ? NOM + " — " : "") + "page " + (k + 1) + " / " + toutes.length;
    s.appendChild(pied);
  });
})();`;
}
/** installation à plusieurs tableaux : activée, ou ce tableau est rattaché à d'autres */
const etMultiTableaux = d => !!(d.multi_tableaux || (d.armoire && (d.armoire.parent || d.armoire.groupe || d.armoire.source)));
async function imprimerTableau(nom, d, p, o) {
  const w = window.open("", "_blank");
  if (!w) return toast("La fenêtre d'impression a été bloquée par le navigateur.", true);
  let cl = null;
  if (o.garde && p && p.client_id)
    try {
      cl = await api("GET", "/api/clients/" + p.client_id);
    } catch {
      cl = null;
    }
  const A3 = o.format === "A3";
  const parties = [],
    aides = [];
  const info = [p && p.client_nom, p && (p.adresse || "").split("\n")[0]].filter(Boolean);
  const date = new Date().toLocaleDateString("fr-FR");
  const sommaire = [];
  const et = o.etiquettes ? etPagesEtiquettes(nom, d, o) : null;
  if (o.etiquettes && !et) toast("Aucune étiquette à imprimer.", true);
  if (et) sommaire.push("Étiquettes et calibres");
  // synoptique (installation à plusieurs tableaux) : les armoires, de la tête vers les divisionnaires
  let syn = null;
  if (o.synoptique && etMultiTableaux(d) && p && p.id && typeof synoptiqueDessin === "function")
    try {
      syn = synoptiqueFolios(await armoiresDe({ ...p, genre: "etiquettes", armoire: d.armoire || null }));
      sommaire.unshift("Synoptique"); // (imprimé juste après la page de garde)
    } catch {
      syn = null;
    }
  let folios = [];
  // (une même échelle pour tous les folios — les textes ont partout la même taille — ; chaque folio sur une feuille
  //  paysage ou portrait, celle où il sort le plus grand ; plafonnée pour ne pas grossir un petit schéma à l'excès)
  const pay = A3 ? [400, 268] : [277, 181],
    por = A3 ? [277, 391] : [190, 268];
  const dimsDe = fs => fs.map(f => [Number(f.dataset.l) || 1, Number(f.dataset.h) || 1]);
  const ech = ([L, Hh], [a, b]) => Math.min(a / L, b / Hh);
  // (orientation : « mixte » — chaque folio comme il sort le plus grand —, ou toutes en paysage, ou toutes en portrait)
  const ori = o.orientation || "mixte";
  const echF = dm => (ori === "paysage" ? ech(dm, pay) : ori === "portrait" ? ech(dm, por) : Math.max(ech(dm, pay), ech(dm, por)));
  const echelle = fs => Math.min(1.25, ...dimsDe(fs).map(echF));
  if (o.schema) {
    if (o.colonnes === "auto") {
      // (auto : le moins de folios possible pour un texte bien lisible — échelle 0,9 au moins, ≈ 7 pt — ; à défaut,
      //  le découpage qui imprime le plus grand)
      const essais = [0, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16, 18, 20].map(n => {
        const fs = etSchemaSvg(d, nom, p, n ? { colonnes: n } : {});
        return { fs, k: echelle(fs), n: n || 999 };
      });
      // (à échelle égale, le découpage qui met le plus de départs par folio : les feuilles sont mieux remplies en largeur)
      const kk = e => Math.round(e.k * 100);
      const lisibles = essais.filter(e => e.k >= 0.9);
      folios = lisibles.length
        ? lisibles.sort((a, b) => a.fs.length - b.fs.length || kk(b) - kk(a) || b.n - a.n)[0].fs
        : essais.sort((a, b) => kk(b) - kk(a) || a.fs.length - b.fs.length || b.n - a.n)[0].fs;
    } else {
      const n = o.colonnes === "tout" ? 0 : Number(o.colonnes) || 0;
      folios = etSchemaSvg(d, nom, p, n ? { colonnes: n } : {});
    }
    sommaire.push("Schéma unifilaire" + (folios.length > 1 ? ` (${folios.length} folios)` : ""));
  }
  const lignes = o.nomenclature ? etNomenclatureLignes(d) : [];
  const colsNomI = ET_COLONNES_NOMENCLATURE.map((c, k) => k).filter(k =>
    (Array.isArray(o.colsNom) && o.colsNom.length ? o.colsNom : ET_COLONNES_NOM_DEFAUT).includes(ET_COLONNES_NOMENCLATURE[k])
  );
  if (o.nomenclature) sommaire.push("Nomenclature");
  if (o.garde) {
    const e = (PARAMS && PARAMS.entreprise) || {};
    const logo = e.logo && /^data:image\//.test(e.logo) ? `<img src="${String(e.logo).replace(/"/g, "&quot;")}" alt="" class="logo">` : "";
    // (même mise en page que la page de garde faite pour Tiquettes pour DF artisan : entreprise et client en haut,
    // le titre souligné, les informations du chantier, le contenu)
    const adr = (x, cp, ville) => [x, [cp, ville].filter(Boolean).join(" ")].filter(Boolean).map(echapperHtml).join("<br>");
    // client : nom, adresse, téléphones, e-mail (fiche du client) ; sinon ce que porte le tableau
    const nomCl = cl ? [cl.societe, [cl.prenom, cl.nom].filter(Boolean).join(" ")].filter(Boolean).join(" — ") : (p && p.client_nom) || "";
    const clientBloc = nomCl
      ? `<div class="g-bloc"><div class="g-titre">Client</div><div class="g-nom">${echapperHtml(nomCl)}</div>${
          cl ? adr(cl.adresse, cl.cp, cl.ville) : ((p && p.adresse) || "").split("\n").map(echapperHtml).join("<br>")
        }${
          cl
            ? [cl.telephone, cl.portable, cl.email]
                .filter(Boolean)
                .map(x => "<br>" + echapperHtml(x))
                .join("")
            : ""
        }</div>`
      : "";
    const lignesInfo = [
      ["Tableau", nom],
      ["Adresse du chantier", ((p && p.adresse) || "").split("\n").join(", ")],
      ["Devis n°", p && p.document_numero ? p.document_numero + (p.document_objet ? " · " + p.document_objet : "") : ""],
      ["Installation", ((ET_INSTALLATIONS[d.installation || "mono"] || [])[0] || "").replace(/\s*\(.*\)$/, "")],
      ["Date", date],
      ["Contenu", sommaire.join(", ")],
    ].filter(l => l[1]);
    parties.push(`<section class="${ori === "paysage" ? "pay" : "port"} garde">
<div class="g-haut"><div class="g-bloc"><div class="g-titre">Entreprise</div>${logo.replace('class="logo"', 'class="g-logo"')}<div class="g-nom">${echapperHtml(e.nom_commercial || e.raison_sociale || "")}</div>${adr(e.adresse, e.cp, e.ville)}${e.telephone ? "<br>" + echapperHtml(e.telephone) : ""}${e.email ? "<br>" + echapperHtml(e.email) : ""}</div>
${clientBloc}</div>
<div class="g-titre-projet">${echapperHtml(nom)}</div><div class="g-sous">Tableau électrique${p && p.document_numero ? " — devis n° " + echapperHtml(p.document_numero) : ""}</div>
<table class="g-infos">${lignesInfo.map(([k, v]) => `<tr><th>${k}</th><td>${echapperHtml(v)}</td></tr>`).join("")}</table>
<div class="g-pied">Document établi le ${date}${e.nom_commercial || e.raison_sociale ? " par " + echapperHtml(e.nom_commercial || e.raison_sociale) : ""} — édité avec DF artisan.</div></section>`);
  }
  // (synoptique : une feuille, ou des folios — vue d'ensemble puis chaque bâtiment — ; portrait ou paysage selon le dessin)
  if (syn)
    syn.forEach((f, k) => {
      const port = ori !== "paysage" && f.HT > f.W * 1.1;
      const [lw, lh] = port ? [190, 255] : [277, 172];
      parties.push(`<section class="${port ? "port" : "pay"} syn"><h2>Synoptique de l'installation${syn.length > 1 ? ` — folio ${k + 1} / ${syn.length}${f.titre ? " : " + echapperHtml(f.titre) : ""}` : ""}</h2><div class="sous">${echapperHtml([...info, date].join(" · "))}</div>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${f.W} ${f.HT}" style="width:${Math.min(lw, f.W * 0.35)}mm;max-height:${lh}mm;display:block" font-family="Arial, sans-serif">${f.svg}</svg></section>`);
    });
  if (et) {
    parties.push(`<section class="${et.paysage || ori === "paysage" ? "pay" : "port"}">${et.html}</section>`);
    aides.push(et.aide);
  }
  if (folios.length) {
    const dims = dimsDe(folios);
    const meilleur = dm => (ori === "paysage" ? "pay" : ori === "portrait" ? "por" : ech(dm, pay) >= ech(dm, por) ? "pay" : "por");
    const k = echelle(folios);
    folios.forEach((f, i) => {
      let [L, Hh] = dims[i];
      const sens = meilleur(dims[i]);
      // folio moins large que la feuille (même échelle pour tous : un folio haut ne remplit pas une feuille couchée) :
      // la feuille est élargie à droite pour que l'en-tête aille d'un bord à l'autre, le dessin garde son échelle
      const Lf = (sens === "pay" ? pay : por)[0] / k;
      if (Lf > L + 1) {
        const vb = f.viewBox.baseVal,
          x1 = vb.x + Lf;
        f.setAttribute("viewBox", `${vb.x} ${vb.y} ${Lf} ${vb.height}`);
        const fond = f.querySelector(":scope > rect");
        if (fond) fond.setAttribute("width", Lf);
        const c = f.querySelector(".et-cartouche");
        if (c) {
          const t = c.querySelector('text[text-anchor="end"]');
          if (t) t.setAttribute("x", x1 - 2);
          const l = c.querySelector("path");
          if (l) l.setAttribute("d", l.getAttribute("d").replace(/H[-\d.]+$/, "H" + (x1 - 2)));
        }
        L = Lf;
      }
      f.setAttribute("style", `width:${(L * k).toFixed(1)}mm;height:${(Hh * k).toFixed(1)}mm`);
      // (en-tête du folio en texte de la page, à taille fixe comme le pied de page : dans le dessin, il rapetissait
      //  avec l'échelle du schéma)
      let entete = "";
      const cart = f.querySelector(".et-cartouche");
      if (cart) {
        const ts = cart.querySelectorAll("text");
        entete = `<div class="sch-entete"><b>${echapperHtml(ts[0] ? ts[0].textContent : "")}</b><span>${echapperHtml(
          ts[1] ? ts[1].textContent : ""
        )}</span></div>`;
        cart.remove();
      }
      parties.push(`<section class="${sens === "pay" ? "sch" : "schp"}">${entete}${f.outerHTML}</section>`);
    });
    aides.push(`Schéma en ${A3 ? "A3" : "A4"}, tous les folios à la même échelle, chacun en paysage ou en portrait selon sa forme.`);
  }
  if (o.nomenclature)
    parties.push(`<section class="pay nom"><h2>Nomenclature — ${echapperHtml(nom)}</h2><div class="sous">${echapperHtml([...info, date].join(" · "))}</div>
<table><thead><tr>${colsNomI.map(k => `<th>${ET_COLONNES_NOMENCLATURE[k]}</th>`).join("")}</tr></thead><tbody>${lignes
      .map(
        l => `<tr>${colsNomI.map(k => `<td${k === 1 ? ' style="font-weight:700"' : ""}>${echapperHtml(l.cells[k])}</td>`).join("")}</tr>`
      )
      .join("")}</tbody></table></section>`);
  if (!parties.length) {
    w.close();
    return toast("Rien à imprimer.", true);
  }
  // (sens mélangés : sur une imprimante, Edge et Chrome impriment tout dans le sens de la première feuille)
  const sensDe = x => (/class="(pay|sch)\b/.test(x) ? "pay" : "port");
  if (parties.some(x => sensDe(x) !== sensDe(parties[0])))
    aides.push(
      "<b>Attention, feuilles en portrait et en paysage :</b> avec <b>« Créer le PDF »</b> (ou « Enregistrer au format PDF » d'Edge), chaque page garde son sens, même si l'aperçu d'Edge ou de Chrome montre tout dans le sens de la première feuille (pour imprimer ce PDF : lecteur PDF, orientation automatique). <b>Sur une imprimante</b>, en revanche, tout sort dans le sens de la première feuille : choisissez « Feuilles : tout en paysage » ou imprimez les parties séparément."
    );
  // feuille par défaut = celle de la 1re partie : Edge et Chrome mettent en page avec elle quand ils ne suivent pas les
  // feuilles nommées (imprimante réelle) ; sinon un schéma en paysage était mis en page en portrait sur la feuille couchée
  const genre1 = (parties[0].match(/class="(\w+)/) || [])[1] || "port";
  const pageDefaut = {
    port: "A4 portrait",
    pay: "A4 landscape",
    sch: `${A3 ? "A3" : "A4"} landscape`,
    schp: `${A3 ? "A3" : "A4"} portrait`,
  }[genre1];
  const page = `<!doctype html><meta charset="utf-8"><title>${echapperHtml(nom)}</title>
<style>@page{size:${pageDefaut};margin:0}@page port{size:A4 portrait;margin:0}@page pay{size:A4 landscape;margin:0}@page sch{size:${A3 ? "A3" : "A4"} landscape;margin:0}@page schp{size:${A3 ? "A3" : "A4"} portrait;margin:0}
html,body{margin:0}body{font-family:Arial,sans-serif;color:#000}
section{box-sizing:border-box;padding:10mm}section+section{break-before:page}.port{page:port}.pay{page:pay}.sch{page:sch;padding:10mm 10mm 0}.schp{page:schp;padding:10mm 10mm 0}
.sch svg,.schp svg{display:block}
.bande{break-inside:avoid;margin:0 0 3mm}.titre{font-size:6.5pt;line-height:1.1;color:#555;margin:0 0 .8mm}.bande svg{display:block}
.decoupe{display:inline-block;position:relative;line-height:0;margin-left:8mm}.decoupe svg{display:block}
.decoupe::before,.decoupe::after,.coupe-mil{content:"";position:absolute;left:-8mm;right:-8mm;border-top:.2mm dashed #000}.decoupe::before{top:-.1mm}.decoupe::after{bottom:-.1mm}.decoupe.avec-cal::after{display:none}
.ciseau{position:absolute;right:-8.4mm;width:4mm;height:4mm;margin-top:-2mm;background:#fff;line-height:0}.ciseau svg{width:4mm;height:4mm;transform:scaleX(-1)}
.cal{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.garde{padding:20mm 18mm;color:#222}.g-haut{display:flex;justify-content:space-between;gap:10mm;margin-bottom:30mm}.g-bloc{font-size:10.5pt;line-height:1.45;max-width:85mm}
.g-titre{color:#2d4ea2;font-size:9pt;text-transform:uppercase;letter-spacing:.5px;margin-bottom:2mm}.g-nom{font-weight:bold;font-size:12pt}.g-logo{max-width:50mm;max-height:25mm;display:block;margin-bottom:2mm}
.g-titre-projet{font-weight:bold;font-size:24pt;margin:0 0 3mm;border-bottom:.6mm solid #2d4ea2;padding-bottom:3mm}.g-sous{font-size:12pt;color:#555;margin-bottom:12mm}
.g-infos{border-collapse:collapse;font-size:11pt;width:auto}.g-infos th{text-align:left;font-weight:normal;color:#666;padding:2mm 10mm 2mm 0;border:0;background:none}.g-infos td{font-weight:bold;padding:2mm 0;border:0}
.g-pied{margin-top:40mm;font-size:8.5pt;color:#888}.pay.garde .g-haut{margin-bottom:12mm}.pay.garde .g-pied{margin-top:15mm}
.syn h2{font-size:16px;margin:0 0 2px}.nom{font-size:10px}.nom h2{font-size:16px;margin:0 0 2px}.sous{color:#444;margin-bottom:6px}table{border-collapse:collapse;width:100%}th,td{border:1px solid #999;padding:3px 5px;text-align:left;vertical-align:top}
th{background:#f1f5f9;-webkit-print-color-adjust:exact;print-color-adjust:exact}thead{display:table-header-group}tr{break-inside:avoid}
.pied-page{position:absolute;right:10mm;bottom:3.5mm;font:8pt Arial,sans-serif;color:#555}
.sch-entete{position:absolute;left:10mm;right:10mm;top:8.5mm;display:flex;justify-content:space-between;align-items:baseline;gap:6mm;border-bottom:.3mm solid #000;padding-bottom:.6mm;font:8pt Arial,sans-serif;color:#000}.sch-entete b{font-size:10.5pt;color:#0f766e;white-space:nowrap}.sch-entete span{text-align:right}
.aide{font:12px/1.5 Arial,sans-serif;color:#444;padding:10mm 10mm 0}.aide button{font-size:14px;margin-right:8px}@media print{.aide{display:none}}
@media screen{body{background:#e5e7eb}section{background:#fff;margin:0 auto 8mm;box-shadow:0 1px 4px #0003}.port{width:210mm}.pay{width:297mm}.sch{width:${A3 ? 420 : 297}mm}.schp{width:${A3 ? 297 : 210}mm}}</style>
<div class="aide"><button onclick="print()">${SVG_IMPRIMANTE} Imprimer</button><button onclick="opener && opener.etCreerPdf(window)" title="Enregistre le dossier en PDF : chaque feuille garde son sens (portrait ou paysage)">📄 Créer le PDF</button><span class="pdf-etat"></span> ${aides.join(" ")} Dans Chrome, « Plus de paramètres » : marges « Aucune », en-têtes et pieds de page décochés.</div>
${parties.join("\n")}
<script>${etPaginationScript(A3 ? [420, 297] : [297, 210], nom)}<\/script>`;
  w.document.write(page);
  w.document.close();
  w.__pagePdf = page;
  w.__nomPdf = [nom, p && p.nom && p.nom !== nom ? p.nom : ""].filter(Boolean).join(" - ");
}
/** bouton « Créer le PDF » de la fenêtre d'impression : PDF fait par Edge / Chrome en arrière-plan (chaque feuille
 * garde son sens), puis proposition de l'ouvrir — dans la fenêtre d'impression, là où l'on est */
// eslint-disable-next-line no-unused-vars -- (appelée par la fenêtre d'impression : opener.etCreerPdf)
async function etCreerPdf(w) {
  const etat = w.document.querySelector(".pdf-etat");
  const dire = html => etat && (etat.innerHTML = html);
  dire(" Création du PDF… (la fenêtre « Enregistrer » peut être derrière le navigateur)");
  try {
    const r = await api("POST", "/api/tableau/pdf", { html: w.__pagePdf, nom: "Tableau " + (w.__nomPdf || "") });
    if (r.annule) return dire("");
    const nomF = r.chemin.split(/[\\/]/).pop();
    dire(` <b>PDF enregistré :</b> ${echapperHtml(nomF)} <button class="ouvrir-pdf">Ouvrir le PDF</button> `);
    const b = etat.querySelector(".ouvrir-pdf");
    b.onclick = async () => {
      try {
        await api("POST", "/api/pdf/ouvrir", { chemin: r.chemin });
      } catch (e) {
        dire(" " + echapperHtml(e.message || String(e)));
      }
    };
    b.focus();
  } catch (e) {
    dire(` <b style="color:#b00020">${echapperHtml(e.message || String(e))}</b>`);
  }
}
/** fenêtre d'impression : les parties voulues (dossier client complet, ou une seule) et leurs réglages */
function fenetreImpressionTableau(nom, d, p, seule) {
  const o = etOptionsImpression();
  if (seule) for (const k of ["garde", "etiquettes", "schema", "synoptique", "nomenclature"]) o[k] = k === seule;
  const coche = (cle, lib, aide) => {
    const c = h("input", { type: "checkbox", checked: !!o[cle] });
    c.addEventListener("change", () => {
      o[cle] = c.checked;
      maj();
    });
    return h(
      "label",
      { class: "et-impr-ligne" },
      c,
      h("span", {}, h("b", {}, lib), aide ? h("span", { class: "sous" }, " — " + aide) : null)
    );
  };
  const format = h(
    "select",
    {},
    ["A4", "A3"].map(f => h("option", { value: f, selected: o.format === f }, f))
  );
  format.addEventListener("change", () => (o.format = format.value));
  const colonnes = h(
    "select",
    {},
    [
      ["auto", "Auto (le moins de folios, texte lisible)"],
      ["tout", "Tout sur une feuille"],
      ...[4, 6, 8, 10, 12, 13, 14, 16, 20].map(n => [String(n), n + " départs"]),
    ].map(([v, l]) => h("option", { value: v, selected: String(o.colonnes) === v }, l))
  );
  colonnes.addEventListener("change", () => (o.colonnes = colonnes.value));
  const orient = h(
    "select",
    {},
    [
      ["mixte", "mixte (chaque folio au mieux)"],
      ["paysage", "tout en paysage (page de garde comprise)"],
      ["portrait", "toutes en portrait"],
    ].map(([v, l]) => h("option", { value: v, selected: (o.orientation || "mixte") === v }, l))
  );
  orient.addEventListener("change", () => (o.orientation = orient.value));
  const optEt = h("div", { class: "et-impr-opts sous" }, "Avec la bande des calibres sous chaque rangée et les traits de coupe.");
  const optSch = h(
    "div",
    { class: "et-impr-opts" },
    h("label", {}, "Format ", format),
    h("label", {}, "Départs par folio ", colonnes),
    h("label", {}, "Feuilles ", orient),
    h("span", { class: "sous" }, "Les jeux de barres coupés portent le renvoi au folio voisin (→ F2, F1 ←).")
  );
  const colsNom = Array.isArray(o.colsNom) && o.colsNom.length ? o.colsNom : ET_COLONNES_NOM_DEFAUT.slice();
  o.colsNom = colsNom;
  const optNom = h(
    "div",
    { class: "et-impr-opts" },
    h("span", { class: "sous" }, "Colonnes :"),
    ET_COLONNES_NOMENCLATURE.map(nomCol => {
      const c = h("input", { type: "checkbox", checked: colsNom.includes(nomCol) });
      c.addEventListener("change", () => {
        o.colsNom = ET_COLONNES_NOMENCLATURE.filter(x => (x === nomCol ? c.checked : o.colsNom.includes(x)));
      });
      return h("label", { class: "et-impr-sous" }, c, " " + nomCol);
    })
  );
  const maj = () => {
    optEt.style.display = o.etiquettes ? "" : "none";
    optSch.style.display = o.schema ? "" : "none";
    optNom.style.display = o.nomenclature ? "" : "none";
  };
  maj();
  ouvrirModale(
    "Imprimer — " + nom,
    h(
      "div",
      { class: "pile" },
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "Cochez les parties : elles sortent dans un seul document, chacune sur sa feuille (le dossier client complet, ou une partie seule)."
      ),
      coche("garde", "Page de garde", "votre entreprise, le client, l'adresse, la date, le contenu"),
      coche("etiquettes", "Étiquettes", "en taille réelle, à imprimer à 100 %"),
      optEt,
      coche("schema", "Schéma unifilaire", "en folios, tous à la même échelle"),
      optSch,
      etMultiTableaux(d) ? coche("synoptique", "Synoptique", "les tableaux de l'installation, de la tête vers les divisionnaires") : null,
      coche("nomenclature", "Nomenclature", "A4 paysage"),
      optNom
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: () => {
            try {
              const garde = etOptionsImpression();
              // (les réglages sont retenus ; les parties cochées seulement pour le dossier complet)
              localStorage.setItem(
                "dfa_et_impr",
                JSON.stringify(
                  seule
                    ? {
                        ...o,
                        garde: garde.garde,
                        etiquettes: garde.etiquettes,
                        schema: garde.schema,
                        synoptique: garde.synoptique,
                        nomenclature: garde.nomenclature,
                      }
                    : o
                )
              );
            } catch {
              /* (stockage indisponible) */
            }
            fermerModale();
            imprimerTableau(nom, d, p, o);
          },
        },
        iconeImprimante(),
        "Aperçu et impression"
      ),
    ],
    { largeur: "min(560px, 96vw)" }
  );
}

/** l'imprimante étire ou rétrécit un peu ? on mesure une rangée imprimée, la largeur est corrigée d'autant
 *  (pour toutes les étiquettes ; la hauteur n'est pas touchée) */
function fenetreEchelle(d) {
  const f = d.format,
    n = Math.max(1, Math.round(f.modules)),
    attendu = Math.round(n * f.pas * 10) / 10,
    fx = Number((PARAMS.etiquettes || {}).correction_largeur) || 1;
  const mesure = h("input", { type: "text", value: "", placeholder: String(attendu).replace(".", ","), style: "width:110px" });
  const info = h("p", { class: "sous", style: "margin:0" });
  const lire = () => parseFloat(String(mesure.value).replace(",", "."));
  const maj = () => {
    const v = lire();
    info.textContent =
      v > 0
        ? "Correction : " + ((attendu / v) * fx * 100 - 100).toFixed(2).replace(".", ",") + " % sur la largeur."
        : "Correction actuelle : " + ((fx - 1) * 100).toFixed(2).replace(".", ",") + " %.";
  };
  mesure.addEventListener("input", maj);
  maj();
  const enregistrer = async v => {
    const etiquettes = { ...(PARAMS.etiquettes || {}), correction_largeur: v };
    majVersionParams(await api("PUT", "/api/parametres", { etiquettes }));
    PARAMS.etiquettes = etiquettes;
  };
  ouvrirModale(
    "Échelle d'impression des étiquettes",
    h(
      "div",
      { class: "pile" },
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "Imprimez une rangée pleine à 100 %, puis mesurez au réglet sa longueur sur " +
          n +
          " modules : elle devrait faire " +
          String(attendu).replace(".", ",") +
          " mm. Tapez la mesure : la largeur des prochaines impressions est corrigée d'autant (toutes les étiquettes de ce PC ; la hauteur ne change pas)."
      ),
      h("label", { class: "champ" }, h("span", {}, "Longueur mesurée de " + n + " modules (mm)"), mesure),
      info
    ),
    [
      h(
        "button",
        {
          class: "btn",
          onclick: async () => {
            try {
              await enregistrer(1);
              fermerModale();
              toast("Échelle remise à 100 %.");
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Remettre à 100 %"
      ),
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            const v = lire();
            if (!(v > attendu * 0.9 && v < attendu * 1.1)) return toast("Mesure à vérifier (plus de 10 % d'écart).", true);
            try {
              await enregistrer(Math.round((attendu / v) * fx * 100000) / 100000);
              fermerModale();
              toast("Échelle d'impression enregistrée.");
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Enregistrer"
      ),
    ]
  );
}

/* -- reprendre un tableau fait avec Tiquettes (son enregistrement « switchboard ») -- */
const ET_DEPUIS_ICONE = [
  [/ecl\.|light/, "lumiere"],
  [/eclext|exter/, "exterieur"],
  [/pc\.|prise|socket/, "prise"],
  [/induction|plaque|cuis/, "cuisson"],
  [/four|oven/, "four"],
  [/microonde/, "micro_ondes"],
  [/twldryer|serviette/, "seche_serviettes"],
  [/dryer|seche/, "seche_linge"],
  [/ll\.|washing|lave_?linge/, "lave_linge"],
  [/lv\.|dish|vaisselle/, "lave_vaisselle"],
  [/cong|freez|froid/, "froid"],
  [/frigo|fridge/, "frigo"],
  [/portail|gate/, "portail_battant"],
  [/interphone|intercom|visio/, "interphone"],
  [/bec\.|ballon|chauffe_?eau|water/, "chauffe_eau"],
  [/blr|boiler|chaudi/, "chaudiere"],
  [/chauffage|radiat|heat/, "chauffage"],
  [/vmc|vent/, "vmc"],
  [/volet|shutter/, "volet"],
  [/voiture|irve|car/, "borne"],
  [/bell|sonn/, "sonnette"],
  [/telephon|rj|net/, "communication"],
  [/differential/, "differentiel"],
];
const etPictoDepuis = icone => {
  const s = String(icone || "").toLowerCase();
  const t = ET_DEPUIS_ICONE.find(([re]) => re.test(s));
  return t ? t[1] : "";
};
function etDepuisSwitchboard(sw) {
  const rangees = (sw.rows || []).map(row => ({
    modules: row
      .filter(m => m && !(m.free && !m.text && !m.func))
      .map(m => {
        const genre = m.free
          ? "vide"
          : m.func === "id"
            ? "diff"
            : ["q", "dd", "fus"].includes(m.func)
              ? "disj"
              : m.func === "sw"
                ? "general"
                : "autre";
        // (appareil précis d'après la fonction Tiquettes)
        const app = {
          dd: "disj_differentiel",
          fus: "fusible",
          kc: "contacteur",
          tl: "telerupteur",
          cpt: "compteur",
          rp: "repartiteur",
          prd: "parafoudre",
          i: "interrupteur",
          o: "sectionneur",
        }[m.func];
        const o = {
          genre,
          appareil: app && (ET_APPAREILS[genre] || {})[app] ? app : "",
          parent: m.parentId || "",
          commande: m.kcId || "",
          // (élément invisible de Tiquettes : pictogramme « invisible » → pas d'étiquette)
          invisible: /invisible/i.test(String(m.icon || "")) || "",
          rep: m.id || "",
          // (Tiquettes : « text » est le texte de l'étiquette — les pièces d'un départ —, « modtype » son type de
          //  circuit, « desc » une description ; les retours à la ligne de tête, qui ne servaient qu'à la mise en page,
          //  sont retirés)
          ...(genre === "disj" || genre === "autre"
            ? {
                texte: String(m.modtype || "")
                  .replace(/^Eclairage/i, "Éclairage")
                  .replace(/^Alim$/i, "Alimentation"),
                // (texte de l'étiquette identique au type de circuit : pas de pièces — export d'un départ sans pièces)
                desc: String(m.text || "").trim() === String(m.modtype || "").trim() ? "" : String(m.text || "").replace(/^\s+|\s+$/g, ""),
                note: String(m.desc || "").trim(),
              }
            : { texte: String(m.text || "").replace(/^\s+|\s+$/g, ""), desc: String(m.desc || "").trim() }),
          courbe: m.crb || "",
          // (couleur du module dans Tiquettes : « grp », un code couleur)
          couleur: /^#[0-9a-f]{3}([0-9a-f]{3})?$/i.test(String(m.grp || "")) ? String(m.grp).toLowerCase() : "",
          calibre: m.current ? String(m.current).replace(/(\d)A$/i, "$1 A") : "",
          poles: m.pole || "",
          section: m.wire ? String(m.wire).replace(".", ",") : "",
          sens: m.sensibility ? String(m.sensibility).replace(/(\d)mA$/i, "$1 mA") : "",
          type: m.type || "",
          picto: etPictoDepuis(m.icon) || (genre === "diff" ? "differentiel" : genre === "general" ? "general" : ""),
          largeur: Number(m.span) && Number(m.span) !== ET_LARGEUR[genre] ? Number(m.span) : undefined,
        };
        for (const k of Object.keys(o)) if (o[k] === "" || o[k] === undefined) delete o[k];
        return o;
      }),
  }));
  // (disjoncteur de branchement de Tiquettes : en tête, dans une rangée invisible — il n'est pas dans le tableau)
  const db = sw.withDb && sw.db;
  if (db && db.func === "db")
    rangees.unshift({
      invisible: true,
      modules: [
        {
          genre: "general",
          appareil: "agcp",
          rep: db.id || "DB",
          texte: String(db.text || db.desc || "Disjoncteur de branchement").trim(),
          calibre: db.current ? String(db.current).replace(/(\d)A$/i, "$1 A") : "",
          sens: db.sensibility ? String(db.sensibility).replace(/(\d)mA$/i, "$1 mA") : "",
          type: db.type || "",
          poles: db.pole || "",
          section: db.wire ? String(db.wire).replace(".", ",") : "",
          largeur: 2,
        },
      ],
    });
  return rangees.filter(r => r.modules.length);
}
/** petit ciseau des traits de coupe (dessin de DF artisan) */
const SVG_CISEAU =
  '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#000" stroke-width="1.8" stroke-linecap="round"><circle cx="6" cy="6.5" r="3"/><circle cx="6" cy="17.5" r="3"/><path d="M8.4 8.3 21 17.5M8.4 15.7 21 6.5"/></svg>';
/* -- exporter pour Tiquettes : un fichier de projet .json qu'il sait ouvrir (même forme que ses enregistrements) -- */
const ET_VERS_ICONE = {
  lumiere: "swb_ecl.svg",
  exterieur: "swb_eclext.svg",
  prise: "swb_pc.svg",
  cuisson: "swb_induction.svg",
  four: "swb_four.svg",
  micro_ondes: "swb_microonde.svg",
  lave_linge: "swb_ll.svg",
  lave_vaisselle: "swb_lv.svg",
  seche_linge: "swb_dryer.svg",
  froid: "swb_frigo.svg",
  frigo: "swb_frigo.svg",
  portail_battant: "swb_portail.svg",
  chauffe_eau: "swb_bec.svg",
  chauffage: "swb_chauffage.svg",
  chaudiere: "swb_blrgas.svg",
  seche_serviettes: "swb_twldryer.svg",
  vmc: "swb_vmc.svg",
  volet: "swb_volet.svg",
  borne: "swb_voitureelectrique.svg",
  sonnette: "swb_bell.svg",
  communication: "swb_telephonie.svg",
  informatique: "swb_informatique.svg",
  portail: "swb_portail.svg",
  pompe: "swb_pompe1.svg",
  alarme: "swb_homeshield.svg",
  general: "swb_alim.svg",
  differentiel: "swb_differential-circuit-breaker.svg",
  parafoudre: "swb_surgeprotector.svg",
  horloge: "swb_clock.svg",
  telerupteur: "swb_remswitch.svg",
  contacteur: "swb_contact.svg",
};
const ET_VERS_FONCTION = {
  agcp: "sw",
  inter_sectionneur: "sw",
  sectionneur: "sw",
  interrupteur: "i",
  inter_differentiel: "id",
  disj_differentiel: "dd",
  disjoncteur: "q",
  fusible: "fus",
  porte_fusible: "fus",
  repartiteur: "rp",
  parafoudre: "prd",
  contacteur: "kc",
  telerupteur: "tl",
  compteur: "cpt",
};
function etVersTiquettes(nom, d, interne) {
  // (interne : pour le synoptique et les départs de DF artisan — « text » le type de circuit, « desc » les pièces)
  const parent = new Map();
  const tour = (n, pa) => {
    if (n.m) parent.set(n.m, pa && pa.m ? pa.m.rep || "" : "");
    n.enfants.forEach(e => tour(e, n.m ? n : null));
  };
  tour(etHierarchie(d), null);
  const pas = Math.max(1, Math.round(d.format.modules));
  const pris = new Set(
    d.rangees
      .flatMap(r => r.modules)
      .map(m => m.rep)
      .filter(Boolean)
  );
  let libre = 0;
  const repLibre = () => {
    let r;
    do r = "X" + ++libre;
    while (pris.has(r));
    return r;
  };
  const base = {
    id: "",
    icon: null,
    text: "",
    desc: "",
    func: "",
    type: "",
    crb: "",
    modtype: "",
    current: "",
    vref: "230V",
    sensibility: "",
    coef: 0.5,
    pole: "",
    wire: "",
    line: "",
    grp: "",
    parentId: "",
    srcId: "",
    kcId: "",
    kcType: "NO",
    kcOrder: "after",
    partialKc: false,
    onlyChilds: true,
    noAutoId: false,
    free: false,
    span: 1,
    half: "none",
  };
  const rows = d.rangees.map(r => {
    const row = [];
    let n = 0;
    for (const m of r.modules) {
      const span = Math.max(1, Math.round(m.largeur || ET_LARGEUR[m.genre] || 1));
      n += span;
      if (m.genre === "vide") {
        row.push({ ...base, id: repLibre(), free: true, span });
        continue;
      }
      const ap = etAppareil(m);
      row.push({
        ...base,
        id: m.rep || repLibre(),
        // (sans étiquette — module ou rangée invisible — : l'élément invisible de Tiquettes)
        icon: m.invisible || r.invisible ? "swb_invisible.svg" : ET_VERS_ICONE[m.picto] || null,
        // (comme à l'import : pour un départ, « text » porte les pièces, « modtype » le type de circuit, « desc » la note)
        ...((m.genre === "disj" || m.genre === "autre") && !interne
          ? {
              text: String(m.desc || m.texte || ""),
              desc: String(m.note || ""),
              modtype: m.texte ? String(m.texte) : m.picto && ET_PICTOS[m.picto] && m.picto !== "aucun" ? ET_PICTOS[m.picto][0] : "",
            }
          : {
              text: String(m.texte || ""),
              desc: String(m.desc || ""),
              modtype: m.picto && ET_PICTOS[m.picto] && m.picto !== "aucun" ? ET_PICTOS[m.picto][0] : "",
            }),
        func: ET_VERS_FONCTION[ap] || (m.genre === "diff" ? "id" : m.genre === "disj" ? "q" : m.genre === "general" ? "sw" : ""),
        type: m.type || "",
        crb: m.courbe || "",
        current: String(m.calibre || "").replace(/\s+/g, ""),
        sensibility: String(m.sens || "").replace(/\s+/g, ""),
        pole: m.poles || "",
        wire: etSection(m) === "-" ? "" : String(etSection(m) || "").replace(",", "."), // (« - » : aucune section)
        line: m.phase || "",
        parentId: m.parent || parent.get(m) || "",
        kcId: m.commande || "",
        grp: m.couleur || "", // (couleur du module : « grp » dans Tiquettes)
        span,
        ...(interne ? { appareil: ap } : {}), // (synoptique : le symbole exact, ex. le rond de l'interrupteur-sectionneur)
      });
    }
    for (; n < pas; n++) row.push({ ...base, id: repLibre(), free: true });
    return row;
  });
  const maintenant = new Date().toISOString();
  return {
    appversion: "2.2.9",
    prjid: crypto.randomUUID ? crypto.randomUUID() : String(Date.now()),
    prjname: nom,
    prjcreated: maintenant,
    prjupdated: maintenant,
    prjversion: 1,
    projectType: "R",
    height: d.format.hauteur,
    stepsPerRows: pas,
    stepSize: d.format.pas,
    rows,
    sources: [],
    autoAddRps: false,
    withGroundLine: false,
  };
}
function exporterTiquettes(nom, d) {
  // (le format de Tiquettes, et le tableau complet de DF artisan à côté — « dfartisan », que Tiquettes ignore — :
  //  réimporté dans DF artisan, tous les choix reviennent)
  const json = JSON.stringify(
    { ...etVersTiquettes(nom, d), dfartisan: { version: 1, nom, donnees: JSON.parse(JSON.stringify(d)) } },
    null,
    2
  );
  const a = h("a", {
    href: URL.createObjectURL(new Blob([json], { type: "application/json" })),
    download: (nom || "Tableau").replace(/[\\/:*?"<>|]+/g, "-") + ".json",
  });
  document.body.append(a);
  a.click();
  setTimeout(() => (URL.revokeObjectURL(a.href), a.remove()), 1000);
  toast("Fichier enregistré dans vos téléchargements : à ouvrir dans Tiquettes (Ouvrir un projet).");
}
