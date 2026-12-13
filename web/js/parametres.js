/* =====================================================================
   RÉGLAGES
   ===================================================================== */
let REGLAGES_ONGLET = "entreprise";
/** catégories des Paramètres : un clic sur le titre replie / déplie son contenu (retenu pour la prochaine fois) */
function categoriesRepliables(onglet) {
  let lu = {};
  try {
    lu = JSON.parse(localStorage.getItem("reglages_replies") || "{}");
  } catch (e) {
    /* */
  }
  let section = null;
  for (const el of [...onglet.children]) {
    if (el.tagName === "H3") {
      const titre = el.textContent;
      const sec = h("div", { class: "categorie" + (lu[titre] ? " replie" : "") });
      section = sec;
      el.replaceWith(sec);
      el.classList.add("titre-categorie");
      el.title = "Cliquer pour replier ou déplier";
      el.addEventListener("click", () => {
        sec.classList.toggle("replie");
        try {
          const l = JSON.parse(localStorage.getItem("reglages_replies") || "{}");
          if (sec.classList.contains("replie")) l[titre] = 1;
          else delete l[titre];
          localStorage.setItem("reglages_replies", JSON.stringify(l));
        } catch (e) {
          /* */
        }
      });
      sec.append(el);
    } else if (section) section.append(el);
  }
}
/** zones imprimées qui peuvent recevoir un cadre (valeurs du modèle actuel) */
const ZONES_CADRES = [
  { cle: "emetteur", lib: "Coordonnées de l'entreprise", trait: 0, arrondi: 0 },
  { cle: "destinataire", lib: "Adresse du client", trait: 0.9, arrondi: 4 },
  { cle: "cartouche", lib: "N°, date et objet", trait: 0.9, arrondi: 4 },
  { cle: "intro", lib: "Introduction", trait: 0, arrondi: 0 },
  { cle: "conclusion", lib: "Conclusion", trait: 0, arrondi: 0 },
  { cle: "conclusion_facture", lib: "Conclusion des factures", trait: 0, arrondi: 0 },
  { cle: "texte_libre", lib: "Texte complémentaire", trait: 0, arrondi: 0 },
  { cle: "signature", lib: "Cadre de signature", trait: 0.9, arrondi: 0 },
  { cle: "tva_reduite", lib: "Encadré TVA réduite", trait: 0.9, arrondi: 0 },
  { cle: "pied", lib: "Pied de page", trait: 0, arrondi: 0 },
];
async function sectionReglages(zone) {
  await chargerParams();
  const P = JSON.parse(JSON.stringify(PARAMS));
  const fiche = h("div", { class: "fiche", style: "max-width:980px" });
  zone.append(fiche);
  const ch = [];
  const lie = (obj, cle, input, type) => {
    if (type === "case") input.checked = !!obj[cle];
    else input.value = obj[cle] ?? "";
    ch.push(() => {
      obj[cle] = type === "case" ? input.checked : type === "nombre" ? nombre(input.value) : input.value;
    });
    return input;
  };
  const e = (libelle, obj, cle, opts) => {
    opts = opts || {};
    const i = opts.zone ? zoneRiche() : h("input", { type: "text", placeholder: opts.placeholder || "" });
    lie(obj, cle, i, opts.nombre ? "nombre" : null);
    if (opts.zone) setTimeout(() => autoHauteur(i));
    if (opts.zone) i.addEventListener("input", () => autoHauteur(i));
    return h(
      opts.zone ? "div" : "label",
      { class: "champ " + (opts.classe || "") },
      h("span", {}, libelle),
      i,
      opts.aide ? h("span", { class: "aide" }, opts.aide) : null
    );
  };
  const chemin = (libelle, obj, cle, type, aide) => {
    const f = champChemin(libelle, obj[cle], type, aide);
    ch.push(() => {
      obj[cle] = f.input.value.trim().replace(/^"|"$/g, "");
    });
    return f.el;
  };
  const E = P.entreprise,
    DV_ = P.devis,
    CA = P.catalogue,
    G = P.general || (P.general = {}),
    CPT = P.compteurs.devis;
  const FP = P.facture || (P.facture = {}),
    CPTF = P.compteurs.facture || { prefixe: "FAC", prochain: 222 };
  const eCpE = e("Code postal", E, "cp"),
    eVilleE = e("Ville", E, "ville");
  setTimeout(() => lierCpVille(eCpE.querySelector("input"), eVilleE.querySelector("input")));

  // logo
  const imgLogo = h("img", { class: "logo-apercu", src: E.logo || "", alt: "" });
  const fichierLogo = h("input", { type: "file", accept: "image/png,image/jpeg", style: "display:none" });
  fichierLogo.addEventListener("change", () => {
    const f = fichierLogo.files[0];
    if (!f) return;
    if (f.size > 3e6) {
      toast("Image trop lourde (3 Mo maximum)", true);
      return;
    }
    const lecteur = new FileReader();
    lecteur.onload = () => {
      E.logo = lecteur.result;
      imgLogo.src = E.logo;
      imgLogo.classList.remove("cache");
    };
    lecteur.readAsDataURL(f);
  });
  if (!E.logo) imgLogo.classList.add("cache");

  const autoliqTa = zoneRiche();
  lie(DV_, "mention_autoliquidation", autoliqTa);
  const condTa = zoneRiche();
  lie(DV_, "texte_conditions", condTa);
  const libreTa = zoneRiche();
  lie(DV_, "texte_libre", libreTa);
  const signatureTa = zoneRiche();
  lie(DV_, "texte_signature", signatureTa);
  const tvaRedTa = zoneRiche();
  lie(DV_, "mention_tva_reduite", tvaRedTa);
  const tvaRedFactTa = zoneRiche();
  lie(FP, "mention_tva_reduite", tvaRedFactTa);
  setTimeout(() => autoHauteur(tvaRedFactTa));
  tvaRedFactTa.addEventListener("input", () => autoHauteur(tvaRedFactTa));
  const feuilleTva = h("input", { type: "checkbox" });
  lie(DV_, "feuille_tva_reduite", feuilleTva, "case");
  [autoliqTa, condTa, libreTa, tvaRedTa].forEach(t => {
    setTimeout(() => autoHauteur(t));
    t.addEventListener("input", () => autoHauteur(t));
  });
  const avecChamps = (libelle, ta) =>
    h(
      "div",
      { class: "large" },
      h(
        "div",
        { style: "display:flex;justify-content:space-between;align-items:end;margin-bottom:3px" },
        h("span", { class: "sous", style: "font-weight:500" }, libelle),
        boutonChamps(() => ta)
      ),
      ta
    );
  // couleurs des lots (lot, sous-lot, sous-sous-lot), imprimées comme dans Batifree
  const COUL_DEF = COULEURS_LOTS_DEF;
  DV_.couleurs_lots = (Array.isArray(DV_.couleurs_lots) ? DV_.couleurs_lots : COUL_DEF).slice(0, 5);
  while (DV_.couleurs_lots.length < 5) DV_.couleurs_lots.push(COUL_DEF[DV_.couleurs_lots.length]);
  const TAILLE_DEF = TAILLES_LOTS_DEF;
  DV_.tailles_lots = (Array.isArray(DV_.tailles_lots) ? DV_.tailles_lots : TAILLE_DEF).slice(0, 5);
  while (DV_.tailles_lots.length < 5) DV_.tailles_lots.push(TAILLE_DEF[DV_.tailles_lots.length]);
  const choixCouleurs = ["Lots", "Sous-lots", "Sous-sous-lots", "4e niveau", "5e niveau"].map((lib, k) => {
    const i = h("input", { type: "color", value: DV_.couleurs_lots[k], style: "width:46px;height:30px;padding:1px;cursor:pointer" });
    const apercuTxt = h(
      "b",
      { style: `font-style:italic;color:${DV_.couleurs_lots[k]}` },
      ["1  Lot", "1.1  Sous-lot", "1.1.1  Sous-sous-lot", "1.1.1.1  4e niveau", "1.1.1.1.1  5e niveau"][k]
    );
    const taille = h(
      "select",
      { title: "Taille du titre et du total du lot à l'impression", style: "width:78px;padding:4px 6px" },
      [10, 11, 12, 13, 14, 15, 16, 18, 20].map(t => h("option", { value: t, selected: Number(DV_.tailles_lots[k]) === t }, t + " pt"))
    );
    const majApercu = () => {
      apercuTxt.style.color = i.value;
      apercuTxt.style.fontSize = Number(taille.value) * 1.33 + "px";
    };
    i.addEventListener("input", majApercu);
    taille.addEventListener("change", majApercu);
    majApercu();
    ch.push(() => {
      DV_.couleurs_lots[k] = i.value;
      DV_.tailles_lots[k] = Number(taille.value);
    });
    return h("span", { style: "display:flex;gap:8px;align-items:center" }, i, taille, apercuTxt);
  });
  const boutonCouleursDef = h(
    "button",
    {
      class: "btn petit",
      type: "button",
      onclick: e => {
        const boite = e.currentTarget.parentNode;
        boite.querySelectorAll("input[type=color]").forEach((i, k) => {
          i.value = COUL_DEF[k];
          i.dispatchEvent(new Event("input"));
        });
        boite.querySelectorAll("select").forEach((s, k) => {
          s.value = TAILLE_DEF[k];
          s.dispatchEvent(new Event("change"));
        });
      },
    },
    "Par défaut"
  );
  const tvaDef = h(
    "select",
    {},
    tauxAvec((PARAMS.devis || {}).tva_defaut).map(t => h("option", { value: t }, String(t).replace(".", ",") + " %"))
  );
  lie(DV_, "tva_defaut", tvaDef, "nombre");
  // taux de TVA proposés : modifiables (les lignes déjà faites gardent leur taux)
  let tauxEdites = lireTauxTva(DV_.taux_tva).map(String);
  const zoneTaux = h("div", { class: "taux-tva" });
  const majTvaDef = () => {
    const v = tvaDef.value,
      liste = lireTauxTva(tauxEdites.map(nombre));
    tvaDef.replaceChildren(...liste.map(t => h("option", { value: t }, String(t).replace(".", ",") + " %")));
    tvaDef.value = liste.map(String).includes(v) ? v : String(liste[0]);
  };
  const dessinerTaux = () => {
    zoneTaux.replaceChildren(
      ...tauxEdites.map((t, i) => {
        const inp = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(t), style: "width:60px" });
        inp.addEventListener("input", () => {
          tauxEdites[i] = inp.value;
          majTvaDef();
        });
        return h(
          "span",
          { class: "taux" },
          inp,
          h("span", {}, "%"),
          h(
            "button",
            {
              class: "icone",
              type: "button",
              title: "Retirer ce taux",
              disabled: tauxEdites.length <= 1,
              onclick: () => {
                tauxEdites.splice(i, 1);
                dessinerTaux();
                majTvaDef();
              },
            },
            "✕"
          )
        );
      }),
      h(
        "button",
        {
          class: "btn petit",
          type: "button",
          onclick: () => {
            tauxEdites.push("");
            dessinerTaux();
            zoneTaux.querySelector(".taux:last-of-type input").focus();
          },
        },
        "+ Taux"
      ),
      h(
        "button",
        {
          class: "btn petit",
          type: "button",
          title: "20 %, 10 %, 5,5 % et 0 %",
          onclick: () => {
            tauxEdites = TAUX_TVA_DEF.map(String);
            dessinerTaux();
            majTvaDef();
          },
        },
        "↺ Taux d'origine"
      )
    );
  };
  dessinerTaux();
  ch.push(() => {
    const liste = lireTauxTva(tauxEdites.filter(x => String(x).trim() !== "").map(nombre));
    DV_.taux_tva = liste;
  });
  const gratuit = h("input", { type: "checkbox" });
  lie(DV_, "mention_gratuit", gratuit, "case");

  // la mise en page (en-tête / pied) est enregistrée par son éditeur : on ne la renvoie pas d'ici
  delete DV_.mise_en_page;
  delete DV_.modeles_mise_en_page;
  delete DV_.mise_en_page_defaut;
  delete DV_.mise_en_page_facture;
  delete CA.familles;
  delete CA.familles_articles;
  delete CA.familles_ouvrages;
  delete CA.familles_operations; // (gérées dans Catalogue > Familles…)
  let initial = null; // état enregistré, pour prévenir en quittant si quelque chose n'est pas enregistré
  const etatReglages = () => {
    ch.forEach(f => f());
    return JSON.stringify([E, DV_, CA, G, CPT, FP, CPTF]);
  };
  let prochainEnregistre = Number(CPT.prochain) || 0;
  const enregistrer = async () => {
    const etat = etatReglages();
    if (typeof verifierChampsLibres === "function" && !verifierChampsLibres()) return;
    // numérotation : revenir en arrière casserait l'ordre des numéros (les numéros déjà pris seraient sautés, jamais réutilisés)
    if (
      Number(CPT.prochain) < prochainEnregistre &&
      !confirm(
        `Le prochain numéro passerait de ${prochainEnregistre} à ${CPT.prochain}.\n\nLes numéros déjà utilisés seront sautés (jamais deux fois le même numéro), mais les nouveaux devis ne se suivront plus dans l'ordre des dates.\n\nContinuer ?`
      )
    )
      return;
    try {
      PARAMS = await api("PUT", "/api/parametres", {
        entreprise: E,
        devis: DV_,
        catalogue: CA,
        general: G,
        facture: FP,
        compteurs: { devis: CPT, facture: CPTF },
        _maj_connue: (PARAMS && PARAMS.maj_parametres) || "",
      });
      initial = etat;
      prochainEnregistre = Number(CPT.prochain) || 0;
      if (typeof nomsEnregistres !== "undefined") nomsEnregistres.splice(0, 5, ...DV_.champs_libres);
      appliquerAffichage();
      toast("Paramètres enregistrés");
    } catch (er) {
      erreur(er);
    }
  };
  // conclusion par défaut
  const modeles = await api("GET", "/api/modeles?type=devis");
  const choixModeleDef = h(
    "select",
    {},
    h("option", { value: "" }, "— aucune (texte par défaut) —"),
    modeles.map(m => h("option", { value: m.nom }, m.nom))
  );
  lie(DV_, "modele_defaut", choixModeleDef);

  // taux de main d'œuvre
  CA.main_oeuvre = Array.isArray(CA.main_oeuvre) ? CA.main_oeuvre : [];
  const zoneMO = h("div", { class: "mo-taux" });
  const dessinerMO = () => {
    zoneMO.innerHTML = "";
    CA.main_oeuvre.forEach((t, k) => {
      const code = h("input", { type: "text", value: t.code || "", style: "width:90px;flex:none", placeholder: "code" });
      code.addEventListener("input", () => {
        t.code = code.value.trim();
      });
      const lib = h("input", { type: "text", value: t.libelle || "", placeholder: "libellé" });
      lib.addEventListener("input", () => {
        t.libelle = lib.value;
      });
      const taux = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(t.taux, 2), style: "width:90px" });
      taux.addEventListener("input", () => {
        t.taux = nombre(taux.value);
      });
      const def = h("input", { type: "radio", name: "mo-defaut", checked: CA.code_mo_defaut === t.code, title: "Taux par défaut" });
      def.addEventListener("change", () => {
        CA.code_mo_defaut = t.code;
      });
      zoneMO.append(
        h(
          "div",
          { class: "ech-ligne" },
          code,
          lib,
          taux,
          h("span", {}, "€ HT / h"),
          h("label", { class: "case sous" }, def, "par défaut"),
          h(
            "button",
            {
              class: "icone danger",
              title: "Retirer ce taux",
              onclick: () => {
                CA.main_oeuvre.splice(k, 1);
                dessinerMO();
              },
            },
            "✕"
          )
        )
      );
    });
    zoneMO.append(
      h(
        "button",
        {
          class: "btn petit",
          onclick: () => {
            CA.main_oeuvre.push({ code: "", libelle: "Main d'œuvre", taux: 50 });
            dessinerMO();
          },
        },
        "+ Taux"
      )
    );
  };
  dessinerMO();

  // bibliothèque de conclusions
  const zoneModeles = h("div");
  const dessinerModeles = async () => {
    const liste = await api("GET", "/api/modeles?type=devis");
    // la liste « par défaut » suit les conclusions ajoutées, renommées ou supprimées
    const choix = choixModeleDef.value;
    choixModeleDef.replaceChildren(
      h("option", { value: "" }, "— aucune (texte par défaut) —"),
      ...liste.map(m => h("option", { value: m.nom }, m.nom))
    );
    choixModeleDef.value = liste.some(m => m.nom === choix) ? choix : "";
    zoneModeles.innerHTML = "";
    zoneModeles.append(
      h(
        "table",
        { class: "resultats" },
        h(
          "tbody",
          {},
          liste.map(m =>
            h(
              "tr",
              {},
              h("td", { style: "font-weight:600" }, m.nom),
              h("td", { class: "sous" }, resumeEcheancier(m.echeancier) + (m.autoliquidation ? " · autoliquidation" : "")),
              h(
                "td",
                { style: "text-align:right;white-space:nowrap" },
                h("button", { class: "btn petit", onclick: () => fenetreModele(m, dessinerModeles) }, "Modifier"),
                " ",
                h(
                  "button",
                  {
                    class: "btn petit danger",
                    onclick: async () => {
                      if (!confirm(`Supprimer la conclusion « ${m.nom} » ? (Les devis déjà faits gardent leur texte.)`)) return;
                      try {
                        await api("DELETE", "/api/modeles/" + m.id);
                        dessinerModeles();
                      } catch (er) {
                        erreur(er);
                      }
                    },
                  },
                  "Supprimer"
                )
              )
            )
          )
        )
      ),
      h(
        "button",
        {
          class: "btn",
          style: "margin-top:8px",
          onclick: () =>
            fenetreModele({ type_doc: "devis", nom: "", contenu: "", echeancier: null, autoliquidation: null }, dessinerModeles),
        },
        "+ Nouvelle conclusion"
      )
    );
  };
  await dessinerModeles();
  // conclusions des factures, des factures d'acompte et des avoirs : la ★ de chaque sorte est proposée par défaut
  const zoneModelesFact = h("div");
  const SORTES = [
    ["facture", "Facture"],
    ["acompte", "Facture d'acompte"],
    ["situation", "Facture de situation"],
    ["avoir", "Avoir"],
  ];
  const dessinerModelesFact = async () => {
    const liste = await api("GET", "/api/modeles?type=facture,acompte,situation,avoir");
    const premier = {};
    liste.forEach(m => {
      const k = m.type_doc + "/" + (m.autoliquidation ? 1 : 0);
      if (!(k in premier)) premier[k] = m.id;
    });
    zoneModelesFact.replaceChildren(
      h(
        "table",
        { class: "resultats" },
        h(
          "tbody",
          {},
          liste.map(m => {
            const defaut = premier[m.type_doc + "/" + (m.autoliquidation ? 1 : 0)] === m.id;
            return h(
              "tr",
              {},
              h(
                "td",
                { style: "width:30px" },
                h(
                  "button",
                  {
                    class: "icone" + (defaut ? " etoile-active" : ""),
                    title: defaut ? "Proposée par défaut" : "Proposer celle-ci par défaut",
                    onclick: async () => {
                      try {
                        await api("POST", `/api/modeles/${m.id}/defaut`);
                        dessinerModelesFact();
                      } catch (er) {
                        erreur(er);
                      }
                    },
                  },
                  defaut ? "★" : "☆"
                )
              ),
              h("td", { style: "font-weight:600" }, m.nom),
              h(
                "td",
                { class: "sous" },
                (SORTES.find(x => x[0] === m.type_doc) || [0, m.type_doc])[1] + (m.autoliquidation ? " · autoliquidation" : "")
              ),
              h(
                "td",
                { style: "text-align:right;white-space:nowrap" },
                h("button", { class: "btn petit", onclick: () => fenetreModele(m, dessinerModelesFact) }, "Modifier"),
                " ",
                h(
                  "button",
                  {
                    class: "btn petit danger",
                    onclick: async () => {
                      if (!confirm(`Supprimer la conclusion « ${m.nom} » ? (Les factures déjà faites gardent leur texte.)`)) return;
                      try {
                        await api("DELETE", "/api/modeles/" + m.id);
                        dessinerModelesFact();
                      } catch (er) {
                        erreur(er);
                      }
                    },
                  },
                  "Supprimer"
                )
              )
            );
          })
        )
      ),
      h(
        "button",
        {
          class: "btn",
          style: "margin-top:8px",
          onclick: () =>
            fenetreModele({ type_doc: "facture", nom: "", contenu: "", echeancier: null, autoliquidation: 0 }, dessinerModelesFact),
        },
        "+ Nouvelle conclusion de facture"
      ),
      h(
        "p",
        { class: "aide" },
        "★ : la conclusion mise dans les nouvelles factures (une par sorte, avec ou sans autoliquidation). Champs utiles : {{type_operation}}, {{date_travaux}}, {{date_echeance}}, {{acquittee}}…"
      )
    );
  };
  await dessinerModelesFact();

  const aPropos = h("div", { class: "encadre" }, h("p", { style: "margin:0" }, "…"));
  api("GET", "/api/sante")
    .then(r => {
      aPropos.innerHTML = "";
      ajouterA(
        aPropos,
        h(
          "p",
          { style: "margin-top:0;display:flex;gap:12px;align-items:center" },
          h("b", {}, "DF artisan version " + r.version),
          h("button", { class: "btn principal petit", type: "button", onclick: () => fenetreMiseAJour() }, "⟳ Mettre à jour…")
        ),
        h(
          "p",
          {},
          "DF artisan (« Devis Facture artisan », anciennement BatiDevis) : logiciel de devis et de factures créé par Jérôme Guillon, développé avec Claude. Il fonctionne entièrement sur ce PC, sans abonnement."
        ),
        h(
          "p",
          {},
          "Inspiré du logiciel Batifree, il a été réalisé quand Batifree a arrêté les mises à jour de son logiciel, au moment du passage à la facturation électronique."
        ),
        h(
          "p",
          { class: "sous" },
          "Gratuit, y compris pour votre entreprise, et modifiable. Interdit à la vente, à la location et à tout usage payant ; une version modifiée ou reprise doit citer DF artisan et son auteur. Voir le fichier LICENCE.txt du dossier de DF artisan."
        ),
        h("p", { class: "sous", style: "margin-bottom:0" }, "Données : ", h("code", {}, r.base))
      );
      // (programmes à part, installés à côté : leur version)
      const autres = h("p", { class: "sous", style: "margin:4px 0 0" });
      aPropos.append(autres);
      (typeof glEtat === "function" ? glEtat(true) : Promise.resolve(null))
        .catch(() => null)
        .then(gl => {
          autres.textContent = "Grammalecte : " + (gl && gl.installe ? "version " + (gl.version || "?") : "non installé");
        });
    })
    .catch(() => {});
  const sauvegarde = async () => {
    try {
      const r = await api("POST", "/api/sauvegarde");
      toast("Sauvegarde faite" + (r.copie ? " (+ copie)" : ""));
    } catch (er) {
      erreur(er);
    }
  };

  // cadres : trait, couleur, arrondi, fond ; réglés à côté du texte concerné (sans réglage : comme aujourd'hui)
  // (les zones de l'en-tête et du pied se règlent dans l'éditeur de mise en page)
  DV_.cadres = DV_.cadres && typeof DV_.cadres === "object" ? DV_.cadres : {};
  // (cadre de la conclusion des factures : au départ, le même que celui des devis)
  DV_.cadres = DV_.cadres || {};
  if (!DV_.cadres.conclusion_facture && DV_.cadres.conclusion) DV_.cadres.conclusion_facture = Object.assign({}, DV_.cadres.conclusion);
  const reglageCadre = cle => {
    const z = ZONES_CADRES.find(x => x.cle === cle);
    const c = Object.assign({ trait: z.trait, couleur: "#000000", arrondi: z.arrondi, fond: "" }, DV_.cadres[z.cle] || {});
    const trait = h(
      "select",
      { title: "Trait du cadre" },
      [
        [0, "Aucun"],
        [0.5, "Fin (0,5 pt)"],
        [0.9, "Normal (0,9 pt)"],
        [1.5, "Épais (1,5 pt)"],
        [2.2, "Très épais (2,2 pt)"],
      ].map(([v, l]) => h("option", { value: v }, l))
    );
    trait.value = String(c.trait);
    if (trait.value !== String(c.trait)) {
      trait.append(h("option", { value: c.trait }, versChamp(c.trait) + " pt"));
      trait.value = String(c.trait);
    }
    const couleur = h("input", { type: "color", value: c.couleur || "#000000", title: "Couleur du trait" });
    const arrondi = h("input", {
      type: "text",
      class: "nombre",
      inputmode: "decimal",
      value: versChamp(c.arrondi),
      title: "Arrondi des coins (mm)",
      style: "width:50px",
    });
    const avecFond = h("input", { type: "checkbox", checked: !!c.fond, title: "Couleur de fond" });
    const fond = h("input", { type: "color", value: c.fond || "#f2f2f2", title: "Couleur de fond" });
    const apercu = h("span", { class: "apercu-cadre mini" });
    const lire = () => ({
      trait: nombre(trait.value),
      couleur: couleur.value,
      arrondi: Math.max(0, nombre(arrondi.value)),
      fond: avecFond.checked ? fond.value : "",
    });
    const maj = () => {
      const v = lire();
      apercu.style.border = v.trait ? `${v.trait * 1.33}px solid ${v.couleur}` : "1px dashed #c9ced8";
      apercu.style.borderRadius = v.arrondi * 3.78 + "px";
      apercu.style.background = v.fond || "#fff";
    };
    [trait, couleur, arrondi, avecFond, fond].forEach(x => {
      x.addEventListener("input", maj);
      x.addEventListener("change", maj);
    });
    fond.addEventListener("input", () => {
      avecFond.checked = true;
      maj();
    });
    maj();
    ch.push(() => {
      const v = lire();
      const parDefaut = v.trait === z.trait && v.arrondi === z.arrondi && v.couleur.toLowerCase() === "#000000" && !v.fond;
      if (parDefaut) delete DV_.cadres[z.cle];
      else DV_.cadres[z.cle] = v;
    });
    const reset = h(
      "button",
      {
        class: "icone",
        type: "button",
        title: "Comme le modèle d'origine",
        onclick: () => {
          trait.value = String(z.trait);
          couleur.value = "#000000";
          arrondi.value = versChamp(z.arrondi);
          avecFond.checked = false;
          maj();
        },
      },
      "↺"
    );
    return h(
      "div",
      { class: "large reglage-cadre" },
      apercu,
      h("span", { class: "sous" }, "Cadre imprimé :"),
      trait,
      couleur,
      h("span", { class: "sous" }, "arrondi"),
      arrondi,
      h("span", { class: "sous" }, "mm"),
      h("label", { class: "case" }, avecFond, "fond"),
      fond,
      reset
    );
  };
  // cadres de l'en-tête / du pied réglés avant les modèles de mise en page : encore appliqués au modèle d'origine
  const anciensCadres = ["emetteur", "destinataire", "cartouche", "pied"].filter(k => DV_.cadres[k]);
  const noteAnciensCadres = anciensCadres.length
    ? h(
        "div",
        { class: "encadre", style: "margin-top:8px" },
        h(
          "span",
          {},
          "Cadres réglés autrefois sur l'en-tête ou le pied (" +
            anciensCadres.map(k => ZONES_CADRES.find(z => z.cle === k).lib.toLowerCase()).join(", ") +
            ") : ils restent imprimés avec le modèle d'origine. Ils se règlent maintenant dans l'éditeur (un modèle créé à partir du modèle d'origine les reprend). "
        ),
        h(
          "button",
          {
            class: "btn petit",
            type: "button",
            onclick: ev => {
              anciensCadres.forEach(k => delete DV_.cadres[k]);
              ev.target.parentNode.remove();
              toast("Retirés : cliquez sur Enregistrer");
            },
          },
          "Les retirer"
        )
      )
    : null;

  // modèles de mise en page (en-tête / pied) : une bibliothèque commune ; le modèle des devis se choisit dans la
  // catégorie Devis, celui des factures dans la catégorie Factures (pas encore choisi = celui des devis)
  const blocModelesMEP = h("div", { class: "encadre" }),
    blocModelesMEPFact = h("div", { class: "encadre" });
  const dessinerModelesMEP = async () => {
    const dv = (await api("GET", "/api/parametres")).devis || {};
    const mods = Array.isArray(dv.modeles_mise_en_page) ? dv.modeles_mise_en_page.filter(m => m && m.id) : [];
    const defaut = mods.some(m => m.id === dv.mise_en_page_defaut) ? dv.mise_en_page_defaut : "";
    const factChoisi = dv.mise_en_page_facture !== undefined && dv.mise_en_page_facture !== null;
    const defautFact = factChoisi ? (mods.some(m => m.id === dv.mise_en_page_facture) ? dv.mise_en_page_facture : "") : defaut;
    const bloc = fact => {
      const choisi = fact ? defautFact : defaut;
      const doc = fact ? "&doc=facture" : "";
      const choisir = async id => {
        try {
          majVersionParams(
            await api("PUT", "/api/parametres", { devis: fact ? { mise_en_page_facture: id } : { mise_en_page_defaut: id } })
          );
          toast((fact ? "Modèle des factures : " : "Modèle des devis : ") + (id ? mods.find(m => m.id === id).nom : "modèle d'origine"));
          dessinerModelesMEP();
        } catch (er) {
          erreur(er);
        }
      };
      const ligne = (id, nom, sous) =>
        h(
          "tr",
          {},
          h(
            "td",
            { style: "width:34px" },
            h("input", {
              type: "radio",
              name: fact ? "mep-facture" : "mep-defaut",
              checked: id === choisi,
              title: fact ? "Modèle utilisé pour imprimer les factures et les avoirs" : "Modèle utilisé pour imprimer les devis",
              onchange: () => choisir(id),
            })
          ),
          h(
            "td",
            {},
            h("b", {}, nom),
            sous ? h("div", { class: "sous" }, sous) : null,
            id !== "" && (fact ? id === defaut : id === defautFact)
              ? h("div", { class: "sous" }, fact ? "sert aussi aux devis" : "sert aussi aux factures")
              : null
          ),
          h(
            "td",
            { style: "text-align:right;white-space:nowrap" },
            h(
              "button",
              { class: "btn petit", onclick: () => window.open("/mise-en-page.html?modele=" + (id || "origine") + doc, "_blank") },
              id ? "Modifier" : "Voir / partir de ce modèle"
            ),
            " ",
            id
              ? h(
                  "button",
                  {
                    class: "btn petit danger",
                    onclick: async () => {
                      const utilise = [id === defaut ? "devis" : "", id === defautFact ? "factures" : ""].filter(Boolean);
                      if (
                        !confirm(
                          `Supprimer le modèle « ${nom} » ?` +
                            (utilise.length ? `\nLes ${utilise.join(" et les ")} reprendront le modèle d'origine.` : "")
                        )
                      )
                        return;
                      try {
                        majVersionParams(
                          await api("PUT", "/api/parametres", {
                            devis: Object.assign(
                              { modeles_mise_en_page: mods.filter(m => m.id !== id) },
                              id === defaut ? { mise_en_page_defaut: "" } : {},
                              id === defautFact && factChoisi ? { mise_en_page_facture: "" } : {}
                            ),
                          })
                        );
                        dessinerModelesMEP();
                      } catch (er) {
                        erreur(er);
                      }
                    },
                  },
                  "Supprimer"
                )
              : null
          )
        );
      return [
        h(
          "p",
          { style: "margin-top:0" },
          fact
            ? "Le modèle coché sert à imprimer les factures et les avoirs" +
                (factChoisi ? "." : " (aucun choisi pour l'instant : c'est celui des devis).") +
                " L'éditeur montre la feuille avec votre dernière facture. Sur une facture, le cartouche, la bande orange et le bas en deux colonnes restent ceux des factures. Une facture validée garde la mise en page du jour de sa validation."
            : "Le modèle coché sert à imprimer les devis. L'éditeur montre la feuille : en-tête et pied de page (zones à déplacer, zones de texte, cadres), tableau des lignes (colonnes, traits, avec un exemple) et bas de chaque page (numéro de page, rappel du n°). Enregistrez le résultat sous un nom."
        ),
        h(
          "table",
          { class: "resultats" },
          h(
            "tbody",
            {},
            ligne(
              "",
              "Modèle d'origine",
              "votre mise en page Batifree : en-tête, tableau et pied d'origine, toujours disponible (ne se modifie pas)"
            ),
            mods.map(m => ligne(m.id, m.nom))
          )
        ),
        h(
          "div",
          { style: "display:flex;gap:10px;margin-top:8px;align-items:center" },
          h(
            "button",
            { class: "btn principal", type: "button", onclick: () => window.open("/mise-en-page.html?modele=origine" + doc, "_blank") },
            "+ Nouveau modèle (à partir du modèle d'origine)"
          ),
          h(
            "button",
            { class: "btn petit", type: "button", title: "Après avoir enregistré dans l'éditeur", onclick: () => dessinerModelesMEP() },
            "⟳ Actualiser la liste"
          )
        ),
      ];
    };
    blocModelesMEP.replaceChildren(...bloc(false));
    blocModelesMEPFact.replaceChildren(...bloc(true));
  };
  dessinerModelesMEP().catch(erreur);
  window.addEventListener("focus", () => {
    if (blocModelesMEP.isConnected) dessinerModelesMEP().catch(() => {});
  });

  // champs libres : 5 noms ; le champ apparaît dans les devis quand il a un nom, et s'utilise dans les textes avec {{libre1}}…
  DV_.champs_libres = Array.isArray(DV_.champs_libres) ? DV_.champs_libres.slice(0, 5) : [];
  while (DV_.champs_libres.length < 5) DV_.champs_libres.push("");
  const nomsEnregistres = DV_.champs_libres.slice();
  let usageLibres = {};
  const infosUsage = [];
  const champsLibres = h(
    "div",
    { class: "grille" },
    DV_.champs_libres.map((n, i) => {
      const inp = h("input", { type: "text", placeholder: "ex. N° de bon de commande", class: "nom-champ-libre", "data-i": i });
      inp.value = n || "";
      ch.push(() => {
        DV_.champs_libres[i] = inp.value.trim();
      });
      const info = h("span", { class: "aide" });
      infosUsage.push(info);
      return h("label", { class: "champ" }, h("span", {}, "Champ libre " + (i + 1) + " — {{libre" + (i + 1) + "}}"), inp, info);
    })
  );
  api("GET", "/api/champs-libres/usage")
    .then(u => {
      usageLibres = u;
      infosUsage.forEach((el, i) => {
        const n = u["libre" + (i + 1)] || 0;
        el.textContent = n ? `rempli dans ${n} devis` : "";
      });
    })
    .catch(() => {});
  /** avant d'enregistrer : un champ déjà rempli dans des devis, renommé ou retiré → on prévient */
  const verifierChampsLibres = () => {
    const touches = [];
    DV_.champs_libres.forEach((n, i) => {
      const avant = String(nomsEnregistres[i] || "").trim(),
        apres = String(n || "").trim(),
        nb = usageLibres["libre" + (i + 1)] || 0;
      if (nb && avant !== apres)
        touches.push(
          `- champ ${i + 1} « ${avant || "sans nom"} » ${apres ? "renommé « " + apres + " »" : "retiré"} : rempli dans ${nb} devis`
        );
    });
    if (!touches.length) return true;
    return confirm(
      "Champs libres déjà utilisés :\n" +
        touches.join("\n") +
        "\n\nLes devis concernés gardent leur valeur (elle s'imprime toujours) et l'ancien nom y reste indiqué." +
        "\nPour une information différente, utilisez plutôt un champ libre vide.\n\nEnregistrer quand même ?"
    );
  };
  // deux onglets : les documents (tout ce qui s'imprime) et le reste
  const ongletEntreprise = h(
    "div",
    { "data-onglet": "entreprise" },
    h("p", { class: "aide", style: "margin-top:0" }, "Les coordonnées de votre entreprise, imprimées sur les devis et les factures."),
    h("h3", {}, "Coordonnées"),
    h(
      "div",
      { class: "grille" },
      h(
        "div",
        { class: "large", style: "display:flex;gap:12px;align-items:center" },
        imgLogo,
        h("button", { class: "btn", onclick: () => fichierLogo.click() }, "Changer le logo…"),
        h(
          "button",
          {
            class: "btn danger",
            onclick: () => {
              E.logo = "";
              imgLogo.classList.add("cache");
            },
          },
          "Retirer"
        ),
        fichierLogo
      ),
      e("Forme juridique", E, "forme"),
      e("Nom commercial", E, "nom_commercial", { classe: "double" }),
      e("Activité (sous le logo)", E, "activite", { classe: "double" }),
      e("Dirigeant", E, "dirigeant"),
      e("Adresse", E, "adresse", { classe: "double" }),
      eCpE,
      eVilleE,
      e("Téléphone", E, "telephone"),
      e("E-mail", E, "email", { classe: "double" }),
      e("N° TVA", E, "tva_intra"),
      e("SIRET", E, "siret"),
      e("SIREN", E, "siren"),
      e("RM", E, "rm"),
      e("IBAN", E, "iban", { classe: "double" }),
      e("BIC", E, "bic"),
      e("Adresse de facturation électronique (facultatif)", E, "adresse_fe", { classe: "double", placeholder: "vide = votre SIREN" })
    )
  );
  // Personnalisation des documents : Devis, Factures, puis ce qui est commun aux deux
  const ongletDocs = h(
    "div",
    { "data-onglet": "docs" },
    h(
      "div",
      { class: "encadre", style: "display:flex;gap:12px;align-items:center;margin-bottom:12px" },
      h(
        "span",
        { style: "flex:1" },
        "Un doute sur un réglage de l'impression ? Ce bouton remet l'impression des devis comme à l'origine : cadres des textes et modèle d'origine (en-tête, tableau des lignes, pied, pages). Vos textes, vos coordonnées et vos modèles enregistrés ne changent pas."
      ),
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: async () => {
            if (
              !confirm(
                "Remettre l'impression des devis comme à l'origine ?\n\n- cadres de tous les textes : comme à l'origine\n- mise en page : modèle d'origine (en-tête, tableau des lignes, pied, pages) ; vos modèles restent dans la liste\n\nLes autres modifications non enregistrées de cette page seront perdues."
              )
            )
              return;
            try {
              PARAMS = await api("PUT", "/api/parametres", { devis: { cadres: {}, mise_en_page_defaut: "" } });
              avantDeQuitter = null;
              toast("Impression remise comme à l'origine");
              aller("reglages");
            } catch (er) {
              erreur(er);
            }
          },
        },
        "↺ Impression d'origine"
      )
    ),
    h("h3", {}, "Devis"),
    h(
      "div",
      { class: "grille" },
      h("div", { class: "large sous-titre-reglage" }, "Mise en page des devis : en-tête, tableau des lignes, pied de page"),
      h("div", { class: "large" }, blocModelesMEP, noteAnciensCadres),
      h("label", { class: "case large" }, gratuit, "Mention « Devis gratuit »"),
      h(
        "div",
        { class: "large" },
        h("span", { class: "sous", style: "font-weight:500" }, "Texte du cadre de signature (« Bon pour accord »)"),
        signatureTa
      ),
      reglageCadre("signature"),
      h(
        "div",
        { class: "large sous-titre-reglage titre-avec-bouton" },
        "Mentions en bas du devis",
        h(
          "button",
          {
            class: "btn petit",
            type: "button",
            title: "Ouvre la mise en page des devis, sur le pied de page",
            onclick: () => window.open("/mise-en-page.html?zone=mentions", "_blank"),
          },
          "👁 Voir les mentions sur le devis"
        )
      ),
      e("Mentions en bas du devis", E, "mentions_pied", { zone: true, rows: 3, classe: "large" }),
      e("Mention avenant", E, "mention_avenant", { classe: "large" }),
      avecChamps(
        "Encadré TVA réduite pour le devis, titre compris (imprimé quand la case « Mention TVA réduite » du devis est cochée)",
        tvaRedTa
      ),
      reglageCadre("tva_reduite"),
      h("div", { class: "large sous-titre-reglage" }, "Conclusions des devis"),
      h("label", { class: "champ double" }, h("span", {}, "Conclusion des nouveaux devis (par défaut)"), choixModeleDef),
      h("div", { class: "large" }, zoneModeles),
      reglageCadre("conclusion"),
      h(
        "p",
        { class: "aide large" },
        "Choisies dans chaque devis (liste « Modèle de conclusion »). Une conclusion peut aussi régler l'échéancier d'acomptes et l'autoliquidation. Les conclusions s'enregistrent tout de suite ; le choix par défaut et le cadre, avec « Enregistrer »."
      )
    ),
    h("h3", {}, "Factures"),
    h(
      "div",
      { class: "grille" },
      h("div", { class: "large sous-titre-reglage" }, "Mise en page des factures : en-tête, tableau des lignes, pied de page"),
      h("div", { class: "large" }, blocModelesMEPFact),
      (() => {
        const cb = h("input", { type: "checkbox" });
        lie(FP, "tva_debits", cb, "case");
        return h(
          "label",
          {
            class: "case large",
            title:
              "Mention obligatoire si vous avez opté pour la TVA d'après les débits (sinon, ne cochez pas) : {{tva_debits}} dans la conclusion",
          },
          cb,
          "J'ai opté pour le paiement de la TVA d'après les débits (mention sur les factures)"
        );
      })(),
      e("Mentions en bas des factures", E, "mentions_pied_facture", { zone: true, rows: 2, classe: "large" }),
      e("Escompte, indemnité de recouvrement et pénalités de retard (obligatoires)", E, "mention_penalites", {
        zone: true,
        classe: "large",
      }),
      avecChamps("Encadré TVA réduite des factures (à la place de la signature, à droite ; même cadre que celui du devis)", tvaRedFactTa),
      (() => {
        const sel = h(
          "select",
          {},
          NATURES.map(([k, v]) => h("option", { value: k }, v))
        );
        lie(FP, "nature_operation", sel);
        return h("label", { class: "champ double" }, h("span", {}, "Type d'opération par défaut (mention obligatoire)"), sel);
      })(),
      (() => {
        const cb = h("input", { type: "checkbox", checked: FP.avert_tva_reduite !== false });
        cb.addEventListener("change", () => {
          FP.avert_tva_reduite = cb.checked;
        });
        return h(
          "label",
          {
            class: "case large",
            title:
              "À la validation d'une facture avec des lignes à 10 % ou 5,5 % : rappel si le type d'opération n'est pas « prestation de services » (BOFiP BOI-TVA-LIQ-30-20-90-20, § 1 et § 40)",
          },
          cb,
          "Rappel du type d'opération (prestation de services) pour les factures à 10 % ou 5,5 %"
        );
      })(),
      h("div", { class: "large sous-titre-reglage" }, "Tampon « Payée » et signature"),
      blocTamponPaye(FP),
      h("div", { class: "large sous-titre-reglage" }, "Conclusions des factures"),
      h("div", { class: "large" }, zoneModelesFact),
      reglageCadre("conclusion_facture")
    ),
    h("h3", {}, "Éléments communs aux devis et aux factures"),
    h(
      "div",
      { class: "grille" },
      h(
        "div",
        { class: "champ large" },
        h("span", {}, "Couleur et taille des lots à l'impression : titre et total (couleur aussi dans l'étude)"),
        ajouterA(h("div", { style: "display:flex;gap:22px;align-items:center;flex-wrap:wrap" }), choixCouleurs, boutonCouleursDef)
      ),
      (() => {
        // texte des lignes et bas de page à l'impression
        if (DV_.taille_lignes === undefined) DV_.taille_lignes = 11;
        if (DV_.espace_lignes === undefined) DV_.espace_lignes = 1.2;
        if (DV_.bas_sous_conclusion === undefined) DV_.bas_sous_conclusion = "auto";
        const taille = h(
          "select",
          { style: "width:auto" },
          [10, 10.5, 11, 11.5, 12].map(t =>
            h("option", { value: t }, String(t).replace(".", ",") + " pt" + (t === 12 ? " (comme avant)" : ""))
          )
        );
        lie(DV_, "taille_lignes", taille, "nombre");
        const espace = h(
          "select",
          { style: "width:auto" },
          [
            [0.6, "Serré"],
            [1.2, "Normal"],
            [2.4, "Large (comme avant)"],
          ].map(([v, l]) => h("option", { value: v }, l))
        );
        lie(DV_, "espace_lignes", espace, "nombre");
        const retraitCb = h("input", { type: "checkbox" });
        lie(DV_, "retrait_lots", retraitCb, "case");
        const bas = h(
          "select",
          { style: "width:auto" },
          [
            ["auto", "remontés sous la conclusion s'ils sont sur une 2e page"],
            ["toujours", "toujours juste sous la conclusion"],
            ["jamais", "toujours en bas de la page"],
          ].map(([v, l]) => h("option", { value: v }, l))
        );
        lie(DV_, "bas_sous_conclusion", bas);
        return h(
          "div",
          { class: "champ large" },
          h("span", {}, "Texte des lignes à l'impression"),
          h(
            "div",
            { style: "display:flex;gap:18px;align-items:center;flex-wrap:wrap" },
            h("label", { class: "case" }, "Taille de la description", taille),
            h("label", { class: "case" }, "Espace entre les lignes", espace),
            h("label", { class: "case" }, retraitCb, "Décaler vers la droite les ouvrages sous un lot")
          ),
          h(
            "div",
            { style: "display:flex;gap:8px;align-items:center;margin-top:8px" },
            h("span", {}, "Textes du bas de page (mentions, banque…) :"),
            bas
          )
        );
      })(),
      e("Assurance décennale", E, "assurance", { zone: true, classe: "large" }),
      e("Mention forme juridique", E, "mention_forme", { classe: "large" }),
      avecChamps("Mention d'autoliquidation (sous-traitance)", autoliqTa),
      h(
        "div",
        { class: "large", style: "display:flex;gap:12px;align-items:center;flex-wrap:wrap" },
        h(
          "label",
          { class: "case" },
          feuilleTva,
          "Ajouter la « Feuille d'information pour la TVA à taux réduit pour le client » (conditions du taux réduit) en dernière page"
        ),
        h("button", { class: "btn petit", type: "button", onclick: () => fenetreFeuilleTva() }, "✎ Modifier la feuille…")
      ),
      e("Introduction par défaut (texte simple)", DV_, "note_entete", { classe: "large" }),
      reglageCadre("intro"),
      avecChamps("Texte complémentaire par défaut", libreTa),
      reglageCadre("texte_libre"),
      h(
        "p",
        { class: "aide large" },
        "Ces textes servent pour les NOUVEAUX devis et factures ; chacun garde sa propre copie, modifiable. Les cadres, eux, s'appliquent à l'impression de tous les documents."
      )
    )
  );
  // Paramètres : numérotation des devis et des factures, valeurs par défaut, PDF, champs libres
  const eProchainF = e("Prochain n° de facture", CPTF, "prochain", {
    nombre: true,
    aide: "Attribué à la validation. Les avoirs prennent aussi ce numéro (une seule suite). Suite de Batifree : le numéro qui suit votre dernière facture Batifree.",
  });
  const ongletDevis = h(
    "div",
    { "data-onglet": "devis" },
    h("h3", {}, "Devis"),
    h(
      "div",
      { class: "grille" },
      e("Préfixe des devis", CPT, "prefixe"),
      e("Prochain numéro", CPT, "prochain", { nombre: true, aide: "Le prochain devis prendra ce numéro." }),
      e("Validité par défaut (jours)", DV_, "validite_jours", { nombre: true }),
      editeurARemplir(DV_, "requis_devis", false)
    ),
    h("h3", {}, "Factures"),
    h(
      "div",
      { class: "grille" },
      e("Préfixe des factures", CPTF, "prefixe"),
      eProchainF,
      e("Délai de paiement par défaut (jours)", FP, "delai_paiement", {
        nombre: true,
        aide: "Pour la date « Paiement au plus tard le » des nouvelles factures.",
      }),
      editeurARemplir(DV_, "requis_facture", true),
      h("div", { class: "large sous-titre-reglage" }, "Supprimer la dernière facture validée"),
      blocSupprimerFacture(n => {
        CPTF.prochain = n;
        const i = eProchainF.querySelector("input");
        if (i) i.value = n;
      })
    ),
    h("h3", {}, "Documents libres (attestations, formulaires…)"),
    h(
      "div",
      { class: "grille" },
      e("Nom de l'onglet des documents libres", CA, "nom_onglet_documents", {
        placeholder: "Documents",
        aide: "Onglet du Catalogue où sont rangés les modèles d'attestations, de formulaires… (documents libres).",
      }),
      (() => {
        const cb = h("input", { type: "checkbox" });
        if (CA.documents_libres_actif === undefined) CA.documents_libres_actif = true;
        lie(CA, "documents_libres_actif", cb, "case");
        return h(
          "label",
          {
            class: "case",
            title:
              "Décoché : l'onglet du Catalogue et les boutons disparaissent ; les modèles déjà faits sont gardés et reviennent si vous recochez.",
          },
          cb,
          "Documents libres (attestations, formulaires…) : fonction activée"
        );
      })(),
      (() => {
        const cb = h("input", { type: "checkbox" });
        if (CA.documents_libres_bouton === undefined) CA.documents_libres_bouton = true;
        lie(CA, "documents_libres_bouton", cb, "case");
        return h("label", { class: "case" }, cb, "Bouton « 📄 Document… » dans la fiche des devis et des factures");
      })()
    ),
    h("h3", {}, "Valeurs par défaut diverses"),
    h(
      "div",
      { class: "grille" },
      e("Marge fourniture par défaut", CA, "coef_marge_defaut", {
        nombre: true,
        aide: "Pour les nouveaux articles du catalogue. Taux de main d'œuvre : Catalogue > Main d'œuvre.",
      }),
      e("Unité par défaut des ouvrages", DV_, "unite_defaut", { aide: "Nouveaux ouvrages, lignes libres et ouvrages du catalogue." }),
      e("Unité par défaut des fournitures", DV_, "unite_fourniture_defaut", {
        placeholder: "U",
        aide: "Nouvelles fournitures (compositions) et articles du catalogue.",
      }),
      h("div", { class: "large sous-titre-reglage" }, "Étude des devis et factures"),
      (() => {
        const cb = h("input", { type: "checkbox" });
        lie(DV_, "premiere_ligne_gras", cb, "case");
        cb.addEventListener("change", () => appliquerAffichageEtude(Object.assign({}, DV_, { premiere_ligne_gras: cb.checked })));
        return h(
          "label",
          { class: "case large" },
          cb,
          "Première ligne de la désignation des ouvrages toujours en gras (à l'écran et à l'impression ; une facture déjà validée garde sa présentation)"
        );
      })(),
      h(
        "div",
        { class: "large", style: "display:flex;flex-wrap:wrap;gap:14px;align-items:end" },
        h(
          "span",
          { style: "flex-basis:100%;font-size:12.5px;font-weight:600" },
          "Couleurs, police et taille du texte dans l'étude, à l'écran seulement (le devis imprimé ne change pas) :"
        ),
        ...COULEURS_ETUDE.map(([k, lib, def]) => {
          const i = h("input", { type: "color", value: DV_[k] || def, style: "width:46px;height:28px;padding:1px" });
          ch.push(() => {
            DV_[k] = i.value.toLowerCase() === def ? "" : i.value;
          });
          i.addEventListener("input", () => appliquerAffichageEtude(Object.assign({}, DV_, { [k]: i.value })));
          return h("label", { class: "champ", style: "align-items:center" }, h("span", {}, lib), i);
        }),
        (() => {
          const sel = h(
            "select",
            {},
            [
              ["", "Police habituelle"],
              ["Arial, sans-serif", "Arial"],
              ["Calibri, Carlito, sans-serif", "Calibri"],
              ["Tahoma, Verdana, sans-serif", "Tahoma"],
              ["Verdana, sans-serif", "Verdana"],
              ["'Segoe UI', sans-serif", "Segoe UI"],
              ["'Times New Roman', serif", "Times New Roman"],
              ["Georgia, serif", "Georgia"],
              ["'Comic Sans MS', 'Comic Sans', cursive", "Comic Sans MS"],
              ["'Trebuchet MS', sans-serif", "Trebuchet MS"],
              ["'Century Gothic', sans-serif", "Century Gothic"],
              ["'Courier New', monospace", "Courier New"],
            ].map(([v, l]) => h("option", { value: v }, l))
          );
          lie(DV_, "etude_police", sel);
          sel.addEventListener("change", () => appliquerAffichageEtude(Object.assign({}, DV_, { etude_police: sel.value })));
          return h("label", { class: "champ" }, h("span", {}, "Police"), sel);
        })(),
        (() => {
          const sel = h(
            "select",
            {},
            [["", "Taille habituelle"], ...[12, 13, 14, 15, 16, 17, 18].map(t => [String(t), t + " px"])].map(([v, l]) =>
              h("option", { value: v }, l)
            )
          );
          sel.value = DV_.etude_taille ? String(DV_.etude_taille) : "";
          ch.push(() => {
            DV_.etude_taille = sel.value ? Number(sel.value) : "";
          });
          sel.addEventListener("change", () => appliquerAffichageEtude(Object.assign({}, DV_, { etude_taille: sel.value })));
          return h("label", { class: "champ" }, h("span", {}, "Taille"), sel);
        })(),
        h(
          "button",
          {
            class: "btn petit",
            type: "button",
            onclick: e => {
              const b = e.currentTarget.parentElement;
              b.querySelectorAll("input[type=color]").forEach((i, k) => {
                i.value = COULEURS_ETUDE[k][2];
                i.dispatchEvent(new Event("input"));
              });
              b.querySelectorAll("select").forEach(x => {
                x.value = "";
                x.dispatchEvent(new Event("change"));
              });
            },
          },
          "Couleurs d'origine"
        )
      ),
      h("div", { class: "large sous-titre-reglage" }, "TVA"),
      h(
        "div",
        { class: "champ large" },
        h("span", {}, "Taux de TVA proposés dans les listes (les lignes déjà faites gardent leur taux)"),
        zoneTaux
      ),
      h("label", { class: "champ" }, h("span", {}, "TVA par défaut"), tvaDef),
      h("div", { class: "large sous-titre-reglage" }, "Divers"),
      (() => {
        const cb = h("input", { type: "checkbox" });
        if (DV_.enregistrement_auto === undefined) DV_.enregistrement_auto = true;
        lie(DV_, "enregistrement_auto", cb, "case");
        return h(
          "label",
          {
            class: "case large",
            title:
              "Décoché : un bouton « Enregistrer » (ou Ctrl+S) ; en quittant un devis ou une facture modifiés, DF artisan demande s'il faut enregistrer",
          },
          cb,
          "Enregistrer automatiquement les devis et les factures pendant la saisie"
        );
      })(),
      (() => {
        const sel = h(
          "select",
          {},
          ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"].map(
            (m, i) => h("option", { value: i + 1 }, m)
          )
        );
        if (!E.debut_exercice) E.debut_exercice = 1;
        lie(E, "debut_exercice", sel, "nombre");
        return h(
          "label",
          { class: "champ" },
          h("span", {}, "Début de l'exercice comptable"),
          sel,
          h("span", { class: "aide" }, "Pour la période « Exercice en cours » des listes.")
        );
      })(),
      (() => {
        const cb = h("input", { type: "checkbox" });
        if (G.afficher_raccourcis === undefined) G.afficher_raccourcis = true;
        lie(G, "afficher_raccourcis", cb, "case");
        return h(
          "label",
          { class: "case large" },
          cb,
          "Écrire les raccourcis clavier sur les boutons (ex. « + Ouvrage Alt+T ») — ils restent toujours au survol et dans la liste ⌨ Raccourcis"
        );
      })(),
      (() => {
        const cb = h("input", { type: "checkbox" });
        lie(G, "ouvrir_simple_clic", cb, "case");
        return h(
          "label",
          { class: "case large" },
          cb,
          "Ouvrir les lignes des listes (devis, factures, clients, catalogue) par un simple clic — sinon : un clic sélectionne la ligne, le double-clic l'ouvre"
        );
      })(),
      (() => {
        const sel = h(
          "select",
          {},
          h("option", { value: "google" }, "Google Maps"),
          h("option", { value: "osm" }, "OpenStreetMap"),
          h("option", { value: "demander" }, "Demander à chaque fois (menu)")
        );
        if (!G.carte) G.carte = "google";
        lie(G, "carte", sel);
        return h(
          "label",
          { class: "champ" },
          h("span", {}, "Itinéraires et cartes"),
          sel,
          h("span", { class: "aide" }, "Bouton 🗺 Itinéraire à côté des adresses (clients, devis, factures, plans).")
        );
      })()
    ),
    h("h3", {}, "Options PDF"),
    h(
      "div",
      { class: "encadre" },
      h(
        "p",
        { style: "margin-top:0" },
        "Le bouton « PDF » d'un devis crée le fichier directement (mêmes pages que l'aperçu, sans régler de marges), avec Microsoft Edge en arrière-plan."
      ),
      h(
        "div",
        { class: "grille" },
        chemin("Dossier des PDF (vide = Documents\\BatiDevis\\Devis)", G, "dossier_pdf", "dossier"),
        chemin("Dossier des PDF des factures (vide = Documents\\BatiDevis\\Factures)", G, "dossier_pdf_factures", "dossier"),
        chemin("Navigateur utilisé (vide = Edge, trouvé tout seul)", G, "navigateur_pdf", "exe")
      ),
      (() => {
        const cb = h("input", { type: "checkbox" });
        if (G.pdf_demander === undefined) G.pdf_demander = true;
        lie(G, "pdf_demander", cb, "case");
        return h(
          "label",
          { class: "case", style: "margin-top:8px" },
          cb,
          "Demander à chaque fois où enregistrer le PDF (nom du fichier proposé, dernier dossier utilisé)"
        );
      })(),
      (() => {
        const sel = h(
          "select",
          { style: "width:auto" },
          h("option", { value: "ouvrir" }, "l'ouvrir tout de suite"),
          h("option", { value: "demander" }, "demander s'il faut l'ouvrir"),
          h("option", { value: "non" }, "ne pas l'ouvrir")
        );
        if (!G.ouvrir_pdf) G.ouvrir_pdf = "ouvrir";
        lie(G, "ouvrir_pdf", sel);
        return h(
          "label",
          { class: "champ", style: "margin-top:8px;max-width:420px" },
          h("span", {}, "Une fois le PDF d'un devis ou d'une facture créé"),
          sel
        );
      })(),
      h(
        "div",
        { class: "grille", style: "margin-top:8px" },
        e("Nom du fichier PDF des devis", G, "modele_nom_devis", {
          classe: "large",
          placeholder: "{{date_iso}} [{{numero}}] - {{client}} - {{objet}}",
        }),
        e("Nom du fichier PDF des factures", G, "modele_nom_facture", {
          classe: "large",
          placeholder: "{{date_iso}} [{{numero}}] - {{client}} - {{objet}}",
        })
      ),
      h(
        "p",
        { class: "aide" },
        "Vide = le nom habituel. Champs : {{date_iso}} (2026-11-01, les fichiers se rangent dans l'ordre), {{date}} (01-11-2026), {{annee}}, {{mois}}, " +
          "{{numero}}, {{numero_seul}} (le numéro sans le préfixe : 151 pour FAC151), {{type}} (Devis, Facture, Acompte, Situation, Avoir), {{client}}, {{ville}}, {{objet}}, {{ref}} (réf. libre), {{devis}} (n° du devis d'origine d'une facture). " +
          "Un champ vide est retiré avec son tiret ou ses crochets."
      )
    ),
    h("h3", {}, "Champs libres"),
    h(
      "div",
      { class: "encadre" },
      h(
        "p",
        { style: "margin-top:0" },
        "Donnez un nom au champ : il apparaît dans les fiches devis et facture, onglet Client et conclusion. Sa valeur s'insère dans les textes (conclusion, introduction) avec {{libre1}}, {{libre2}}… ou par « Insérer un champ ». Sans nom, le champ n'est pas utilisé."
      ),
      champsLibres
    ),
    h("h3", {}, "Civilités des clients"),
    editeurCivilites(G, ch),
    h("h3", {}, "Apparence de l'écran"),
    h(
      "div",
      { class: "grille" },
      (() => {
        const sel = h(
          "select",
          {},
          APPARENCES.map(([k, l]) => h("option", { value: k, selected: apparenceChoisie() === k || G.apparence === k }, l))
        );
        sel.value = G.apparence === "clair" || G.apparence === "origine" ? "clair" : "contraste";
        const choisir = k => {
          G.apparence = k;
          sel.value = k;
          appliquerApparence(k);
          toast("Apparence « " + (k === "clair" ? "Clair" : "Contrasté") + " » : enregistrez les paramètres pour la garder");
        };
        sel.addEventListener("change", () => choisir(sel.value));
        return h(
          "div",
          { class: "champ double" },
          h("span", {}, "Cadres et fond"),
          h(
            "div",
            { style: "display:flex;gap:8px;align-items:center" },
            sel,
            h(
              "button",
              { class: "btn", type: "button", style: "white-space:nowrap", onclick: () => fenetreApparence(choisir) },
              "Comparer en images…"
            )
          ),
          h("span", { class: "aide" }, "Le changement se voit tout de suite. Enregistrez les paramètres pour garder votre choix.")
        );
      })(),
      (() => {
        // couleur au choix (sélecteur de couleur du navigateur : nuancier complet)
        const choix = h("input", {
          type: "color",
          value: G.couleur_theme || TEINTE_DEF,
          title: "Choisir la couleur",
          style: "width:64px;height:34px;padding:1px;cursor:pointer",
        });
        const prendre = c => {
          G.couleur_theme = c === TEINTE_DEF ? "" : c;
          choix.value = c;
          appliquerTeinte(c);
        };
        choix.addEventListener("input", () => prendre(choix.value));
        return h(
          "div",
          { class: "champ double" },
          h("span", {}, "Couleur de l'interface"),
          h(
            "div",
            { style: "display:flex;gap:10px;align-items:center" },
            choix,
            h("button", { class: "btn petit", type: "button", onclick: () => prendre(TEINTE_DEF) }, "D'origine")
          ),
          h(
            "span",
            { class: "aide" },
            "Cliquez sur la couleur pour ouvrir le nuancier. Colonne de gauche, boutons, onglets ; enregistrez les paramètres pour la garder."
          )
        );
      })(),
      h("div", { class: "large sous-titre-reglage" }, "Couleurs des lignes des listes (selon l'état)"),
      editeurCouleursEtats(G)
    )
  );
  // reprise depuis Batifree (Paramètres > Général > Importation – exportation) : dans une fenêtre ; ses chemins sont
  // des réglages comme les autres, enregistrés en la fermant s'ils ont changé
  const panneauBatifree = h(
    "div",
    {},
    h(
      "p",
      { style: "margin-top:0" },
      "Tout ce qui vient de Batifree se reprend ici. Batifree est seulement lu, jamais modifié. Chaque reprise peut être refaite : elle met à jour ce qui existe déjà sans créer de doublons."
    ),
    h(
      "div",
      { class: "reprises" },
      h(
        "div",
        {},
        h("button", { class: "btn", onclick: () => fenetreImport() }, "⟳ Catalogue"),
        h("span", { class: "sous" }, "articles, derniers prix, ouvrages et taux de main d'œuvre")
      ),
      h(
        "div",
        {},
        h("button", { class: "btn", onclick: () => fenetreImportEntreprise() }, "⟳ Entreprise"),
        h("span", { class: "sous" }, "vos coordonnées et votre logo (Parametres.mdb de Batifree)")
      ),
      h(
        "div",
        {},
        h("button", { class: "btn", onclick: () => fenetreImportClients(() => {}) }, "⟳ Clients"),
        h("span", { class: "sous" }, "clients, contacts et l'historique de leurs devis et factures")
      ),
      h(
        "div",
        {},
        h("button", { class: "btn", onclick: () => fenetreImportDevis() }, "⟳ Devis"),
        h("span", { class: "sous" }, "anciens devis complets (lignes, postes, introduction, conclusion) — à faire après les clients")
      ),
      h(
        "div",
        {},
        h("button", { class: "btn", onclick: () => fenetreImportDevis("factures") }, "⟳ Factures"),
        h(
          "span",
          { class: "sous" },
          "anciennes factures, acomptes et situations (validées, avec leur devis et ce qui a été payé) — à faire après les devis"
        )
      )
    ),
    h(
      "div",
      { class: "grille", style: "margin-top:12px" },
      chemin("Fichier Batifree du catalogue (Catalogue.mdb)", CA, "batifree_mdb", "mdb"),
      e("Table", CA, "batifree_table")
    )
  );
  const fenetreBatifree = () => {
    const avant = etatReglages();
    const fermer = async () => {
      fermerModale();
      if (etatReglages() !== avant) await enregistrer();
    };
    ouvrirModale("Reprise depuis Batifree", panneauBatifree, [h("button", { class: "btn principal", onclick: fermer }, "Fermer")], {
      largeur: "min(820px, 96vw)",
    });
  };
  // Général : profils, sauvegardes, importation – exportation, codes postaux, mises à jour, à propos
  const ongletGeneral = h(
    "div",
    { "data-onglet": "general" },
    h("h3", {}, "Ouverture de DF artisan"),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "fenetre_application", cb, "case");
      return h(
        "label",
        {
          class: "case",
          title:
            "Microsoft Edge (toujours présent sous Windows) en « mode application » : une fenêtre à part, sans onglets ni barre d'adresse, avec l'icône de DF artisan dans la barre des tâches. Profil séparé : les extensions, l'historique et les mots de passe d'Edge ne sont pas touchés. Décoché : Firefox, comme avant.",
        },
        cb,
        "Ouvrir DF artisan dans sa propre fenêtre, comme un logiciel (Edge en mode application, barre des tâches visible) — au prochain lancement"
      );
    })(),
    (() => {
      const cb = h("input", { type: "checkbox" });
      if (G.icone_notification === undefined) G.icone_notification = true;
      lie(G, "icone_notification", cb, "case");
      return h(
        "label",
        { class: "case" },
        cb,
        "Afficher une icône dans la zone de notification (près de l'heure) tant que DF artisan tourne — pris en compte au prochain lancement"
      );
    })(),
    h("h3", {}, "Module électricien"),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "module_electricien", cb, "case");
      cb.addEventListener("change", () => {
        G.module_electricien = cb.checked;
        majModuleElectricien(G);
      });
      return h(
        "label",
        { class: "case large" },
        cb,
        "Plans d'implantation électrique (murs, portes, fenêtres, prises, interrupteurs, lumières, circuits), rattachés aux clients et aux devis : éclair ⚡ à côté de « DF artisan » ; ceux d'un devis dans « Affaires associées… »"
      );
    })(),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "module_eclairage", cb, "case");
      cb.addEventListener("change", () => {
        G.module_eclairage = cb.checked;
        majModuleElectricien(G);
      });
      return h(
        "label",
        { class: "case large" },
        cb,
        "Étude d'éclairement : disposition des spots d'une pièce, lux au sol, rapport imprimable (éclair ⚡ à côté de « DF artisan »)"
      );
    })(),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "module_etiquettes", cb, "case");
      cb.addEventListener("change", () => {
        G.module_etiquettes = cb.checked;
        majModuleElectricien(G);
      });
      return h(
        "label",
        { class: "case large" },
        cb,
        "Tableaux électriques (BÊTA) : étiquettes à l'échelle (thèmes réglables), schéma unifilaire, synoptique et nomenclature ; rempli depuis un plan ; import et export au format Tiquettes (.json)"
      );
    })(),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "module_schemas", cb, "case");
      cb.addEventListener("change", () => {
        G.module_schemas = cb.checked;
        majModuleElectricien(G);
      });
      return h(
        "label",
        { class: "case large" },
        cb,
        "Schémas interphone / portail (ALPHA, en cours d'écriture) : appareils à bornes, liaisons avec type de câble et longueur, synoptique et multifilaire, alertes (conducteurs, longueur max, chute de tension), nomenclature des câbles"
      );
    })(),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "module_interventions", cb, "case");
      cb.addEventListener("change", () => {
        G.module_interventions = cb.checked;
        majModuleElectricien(G);
      });
      return h(
        "label",
        { class: "case large" },
        cb,
        "Suivi des interventions (maintenance) : problèmes d'installation (interphone, portail…) rattachés à un contact de la fiche client (résidence…), avec leur chronologie de demandes du client et de passages, retours sur le même problème, lien facultatif avec les devis et factures, rapport PDF"
      );
    })(),
    (() => {
      const cb = h("input", { type: "checkbox" });
      lie(G, "electricien_dans_menu", cb, "case");
      cb.addEventListener("change", () => {
        G.electricien_dans_menu = cb.checked;
        majNavElectricien(G);
      });
      return h(
        "label",
        { class: "case large" },
        cb,
        "Mettre ces modules aussi dans la colonne de gauche, à la suite des autres menus (avec un « + » pour en créer un nouveau)"
      );
    })(),
    h("h3", {}, "Correcteur d'orthographe et de grammaire"),
    (() => {
      const etat = h("span", { class: "sous" }, "…");
      glEtat(true)
        .then(e => {
          etat.textContent = e.installe
            ? `Grammalecte ${e.version || ""} installé : bouton « ABC » dans l'étude des devis et factures.`
            : "Grammalecte n'est pas installé.";
        })
        .catch(() => {
          etat.textContent = "";
        });
      return h(
        "div",
        { class: "large", style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" },
        h(
          "button",
          {
            class: "btn",
            title: "Grammalecte : programme séparé (Olivier R., licence GPL v3), téléchargé depuis grammalecte.net",
            onclick: () => fenetreInstallerGrammalecte(),
          },
          "Installer / mettre à jour Grammalecte…"
        ),
        h(
          "button",
          {
            class: "btn",
            title: "Mots ajoutés par « Ajouter au dictionnaire » : sigles, marques, termes du métier",
            onclick: () => fenetreDicoPerso(),
          },
          "Dictionnaire personnel…"
        ),
        choixCouleursCorrecteur(),
        etat
      );
    })(),
    h("h3", {}, "Profils (entreprises)"),
    blocProfils(),
    h("h3", {}, "Sécurité"),
    blocSecurite(),
    h("h3", {}, "Installation"),
    blocEmplacementDonnees(),
    h("h3", {}, "Sauvegardes"),
    h(
      "div",
      { class: "encadre" },
      h("p", { style: "margin-top:0" }, "Vos données sont dans le fichier : ", h("code", {}, PARAMS.chemin_base)),
      h(
        "p",
        {},
        "Une copie est faite automatiquement à la fermeture, et au démarrage si vous le cochez (cases ci-dessous), dans le dossier « sauvegardes » à côté. Le suivi des factures (rubrique Suivi) est sauvegardé en même temps, dans les mêmes dossiers (fichiers « suivi_… »). Sont gardées : toutes celles du jour, puis la dernière de chacun des jours précédents ; les plus anciennes sont supprimées."
      ),
      h(
        "div",
        { class: "grille" },
        (() => {
          const cb = h("input", { type: "checkbox", checked: G.sauvegarde_demarrage === true });
          cb.addEventListener("change", () => {
            G.sauvegarde_demarrage = cb.checked;
          });
          return h("label", { class: "case" }, cb, "Sauvegarder au démarrage");
        })(),
        (() => {
          const cb = h("input", { type: "checkbox", checked: G.sauvegarde_fermeture !== false });
          cb.addEventListener("change", () => {
            G.sauvegarde_fermeture = cb.checked;
          });
          return h(
            "label",
            { class: "case" },
            cb,
            "Sauvegarder en quittant (bouton « Quitter », ou onglet fermé si l'option ci-dessous est cochée)"
          );
        })(),
        (() => {
          // (décoché d'office : DF artisan reste lancé, pour l'extension des prix — EAN lus sur Sonepar…)
          const cb = h("input", { type: "checkbox", checked: G.arret_onglet_ferme === true });
          cb.addEventListener("change", () => {
            G.arret_onglet_ferme = cb.checked;
          });
          return h(
            "label",
            {
              class: "case",
              title: "Sinon DF artisan reste lancé (barre des tâches) : l'extension des prix peut lui parler, et rouvrir l'onglet suffit",
            },
            cb,
            "Arrêter DF artisan quand son dernier onglet est fermé"
          );
        })(),
        e("Sauvegardes gardées pour aujourd'hui", G, "sauvegardes_du_jour", {
          nombre: true,
          placeholder: "5",
          aide: "Les plus récentes (5 par défaut). Pour les jours précédents, seule la dernière de chaque jour est gardée. Vaut aussi pour le dossier de copie supplémentaire.",
        }),
        e("Nombre de jours de sauvegardes gardés", G, "sauvegardes_jours", {
          nombre: true,
          placeholder: "20",
          aide: "20 par défaut (de 2 à 365). Vaut aussi pour le dossier de copie supplémentaire.",
        })
      ),
      h("div", { class: "grille" }, chemin("Copie supplémentaire dans ce dossier (ex. OneDrive)", G, "dossier_copie", "dossier")),
      h(
        "div",
        { style: "margin-top:10px;display:flex;gap:8px;flex-wrap:wrap" },
        h("button", { class: "btn", onclick: sauvegarde }, "Sauvegarder maintenant"),
        h(
          "button",
          {
            class: "btn",
            title: "Une copie complète, par exemple sur une clé USB",
            onclick: async () => {
              try {
                const r = await api("POST", "/api/choisir-fichier", { type: "dossier" });
                if (!r.chemin) return;
                const s = await api("POST", "/api/sauvegarde", { dossier: r.chemin });
                toast("Copie enregistrée : " + s.fichier);
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Enregistrer une copie dans…"
        ),
        h("button", { class: "btn", onclick: () => fenetreRestauration().catch(erreur) }, "Restaurer une sauvegarde…")
      )
    ),
    h("h3", {}, "Importation – exportation"),
    h(
      "div",
      { class: "encadre" },
      h("h4", { style: "margin:0 0 8px" }, "Depuis un logiciel"),
      h(
        "div",
        { class: "reprises" },
        h(
          "div",
          {},
          h("button", { class: "btn", onclick: fenetreBatifree }, "Batifree…"),
          h("span", { class: "sous" }, "catalogue, entreprise, clients, devis et factures (Batifree est seulement lu, jamais modifié)")
        )
      ),
      h("h4", { style: "margin:16px 0 8px" }, "Excel"),
      h(
        "div",
        { class: "reprises" },
        h(
          "div",
          {},
          h(
            "button",
            {
              class: "btn",
              title:
                "Clients, contacts, articles, main-d'œuvre, textes, ouvrages, devis et factures depuis un classeur Excel (export de DF artisan ou d'un autre logiciel). Un aperçu est montré avant d'importer.",
              onclick: () => fenetreImportExcel().catch(erreur),
            },
            "Importer depuis Excel…"
          ),
          h(
            "span",
            { class: "sous" },
            "clients, articles, main-d'œuvre, textes, ouvrages, devis, factures et règlements, d'un autre logiciel ou d'un export de DF artisan ; aperçu avant d'importer"
          )
        ),
        h(
          "div",
          {},
          h(
            "button",
            {
              class: "btn",
              title: "Classeur vide au format d'import, avec une feuille d'explications : à remplir depuis votre ancien logiciel",
              onclick: async () => {
                try {
                  toast("Choisissez où enregistrer le modèle (la fenêtre peut être derrière le navigateur)…");
                  const r = await api("POST", "/api/import/excel/modele", {});
                  if (r.annule) return;
                  toast("Modèle enregistré : " + r.chemin);
                  await api("POST", "/api/fichier/ouvrir", { chemin: r.chemin }).catch(() => {});
                } catch (er) {
                  erreur(er);
                }
              },
            },
            "Modèle d'import (Excel)…"
          ),
          h("span", { class: "sous" }, "classeur vide à remplir, avec une feuille qui explique chaque colonne")
        ),
        h(
          "div",
          {},
          h(
            "button",
            {
              class: "btn",
              title:
                "Clients, contacts, articles, ouvrages, lots, textes, coordonnées, devis, factures, lignes et règlements dans un classeur Excel (une feuille par sorte)",
              onclick: async () => {
                try {
                  toast("Choisissez où enregistrer le classeur (la fenêtre peut être derrière le navigateur)…");
                  const r = await api("POST", "/api/export/donnees", {});
                  if (r.annule) return;
                  const n = r.nombres || {};
                  ouvrirModale(
                    "Données exportées",
                    h(
                      "div",
                      {},
                      h("p", { style: "margin-top:0" }, "Classeur enregistré :"),
                      h("p", {}, h("b", {}, r.chemin)),
                      h(
                        "p",
                        { class: "sous" },
                        `${n.clients || 0} client(s), ${n.articles || 0} article(s), ${n.ouvrages || 0} ouvrage(s), ${n.devis || 0} devis, ${n.factures || 0} facture(s) et avoir(s), ${n.reglements || 0} règlement(s).`
                      )
                    ),
                    [
                      h("button", { class: "btn", onclick: fermerModale }, "Fermer"),
                      h(
                        "button",
                        {
                          class: "btn principal",
                          onclick: async () => {
                            fermerModale();
                            try {
                              await api("POST", "/api/fichier/ouvrir", { chemin: r.chemin });
                            } catch (e) {
                              erreur(e);
                            }
                          },
                        },
                        "Ouvrir le classeur"
                      ),
                    ],
                    { largeur: "min(560px, 94vw)" }
                  );
                } catch (er) {
                  erreur(er);
                }
              },
            },
            "Exporter les données (Excel)…"
          ),
          h("span", { class: "sous" }, "toutes vos données dans un classeur, au même format (il se réimporte)")
        )
      )
    ),

    h("h3", {}, "Codes postaux et villes"),
    (() => {
      const etat = h("span", { class: "sous" }, "…");
      let boutonReinstaller = null;
      const majEtat = () =>
        api("GET", "/api/communes/etat")
          .then(r => {
            const complet = r.nombre > 30000;
            etat.textContent = complet
              ? `Base officielle des codes postaux (La Poste) installée : ${r.nombre.toLocaleString("fr-FR")} communes, sans internet.`
              : "Installation de la base des codes postaux en cours (au premier lancement)…";
            boutonReinstaller.classList.toggle("cache", complet); // seulement si l'installation n'a pas abouti
          })
          .catch(() => {});
      majEtat();
      return h(
        "div",
        { class: "encadre" },
        h(
          "p",
          { style: "margin-top:0" },
          "En tapant un code postal (fiche client, contacts, entreprise), la ville se remplit toute seule ; ou tapez le début de la ville pour avoir la liste avec les codes postaux. Les villes déjà saisies dans vos clients sont proposées aussi."
        ),
        h(
          "div",
          { style: "display:flex;gap:12px;align-items:center;flex-wrap:wrap" },
          etat,
          (boutonReinstaller = h(
            "button",
            {
              class: "btn petit",
              type: "button",
              title: "Si l'installation du premier lancement a été interrompue",
              onclick: async e => {
                e.currentTarget.disabled = true;
                etat.textContent = "Installation…";
                try {
                  const r = await api("POST", "/api/communes/telecharger");
                  toast(`${r.nombre} communes installées`);
                } catch (er) {
                  erreur(er);
                }
                e.target.disabled = false;
                majEtat();
              },
            },
            "Terminer l'installation"
          ))
        )
      );
    })(),
    h("h3", {}, "Mises à jour"),
    h(
      "div",
      { class: "encadre" },
      h(
        "p",
        { style: "margin-top:0" },
        "DF artisan cherche les nouvelles versions (fichiers BatiDevis-v….zip) dans ce dossier, dans Téléchargements et sur le Bureau. Quand il y en a une plus récente, un bouton jaune apparaît en bas de la colonne de gauche."
      ),
      h("div", { class: "grille" }, chemin("Dossier où vous téléchargez les nouvelles versions", G, "dossier_mises_a_jour", "dossier"))
    ),
    h("h3", {}, "À propos"),
    h(
      "p",
      {},
      h("a", { href: "aide/index.html", target: "_blank" }, "📖 Documentation complète"),
      " : toutes les fonctions du logiciel, menu par menu, et les raccourcis clavier."
    ),
    aPropos
  );
  // Plateforme agréée (facturation électronique) : envoi des factures ; plus tard d'autres façons (API Super PDP, AFNOR…)
  const ongletPa = h(
    "div",
    { "data-onglet": "pa" },
    h("h3", {}, "Envoi des factures à la plateforme agréée ", h("span", { class: "puce-beta" }, "BÊTA")),
    h(
      "div",
      { class: "bandeau-beta" },
      "⚠ Module en version bêta, encore peu testé en situation réelle. Faites d'abord quelques essais en mode « Manuel », " +
        "et vérifiez sur le site de votre plateforme que chaque facture envoyée est bien arrivée, avant de passer en « Automatique »."
    ),
    h("div", { class: "grille" }, blocEnvoiPa(FP))
  );
  const ongletTaux = ongletCalculTaux(G, CA, ch);
  const ongletsReglages = h(
    "div",
    { class: "sous-onglets serres" },
    [
      ["entreprise", "Coordonnées entreprise"],
      ["devis", "Réglages"],
      ["docs", "Personnalisation des documents"],
      ["taux", "Taux horaire"],
      ["pa", "Plateforme agréée"],
      ["general", "Général"],
    ].map(([o, lib]) => h("button", { "data-o": o, onclick: () => montrerOngletReglages(o) }, lib))
  );
  const montrerOngletReglages = o => {
    REGLAGES_ONGLET = o;
    fiche.style.maxWidth = o === "taux" ? "none" : "980px"; // (le calcul du taux prend toute la largeur)
    [ongletEntreprise, ongletDevis, ongletDocs, ongletTaux, ongletPa, ongletGeneral].forEach(z =>
      z.classList.toggle("cache", z.dataset.onglet !== o)
    );
    ongletsReglages.querySelectorAll("button").forEach(b => b.classList.toggle("actif", b.dataset.o === o));
  };
  // recherche dans tous les onglets : on montre seulement les réglages dont le texte contient les mots tapés
  const onglets = [ongletEntreprise, ongletDevis, ongletDocs, ongletTaux, ongletPa, ongletGeneral];
  const sansAccents = t =>
    (t || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  const texteDe = el =>
    sansAccents(
      el.textContent +
        " " +
        [...el.querySelectorAll("[placeholder],[title]")].map(x => (x.placeholder || "") + " " + (x.title || "")).join(" ") +
        " " +
        [...el.querySelectorAll("option")].map(o => o.textContent).join(" ")
    );
  const chercheReglage = h("input", {
    type: "search",
    class: "recherche-reglages",
    placeholder: "Rechercher un réglage…",
    title: "Chercher dans tous les onglets des paramètres (Échap pour effacer)",
  });
  const rienTrouve = h("p", { class: "aide cache" }, "Aucun réglage ne contient ce texte.");
  function filtrerReglages() {
    const mots = sansAccents(chercheReglage.value).split(/\s+/).filter(Boolean);
    const contient = el => {
      const t = texteDe(el);
      return mots.every(m => t.includes(m));
    };
    fiche.querySelectorAll(".cache-recherche").forEach(e => e.classList.remove("cache-recherche"));
    fiche.querySelectorAll(".trouve").forEach(e => e.classList.remove("trouve"));
    fiche.classList.toggle("recherche-active", mots.length > 0);
    // catégories repliées : ouvertes pendant la recherche, refermées ensuite
    if (mots.length) fiche.querySelectorAll(".categorie.replie").forEach(c => c.classList.replace("replie", "replie-avant-recherche"));
    else fiche.querySelectorAll(".replie-avant-recherche").forEach(c => c.classList.replace("replie-avant-recherche", "replie"));
    if (!mots.length) {
      rienTrouve.classList.add("cache");
      montrerOngletReglages(REGLAGES_ONGLET);
      return;
    }
    fiche.style.maxWidth = "980px";
    let total = 0;
    onglets.forEach(o => {
      o.classList.remove("cache");
      o.dataset.titre = (ongletsReglages.querySelector(`[data-o="${o.dataset.onglet}"]`) || {}).textContent || "";
      let n = 0;
      const cats = [...o.querySelectorAll(":scope > .categorie")];
      if (!cats.length) {
        n = contient(o) ? 1 : 0;
      }
      for (const cat of cats) {
        const titre = cat.querySelector(":scope > .titre-categorie");
        if (titre && contient(titre)) {
          n++;
          cat.classList.add("trouve");
          continue;
        }
        // éléments d'un réglage : les cases de la grille (sinon les blocs directs)
        const elems = [...cat.children].filter(x => x !== titre).flatMap(x => (x.classList.contains("grille") ? [...x.children] : [x]));
        let k = 0;
        elems.forEach(x => {
          if (contient(x)) {
            k++;
            x.classList.add("trouve");
          } else x.classList.add("cache-recherche");
        });
        if (!k) cat.classList.add("cache-recherche");
        n += k;
      }
      [...o.children]
        .filter(x => !x.classList.contains("categorie"))
        .forEach(x => {
          if (cats.length && !contient(x)) x.classList.add("cache-recherche");
        });
      if (!n) o.classList.add("cache-recherche");
      total += n;
    });
    rienTrouve.classList.toggle("cache", total > 0);
  }
  chercheReglage.addEventListener("input", filtrerReglages);
  chercheReglage.addEventListener("keydown", e => {
    if (e.key === "Escape" && chercheReglage.value) {
      e.stopPropagation();
      chercheReglage.value = "";
      filtrerReglages();
    }
  });
  ongletsReglages.addEventListener(
    "click",
    () => {
      if (chercheReglage.value) {
        chercheReglage.value = "";
        filtrerReglages();
      }
    },
    true
  );
  fiche.append(
    h(
      "div",
      { class: "entete-fiche" },
      h("h2", {}, "Paramètres"),
      ongletsReglages,
      chercheReglage,
      h("span", { class: "espace" }),
      h(
        "button",
        { class: "btn principal", "data-enregistrer": true, title: "Enregistrer les paramètres (Ctrl+S)", onclick: enregistrer },
        "Enregistrer"
      )
    ),
    rienTrouve,
    ongletEntreprise,
    ongletDevis,
    ongletDocs,
    ongletTaux,
    ongletPa,
    ongletGeneral
  );
  [ongletEntreprise, ongletDevis, ongletDocs, ongletTaux, ongletPa, ongletGeneral].forEach(categoriesRepliables);
  montrerOngletReglages(REGLAGES_ONGLET);

  setTimeout(() => {
    initial = etatReglages();
  });
  avantDeQuitter = async () =>
    initial === null || etatReglages() === initial || confirm("Des paramètres ne sont pas enregistrés. Les abandonner ?");
  // retour dans cette fenêtre après une modification faite ailleurs (éditeur de mise en page) : on recharge
  // la page des paramètres si rien n'y est en attente, pour ne pas réenregistrer d'anciennes valeurs
  const auRetour = async () => {
    if (!fiche.isConnected) {
      window.removeEventListener("focus", auRetour);
      return;
    }
    if (initial === null || etatReglages() !== initial) return;
    try {
      const p = await api("GET", "/api/parametres");
      if (JSON.stringify(p.entreprise) !== JSON.stringify(PARAMS.entreprise)) {
        const zc = $("#contenu"),
          y = [document.scrollingElement.scrollTop, zc.scrollTop];
        avantDeQuitter = null;
        await aller("reglages");
        document.scrollingElement.scrollTop = y[0];
        $("#contenu").scrollTop = y[1];
      }
    } catch (e) {
      /* */
    }
  };
  window.addEventListener("focus", auRetour);
}

/* ---------- familles du catalogue : « Électricité > Prises » (famille > sous-famille) ---------- */
/** toutes les familles avec leurs niveaux du dessus (« A », « A > B »…), triées */
/** « + Texte » dans l'étude : texte vide ou un modèle du catalogue (onglet Textes) */
async function choisirTexteEtude(bouton) {
  let modeles = [];
  try {
    modeles = await api("GET", "/api/textes");
  } catch (e) {
    /* sans modèles */
  }
  if (!modeles.length) {
    inserer({ type: "texte", designation: "" }, true);
    return;
  }
  const r = bouton.getBoundingClientRect();
  ouvrirMenuContextuel(r.left, r.bottom, [
    { libelle: "Texte vide", action: () => inserer({ type: "texte", designation: "" }, true) },
    "-",
    ...modeles.map(t => ({
      libelle: t.titre + (t.famille ? " (" + t.famille + ")" : ""),
      action: () => inserer({ type: "texte", designation: t.texte || "" }, true),
    })),
  ]);
}
/** créer / modifier un modèle de texte du catalogue */
function fenetreTexteCatalogue(t, apres) {
  const titre = h("input", { type: "text", value: t ? t.titre : "", placeholder: "Ex. Accès au chantier" });
  const famille = h("input", { type: "text", value: t ? t.famille || "" : "", placeholder: "facultatif" });
  const texte = h("textarea", { rows: 12, style: "width:100%" }, t ? t.texte || "" : "");
  const enregistrer = async () => {
    try {
      const v = { titre: titre.value, famille: famille.value, texte: texte.value };
      if (t) await api("PUT", "/api/textes/" + t.id, v);
      else await api("POST", "/api/textes", v);
      fermerModale();
      toast("Modèle de texte enregistré");
      apres && (await apres());
    } catch (e) {
      erreur(e);
    }
  };
  ouvrirModale(
    t ? "Modèle de texte" : "Nouveau modèle de texte",
    h(
      "div",
      { class: "pile" },
      h(
        "div",
        { class: "deux" },
        h("label", { class: "champ" }, h("span", {}, "Titre"), titre),
        h("label", { class: "champ" }, h("span", {}, "Famille"), famille)
      ),
      h("label", { class: "champ" }, h("span", {}, "Texte (comme une ligne « Texte » de l'étude : **gras**…)"), texte)
    ),
    [
      t
        ? h(
            "button",
            {
              class: "btn danger",
              style: "margin-right:auto",
              onclick: async () => {
                if (!confirm("Supprimer ce modèle de texte ? (Les devis déjà faits ne changent pas.)")) return;
                try {
                  await api("DELETE", "/api/textes/" + t.id);
                  fermerModale();
                  apres && (await apres());
                } catch (e) {
                  erreur(e);
                }
              },
            },
            "Supprimer"
          )
        : null,
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h("button", { class: "btn principal", onclick: enregistrer }, "Enregistrer"),
    ].filter(Boolean)
  );
  setTimeout(() => titre.focus(), 30);
}
/** petit entonnoir (filtre) en SVG */
function iconeEntonnoir() {
  const ns = "http://www.w3.org/2000/svg",
    svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 16 16");
  svg.setAttribute("width", "11");
  svg.setAttribute("height", "11");
  const p = document.createElementNS(ns, "path");
  p.setAttribute("d", "M1 2h14l-5.5 6.5V14l-3-1.5V8.5z");
  p.setAttribute("fill", "currentColor");
  svg.append(p);
  return svg;
}
function famillesEtNiveaux(liste) {
  const toutes = new Set();
  (liste || []).forEach(x => {
    const p = String(x).split(" > ");
    p.forEach((_, i) => toutes.add(p.slice(0, i + 1).join(" > ")));
  });
  return [...toutes].sort((a, b) => a.localeCompare(b, "fr", { sensitivity: "base" }));
}
/** options d'une liste de choix : sous-familles en retrait sous leur famille */
function optionsFamilles(liste) {
  return famillesEtNiveaux(liste).map(x => {
    const n = x.split(" > ").length - 1;
    return h("option", { value: x }, "\u00a0\u00a0\u00a0".repeat(n) + (n ? "› " : "") + x.split(" > ").pop());
  });
}
/** liste proposée en tapant la famille d'un article ou d'un ouvrage (tous les niveaux) */
function remplirListeFamilles(liste, genre) {
  const id = "familles-" + genre;
  const dl = $("#" + id) || document.body.appendChild(h("datalist", { id }));
  dl.innerHTML = "";
  famillesEtNiveaux(liste).forEach(f => dl.append(h("option", { value: f })));
}
async function fenetreFamilles(genre, apres) {
  const nomGenre = genre === "article" ? "articles" : "ouvrages";
  const zone = h("div");
  let change = false;
  const action = async (url, corps) => {
    await api("POST", url, Object.assign({ genre }, corps));
    change = true;
    await dessiner();
  };
  const dessiner = async () => {
    const arbre = await api("GET", "/api/familles/arbre?genre=" + genre);
    const compte = f => (f.total ? f.total + " " + (genre === "article" ? "article" : "ouvrage") + (f.total > 1 ? "s" : "") : "vide");
    zone.replaceChildren(
      arbre.length
        ? h(
            "table",
            { class: "resultats familles" },
            h(
              "tbody",
              {},
              arbre.map(f => {
                const niveaux = f.famille.split(" > "),
                  n = niveaux.length - 1,
                  nom = niveaux[n];
                return h(
                  "tr",
                  {},
                  h(
                    "td",
                    { style: `padding-left:${8 + n * 22}px` },
                    n ? h("span", { class: "sous" }, "› ") : null,
                    h("b", { style: n ? "font-weight:500" : "" }, nom)
                  ),
                  h("td", { class: "sous", style: "white-space:nowrap" }, compte(f)),
                  h(
                    "td",
                    { style: "text-align:right;white-space:nowrap" },
                    h(
                      "button",
                      {
                        class: "btn petit",
                        title: "Ajouter une sous-famille dans « " + nom + " »",
                        onclick: async () => {
                          const s = prompt(`Nouvelle sous-famille dans « ${f.famille} » :`);
                          if (s && s.trim()) await action("/api/familles/creer", { famille: f.famille + " > " + s.trim() }).catch(erreur);
                        },
                      },
                      "+ Sous-famille"
                    ),
                    " ",
                    h(
                      "button",
                      {
                        class: "btn petit",
                        title: "Renommer (ou déplacer : écrivez « Famille > Sous-famille »)",
                        onclick: async () => {
                          const s = prompt(
                            `Nouveau nom de « ${f.famille} » :\n(pour la ranger dans une autre famille, écrivez « Famille > ${nom} »)`,
                            f.famille
                          );
                          if (s && s.trim() && s.trim() !== f.famille)
                            await action("/api/familles/renommer", { ancien: f.famille, nouveau: s.trim() }).catch(erreur);
                        },
                      },
                      "Renommer"
                    ),
                    " ",
                    h(
                      "button",
                      {
                        class: "btn petit danger",
                        onclick: async () => {
                          const parent = niveaux.slice(0, -1).join(" > ");
                          if (
                            !confirm(
                              `Supprimer la famille « ${f.famille} » ?\n\nSes ${nomGenre} iront dans ${parent ? "« " + parent + " »" : "« sans famille »"}` +
                                (f.total > f.nombre ? " et ses sous-familles remonteront d'un niveau." : ".") +
                                `\nAucun ${genre} n'est supprimé.`
                            )
                          )
                            return;
                          await action("/api/familles/supprimer", { famille: f.famille }).catch(erreur);
                        },
                      },
                      "Supprimer"
                    )
                  )
                );
              })
            )
          )
        : h("p", { class: "aide" }, "Aucune famille pour l'instant.")
    );
  };
  await dessiner();
  ouvrirModale(
    "Familles des " + nomGenre,
    [
      h(
        "div",
        { style: "display:flex;gap:10px;align-items:center;margin-bottom:10px" },
        h(
          "button",
          {
            class: "btn principal",
            onclick: async () => {
              const s = prompt("Nom de la nouvelle famille :\n(pour une sous-famille directement : « Famille > Sous-famille »)");
              if (s && s.trim()) await action("/api/familles/creer", { famille: s.trim() }).catch(erreur);
            },
          },
          "+ Nouvelle famille"
        ),
        h(
          "span",
          { class: "aide" },
          `Une famille peut avoir des sous-familles (« Électricité > Prises »). Les ${nomGenre} ont leurs propres familles. Pour en ranger plusieurs d'un coup : cochez-les dans la liste.`
        )
      ),
      h("div", { style: "max-height:60vh;overflow:auto" }, zone),
      h(
        "p",
        { class: "aide" },
        `Renommer ou supprimer change tous les ${nomGenre} concernés. C'est retenu : une nouvelle reprise du catalogue Batifree ne remet pas les anciens noms.`
      ),
    ],
    [
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            fermerModale();
            if (change && apres) apres().catch(erreur);
          },
        },
        "Fermer"
      ),
    ],
    { largeur: "760px" }
  );
}

