"use strict";
/* =====================================================================
   SUIVI DES FACTURES (entrées / sorties) — reprise de l'ancien logiciel « Suivi des factures »
   Onglets en bas comme les feuilles d'Excel : les 12 mois de l'exercice, Synthèse annuelle,
   Comparaison des années, Banque, Listes. Les calculs sont ceux de l'ancien logiciel (serveur).
   ===================================================================== */
const SV = { etat: null, onglet: null, mois: {}, panneau: true, largeurs: null, rapproIds: new Set(), rapproTimer: null };
const JAUNE = "#FFE58A",
  VERT = "#D5F0D5",
  ROUGE_CLAIR = "#F8D0D0",
  GRIS = "#F2F2F2",
  ROUGE_X = "#FF0000",
  VERT_X = "#00B050";
const COLS_MOIS = [
  ["_etat", "⚠", 30, "ro"],
  ["_banque", "Pointé", 52, "ro"],
  ["date_saisie", "Date de saisie", 88, "date"],
  ["chantier", "Nom de chantier", 115, "texte"],
  ["type_tiers", "Type tiers", 86, "type"],
  ["tiers", "Nom de tiers", 145, "tiers"],
  ["numero", "N° facture", 96, "texte"],
  ["nature", "Nature de la facture", 150, "nature"],
  ["objet", "Objet de la facture", 160, "texte"],
  ["date_facture", "Date de facture", 88, "date"],
  ["date_paiement", "Date de paiement", 88, "date"],
  ["mode_paiement", "Mode de paiement", 92, "mode"],
  ["num_cheque", "N° chèque", 78, "texte"],
  ["sens", "Débit/crédit", 76, "sens"],
  ["ht", "Montant HT", 88, "num"],
  ["taux", "Taux TVA", 58, "num"],
  ["ttc", "Montant TTC", 88, "num"],
  ["tva", "TVA", 72, "num"],
  ["autoliq", "Autoliq. TVA", 70, "oui"],
  ["km", "Km", 58, "num"],
  ["_pdf", "PDF", 40, "ro"],
];
const IDXM = Object.fromEntries(COLS_MOIS.map((c, i) => [c[0], i]));
const LIGNES_VIDES = 25;

function svStatut(t, err) {
  const s = $("#sv-statut");
  if (s) {
    s.textContent = t || "";
    s.classList.toggle("erreur", !!err);
  }
}
function svSelection(t) {
  const s = $("#sv-selection");
  if (s) s.textContent = t || "";
}
async function svApi(m, u, corps) {
  return api(m, "/api/suivi/" + u, corps);
}

async function sectionSuivi(zone, arg) {
  const fiche = h("div", { class: "suivi" });
  zone.append(fiche);
  SV.fiche = fiche;
  let e;
  try {
    e = await svApi("GET", "etat");
  } catch (er) {
    fiche.append(h("p", { class: "aide alerte" }, er.message));
    return;
  }
  if (e.analyse) {
    fiche.append(h("p", {}, "Analyse du dossier en cours…"));
    suivreAnalyse();
    return;
  }
  if (!e.existe) return accueilSuivi(fiche);
  if (!e.dossier_maitre) return configSuivi(fiche);
  SV.etat = e;
  SV.panneau = e.panneau;
  try {
    SV.largeurs = JSON.parse(e.largeurs || "null");
  } catch (er) {
    SV.largeurs = null;
  }
  construireSuivi(fiche, arg);
  if (e.auto && !SV.analyseFaite) {
    SV.analyseFaite = true;
    setTimeout(() => analyser("rapide", true), 400);
  }
}

/* ---------------- première ouverture : reprendre l'ancien logiciel ---------------- */
function accueilSuivi(fiche) {
  const chemin = h("input", { type: "text", placeholder: "ex. C:\\Suivi des factures\\donnees\\comptabilite.db", style: "flex:1" });
  fiche.append(
    h(
      "div",
      { class: "accueil-suivi" },
      h("h2", {}, "Suivi entrées-sorties ", h("span", { class: "puce-beta" }, "BÊTA")),
      h(
        "p",
        {},
        "Le suivi des entrées et sorties de l'ancien logiciel « Suivi des factures », dans DF artisan : mêmes calculs, mêmes raccourcis, et vos factures clients y arrivent toutes seules dès qu'elles sont validées."
      ),
      h(
        "div",
        { class: "encadre" },
        h("h3", { style: "margin-top:0" }, "Reprendre les données de l'ancien logiciel (recommandé)"),
        h(
          "p",
          { class: "aide" },
          "Choisissez le fichier « comptabilite.db » du dossier « donnees » de l'ancien logiciel. Il est recopié tel quel : vos années contrôlées, corrections, pointages et ce que le logiciel a appris restent identiques. L'ancien fichier n'est pas modifié."
        ),
        h(
          "div",
          { style: "display:flex;gap:8px;align-items:center" },
          chemin,
          h(
            "button",
            {
              class: "btn",
              onclick: async () => {
                const r = await svApi("POST", "choisir", { sorte: "dossier", titre: "Dossier « donnees » de l'ancien logiciel" }).catch(
                  erreur
                );
                if (r && r.chemin) chemin.value = r.chemin;
              },
            },
            "Parcourir…"
          ),
          h(
            "button",
            {
              class: "btn principal",
              onclick: async () => {
                try {
                  const r = await svApi("POST", "reprendre", { chemin: chemin.value });
                  if (r.annule) return;
                  toast(`Données reprises : ${r.lignes} ligne(s)`);
                  aller("suivi");
                } catch (er) {
                  erreur(er);
                }
              },
            },
            "Reprendre"
          )
        )
      ),
      h(
        "div",
        { class: "encadre", style: "margin-top:12px" },
        h("h3", { style: "margin-top:0" }, "Ou commencer un suivi vide"),
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              try {
                await svApi("POST", "creer");
                aller("suivi");
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Commencer un suivi vide"
        )
      )
    )
  );
}

