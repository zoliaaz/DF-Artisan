"use strict";
/* Symboles du schéma unifilaire (préparation du module Étiquettes de tableau) : appareils modulaires d'après les
   symboles normalisés (série NF EN 60617), redessinés pour DF artisan. Chaque symbole tient dans un cadre de
   40 × 60 (le conducteur arrive en haut au milieu, en (20, 0), et repart en bas, en (20, 60)). */

// éléments communs : conducteur du haut et du bas, lame ouverte d'un contact, tore différentiel, liaison mécanique
const SCH_HAUT = '<path d="M20 0v18"/>',
  SCH_HAUT_ROND = '<path d="M20 0v15.8"/>', // (s'arrête au rond de l'interrupteur, sans entrer dedans)
  SCH_BAS = '<path d="M20 42v18"/>',
  SCH_LAME = '<path d="M20 42L10.5 20"/>', // (contact ouvert, penché à gauche)
  SCH_CROIX = '<path d="M17 15l6 6M23 15l-6 6"/>', // (fonction disjoncteur, sur le contact fixe)
  SCH_ROND = '<circle cx="20" cy="18" r="2.2"/>', // (fonction interrupteur)
  SCH_BARRE = '<path d="M15.5 18h9"/>', // (fonction sectionneur)
  SCH_DEMI = '<path d="M20 12a3 3 0 0 0 0 6"/>', // (fonction contacteur : demi-cercle collé au contact fixe, du côté où il se referme)
  SCH_TORE = '<ellipse cx="20" cy="51" rx="6" ry="2.6"/><path d="M14 51H7V31h8" stroke-dasharray="2 1.6"/>',
  SCH_LIEN = '<path d="M15 31h-7" stroke-dasharray="2 1.6"/>';
// (bobine : rectangle couché, comme sur les schémas d'usage)
const SCH_BOBINE = '<rect x="7" y="23" width="26" height="14" rx=".5"/><path d="M20 0v23M20 37v23"/>';