/* ---------- dossier des données (ex. une installation de développement et une de travail) ---------- */
function blocEmplacementDonnees() {
  const boite = h("div", { class: "encadre" });
  api("GET", "/api/donnees/emplacement")
    .then(r => {
      const D = r.dossiers || {};
      const bouton = (quoi, lib, aide) =>
        D[quoi]
          ? h(
              "button",
              {
                class: "btn petit",
                title: aide + " : " + D[quoi],
                onclick: () => api("POST", "/api/donnees/ouvrir-dossier", { quoi }).catch(erreur),
              },
              lib
            )
          : null;
      boite.replaceChildren(
        h("p", { style: "margin:0" }, "Les données de cette installation sont dans : ", h("code", {}, r.actuel)),
        h(
          "p",
          { class: "aide", style: "margin:4px 0 0" },
          "Les paramètres sont rangés avec les données (dans la base), et suivent donc le même dossier."
        ),
        h(
          "div",
          { style: "display:flex;gap:6px;flex-wrap:wrap;margin-top:8px" },
          bouton("donnees", "📁 Dossier des données", "Devis, factures, clients, catalogue et paramètres"),
          bouton("sauvegardes", "📁 Sauvegardes", "Copies automatiques et manuelles"),
          bouton("logiciel", "📁 Dossier du logiciel", "Programme DF artisan (app, web, lancer…)"),
          bouton("reglages", "📁 Réglages de l'installation", "Dossier choisi à l'installation, profil de la fenêtre Edge")
        )
      );
    })
    .catch(erreur);
  return boite;
}