const MOIS_SV = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
/** « 1er octobre → 30 septembre » (option « Début de l'exercice comptable » de la comptabilité) */
const periodeExercice = m => {
  m = Number(m) || 10;
  return m === 1 ? "année civile" : `1er ${MOIS_SV[m - 1]} → fin ${MOIS_SV[(m + 10) % 12]}`;
};
function configSuivi(fiche) {
  const dossier = h("input", { type: "text", style: "flex:1" });
  const treso = h("input", { type: "text", class: "nombre", inputmode: "decimal", style: "width:130px" });
  const tva = h("input", { type: "text", class: "nombre", inputmode: "decimal", style: "width:130px" });
  const debutEx = h(
    "select",
    { style: "width:auto" },
    MOIS_SV.map((m, i) => h("option", { value: i + 1 }, m))
  );
  debutEx.value = String(((PARAMS || {}).entreprise || {}).debut_exercice || 1);
  fiche.append(
    h(
      "div",
      { class: "accueil-suivi" },
      h("h2", {}, "Dossier des factures"),
      h(
        "div",
        { class: "encadre" },
        h(
          "label",
          { class: "champ" },
          h("span", {}, "Dossier qui regroupe les années"),
          h(
            "div",
            { style: "display:flex;gap:8px" },
            dossier,
            h(
              "button",
              {
                class: "btn",
                onclick: async () => {
                  const r = await svApi("POST", "choisir", { sorte: "dossier", titre: "Dossier qui regroupe les dossiers des années" });
                  if (r.chemin) dossier.value = r.chemin;
                },
              },
              "Parcourir…"
            )
          )
        ),
        h(
          "p",
          { class: "aide" },
          "Choisissez le dossier qui contient les dossiers « 2025-2026 - Facture client et fournisseur », « 2026-2027 - Facture client et fournisseur »… Chacun contient « Facture client », « Facture fournisseur », « Relevé bancaire » et « Remise de chèque » (ce dernier est ignoré). Chaque facture va dans son exercice d'après sa date de facture. Les fichiers ne sont jamais renommés ni modifiés. Détail : bouton « 📖 Documentation », partie Suivi entrées-sorties."
        ),
        h(
          "label",
          { class: "champ" },
          h("span", {}, "Début de l'exercice comptable"),
          debutEx,
          h(
            "span",
            { class: "aide" },
            "Janvier : année civile (dossiers « 2026 - Facture client et fournisseur »). Autre mois : exercice à cheval sur deux années (dossiers « 2026-2027 - … »)."
          )
        ),
        h(
          "div",
          { style: "display:flex;gap:16px" },
          h("label", { class: "champ" }, h("span", {}, "Trésorerie initiale de l'exercice en cours (€)"), treso),
          h("label", { class: "champ" }, h("span", {}, "TVA restant de l'année précédente (€)"), tva)
        ),
        h(
          "button",
          {
            class: "btn principal",
            style: "margin-top:10px",
            onclick: async () => {
              try {
                await svApi("POST", "config", {
                  dossier_maitre: dossier.value,
                  tresorerie: treso.value,
                  tva: tva.value,
                  mois_debut_exercice: Number(debutEx.value),
                });
                await aller("suivi");
                analyser("complet");
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Valider et analyser"
        )
      )
    )
  );
}

/* ---------------- fenêtre principale ---------------- */
function construireSuivi(fiche, arg) {
  const e = SV.etat;
  const choixEx = h(
    "select",
    { title: "Exercice (" + periodeExercice(e.mois_debut_exercice) + ")" },
    (e.exercices.includes(e.exercice) ? e.exercices : [...e.exercices, e.exercice]).map(x =>
      h("option", { value: x, selected: x === e.exercice }, x)
    )
  );
  choixEx.addEventListener("change", async () => {
    await svApi("POST", "exercice", { exercice: choixEx.value });
    aller("suivi");
  });
  const RAPIDE = `${e.mois_rapide} derniers mois`,
    TOUT = "Analyse complète";
  const choixAn = h(
    "select",
    { title: "Ce qui est lu à l'analyse (mémorisé)" },
    [RAPIDE, TOUT, ...e.annees].map(x => h("option", { value: x }, x))
  );
  choixAn.value = e.annees.includes(e.analyser_seulement) ? e.analyser_seulement : e.analyser_seulement === "tout" ? TOUT : RAPIDE;
  choixAn.addEventListener("change", async () => {
    const v = choixAn.value;
    await svApi("POST", "param", { analyser_seulement: v === RAPIDE ? "" : v === TOUT ? "tout" : v });
    svStatut(
      v === RAPIDE
        ? `L'analyse ne lira que les fichiers des ${e.mois_rapide} derniers mois (depuis le ${dateFrIso(e.depuis_rapide)}).`
        : "L'analyse portera sur " + (v === TOUT ? "toutes les années (plus long)." : `tout le dossier ${v}.`)
    );
  });
  const btnPanneau = h(
    "button",
    {
      class: "btn",
      onclick: async () => {
        SV.panneau = !SV.panneau;
        btnPanneau.textContent = SV.panneau ? "Masquer la synthèse du mois" : "Afficher la synthèse du mois";
        fiche.classList.toggle("sans-panneau", !SV.panneau);
        await svApi("POST", "param", { panneau_synthese: SV.panneau ? "1" : "0" });
      },
    },
    SV.panneau ? "Masquer la synthèse du mois" : "Afficher la synthèse du mois"
  );
  fiche.classList.toggle("sans-panneau", !SV.panneau);
  const haut = h(
    "div",
    { class: "sv-barre" },
    h("b", {}, "Exercice :"),
    choixEx,
    h(
      "button",
      {
        class: "btn principal",
        title:
          "Lit les factures PDF (et relevés) ajoutées au dossier des factures depuis la dernière fois, et crée leurs lignes dans le bon mois. Les fichiers ne sont jamais modifiés ni déplacés.",
        onclick: () => analyser(),
      },
      "Analyser le dossier des factures"
    ),
    choixAn,
    h(
      "button",
      {
        class: "btn",
        title:
          "Cherche une facture dans tous les mois (tiers, n°, objet, montant) ; « Contrôler un dossier… » compare un dossier de PDF avec les lignes du tableau.",
        onclick: () => fenetreRechercheSuivi(),
      },
      "Rechercher une facture"
    ),
    (PARAMS.facture || {}).envoi_pa_canal === "superpdp" && (PARAMS.facture || {}).superpdp_reception_dossier
      ? h(
          "button",
          {
            class: "btn",
            title:
              "Enregistre en PDF les factures reçues sur SUPER PDP depuis la dernière fois, dans « " +
              PARAMS.facture.superpdp_reception_dossier +
              " »",
            onclick: async ev => {
              ev.target.disabled = true;
              svStatut("Récupération des factures reçues sur SUPER PDP…");
              try {
                const r = await api("POST", "/api/superpdp/recevoir", {});
                svStatut(
                  r.n ? `${r.n} facture(s) reçue(s) enregistrée(s) dans ${r.dossier}` : "Aucune nouvelle facture reçue sur SUPER PDP"
                );
                if (
                  r.n &&
                  confirm(
                    `${r.n} facture(s) enregistrée(s) :\n${r.fichiers.slice(0, 10).join("\n")}${r.n > 10 ? "\n…" : ""}\n\nAnalyser le dossier des factures maintenant ?`
                  )
                )
                  analyser();
              } catch (er) {
                svStatut(er.message, true);
                erreur(er);
              }
              ev.target.disabled = false;
            },
          },
          "Factures reçues (SUPER PDP)"
        )
      : null,
    h(
      "button",
      {
        class: "btn",
        title: "Crée un fichier Excel de l'exercice (mois, synthèse), comme l'ancien fichier de suivi.",
        onclick: exporterSuivi,
      },
      "Exporter vers Excel"
    ),
    h(
      "button",
      {
        class: "btn",
        title: "Dossier des factures, calculs (salaire, cotisations), reprise de l'ancien logiciel, formules, relevé bancaire…",
        onclick: () => fenetreParametresSuivi(),
      },
      "⚙ Paramètres"
    ),
    btnPanneau,
    h("button", { class: "btn", title: "Liste des raccourcis clavier du tableau", onclick: fenetreRaccourcisSuivi }, "⌨ Raccourcis"),
    zoomSuivi(fiche),
    h("span", { class: "puce-beta" }, "BÊTA"),
    h("span", { class: "espace" }),
    h("span", { class: "sous sv-dossier", title: e.dossier_maitre }, "Dossier des factures : " + e.dossier_maitre)
  );
  const corps = h("div", { class: "sv-corps" });
  const onglets = h("div", { class: "sv-onglets" });
  const bas = h("div", { class: "sv-statut-barre" }, h("span", { id: "sv-statut" }), h("span", { id: "sv-selection" }));
  fiche.append(haut, corps, onglets, bas);
  SV.corps = corps;
  SV.ongletsEl = onglets;
  const ong = [];
  e.mois.forEach((m, i) => ong.push({ id: m, lib: e.noms_mois[i], f: () => ongletMois(m) }));
  ong.push(
    { id: "synthese", lib: "Synthèse annuelle", f: ongletSynthese },
    { id: "comparaison", lib: "Comparaison des années", f: ongletComparaison },
    { id: "banque", lib: "Banque", f: ongletBanque },
    { id: "listes", lib: "Listes", f: ongletListes }
  );
  SV.onglets = ong;
  dessinerOnglets();
  const auj = new Date().toISOString().slice(0, 7);
  montrerOnglet(
    arg && arg.onglet ? arg.onglet : SV.onglet && ong.some(o => o.id === SV.onglet) ? SV.onglet : e.mois.includes(auj) ? auj : e.mois[0],
    arg
  );
}
function dessinerOnglets() {
  const e = SV.etat;
  SV.ongletsEl.replaceChildren(
    ...SV.onglets.map(o => {
      let lib = o.lib;
      if (e.doutes && e.doutes[o.id]) lib += `  ⚠${e.doutes[o.id]}`;
      if (o.id === "banque" && e.banque)
        lib += (e.banque.a_traiter ? `  ✖${e.banque.a_traiter}` : "") + (e.banque.verif ? `  ⚠${e.banque.verif}` : "");
      return h("button", { class: "sv-onglet" + (o.id === SV.onglet ? " actif" : ""), onclick: () => montrerOnglet(o.id) }, lib);
    })
  );
}
async function majTitres() {
  try {
    const e = await svApi("GET", "etat");
    Object.assign(SV.etat, { doutes: e.doutes, banque: e.banque, tiers: e.tiers, natures: e.natures });
    dessinerOnglets();
  } catch (er) {
    /* */
  }
}
async function montrerOnglet(id, arg) {
  SV.onglet = id;
  svStatut("");
  dessinerOnglets();
  const o = SV.onglets.find(x => x.id === id);
  if (!o) return;
  svSelection("");
  SV.corps.replaceChildren(h("p", { class: "sous", style: "padding:12px" }, "Chargement…"));
  try {
    await o.f(arg);
  } catch (er) {
    erreur(er);
  }
}

/* ---------------- zoom des tableaux (gardé sur ce poste) ---------------- */
function zoomSuivi(fiche) {
  let z = 100;
  try {
    z = Number(localStorage.getItem("sv_zoom")) || 100;
  } catch (er) {
    /* */
  }
  const lib = h("span", { class: "sv-zoom-val", title: "Clic : revenir à 100 %" });
  const appliquer = v => {
    z = Math.max(50, Math.min(150, v));
    fiche.style.setProperty("--sv-zoom", z / 100);
    lib.textContent = z + " %";
    try {
      localStorage.setItem("sv_zoom", z);
    } catch (er) {
      /* */
    }
  };
  lib.addEventListener("click", () => appliquer(100));
  appliquer(z);
  return h(
    "span",
    { class: "sv-zoom", title: "Taille d'affichage des tableaux" },
    "Zoom",
    h("button", { class: "btn petit", onclick: () => appliquer(z - 10) }, "−"),
    lib,
    h("button", { class: "btn petit", onclick: () => appliquer(z + 10) }, "+")
  );
}
/** largeurs des colonnes gardées pour chaque onglet (mois : dans le suivi, comme l'ancien logiciel) */
function largeursOnglet(g, cle) {
  try {
    const l = JSON.parse(localStorage.getItem("sv_larg_" + cle) || "null");
    if (l && l.length === g.cols.length) g.fixerLargeurs(l);
  } catch (er) {
    /* */
  }
  g.o.largeurs = l => {
    try {
      localStorage.setItem("sv_larg_" + cle, JSON.stringify(l));
    } catch (er) {
      /* */
    }
  };
}

/* ---------------- analyse du dossier ---------------- */
async function analyser(mode, silencieux) {
  try {
    await svApi("POST", "analyser", { mode: mode || null, silencieux: !!silencieux });
  } catch (er) {
    if (!silencieux) erreur(er);
    else svStatut(er.message, true);
    return;
  }
  suivreAnalyse(silencieux);
}
function suivreAnalyse(silencieux) {
  const barre = h("progress", { max: 1, value: 0, style: "width:100%" }),
    lib = h("div", { class: "sous" }, "Recherche des nouveaux fichiers…");
  if (!silencieux) ouvrirModale("Analyse du dossier", h("div", { style: "min-width:460px" }, lib, barre), []);
  else svStatut("Analyse rapide du dossier en cours…");
  const tour = async () => {
    let a;
    try {
      a = await svApi("GET", "analyse");
    } catch (er) {
      return;
    }
    if (a.en_cours) {
      barre.max = Math.max(a.n || 1, 1);
      barre.value = a.i || 0;
      lib.textContent = a.n ? `Lecture ${a.i + 1}/${a.n} : ${a.nom}` : a.nom;
      setTimeout(tour, 500);
      return;
    }
    if (!silencieux) fermerModale();
    if (a.erreur) {
      toast("Analyse : " + a.erreur, true);
      return;
    }
    const r = a.rapport || {};
    if (silencieux && r.rien) {
      svStatut("Dossier analysé : aucun nouveau fichier" + (r.recent ? ` depuis le ${dateFrIso(r.recent)}.` : "."));
      return;
    }
    await aller("suivi", { onglet: SV.onglet });
    svStatut(r.premiere || "");
    ouvrirModale("Analyse du dossier", h("div", { style: "white-space:pre-wrap;max-width:620px" }, r.message || ""), [
      h("button", { class: "btn principal", onclick: fermerModale }, "OK"),
    ]);
  };
  setTimeout(tour, 300);
}

/* ---------------- onglet d'un mois ---------------- */
function valeursColonne(typ) {
  const e = SV.etat;
  return {
    type: ["", "client", "fournisseur"],
    sens: ["", "débit", "crédit"],
    oui: ["non", "oui"],
    mode: ["", ...e.modes],
    nature: () => ["", ...(SV.etat.natures || [])],
    tiers: () => SV.etat.tiers || [],
  }[typ];
}
function texteLigne(e) {
  return COLS_MOIS.map(([ch, , , typ]) => {
    if (ch === "_etat") return e.doutes && Object.keys(e.doutes).length ? "⚠" : e.verifiee ? "✔" : "";
    if (ch === "_banque") return e._rapproche ? "✔" : e.date_paiement ? "payé" : "";
    if (ch === "_pdf") return e.fichier ? "PDF" : "";
    if (typ === "date") return dateFrIso(e[ch]);
    if (ch === "ht" || ch === "ttc" || ch === "tva") return montantFr(e[ch]);
    if (ch === "taux" || ch === "km") return nombreFr(e[ch]);
    return e[ch] ?? "";
  });
}
function styleLigne(e, c) {
  if (!e) return null;
  const ch = COLS_MOIS[c][0],
    d = e.doutes || {},
    st = {};
  const sens = (e.sens || "").toLowerCase();
  if (["ht", "taux", "ttc", "tva"].includes(ch)) {
    if (sens === "débit" || sens === "crédit") st.fg = (sens === "débit") !== (ch === "tva") ? ROUGE_X : VERT_X;
    else if (e.ht || e.ttc) st.fg = "#9CA3AF";
  }
  if (ch === "sens" && !(sens === "débit" || sens === "crédit") && (e.ht || e.ttc) && !d.sens)
    st.note = "Ni débit ni crédit : cette ligne n'est comptée dans aucun calcul (CA, dépenses, TVA, trésorerie).";
  if (d[ch]) {
    st.bg = JAUNE;
    st.note = d[ch];
  }
  if (ch === "_etat" && Object.keys(d).length) {
    st.bg = JAUNE;
    st.fg = "#9A6700";
    st.note = Object.values(d)
      .map(m => "• " + m)
      .join("\n");
    st.centre = true;
  } else if (ch === "_etat" && e.verifiee) {
    st.fg = "#2563EB";
    st.centre = true;
    st.note = "Ligne vérifiée le " + String(e.verifiee).split("-").reverse().join("/");
  }
  if (ch === "_banque") {
    st.centre = true;
    if (e._rapproche) {
      st.bg = VERT;
      st.fg = "#1E7B34";
    } else if (e.type_tiers === "client" && !e.date_paiement && e.echeance && e.echeance < new Date().toISOString().slice(0, 10)) {
      st.bg = ROUGE_CLAIR;
      st.note = `Non payée, échéance dépassée (${dateFrIso(e.echeance)})`;
    }
  }
  if (ch === "_pdf" && e.fichier) {
    st.fg = "#1d4ed8";
    st.centre = true;
  }
  return st;
}

/* commentaires des cases (comme Excel : triangle rouge, texte au survol ; clic droit > Ajouter un commentaire) */
async function chargerCommentaires() {
  try {
    SV.coms = (await svApi("GET", "commentaires")).commentaires || {};
  } catch (e) {
    SV.coms = SV.coms || {};
  }
}
/** option « commentaires » d'une grille ; cle(r, c) : clé de la case (null : pas de commentaire possible) */
const optCommentaires = cle => ({
  cle,
  lire: (r, c) => {
    const k = cle(r, c);
    return k ? (SV.coms || {})[k] || "" : "";
  },
  ecrire: async (r, c, t) => {
    const k = cle(r, c);
    if (!k) return;
    await svApi("POST", "commentaires", { cle: k, texte: t });
    SV.coms = SV.coms || {};
    if (t) SV.coms[k] = t;
    else delete SV.coms[k];
  },
});
async function ongletMois(mois) {
  await chargerCommentaires();
  const D = await svApi("GET", "mois/" + mois);
  const M = { mois, ids: [], lignes: {}, D };
  SV.mois[mois] = M;
  const cols = COLS_MOIS.map(([cle, titre, largeur, typ]) => ({
    cle,
    titre,
    largeur,
    type: ["date", "num", "ro"].includes(typ) ? typ : "texte",
    liste: valeursColonne(typ),
    fixe: ["type", "sens", "oui"].includes(typ),
  }));
  const zoneGrille = h("div", { class: "sv-gauche" });
  const g = new Grille(cols, {
    index: true,
    largeurIndex: 42,
    finAvant: 2,
    style: (r, c) => styleLigne(M.lignes[M.ids[r]], c),
    // (commentaire attaché à la ligne : il la suit si elle change de place)
    commentaires: optCommentaires((r, c) => (M.ids[r] ? "m:" + M.ids[r] + ":" + cols[c].cle : null)),
    surSelection: () => selectionMois(M),
    // les modifications sont envoyées une par une, dans l'ordre, avec la ligne telle qu'elle était au moment de la saisie
    surModif: ch => {
      const lot = instantane(M, ch);
      return enFile(() => modifsMois(M, lot));
    },
    dblclic: (r, c) => {
      if (c === IDXM._pdf && M.ids[r]) {
        ouvrirPdfLigne(M.ids[r]);
        return true;
      }
      return false;
    },
    menu: (r, c, ev) => menuMois(M, ev),
    idLigne: r => M.ids[r],
    ligneDe: id => M.ids.indexOf(id),
    largeurs: l => {
      SV.largeurs = l;
      svApi("POST", "param", { largeurs_colonnes_mois: JSON.stringify(l) }).catch(() => {});
    },
    dateDuJour: () => {
      if (COLS_MOIS[g.c][3] === "date") g.appliquer([{ r: g.r, c: g.c, nouveau: dateFrIso(new Date().toISOString().slice(0, 10)) }]);
    },
    zoneRecherche: zoneGrille,
  });
  if (SV.largeurs) g.fixerLargeurs(SV.largeurs);
  M.g = g;
  zoneGrille.append(g.el);
  const panneau = h("div", { class: "sv-panneau" });
  const separateur = h("div", { class: "sv-separateur", title: "Glisser pour élargir le tableau ou le panneau" });
  separateur.addEventListener("mousedown", ev => {
    ev.preventDefault();
    const x0 = ev.clientX,
      w0 = panneau.offsetWidth;
    const bouger = e2 => {
      panneau.style.width = Math.max(220, Math.min(700, w0 - (e2.clientX - x0))) + "px";
    };
    const lacher = () => {
      document.removeEventListener("mousemove", bouger);
      document.removeEventListener("mouseup", lacher);
      try {
        localStorage.setItem("sv_panneau", panneau.style.width);
      } catch (er) {
        /* */
      }
    };
    document.addEventListener("mousemove", bouger);
    document.addEventListener("mouseup", lacher);
  });
  try {
    const w = localStorage.getItem("sv_panneau");
    if (w) panneau.style.width = w;
  } catch (er) {
    /* */
  }
  M.panneau = panneau;
  SV.corps.replaceChildren(h("div", { class: "sv-mois" }, zoneGrille, separateur, panneau));
  chargerMois(M, D);
  g.el.focus();
  return M;
}
function chargerMois(M, D) {
  M.D = D;
  M.gen = (M.gen || 0) + 1;
  M.ids = D.lignes.map(e => e.id).concat(Array(LIGNES_VIDES).fill(null));
  M.lignes = Object.fromEntries(D.lignes.map(e => [e.id, e]));
  M.g.charger(D.lignes.map(texteLigne).concat(Array.from({ length: LIGNES_VIDES }, () => COLS_MOIS.map(() => ""))), !!M.charge);
  M.charge = true;
  panneauMois(M);
}
async function rechargerMois(M, garder) {
  const pos = [M.g.r, M.g.c];
  const D = await svApi("GET", "mois/" + M.mois);
  chargerMois(M, D);
  if (garder !== false) M.g.choisir(Math.min(pos[0], M.g.data.length - 1), pos[1]);
}
function panneauMois(M) {
  const D = M.D,
    s = D.synthese,
    men = D.mensuel;
  const couleur = (k, v) => {
    if (typeof v !== "number" || Math.abs(v) < 0.005) return "#1F2937";
    if (k === "tva_a_payer") return v > 0 ? ROUGE_X : VERT_X;
    if (["benefice_ht", "benefice_simule", "ca_moins_marchandises"].includes(k)) return v > 0 ? VERT_X : ROUGE_X;
    return v < 0 ? "#B42318" : "#1F2937";
  };
  const lignes = D.libelles.map(([k, lib]) => {
    const v = s[k];
    const l = h(
      "div",
      { class: "sv-syn-ligne", title: "Clic : comment c'est calculé · double-clic : détail avec les lignes" },
      h("span", {}, lib),
      h("b", { style: "color:" + couleur(k, v) }, k === "km" ? nombreFr(v) : montantFr(v, "0,00"))
    );
    const expl = async () => {
      try {
        svStatut((await svApi("GET", "explication?k=" + k)).texte);
      } catch (er) {
        /* */
      }
    };
    l.addEventListener("mouseenter", expl);
    l.addEventListener("click", expl);
    l.addEventListener("dblclick", () => fenetreDetail(k, M.mois));
    return l;
  });
  const saisies = [
    ["salaire_net", "Salaire net versé"],
    ["remb_tva", "Remboursement de TVA"],
    ["paiement_tva", "Paiement de TVA à l'État"],
    ["remb_apport", "Remboursement de l'apport"],
  ].map(([k, lib]) => {
    const i = h("input", {
      type: "text",
      class: "nombre",
      inputmode: "decimal",
      value: men[k] !== null && men[k] !== undefined ? montantFr(men[k]) : "",
    });
    const valider = async () => {
      const avant = men[k] !== null && men[k] !== undefined ? montantFr(men[k]) : "";
      if (i.value === avant) return;
      try {
        await svApi("POST", "mensuel", { mois: M.mois, cle: k, valeur: i.value });
        await rechargerPanneau(M);
      } catch (er) {
        svStatut(er.message, true);
      }
    };
    i.addEventListener("change", valider);
    i.addEventListener("keydown", e => {
      if (e.key === "Enter") valider();
    });
    return h("label", { class: "sv-saisie" }, h("span", {}, lib), i);
  });
  const n = D.lignes.length,
    nd = D.nb_doutes;
  M.panneau.replaceChildren(
    h("h3", {}, `Synthèse de ${D.nom}`),
    h("div", { class: "sv-syn" }, lignes),
    h("h4", {}, "Valeurs saisies à la main"),
    h("div", {}, saisies),
    h(
      "p",
      { class: "aide" },
      n
        ? `${n} ligne(s), dont ${nd} à vérifier (cases jaunes : survolez-les pour voir l'explication).`
        : "Aucune facture ce mois-ci. Tapez directement dans le tableau pour ajouter une ligne."
    )
  );
}
async function rechargerPanneau(M) {
  const D = await svApi("GET", "mois/" + M.mois);
  M.D = D;
  panneauMois(M);
}
function selectionMois(M) {
  const g = M.g;
  svSelection(g.stats());
  const eid = M.ids[g.r];
  if (!eid) {
    svStatut("");
    return;
  }
  const e = M.lignes[eid] || {},
    ch = COLS_MOIS[g.c][0],
    d = e.doutes || {};
  if (d[ch]) svStatut("⚠ " + d[ch]);
  else if (Object.keys(d).length) svStatut("⚠ À vérifier sur cette ligne : " + Object.values(d).join(" ; "));
  else if (e.fichier) svStatut(`PDF : ${e.fichier}  (double-clic sur « PDF » pour l'ouvrir)`);
  else svStatut(e.origine === "dfartisan" ? "Facture venue de DF artisan" : "");
}
function valeursLigne(M, r) {
  const v = {};
  COLS_MOIS.forEach(([ch], c) => {
    if (!ch.startsWith("_")) v[ch] = M.g.valeur(r, c);
  });
  return v;
}
/** file d'attente : une seule écriture ou un seul rechargement à la fois (sinon une ligne rechargée
    entre-temps peut recevoir les valeurs d'une autre) */
function enFile(f) {
  const p = (SV.file || Promise.resolve()).then(f, f);
  SV.file = p.catch(() => {});
  return p;
}
function instantane(M, changes) {
  const parLigne = new Map();
  for (const x of changes) {
    if (!parLigne.has(x.r))
      parLigne.set(x.r, { r: x.r, gen: M.gen, eid: M.ids[x.r] || null, champs: new Set(), valeurs: valeursLigne(M, x.r) });
    parLigne.get(x.r).champs.add(COLS_MOIS[x.c][0]);
  }
  return { lignes: [...parLigne.values()], une: changes.length === 1 };
}
async function modifsMois(M, lot) {
  let deplace = false,
    recharger = false;
  const touches = new Set();
  const erreurs = [];
  for (const L of lot.lignes) {
    // ligne nouvelle déjà créée par une saisie précédente (tableau pas rechargé depuis) : même ligne
    if (!L.eid && L.gen === M.gen && M.ids[L.r]) L.eid = M.ids[L.r];
    let res;
    try {
      res = await svApi("POST", "ligne", { mois: M.mois, eid: L.eid, valeurs: L.valeurs, champs: [...L.champs], une_seule: lot.une });
    } catch (er) {
      erreur(er);
      continue;
    }
    if (res.rien) continue;
    const e = res.ligne;
    if (res.erreurs && res.erreurs.length) erreurs.push(...res.erreurs);
    M.lignes[e.id] = e;
    L.champs.forEach(c => touches.add(c));
    touches.add("_id_" + e.id);
    if (res.complete && res.complete.length)
      svStatut(
        `Ligne complétée depuis la facture ${e.numero} de DF artisan` +
          (res.deplace ? ` et rangée dans ${nomMoisIso(res.deplace)}` : "") +
          "."
      );
    if (res.deja) dejaDansSuivi(M, e, res.deja);
    if (res.deplace) {
      deplace = true;
      if (!res.complete) svStatut(`Ligne déplacée dans l'onglet ${nomMoisIso(res.deplace)} (date de facture).`);
      continue;
    }
    // la ligne est-elle toujours à la même place dans le tableau ?
    const r = L.gen === M.gen ? L.r : M.ids.indexOf(e.id);
    if (r < 0) recharger = true;
    else {
      M.ids[r] = e.id;
      M.g.majLigne(r, texteLigne(e));
    }
    if (!SV.etat.tiers.includes(e.tiers) && e.tiers) SV.etat.tiers.push(e.tiers);
    if (res.nom) dialogueNom(res.nom, M);
    if (res.nature && res.nature.n) propagerNature(res.nature, M);
  }
  if (erreurs.length) svStatut(erreurs.join(" ; "), true);
  if (M.ids.filter(x => !x).length < 5) {
    M.ids.push(...Array(LIGNES_VIDES).fill(null));
    M.g.ajouterLignes(LIGNES_VIDES);
  }
  if (deplace || recharger) await rechargerMois(M);
  await rechargerPanneau(M);
  majTitres();
  if ([...touches].some(c => ["ht", "ttc", "tva", "taux", "tiers", "date_facture", "sens", "numero"].includes(c)))
    relancerRapprochementPlusTard([...touches].filter(c => c.startsWith("_id_")).map(c => Number(c.slice(4))));
}
function nomMoisIso(m) {
  const i = (SV.etat.mois || []).indexOf(m);
  return i >= 0 ? `${SV.etat.noms_mois[i]} ${m.slice(0, 4)}` : m;
}
/** n° tapé d'une facture déjà présente dans le suivi : aller à sa ligne (et retirer la ligne tapée si elle ne contient que le n°) */
function dejaDansSuivi(M, e, deja) {
  setTimeout(async () => {
    if (
      !confirm(
        `La facture ${e.numero} est déjà dans le suivi (${deja.nom}).\n\nOK : aller à cette ligne` +
          (seulNumero(e) ? " (la ligne que vous venez de commencer est retirée)" : "") +
          `.\nAnnuler : rester ici.`
      )
    )
      return;
    if (seulNumero(e)) {
      try {
        await svApi("POST", "action", { action: "supprimer", ids: [e.id] });
      } catch (er) {
        /* */
      }
    }
    allerALigne(deja.id);
  }, 50);
}
function seulNumero(e) {
  return !["tiers", "ht", "ttc", "objet", "date_facture", "chantier"].some(
    k => e[k] !== null && e[k] !== undefined && e[k] !== "" && e[k] !== 0
  );
}
function relancerRapprochementPlusTard(ids) {
  ids.forEach(i => SV.rapproIds.add(i));
  clearTimeout(SV.rapproTimer);
  SV.rapproTimer = setTimeout(
    () =>
      enFile(async () => {
        const M = SV.mois[SV.onglet];
        if (M && M.g.edition) {
          relancerRapprochementPlusTard([]);
          return;
        }
        const liste = [...SV.rapproIds];
        SV.rapproIds.clear();
        let st;
        try {
          st = await svApi("POST", "rappro", { ids: liste });
        } catch (er) {
          return;
        }
        if (!(st.lies || st.crees || st.salaire)) return;
        if (M && (st.fusion || st.mois.includes(M.mois))) await rechargerMois(M);
        majTitres();
        svStatut(`Rapprochement bancaire relancé : ${st.lies} opération(s) pointée(s).`);
      }),
    1500
  );
}
function dialogueNom(x, M) {
  const coches = x.candidats.map(([t, n]) => {
    const cb = h("input", { type: "checkbox", checked: true });
    cb.dataset.t = t;
    return [cb, h("label", { class: "case" }, cb, `« ${t} »  —  ${n} ligne(s)`)];
  });
  const choix = h(
    "select",
    {},
    x.candidats.map(([t]) => h("option", { value: t }, t))
  );
  const radio = v => {
    const r = h("input", { type: "radio", name: "sv-nom", value: v, checked: v === "remplacer" });
    return r;
  };
  const r1 = radio("remplacer"),
    r2 = radio("existant"),
    r3 = radio("rien");
  ouvrirModale(
    "Nom de tiers",
    h(
      "div",
      {},
      h("p", { style: "margin-top:0" }, `Vous avez écrit « ${x.nom} ». Ces noms ressemblent :`),
      coches.map(c => c[1]),
      h("hr"),
      h("label", { class: "case" }, r1, `Remplacer les noms cochés par « ${x.nom} »`),
      h(
        "div",
        { style: "display:flex;gap:6px;align-items:center" },
        h("label", { class: "case" }, r2, "Utiliser plutôt le nom existant :"),
        choix
      ),
      h("label", { class: "case" }, r3, "Ne rien changer (seulement cette ligne)"),
      h(
        "p",
        { class: "aide" },
        "Le logiciel retient la correction : les prochaines factures portant l'ancien nom seront enregistrées directement avec le bon nom."
      )
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            const action = [r1, r2, r3].find(r => r.checked).value;
            fermerModale();
            if (action === "rien") return;
            try {
              const r = await svApi("POST", "nom", {
                eid: x.eid,
                nom: x.nom,
                action,
                existant: choix.value,
                noms: coches.filter(c => c[0].checked).map(c => c[0].dataset.t),
              });
              svStatut(r.message);
              await majTitres();
              await rechargerMois(M);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Valider"
      ),
    ]
  );
}
async function propagerNature(x, M) {
  const oui = confirm(
    `Appliquer « ${x.nature} » aux ${x.n} autre(s) ligne(s) de « ${x.tiers} » ?\n\n(Les prochaines factures de « ${x.tiers} » prendront cette nature dans tous les cas.)`
  );
  try {
    const r = await svApi("POST", "nature", { eid: x.eid, appliquer: oui });
    svStatut(r.message);
    if (oui) await rechargerMois(M);
  } catch (er) {
    erreur(er);
  }
}
async function depuisDF(corps, M) {
  try {
    const r = await svApi("POST", "depuis-df", corps);
    const abs = r.absentes || [];
    const t =
      `${r.n} facture(s) corrigée(s) avec les valeurs de DF artisan.` +
      (abs.length ? ` Pas trouvée(s) dans DF artisan : ${abs.slice(0, 12).join(", ")}${abs.length > 12 ? "…" : ""}.` : "");
    if (corps.tout) alert(t);
    else svStatut(t);
    if (M) await rechargerMois(M);
    majTitres();
  } catch (er) {
    erreur(er);
  }
}
function idsChoisis(M) {
  return M.g
    .lignesChoisies()
    .map(r => M.ids[r])
    .filter(Boolean);
}
async function ouvrirPdfLigne(eid) {
  try {
    await svApi("POST", "action", { action: "ouvrir", ids: [eid] });
  } catch (er) {
    erreur(er);
  }
}
function menuMois(M, ev) {
  const ids = idsChoisis(M);
  const avecPdf = ids.filter(i => (M.lignes[i] || {}).fichier);
  ouvrirMenuContextuel(ev.clientX, ev.clientY, [
    { libelle: "Ouvrir le PDF de la facture", desactive: !avecPdf.length, action: () => avecPdf.slice(0, 3).forEach(ouvrirPdfLigne) },
    {
      libelle: "Relire le PDF (remplace les valeurs lues)",
      desactive: !avecPdf.length,
      action: async () => {
        if (
          !confirm(
            `Relire ${avecPdf.length} facture(s) ?\n\nLes valeurs lues dans le PDF (tiers, n°, dates, montants, nature…) remplacent celles de la ligne. Le pointage bancaire et les km sont conservés.`
          )
        )
          return;
        try {
          const r = await svApi("POST", "action", { action: "relire", ids: avecPdf });
          svStatut(r.message);
          await rechargerMois(M);
          majTitres();
        } catch (er) {
          erreur(er);
        }
      },
    },
    {
      libelle: "Reprendre les valeurs de la facture de DF artisan",
      aide: "Factures clients : montants, TVA, date, échéance… remplacés par ceux de la facture de DF artisan (même n°) ; les cases jaunes correspondantes disparaissent",
      desactive: !ids.some(i => {
        const e = M.lignes[i] || {};
        return e.numero && e.type_tiers !== "fournisseur" && e.origine !== "dfartisan";
      }),
      action: () => depuisDF({ ids }, M),
    },
    {
      libelle: "Marquer la ligne comme vérifiée",
      desactive: !ids.length,
      action: async () => {
        await svApi("POST", "action", { action: "verifier", ids });
        await rechargerMois(M);
        majTitres();
      },
    },
    {
      libelle: ids.length > 1 ? "Associer un même PDF à ces lignes…" : "Associer un PDF à cette ligne…",
      aide: "Plusieurs lignes sélectionnées (Ctrl + clic) : le même PDF pour toutes, par ex. une facture payée en plusieurs prélèvements",
      action: () => associerPdf(M, ids),
    },
    { libelle: "Fusionner les 2 lignes sélectionnées (même facture)", action: () => fusionnerLignes(M, ids) },
    {
      libelle: "Supprimer la ligne",
      danger: true,
      desactive: !ids.length,
      action: async () => {
        if (!confirm(`Supprimer ${ids.length} ligne(s) ?\n(le PDF n'est pas supprimé ; il ne sera pas réimporté)`)) return;
        await svApi("POST", "action", { action: "supprimer", ids });
        await rechargerMois(M);
        majTitres();
      },
    },
    {
      libelle: "Insérer la date du jour",
      raccourci: "Ctrl+;",
      desactive: COLS_MOIS[M.g.c][3] !== "date",
      action: () => M.g.o.dateDuJour(),
    },
    "-",
    ...M.g.menuStandard(),
  ]);
}
async function associerPdf(M, ids) {
  if (!ids.length) return;
  if (
    ids.length > 1 &&
    !confirm(
      `Associer le même PDF aux ${ids.length} lignes sélectionnées ?\n(ex. une facture payée en plusieurs prélèvements : une ligne par prélèvement)`
    )
  )
    return;
  try {
    let r = await svApi("POST", "associer-pdf", { eid: ids[0], eids: ids });
    if (r.annule) return;
    if (r.question) {
      const x = r.autre;
      const fus = confirm(
        `Ce PDF est déjà rattaché à une autre ligne : ${x.tiers} — ${montantFr(x.ttc)} € (${x.mois}).\n\nOK : c'est la même facture → fusionner (on garde les valeurs de la ligne choisie, l'autre ligne est supprimée).\nAnnuler : associer le PDF sans toucher à l'autre ligne.`
      );
      r = await svApi("POST", "associer-pdf", { eid: ids[0], chemin: r.chemin, fusionner: fus });
    }
    svStatut(r.message);
    await rechargerMois(M);
    majTitres();
  } catch (er) {
    erreur(er);
  }
}
async function fusionnerLignes(M, ids) {
  if (ids.length !== 2) {
    toast("Sélectionnez les 2 lignes de la même facture (Ctrl + clic sur la 2e ligne).", true);
    return;
  }
  const { garder, autre } = await svApi("POST", "fusion-infos", { ids });
  const nom = f => (f ? f.split(/[\\/]/).pop() : "");
  if (
    !confirm(
      `Garder les valeurs de : ${garder.tiers} — ${montantFr(garder.ttc)} € (${garder.fichier ? nom(garder.fichier) : "sans PDF"})\net y rattacher le PDF et le pointage de : ${autre.tiers} — ${montantFr(autre.ttc)} €${autre.fichier ? " (" + nom(autre.fichier) + ")" : ""} ?\n\nLa 2e ligne sera supprimée.`
    )
  )
    return;
  const r = await svApi("POST", "action", { action: "fusionner", ids: [garder.id, autre.id] });
  svStatut(r.message);
  await rechargerMois(M);
  majTitres();
  relancerRapprochementPlusTard([garder.id]);
}

/** aller à une ligne (recherche, détail) : exercice et mois de la ligne */
async function allerALigne(eid) {
  const r = await svApi("GET", "ligne/" + eid);
  const e = r.ligne;
  if (r.exercice && r.exercice !== SV.etat.exercice) {
    await svApi("POST", "exercice", { exercice: r.exercice });
    await aller("suivi", { onglet: e.mois });
  } else await montrerOnglet(e.mois);
  const M = SV.mois[e.mois];
  if (!M) return;
  const i = M.ids.indexOf(eid);
  if (i >= 0) {
    M.g.ar = i;
    M.g.ac = 0;
    M.g.choisir(i, M.g.cols.length - 2, true);
    M.g.voir(i, 0);
  }
}

/* ---------------- détail d'une valeur ---------------- */
async function fenetreDetail(k, mois) {
  const d = await svApi("GET", `detail?k=${k}${mois ? "&mois=" + mois : ""}`);
  const lignes = d.lignes || [];
  const t = lignes.length
    ? h(
        "table",
        { class: "resultats sv-detail" },
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            ["Date", "Tiers", "Nature", "Objet", "Sens", "HT", "TVA", "TTC"].map(x => h("th", {}, x))
          )
        ),
        h(
          "tbody",
          {},
          lignes.map(e =>
            h(
              "tr",
              {
                class: "cliquable",
                title: "Double-clic : aller à la ligne",
                ondblclick: () => {
                  fermerModale();
                  allerALigne(e.id);
                },
              },
              h("td", {}, dateFrIso(e.date_facture)),
              h("td", {}, e.tiers || ""),
              h("td", {}, e.nature || ""),
              h("td", {}, e.objet || ""),
              h("td", {}, e.sens || ""),
              h("td", { class: "prix" }, montantFr(e.ht)),
              h("td", { class: "prix" }, montantFr(e.tva)),
              h("td", { class: "prix" }, montantFr(e.ttc))
            )
          )
        )
      )
    : null;
  const men = d.mensuel || {};
  const saisis = [
    ["Salaire net saisi", "salaire_net"],
    ["Remboursement de TVA", "remb_tva"],
    ["Paiement de TVA à l'État", "paiement_tva"],
    ["Remboursement de l'apport", "remb_apport"],
  ]
    .filter(([, c]) => men[c])
    .map(([l, c]) => `${l} : ${montantFr(men[c])}`);
  ouvrirModale(
    "Détail : " + d.libelle,
    h(
      "div",
      { style: "max-width:820px" },
      h("h3", { style: "margin-top:0" }, d.titre),
      d.formule ? h("p", {}, "Formule : ", h("code", {}, d.formule)) : null,
      d.explication ? h("p", { class: "aide" }, d.explication) : null,
      mois && d.formule
        ? h("p", { class: "sous" }, `${lignes.length} ligne(s) du mois utilisée(s) — double-cliquez pour aller à la ligne :`)
        : null,
      t,
      saisis.length ? h("p", { class: "sous" }, "Valeurs saisies dans le mois : " + saisis.join(" ; ")) : null
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
    { largeur: "min(880px, 96vw)" }
  );
}

/* ---------------- synthèse annuelle ---------------- */
const SAISIES_SYN = ["remb_tva", "paiement_tva", "remb_apport", "salaire_net"];
async function ongletSynthese() {
  await chargerCommentaires();
  const R = await svApi("GET", "synthese");
  const syn = R.syn,
    cols = R.colonnes.map(c => c[1]);
  const fmt = (k, v) => (typeof v === "number" ? (k === "km" ? nombreFr(v) : montantFr(v)) : (v ?? ""));
  const lignesVal = [syn.moyenne, {}, ...syn.lignes, syn.total];
  const data = lignesVal.map((d, r) =>
    cols.map(k => {
      let v = fmt(k, d[k]);
      if (k === "ecart_reference" && typeof d[k] === "number" && Math.abs(d[k]) >= 0.005) v = (d[k] > 0 ? "▲ " : "▼ ") + v;
      return v;
    })
  );
  // « Moyenne à atteindre » : une case à saisir par colonne (bénéfice HT, CA HT, marge brute…)
  const objectifs = R.objectifs || { benefice_ht: R.moyenne_a_atteindre };
  for (const [k, v] of Object.entries(objectifs)) if (cols.includes(k)) data[1][cols.indexOf(k)] = fmt(k, v);
  const index = ["Moyenne", "Moyenne à atteindre", ...syn.lignes.map(l => l.nom), "Total"];
  const nl = syn.lignes.length;
  // (nouveau nom pour cet exercice et les suivants ; les exercices d'avant gardent le leur)
  const renommerColonne = async c => {
    const t = await demanderTexte(
      `Nouveau nom de la colonne, pour l'exercice ${R.exercice} et les suivants (vide : le nom d'origine) :`,
      R.colonnes[c][2]
    );
    if (t === null || t === undefined) return;
    try {
      await svApi("POST", "synthese/titre", { exercice: R.exercice, cle: cols[c], titre: t });
      ongletSynthese();
    } catch (er) {
      erreur(er);
    }
  };
  const typ = r => (r === 0 ? ["moyenne"] : r >= 2 && r < 2 + nl ? ["mois", syn.lignes[r - 2].mois] : r === 2 + nl ? ["total"] : [null]);
  const modifiable = (r, c) => r === 1 || (typ(r)[0] === "mois" && SAISIES_SYN.includes(cols[c]));
  // (moyenne comparée à la moyenne à atteindre : en vert si atteinte, en rouge sinon — colonnes où plus = mieux)
  const PLUS_MIEUX = ["ca_ht", "marge_brute", "benefice_ht", "ca_autoliquidation", "tresorerie"];
  const g = new Grille(
    R.colonnes.map(([, k, t]) => ({ cle: k, titre: t, largeur: k === "marge_brute" ? 150 : 100, type: "num", droite: true, somme: true })),
    {
      index,
      largeurIndex: 150,
      surlignerLigne: true,
      lectureSeule: (r, c) => !modifiable(r, c),
      // clic droit sur l'en-tête : renommer la colonne, puis le menu habituel des colonnes
      menuEntete: (c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          { libelle: "Renommer la colonne…", action: () => renommerColonne(c) },
          "-",
          ...g.menuColonne(c),
        ]),
      commentaires: optCommentaires((r, c) => {
        const [t, mois] = typ(r);
        const lig = r === 1 ? "objectif" : t === "mois" ? mois : t;
        return lig ? `s:${R.exercice}:${lig}:${cols[c]}` : null;
      }),
      style: (r, c) => {
        const k = cols[c],
          v = lignesVal[r][k],
          st = {};
        if (r === lignesVal.length - 1) st.bg = "#E8EEF7";
        else if (r === 0) st.bg = "#F4F6FA";
        else if (k === "marge_brute") st.bg = "#EAF5EA";
        if (modifiable(r, c) && (r === 1 || k !== "salaire_net")) st.bg = "#FFF8DC";
        if (r === 0 && PLUS_MIEUX.includes(k) && typeof objectifs[k] === "number" && typeof v === "number") {
          st.fg = v >= objectifs[k] ? "#006100" : "#9C0006";
          st.gras = true;
        }
        if (typeof v === "number" && Math.abs(v) >= 0.005) {
          if (k === "benefice_ht" && r >= 2) {
            st.bg = v > 0 ? "#C6EFCE" : "#FFC7CE";
            st.fg = v > 0 ? "#006100" : "#9C0006";
          } else if (k === "ecart_reference") st.fg = v > 0 ? "#00B050" : "#FF0000";
          else if (["tva_a_payer", "comptable", "banque", "prevoyance"].includes(k) && v < 0) {
            st.bg = "#C6EFCE";
            st.fg = "#006100";
          } else if (v < 0) st.fg = "#B42318";
        }
        return st;
      },
      surSelection: async () => {
        svSelection(g.stats());
        const [t] = typ(g.r);
        const k = cols[g.c];
        if (g.r === 1)
          return svStatut(
            "Moyenne à atteindre de cette colonne : tapez le montant (vide : aucune). La moyenne de la colonne passe en vert quand elle l'atteint, en rouge sinon (CA, marge, bénéfice, trésorerie)."
          );
        if (!t) return;
        try {
          let x = (await svApi("GET", `explication?k=${k}&ligne=${t}`)).texte;
          if (modifiable(g.r, g.c)) x = "Case à saisir (tapez le montant). " + x;
          svStatut(x);
        } catch (er) {
          /* */
        }
      },
      dblclic: (r, c) => {
        const [t, mois] = typ(r);
        if (modifiable(r, c)) return false;
        if (t) fenetreDetail(cols[c], t === "mois" ? mois : null);
        return true;
      },
      surModif: async ch => {
        for (const x of ch) {
          const [, mois] = typ(x.r);
          try {
            if (x.r === 1) await svApi("POST", "synthese/objectif", { cle: cols[x.c], valeur: x.nouveau });
            else await svApi("POST", "mensuel", { mois, cle: cols[x.c], valeur: x.nouveau });
          } catch (er) {
            svStatut(er.message, true);
          }
        }
        const pos = [g.r, g.c];
        await ongletSynthese();
        const G = SV.grilleSyn;
        if (G) G.choisir(pos[0], pos[1]);
      },
      menu: (r, c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          {
            libelle: "Détail de la valeur…",
            action: () => {
              const [t, mois] = typ(r);
              if (t) fenetreDetail(cols[c], t === "mois" ? mois : null);
            },
          },
          { libelle: "Renommer la colonne…", action: () => renommerColonne(c) },
          "-",
          ...g.menuStandard(),
        ]),
    }
  );
  SV.grilleSyn = g;
  largeursOnglet(g, "synthese");
  g.charger(data);
  const champ = (lib, cle, val) => {
    const i = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: montantFr(val), style: "width:120px" });
    const v0 = i.value;
    const ok = async () => {
      if (i.value === v0) return;
      await svApi("POST", "synthese/exercice", { exercice: R.exercice, champ: cle, valeur: i.value });
      ongletSynthese();
    };
    i.addEventListener("change", ok);
    i.addEventListener("keydown", e => {
      if (e.key === "Enter") ok();
    });
    return h("label", { class: "sv-saisie-haut" }, lib, i);
  };
  const t = syn.total;
  SV.corps.replaceChildren(
    h(
      "div",
      { class: "sv-plein" },
      h(
        "div",
        { class: "sv-titre-onglet" },
        h("h3", {}, "Synthèse annuelle " + R.exercice),
        champ("Trésorerie initiale :", "tresorerie_initiale", syn.tresorerie_initiale),
        champ("TVA restant de l'année précédente :", "tva_reliquat", R.tva_reliquat)
      ),
      h("div", { class: "sv-zone-grille" }, g.el),
      h(
        "div",
        { class: "sv-bas-syn" },
        `Bénéfice de l'entreprise (salaires retirés) : ${montantFr(syn.benefice_sans_salaire)} €      Marge brute de l'année : ${montantFr(t.marge_brute)} €      Salaires versés : ${montantFr(t.salaire_net)} €      Trésorerie fin de période : ${montantFr(t.tresorerie)} €      TVA restant à payer : ${montantFr(t.tva_a_payer)} €      Colonne « Écart » : comparaison avec ${syn.reference} (modifiable dans ⚙ Paramètres)`
      )
    )
  );
  g.el.focus();
}