const SCHEMA_SYMBOLES = {
  disjoncteur: ["Disjoncteur", SCH_HAUT + SCH_LAME + SCH_BAS + SCH_CROIX],
  interrupteur: ["Interrupteur", SCH_HAUT_ROND + SCH_LAME + SCH_BAS + SCH_ROND],
  sectionneur: ["Sectionneur", SCH_HAUT + SCH_LAME + SCH_BAS + SCH_BARRE],
  // (la barre du sectionneur au bout du contact fixe, le rond de l'interrupteur juste dessous)
  inter_sectionneur: [
    "Interrupteur-sectionneur",
    '<path d="M20 0v14"/><path d="M15.5 14h9"/><circle cx="20" cy="17.2" r="2.2"/>' + SCH_LAME + SCH_BAS,
  ],
  inter_differentiel: ["Interrupteur différentiel", SCH_HAUT_ROND + SCH_LAME + SCH_BAS + SCH_ROND + SCH_TORE],
  disj_differentiel: ["Disjoncteur différentiel", SCH_HAUT + SCH_LAME + SCH_BAS + SCH_CROIX + SCH_TORE],
  agcp: ["Disjoncteur de branchement (AGCP)", SCH_HAUT + SCH_LAME + SCH_BAS + SCH_CROIX + SCH_BARRE + SCH_TORE],
  fusible: ["Fusible (coupe-circuit)", '<rect x="16" y="18" width="8" height="24" rx=".5"/><path d="M20 0v60"/>'],
  porte_fusible: [
    "Coupe-circuit sectionneur",
    SCH_HAUT +
      SCH_BAS +
      SCH_BARRE +
      '<path d="M20 42L10.5 20"/><rect x="11.4" y="24.5" width="6" height="13" rx=".5" transform="rotate(-23.5 14.4 31)"/>',
  ],
  parafoudre: [
    "Parafoudre",
    '<path d="M20 0v16"/><rect x="13" y="16" width="14" height="20" rx=".5"/><path d="M20 20v12M17 28.5l3 3.5 3-3.5"/><path d="M20 36v12M13 48h14M15.5 52h9M18 56h4"/>',
  ],
  telerupteur: [
    "Télérupteur (bobine)",
    SCH_BOBINE + '<path d="M13 34h7V26h7"/>', // (signe d'impulsion : trait bas à gauche, montée au milieu, trait haut à droite)
  ],
  contact_telerupteur: ["Contact de télérupteur", SCH_HAUT + SCH_LAME + SCH_BAS + SCH_LIEN],
  // (contact à ouverture, NF : la lame, penchée à droite, appuie sous la butée du contact fixe ; comme tout contact,
  //  elle bouge dans le sens des aiguilles d'une montre — ici pour s'ouvrir)
  contact_nf: [
    "Contact à ouverture (NF)",
    '<path d="M20 0v18h9"/><path d="M20 42L30.5 15.5"/>' + SCH_BAS + '<path d="M24.4 31H8" stroke-dasharray="2 1.6"/>',
  ],
  bobine: ["Bobine (contacteur, relais)", SCH_BOBINE],
  // (contacts simples, sans fonction : thermostat, pressostat, contact sec…)
  contact_simple: ["Contact à fermeture (NO)", SCH_HAUT + SCH_LAME + SCH_BAS],
  contact_nf_simple: ["Contact à ouverture (NF)", '<path d="M20 0v18h9"/><path d="M20 42L30.5 15.5"/>' + SCH_BAS],
  // (bouton-poussoir : contact à fermeture manœuvré par un bouton, relié en pointillé)
  poussoir: [
    "Bouton-poussoir (contact NO)",
    SCH_HAUT + SCH_LAME + SCH_BAS + '<path d="M15.2 31H8" stroke-dasharray="2 1.6"/><path d="M10.6 26H8v10h2.6"/>',
  ],
  // (voyant : cercle et croix)
  voyant: ["Voyant", '<path d="M20 0v23M20 37v23"/><circle cx="20" cy="30" r="7"/><path d="M15 25l10 10M25 25l-10 10"/>'],
  // (arrêt d'urgence : contact à ouverture manœuvré par un bouton coup de poing, relié en pointillé)
  arret_urgence: [
    "Arrêt d'urgence (bouton coup de poing, contact NF)",
    '<path d="M20 0v18h9"/><path d="M20 42L30.5 15.5"/>' +
      SCH_BAS +
      '<path d="M24.4 31H8" stroke-dasharray="2 1.6"/><path d="M8 25v12"/><path d="M7.5 25a6 6 0 0 0 0 12z"/>',
  ],
  // (bobines de déclenchement : à manque de tension U<, à émission de courant U>)
  bobine_mn: [
    "Bobine à manque de tension (MN)",
    SCH_BOBINE + '<text x="20" y="33.5" font-size="10" text-anchor="middle" stroke="none" fill="currentColor">U&lt;</text>',
  ],
  bobine_mx: [
    "Bobine à émission de courant (MX)",
    SCH_BOBINE + '<text x="20" y="33.5" font-size="10" text-anchor="middle" stroke="none" fill="currentColor">U&gt;</text>',
  ],
  contacteur: ["Contacteur (contact de puissance)", SCH_HAUT + SCH_LAME + SCH_BAS + SCH_DEMI + SCH_LIEN],
  minuterie: [
    "Minuterie (bobine temporisée)",
    SCH_BOBINE + '<text x="20" y="34" font-size="11" font-style="italic" text-anchor="middle" stroke="none" fill="currentColor">t</text>',
  ],
  horloge: [
    "Interrupteur horaire",
    SCH_HAUT +
      SCH_LAME +
      SCH_BAS +
      '<circle cx="5.5" cy="31" r="4.5"/><path d="M5.5 28.5V31l1.8 1.2"/><path d="M10 31h1.5" stroke-dasharray="2 1.6"/>',
  ],
  horloge_moteur: [
    "Interrupteur horaire (moteur, alimenté)",
    SCH_BOBINE + '<circle cx="20" cy="30" r="5"/><path d="M20 26.6V30l2.4 1.6"/>',
  ],
  // (répartiteur : barre de répartition, ses bornes)
  repartiteur: [
    "Répartiteur",
    '<path d="M20 0v25M20 35v25"/><rect x="5" y="25" width="30" height="10" rx=".5" fill="currentColor"/><circle cx="11" cy="30" r="1.8" fill="#fff" stroke="none"/><circle cx="20" cy="30" r="1.8" fill="#fff" stroke="none"/><circle cx="29" cy="30" r="1.8" fill="#fff" stroke="none"/>',
  ],
  // (transformateur : deux enroulements, deux cercles qui se recoupent)
  transformateur: ["Transformateur", '<path d="M20 0v14M20 46v14"/><circle cx="20" cy="24" r="10"/><circle cx="20" cy="36" r="10"/>'],
  // (compteur d'énergie : rectangle debout, bandeau en haut sur toute la largeur, « kWh » dessous)
  // (compteur d'énergie : rectangle debout, bandeau en haut sur toute la largeur, « kWh » dessous)
  compteur: [
    "Compteur",
    '<path d="M20 0v12M20 48v12"/><rect x="9" y="12" width="22" height="36" rx=".5"/><path d="M9 20h22"/><text x="20" y="37" font-size="7" text-anchor="middle" stroke="none" fill="currentColor">kWh</text>',
  ],
  terre: ["Terre", '<path d="M20 0v40M10 40h20M13.5 45h13M17 50h6"/>'],
  depart: ["Départ (vers le circuit)", '<path d="M20 0v52M15 45l5 8 5-8"/>'],
  // (sans appareil : le fil continue — prise modulaire)
  fil: ["Fil (aucun appareil)", '<path d="M20 0v60"/>'],
};
/** conducteurs (unifilaire) : un trait oblique par conducteur sur la ligne, centrés en y ; le neutre est le trait
 *  qui porte un point à son bout (codification des schémas : phase = trait, neutre = trait terminé par un point) */
const schConducteurs = (n, y, neutre, cx) => {
  const x = cx === undefined ? 20 : cx;
  return Array.from({ length: n }, (_, i) => {
    const yy = y + (i - (n - 1) / 2) * 2.4;
    const t = `<path d="M${x - 3.5} ${yy + 2.2}l7 -4.4"/>`;
    return neutre && i === n - 1 ? t + `<circle cx="${x + 3.5}" cy="${yy - 2.2}" r=".9" fill="currentColor" stroke="none"/>` : t;
  }).join("");
};