/* ---------- restaurer une sauvegarde (du dossier « sauvegardes », ou un fichier .db choisi) ---------- */
async function fenetreRestauration() {
  const r = await api("GET", "/api/sauvegardes");
  // restaurerSuivi : chemin de la sauvegarde du suivi faite au même moment (null : pas de suivi)
  const restaurer = async (chemin, libelle, cheminSuivi) => {
    let infos, secret;
    try {
      infos = await api("POST", "/api/sauvegardes/infos", { chemin });
    } catch (e) {
      erreur(e);
      return;
    }
    // sauvegarde chiffrée faite ailleurs (ou avec une autre clé) : mot de passe ou code de récupération de ce moment-là
    while (infos.chiffre) {
      secret = prompt(infos.message + "\n\nMot de passe ou code de récupération :");
      if (secret === null) return;
      try {
        infos = await api("POST", "/api/sauvegardes/infos", { chemin, secret });
      } catch (e) {
        erreur(e);
        return;
      }
    }
    if (infos.suivi_seul) return restaurerSuivi(chemin, libelle, secret);
    // que restaurer : DF artisan, le suivi des factures, ou les deux
    let choix = { df: true, suivi: !!cheminSuivi };
    if (cheminSuivi) {
      const cDf = h("input", { type: "checkbox", checked: true }),
        cSv = h("input", { type: "checkbox", checked: true });
      choix = await new Promise(ok =>
        ouvrirModale(
          "Que restaurer ?",
          h(
            "div",
            {},
            h("p", { style: "margin-top:0" }, `Sauvegarde : ${libelle}`),
            h("label", { class: "case" }, cDf, "DF artisan (devis, factures, clients, catalogue, paramètres)"),
            h("label", { class: "case" }, cSv, "Suivi entrées-sorties")
          ),
          [
            h(
              "button",
              {
                class: "btn",
                onclick: () => {
                  fermerModale();
                  ok(null);
                },
              },
              "Annuler"
            ),
            h(
              "button",
              {
                class: "btn principal",
                onclick: () => {
                  fermerModale();
                  ok({ df: cDf.checked, suivi: cSv.checked });
                },
              },
              "Continuer"
            ),
          ]
        )
      );
      if (!choix || !(choix.df || choix.suivi)) return;
      if (!choix.df) return restaurerSuivi(cheminSuivi, libelle, secret);
    }
    const perdues = infos.factures_perdues || [];
    if (
      perdues.length &&
      !confirm(
        `⚠ ATTENTION : ${perdues.length} facture(s) ou avoir(s) validé(s) depuis cette sauvegarde disparaîtraient : ${perdues.join(", ")}.\n\n` +
          "Leurs numéros seraient redonnés à de nouvelles factures. Si l'une d'elles a déjà été envoyée au client ou déposée sur la plateforme de facturation électronique, " +
          "il y aurait deux factures avec le même numéro : c'est interdit.\n\nNe continuez que si aucune de ces factures n'a quitté DF artisan. Continuer ?"
      )
    )
      return;
    if (
      !confirm(
        `Restaurer ${libelle} ?\n\nElle contient ${infos.devis} devis et ${infos.clients} clients` +
          (infos.dernier_devis ? ` (dernier devis modifié le ${dateFr(infos.dernier_devis)})` : "") +
          ".\n\n" +
          "TOUTES les données actuelles (devis, clients, catalogue, paramètres" +
          (choix.suivi ? ", suivi entrées-sorties" : "") +
          ") seront remplacées par celles de la sauvegarde.\n" +
          "Une sauvegarde de l'état actuel est faite juste avant : vous pourrez revenir en arrière."
      )
    )
      return;
    try {
      await api("POST", "/api/sauvegardes/restaurer", { chemin, secret });
      if (choix.suivi) await api("POST", "/api/sauvegardes/restaurer-suivi", { chemin: cheminSuivi, secret, sans_avant: true });
      DV.sale = false;
      avantDeQuitter = null;
      alert("Sauvegarde restaurée. DF artisan va se recharger.");
      location.reload();
    } catch (e) {
      erreur(e);
    }
  };
  const restaurerSuivi = async (chemin, libelle, secret) => {
    if (
      !confirm(
        `Restaurer le suivi entrées-sorties (${libelle}) ?\n\nLe suivi actuel (lignes, pointages, synthèse) sera remplacé par celui de la sauvegarde. DF artisan n'est pas touché.\nUne sauvegarde de l'état actuel est faite juste avant : vous pourrez revenir en arrière.`
      )
    )
      return;
    try {
      await api("POST", "/api/sauvegardes/restaurer-suivi", { chemin, secret });
      fermerModale();
      toast("Suivi entrées-sorties restauré");
      if (sectionActive === "suivi") aller("suivi");
    } catch (e) {
      erreur(e);
    }
  };
  const lignes = r.sauvegardes.map(x =>
    h(
      "tr",
      {},
      h("td", { style: "white-space:nowrap" }, x.date ? dateFr(x.date.slice(0, 10)) + " " + x.date.slice(11) : x.nom),
      h(
        "td",
        { class: "sous" },
        {
          demarrage: "au démarrage",
          fermeture: "à la fermeture",
          manuelle: "manuelle",
          copie: "copie",
          avant_import: "avant une reprise Batifree",
          avant_import_clients: "avant une reprise des clients",
          avant_import_devis: "avant une reprise des devis",
          avant_import_factures: "avant une reprise des factures",
          avant_mise_a_jour: "avant une mise à jour",
          avant_restauration: "avant une restauration",
        }[x.motif] || x.motif
      ),
      h(
        "td",
        { class: "sous", style: "text-align:right" },
        Math.round(x.taille / 1024).toLocaleString("fr-FR") + " Ko",
        x.chiffree ? " 🔒" : "",
        x.suivi ? " + suivi" : ""
      ),
      h(
        "td",
        { style: "text-align:right" },
        h(
          "button",
          {
            class: "btn petit",
            onclick: () => restaurer(x.chemin, "la sauvegarde du " + dateFr(x.date.slice(0, 10)) + " " + x.date.slice(11), x.suivi),
          },
          "Restaurer"
        )
      )
    )
  );
  ouvrirModale(
    "Restaurer une sauvegarde",
    [
      h(
        "p",
        { style: "margin-top:0" },
        "Remet toutes les données comme elles étaient au moment de la sauvegarde. L'état actuel est sauvegardé juste avant."
      ),
      lignes.length
        ? h("div", { style: "max-height:50vh;overflow:auto" }, h("table", { class: "resultats" }, h("tbody", {}, lignes)))
        : h("p", { class: "aide" }, "Aucune sauvegarde dans le dossier " + r.dossier),
      h(
        "div",
        { style: "margin-top:12px;display:flex;gap:10px;align-items:center" },
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              try {
                const f = await api("POST", "/api/choisir-fichier", { type: "db" });
                if (f.chemin) restaurer(f.chemin, "le fichier " + f.chemin);
              } catch (e) {
                erreur(e);
              }
            },
          },
          "Importer un fichier de sauvegarde (.db)…"
        ),
        h(
          "span",
          { class: "aide" },
          "par exemple une copie faite sur une clé USB ou dans OneDrive (DF artisan « batidevis_… » ou suivi « suivi_… »)"
        )
      ),
    ],
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
    { largeur: "640px" }
  );
}