/* ---------------- comparaison des années ---------------- */
// (mois dans l'ordre de l'exercice choisi)
const lignesComp = () => [
  "Marge brute",
  "% du CA",
  "CA HT",
  ...Array.from({ length: 12 }, (_, i) => MOIS_SV[((Number((SV.etat || {}).mois_debut_exercice) || 10) - 1 + i) % 12]).map(
    m => "Bénéfice " + m
  ),
  "Total bénéfices",
];
function degrade(v, mi, me, ma) {
  const rouge = [0xf8, 0x69, 0x6b],
    jaune = [0xff, 0xeb, 0x84],
    vert = [0x63, 0xbe, 0x7b];
  let a, b, t;
  if (v <= me) {
    a = rouge;
    b = jaune;
    t = me > mi ? (v - mi) / (me - mi) : 1;
  } else {
    a = jaune;
    b = vert;
    t = ma > me ? (v - me) / (ma - me) : 1;
  }
  return (
    "#" +
    [0, 1, 2]
      .map(i =>
        Math.round(a[i] + (b[i] - a[i]) * t)
          .toString(16)
          .padStart(2, "0")
      )
      .join("")
  );
}
async function ongletComparaison() {
  const R = await svApi("GET", "comparaison");
  const comp = R.comp,
    annees = Object.keys(comp).sort();
  const val = (d, i) => (i === 0 ? d.marge_brute : i === 1 ? d.pct_mb : i === 2 ? d.ca : i <= 14 ? d.benefice[i - 3] : d.total_benefice);
  const LIGNES_COMP = lignesComp();
  const data = LIGNES_COMP.map((_, i) =>
    annees.map(a => {
      const v = val(comp[a], i);
      return i === 1 ? (v === null || v === undefined ? "" : (v * 100).toFixed(1).replace(".", ",") + " %") : montantFr(v);
    })
  );
  const mbs = annees.map((a, c) => [comp[a].marge_brute || 0, c]);
  const meilleure = mbs.length ? mbs.reduce((x, y) => (y[0] > x[0] ? y : x))[1] : -1;
  const tots = annees.map((a, c) => [comp[a].total_benefice, c]).filter(x => x[0] !== null && x[0] !== undefined);
  const vals = tots.map(x => x[0]).sort((a, b) => a - b);
  const g = new Grille(
    annees.map(a => ({ cle: a, titre: a, largeur: 120, type: "num", somme: true })),
    {
      index: LIGNES_COMP,
      largeurIndex: 170,
      lectureSeule: (r, c) => r === 1 || r === 15 || annees[c] === R.exercice,
      style: (r, c) => {
        const st = {};
        const a = annees[c];
        if (r === 1 || r === 15) st.bg = "#F4F6FA";
        if (r === 0) st.bg = "#EAF5EA";
        if (a === R.exercice) st.bg = "#E8EEF7";
        if (r === 0 && c === meilleure) st.fg = "#1E7B34";
        if (r >= 3 && r <= 14) {
          const v = comp[a].benefice[r - 3];
          if (v !== null && v !== undefined) st.bg = v < -0.005 ? "#F8696B" : v > 0.005 ? "#63BE7B" : "#FFEB84";
        }
        if (r === 15 && tots.length > 1) {
          const v = comp[a].total_benefice;
          if (v !== null && v !== undefined) st.bg = degrade(v, vals[0], vals[Math.floor(vals.length / 2)], vals[vals.length - 1]);
        }
        return st;
      },
      surSelection: () => svSelection(g.stats()),
      surModif: async ch => {
        for (const x of ch) await svApi("POST", "historique", { annee: annees[x.c], ligne: x.r, valeur: x.nouveau });
        ongletComparaison();
      },
      menu: (r, c, ev) => ouvrirMenuContextuel(ev.clientX, ev.clientY, g.menuStandard()),
    }
  );
  largeursOnglet(g, "comparaison");
  g.charger(data);
  SV.corps.replaceChildren(
    h(
      "div",
      { class: "sv-plein" },
      h(
        "div",
        { class: "sv-titre-onglet" },
        h("h3", {}, "Comparaison avec les années précédentes"),
        h("span", { class: "espace" }),
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              if (
                !confirm(
                  `Enregistrer les chiffres de ${R.exercice} dans l'historique ?\nIls serviront de comparaison pour les années suivantes.\n(Vous pouvez le refaire plus tard pour mettre à jour.)`
                )
              )
                return;
              await svApi("POST", "cloturer", { exercice: R.exercice });
              ongletComparaison();
            },
          },
          "Enregistrer cet exercice dans l'historique"
        )
      ),
      h(
        "p",
        { class: "aide" },
        "La marge brute (CA − fourniture électrique) sert de « bénéfice » comparable d'une année à l'autre, car les cotisations et les salaires ont augmenté depuis les premières années. Les colonnes des années passées sont modifiables (cliquez et tapez). La colonne de l'exercice en cours est calculée automatiquement."
      ),
      h("div", { class: "sv-zone-grille" }, g.el)
    )
  );
  g.el.focus();
}