/* ---------- feuille d'information TVA réduite : modifiable comme un petit traitement de texte ---------- */
async function fenetreFeuilleTva() {
  const origine = async () => {
    const t = await (await fetch("annexe-tva-reduite.html")).text();
    return t
      .replace(/<style[\s\S]*?<\/style>/gi, "")
      .replace(/<!--[\s\S]*?-->/g, "")
      .trim();
  };
  let contenu = (PARAMS.devis && PARAMS.devis.feuille_tva_html) || "";
  try {
    if (!contenu) contenu = await origine();
  } catch (e) {
    erreur(e);
    return;
  }
  const zone = h("div", { class: "feuille-annexe", contenteditable: "true" });
  zone.innerHTML = contenu;
  zone.addEventListener("paste", e => {
    e.preventDefault();
    document.execCommand("insertText", false, (e.clipboardData || window.clipboardData).getData("text/plain"));
  });
  let derniere = null;
  const garder = () => {
    const s = getSelection();
    if (s.rangeCount && zone.contains(s.anchorNode)) derniere = s.getRangeAt(0).cloneRange();
  };
  document.addEventListener("selectionchange", garder);
  const cmd = (c, v) => {
    zone.focus();
    if (derniere) {
      const s = getSelection();
      s.removeAllRanges();
      s.addRange(derniere);
    }
    document.execCommand("styleWithCSS", false, true);
    document.execCommand(c, false, v);
  };
  const bouton = (titre, contenu_, action) =>
    h(
      "button",
      {
        class: "icone",
        type: "button",
        title: titre,
        onmousedown: e => {
          e.preventDefault();
          action();
        },
      },
      contenu_
    );
  const barre = ajouterA(
    h("div", { class: "barre-riche" }),
    bouton("Gras", h("b", {}, "G"), () => cmd("bold")),
    bouton("Italique", h("i", {}, "I"), () => cmd("italic")),
    bouton("Souligné", h("u", {}, "S"), () => cmd("underline")),
    h("span", { class: "sep" }),
    COULEURS_TEXTE.map(([c, nom]) =>
      bouton("Couleur : " + nom, h("span", { class: "pastille", style: "background:" + c }), () => cmd("foreColor", c))
    ),
    h("span", { class: "sep" }),
    choixTaille(zone),
    bouton("Liste à puces", "• liste", () => cmd("insertUnorderedList")),
    bouton("Retirer la mise en forme", "⌫", () => cmd("removeFormat"))
  );
  const enregistrer = async html => {
    try {
      PARAMS = await api("PUT", "/api/parametres", { devis: { feuille_tva_html: html } });
      document.removeEventListener("selectionchange", garder);
      fermerModale();
      toast(html ? "Feuille d'information enregistrée" : "Feuille d'origine rétablie");
    } catch (e) {
      erreur(e);
    }
  };
  ouvrirModale(
    "Feuille d'information pour le client (TVA réduite)",
    h(
      "div",
      {},
      h(
        "p",
        { class: "aide" },
        "Modifiez le texte directement, comme dans un traitement de texte : il sera imprimé tel quel en dernière page des devis cochés « Mention TVA réduite » (avec votre logo en haut à gauche). Le texte des cases du tableau se modifie aussi."
      ),
      h("div", { class: "riche" }, barre, h("div", { class: "fond-feuille" }, zone))
    ),
    [
      h(
        "button",
        {
          class: "btn",
          style: "margin-right:auto",
          onclick: async () => {
            if (!confirm("Remettre la feuille d'origine ? Vos modifications seront perdues.")) return;
            zone.innerHTML = await origine();
          },
        },
        "Revenir au texte d'origine"
      ),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            document.removeEventListener("selectionchange", garder);
            fermerModale();
          },
        },
        "Annuler"
      ),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            const html = zone.innerHTML.trim();
            // texte identique à l'origine : on n'enregistre rien (les mises à jour de la feuille d'origine s'appliqueront)
            let o = "";
            try {
              const t = h("div");
              t.innerHTML = await origine();
              o = t.innerHTML.trim();
            } catch (e) {
              /* */
            }
            enregistrer(html === o ? "" : html);
          },
        },
        "Enregistrer"
      ),
    ],
    { largeur: "min(1120px, 96vw)" }
  );
}

function resumeEcheancier(ech) {
  if (!Array.isArray(ech)) return "échéancier inchangé";
  const a = ech.filter(e => !e.solde);
  if (!a.length) return "sans acompte";
  return a.map(e => String(e.pct).replace(".", ",") + " %").join(" + ") + " + solde";
}

function fenetreModele(m, apres) {
  const nom = h("input", { type: "text", value: m.nom || "" });
  const ta = zoneRiche();
  ta.value = m.contenu || "";
  // échéancier de la conclusion : nombre d'acomptes, pourcentages et libellés au choix
  const modele = { echeancier: Array.isArray(m.echeancier) ? JSON.parse(JSON.stringify(m.echeancier)) : [] };
  const zoneEch = h("div", { class: "echeancier" });
  const choixEch = h(
    "select",
    {},
    h("option", { value: "garder" }, "Ne pas changer l'échéancier du devis"),
    h("option", { value: "definir" }, "Appliquer cet échéancier :")
  );
  choixEch.value = Array.isArray(m.echeancier) ? "definir" : "garder";
  const majZoneEch = () => {
    zoneEch.classList.toggle("cache", choixEch.value !== "definir");
  };
  choixEch.addEventListener("change", majZoneEch);
  dessinerEcheancier(zoneEch, modele, () => {});
  majZoneEch();
  const autoliq = h(
    "select",
    {},
    h("option", { value: "" }, "Ne change pas"),
    h("option", { value: "1" }, "Oui"),
    h("option", { value: "0" }, "Non")
  );
  autoliq.value = m.autoliquidation === null || m.autoliquidation === undefined ? "" : String(m.autoliquidation ? 1 : 0);
  const lireEch = () => (choixEch.value === "garder" || fact ? null : modele.echeancier.filter(e => e.solde || nombre(e.pct) > 0));
  // conclusion de facture : sorte (facture, acompte, avoir), avec ou sans autoliquidation ; pas d'échéancier
  const fact = (m.type_doc || "devis") !== "devis";
  const sorte = h(
    "select",
    {},
    [
      ["facture", "Facture"],
      ["acompte", "Facture d'acompte"],
      ["situation", "Facture de situation"],
      ["avoir", "Avoir"],
    ].map(([k, v]) => h("option", { value: k, selected: m.type_doc === k }, v))
  );
  if (fact) {
    autoliq.replaceChildren(h("option", { value: "0" }, "Sans autoliquidation"), h("option", { value: "1" }, "Avec autoliquidation"));
    autoliq.value = m.autoliquidation ? "1" : "0";
  }
  ouvrirModale(
    m.id ? "Modifier la conclusion" : "Nouvelle conclusion",
    h(
      "div",
      {},
      h(
        "div",
        { class: "grille" },
        h("label", { class: "champ double" }, h("span", {}, "Nom"), nom),
        fact ? h("label", { class: "champ" }, h("span", {}, "Pour"), sorte) : null,
        h("label", { class: "champ" }, h("span", {}, fact ? "Factures" : "Autoliquidation"), autoliq),
        fact ? null : h("div", { class: "champ large" }, h("span", {}, "Échéancier d'acomptes"), choixEch, zoneEch)
      ),
      h(
        "div",
        { style: "display:flex;justify-content:space-between;align-items:end;margin:12px 0 3px" },
        h("span", { class: "sous", style: "font-weight:500" }, "Texte"),
        boutonChamps(() => ta)
      ),
      ta,
      h(
        "p",
        { class: "aide" },
        fact
          ? "Une ligne dont les champs sont vides n'est pas imprimée (ex. {{acquittee}} tant que la facture n'est pas payée)."
          : "{{echeancier}} écrit la liste des acomptes avec leurs montants. Une ligne dont les champs sont vides n'est pas imprimée."
      )
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const corps = {
                type_doc: fact ? sorte.value : m.type_doc || "devis",
                nom: nom.value,
                contenu: ta.value,
                echeancier: lireEch(),
                autoliquidation: autoliq.value === "" ? null : autoliq.value === "1",
              };
              if (m.id) await api("PUT", "/api/modeles/" + m.id, corps);
              else await api("POST", "/api/modeles", corps);
              fermerModale();
              toast("Conclusion enregistrée");
              apres();
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Enregistrer"
      ),
    ],
    { largeur: "min(820px, 94vw)" }
  );
}