/* ---------------- banque ---------------- */
const ETATS_BQ = {
  valide: ["✔ Validé", VERT],
  auto_forte: ["✔ Auto", "#E3F5E3"],
  auto_moyenne: ["⚠ À vérifier", JAUNE],
  auto_faible: ["⚠ À vérifier", JAUNE],
  a_traiter: ["✖ À traiter", ROUGE_CLAIR],
  ignore: ["— Ignoré", GRIS],
};
const COLS_BQ = [
  ["etat", "État", 100, "ro"],
  ["date", "Date", 82, "date"],
  ["libelle", "Libellé (lu sur le relevé)", 330, "texte"],
  ["debit", "Débit", 84, "num"],
  ["credit", "Crédit", 84, "num"],
  ["liens", "Rapproché avec", 300, "ro"],
  ["explication", "Explication", 330, "ro"],
];
const BQ = { releve: "tous", filtre: "Tout", recherche: "", tri: [1, false] };
async function ongletBanque() {
  const R = await svApi("GET", "banque?releve=" + BQ.releve);
  if (BQ.releve !== "tous" && !R.releves.some(x => String(x.id) === String(BQ.releve))) {
    BQ.releve = "tous";
    return ongletBanque();
  }
  SV.etat.banque = R.compte;
  dessinerOnglets();
  const ordre = { a_traiter: 0, auto_faible: 1, auto_moyenne: 2, auto_forte: 3, valide: 4, ignore: 5 };
  let ops = R.operations;
  if (BQ.filtre === "À traiter") ops = ops.filter(o => o.etat === "a_traiter");
  else if (BQ.filtre === "À vérifier") ops = ops.filter(o => ["auto_moyenne", "auto_faible", "a_traiter"].includes(o.etat));
  else if (BQ.filtre === "Validé / auto") ops = ops.filter(o => ["valide", "auto_forte"].includes(o.etat));
  const rangee = o => [
    ETATS_BQ[o.etat][0],
    dateFrIso(o.date_op),
    o.libelle || "",
    o.sens === "débit" ? montantFr(o.montant) : "",
    o.sens === "crédit" ? montantFr(o.montant) : "",
    o.liens || "",
    o.explication || "",
  ];
  let lignes = ops.map(o => [o, rangee(o)]);
  const q = sansAccents(BQ.recherche).toLowerCase().trim();
  if (q)
    lignes = lignes.filter(([o, r]) =>
      sansAccents(r.join(" ") + " " + (o.montant ?? ""))
        .toLowerCase()
        .includes(q)
    );
  const [col, desc] = BQ.tri;
  const cle = ([o, r]) =>
    col === 0
      ? [ordre[o.etat] ?? 9, o.date_op || ""]
      : col === 1
        ? [o.date_op || "", o.id]
        : col === 3 || col === 4
          ? [o.sens !== (col === 3 ? "débit" : "crédit") ? 1 : 0, o.montant || 0]
          : [r[col].toLowerCase(), o.date_op || ""];
  const cmp = (a, b) => {
    const x = cle(a),
      y = cle(b);
    for (let i = 0; i < x.length; i++) {
      if (x[i] < y[i]) return -1;
      if (x[i] > y[i]) return 1;
    }
    return 0;
  };
  lignes.sort((a, b) => (desc ? -cmp(a, b) : cmp(a, b)));
  if ((col === 3 || col === 4) && desc) {
    const s = col === 3 ? "débit" : "crédit";
    lignes.sort((a, b) => (a[0].sens !== s) - (b[0].sens !== s));
  }
  const liste = lignes.map(x => x[0]);
  BQ.ops = liste;
  const g = new Grille(
    COLS_BQ.map(([cle, titre, largeur, type]) => ({
      cle,
      titre: titre + (COLS_BQ[col][0] === cle ? (desc ? " ▼" : " ▲") : ""),
      largeur,
      type,
    })),
    {
      index: true,
      largeurIndex: 42,
      entete: c => {
        BQ.tri = BQ.tri[0] === c ? [c, !BQ.tri[1]] : [c, false];
        ongletBanque();
      },
      style: (r, c) => {
        const o = liste[r];
        if (!o) return null;
        if (c === 0) return { bg: ETATS_BQ[o.etat][1] };
        if ((c === 3 || c === 4) && o.doute) return { bg: JAUNE, note: o.doute };
        return null;
      },
      surSelection: () => {
        svSelection(g.stats());
        const o = liste[g.r];
        if (o) svStatut(o.explication || "");
      },
      dblclic: r => {
        if (liste[r]) {
          dialogueFactures(liste[r]);
          return true;
        }
        return false;
      },
      surModif: async ch => {
        for (const x of ch) {
          const o = liste[x.r];
          if (!o) continue;
          try {
            await svApi("POST", "banque/modifier", {
              id: o.id,
              col: COLS_BQ[x.c][0],
              valeur: x.nouveau,
              autre: g.valeur(x.r, x.c === 3 ? 4 : 3),
            });
          } catch (er) {
            svStatut(er.message, true);
          }
        }
        apresBanque();
      },
      menu: (r, c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          { libelle: "Valider", action: () => actionBq("valider") },
          { libelle: "Choisir les factures…", action: () => choisirBq() },
          { libelle: "Créer une ligne…", action: () => creerBq() },
          { libelle: "Salaire, TVA (sans facture)…", action: () => salaireBq() },
          { libelle: "Ignorer", action: () => actionBq("ignorer") },
          { libelle: "Défaire le rapprochement", action: () => actionBq("annuler") },
          "-",
          {
            libelle: "Ouvrir le relevé de cette opération",
            desactive: !(liste[r] && liste[r].releve_id),
            action: () => svApi("POST", "banque/action", { action: "ouvrir_releve", ids: [liste[r].releve_id] }).catch(erreur),
          },
          {
            libelle: "Afficher seulement ce relevé",
            desactive: !(liste[r] && liste[r].releve_id) || String(BQ.releve) === String(liste[r] && liste[r].releve_id),
            action: () => {
              BQ.releve = liste[r].releve_id;
              ongletBanque();
            },
          },
          "-",
          ...g.menuStandard(),
        ]),
    }
  );
  g.charger(lignes.map(x => x[1]));
  BQ.g = g;
  largeursOnglet(g, "banque");
  const sel = () =>
    g
      .lignesChoisies()
      .map(r => liste[r])
      .filter(Boolean);
  const actionBq = async a => {
    const s = sel();
    if (!s.length) return;
    await svApi("POST", "banque/action", { action: a, ids: s.map(o => o.id) });
    apresBanque();
  };
  const choisirBq = () => {
    const s = sel();
    if (!s.length) return;
    if (s.length > 1 && new Set(s.map(o => o.sens)).size > 1) {
      toast("Sélectionnez des opérations du même sens (toutes au débit ou toutes au crédit).", true);
      return;
    }
    dialogueFactures(s.length === 1 ? s[0] : s);
  };
  const creerBq = () => {
    const s = sel();
    if (s.length !== 1) return;
    dialogueCreer(s[0]);
  };
  const salaireBq = async () => {
    const s = sel();
    if (!s.length) return;
    const m = await svApi("GET", "banque/motif/" + s[0].id);
    const credit = s[0].sens === "crédit";
    const types = credit
      ? [
          ["remb_tva", "Remboursement de TVA par l'État"],
          ["salaire", "Salaire (virement du compte personnel)"],
        ]
      : [
          ["salaire", "Salaire (virement vers mon compte personnel)"],
          ["paiement_tva", "Paiement de TVA à l'État (impots.gouv)"],
          ["remb_tva", "Remboursement de TVA par l'État"],
        ];
    const choix = h(
      "select",
      {},
      types.map(([k, l]) =>
        h(
          "option",
          {
            value: k,
            selected: /tva|dgfip|impot|sie\b/i.test(s[0].libelle || "") ? k === (credit ? "remb_tva" : "paiement_tva") : k === "salaire",
          },
          l
        )
      )
    );
    const regle = h("input", { type: "checkbox", checked: true }),
      motif = h("input", { type: "text", value: m.motif || "", style: "width:330px" });
    ouvrirModale(
      "Opération sans facture",
      h(
        "div",
        {},
        h(
          "p",
          { style: "margin-top:0" },
          `${s.length} opération(s) : leur montant va dans la valeur du mois choisie (comme si vous l'aviez saisie dans « Valeurs saisies à la main »). Aucune ligne de facture n'est créée.`
        ),
        h("label", { class: "champ" }, h("span", {}, "C'est :"), choix),
        h("label", { class: "case", style: "margin-top:8px" }, regle, "Faire automatiquement la même chose pour les libellés contenant :"),
        motif
      ),
      [
        h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
        h(
          "button",
          {
            class: "btn principal",
            onclick: async () => {
              try {
                const r = await svApi("POST", "banque/action", {
                  action: "valeur_mois",
                  type: choix.value,
                  ids: s.map(o => o.id),
                  regle: regle.checked,
                  motif: motif.value,
                });
                fermerModale();
                await apresBanque();
                svStatut(r.message);
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Valider"
        ),
      ],
      { largeur: "min(600px, 94vw)" }
    );
  };
  // relevés
  const tr = (x, lib) =>
    h(
      "tr",
      {
        class: "cliquable" + (String(x.id) === String(BQ.releve) ? " sel" : "") + (x.id === "tous" ? "" : x.ecart ? " sv-ecart" : " sv-ok"),
        onclick: () => {
          BQ.releve = x.id;
          ongletBanque();
        },
      },
      h("td", {}, x.date_arrete ? dateFrIso(x.date_arrete) : ""),
      h("td", {}, lib || x.controle),
      h("td", {}, x.fichier || "")
    );
  // liste des relevés : recherche, « seulement les écarts », tri par colonne, hauteur réglable (gardée)
  BQ.rechRel = BQ.rechRel || "";
  BQ.triRel = BQ.triRel || { col: "date_arrete", sens: 1 };
  const corpsRel = h("tbody");
  const titresRel = [
    ["date_arrete", "Arrêté au", "width:90px"],
    ["controle", "Contrôle des totaux", ""],
    ["fichier", "Fichier", ""],
  ];
  const thRel = titresRel.map(([k, lib, st]) =>
    h(
      "th",
      {
        style: (st ? st + ";" : "") + "cursor:pointer",
        title: "Trier",
        onclick: () => {
          BQ.triRel = { col: k, sens: BQ.triRel.col === k ? -BQ.triRel.sens : 1 };
          dessinerRel();
        },
      },
      lib
    )
  );
  const dessinerRel = () => {
    const q = sansAccents(BQ.rechRel || "")
      .toLowerCase()
      .trim();
    let l = R.releves.filter(
      x =>
        (!BQ.ecartsRel || x.ecart) &&
        (!q ||
          sansAccents([dateFrIso(x.date_arrete || ""), x.date_arrete, x.controle, x.fichier].join(" "))
            .toLowerCase()
            .includes(q))
    );
    const k = BQ.triRel.col;
    l = l.slice().sort((a, b) => BQ.triRel.sens * String(a[k] || "").localeCompare(String(b[k] || ""), "fr", { numeric: true }));
    thRel.forEach((t, i) => {
      t.textContent = titresRel[i][1] + (titresRel[i][0] === k ? (BQ.triRel.sens > 0 ? " ▲" : " ▼") : "");
    });
    corpsRel.replaceChildren(
      tr(
        { id: "tous" },
        `Toutes les opérations (${R.releves.length} relevé(s)${R.releves.filter(x => x.ecart).length ? ", dont " + R.releves.filter(x => x.ecart).length + " à vérifier" : ""})`
      ),
      ...l.map(x => tr(x))
    );
    const choisi = corpsRel.querySelector("tr.sel");
    if (choisi) setTimeout(() => choisi.scrollIntoView({ block: "nearest" }));
  };
  const rechRel = h("input", {
    type: "text",
    value: BQ.rechRel,
    placeholder: "Rechercher un relevé (date, fichier, contrôle)…",
    style: "width:280px",
  });
  rechRel.addEventListener("input", () => {
    BQ.rechRel = rechRel.value;
    dessinerRel();
  });
  const ecartsRel = h("input", { type: "checkbox", checked: !!BQ.ecartsRel });
  ecartsRel.addEventListener("change", () => {
    BQ.ecartsRel = ecartsRel.checked;
    dessinerRel();
  });
  let hautRel = 150;
  try {
    hautRel = Math.max(60, parseInt(localStorage.getItem("dfa_haut_releves") || "150", 10) || 150);
  } catch (e) {
    /* */
  }
  const boiteRel = h(
    "div",
    { class: "sv-releves", style: `height:${hautRel}px`, title: "Tirez le coin en bas à droite pour agrandir la liste" },
    h("table", { class: "resultats" }, h("thead", {}, h("tr", {}, thRel)), corpsRel)
  );
  boiteRel.addEventListener("mouseup", () => {
    try {
      localStorage.setItem("dfa_haut_releves", String(boiteRel.offsetHeight));
    } catch (e) {
      /* */
    }
  });
  const releves = h(
    "div",
    {},
    h(
      "div",
      { style: "display:flex;gap:10px;align-items:center;margin:4px 0" },
      rechRel,
      h("label", { class: "case" }, ecartsRel, "Seulement les relevés à vérifier (écart, totaux non trouvés)"),
      h("span", { class: "sous" }, "Clic sur un titre pour trier ; coin en bas à droite pour agrandir.")
    ),
    boiteRel
  );
  dessinerRel();
  const filtre = h(
    "select",
    {},
    ["Tout", "À traiter", "À vérifier", "Validé / auto"].map(x => h("option", { value: x, selected: x === BQ.filtre }, x))
  );
  filtre.addEventListener("change", () => {
    BQ.filtre = filtre.value;
    ongletBanque();
  });
  // même case de recherche d'un dessin à l'autre : les lettres tapées pendant le rechargement ne sont plus perdues
  const avaitFocus = BQ.rechEl && document.activeElement === BQ.rechEl;
  const pos = avaitFocus ? [BQ.rechEl.selectionStart, BQ.rechEl.selectionEnd] : null;
  if (!BQ.rechEl) {
    const el = (BQ.rechEl = h("input", { type: "text", class: "sv-rech-bq", style: "width:280px" }));
    el.addEventListener(
      "input",
      debounce(() => {
        if (el.value !== BQ.recherche) {
          BQ.recherche = el.value;
          ongletBanque();
        }
      }, 300)
    );
  }
  const rech = BQ.rechEl;
  if (!avaitFocus && rech.value !== BQ.recherche) rech.value = BQ.recherche || "";
  SV.corps.replaceChildren(
    h(
      "div",
      { class: "sv-plein" },
      h(
        "div",
        { class: "sv-titre-onglet" },
        h("h3", {}, "Relevés importés"),
        h(
          "button",
          {
            class: "btn",
            title: "Relevé PDF ou export Excel/CSV des opérations : les opérations sont lues puis rapprochées des factures.",
            onclick: importerBanque,
          },
          "Importer un fichier de la banque (Excel ou PDF)…"
        ),
        h("span", { class: "espace" }),
        h(
          "button",
          {
            class: "btn",
            disabled: BQ.releve === "tous",
            onclick: async () => {
              if (
                !confirm(
                  "Retirer ce relevé et défaire ses rapprochements ?\n(Le PDF n'est pas supprimé ; il sera relu à la prochaine analyse du dossier.)"
                )
              )
                return;
              await svApi("POST", "banque/action", { action: "retirer_releve", ids: [BQ.releve] });
              BQ.releve = "tous";
              apresBanque();
            },
          },
          "Retirer ce relevé"
        ),
        h(
          "button",
          {
            class: "btn",
            disabled: BQ.releve === "tous",
            onclick: () => svApi("POST", "banque/action", { action: "ouvrir_releve", ids: [BQ.releve] }).catch(erreur),
          },
          "Ouvrir le fichier"
        ),
        h(
          "button",
          {
            class: "btn",
            disabled: BQ.releve === "tous",
            title:
              "Indiquer le total des débits et des crédits imprimés sur le relevé (quand ils n'ont pas été lus) : le logiciel vérifie qu'aucune opération ne manque.",
            onclick: () => totauxReleve(R.releves.find(x => String(x.id) === String(BQ.releve))),
          },
          "Saisir les totaux…"
        )
      ),
      releves,
      h(
        "div",
        { class: "sv-titre-onglet" },
        h(
          "button",
          {
            class: "btn",
            title: "Accepter le rapprochement proposé pour les opérations sélectionnées (elles passent en « pointé »).",
            onclick: () => actionBq("valider"),
          },
          "✔ Valider"
        ),
        h(
          "button",
          {
            class: "btn",
            title: "Relier à la main l'opération sélectionnée à une ou plusieurs factures (Ctrl+clic pour plusieurs).",
            onclick: choisirBq,
          },
          "Choisir les factures…"
        ),
        h(
          "button",
          {
            class: "btn",
            title:
              "Créer dans le tableau du mois une ligne pour cette opération (frais bancaires, prélèvement sans facture…), avec une règle pour les prochaines fois si besoin.",
            onclick: creerBq,
          },
          "Créer une ligne…"
        ),
        h(
          "button",
          {
            class: "btn",
            title:
              "Opération sans facture comptée dans une valeur du mois : salaire (virement vers votre compte personnel), paiement ou remboursement de TVA ; avec une règle pour les prochains relevés.",
            onclick: salaireBq,
          },
          "Salaire, TVA…"
        ),
        h(
          "button",
          {
            class: "btn",
            title: "L'opération ne correspond à aucune facture (virement entre vos comptes…) : elle n'est plus proposée.",
            onclick: () => actionBq("ignorer"),
          },
          "Ignorer"
        ),
        h(
          "button",
          {
            class: "btn",
            title: "Annuler le rapprochement, la ligne créée ou l'« ignorer » des opérations sélectionnées.",
            onclick: () => actionBq("annuler"),
          },
          "Défaire"
        ),
        h("span", { class: "espace" }),
        h("span", {}, "Afficher :"),
        filtre,
        h(
          "button",
          {
            class: "btn",
            title: "Recherche à nouveau, pour les opérations non pointées, les factures qui correspondent (montant, nom, date).",
            onclick: async () => {
              const r = await svApi("POST", "banque/action", { action: "relancer" });
              await apresBanque();
              svStatut(r.message);
            },
          },
          "Relancer le rapprochement automatique"
        )
      ),
      h(
        "div",
        { class: "sv-titre-onglet" },
        h("span", {}, "Rechercher :"),
        rech,
        h(
          "button",
          {
            class: "btn petit",
            onclick: () => {
              BQ.recherche = "";
              ongletBanque();
            },
          },
          "✕"
        ),
        h("span", { class: "sous" }, "(libellé, montant, tiers rapproché… — cliquez sur un en-tête de colonne pour trier)")
      ),
      h("div", { class: "sv-zone-grille" }, g.el),
      h(
        "p",
        { class: "aide", style: "margin:4px 0 0" },
        "Les montants et libellés sont lus sur le relevé scanné : vous pouvez corriger la date, le libellé, le débit ou le crédit directement dans le tableau. Double-clic sur une ligne pour choisir les factures."
      )
    )
  );
  if (avaitFocus) {
    rech.focus();
    try {
      rech.setSelectionRange(pos[0], pos[1]);
    } catch (e) {}
  } else g.el.focus();
}
async function apresBanque() {
  const pos = BQ.g ? [BQ.g.r, BQ.g.c] : [0, 0];
  await ongletBanque();
  if (BQ.g) BQ.g.choisir(Math.min(pos[0], Math.max(BQ.g.data.length - 1, 0)), pos[1]);
  majTitres();
}
async function importerBanque() {
  const c = await svApi("POST", "choisir", { sorte: "banque" });
  if (!c.chemin) return;
  svStatut("Lecture du fichier de la banque…");
  try {
    const r = await svApi("POST", "banque/importer", { chemin: c.chemin });
    if (r.importe) await apresBanque();
    ouvrirModale("Import du fichier de la banque", h("div", { style: "white-space:pre-wrap;max-width:600px" }, r.message), [
      h("button", { class: "btn principal", onclick: fermerModale }, "OK"),
    ]);
    svStatut("");
  } catch (er) {
    erreur(er);
  }
}
async function dialogueFactures(opOuListe) {
  // plusieurs opérations (ex. petits prélèvements pour une seule facture) : comparées ensemble au total des factures choisies
  const ops = Array.isArray(opOuListe) ? opOuListe : [opOuListe];
  const op =
    ops.length === 1
      ? ops[0]
      : Object.assign({}, ops[0], {
          montant: Math.round(ops.reduce((t, o) => t + (o.montant || 0), 0) * 100) / 100,
          libelle: `${ops.length} opérations`,
          date_op: ops[0].date_op,
        });
  let tous = false,
    filtre = "",
    donnees = null,
    typeVu = op.sens === "crédit" ? "client" : "fournisseur";
  const choisis = new Set();
  const corps = h("tbody"),
    lbl = h("b"),
    aide = h("div", { class: "sous", style: "color:#9A6700" });
  const champ = h("input", { type: "text", style: "width:260px" });
  const cb = h("input", { type: "checkbox" });
  const total = () => {
    let tot = 0,
      ht = 0,
      manq = 0,
      dout = 0;
    for (const e of donnees.factures)
      if (choisis.has(e.id)) {
        if (e.ttc === null || e.ttc === undefined) manq++;
        tot += e._valeur;
        ht += (e.ht || 0) * (e._valeur >= 0 ? 1 : -1);
        if (e._doute) dout++;
      }
    const mt = op.montant || 0,
      ecart = Math.round((mt - tot) * 100) / 100;
    lbl.textContent = `Sélection TTC : ${montantFr(tot, "0,00")} €   —   opération : ${montantFr(mt)} €   —   écart : ${montantFr(ecart, "0,00")} €`;
    lbl.style.color = Math.abs(ecart) < 0.01 ? "#1E7B34" : "#B42318";
    const a = [];
    if (manq) a.push(`${manq} facture(s) sans montant TTC`);
    if (dout) a.push(`${dout} facture(s) aux montants douteux`);
    if (Math.abs(ecart) >= 0.01 && Math.abs(mt - ht) < 0.01 && ht)
      a.push("l'opération correspond au total HT : la TVA de certaines factures est sans doute manquante — « Corriger les montants… »");
    for (const t of [20, 10, 5.5])
      if (Math.abs(ecart) >= 0.01 && tot && Math.abs(mt - tot * (1 + t / 100)) < 0.05) {
        a.push(
          `l'opération = total sélectionné + ${String(t).replace(".", ",")} % : la TVA de ces factures est sans doute manquante — « Corriger les montants… »`
        );
        break;
      }
    aide.textContent = a.length ? "⚠ " + a.join(" ; ") : "";
    return tot;
  };
  let dernier = null;
  const tri = { col: null, sens: 1 };
  const titres = [
    [null, "⚠"],
    ["date_facture", "Date fact."],
    ["tiers", "Tiers"],
    ["numero", "N°"],
    ["objet", "Objet"],
    ["ht", "HT"],
    ["taux", "TVA %"],
    ["_valeur", "TTC"],
    ["date_paiement", "Payée le"],
    ["mode_paiement", "Règlement"],
  ];
  const entetes = titres.map(([k, lib]) =>
    h(
      "th",
      k
        ? {
            class: "triable",
            style: "cursor:pointer",
            title: "Trier (un clic : croissant, deux : décroissant, trois : ordre proposé)",
            onclick: () => {
              if (tri.col !== k) {
                tri.col = k;
                tri.sens = 1;
              } else if (tri.sens > 0) tri.sens = -1;
              else tri.col = null;
              dernier = -1;
              remplir();
            },
          }
        : {},
      lib
    )
  );
  const remplir = async () => {
    donnees = await svApi("GET", `banque/factures/${op.id}?tous=${tous ? 1 : 0}&filtre=${encodeURIComponent(filtre)}`);
    if (typeVu !== "tous")
      donnees.factures = donnees.factures.filter(
        e => (e.type_tiers || (e.sens === "crédit" ? "client" : "fournisseur")) === typeVu || choisis.has(e.id)
      );
    if (tri.col) {
      // tri par colonne (clic sur le titre) ; sinon l'ordre proposé (nom proche, montant égal, date)
      const v = e => {
        const x = e[tri.col];
        return x === null || x === undefined ? "" : x;
      };
      donnees.factures.sort((a, b) => {
        const x = v(a),
          y = v(b);
        const c = typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "fr", { numeric: true });
        return tri.sens * c;
      });
    }
    titres.forEach(([k, lib], j) => {
      entetes[j].textContent = lib + (tri.col && tri.col === k ? (tri.sens > 0 ? " ▲" : " ▼") : "");
    });
    if (dernier === null) donnees.deja.forEach(i => choisis.add(i));
    corps.replaceChildren(
      ...donnees.factures.map((e, i) => {
        const tr = h(
          "tr",
          { class: "cliquable" + (choisis.has(e.id) ? " sel" : "") + (e._doute ? " sv-doute" : "") },
          h("td", {}, e._doute ? "⚠" : ""),
          h("td", {}, dateFrIso(e.date_facture)),
          h("td", {}, e.tiers || ""),
          h("td", {}, e.numero || ""),
          h("td", {}, e.objet || ""),
          h("td", { class: "prix" }, montantFr(e.ht)),
          h("td", { class: "prix" }, e.taux === null || e.taux === undefined ? "" : nombreFr(e.taux)),
          h(
            "td",
            { class: "prix" },
            e.ttc === null || e.ttc === undefined ? "manquant" : montantFr(e._valeur) + (e._valeur < 0 ? "  (avoir)" : "")
          ),
          h("td", {}, dateFrIso(e.date_paiement)),
          h("td", {}, e.mode_paiement || "")
        );
        tr.addEventListener("mousedown", ev => {
          ev.preventDefault();
          if (ev.shiftKey && dernier !== null) {
            const [a, b] = [Math.min(dernier, i), Math.max(dernier, i)];
            if (!ev.ctrlKey) choisis.clear();
            donnees.factures.slice(a, b + 1).forEach(x => choisis.add(x.id));
          } else if (ev.ctrlKey || ev.metaKey) {
            choisis.has(e.id) ? choisis.delete(e.id) : choisis.add(e.id);
            dernier = i;
          } else {
            choisis.clear();
            choisis.add(e.id);
            dernier = i;
          }
          [...corps.children].forEach((t, j) => t.classList.toggle("sel", choisis.has(donnees.factures[j].id)));
          total();
        });
        tr.addEventListener("dblclick", () => {
          choisis.clear();
          choisis.add(e.id);
          ok();
        });
        return tr;
      })
    );
    if (dernier === null) dernier = -1;
    total();
  };
  const ok = async () => {
    const ids = [...choisis];
    if (!ids.length) return;
    const tot = total();
    let inverser = false;
    // factures toutes de l'autre sens (ex. factures clients sur une opération lue au débit) : l'opération est sans doute mal lue
    const choix = donnees.factures.filter(e => choisis.has(e.id));
    if (choix.length && choix.every(e => (e.sens || "") && e.sens !== op.sens) && Math.abs(-tot - (op.montant || 0)) < 0.01) {
      const vers = op.sens === "débit" ? "crédit (entrée d'argent)" : "débit (sortie d'argent)";
      if (
        !confirm(
          `L'opération est au ${op.sens}, mais ${choix.length > 1 ? "les factures choisies sont" : "la facture choisie est"} au ${op.sens === "débit" ? "crédit" : "débit"}, du même montant.\n\nL'opération a sans doute été lue dans le mauvais sens : la passer au ${vers} et la rapprocher ?`
        )
      )
        return;
      inverser = true;
    } else if (
      Math.abs(tot - (op.montant || 0)) > 0.01 &&
      !confirm("Le total des factures ne correspond pas au montant de l'opération.\nRapprocher quand même ?")
    )
      return;
    try {
      await svApi("POST", "banque/lier", { id: op.id, ops: ops.map(o => o.id), ids, inverser_sens: inverser });
      fermerModale();
      apresBanque();
      if (inverser) svStatut("Opération passée au " + (op.sens === "débit" ? "crédit" : "débit") + " et rapprochée");
    } catch (er) {
      erreur(er);
    }
  };
  champ.addEventListener(
    "input",
    debounce(() => {
      filtre = champ.value;
      remplir();
    }, 200)
  );
  cb.addEventListener("change", () => {
    tous = cb.checked;
    remplir();
  });
  const un = () => {
    const ids = [...choisis];
    if (ids.length !== 1) {
      toast("Sélectionnez une seule facture.", true);
      return null;
    }
    return donnees.factures.find(e => e.id === ids[0]);
  };
  ouvrirModale(
    ops.length > 1 ? `Choisir les factures correspondant aux ${ops.length} opérations` : "Choisir les factures correspondant à l'opération",
    h(
      "div",
      {},
      h(
        "p",
        { style: "margin-top:0" },
        h("b", {}, `${dateFrIso(op.date_op)}   ${op.libelle || ""}   —   ${op.sens} ${montantFr(op.montant)} €`)
      ),
      h(
        "div",
        { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" },
        "Filtrer :",
        champ,
        (() => {
          const sl = h(
            "select",
            {},
            [
              ["client", "Factures clients"],
              ["fournisseur", "Factures fournisseurs"],
              ["tous", "Clients et fournisseurs"],
            ].map(([k, l]) => h("option", { value: k, selected: typeVu === k }, l))
          );
          sl.addEventListener("change", () => {
            typeVu = sl.value;
            remplir();
          });
          return sl;
        })(),
        h("label", { class: "case" }, cb, "Afficher aussi les factures déjà payées ou pointées")
      ),
      h("p", { style: "margin:6px 0 2px" }, lbl),
      aide,
      h(
        "p",
        { class: "sous", style: "margin:4px 0" },
        op.sens === "crédit"
          ? "Opération au crédit (argent reçu) : factures clients (et avoirs fournisseurs). Les factures déjà payées — par exemple réglées dans DF artisan — sont cachées : cochez la case pour les voir. Une recherche tapée dans « Filtrer » cherche dans toutes les lignes."
          : "Opération au débit (argent sorti) : factures fournisseurs (et avoirs clients). Les factures déjà payées ou pointées sont cachées : cochez la case pour les voir. Une recherche tapée dans « Filtrer » cherche dans toutes les lignes."
      ),
      h("div", { class: "sv-liste-fact" }, h("table", { class: "resultats" }, h("thead", {}, h("tr", {}, entetes)), corps)),
      h(
        "div",
        { style: "display:flex;gap:8px;align-items:center;margin-top:6px" },
        h(
          "button",
          {
            class: "btn",
            onclick: () =>
              [...choisis].slice(0, 3).forEach(i => {
                const e = donnees.factures.find(x => x.id === i);
                if (e && e.fichier) ouvrirPdfLigne(i);
              }),
          },
          "Ouvrir le PDF"
        ),
        h(
          "button",
          {
            class: "btn",
            title:
              "Choisir le PDF dans l'explorateur et l'associer aux lignes cochées (ex. une facture payée en plusieurs prélèvements : une ligne par prélèvement, même PDF)",
            onclick: async () => {
              const ids = [...choisis];
              if (!ids.length) {
                toast("Cochez d'abord la ou les lignes.", true);
                return;
              }
              try {
                const r = await svApi("POST", "associer-pdf", { eid: ids[0], eids: ids, fusionner: false });
                if (!r.annule) {
                  svStatut(r.message);
                  toast(r.message);
                  remplir();
                }
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Associer un PDF…"
        ),
        h(
          "button",
          {
            class: "btn",
            onclick: () => {
              const e = un();
              if (e) dialogueMontants(e, remplir);
            },
          },
          "Corriger les montants…"
        ),
        h(
          "span",
          { class: "sous" },
          "Lignes jaunes : montants lus avec un doute (TVA manquante, TTC calculé…). Le total additionne les TTC."
        )
      ),
      h(
        "p",
        { class: "sous" },
        "Ctrl+clic pour sélectionner plusieurs factures (achats Amazon groupés, prélèvement Sonépar, remise de chèques…)."
      )
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Annuler"), h("button", { class: "btn principal", onclick: ok }, "Rapprocher")],
    { largeur: "min(1060px, 97vw)" }
  );
  await remplir();
}
function dialogueMontants(e, apres) {
  const ht = h("input", {
    type: "text",
    class: "nombre",
    value: e.ht === null || e.ht === undefined ? "" : montantFr(e.ht),
    style: "width:120px",
  });
  const taux = h("input", {
    type: "text",
    class: "nombre",
    value: e.taux === null || e.taux === undefined ? "" : nombreFr(e.taux),
    style: "width:120px",
  });
  const ttc = h("input", {
    type: "text",
    class: "nombre",
    value: e.ttc === null || e.ttc === undefined ? "" : montantFr(e.ttc),
    style: "width:120px",
  });
  const calc = () => {
    const a = lireNombreFr(ht.value),
      t = lireNombreFr(taux.value);
    if (a !== null && t !== null) ttc.value = montantFr(Math.round(a * (1 + t / 100) * 100) / 100);
  };
  ht.addEventListener("input", calc);
  taux.addEventListener("input", calc);
  ouvrirModale(
    "Corriger les montants",
    h(
      "div",
      {},
      h("p", { style: "margin-top:0" }, h("b", {}, `${e.tiers || ""} — ${e.numero || ""} — ${dateFrIso(e.date_facture)}`)),
      h("label", { class: "champ" }, h("span", {}, "Montant HT"), ht),
      h("label", { class: "champ" }, h("span", {}, "Taux de TVA (%)"), taux),
      h("label", { class: "champ" }, h("span", {}, "Montant TTC"), ttc),
      h("p", { class: "aide" }, "Le TTC se recalcule depuis le HT et le taux ; vous pouvez aussi le taper directement.")
    ),
    [
      h("button", { class: "btn", disabled: !e.fichier, onclick: () => ouvrirPdfLigne(e.id) }, "Ouvrir le PDF"),
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              await svApi("POST", "montants", { eid: e.id, ht: ht.value, taux: taux.value, ttc: ttc.value });
              fermerModale();
              apres && apres();
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Enregistrer"
      ),
    ]
  );
}
async function dialogueCreer(op) {
  const m = await svApi("GET", "banque/motif/" + op.id);
  const dl = (id, vals) =>
    h(
      "datalist",
      { id },
      vals.map(v => h("option", { value: v }))
    );
  const tiers = h("input", { type: "text", list: "sv-dl-tiers", style: "width:330px" }),
    nature = h("input", { type: "text", list: "sv-dl-nat", style: "width:330px" });
  const objet = h("input", { type: "text", style: "width:330px" }),
    taux = h("input", { type: "text", class: "nombre", value: "0", style: "width:80px" });
  const regle = h("input", { type: "checkbox", checked: true }),
    motif = h("input", { type: "text", value: m.motif || "", style: "width:330px" });
  ouvrirModale(
    "Créer une ligne depuis le relevé",
    h(
      "div",
      {},
      dl("sv-dl-tiers", m.tiers),
      dl("sv-dl-nat", m.natures),
      h("p", { style: "margin-top:0" }, h("b", {}, `${dateFrIso(op.date_op)}  ${op.libelle || ""}  —  ${montantFr(op.montant)} €`)),
      h("label", { class: "champ" }, h("span", {}, "Tiers"), tiers),
      h("label", { class: "champ" }, h("span", {}, "Nature"), nature),
      h("label", { class: "champ" }, h("span", {}, "Objet"), objet),
      h("label", { class: "champ" }, h("span", {}, "Taux de TVA (%)"), taux),
      h("label", { class: "case", style: "margin-top:10px" }, regle, "Faire automatiquement la même chose pour les libellés contenant :"),
      motif
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              await svApi("POST", "banque/creer", {
                id: op.id,
                tiers: tiers.value,
                nature: nature.value,
                objet: objet.value,
                taux: taux.value,
                regle: regle.checked,
                motif: motif.value,
              });
              fermerModale();
              apresBanque();
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Créer"
      ),
    ]
  );
}

/* ---------------- listes ---------------- */
const COLS_REC = [
  ["tiers", "Tiers", 150],
  ["nature", "Nature", 140],
  ["objet", "Objet", 140],
  ["sens", "Débit/crédit", 80],
  ["ht", "Montant HT", 85],
  ["taux", "Taux TVA", 65],
  ["jour", "Jour", 45],
  ["creer", "Créer la ligne chaque mois", 110],
  ["debut", "À partir de (AAAA-MM)", 115],
  ["fin", "Jusqu'à (AAAA-MM)", 105],
];
async function ongletListes() {
  const L = await svApi("GET", "listes");
  const ta = vals => {
    const t = h("textarea", { rows: 12, style: "width:100%;font:inherit" });
    t.value = vals.join("\n");
    return t;
  };
  const tNat = ta(L.natures),
    tFou = ta(L.fournisseurs);
  const gR = new Grille(
    [
      ["motif", "Libellé contient", 170],
      ["tiers", "Tiers", 140],
      ["nature", "Nature", 150],
      ["objet", "Objet", 140],
      ["action", "Action", 80],
    ].map(([cle, titre, largeur]) => ({
      cle,
      titre,
      largeur,
      type: "texte",
      liste:
        cle === "action"
          ? ["creer", "lier", "salaire", "paiement_tva", "remb_tva", "apport", "ignorer"]
          : cle === "tiers"
            ? L.tiers
            : cle === "nature"
              ? ["", ...L.natures]
              : null,
      fixe: cle === "action",
    })),
    {
      index: true,
      surSelection: () => svSelection(gR.stats()),
      menu: (r, c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          {
            libelle: "Insérer une ligne",
            action: () => {
              gR.data.splice(gR.r, 0, ["", "", "", "", ""]);
              gR.charger(gR.data);
            },
          },
          {
            libelle: "Supprimer la ligne",
            action: () => {
              gR.data.splice(gR.r, 1);
              gR.charger(gR.data.length ? gR.data : [["", "", "", "", ""]]);
            },
          },
          "-",
          ...gR.menuStandard(),
        ]),
      surModif: () => {
        if (gR.data.slice(-3).some(l => l.some(v => String(v).trim()))) gR.ajouterLignes(5);
      },
    }
  );
  gR.charger(
    L.regles
      .map(r => [r.motif || "", r.tiers || "", r.nature || "", r.objet || "", r.action || ""])
      .concat(Array.from({ length: 10 }, () => ["", "", "", "", ""]))
  );
  const vide = () => ["", "", "", "débit", "", "0", "1", "non", "", ""];
  const gC = new Grille(
    COLS_REC.map(([cle, titre, largeur]) => ({
      cle,
      titre,
      largeur,
      type: ["ht", "taux", "jour"].includes(cle) ? "num" : "texte",
      liste:
        cle === "sens"
          ? ["débit", "crédit"]
          : cle === "creer"
            ? ["non", "oui"]
            : cle === "nature"
              ? ["", ...L.natures]
              : cle === "tiers"
                ? L.tiers
                : null,
      fixe: cle === "sens" || cle === "creer",
    })),
    {
      index: true,
      surSelection: () => svSelection(gC.stats()),
      menu: (r, c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          {
            libelle: "Recréer les lignes supprimées",
            desactive: !(gC.data[r] && gC.data[r][COLS_REC.length]),
            aide: "Recrée cette ligne dans les mois où elle avait été supprimée à la main",
            action: async () => {
              try {
                const x = await svApi("POST", "recurrence/recreer", { id: gC.data[r][COLS_REC.length] });
                toast(`${x.n} ligne(s) recréée(s)`);
                majTitres();
              } catch (er) {
                erreur(er);
              }
            },
          },
          "-",
          ...gC.menuStandard(),
        ]),
    }
  );
  gC.charger(
    L.recurrences
      .map(r => [
        r.tiers || "",
        r.nature || "",
        r.objet || "",
        r.sens || "débit",
        r.ht === null || r.ht === undefined ? "" : montantFr(r.ht),
        nombreFr(r.taux || 0) || "0",
        String(r.jour || 1),
        r.creer || "non",
        r.debut || "",
        r.fin || "",
        r.id,
      ])
      .concat(Array.from({ length: 5 }, vide))
  );
  const deplacer = s => {
    const r = gC.r,
      r2 = r + s;
    if (r2 < 0 || r2 >= gC.data.length) return;
    [gC.data[r], gC.data[r2]] = [gC.data[r2], gC.data[r]];
    gC.charger(gC.data);
    gC.choisir(r2, gC.c);
  };
  const enregistrer = async () => {
    // case encore en cours de saisie (le clic sur le bouton arrive avant sa validation) : validée d'abord
    [gR, gC].forEach(g => {
      if (g.edition) g.fermer(true);
    });
    const lignes = t =>
      t.value
        .split("\n")
        .map(x => x.trim())
        .filter(Boolean);
    const regles = gR.data
      .filter(l => String(l[0]).trim())
      .map(l => ({ motif: l[0], tiers: l[1], nature: l[2], objet: l[3], action: l[4] }));
    const recs = gC.data
      .filter(l => String(l[0]).trim())
      .map(l => Object.assign(Object.fromEntries(COLS_REC.map(([k], i) => [k, String(l[i]).trim()])), { id: l[COLS_REC.length] || null }));
    try {
      const r = await svApi("POST", "listes", { natures: lignes(tNat), fournisseurs: lignes(tFou), regles, recurrences: recs });
      svStatut(r.message);
      toast("Listes enregistrées");
      SV.etat.natures = lignes(tNat);
      ongletListes();
      majTitres();
      if (r.remarques && r.remarques.length) alert("Lignes récurrentes :\n\n• " + r.remarques.join("\n• "));
    } catch (er) {
      erreur(er);
    }
  };
  SV.corps.replaceChildren(
    h(
      "div",
      { class: "sv-plein sv-listes" },
      h("h3", {}, "Listes déroulantes et règles du relevé bancaire"),
      h(
        "div",
        { class: "sv-listes-haut" },
        h("div", {}, h("h4", {}, "Natures de facture (une par ligne)"), tNat),
        h("div", {}, h("h4", {}, "Fournisseurs (une par ligne)"), tFou),
        h(
          "div",
          { class: "sv-regles" },
          h("h4", {}, "Règles du relevé (libellé contenant… → ligne créée / lien)"),
          h("div", { class: "sv-zone-grille", style: "height:250px" }, gR.el),
          h(
            "p",
            { class: "aide" },
            "Actions : « creer » = crée une ligne sans facture (URSSAF, assurance…), « lier » = aide à retrouver les factures de ce tiers (ex. « effets releve » → Sonépar), « salaire » = virement de salaire, « paiement_tva » / « remb_tva » = paiement / remboursement de TVA (valeurs du mois), « apport » / « ignorer » = pas pris en compte."
          )
        )
      ),
      h("h4", {}, "Lignes récurrentes (affichées en premier chaque mois, dans cet ordre)"),
      h(
        "div",
        { style: "display:flex;gap:8px" },
        h(
          "div",
          { style: "display:flex;flex-direction:column;gap:4px" },
          h("button", { class: "btn", onclick: () => deplacer(-1) }, "▲ Monter"),
          h("button", { class: "btn", onclick: () => deplacer(1) }, "▼ Descendre"),
          h(
            "button",
            {
              class: "btn",
              onclick: () => {
                gC.data.push(vide());
                gC.charger(gC.data);
                gC.choisir(gC.data.length - 1, 0);
              },
            },
            "Ajouter"
          ),
          h(
            "button",
            {
              class: "btn",
              onclick: () => {
                gC.data.splice(gC.r, 1);
                gC.charger(gC.data.length ? gC.data : [vide()]);
              },
            },
            "Supprimer"
          )
        ),
        h("div", { class: "sv-zone-grille", style: "height:210px;flex:1" }, gC.el)
      ),
      h(
        "p",
        { class: "aide" },
        "« Créer la ligne chaque mois » = oui : la ligne est ajoutée automatiquement chaque mois à partir du mois indiqué (AAAA-MM, ex. 2026-10), après « Enregistrer les listes » (ex. un loyer de local), puis pointée avec le relevé bancaire. Sans montant HT, elle est créée sans montant, à compléter. Si une ligne est supprimée à la main, elle n'est pas recréée (clic droit : « Recréer les lignes supprimées »). « non » : la ligne vient de la facture PDF, la liste sert seulement à l'ordre d'affichage."
      ),
      h("button", { class: "btn principal", onclick: enregistrer }, "Enregistrer les listes, les règles et les lignes récurrentes")
    )
  );
}

/* ---------------- recherche / contrôle d'un dossier ---------------- */
function fenetreRechercheSuivi() {
  const champ = h("input", { type: "text", style: "width:340px" });
  const tete = h("thead"),
    corps = h("tbody"),
    lbl = h("p", { class: "sous" }),
    barre = h("div", { class: "sv-barre-ctl cache" });
  let controle = null,
    dossier = null;
  const choisis = new Set();
  const enTete = cols =>
    tete.replaceChildren(
      h(
        "tr",
        {},
        cols.map(x => h("th", {}, x))
      )
    );
  const remplir = async () => {
    controle = null;
    barre.classList.add("cache");
    enTete(["Mois", "Tiers", "N°", "Objet", "TTC", "Pointé", "Fichier PDF"]);
    if (champ.value.trim().length < 2) {
      corps.replaceChildren();
      lbl.textContent = "";
      return;
    }
    const r = await svApi("GET", "recherche?q=" + encodeURIComponent(champ.value));
    corps.replaceChildren(
      ...r.lignes.map(e =>
        h(
          "tr",
          {
            class: "cliquable",
            title: "Double-clic : aller à la ligne",
            ondblclick: () => {
              fermerModale();
              allerALigne(e.id);
            },
          },
          h("td", {}, e.mois),
          h("td", {}, e.tiers),
          h("td", {}, e.numero),
          h("td", {}, e.objet),
          h("td", { class: "prix" }, montantFr(e.ttc)),
          h("td", {}, e.pointe ? "✔" : ""),
          h("td", {}, e.fichier)
        )
      ),
      ...r.supprimes.map(f =>
        h("tr", { class: "sv-rouge" }, h("td", {}, "—"), h("td"), h("td"), h("td", {}, "LIGNE SUPPRIMÉE"), h("td"), h("td"), h("td", {}, f))
      )
    );
    lbl.textContent =
      `${r.lignes.length} ligne(s) trouvée(s)` +
      (r.supprimes.length
        ? ` — ${r.supprimes.length} fichier(s) dont la ligne a été supprimée : ⚙ Paramètres > « Réimporter les factures dont la ligne a été supprimée »`
        : "");
  };
  const controler = async d => {
    let r;
    try {
      r = await svApi("POST", "controle", { dossier: d || null });
    } catch (er) {
      erreur(er);
      return;
    }
    if (r.annule) return;
    dossier = r.dossier;
    controle = r.fichiers;
    choisis.clear();
    barre.classList.remove("cache");
    enTete(["Ce que le logiciel en a fait", "Tiers", "", "", "TTC", "Sens", "Fichier"]);
    corps.replaceChildren(
      ...controle.map((x, i) => {
        const tr = h(
          "tr",
          { class: "cliquable" + (x.rouge ? " sv-rouge" : "") },
          h("td", {}, x.etat),
          h("td", {}, x.tiers || ""),
          h("td"),
          h("td"),
          h("td", { class: "prix" }, montantFr(x.ttc)),
          h("td", {}, x.sens || ""),
          h("td", {}, x.nom)
        );
        tr.addEventListener("mousedown", ev => {
          ev.preventDefault();
          if (!(ev.ctrlKey || ev.metaKey)) choisis.clear();
          choisis.has(i) ? choisis.delete(i) : choisis.add(i);
          [...corps.children].forEach((t, j) => t.classList.toggle("sel", choisis.has(j)));
        });
        tr.addEventListener("dblclick", () => {
          if (x.eid) {
            fermerModale();
            allerALigne(x.eid);
          }
        });
        return tr;
      })
    );
    lbl.textContent =
      `${controle.length} fichier(s) dans le dossier → ${r.nb_lignes} ligne(s) distincte(s)` +
      (r.repartition ? ` — répartition par onglet : ${r.repartition}` : "") +
      "  — en rouge : fichiers sans ligne propre ou ligne dans un autre mois que le dossier. Sélectionnez un ou plusieurs fichiers puis choisissez une action ; double-clic : aller à la ligne.";
  };
  const sel = () => {
    const s = [...choisis].map(i => controle[i]);
    if (!s.length) toast("Sélectionnez un fichier dans la liste.", true);
    return s;
  };
  const act = async a => {
    const s = sel();
    if (!s.length) return;
    try {
      const r = await svApi("POST", "controle/action", { action: a, fichiers: s.map(x => ({ fichier: x.fichier, eid: x.eid })) });
      if (r.n) {
        majTitres();
        await controler(dossier);
      }
      if (r.autres && r.autres.length)
        alert((a === "ranger" ? "Pas de ligne ou mois du dossier introuvable pour :\n" : "") + r.autres.join("\n"));
    } catch (er) {
      erreur(er);
    }
  };
  barre.append(
    h("button", { class: "btn", onclick: () => act("ranger") }, "Ranger la ligne dans le mois du dossier"),
    h("button", { class: "btn", onclick: () => act("reimporter") }, "Réimporter ce fichier"),
    h(
      "button",
      {
        class: "btn",
        onclick: () => {
          const s = sel();
          if (s[0] && s[0].eid) {
            fermerModale();
            allerALigne(s[0].eid);
          }
        },
      },
      "Aller à la ligne"
    ),
    h(
      "button",
      {
        class: "btn",
        onclick: () => {
          const s = sel();
          if (s[0]) svApi("POST", "controle/action", { action: "ouvrir", fichiers: [{ fichier: s[0].fichier }] }).catch(erreur);
        },
      },
      "Ouvrir le PDF"
    )
  );
  champ.addEventListener("input", debounce(remplir, 200));
  ouvrirModale(
    "Rechercher une facture",
    h(
      "div",
      {},
      h(
        "div",
        { style: "display:flex;gap:8px;align-items:center" },
        "Rechercher :",
        champ,
        h("button", { class: "btn", onclick: () => controler() }, "Contrôler un dossier…")
      ),
      h(
        "p",
        { class: "sous" },
        "Recherche : tiers, n°, objet, montant ou nom du fichier PDF — double-clic pour aller à la ligne.   « Contrôler un dossier… » : ce que le logiciel a fait de chaque fichier d'un dossier."
      ),
      h("div", { class: "sv-liste-fact", style: "height:min(52vh,460px)" }, h("table", { class: "resultats" }, tete, corps)),
      barre,
      lbl
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
    { largeur: "min(1150px, 97vw)" }
  );
  enTete(["Mois", "Tiers", "N°", "Objet", "TTC", "Pointé", "Fichier PDF"]);
}

/* ---------------- export, paramètres, formules ---------------- */
async function exporterSuivi() {
  try {
    const r = await svApi("POST", "exporter", { exercice: SV.etat.exercice });
    if (r.annule) return;
    svStatut("Exporté : " + r.chemin);
    if (confirm(`Export terminé :\n${r.chemin}\n\nOuvrir le fichier ?`)) svApi("POST", "ouvrir", { chemin: r.chemin }).catch(erreur);
  } catch (er) {
    erreur(er);
  }
}
function totauxReleve(rel) {
  if (!rel) return;
  const td = h("input", {
    type: "text",
    class: "nombre",
    inputmode: "decimal",
    value: rel.total_debit != null ? montantFr(rel.total_debit) : "",
    style: "width:140px",
  });
  const tc = h("input", {
    type: "text",
    class: "nombre",
    inputmode: "decimal",
    value: rel.total_credit != null ? montantFr(rel.total_credit) : "",
    style: "width:140px",
  });
  const ok = async () => {
    try {
      const r = await svApi("POST", "banque/action", {
        action: "totaux_releve",
        ids: [rel.id],
        total_debit: td.value,
        total_credit: tc.value,
      });
      fermerModale();
      await apresBanque();
      svStatut(r.message, r.message.startsWith("ÉCART"));
    } catch (er) {
      erreur(er);
    }
  };
  ouvrirModale(
    "Totaux du relevé" + (rel.date_arrete ? " arrêté au " + dateFrIso(rel.date_arrete) : ""),
    h(
      "div",
      {},
      h(
        "p",
        { style: "margin-top:0" },
        "Recopiez les totaux imprimés sur le relevé (souvent « Total des opérations », en bas de la dernière page). Ils sont comparés à la somme des opérations lues."
      ),
      h(
        "div",
        { class: "sv-grille-params" },
        h("span", {}, "Total des débits (sorties) €"),
        td,
        h("span", {}, "Total des crédits (entrées) €"),
        tc
      )
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Annuler"), h("button", { class: "btn principal", onclick: ok }, "Vérifier")],
    { largeur: "min(520px, 94vw)" }
  );
}
function fenetreRaccourcisSuivi() {
  const L = [
    [
      "Se déplacer",
      [
        ["Flèches", "case voisine"],
        ["Ctrl + flèche", "jusqu'au bout des cases remplies (comme Excel)"],
        ["Tab / Maj+Tab", "case de droite / de gauche"],
        ["Entrée / Maj+Entrée", "case du dessous / du dessus"],
        ["Début / Fin", "début / fin de la ligne"],
        ["Ctrl+Début / Ctrl+Fin", "première case / dernière ligne remplie"],
        ["Page préc. / Page suiv.", "un écran plus haut / plus bas"],
      ],
    ],
    [
      "Sélectionner",
      [
        ["Maj + flèches (ou Début, Fin, Page…)", "étendre la sélection"],
        ["Ctrl+A", "tout le tableau"],
        ["Ctrl + clic", "ajouter des cases à la sélection"],
      ],
    ],
    [
      "Saisir",
      [
        ["Taper directement", "remplace le contenu de la case"],
        ["F2 ou double-clic", "modifier le contenu sans l'effacer"],
        ["Échap", "annuler la saisie en cours"],
        ["Retour arrière", "vider la case et écrire"],
        ["Suppr", "effacer les cases sélectionnées"],
        ["Ctrl+;", "date du jour (colonnes de date)"],
        ["Ctrl+B", "recopier la case du dessus (ou la 1re ligne sélectionnée vers le bas)"],
        ["Alt+↓ (pendant la saisie)", "ouvrir la liste de choix de la case"],
        ["1re lettre", "dans Débit/crédit, Type tiers… choisit la valeur (« d » = débit, « c » = crédit)"],
      ],
    ],
    [
      "Modifier",
      [
        ["Ctrl+C / Ctrl+X / Ctrl+V", "copier / couper / coller (aussi depuis et vers Excel)"],
        ["Ctrl+Z", "annuler"],
        ["Ctrl+Y ou Ctrl+Maj+Z", "rétablir"],
      ],
    ],
    [
      "Autres",
      [
        ["Ctrl+F", "rechercher dans le tableau (Entrée : suivant)"],
        ["Clic droit", "menu de la ligne : reprendre depuis DF artisan, fusionner, ouvrir le PDF…"],
        ["Double-clic sur le bord d'un titre", "largeur automatique de la colonne"],
      ],
    ],
  ];
  ouvrirModale(
    "Raccourcis clavier du tableau",
    h(
      "div",
      {},
      L.map(([t, l]) =>
        h(
          "div",
          {},
          h("h3", { style: "margin:10px 0 4px" }, t),
          h(
            "table",
            { class: "resultats" },
            h(
              "tbody",
              {},
              l.map(([k, v]) => h("tr", {}, h("td", { style: "width:40%;white-space:nowrap" }, h("b", {}, k)), h("td", {}, v)))
            )
          )
        )
      )
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
    { largeur: "min(720px, 96vw)" }
  );
}
async function fenetreParametresSuivi() {
  const P = await svApi("GET", "parametres");
  const dossier = h("input", { type: "text", value: P.dossier_maitre || "", style: "flex:1" });
  const champs = P.champs.map(([k, lib, v]) => [k, lib, h("input", { type: "text", class: "nombre", value: v, style: "width:110px" })]);
  const ref = h(
    "select",
    {},
    h("option", { value: "" }, ""),
    P.references.map(x => h("option", { value: x, selected: x === P.exercice_reference }, x))
  );
  const auto = h("input", { type: "checkbox", checked: P.analyse_au_demarrage });
  const debutEx = h(
    "select",
    { style: "width:auto" },
    MOIS_SV.map((m, i) => h("option", { value: i + 1 }, m))
  );
  debutEx.value = String(P.mois_debut_exercice || 10);
  const depuis = h("input", { type: "date", value: P.dfartisan_depuis || "" });
  const ignorees = h(
    "textarea",
    { rows: 3, style: "width:100%", placeholder: "ex. nom de l'agence bancaire\nadresse de la banque" },
    P.banque_ignorees || ""
  );
  const parcourir = async (i, titre) => {
    const r = await svApi("POST", "choisir", { sorte: "dossier", titre, initial: i.value });
    if (r.chemin) i.value = r.chemin;
  };
  const enregistrer = async () => {
    if (
      Number(debutEx.value) !== Number(P.mois_debut_exercice || 10) &&
      !confirm(
        "Changer le début de l'exercice comptable ?\n\nLes lignes restent dans leur mois, mais elles sont regroupées autrement en exercices : la trésorerie initiale et la TVA restante sont à ressaisir pour le nouvel exercice, et les dossiers d'exercice doivent être nommés selon la nouvelle règle (« 2026 » ou « 2026-2027 »)."
      )
    )
      return;
    const corps = {
      dossier_maitre: dossier.value,
      exercice_reference: ref.value,
      analyse_au_demarrage: auto.checked,
      dfartisan_depuis: depuis.value,
      banque_ignorees: ignorees.value,
      mois_debut_exercice: Number(debutEx.value),
    };
    champs.forEach(([k, , i]) => {
      corps[k] = i.value;
    });
    try {
      const r = await svApi("POST", "parametres", corps);
      fermerModale();
      await aller("suivi", { onglet: SV.onglet });
      if (r.relancer) analyser("complet");
    } catch (er) {
      erreur(er);
    }
  };
  ouvrirModale(
    "Paramètres du suivi",
    h(
      "div",
      { class: "sv-params" },
      h(
        "label",
        { class: "champ" },
        h("span", {}, "Dossier qui regroupe les années"),
        h(
          "div",
          { style: "display:flex;gap:6px" },
          dossier,
          h("button", { class: "btn", onclick: () => parcourir(dossier, "Dossier qui regroupe les dossiers des années") }, "Parcourir…")
        )
      ),
      h(
        "label",
        { class: "champ", style: "margin-top:8px" },
        h("span", {}, "Début de l'exercice comptable"),
        debutEx,
        h(
          "span",
          { class: "aide" },
          "Janvier : année civile (dossiers « 2026 - … »). Autre mois : exercice à cheval sur deux années (dossiers « 2026-2027 - … »)."
        )
      ),
      h("hr"),
      h(
        "div",
        { class: "sv-grille-params" },
        champs.map(([, lib, i]) => [h("span", {}, lib), i]).flat(),
        h("span", {}, "Année de référence (colonne « Écart » de la synthèse)"),
        ref,
        h("span", {}, "Factures de DF artisan reprises dans le suivi à partir du"),
        depuis
      ),
      h(
        "p",
        { class: "aide" },
        "Les factures et avoirs validés dans DF artisan à partir de cette date arrivent tout seuls dans le suivi (avec leur paiement). Les factures plus anciennes restent celles lues dans le dossier des factures."
      ),
      h(
        "label",
        { class: "champ", style: "margin-top:8px" },
        h("span", {}, "Relevé bancaire PDF : lignes d'en-tête à ignorer (un texte par ligne)"),
        ignorees
      ),
      h(
        "p",
        { class: "aide" },
        "Les lignes du relevé qui contiennent un de ces textes (en-tête ou pied de page de votre banque) ne sont pas prises pour des opérations. Le nom du dirigeant (Paramètres > Coordonnées) est déjà ignoré."
      ),
      h(
        "label",
        { class: "case" },
        auto,
        `Analyser le dossier automatiquement à l'ouverture du suivi (analyse rapide : ${SV.etat.mois_rapide} derniers mois)`
      ),
      h(
        "p",
        { class: "aide", style: "margin-top:8px" },
        "Sauvegardes : le suivi est sauvegardé en même temps que DF artisan, au même endroit et avec les mêmes paramètres (Paramètres > Général > Sauvegardes : au démarrage, à la fermeture par « Quitter », copie supplémentaire…)."
      ),
      h(
        "div",
        { style: "display:flex;flex-direction:column;gap:6px;align-items:flex-start;margin-top:8px" },
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              const r = await svApi("POST", "reimporter-supprimes");
              fermerModale();
              svStatut(`${r.n} facture(s) seront relues.`);
              analyser("complet");
            },
          },
          `Réimporter les factures dont la ligne a été supprimée (${P.nb_supprimes})`
        ),
        h("button", { class: "btn", onclick: ancienExcel }, "Reprendre un ancien fichier Excel (années précédentes)…"),
        h(
          "button",
          {
            class: "btn",
            title:
              "Toutes les lignes de factures clients qui ont un n° (scannées ou saisies) : montants, TVA, dates… repris des factures de DF artisan (y compris celles reprises de Batifree)",
            onclick: async () => {
              if (
                !confirm(
                  "Corriger toutes les lignes de factures clients avec les valeurs des factures de DF artisan (même n°) ?\n\nMontants, TVA, date et échéance sont remplacés ; le nom du tiers, la nature et le pointage bancaire sont gardés. Une sauvegarde est conseillée avant (Paramètres > Général)."
                )
              )
                return;
              fermerModale();
              depuisDF({ tout: true }, SV.mois[SV.onglet]);
            },
          },
          "Corriger les factures clients avec DF artisan…"
        ),
        h(
          "button",
          {
            class: "btn",
            onclick: () => {
              fermerModale();
              fenetreFormules();
            },
          },
          "Formules de calcul…" + (P.nb_formules ? ` (${P.nb_formules} modifiée(s))` : "")
        ),
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              try {
                const r = await svApi("POST", "synchroniser");
                toast(`${r.n} facture(s) de DF artisan mise(s) à jour dans le suivi`);
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Reprendre maintenant les factures de DF artisan"
        )
      ),
      h("p", { class: "sous", style: "margin-top:10px" }, `Base de données du suivi : ${P.chemin}`)
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h("button", { class: "btn principal", onclick: enregistrer }, "Enregistrer"),
    ],
    { largeur: "min(760px, 96vw)" }
  );
}
async function ancienExcel() {
  const c = await svApi("POST", "choisir", { sorte: "excel" });
  if (!c.chemin) return;
  try {
    const q = await svApi("POST", "ancien-excel", { chemin: c.chemin });
    if (!confirm(q.question)) return;
    const r = await svApi("POST", "ancien-excel", { chemin: c.chemin, confirmer: true });
    fermerModale();
    await aller("suivi");
    ouvrirModale("Ancien fichier Excel", h("p", {}, r.message), [h("button", { class: "btn principal", onclick: fermerModale }, "OK")]);
  } catch (er) {
    erreur(er);
  }
}
async function fenetreFormules() {
  const R = await svApi("GET", "formules");
  let perso = R.perso || {};
  const norm = t =>
    String(t || "")
      .replace(/\s+/g, "")
      .toLowerCase();
  const actuelles = () => Object.fromEntries(R.indicateurs.map(([k, , d]) => [k, perso[k] || d]));
  const moisTest = SV.mois[SV.onglet] ? SV.onglet : SV.etat.mois[0];
  let cle = R.indicateurs[0][0];
  const corps = h("tbody"),
    titre = h("b"),
    champ = h("input", { type: "text", style: "width:100%" }),
    defaut = h("p", { class: "sous" }),
    test = h("p");
  const remplir = () => {
    const f = actuelles();
    corps.replaceChildren(
      ...R.indicateurs.map(([k, lib, d]) => {
        const mod = norm(f[k]) !== norm(d);
        return h(
          "tr",
          {
            class: "cliquable" + (k === cle ? " sel" : "") + (mod ? " sv-perso" : ""),
            onclick: () => {
              cle = k;
              remplir();
              choisir();
            },
          },
          h("td", {}, lib + (mod ? "  (modifiée)" : "")),
          h("td", {}, h("code", {}, k)),
          h("td", {}, f[k])
        );
      })
    );
  };
  const tester = async f => {
    const r = await svApi("POST", "formules/tester", { formules: f, mois: moisTest, k: cle });
    if (r.erreur) {
      test.textContent = "⚠ " + r.erreur;
      test.style.color = "#B42318";
      return false;
    }
    test.textContent = r.nom ? `✔ Formule correcte — valeur pour ${r.nom} : ${montantFr(r.valeur, "0,00")}` : "✔ Formule correcte";
    test.style.color = "#1E7B34";
    return true;
  };
  const choisir = () => {
    const x = R.indicateurs.find(i => i[0] === cle);
    titre.textContent = x[1];
    champ.value = actuelles()[cle];
    defaut.textContent = "Formule d'origine : " + x[2] + (x[3] ? "   —   " + x[3] : "");
    tester(actuelles());
  };
  const sauver = async () => {
    await svApi("POST", "formules", { perso });
    remplir();
    const M = SV.mois[SV.onglet];
    if (M) rechargerPanneau(M);
  };
  const appliquer = async () => {
    const x = R.indicateurs.find(i => i[0] === cle),
      essai = actuelles();
    essai[cle] = champ.value.trim() || x[2];
    if (!(await tester(essai))) {
      alert("La formule n'est pas enregistrée :\n" + test.textContent);
      return;
    }
    perso[cle] = essai[cle];
    await sauver();
  };
  champ.addEventListener("keydown", e => {
    if (e.key === "Enter") {
      e.preventDefault();
      appliquer();
    }
  });
  ouvrirModale(
    "Formules de calcul",
    h(
      "div",
      {},
      h(
        "p",
        { class: "sous", style: "margin-top:0" },
        'SOMME(colonne; filtres) additionne une colonne des lignes du mois : ht, ttc, tva ou km.  Filtres : sens, nature, tiers, objet, type, mode, autoliq, tva — ex. nature="Carburant", tiers="*comptex*" (* = n\'importe quel texte), nature="!Frais fixe" (! = différent de), nature="Encre|Outillage" (| = ou).  Vous pouvez utiliser les autres indicateurs par leur nom (ex. ca_ht), les paramètres (coef_salaire_brut, montant_simulation_salaire, taux_cotisation_annee_suivante), les valeurs saisies du mois (salaire_saisi, remb_tva, paiement_tva, remb_apport), + − * / ( ), MAX(a; b), MIN(a; b), ABS(a).'
      ),
      h(
        "div",
        { class: "sv-liste-fact", style: "height:min(40vh,380px)" },
        h(
          "table",
          { class: "resultats" },
          h("thead", {}, h("tr", {}, h("th", {}, "Indicateur"), h("th", {}, "Nom (à utiliser dans une formule)"), h("th", {}, "Formule"))),
          corps
        )
      ),
      h("div", { style: "margin-top:8px" }, titre, champ, defaut, test)
    ),
    [
      h("button", { class: "btn principal", onclick: appliquer }, "Appliquer cette formule"),
      h(
        "button",
        {
          class: "btn",
          onclick: async () => {
            delete perso[cle];
            await sauver();
            choisir();
          },
        },
        "Rétablir la formule d'origine"
      ),
      h(
        "button",
        {
          class: "btn",
          onclick: async () => {
            if (!confirm("Remettre toutes les formules d'origine ?")) return;
            perso = {};
            await sauver();
            choisir();
          },
        },
        "Tout rétablir"
      ),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            fermerModale();
            if (SV.onglet === "synthese") ongletSynthese();
          },
        },
        "Fermer"
      ),
    ],
    { largeur: "min(1000px, 97vw)" }
  );
  remplir();
  choisir();
}