/* ---------- Paramètres > Taux horaire ----------
   Frais fixes annuels (colonne « Prévu » + années précédentes pour comparer) et salaire souhaité → taux horaire.
   Les formules sont modifiables. Enregistré dans general.calcul_taux avec le bouton « Enregistrer ». */
const FRAIS_FIXES_TYPES = [
  "Assurance décennale et responsabilité civile pro",
  "Assurance du véhicule",
  "Assurance du local",
  "Expert-comptable",
  "Frais bancaires",
  "Téléphone et internet",
  "Loyer du local",
  "CFE",
  "Taxes chambre des métiers",
  "Organisation professionnelle",
  "Prévoyance et mutuelle (Madelin)",
  "Logiciels",
  "Carburant",
  "Ordures ménagères",
  "Réserve pour l'entreprise : outillage, réparations du véhicule",
];
// [clé, libellé, unité, formule par défaut, en gras]
const TAUX_FORMULES = [
  ["taux_horaire", "Taux horaire minimum", "€ HT / h", "marge_annuelle / heures_an", true],
  ["heures_an", "Heures facturées par an", "h", "semaines * heures_semaine"],
  ["cotisations", "Cotisations sociales annuelles", "€", "(12 * salaire_net + prevoyance) * cotisations_pct / 100"],
  ["salaire_annuel", "Coût annuel du salaire (net + cotisations)", "€", "12 * salaire_net + cotisations"],
  ["marge_annuelle", "Marge brute nécessaire par an (CA − matériel)", "€ HT", "frais_fixes + salaire_annuel", true],
  ["marge_mois", "… par mois", "€ HT", "marge_annuelle / 12"],
  ["marge_semaine", "… par semaine travaillée", "€ HT", "marge_annuelle / semaines"],
  ["marge_jour", "… par jour travaillé", "€ HT", "marge_semaine / jours_semaine"],
  [
    "salaire_taux",
    "Salaire net possible avec le taux",
    "€ / mois",
    "(heures_an * taux_essai - frais_fixes - prevoyance * cotisations_pct / 100) / (12 * (1 + cotisations_pct / 100))",
    true,
  ],
  [
    "salaire_marge",
    "Salaire net possible avec la marge",
    "€ / mois",
    "(marge_essai - frais_fixes - prevoyance * cotisations_pct / 100) / (12 * (1 + cotisations_pct / 100))",
    true,
  ],
];
const TAUX_ENTREES = [
  ["semaines", "semaines travaillées par an"],
  ["heures_semaine", "heures facturées par semaine"],
  ["jours_semaine", "jours travaillés par semaine"],
  ["salaire_net", "salaire net mensuel souhaité"],
  ["cotisations_pct", "% de cotisations sociales"],
  ["prevoyance", "prévoyance soumise à cotisations"],
  ["frais_fixes", "total des frais fixes prévus"],
  ["taux_essai", "taux horaire essayé"],
  ["marge_essai", "marge brute annuelle essayée"],
];

/** petite calculatrice : + - * / ^ ( ), nombres (virgule ou point), variables, min(a;b) max(a;b) arrondi(x) */
function evaluerFormule(texte, vars) {
  const jetons = String(texte).match(/\d+(?:[.,]\d+)?|[A-Za-z_][A-Za-z0-9_]*|[-+*/^();]|\S/g) || [];
  let i = 0;
  const voir = () => jetons[i],
    prendre = t => {
      if (t && jetons[i] !== t) throw new Error(`« ${t} » attendu`);
      return jetons[i++];
    };
  const FN = { min: Math.min, max: Math.max, arrondi: x => Math.round(x * 100) / 100, abs: Math.abs };
  const primaire = () => {
    const t = prendre();
    if (t === undefined) throw new Error("formule incomplète");
    if (t === "(") {
      const v = somme();
      prendre(")");
      return v;
    }
    if (t === "-") return -primaire();
    if (t === "+") return primaire();
    if (/^\d/.test(t)) return parseFloat(t.replace(",", "."));
    if (/^[A-Za-z_]/.test(t)) {
      if (voir() === "(" && FN[t]) {
        prendre("(");
        const a = [somme()];
        while (voir() === ";") {
          prendre();
          a.push(somme());
        }
        prendre(")");
        return FN[t](...a);
      }
      if (!(t in vars)) throw new Error(`« ${t} » inconnu`);
      if (vars[t] === undefined) throw { attente: t };
      return vars[t];
    }
    throw new Error(`« ${t} » inattendu`);
  };
  const puissance = () => {
    const b = primaire();
    return voir() === "^" ? (prendre(), Math.pow(b, puissance())) : b;
  };
  const produit = () => {
    let v = puissance();
    while (voir() === "*" || voir() === "/") v = prendre() === "*" ? v * puissance() : v / puissance();
    return v;
  };
  const somme = () => {
    let v = produit();
    while (voir() === "+" || voir() === "-") v = prendre() === "+" ? v + produit() : v - produit();
    return v;
  };
  const v = somme();
  if (i < jetons.length) throw new Error(`« ${jetons[i]} » en trop`);
  return v;
}
/** calcule toutes les formules, dans l'ordre où elles dépendent les unes des autres */
function calculTaux(T) {
  const vars = {};
  for (const [k] of TAUX_ENTREES) vars[k] = nombre(T[k]);
  vars.frais_fixes = (T.frais || []).reduce((t, f) => t + nombre(f.montant), 0);
  for (const [k] of TAUX_FORMULES) vars[k] = undefined;
  const erreurs = {},
    restantes = TAUX_FORMULES.map(f => f[0]);
  let avance = true;
  while (restantes.length && avance) {
    avance = false;
    for (const k of [...restantes]) {
      const f = TAUX_FORMULES.find(x => x[0] === k);
      try {
        const v = evaluerFormule((T.formules || {})[k] || f[3], vars);
        vars[k] = isFinite(v) ? v : 0;
        restantes.splice(restantes.indexOf(k), 1);
        avance = true;
      } catch (e) {
        if (e && e.attente) continue;
        erreurs[k] = e.message;
        vars[k] = NaN;
        restantes.splice(restantes.indexOf(k), 1);
        avance = true;
      }
    }
  }
  for (const k of restantes) {
    erreurs[k] = "formule qui dépend d'elle-même";
    vars[k] = NaN;
  }
  return { vars, erreurs };
}
function ongletCalculTaux(G, CA, ch) {
  const T =
    G.calcul_taux ||
    (G.calcul_taux = {
      semaines: 45,
      heures_semaine: 35,
      jours_semaine: 5,
      salaire_net: 2000,
      cotisations_pct: 45,
      prevoyance: 0,
      taux_essai: "",
      marge_essai: "",
      annees: [],
      formules: {},
      frais: FRAIS_FIXES_TYPES.map(l => ({ libelle: l, montant: 0 })),
    });
  T.frais = T.frais || [];
  T.annees = T.annees || [];
  T.formules = T.formules || {};
  delete T.tva;
  let editionFormules = false;
  const tableFrais = h("div", { class: "taux-table-frais" }),
    heuresAn = h("b"),
    resultats = h("div", { class: "taux-resultats" });
  const num = (obj, cle, opts) => {
    opts = opts || {};
    const v = obj[cle];
    const i = h("input", {
      type: "text",
      class: "nombre",
      inputmode: "decimal",
      value: v === "" || v == null ? "" : versChamp(v),
      style: "width:" + (opts.l || 7) + "em;text-align:right",
      placeholder: opts.placeholder || "",
      title: opts.title || "",
    });
    i.addEventListener("input", () => {
      obj[cle] = i.value.trim() === "" && opts.vide ? "" : nombre(i.value);
      recalculer();
    });
    return i;
  };
  const ligne = (libelle, input, unite, aide) =>
    h(
      "label",
      { class: "taux-ligne" },
      h("span", {}, libelle),
      h("span", {}, input, " ", unite || ""),
      aide ? h("span", { class: "aide" }, aide) : null
    );

  // --- frais fixes : colonne « Prévu » (sert au calcul) + années pour comparer ---
  const totaux = {};
  const totalCol = a => T.frais.reduce((t, f) => t + nombre(a === null ? f.montant : (f.annees || {})[a]), 0);
  function dessinerFrais() {
    const cols = [null, ...T.annees];
    const entete = h(
      "tr",
      {},
      h("th", {}, "Frais fixes annuels"),
      ...cols.map((a, j) => {
        if (a === null) return h("th", { class: "num", title: "Montants prévus : ce sont eux qui servent au calcul" }, "Prévu");
        const an = h("input", {
          type: "text",
          class: "nombre",
          value: a,
          style: "width:4em;text-align:center;font-weight:600",
          title: "Année",
        });
        an.addEventListener("change", () => {
          const n = Math.round(nombre(an.value));
          if (!n || T.annees.includes(n)) {
            an.value = a;
            return;
          }
          T.frais.forEach(f => {
            if (f.annees && a in f.annees) {
              f.annees[n] = f.annees[a];
              delete f.annees[a];
            }
          });
          T.annees[j - 1] = n;
          dessinerFrais();
        });
        return h(
          "th",
          { class: "num" },
          an,
          h(
            "button",
            {
              class: "icone",
              // (rien à copier si l'année a les mêmes montants que « Prévu » : bouton grisé ; une case vide de
              //  l'année ne vide pas le montant prévu)
              disabled: !T.frais.some(f => {
                const v = (f.annees || {})[a];
                return v !== undefined && v !== null && v !== "" && nombre(v) !== nombre(f.montant);
              }),
              title: `Copier ${a} dans la colonne « Prévu » (les cases vides de ${a} ne changent rien)`,
              onclick: () => {
                if (!confirm(`Remplacer les montants prévus par ceux de ${a} ?`)) return;
                T.frais.forEach(f => {
                  const v = (f.annees || {})[a];
                  if (v !== undefined && v !== null && v !== "") f.montant = nombre(v);
                });
                dessinerFrais();
                recalculer();
              },
            },
            "⇐"
          ),
          h(
            "button",
            {
              class: "icone",
              title: `Retirer la colonne ${a}`,
              onclick: () => {
                if (!confirm(`Retirer la colonne ${a} et ses montants ?`)) return;
                T.annees.splice(j - 1, 1);
                T.frais.forEach(f => {
                  if (f.annees) delete f.annees[a];
                });
                dessinerFrais();
                recalculer();
              },
            },
            "✕"
          )
        );
      }),
      h("th")
    );
    const lignes = T.frais.map((f, i) => {
      const lib = h("input", { type: "text", value: f.libelle || "", placeholder: "Libellé du frais" });
      lib.addEventListener("input", () => {
        f.libelle = lib.value;
      });
      return h(
        "tr",
        {},
        h("td", {}, lib),
        ...cols.map(a =>
          h(
            "td",
            { class: "num" },
            a === null ? num(f, "montant", { l: 5.5 }) : num(f.annees || (f.annees = {}), a, { l: 5.5, vide: true })
          )
        ),
        h(
          "td",
          { class: "taux-actions" },
          h(
            "button",
            {
              class: "icone",
              title: "Monter",
              disabled: i === 0,
              onclick: () => {
                T.frais.splice(i - 1, 0, T.frais.splice(i, 1)[0]);
                dessinerFrais();
              },
            },
            "↑"
          ),
          h(
            "button",
            {
              class: "icone",
              title: "Retirer ce frais",
              onclick: () => {
                T.frais.splice(i, 1);
                dessinerFrais();
                recalculer();
              },
            },
            "✕"
          )
        )
      );
    });
    const pied = h(
      "tr",
      { class: "taux-total" },
      h("td", {}, "Total"),
      ...cols.map(a => h("td", { class: "num" }, (totaux[a] = h("b")))),
      h("td")
    );
    const evol = h(
      "tr",
      { class: "taux-evol" },
      h("td", {}, "Évolution / année précédente"),
      ...cols.map(a => h("td", { class: "num" }, (totaux["e" + a] = h("span")))),
      h("td")
    );
    tableFrais.replaceChildren(
      h("table", {}, h("thead", {}, entete), h("tbody", {}, lignes), h("tfoot", {}, pied, T.annees.length ? evol : null)),
      h(
        "div",
        { style: "display:flex;gap:8px;margin-top:6px;flex-wrap:wrap" },
        h(
          "button",
          {
            class: "btn",
            onclick: () => {
              T.frais.push({ libelle: "", montant: 0 });
              dessinerFrais();
              tableFrais.querySelector("tbody tr:last-child input").focus();
            },
          },
          "+ Ajouter un frais"
        ),
        h(
          "button",
          {
            class: "btn",
            title: "Ajouter une colonne pour les frais réels d'une année, pour comparer",
            onclick: () => {
              const an = T.annees.length ? Math.min(...T.annees) - 1 : new Date().getFullYear();
              // la nouvelle colonne reprend les montants de l'année la plus proche, sinon les montants prévus
              const proche = T.annees.length ? Math.min(...T.annees) : null;
              for (const f of T.frais) {
                f.annees = f.annees || {};
                if (f.annees[an] !== undefined && f.annees[an] !== "") continue;
                const v = proche !== null ? f.annees[proche] : undefined;
                f.annees[an] = v !== undefined && v !== null && v !== "" ? v : f.montant || 0;
              }
              T.annees.push(an);
              dessinerFrais();
            },
          },
          "+ Ajouter une année"
        )
      )
    );
    majTotaux();
  }
  function majTotaux() {
    const cols = [null, ...T.annees];
    cols.forEach((a, j) => {
      const t = totalCol(a);
      if (totaux[a]) totaux[a].textContent = euros(t);
      const suiv = cols[j + 1]; // (colonnes de la plus récente à la plus ancienne)
      if (totaux["e" + a])
        totaux["e" + a].textContent =
          suiv === undefined || !totalCol(suiv)
            ? ""
            : (t - totalCol(suiv) >= 0 ? "+" : "") + (Math.round((t / totalCol(suiv) - 1) * 1000) / 10).toLocaleString("fr-FR") + " %";
    });
  }

  // --- résultats (et formules) ---
  const sorties = {};
  function dessinerResultats() {
    const bloc = ([k, lib, unite, , fort]) => {
      const val = (sorties[k] = h("b"));
      const enTete =
        k === "salaire_taux"
          ? h("span", {}, "Salaire net possible avec ", num(T, "taux_essai", { vide: true, l: 4, placeholder: "45" }), " € HT/h")
          : k === "salaire_marge"
            ? h("span", {}, "… avec une marge de ", num(T, "marge_essai", { vide: true, l: 6, placeholder: "60000" }), " € HT/an")
            : h("span", {}, lib);
      const zone = h("div", { class: "taux-res" + (fort ? " fort" : "") }, enTete, val);
      if (!editionFormules) return zone;
      const f = TAUX_FORMULES.find(x => x[0] === k);
      const ent = h("textarea", { class: "taux-formule", rows: 1, spellcheck: false });
      ent.value = T.formules[k] || f[3];
      setTimeout(() => autoHauteur(ent));
      ent.addEventListener("input", () => autoHauteur(ent));
      ent.addEventListener("input", () => {
        if (ent.value.trim() === f[3] || !ent.value.trim()) delete T.formules[k];
        else T.formules[k] = ent.value;
        recalculer();
      });
      const err = (sorties["err_" + k] = h("span", { class: "taux-err" }));
      return h(
        "div",
        { class: "taux-bloc-formule" },
        zone,
        h(
          "div",
          { class: "taux-formule-ligne" },
          h("code", {}, k, " ="),
          ent,
          h(
            "button",
            {
              class: "icone",
              title: "Formule d'origine",
              onclick: () => {
                delete T.formules[k];
                ent.value = f[3];
                autoHauteur(ent);
                recalculer();
              },
            },
            "↺"
          )
        ),
        err
      );
    };
    const F = k => TAUX_FORMULES.find(x => x[0] === k);
    resultats.replaceChildren(
      h(
        "div",
        { style: "display:flex;align-items:center;gap:8px" },
        h("h3", { style: "flex:1" }, "Résultat"),
        h(
          "button",
          {
            class: "btn" + (editionFormules ? " actif" : ""),
            title: "Voir et modifier les formules de calcul",
            onclick: () => {
              editionFormules = !editionFormules;
              dessinerResultats();
            },
          },
          editionFormules ? "Fermer les formules" : "✎ Formules"
        )
      ),
      bloc(F("taux_horaire")),
      h("hr"),
      ...["heures_an", "cotisations", "salaire_annuel", "marge_annuelle", "marge_mois", "marge_semaine", "marge_jour"].map(k => bloc(F(k))),
      h("hr"),
      bloc(F("salaire_taux")),
      bloc(F("salaire_marge")),
      ...(editionFormules
        ? [
            h(
              "div",
              { class: "aide" },
              h(
                "p",
                {},
                "Opérations : + − * / ^ et parenthèses ; fonctions min(a;b), max(a;b), arrondi(x). Une formule peut utiliser les résultats des autres (par leur nom, à gauche du « = »)."
              ),
              h("p", {}, "Valeurs saisies : ", ...TAUX_ENTREES.flatMap(([k, l], i) => [i ? " · " : "", h("code", {}, k), " (" + l + ")"])),
              Object.keys(T.formules).length
                ? h(
                    "button",
                    {
                      class: "btn",
                      onclick: () => {
                        T.formules = {};
                        dessinerResultats();
                        recalculer();
                      },
                    },
                    "Rétablir toutes les formules d'origine"
                  )
                : null
            ),
          ]
        : [])
    );
    recalculer();
  }
  function recalculer() {
    const { vars, erreurs } = calculTaux(T);
    heuresAn.textContent = (isNaN(vars.heures_an) ? "?" : Math.round(vars.heures_an * 100) / 100).toLocaleString("fr-FR") + " h";
    for (const [k, , unite] of TAUX_FORMULES) {
      const v = vars[k];
      if (sorties[k])
        sorties[k].textContent = erreurs[k]
          ? "erreur"
          : (k === "salaire_taux" && T.taux_essai === "") || (k === "salaire_marge" && T.marge_essai === "")
            ? ""
            : (unite === "h" ? (Math.round(v * 100) / 100).toLocaleString("fr-FR") : euros(v).replace(" €", "")) + " " + unite;
      if (sorties["err_" + k]) sorties["err_" + k].textContent = erreurs[k] || "";
    }
    majTotaux();
  }
  dessinerFrais();
  dessinerResultats();
  ch.push(() => {
    T.frais = T.frais.filter(f => (f.libelle || "").trim() || nombre(f.montant) || Object.values(f.annees || {}).some(v => nombre(v)));
  });
  return h(
    "div",
    { "data-onglet": "taux" },
    h(
      "div",
      { class: "taux-grille" },
      h(
        "div",
        { class: "taux-reglages" },
        h("h3", {}, "Temps de travail facturé"),
        ligne("Semaines travaillées par an", num(T, "semaines", { l: 4 }), "sem.", "hors congés, jours fériés, maladie…"),
        ligne("Heures facturées par semaine", num(T, "heures_semaine", { l: 4 }), "h", "temps sur chantier, sans l'administratif"),
        ligne("Jours travaillés par semaine", num(T, "jours_semaine", { l: 4 }), "j"),
        h("p", {}, "Soit par an : ", heuresAn),
        h("h3", {}, "Salaire et cotisations"),
        ligne("Salaire net mensuel souhaité", num(T, "salaire_net", { l: 5 }), "€"),
        ligne("Cotisations sociales", num(T, "cotisations_pct", { l: 4 }), "%", "taux approximatif ; votre comptable peut vous le donner"),
        ligne(
          "Prévoyance / mutuelle soumise à cotisations",
          num(T, "prevoyance", { l: 5 }),
          "€/an",
          "ajoutée à la base des cotisations (Madelin) ; 0 sinon"
        )
      ),
      tableFrais,
      resultats
    )
  );
}

// ---------- Import depuis Excel : aperçu (rien n'est écrit), choix ajouter / mettre à jour, puis import ----------
async function fenetreImportExcel() {
  toast("Choisissez le classeur à importer (la fenêtre peut être derrière le navigateur)…");
  let r = await api("POST", "/api/import/excel/analyse", { maj: false });
  if (r.annule) return;
  const chemin = r.chemin;
  const caseMaj = h("input", { type: "checkbox" });
  const zone = h("div", {});
  // (lignes à importer quand même, cochées une par une : [feuille, ligne])
  let forcer = [];
  const cle = e => e.feuille + "|" + e.ligne;
  const relancer = async () => {
    try {
      r = await api("POST", "/api/import/excel/analyse", { chemin, maj: caseMaj.checked, forcer });
      remplir(r);
    } catch (e) {
      erreur(e);
    }
  };
  const remplir = res => {
    const feuilles = Object.entries(res.rapport || {});
    const tableau = h(
      "table",
      { class: "table-import", style: "width:100%;border-collapse:collapse" },
      h(
        "tr",
        {},
        h("th", { style: "text-align:left" }, "Feuille"),
        h("th", {}, "Nouveaux"),
        h("th", {}, "Mis à jour"),
        h("th", {}, "Déjà là"),
        h("th", {}, "Erreurs")
      ),
      ...feuilles.map(([nom, v]) =>
        h(
          "tr",
          {},
          h("td", {}, nom),
          h("td", { style: "text-align:center" }, h("b", {}, String(v.nouveaux || 0))),
          h("td", { style: "text-align:center" }, String(v.mis_a_jour || 0)),
          h("td", { style: "text-align:center" }, String(v.deja_la || 0)),
          h("td", { style: "text-align:center;" + (v.erreurs ? "color:#b00020;font-weight:bold" : "") }, String(v.erreurs || 0))
        )
      )
    );
    const errs = res.erreurs || [];
    const ignorees = errs.filter(e => !e.avertissement).length;
    const forcables = errs.filter(e => e.force);
    const ligneErreur = e => {
      const txt = `${e.feuille}, ligne ${e.ligne} : ${e.message}`;
      if (!e.force) return h("div", { style: e.avertissement ? "color:#8a5a00" : "color:#b00020" }, txt);
      const cb = h("input", { type: "checkbox", checked: !!e.force_pris });
      cb.onchange = () => {
        forcer = forcer.filter(x => x[0] + "|" + x[1] !== cle(e));
        if (cb.checked) forcer.push([e.feuille, e.ligne]);
        relancer();
      };
      return h(
        "label",
        { style: "display:block;cursor:pointer;" + (e.force_pris ? "color:#1b5e20" : "color:#b00020") },
        cb,
        " " + txt + " — ",
        h("i", {}, "importer quand même : " + e.force)
      );
    };
    zone.replaceChildren(
      feuilles.length
        ? tableau
        : h(
            "p",
            {},
            "Aucune feuille reconnue dans ce classeur. Partez du « Modèle d'import » pour avoir les bons noms de feuilles et de colonnes."
          ),
      errs.length
        ? h(
            "details",
            { open: errs.length <= 15 || forcables.length > 0 },
            h(
              "summary",
              {},
              `${errs.length} remarque(s) — ${ignorees} ligne(s) seront ignorées` +
                (forcables.length ? " ; celles avec une case peuvent être importées quand même" : "")
            ),
            forcables.filter(e => !e.force_pris).length > 1
              ? h(
                  "button",
                  {
                    class: "btn petit",
                    style: "margin:4px 0",
                    onclick: () => {
                      forcer = forcables.map(e => [e.feuille, e.ligne]);
                      relancer();
                    },
                  },
                  "Tout importer quand même"
                )
              : null,
            h("div", { style: "max-height:260px;overflow:auto;font-size:0.9em" }, ...errs.map(ligneErreur))
          )
        : null
    );
  };
  remplir(r);
  caseMaj.onchange = relancer;
  ouvrirModale(
    "Importer depuis Excel",
    h(
      "div",
      {},
      h("p", { style: "margin-top:0" }, "Classeur : ", h("b", {}, chemin)),
      h(
        "p",
        { class: "sous" },
        "Aperçu : rien n'est encore écrit. Les devis et factures déjà présents (même numéro) ne sont jamais modifiés ; les factures importées restent hors plateforme et sans Factur-X. Une sauvegarde est faite juste avant l'import."
      ),
      h(
        "label",
        { style: "display:block;margin:8px 0" },
        caseMaj,
        " Mettre aussi à jour ce qui existe déjà (clients, articles, ouvrages, textes, main-d'œuvre)"
      ),
      zone
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const f = await api("POST", "/api/import/excel", { chemin, maj: caseMaj.checked, forcer });
              fermerModale();
              const tot = Object.values(f.rapport || {}).reduce((a, v) => a + (v.nouveaux || 0) + (v.mis_a_jour || 0), 0);
              const ign = (f.erreurs || []).filter(e => !e.avertissement).length;
              toast(`Import terminé : ${tot} élément(s) ajouté(s) ou mis à jour` + (ign ? `, ${ign} ligne(s) ignorée(s)` : ""));
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Importer"
      ),
    ],
    { largeur: "min(720px, 96vw)" }
  );
}
