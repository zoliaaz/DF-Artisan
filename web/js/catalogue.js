/* =====================================================================
   CATALOGUE : articles + ouvrages
   ===================================================================== */
const CAT = { onglet: "articles", q: "", archives: false, courant: null, famille: "" };

async function sectionCatalogue(zone, idAOuvrir) {
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  // nom de l'onglet des documents libres (Paramètres > Réglages)
  let NOM_DOCS = "Documents";
  try {
    NOM_DOCS = (await api("GET", "/api/documents-libres")).nom_onglet || NOM_DOCS;
  } catch (e) {
    /* */
  }
  let familles = []; // familles de l'onglet affiché (articles ou ouvrages : chacun les siennes)

  let form = null,
    initial = "",
    tableau = null,
    resume = null;
  const sale = () => form && JSON.stringify(form.lire()) !== initial;
  avantDeQuitter = gardeFiche(sale);
  const nombre = v => String(v ?? "").replace(".", ",");

  const COLS = {
    articles: [
      { cle: "ref", titre: "Réf.", val: a => h("b", {}, a.ref) },
      { cle: "designation", titre: "Désignation" },
      { cle: "unite", titre: "Unité" },
      { cle: "prix_achat", titre: "Achat HT", val: a => euros(a.prix_achat), classe: "d", decroissant: true },
      { cle: "coef_marge", titre: "Marge fourn.", val: a => nombre(a.coef_marge), classe: "d", defaut: false },
      { cle: "prix_vente", titre: "Vente HT", val: a => euros(a.prix_vente), classe: "d", decroissant: true },
      { cle: "tva", titre: "TVA", val: a => nombre(a.tva) + " %", classe: "d", defaut: false },
      { cle: "fournisseur", titre: "Fournisseur" },
      { cle: "categorie", titre: "Catégorie", val: a => CATEGORIES_ARTICLE[a.categorie || "fourniture"] || a.categorie, classe: "sous" },
      { cle: "famille", titre: "Famille", classe: "sous" },
      { cle: "ean", titre: "EAN", defaut: false },
      { cle: "mot_cle", titre: "Mot-clé", defaut: false },
      { cle: "origine", titre: "Origine", val: a => (a.origine === "batifree" ? "Batifree" : ""), defaut: false },
      { cle: "actif", titre: "Archivé", val: a => (a.actif ? "" : "archivé"), classe: "sous", defaut: false },
      { cle: "maj_le", titre: "Prix MAJ", val: a => dateFr(a.maj_le), classe: "sous", defaut: false, decroissant: true },
    ],
    ouvrages: [
      { cle: "ref", titre: "Réf.", val: o => h("b", {}, o.ref) },
      { cle: "designation", titre: "Désignation", val: o => designationDepliable(o.designation, o.description) },
      { cle: "famille", titre: "Famille", classe: "sous" },
      { cle: "unite", titre: "Unité" },
      { cle: "heures", titre: "Heures", val: o => nombre(o.heures) + " h", classe: "d", defaut: false },
      { cle: "materiel", titre: "Matériel", val: o => euros(o.materiel || 0), classe: "d", defaut: false, decroissant: true },
      { cle: "debourse", titre: "Déboursé", val: o => euros(o.debourse), classe: "d", defaut: false, decroissant: true },
      { cle: "prix", titre: "Prix HT", val: o => euros(o.prix), classe: "d", decroissant: true },
      { cle: "tva", titre: "TVA", val: o => nombre(o.tva) + " %", classe: "d", defaut: false },
      { cle: "date_tarif", titre: "Tarif validé le", val: o => dateFr(o.date_tarif), classe: "sous", decroissant: true },
      { cle: "mot_cle", titre: "Mot-clé", defaut: false },
    ],
  };

  async function recharger() {
    if (!tableau) return;
    if (CAT.onglet === "lots") {
      const l = await api("GET", "/api/lots?q=" + encodeURIComponent(CAT.q));
      tableau.maj(l);
      resume.textContent = l.length + " lot(s)";
    } else if (CAT.onglet === "articles") {
      const r = await api(
        "GET",
        `/api/articles?q=${encodeURIComponent(CAT.q)}&archives=${CAT.archives ? 1 : 0}&limite=1500&famille=${encodeURIComponent(CAT.famille)}&categorie=${encodeURIComponent(CAT.categorie || "")}`
      );
      tableau.maj(r.articles);
      resume.textContent = r.total > r.articles.length ? `${r.articles.length} sur ${r.total} — affinez` : `${r.total} article(s)`;
    } else {
      const l = await api("GET", "/api/ouvrages?q=" + encodeURIComponent(CAT.q) + "&famille=" + encodeURIComponent(CAT.famille));
      tableau.maj(l);
      resume.textContent = l.length + " ouvrage(s)";
    }
  }

  async function afficherTableau() {
    if (sale() && !confirm("Des modifications ne sont pas enregistrées. Les abandonner ?")) return;
    form = null;
    CAT.courant = null;
    fiche.innerHTML = "";
    if (CAT.onglet === "mo") {
      await afficherMainOeuvre();
      return;
    }
    if (CAT.onglet === "lots") {
      await afficherLots();
      return;
    }
    if (CAT.onglet === "textes") {
      await afficherTextes();
      return;
    }
    if (CAT.onglet === "documents" && !documentsLibresActifs()) CAT.onglet = "articles";
    if (CAT.onglet === "documents") {
      await afficherDocumentsLibres();
      return;
    }
    const art = CAT.onglet === "articles",
      genre = art ? "article" : "ouvrage";
    familles = await api("GET", "/api/familles?genre=" + genre);
    remplirListeFamilles(familles, genre);
    if (CAT.famille && !famillesEtNiveaux(familles).includes(CAT.famille)) CAT.famille = ""; // (famille de l'autre onglet)
    // plusieurs lignes cochées : leur mettre la même famille
    const barreChoix = h("div", { class: "barre-choix cache" });
    const majBarreChoix = n => {
      barreChoix.classList.toggle("cache", !n);
      if (!n) return;
      const champ = h("input", { type: "text", list: "familles-" + genre, placeholder: "Famille > Sous-famille", style: "width:280px" });
      const appliquer = async f => {
        try {
          const r = await api("POST", "/api/familles/appliquer", { genre, ids: tableau.selection(), famille: f });
          toast(`${r.nombre} ${art ? "article(s)" : "ouvrage(s)"} : ` + (f ? "famille « " + f + " »" : "sans famille"));
          familles = await api("GET", "/api/familles?genre=" + genre);
          remplirListeFamilles(familles, genre);
          tableau.viderSelection();
          await recharger();
        } catch (e) {
          erreur(e);
        }
      };
      barreChoix.replaceChildren(
        h("b", {}, `${n} ${art ? "article(s)" : "ouvrage(s)"} coché(s)`),
        h("span", {}, "Famille :"),
        champ,
        h(
          "button",
          {
            class: "btn principal petit",
            onclick: () => {
              if (champ.value.trim()) appliquer(champ.value.trim());
              else champ.focus();
            },
          },
          "Appliquer"
        ),
        h(
          "button",
          {
            class: "btn petit",
            onclick: () => {
              if (confirm("Retirer la famille des lignes cochées ?")) appliquer("");
            },
          },
          "Sans famille"
        ),
        h("span", { class: "espace" }),
        h(
          "button",
          {
            class: "btn petit danger",
            title: "Supprimer du catalogue les lignes cochées (les devis déjà faits ne changent pas)",
            onclick: async () => {
              const ids = tableau.selection();
              if (
                !confirm(
                  `Supprimer ${ids.length} ${art ? "article(s)" : "ouvrage(s)"} du catalogue ?\n\nLes devis et factures déjà faits ne changent pas.` +
                    (art ? " Un article utilisé dans des ouvrages y reste tel quel." : "")
                )
              )
                return;
              let n = 0;
              try {
                for (const id of ids) {
                  await api("DELETE", (art ? "/api/articles/" : "/api/ouvrages/") + id);
                  n++;
                }
              } catch (e) {
                erreur(e);
              }
              toast(`${n} ${art ? "article(s)" : "ouvrage(s)"} supprimé(s)`);
              tableau.viderSelection();
              await recharger();
            },
          },
          "Supprimer"
        ),
        h("button", { class: "btn petit", onclick: () => tableau.viderSelection() }, "Tout décocher")
      );
      champ.addEventListener("keydown", e => {
        if (e.key === "Enter" && champ.value.trim()) appliquer(champ.value.trim());
      });
    };
    tableau = tableauDonnees({
      id: art ? "articles" : "ouvrages",
      tri: { cle: "designation", sens: 1 },
      doubleClic: true,
      selection: true,
      surSelection: majBarreChoix,
      colonnes: COLS[CAT.onglet],
      classeLigne: l => (art && !l.actif ? "archive" : ""),
      clic: l => ouvrir(l.id).catch(erreur),
      vide:
        CAT.q || CAT.famille
          ? "Rien ne correspond à la recherche."
          : art
            ? "Catalogue vide. Paramètres > Reprise depuis Batifree pour récupérer vos articles et vos ouvrages."
            : "Aucun ouvrage. Un ouvrage regroupe des articles et de la main d'œuvre : son prix se calcule tout seul.",
    });
    resume = h("span", { class: "sous" });
    const onglets = ongletsCatalogue();
    const recherche = champRecherche(
      CAT.q,
      art ? "Rechercher (réf., désignation, EAN, fournisseur)…" : "Rechercher (réf., désignation, description)…",
      async q => {
        CAT.q = q;
        await recharger();
      }
    );
    // filtre par famille : entonnoir dans le titre de la colonne Famille (le tri reste libre sur les autres colonnes)
    const colFam = COLS[CAT.onglet].find(c => c.cle === "famille");
    if (colFam)
      colFam.outil = () => {
        const sel = h(
          "select",
          { class: "entonnoir-choix", title: "Filtrer par famille (une famille montre aussi ses sous-familles)" },
          h("option", { value: "" }, "Toutes les familles"),
          optionsFamilles(familles)
        );
        sel.value = famillesEtNiveaux(familles).includes(CAT.famille) ? CAT.famille : "";
        sel.addEventListener("change", () => {
          CAT.famille = sel.value;
          afficherTableau().catch(erreur);
        });
        return h(
          "span",
          { class: "entonnoir" + (CAT.famille ? " actif" : ""), title: CAT.famille ? "Filtre : " + CAT.famille : "Filtrer par famille" },
          iconeEntonnoir(),
          sel
        );
      };
    const choixFamille = CAT.famille
      ? h(
          "span",
          { class: "puce filtre-famille", title: "Filtre de la colonne Famille" },
          "Famille : " + CAT.famille.split(" > ").pop(),
          h(
            "button",
            {
              class: "icone",
              title: "Retirer le filtre",
              onclick: () => {
                CAT.famille = "";
                afficherTableau().catch(erreur);
              },
            },
            "✕"
          )
        )
      : null;
    const boutonFamilles = h(
      "button",
      {
        class: "btn",
        type: "button",
        title: "Créer, renommer, ranger ou supprimer les familles et sous-familles",
        onclick: () =>
          fenetreFamilles(genre, async () => {
            familles = await api("GET", "/api/familles?genre=" + genre);
            remplirListeFamilles(familles, genre);
            if (CAT.famille && !famillesEtNiveaux(familles).includes(CAT.famille)) CAT.famille = ""; // famille renommée ou supprimée
            await afficherTableau();
          }).catch(erreur),
      },
      "Familles…"
    );
    const archives = art
      ? h(
          "label",
          { class: "case sous case-archives", title: "Afficher aussi les articles archivés" },
          h("input", {
            type: "checkbox",
            checked: CAT.archives,
            onchange: e => {
              CAT.archives = e.target.checked;
              recharger().catch(erreur);
            },
          }),
          "Archivés"
        )
      : null;
    // articles : fournitures, matériel / engins, sous-traitance (comme les catégories de Batifree)
    const choixCategorie = art
      ? h(
          "select",
          {
            class: "filtre-court",
            title: "Catégorie d'article",
            onchange: e => {
              CAT.categorie = e.target.value;
              recharger().catch(erreur);
            },
          },
          h("option", { value: "" }, "Toutes catégories"),
          Object.entries(CATEGORIES_ARTICLE).map(([k, v]) => h("option", { value: k, selected: CAT.categorie === k }, v))
        )
      : null;
    const boutonNouveau = h(
      "button",
      {
        class: "btn principal",
        type: "button",
        title: art ? "Créer un article" : "Créer un ouvrage",
        onclick: () => ouvrir(null).catch(erreur),
      },
      art ? "+ Article" : "+ Ouvrage"
    );
    ajouterA(
      fiche,
      entetePage(
        "Catalogue",
        boutonNouveau,
        recherche,
        onglets,
        choixCategorie,
        choixFamille,
        boutonFamilles,
        archives,
        h("span", { class: "espace" }),
        resume
      ),
      barreChoix,
      tableau.el,
      h(
        "p",
        { class: "aide" },
        "Double-clic sur une ligne : ouvrir la fiche · cases à gauche : cocher plusieurs lignes (pour leur mettre une famille) · clic sur un titre : trier · ⚙ ou clic droit sur les titres : choisir et ranger les colonnes."
      )
    );
    await recharger();
    setTimeout(() => recherche.focus(), 30);
  }
  function changer(o) {
    CAT.onglet = o;
    afficherTableau().catch(erreur);
  }
  function ongletsCatalogue() {
    return h(
      "div",
      { class: "sous-onglets" },
      [
        ["articles", "Articles"],
        ["ouvrages", "Ouvrages"],
        ["lots", "Lots"],
        ["textes", "Textes"],
        ["documents", NOM_DOCS],
        ["mo", "Main d'œuvre"],
      ]
        .filter(([o]) => o !== "documents" || documentsLibresActifs())
        .map(([o, lib]) => h("button", { class: CAT.onglet === o ? "actif" : "", onclick: () => changer(o) }, lib))
    );
  }
  /* onglet Main d'œuvre : les taux horaires (codes utilisés dans les ouvrages et les devis) */
  /** ouvrages qui utilisent un taux de main d'œuvre (clic : ouvrir la fiche) */
  async function ouvragesDuTaux(code) {
    const l = await api("GET", "/api/main-oeuvre/ouvrages?code=" + encodeURIComponent(code));
    // remplacer ce taux par un autre dans tous ces ouvrages (il pourra ensuite être supprimé)
    const autres = tauxMO().filter(t => t.code !== code && !t.archive);
    const choix = h(
      "select",
      { style: "width:auto;max-width:360px" },
      autres.map(t => h("option", { value: t.code }, `${t.code} — ${t.libelle || ""} (${versChamp(t.taux, 2)} €/h)`))
    );
    const remplacer = async () => {
      if (!choix.value) return;
      if (
        !confirm(
          `Remplacer « ${code} » par « ${choix.value} » dans ces ${l.length} ouvrage(s) ?\n\nLeur prix calculé suivra le nouveau taux (sauf un prix imposé). Les devis déjà faits ne changent pas.`
        )
      )
        return;
      try {
        const r = await api("POST", "/api/main-oeuvre/remplacer", { ancien: code, nouveau: choix.value });
        fermerModale();
        toast(`${r.ouvrages} ouvrage(s) passés à « ${choix.value} » : « ${code} » peut être supprimé`);
        initial = JSON.stringify(form ? form.lire() : null);
        await afficherTableau();
      } catch (e) {
        erreur(e);
      }
    };
    ouvrirModale(
      `Ouvrages qui utilisent « ${code} »`,
      [
        h(
          "p",
          { class: "aide", style: "margin-top:0" },
          "Clic sur un ouvrage : ouvrir sa fiche (pour changer sa main d'œuvre à la main). Ou d'un coup pour tous :"
        ),
        h(
          "div",
          { style: "display:flex;gap:8px;align-items:center;margin-bottom:10px" },
          h("span", { style: "white-space:nowrap" }, "Remplacer par"),
          choix,
          h("button", { class: "btn principal", onclick: remplacer }, "Remplacer dans tous")
        ),
        h(
          "div",
          { style: "max-height:55vh;overflow:auto" },
          h(
            "table",
            { class: "resultats" },
            h(
              "tbody",
              {},
              l.map(o =>
                h(
                  "tr",
                  {
                    class: "cliquable" + (o.actif ? "" : " archive"),
                    title: "Ouvrir la fiche",
                    onclick: () => {
                      fermerModale();
                      ouvrir(o.id, "ouvrages").catch(erreur);
                    },
                  },
                  h("td", {}, h("b", {}, o.ref)),
                  h("td", {}, o.designation || ""),
                  h("td", { class: "sous" }, o.famille || "")
                )
              )
            )
          )
        ),
      ],
      [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
      { largeur: "700px" }
    );
  }
  async function afficherMainOeuvre() {
    tableau = null;
    const usage = await api("GET", "/api/main-oeuvre/usage").catch(() => ({}));
    const cat = JSON.parse(JSON.stringify(PARAMS.catalogue || {}));
    cat.main_oeuvre = cat.main_oeuvre || [];
    const depart = JSON.stringify([cat.main_oeuvre, cat.code_mo_defaut]);
    const corps = h("tbody");
    const dessiner = () => {
      corps.innerHTML = "";
      cat.main_oeuvre.forEach((t, k) => {
        const code = h("input", { type: "text", value: t.code || "", placeholder: "code" });
        code.addEventListener("input", () => {
          if (cat.code_mo_defaut === t.code) cat.code_mo_defaut = code.value.trim();
          t.code = code.value.trim();
        });
        const lib = h("input", { type: "text", value: t.libelle || "", placeholder: "libellé" });
        lib.addEventListener("input", () => {
          t.libelle = lib.value;
        });
        const taux = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(t.taux, 2) });
        taux.addEventListener("input", () => {
          t.taux = nombre(taux.value);
        });
        const def = h("input", {
          type: "radio",
          name: "mo-defaut-cat",
          checked: cat.code_mo_defaut === t.code,
          title: "Taux proposé pour une nouvelle main d'œuvre",
        });
        def.addEventListener("change", () => {
          cat.code_mo_defaut = t.code;
        });
        const n = usage[t.code] || 0;
        if (t.archive) def.disabled = true;
        corps.append(
          h(
            "tr",
            { class: t.archive ? "archive" : "" },
            h("td", {}, code),
            h("td", {}, lib),
            h("td", {}, taux),
            h("td", { class: "sous" }, "€ HT / h"),
            h("td", {}, t.archive ? h("span", { class: "puce" }, "archivé") : h("label", { class: "case sous" }, def, "par défaut")),
            h(
              "td",
              { class: "sous" },
              n
                ? h(
                    "button",
                    {
                      class: "lien",
                      title: "Voir les ouvrages qui utilisent ce taux",
                      onclick: () => ouvragesDuTaux(t.code).catch(erreur),
                    },
                    `${n} ouvrage(s)`
                  )
                : ""
            ),
            h(
              "td",
              { style: "white-space:nowrap" },
              // ordre des taux : celui des listes de choix (compositions, étude, achats)
              h(
                "button",
                {
                  class: "icone",
                  title: "Monter (ordre des listes)",
                  disabled: k === 0,
                  onclick: () => {
                    const m = cat.main_oeuvre;
                    [m[k - 1], m[k]] = [m[k], m[k - 1]];
                    dessiner();
                  },
                },
                "↑"
              ),
              h(
                "button",
                {
                  class: "icone",
                  title: "Descendre (ordre des listes)",
                  disabled: k === cat.main_oeuvre.length - 1,
                  onclick: () => {
                    const m = cat.main_oeuvre;
                    [m[k + 1], m[k]] = [m[k], m[k + 1]];
                    dessiner();
                  },
                },
                "↓"
              ),
              " ",
              t.archive
                ? h(
                    "button",
                    {
                      class: "btn petit",
                      title: "Le proposer de nouveau dans les listes",
                      onclick: () => {
                        delete t.archive;
                        dessiner();
                      },
                    },
                    "Réactiver"
                  )
                : null,
              " ",
              n
                ? h(
                    "span",
                    {
                      class: "sous",
                      title:
                        "Utilisé dans des ouvrages : cliquez sur « " +
                        n +
                        " ouvrage(s) » pour leur donner un autre taux, puis il pourra être supprimé",
                    },
                    "—"
                  )
                : h(
                    "button",
                    {
                      class: "icone danger",
                      title: "Supprimer ce taux (utilisé dans aucun ouvrage)",
                      onclick: () => {
                        cat.main_oeuvre.splice(k, 1);
                        dessiner();
                      },
                    },
                    "✕"
                  )
            )
          )
        );
      });
    };
    dessiner();
    form = { lire: () => [cat.main_oeuvre, cat.code_mo_defaut] };
    initial = depart;
    const enregistrerMO = async () => {
      try {
        if (cat.main_oeuvre.some(t => !t.code)) {
          toast("Chaque taux doit avoir un code", true);
          return;
        }
        const codes = cat.main_oeuvre.map(t => t.code);
        if (new Set(codes).size !== codes.length) {
          toast("Deux taux ont le même code", true);
          return;
        }
        majVersionParams(
          await api("PUT", "/api/parametres", { catalogue: { main_oeuvre: cat.main_oeuvre, code_mo_defaut: cat.code_mo_defaut } })
        );
        await chargerParams();
        initial = JSON.stringify([cat.main_oeuvre, cat.code_mo_defaut]);
        toast("Taux de main d'œuvre enregistrés");
      } catch (e) {
        erreur(e);
      }
    };
    // la recherche est seulement masquée (pas retirée) : les onglets restent à la même place
    const rechercheMasquee = champRecherche("", "", () => {});
    rechercheMasquee.style.visibility = "hidden";
    rechercheMasquee.tabIndex = -1;
    const ajouterTaux = () => {
      cat.main_oeuvre.push({ code: "", libelle: "Main d'œuvre", taux: 50 });
      dessiner();
      corps.querySelector("tr:last-child input").focus();
    };
    CAT.ajouterTaux = ajouterTaux;
    ajouterA(
      fiche,
      entetePage(
        "Catalogue",
        rechercheMasquee,
        ongletsCatalogue(),
        h("span", { class: "espace" }),
        h("button", { class: "btn", type: "button", onclick: ajouterTaux }, "+ Taux de main d'œuvre"),
        h("button", { class: "btn principal", "data-enregistrer": true, onclick: enregistrerMO }, "Enregistrer")
      ),
      h(
        "table",
        { class: "resultats taux-mo" },
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            h("th", {}, "Code"),
            h("th", {}, "Libellé"),
            h("th", {}, "Taux"),
            h("th"),
            h("th"),
            h("th", {}, "Utilisé dans"),
            h("th")
          )
        ),
        corps
      ),
      h(
        "p",
        { class: "aide" },
        "Le code relie la main d'œuvre des ouvrages et des devis à son taux (coût horaire HT). Changer un taux change le prix des ouvrages qui l'utilisent ; les devis déjà faits gardent leurs prix."
      )
    );
  }

  /* onglet Lots : des lots tout faits (titre + lignes), insérés d'un coup dans un devis */
  /* onglet Textes : modèles de texte, ajoutés dans l'étude par « + Texte » */
  async function afficherTextes() {
    let liste = [];
    const corps = h("tbody");
    const resumeT = h("span", { class: "sous" });
    const charger = async () => {
      liste = await api("GET", "/api/textes?q=" + encodeURIComponent(CAT.q || ""));
      resumeT.textContent = liste.length + " modèle(s) de texte";
      corps.replaceChildren(
        ...(liste.length
          ? liste.map(t =>
              h(
                "tr",
                { style: "cursor:pointer", ondblclick: () => fenetreTexteCatalogue(t, charger) },
                h("td", {}, h("b", {}, t.titre)),
                h("td", { class: "sous" }, t.famille || ""),
                h(
                  "td",
                  { class: "sous", style: "white-space:pre-line" },
                  (t.texte || "").replace(/\*\*|\[\/?[a-z]+(=[^\]]*)?\]/gi, "").slice(0, 220) + ((t.texte || "").length > 220 ? "…" : "")
                )
              )
            )
          : [
              h(
                "tr",
                {},
                h(
                  "td",
                  { colspan: 3, class: "sous" },
                  CAT.q
                    ? "Rien ne correspond à la recherche."
                    : "Aucun modèle de texte. « + Nouveau texte » pour en créer un (ex. conditions d'accès au chantier, garanties, réserves…)."
                )
              ),
            ])
      );
    };
    const recherche = champRecherche(CAT.q, "Rechercher (titre, texte)…", async q => {
      CAT.q = q;
      await charger();
    });
    ajouterA(
      fiche,
      entetePage(
        "Catalogue",
        h("button", { class: "btn principal", type: "button", onclick: () => fenetreTexteCatalogue(null, charger) }, "+ Nouveau texte"),
        recherche,
        ongletsCatalogue(),
        h("span", { class: "espace" }),
        resumeT
      ),
      h(
        "table",
        { class: "resultats" },
        h(
          "thead",
          {},
          h("tr", {}, h("th", { style: "width:240px" }, "Titre"), h("th", { style: "width:140px" }, "Famille"), h("th", {}, "Texte"))
        ),
        corps
      ),
      h(
        "p",
        { class: "aide" },
        "Double-clic sur une ligne : modifier le texte · dans l'étude d'un devis ou d'une facture, « + Texte » (Alt+X) propose ces modèles."
      )
    );
    await charger();
    setTimeout(() => recherche.focus(), 30);
  }

  /* onglet Documents : modèles de documents libres (attestations, formulaires…) remplis avec un client, un devis, une facture */
  async function afficherDocumentsLibres() {
    const corps = h("tbody"),
      resumeD = h("span", { class: "sous" });
    const charger = async () => {
      const r = await api("GET", "/api/documents-libres");
      const q = (CAT.q || "").toLowerCase(),
        liste = r.modeles.filter(m => !q || m.nom.toLowerCase().includes(q));
      resumeD.textContent = r.modeles.length + " modèle(s)";
      corps.replaceChildren(
        ...(liste.length
          ? liste.map(m =>
              h(
                "tr",
                { style: "cursor:pointer", ondblclick: () => fenetreDocumentLibre({ modele: m.id }) },
                h("td", {}, h("b", {}, m.nom)),
                h("td", { class: "sous" }, m.modifie_le ? dateFr(m.modifie_le.slice(0, 10)) : ""),
                h(
                  "td",
                  { style: "white-space:nowrap;text-align:right" },
                  h(
                    "button",
                    {
                      class: "btn petit principal",
                      title: "Remplir avec un client, un devis ou une facture, puis imprimer ou créer le PDF",
                      onclick: e => {
                        e.stopPropagation();
                        fenetreDocumentLibre({ modele: m.id });
                      },
                    },
                    iconeImprimante(),
                    "Imprimer…"
                  ),
                  " ",
                  h(
                    "button",
                    {
                      class: "btn petit",
                      title: "Modifier l'en-tête, le corps et le pied de page",
                      onclick: e => {
                        e.stopPropagation();
                        window.open("/mise-en-page.html?libre=" + m.id, "_blank");
                      },
                    },
                    "✎ Modifier"
                  ),
                  " ",
                  h(
                    "button",
                    {
                      class: "btn petit",
                      onclick: async e => {
                        e.stopPropagation();
                        try {
                          await api("POST", "/api/documents-libres/" + m.id + "/dupliquer", {});
                          await charger();
                        } catch (er) {
                          erreur(er);
                        }
                      },
                    },
                    "Dupliquer"
                  ),
                  " ",
                  h(
                    "button",
                    {
                      class: "btn petit danger",
                      onclick: async e => {
                        e.stopPropagation();
                        if (!(await demanderOui("Supprimer le modèle « " + m.nom + " » ?"))) return;
                        try {
                          await api("DELETE", "/api/documents-libres/" + m.id);
                          await charger();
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
          : [
              h(
                "tr",
                {},
                h(
                  "td",
                  { colspan: 3, class: "sous" },
                  CAT.q
                    ? "Rien ne correspond à la recherche."
                    : "Aucun modèle. « + Nouveau document » : une attestation (mise en sécurité, consignation…), un formulaire de maintenance… avec l'en-tête, le corps et le pied de page de votre choix, et les {{champs}} du client, du devis ou de la facture."
                )
              ),
            ])
      );
    };
    // (modèle enregistré dans l'éditeur, ouvert dans un autre onglet : la liste se met à jour)
    const ecoute = e => {
      if (e.origin === location.origin && e.data && e.data.dfa === "documents-libres") {
        if (!fiche.isConnected) window.removeEventListener("message", ecoute);
        else charger().catch(() => {});
      }
    };
    window.addEventListener("message", ecoute);
    const recherche = champRecherche(CAT.q, "Rechercher un modèle…", async q => {
      CAT.q = q;
      await charger();
    });
    ajouterA(
      fiche,
      entetePage(
        "Catalogue",
        h(
          "button",
          { class: "btn principal", type: "button", onclick: () => window.open("/mise-en-page.html?libre=nouveau", "_blank") },
          "+ Nouveau document"
        ),
        recherche,
        ongletsCatalogue(),
        h("span", { class: "espace" }),
        resumeD
      ),
      h(
        "table",
        { class: "resultats" },
        h(
          "thead",
          {},
          h("tr", {}, h("th", {}, "Modèle"), h("th", { style: "width:110px" }, "Modifié le"), h("th", { style: "width:420px" }))
        ),
        corps
      ),
      h(
        "p",
        { class: "aide" },
        "Documents libres : attestations, formulaires de maintenance… L'éditeur (✎ Modifier) règle l'en-tête, le corps et le pied de page ; les {{champs}} (client, devis, facture, entreprise, date du jour) sont remplis à l'impression avec ce que vous choisissez. Le nom de cet onglet se change dans Paramètres > Réglages."
      )
    );
    await charger();
    setTimeout(() => recherche.focus(), 30);
  }

  async function afficherLots() {
    tableau = tableauDonnees({
      id: "lots",
      tri: { cle: "designation", sens: 1 },
      doubleClic: true,
      colonnes: [
        { cle: "ref", titre: "Réf.", val: x => h("b", {}, x.ref || "") },
        { cle: "designation", titre: "Titre du lot" },
        { cle: "famille", titre: "Famille", classe: "sous" },
        { cle: "nb_lignes", titre: "Lignes", classe: "d" },
        { cle: "prix", titre: "Prix HT", val: x => euros(x.prix), classe: "d", decroissant: true },
      ],
      clic: x => ouvrir(x.id).catch(erreur),
      vide: CAT.q
        ? "Rien ne correspond à la recherche."
        : "Aucun lot. Un lot regroupe plusieurs lignes à mettre ensemble dans un devis (ex. le matériel sur une ligne, la main d'œuvre sur une autre) : « + Nouveau lot », ou dans un devis, bouton ⤓ catalogue d'un lot.",
    });
    resume = h("span", { class: "sous" });
    const recherche = champRecherche(CAT.q, "Rechercher (réf., titre, lignes)…", async q => {
      CAT.q = q;
      await recharger();
    });
    ajouterA(
      fiche,
      entetePage(
        "Catalogue",
        h("button", { class: "btn principal", type: "button", onclick: () => ouvrir(null).catch(erreur) }, "+ Nouveau lot"),
        recherche,
        ongletsCatalogue(),
        h("span", { class: "espace" }),
        resume
      ),
      tableau.el,
      h(
        "p",
        { class: "aide" },
        "Dans un devis, « + Depuis le catalogue » (filtre « Lots ») ajoute le lot avec toutes ses lignes, aux prix actuels des articles et des ouvrages du catalogue. Dans un devis, le bouton ⤓ catalogue d'un lot l'enregistre ici."
      )
    );
    await recharger();
    setTimeout(() => recherche.focus(), 30);
  }

  async function ouvrir(id, onglet) {
    if (sale() && !confirm("Des modifications ne sont pas enregistrées. Les abandonner ?")) return;
    if (onglet) CAT.onglet = onglet;
    CAT.courant = id;
    tableau = null;
    if (CAT.onglet === "mo") CAT.onglet = "articles";
    if (CAT.onglet === "textes") {
      CAT.courant = null;
      await afficherTableau();
      fenetreTexteCatalogue(null, () => afficherTableau());
      return;
    }
    if (CAT.onglet === "lots") {
      const lot = id ? await api("GET", "/api/lots/" + id) : null;
      form = formulaireLot(lot);
      initial = JSON.stringify(form.lire());
      fiche.innerHTML = "";
      ajouterA(
        fiche,
        h(
          "div",
          { class: "entete-fiche" },
          h("button", { class: "btn petit", onclick: () => afficherTableau().catch(erreur) }, "← Tous les lots"),
          h("h2", {}, lot ? lot.ref || lot.designation : "Nouveau lot"),
          h("span", { class: "espace" }),
          h("button", { class: "btn principal", "data-enregistrer": true, onclick: enregistrer }, "Enregistrer"),
          lot ? h("button", { class: "btn danger", onclick: supprimer }, "Supprimer") : null
        ),
        form.el
      );
      return;
    }
    const retour = h(
      "button",
      { class: "btn petit", onclick: () => afficherTableau().catch(erreur) },
      CAT.onglet === "articles" ? "← Tous les articles" : "← Tous les ouvrages"
    );
    if (CAT.onglet === "articles") {
      const a = id ? await api("GET", "/api/articles/" + id) : null;
      form = formulaireArticle(a);
      initial = JSON.stringify(form.lire());
      fiche.innerHTML = "";
      ajouterA(
        fiche,
        h(
          "div",
          { class: "entete-fiche" },
          retour,
          h("h2", {}, a ? a.ref : "Nouvel article"),
          a && a.origine === "batifree"
            ? h(
                "span",
                { class: "puce", title: "Ses prix seront mis à jour à la prochaine reprise du catalogue Batifree (Paramètres)" },
                "importé de Batifree"
              )
            : null,
          a && !a.actif ? h("span", { class: "puce" }, "archivé") : null,
          h("span", { class: "espace" }),
          h("button", { class: "btn principal", "data-enregistrer": true, onclick: enregistrer }, "Enregistrer"),
          a ? h("button", { class: "btn danger", onclick: supprimer }, "Supprimer") : null
        ),
        form.el
      );
      if (a) fiche.append(historiqueArticle(a));
    } else {
      const o = id ? await api("GET", "/api/ouvrages/" + id) : null;
      form = formulaireOuvrage(o);
      initial = JSON.stringify(form.lire());
      fiche.innerHTML = "";
      ajouterA(
        fiche,
        h(
          "div",
          { class: "entete-fiche" },
          retour,
          h("h2", {}, o ? o.ref : "Nouvel ouvrage"),
          h("span", { class: "espace" }),
          h("button", { class: "btn principal", "data-enregistrer": true, onclick: enregistrer }, "Enregistrer"),
          o ? h("button", { class: "btn danger", onclick: supprimer }, "Supprimer") : null
        ),
        form.el
      );
      if (o) fiche.append(historiqueOuvrage(o));
    }
  }
  /* « + Nouveau » de la barre de gauche : article ou ouvrage selon le sous-onglet en cours */
  CAT.ouvrir = ouvrir;
  /** « + Nouveau » de la colonne de gauche : article, ouvrage, lot ou taux de main d'œuvre */
  CAT.nouveau = async quoi => {
    if (quoi === "mo") {
      if (CAT.onglet !== "mo") {
        CAT.onglet = "mo";
        await afficherTableau();
      }
      if (CAT.ajouterTaux) CAT.ajouterTaux();
      return;
    }
    await ouvrir(null, quoi);
  };
  async function enregistrer() {
    try {
      const url = CAT.onglet === "articles" ? "/api/articles" : CAT.onglet === "lots" ? "/api/lots" : "/api/ouvrages";
      if (form.enregistrerSous) await form.enregistrerSous();
      const v = form.lire();
      delete v.sous_modifies;
      const r = CAT.courant ? await api("PUT", url + "/" + CAT.courant, v) : await api("POST", url, v);
      initial = JSON.stringify(form.lire());
      CAT.courant = r.id;
      await ouvrir(r.id);
      toast("Enregistré");
    } catch (e) {
      erreur(e);
    }
  }
  async function supprimer() {
    const quoi = CAT.onglet === "articles" ? "cet article" : CAT.onglet === "lots" ? "ce lot" : "cet ouvrage";
    if (!confirm(`Supprimer ${quoi} du catalogue ? (Les devis déjà faits ne changent pas.)`)) return;
    try {
      await api(
        "DELETE",
        (CAT.onglet === "articles" ? "/api/articles/" : CAT.onglet === "lots" ? "/api/lots/" : "/api/ouvrages/") + CAT.courant
      );
      form = null;
      CAT.courant = null;
      await afficherTableau();
    } catch (e) {
      erreur(e);
    }
  }
  if (idAOuvrir) await ouvrir(idAOuvrir);
  else await afficherTableau();
}

/** fiche d'un lot du catalogue : titre, réf., famille, et ses lignes (articles, ouvrages, lignes libres, textes) */
function formulaireLot(lot) {
  lot = Object.assign({ ref: "", designation: "", famille: "", quantite: 1, notes: "", lignes: [] }, lot || {});
  const lignes = JSON.parse(JSON.stringify(lot.lignes || []));
  const ch = {};
  const e = (libelle, cle, classe, placeholder) => {
    const i = h("input", { type: "text", value: lot[cle] ?? "", placeholder: placeholder || "" });
    ch[cle] = i;
    return h("label", { class: "champ " + (classe || "") }, h("span", {}, libelle), i);
  };
  const corps = h("tbody"),
    total = h("b");
  const majTotal = () => {
    total.textContent = euros(lignes.reduce((t, l) => t + totalLigne(l), 0));
  };
  const dessiner = () => {
    corps.innerHTML = "";
    lignes.forEach((l, k) => {
      const des = h("textarea", { rows: Math.min(4, String(l.designation || "").split("\n").length), style: "width:100%" });
      des.value = l.designation || "";
      des.addEventListener("input", () => {
        l.designation = des.value;
      });
      const nb = (cle, dec) => {
        const i = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(l[cle], dec), style: "width:80px" });
        i.addEventListener("input", () => {
          l[cle] = nombre(i.value);
          if (cle === "prix_unitaire" && l.type === "tache") l.prix_impose = 1;
          totLigne.textContent = euros(totalLigne(l));
          majTotal();
        });
        return i;
      };
      const totLigne = h("td", { class: "prix" }, CHIFFRES.includes(l.type) ? euros(totalLigne(l)) : "");
      const u = h("input", { type: "text", value: l.unite || "", list: "unites", style: "width:60px" });
      u.addEventListener("input", () => {
        l.unite = u.value;
      });
      const tva = h(
        "select",
        {},
        tauxAvec(l.tva ?? 20).map(t => h("option", { value: t, selected: nombre(l.tva) === t }, String(t).replace(".", ",") + " %"))
      );
      tva.addEventListener("change", () => {
        l.tva = nombre(tva.value);
      });
      const chiffree = CHIFFRES.includes(l.type);
      corps.append(
        h(
          "tr",
          {},
          h(
            "td",
            { class: "sous", style: "white-space:nowrap" },
            { tache: "Ouvrage", ligne: l.article_id ? "Article" : "Ligne libre", texte: "Texte", lot: "Sous-lot" }[l.type] || l.type
          ),
          h("td", { style: "padding-left:" + (4 + (l.niveau || 0) * 18) + "px" }, des),
          h("td", {}, chiffree ? u : null),
          h("td", {}, chiffree ? nb("quantite") : null),
          h("td", {}, chiffree ? nb("prix_unitaire", 2) : null),
          h("td", {}, chiffree ? tva : null),
          totLigne,
          h(
            "td",
            { style: "white-space:nowrap" },
            h(
              "button",
              {
                class: "icone",
                type: "button",
                title: "Monter",
                disabled: k === 0,
                onclick: () => {
                  [lignes[k - 1], lignes[k]] = [lignes[k], lignes[k - 1]];
                  dessiner();
                },
              },
              "↑"
            ),
            h(
              "button",
              {
                class: "icone",
                type: "button",
                title: "Descendre",
                disabled: k === lignes.length - 1,
                onclick: () => {
                  [lignes[k + 1], lignes[k]] = [lignes[k], lignes[k + 1]];
                  dessiner();
                },
              },
              "↓"
            ),
            h(
              "button",
              {
                class: "icone danger",
                type: "button",
                title: "Retirer cette ligne",
                onclick: () => {
                  lignes.splice(k, 1);
                  dessiner();
                },
              },
              "✕"
            )
          )
        )
      );
    });
    if (!lignes.length)
      corps.append(
        h(
          "tr",
          {},
          h(
            "td",
            { colspan: 8, class: "sous", style: "padding:10px" },
            "Aucune ligne. Ajoutez un article ou un ouvrage du catalogue, ou une ligne libre (ex. « Main d'œuvre », en heures)."
          )
        )
      );
    majTotal();
  };
  dessiner();
  const tvaDef = () => (PARAMS.devis && PARAMS.devis.tva_defaut) ?? 20;
  const el = h(
    "div",
    {},
    h(
      "div",
      { class: "grille" },
      e("Titre du lot (tel qu'il apparaîtra dans le devis)", "designation", "double", "ex. Remplacement du tableau électrique"),
      e("Référence", "ref", "", "ex. L-TAB"),
      e("Famille", "famille", "", "pour retrouver le lot")
    ),
    h("h3", {}, "Lignes du lot"),
    h(
      "table",
      { class: "resultats lignes-lot" },
      h(
        "thead",
        {},
        h(
          "tr",
          {},
          h("th"),
          h("th", {}, "Désignation"),
          h("th", {}, "U"),
          h("th", { class: "d" }, "Qté"),
          h("th", { class: "d" }, "P.U. HT"),
          h("th", {}, "TVA"),
          h("th", { class: "prix" }, "Total HT"),
          h("th")
        )
      ),
      corps
    ),
    h(
      "div",
      { style: "display:flex;gap:8px;margin-top:8px;align-items:center;flex-wrap:wrap" },
      h(
        "button",
        {
          class: "btn principal",
          type: "button",
          onclick: () =>
            fenetreCatalogue(l => {
              l.niveau = 0;
              lignes.push(l);
              dessiner();
            }),
        },
        "+ Depuis le catalogue"
      ),
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: () => {
            lignes.push({
              type: "ligne",
              designation: "Main d'œuvre",
              unite: "h",
              quantite: 1,
              prix_unitaire: 0,
              tva: tvaDef(),
              niveau: 0,
            });
            dessiner();
          },
        },
        "+ Ligne libre"
      ),
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: () => {
            lignes.push({ type: "texte", designation: "", niveau: 0 });
            dessiner();
          },
        },
        "+ Texte"
      ),
      h("span", { class: "espace", style: "flex:1" }),
      h("span", {}, "Total HT du lot : "),
      total
    ),
    h(
      "p",
      { class: "aide" },
      "Inséré dans un devis, le lot reprend ces lignes ; les articles et les ouvrages du catalogue y prennent leur prix du jour (une ligne libre garde le sien)."
    )
  );
  if (!$("#unites"))
    document.body.append(
      h(
        "datalist",
        { id: "unites" },
        ["FF", "U", "ml", "m²", "h", "Ens", "Forfait"].map(u => h("option", { value: u }))
      )
    );
  return {
    el,
    lire: () => ({
      ref: ch.ref.value,
      designation: ch.designation.value,
      famille: ch.famille.value,
      quantite: lot.quantite || 1,
      notes: lot.notes || "",
      lignes,
    }),
  };
}

function formulaireArticle(a) {
  a = Object.assign(
    {
      ref: "",
      designation: "",
      unite: uniteFourniture(),
      fournisseur: "",
      ean: "",
      prix_tarif: 0,
      remise: 0,
      prix_achat: 0,
      frais_generaux: 1,
      coef_marge: (PARAMS.catalogue && PARAMS.catalogue.coef_marge_defaut) || 1.3,
      prix_vente: 0,
      tva: 20,
      actif: 1,
      notes: "",
      famille: "",
      mot_cle: "",
    },
    a || {}
  );
  const ch = {};
  const e = (libelle, cle, attrs, classe) => {
    const i =
      cle === "designation"
        ? champLigne()
        : cle === "notes"
          ? h("textarea", { rows: 2 })
          : h("input", Object.assign({ type: "text" }, attrs || {}));
    i.value = typeof a[cle] === "number" ? versChamp(a[cle]) : a[cle] || "";
    ch[cle] = i;
    if (i.basculerGras) return h("div", { class: "champ " + (classe || "") }, h("span", {}, libelle), i, outilsTexte(i));
    return h("label", { class: "champ " + (classe || "") }, h("span", {}, libelle), i);
  };
  const tva = h(
    "select",
    {},
    tauxAvec(a.tva).map(t => h("option", { value: t }, String(t).replace(".", ",") + " %"))
  );
  tva.value = a.tva;
  ch.tva = tva;
  const actif = h("input", { type: "checkbox", checked: !a.actif });
  const calc = h("div", { class: "calc large" });
  const el = h(
    "div",
    { class: "grille" },
    e("Référence", "ref"),
    e("Unité", "unite", { list: "unites" }),
    e("Fournisseur", "fournisseur"),
    e("EAN", "ean"),
    e("Désignation", "designation", {}, "large"),
    e("Famille", "famille", { list: "familles-article" }),
    e("Mot-clé", "mot_cle"),
    (() => {
      const sel = h(
        "select",
        {},
        Object.entries(CATEGORIES_ARTICLE).map(([k, v]) => h("option", { value: k }, v))
      );
      sel.value = a.categorie || "fourniture";
      ch.categorie = sel;
      return h("label", { class: "champ" }, h("span", {}, "Catégorie"), sel);
    })(),
    e("Prix d'achat HT", "prix_achat", { inputmode: "decimal" }),
    e("Marge fourniture", "coef_marge", { inputmode: "decimal" }),
    e("Prix de vente HT", "prix_vente", { inputmode: "decimal" }),
    h("label", { class: "champ" }, h("span", {}, "TVA"), tva),
    calc,
    a.id
      ? h(
          "p",
          { class: "sous large", style: "margin:0" },
          a.maj_le ? "Prix mis à jour le " + dateFr(a.maj_le) : "Date de mise à jour du prix inconnue"
        )
      : null,
    h("label", { class: "case large" }, actif, "Archivé (caché dans les recherches, mais pas effacé)"),
    e("Notes", "notes", {}, "large")
  );
  const n = k => nombre(ch[k].value);
  const majCalc = () => {
    calc.textContent = `Achat ${euros(n("prix_achat"))} × marge fourniture ${versChamp(n("coef_marge"))} = ${euros(arrondi(n("prix_achat") * n("coef_marge")))} HT conseillé`;
  };
  const depuisAchat = () => {
    ch.prix_vente.value = versChamp(arrondi(n("prix_achat") * n("coef_marge")), 2);
    majCalc();
  };
  ch.prix_achat.addEventListener("input", depuisAchat);
  ch.coef_marge.addEventListener("input", depuisAchat);
  ch.prix_vente.addEventListener("input", majCalc);
  majCalc();
  const lire = () => {
    const v = {};
    for (const [k, i] of Object.entries(ch)) v[k] = i.value;
    v.actif = actif.checked ? 0 : 1;
    return v;
  };
  return { el, lire };
}

/** fiche d'un article dans une fenêtre (depuis un ouvrage ou un devis), pour corriger une erreur */
async function fenetreArticle(id, apres) {
  let a;
  try {
    a = await api("GET", "/api/articles/" + id);
  } catch (er) {
    erreur(er);
    return;
  }
  const f = formulaireArticle(a);
  ouvrirModale(
    "Fiche de l'article " + a.ref,
    h("div", {}, f.el, historiqueArticle(a, true)),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const r = await api("PUT", "/api/articles/" + id, f.lire());
              if (DV.articles && DV.articles.has(r.id)) DV.articles.set(r.id, r);
              fermerModale();
              toast("Article enregistré");
              if (apres) apres(r);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Enregistrer"
      ),
    ],
    { largeur: "min(900px, 94vw)" }
  );
}

/** ligne de devis tirée d'un article du catalogue */
function ligneDepuisArticle(a) {
  return {
    type: "ligne",
    ref: a.ref,
    designation: a.designation,
    unite: a.unite,
    quantite: 1,
    prix_unitaire: a.prix_vente ?? a.prix,
    tva: a.tva,
    prix_achat: a.prix_achat,
    article_id: a.id,
    fournisseur: a.fournisseur,
  };
}

/** nouvel article du catalogue, pré-rempli avec ce qui est déjà saisi dans l'étude (ligne libre, fourniture d'une tâche) */
function fenetreVersArticle(v, apres) {
  v = v || {};
  const pa = nombre(v.prix_achat),
    pv = nombre(v.prix_vente);
  const coefDef = (PARAMS.catalogue && PARAMS.catalogue.coef_marge_defaut) || 1.3;
  const f = formulaireArticle({
    ref: (v.ref || "").trim(),
    designation: v.designation || "",
    unite: v.unite || "U",
    fournisseur: v.fournisseur || "",
    prix_achat: pa,
    prix_vente: pv || (pa ? arrondi(pa * coefDef) : 0),
    coef_marge: pa > 0 && pv > 0 ? Math.round((pv / pa) * 1000) / 1000 : coefDef,
    tva: v.tva ?? 20,
  });
  if (!$("#familles-article")) {
    api("GET", "/api/familles?genre=article")
      .then(x => remplirListeFamilles(x, "article"))
      .catch(() => {});
  }
  ouvrirModale(
    v.designation || v.ref ? "Créer l'article dans le catalogue" : "Nouvel article du catalogue",
    h(
      "div",
      {},
      f.el,
      h("p", { class: "aide" }, "La ligne du devis sera liée à cet article (fiche ✎, mise à jour des prix depuis l'onglet Achats).")
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const a = await api("POST", "/api/articles", f.lire());
              if (DV.articles) DV.articles.set(a.id, a);
              fermerModale();
              toast("Article ajouté au catalogue : " + a.ref);
              if (apres) apres(a);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Créer l'article"
      ),
    ],
    { largeur: "min(900px, 94vw)" }
  );
}

/** copier des lots, tâches ou lignes d'un autre devis dans celui-ci */
async function fenetreAutreDevis() {
  const d = DV.courant;
  if (!d) return;
  const zone = h("div");
  const recherche = h("input", { type: "search", placeholder: "Rechercher un devis (n°, client, objet, réf.)…", style: "width:100%" });
  const montrerListe = async () => {
    zone.innerHTML = "";
    const tb = h("tbody");
    zone.append(recherche, h("table", { class: "resultats", style: "margin-top:8px" }, tb));
    const charger = async () => {
      const liste = (await api("GET", "/api/documents?type=devis&q=" + encodeURIComponent(recherche.value.trim())))
        .filter(x => x.id !== d.id)
        .slice(0, 80);
      tb.innerHTML = "";
      ajouterA(
        tb,
        liste.map(x =>
          h(
            "tr",
            { class: "cliquable etat-" + x.statut, onclick: () => montrerDevis(x.id).catch(erreur) },
            h("td", { style: "font-weight:600;white-space:nowrap" }, x.numero),
            h("td", { class: "sous" }, dateFr(x.date_doc)),
            h("td", {}, x.client_nom || ""),
            h("td", {}, x.objet || ""),
            h("td", { class: "prix" }, euros(x.total_ht) + " HT")
          )
        )
      );
      if (!liste.length) tb.append(h("tr", {}, h("td", { class: "sous" }, "Aucun devis trouvé.")));
    };
    recherche.oninput = debounce(() => charger().catch(erreur), 200);
    await charger();
    setTimeout(() => recherche.focus(), 30);
  };
  const montrerDevis = async id => {
    const src = await api("GET", "/api/documents/" + id);
    const L = src.lignes;
    const coches = new Set();
    zone.innerHTML = "";
    const tb = h("tbody");
    const majCases = () =>
      tb.querySelectorAll("input[type=checkbox]").forEach(cb => {
        cb.checked = coches.has(Number(cb.dataset.i));
      });
    L.forEach((l, i) => {
      const cb = h("input", { type: "checkbox", "data-i": i });
      cb.addEventListener("change", () => {
        // un lot emmène tout son contenu
        for (let j = i; j < finBloc(L, i); j++) {
          if (cb.checked) coches.add(j);
          else coches.delete(j);
        }
        majCases();
        majBouton();
      });
      const titre = texteBrut(l.designation || "").split("\n")[0] || l.ref || "";
      const genre = { lot: "Lot", tache: "Ouvrage", ligne: l.article_id ? "Article" : "Ligne", texte: "Texte" }[l.type] || l.type;
      tb.append(
        h(
          "tr",
          { class: "ligne-autre " + l.type },
          h("td", { style: "width:28px" }, cb),
          h(
            "td",
            { style: "padding-left:" + (4 + (l.niveau || 0) * 20) + "px" },
            h(
              "label",
              {
                style: "display:flex;gap:8px;align-items:baseline;cursor:pointer",
                onclick: ev => {
                  if (ev.target !== cb) {
                    ev.preventDefault();
                    cb.click();
                  }
                },
              },
              h("span", { class: "genre-ligne" }, genre),
              h("span", { class: l.type === "lot" ? "titre-lot" : "" }, titre),
              l.ref && l.type !== "lot" ? h("small", { class: "sous" }, l.ref) : null
            )
          ),
          h("td", { class: "prix sous" }, CHIFFRES.includes(l.type) ? versChamp(l.quantite) + " " + (l.unite || "") : ""),
          h("td", { class: "prix" }, CHIFFRES.includes(l.type) ? euros(l.prix_unitaire) : "")
        )
      );
    });
    if (!L.length) tb.append(h("tr", {}, h("td", { class: "sous" }, "Ce devis n'a aucune ligne.")));
    ajouterA(
      zone,
      h(
        "div",
        { style: "display:flex;gap:10px;align-items:center;margin-bottom:8px" },
        h("button", { class: "btn petit", onclick: () => montrerListe().catch(erreur) }, "← Autres devis"),
        h("b", {}, "Devis " + src.numero),
        h("span", { class: "sous" }, [src.client_nom, src.objet].filter(Boolean).join(" · "))
      ),
      h(
        "p",
        { class: "aide", style: "margin-top:0" },
        "Cochez les lots, ouvrages ou lignes à copier (un lot emmène son contenu). Ils sont ajoutés sous la ligne sélectionnée, avec leur composition et leurs prix."
      ),
      h("div", { style: "max-height:56vh;overflow:auto" }, h("table", { class: "resultats lignes-autre" }, tb))
    );
    const majBouton = () => {
      boutonAjout.disabled = !coches.size;
      boutonAjout.textContent = coches.size ? `Ajouter ${coches.size} ligne(s)` : "Ajouter";
    };
    boutonAjout.onclick = () => {
      const choisies = copierLignes([...coches].sort((a, b) => a - b).map(j => L[j]));
      fermerModale();
      insererPlusieurs(choisies);
      toast(`${choisies.length} ligne(s) copiée(s) du devis ${src.numero}`);
    };
    majBouton();
  };
  const boutonAjout = h("button", { class: "btn principal", disabled: true }, "Ajouter");
  ouvrirModale("Ajouter depuis un autre devis", zone, [h("button", { class: "btn", onclick: fermerModale }, "Annuler"), boutonAjout], {
    largeur: "min(980px, 96vw)",
  });
  await montrerListe();
}

/** onglet Achats : les prix d'achat du devis reportés dans le catalogue */
async function fenetreAchatsVersCatalogue(d) {
  let liste;
  try {
    liste = await api("GET", `/api/documents/${d.id}/achats-catalogue`);
  } catch (e) {
    erreur(e);
    return;
  }
  const diff = liste.filter(m => m.article && Math.abs(nombre(m.article.prix_achat) - nombre(m.prix_devis)) > 0.0049);
  const absents = liste.filter(m => !m.article);
  const memes = liste.length - diff.length - absents.length;
  const recalcul = h("input", { type: "checkbox", checked: true });
  const lignesMaj = diff.map(m => ({ m, cb: h("input", { type: "checkbox", checked: true }) }));
  const lignesCreer = absents.map(m => ({ m, cb: h("input", { type: "checkbox", disabled: !(m.ref || "").trim() }) }));
  const corps = h("div");
  if (diff.length)
    corps.append(
      h("h3", { style: "margin-top:0" }, "Prix différents du catalogue"),
      h(
        "table",
        { class: "resultats" },
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            h("th"),
            h("th", {}, "Réf."),
            h("th", {}, "Désignation"),
            h("th", { class: "prix" }, "Achat catalogue"),
            h("th", { class: "prix" }, "Achat devis"),
            h("th", { class: "prix" }, "Vente catalogue"),
            h("th", { class: "prix" }, "Nouvelle vente")
          )
        ),
        h(
          "tbody",
          {},
          lignesMaj.map(({ m, cb }) =>
            h(
              "tr",
              {},
              h("td", {}, cb),
              h("td", {}, m.article.ref),
              h("td", {}, m.designation),
              h("td", { class: "prix sous" }, euros(m.article.prix_achat)),
              h("td", { class: "prix", style: "font-weight:600" }, euros(m.prix_devis)),
              h("td", { class: "prix sous" }, euros(m.article.prix_vente)),
              h("td", { class: "prix" }, euros(m.vente_calculee))
            )
          )
        )
      ),
      h(
        "label",
        { class: "case", style: "margin-top:6px" },
        recalcul,
        "Recalculer aussi le prix de vente des articles (achat × marge de leur fiche)"
      )
    );
  if (absents.length)
    corps.append(
      h("h3", {}, "Fournitures absentes du catalogue"),
      h(
        "table",
        { class: "resultats" },
        h(
          "thead",
          {},
          h(
            "tr",
            {},
            h("th"),
            h("th", {}, "Réf."),
            h("th", {}, "Désignation"),
            h("th", { class: "prix" }, "Achat devis"),
            h("th", {}, "Fournisseur")
          )
        ),
        h(
          "tbody",
          {},
          lignesCreer.map(({ m, cb }) =>
            h(
              "tr",
              {},
              h("td", {}, cb),
              h("td", {}, m.ref || h("i", { class: "sous" }, "sans réf.")),
              h("td", {}, m.designation),
              h("td", { class: "prix" }, euros(m.prix_devis)),
              h("td", {}, m.fournisseur)
            )
          )
        )
      ),
      h("p", { class: "aide" }, "Cochez celles à créer comme articles (marge fourniture par défaut des paramètres). Il faut une référence.")
    );
  if (!diff.length && !absents.length)
    corps.append(h("p", {}, `Les ${liste.length} fourniture(s) du devis ont déjà le même prix d'achat que le catalogue.`));
  else if (memes) corps.append(h("p", { class: "sous" }, `${memes} autre(s) fourniture(s) ont déjà le même prix que le catalogue.`));
  ouvrirModale(
    "Mettre à jour le catalogue depuis ce devis",
    corps,
    [
      h("button", { class: "btn", onclick: fermerModale }, diff.length || absents.length ? "Annuler" : "Fermer"),
      diff.length || absents.length
        ? h(
            "button",
            {
              class: "btn principal",
              onclick: async () => {
                const maj = lignesMaj
                  .filter(x => x.cb.checked)
                  .map(({ m }) => ({ id: m.article.id, prix_achat: m.prix_devis, recalculer: recalcul.checked }));
                const creer = lignesCreer
                  .filter(x => x.cb.checked)
                  .map(({ m }) => ({
                    ref: m.ref,
                    designation: m.designation,
                    unite: m.unite,
                    prix_achat: m.prix_devis,
                    fournisseur: m.fournisseur,
                    cle: (m.ref || "").trim() || (m.designation || "").trim(),
                  }));
                if (!maj.length && !creer.length) {
                  toast("Rien de coché", true);
                  return;
                }
                try {
                  const r = await api("POST", "/api/articles/maj-prix", { maj, creer });
                  // les fournitures créées sont liées à leur nouvel article dans le devis
                  if (r.crees.length) {
                    const cle = x => (x.ref || "").trim() || (x.designation || "").trim();
                    for (const a of r.crees)
                      for (const l of d.lignes) {
                        if (l.type === "tache")
                          (l.composition || []).forEach(e => {
                            if (e.type === "fourniture" && !e.article_id && cle(e) === a.cle) e.article_id = a.id;
                          });
                        else if (l.type === "ligne" && !l.article_id && cle(l) === a.cle) l.article_id = a.id;
                      }
                    modifie();
                    if (autoEnregistrement()) await enregistrerDevis();
                  }
                  fermerModale();
                  await chargerArticlesDevis(d);
                  toast(`Catalogue : ${r.maj} article(s) mis à jour` + (r.crees.length ? `, ${r.crees.length} créé(s)` : ""));
                } catch (e) {
                  erreur(e);
                }
              },
            },
            "Mettre à jour le catalogue"
          )
        : null,
    ].filter(Boolean),
    { largeur: "min(1000px, 96vw)" }
  );
}

/** fiche complète d'un ouvrage dans une fenêtre (sous-ouvrage ouvert depuis un autre ouvrage) */
async function fenetreOuvrage(id, apres, opts) {
  opts = opts || {};
  let o;
  try {
    o = await api("GET", "/api/ouvrages/" + id);
  } catch (er) {
    erreur(er);
    return;
  }
  const f = formulaireOuvrage(o);
  ouvrirModale(
    opts.titre ? opts.titre(o) : `Ouvrage ${o.ref} — modifie aussi les autres ouvrages qui l'utilisent`,
    f.el,
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              await f.enregistrerSous();
              const v = f.lire();
              delete v.sous_modifies;
              const r = await api("PUT", "/api/ouvrages/" + id, v);
              fermerModale();
              toast(opts.message || "Sous-ouvrage enregistré");
              if (apres) apres(r);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Enregistrer"
      ),
    ],
    { largeur: "min(1200px, 96vw)" }
  );
}

const CATEGORIES_COEF = [
  ["fourniture", "Fournitures"],
  ["main_oeuvre", "Main d'œuvre"],
  ["sous_traitance", "Sous-traitance"],
  ["materiel", "Matériel / engins"],
];
/** prix de vente d'un élément de tâche Batifree : (achat x FG) x bénéfice, arrondi à chaque étape */
function venteCoefs(pa, fg, bn) {
  return arrondi(arrondi(nombre(pa) * nombre(fg || 1)) * nombre(bn || 1));
}

function formulaireOuvrage(o, opts) {
  opts = opts || {};
  o = Object.assign(
    {
      ref: "",
      designation: "",
      description: "",
      unite: (PARAMS.devis && PARAMS.devis.unite_defaut) || "FF",
      tva: 20,
      prix_force: null,
      elements: [],
      famille: "",
      mot_cle: "",
      coefs: null,
      date_tarif: "",
    },
    o || {}
  );
  const codeDef = (PARAMS.catalogue && PARAMS.catalogue.code_mo_defaut) || (tauxMO()[0] && tauxMO()[0].code) || "";
  const elements = o.elements.map(e => ({
    type: e.type,
    article_id: e.article_id,
    code_mo: e.code_mo || (e.type === "main_oeuvre" ? codeDef : ""),
    sous_ouvrage_id: e.sous_ouvrage_id || null,
    designation:
      e.type === "article" ? e.article_designation || e.designation : e.type === "ouvrage" ? e.sous_designation || "" : e.designation,
    quantite: e.quantite,
    prix_unitaire: e.prix_unitaire,
    prix_achat: e.type === "article" ? e.prix_achat_article : e.prix_unitaire,
    ref: e.type === "ouvrage" ? e.sous_ref : e.article_ref,
    unite: e.type === "article" ? e.article_unite : e.type === "ouvrage" ? e.sous_unite : e.type === "main_oeuvre" ? "h" : "",
  }));
  const coefs = o.coefs ? JSON.parse(JSON.stringify(o.coefs)) : null;
  let avecCoefs = !!coefs;
  // par défaut : tout à 1, sauf le bénéfice sur les fournitures (coef. de marge des Paramètres, 1,3)
  const margeDef = nombre((PARAMS.catalogue && PARAMS.catalogue.coef_marge_defaut) || 1.3) || 1;
  const k = coefs || Object.fromEntries(CATEGORIES_COEF.map(([c]) => [c, { fg: 1, bn: c === "fourniture" ? margeDef : 1 }]));
  const ch = {};
  const e = (libelle, cle, attrs, classe) => {
    const i = cle === "description" ? champLigne() : h("input", Object.assign({ type: "text" }, attrs || {}));
    i.value =
      cle === "prix_force" ? (o.prix_force === null || o.prix_force === undefined ? "" : versChamp(o.prix_force, 2)) : (o[cle] ?? "");
    ch[cle] = i;
    if (i.basculerGras) return h("div", { class: "champ " + (classe || "") }, h("span", {}, libelle), i, outilsTexte(i));
    return h("label", { class: "champ " + (classe || "") }, h("span", {}, libelle), i);
  };
  const tva = h(
    "select",
    {},
    tauxAvec(o.tva).map(t => h("option", { value: t }, String(t).replace(".", ",") + " %"))
  );
  tva.value = o.tva;
  ch.tva = tva;
  const corps = h("tbody");
  const prixCalc = h("div", { class: "calc" });
  let calcul = null; // réponse du serveur : prix par élément et totaux

  const lireElements = () =>
    elements.map(x => ({
      type: x.type,
      article_id: x.type === "article" ? x.article_id || null : null,
      sous_ouvrage_id: x.type === "ouvrage" ? x.sous_ouvrage_id || null : null,
      designation: x.designation || "",
      quantite: x.quantite,
      code_mo: x.type === "main_oeuvre" ? x.code_mo || codeDef : "",
      prix_unitaire: x.type === "libre" ? x.prix_unitaire : 0,
    }));
  const afficherCalcul = () => {
    prixCalc.innerHTML = "";
    if (!calcul) return;
    const impose = ch.prix_force.value.trim();
    const valeur = (lib, v, titre, fort) =>
      h("span", { class: "valeur-calc" + (fort ? " fort" : ""), title: titre || "" }, h("span", {}, lib), h("b", {}, v));
    ajouterA(
      prixCalc,
      valeur(
        "Prix de vente",
        euros(calcul.prix_calcule) + " HT",
        impose ? "Prix calculé ; c'est le prix imposé qui est utilisé dans les devis" : "Calculé depuis la composition",
        !impose
      ),
      valeur("Matériel", euros(calcul.materiel || 0), "Fournitures au prix d'achat, sans la main d'œuvre"),
      valeur("Déboursé", euros(calcul.debourse), "Prix de revient : matériel + main d'œuvre (sans marge)"),
      valeur("Temps", formatHeures(calcul.heures))
    );
    [...corps.querySelectorAll(":scope > tr[data-i]")].forEach(tr => {
      const r = calcul.elements[Number(tr.dataset.i)],
        el = elements[Number(tr.dataset.i)];
      if (!r || !el) return;
      const achat = tr.querySelector(".achat");
      if (achat) achat.textContent = el.type === "libre" ? "" : "achat " + euros(r.achat);
      const pu = tr.querySelector("td.pu input");
      if (el.type !== "libre" && document.activeElement !== pu) pu.value = versChamp(r.vente, 2);
      tr.querySelector("td.tot").textContent = euros(centimes(nombre(el.quantite) * r.vente) / 100);
    });
  };
  const majPrix = debounce(async () => {
    try {
      calcul = await api("POST", "/api/ouvrages/calcul", { elements: lireElements(), coefs: avecCoefs ? k : null });
      afficherCalcul();
    } catch (er) {
      erreur(er);
    }
  }, 200);

  const deplacer = (i, sens) => {
    const j = i + sens;
    if (j < 0 || j >= elements.length) return;
    [elements[i], elements[j]] = [elements[j], elements[i]];
    dessiner();
    majPrix();
  };
  const dessiner = () => {
    corps.innerHTML = "";
    elements.forEach((el, i) => {
      const type = h(
        "select",
        {},
        h("option", { value: "article" }, "Fourniture"),
        h("option", { value: "main_oeuvre" }, "Main d'œuvre (h)"),
        h("option", { value: "ouvrage" }, "Sous-ouvrage"),
        h("option", { value: "libre" }, "Autre")
      );
      type.value = el.type;
      type.addEventListener("change", () => {
        el.type = type.value;
        if (el.type !== "article") el.article_id = null;
        if (el.type !== "ouvrage") el.sous_ouvrage_id = null;
        if (el.type === "main_oeuvre") {
          el.code_mo = el.code_mo || codeDef;
          if (!el.designation) el.designation = "Main d'œuvre";
        }
        dessiner();
        majPrix();
      });
      const desig = h("input", {
        type: "text",
        value: el.designation || "",
        placeholder: el.type === "article" ? "Chercher un article…" : el.type === "ouvrage" ? "Chercher un ouvrage…" : "Désignation",
      });
      const tdDesig = h("td", {}, desig);
      // référence à gauche de la désignation : on peut chercher par l'une ou l'autre
      const champRef = h("input", {
        type: "text",
        value: el.type === "main_oeuvre" ? el.code_mo || "" : el.ref || "",
        disabled: el.type === "main_oeuvre" || el.type === "libre",
        placeholder: el.type === "article" || el.type === "ouvrage" ? "Réf." : "",
      });
      const tdRef = h("td", { class: "ref" }, champRef);
      const choisirArticle = a => {
        el.article_id = a.id;
        el.designation = a.designation;
        el.prix_unitaire = a.prix_vente;
        el.prix_achat = a.prix_achat;
        el.ref = a.ref;
        el.unite = a.unite;
        dessiner();
        majPrix();
      };
      const choisirOuvrage = x => {
        el.sous_ouvrage_id = x.id;
        el.designation = x.designation;
        el.ref = x.ref;
        el.unite = x.unite;
        dessiner();
        majPrix();
      };
      const chercherArticles = async q =>
        (await api("GET", "/api/articles?limite=20&q=" + encodeURIComponent(q))).articles.map(a => ({
          libelle: a.ref + " — " + a.designation,
          detail: "achat " + euros(a.prix_achat) + " / vente " + euros(a.prix_vente) + (a.fournisseur ? " — " + a.fournisseur : ""),
          valeur: a,
        }));
      const chercherOuvrages = async q =>
        (await api("GET", "/api/ouvrages?q=" + encodeURIComponent(q)))
          .filter(x => x.id !== o.id)
          .slice(0, 20)
          .map(x => ({ libelle: x.ref + " — " + x.designation, detail: euros(x.prix) + " / " + (x.unite || ""), valeur: x }));
      if (el.type === "article") {
        autoComplete(desig, chercherArticles, choisirArticle);
        autoComplete(champRef, chercherArticles, choisirArticle);
      }
      if (el.type === "ouvrage") {
        autoComplete(desig, chercherOuvrages, choisirOuvrage);
        autoComplete(champRef, chercherOuvrages, choisirOuvrage);
      }
      desig.addEventListener("input", () => {
        el.designation = desig.value;
      });
      let tdTaux = h("td", { class: "sous achat" });
      if (el.type === "main_oeuvre") {
        const sel = h(
          "select",
          {},
          tauxMO()
            .filter(t => !t.archive || t.code === (el.code_mo || codeDef))
            .map(t => h("option", { value: t.code }, `${t.code} (${versChamp(t.taux, 2)} €/h)`))
        );
        sel.value = el.code_mo || codeDef;
        sel.addEventListener("change", () => {
          el.code_mo = sel.value;
          majPrix();
        });
        tdTaux = h("td", {}, sel);
      }
      let q;
      if (el.type === "main_oeuvre")
        q = champHeures(el.quantite, v => {
          el.quantite = v;
          majPrix();
        });
      else {
        q = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(el.quantite) });
        q.addEventListener("input", () => {
          el.quantite = nombre(q.value);
          majPrix();
        });
      }
      const pu = h("input", {
        type: "text",
        class: "nombre",
        inputmode: "decimal",
        value: el.type === "libre" ? versChamp(el.prix_unitaire, 2) : "",
        disabled: el.type !== "libre",
        title: el.type === "libre" ? "" : "Calculé (prix d'achat, taux horaire, coefficients)",
      });
      pu.addEventListener("input", () => {
        el.prix_unitaire = nombre(pu.value);
        majPrix();
      });
      const unite = h("span", { class: "sous" }, el.type === "main_oeuvre" ? "h" : el.type === "libre" ? "" : el.unite || "");
      // sous-ouvrage : flèche à gauche pour déplier son contenu (modifiable)
      const deplier =
        el.type === "ouvrage" && el.sous_ouvrage_id
          ? h(
              "button",
              {
                class: "icone deplie",
                title: el.ouvert ? "Replier" : "Voir et modifier le contenu du sous-ouvrage",
                onclick: () => {
                  el.ouvert = !el.ouvert;
                  dessiner();
                },
              },
              el.ouvert ? "▾" : "▸"
            )
          : null;
      const modifierArticle =
        el.type === "article" && el.article_id
          ? h(
              "button",
              {
                class: "icone",
                title: "Ouvrir la fiche de l'article (pour la corriger)",
                onclick: () =>
                  fenetreArticle(el.article_id, a => {
                    el.designation = a.designation;
                    el.unite = a.unite;
                    el.ref = a.ref;
                    dessiner();
                    majPrix();
                  }),
              },
              "✎"
            )
          : el.type === "ouvrage" && el.sous_ouvrage_id
            ? h(
                "button",
                {
                  class: "icone",
                  title: "Ouvrir la fiche complète du sous-ouvrage",
                  onclick: () =>
                    fenetreOuvrage(el.sous_ouvrage_id, x => {
                      el.designation = x.designation;
                      el.unite = x.unite;
                      el.ref = x.ref;
                      el.sousForm = null;
                      dessiner();
                      majPrix();
                    }),
                },
                "✎"
              )
            : null;
      corps.append(
        h(
          "tr",
          { "data-i": i, class: "el-" + el.type },
          ajouterA(h("td", { style: "width:150px;white-space:nowrap" }), deplier || h("span", { class: "place-fleche" }), type),
          tdRef,
          tdDesig,
          h("td", { class: "u" }, unite),
          tdTaux,
          h("td", { class: "q" }, q),
          h("td", { class: "pu" }, pu),
          h("td", { class: "tot" }),
          ajouterA(
            h("td", { class: "act", style: "white-space:nowrap" }),
            h("button", { class: "icone", title: "Monter", disabled: i === 0, onclick: () => deplacer(i, -1) }, "↑"),
            h("button", { class: "icone", title: "Descendre", disabled: i === elements.length - 1, onclick: () => deplacer(i, 1) }, "↓"),
            modifierArticle,
            h(
              "button",
              {
                class: "icone danger",
                onclick: () => {
                  elements.splice(i, 1);
                  dessiner();
                  majPrix();
                },
              },
              "✕"
            )
          )
        )
      );
      if (el.type === "ouvrage" && el.ouvert && el.sous_ouvrage_id) {
        const cellule = h("td", { colspan: 9, class: "sous-edit" });
        corps.append(h("tr", { class: "sous-edit" }, cellule));
        if (el.sousForm && el.sousForm.id === el.sous_ouvrage_id) cellule.append(el.sousForm.el);
        else {
          cellule.append(h("p", { class: "sous" }, "Chargement…"));
          api("GET", "/api/ouvrages/" + el.sous_ouvrage_id)
            .then(so => {
              el.sousForm = formulaireOuvrage(so, { imbrique: true, onSaved: () => majPrix() });
              el.sousForm.id = so.id;
              cellule.innerHTML = "";
              cellule.append(el.sousForm.el);
            })
            .catch(erreur);
        }
      }
    });
    afficherCalcul();
  };

  // date du tarif validé (ex. utilisé sur un devis accepté)
  const champDate = h("input", { type: "date", value: o.date_tarif || "" });
  const dateTarif = h(
    "label",
    { class: "champ" },
    h("span", {}, "Tarif validé le"),
    h(
      "div",
      { style: "display:flex;gap:6px" },
      champDate,
      h(
        "button",
        {
          class: "btn petit",
          type: "button",
          title: "Mettre la date du jour",
          onclick: e => {
            e.preventDefault();
            champDate.value = new Date().toISOString().slice(0, 10);
          },
        },
        "Aujourd'hui"
      )
    )
  );

  // coefficients par catégorie (tâches Batifree)
  const zoneCoefs = h("div", { class: "coefs" });
  const caseCoefs = h("input", { type: "checkbox", checked: avecCoefs });
  // seule la marge sur les fournitures est réglable ; les autres coefficients (main d'œuvre,
  // sous-traitance, engins) restent ceux importés de Batifree, 1 par défaut
  const dessinerCoefs = () => {
    zoneCoefs.innerHTML = "";
    if (!avecCoefs) {
      zoneCoefs.append(
        h(
          "p",
          { class: "aide", style: "margin:4px 0" },
          "Prix de vente de chaque article (sa propre marge) et taux horaire de la main d'œuvre."
        )
      );
      return;
    }
    const f = (k.fourniture = k.fourniture || { fg: 1, bn: margeDef });
    const i = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(f.bn, 3), style: "width:90px" });
    i.addEventListener("input", () => {
      f.bn = nombre(i.value) || 1;
      majPrix();
    });
    const autres = CATEGORIES_COEF.filter(([c]) => c !== "fourniture" && nombre(k[c] && k[c].fg) * nombre(k[c] && k[c].bn) !== 1 && k[c]);
    ajouterA(
      zoneCoefs,
      h(
        "div",
        { style: "display:flex;gap:10px;align-items:center;margin-top:6px" },
        h("span", {}, "Marge fourniture"),
        i,
        nombre(f.fg) !== 1 ? h("span", { class: "sous" }, `(× frais généraux ${versChamp(f.fg, 3)} repris de Batifree)`) : null
      ),
      h(
        "p",
        { class: "aide", style: "margin:4px 0" },
        "Prix de vente d'une fourniture = prix d'achat × marge fourniture. La main d'œuvre est au taux horaire."
      ),
      autres.length
        ? h(
            "p",
            { class: "aide", style: "margin:4px 0" },
            "Repris de Batifree : " + autres.map(([c, lib]) => `${lib} × ${versChamp(nombre(k[c].fg) * nombre(k[c].bn), 3)}`).join(", ")
          )
        : null
    );
  };
  caseCoefs.addEventListener("change", () => {
    avecCoefs = caseCoefs.checked;
    dessinerCoefs();
    majPrix();
  });
  dessinerCoefs();

  const tableComposition = () =>
    h(
      "table",
      { class: "lignes" },
      h(
        "thead",
        {},
        h(
          "tr",
          {},
          h("th", {}, "Type"),
          h("th", { class: "ref" }, "Réf."),
          h("th", {}, "Désignation"),
          h("th", { class: "u" }, "U"),
          h("th", {}, "Taux / achat"),
          h("th", { class: "q" }, "Qté / h"),
          h("th", { class: "pu" }, "P.U. vente"),
          h("th", { class: "tot" }, "Total"),
          h("th", { class: "act" }, "")
        )
      ),
      corps
    );
  const boutonsAjout = () =>
    h(
      "div",
      { class: "ajouts" },
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            elements.push({ type: "main_oeuvre", code_mo: codeDef, quantite: 1, designation: "Main d'œuvre" });
            dessiner();
            majPrix();
          },
        },
        "+ Main d'œuvre"
      ),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            elements.push({ type: "article", quantite: 1, prix_unitaire: 0, designation: "" });
            dessiner();
          },
        },
        "+ Fourniture"
      ),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            elements.push({ type: "ouvrage", quantite: 1, designation: "" });
            dessiner();
          },
        },
        "+ Sous-ouvrage"
      ),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            elements.push({ type: "libre", quantite: 1, prix_unitaire: 0, designation: "" });
            dessiner();
          },
        },
        "+ Autre"
      )
    );
  // sous-ouvrage déplié dans un autre ouvrage : seulement sa composition, enregistrée à part
  let initialImbrique = "";
  const enregistrerImbrique = async () => {
    const r = await api("PUT", "/api/ouvrages/" + o.id, lire());
    initialImbrique = JSON.stringify(lire());
    etatImbrique.textContent = "";
    if (opts.onSaved) opts.onSaved(r);
    return r;
  };
  const etatImbrique = h("span", { class: "sous" });
  if (opts.imbrique) {
    e("Référence", "ref");
    e("Unité", "unite");
    e("Famille", "famille");
    e("Mot-clé", "mot_cle");
    e("Titre", "designation");
    e("Détail", "description");
    e("Prix imposé", "prix_force");
    const boite = h(
      "div",
      { class: "boite-sous-ouvrage" },
      h(
        "div",
        { class: "titre-sous" },
        h("b", {}, `Contenu de « ${o.designation} » (${o.ref})`),
        h(
          "span",
          { class: "sous" },
          ` — pour 1 ${o.unite || "unité"} ; modifie ce sous-ouvrage dans le catalogue, donc aussi dans les autres ouvrages qui l'utilisent`
        )
      ),
      tableComposition(),
      boutonsAjout(),
      h(
        "div",
        { style: "display:flex;gap:12px;align-items:center;margin-top:8px" },
        prixCalc,
        h("span", { class: "espace" }),
        etatImbrique,
        h(
          "button",
          {
            class: "btn principal petit",
            onclick: () =>
              enregistrerImbrique()
                .then(() => toast("Sous-ouvrage enregistré"))
                .catch(erreur),
          },
          "Enregistrer le sous-ouvrage"
        )
      )
    );
    ch.prix_force.addEventListener("input", afficherCalcul);
    dessiner();
    majPrix();
    const sale = () => JSON.stringify(lire()) !== initialImbrique;
    corps.addEventListener("input", () =>
      setTimeout(() => {
        etatImbrique.textContent = sale() ? "modifié, pas encore enregistré" : "";
      })
    );
    setTimeout(() => {
      initialImbrique = JSON.stringify(lire());
    });
    return { el: boite, lire, sale, enregistrer: enregistrerImbrique };
  }

  const el = h(
    "div",
    {},
    h(
      "div",
      { class: "grille" },
      e("Référence", "ref"),
      e("Unité", "unite", { list: "unites" }),
      h("label", { class: "champ" }, h("span", {}, "TVA"), tva),
      e("Famille", "famille", { list: "familles-ouvrage" }),
      e("Mot-clé", "mot_cle"),
      dateTarif,
      e("Titre (en gras sur le devis)", "designation", {}, "large"),
      e("Détail", "description", {}, "large")
    ),
    // prix au-dessus de la composition, à droite de son titre
    h(
      "div",
      { class: "titre-composition" },
      h("h3", {}, "Composition"),
      prixCalc,
      (() => {
        const lab = e("Prix imposé HT", "prix_force", { inputmode: "decimal", placeholder: "vide = calculé" });
        lab.classList.add("prix-impose");
        lab.title = "Facultatif : remplace le prix calculé dans les devis";
        return lab;
      })()
    ),
    tableComposition(),
    boutonsAjout(),
    h(
      "div",
      { style: "margin-top:12px" },
      h("label", { class: "case" }, caseCoefs, "Marge propre à cet ouvrage sur les fournitures (au lieu de celle de chaque article)"),
      zoneCoefs
    )
  );
  ch.prix_force.addEventListener("input", afficherCalcul);
  dessiner();
  majPrix();
  function lire() {
    return {
      ref: ch.ref.value,
      unite: ch.unite.value,
      tva: tva.value,
      designation: ch.designation.value,
      description: ch.description.value,
      famille: ch.famille.value,
      mot_cle: ch.mot_cle.value,
      date_tarif: champDate.value || "",
      prix_force: ch.prix_force.value.trim() === "" ? null : ch.prix_force.value,
      coefs: avecCoefs ? k : null,
      elements: lireElements(),
      // sous-ouvrages dépliés et modifiés (pour « modifications non enregistrées ») ; ignoré par le serveur
      sous_modifies: elements.filter(x => x.sousForm && x.sousForm.sale && x.sousForm.sale()).map(x => x.sousForm.lire()),
    };
  }
  // enregistre d'abord les sous-ouvrages modifiés, puis l'ouvrage
  const enregistrerSous = async () => {
    for (const x of elements) if (x.sousForm && x.sousForm.sale()) await x.sousForm.enregistrer();
  };
  return { el, lire, enregistrerSous };
}

/** prix appliqués à un ouvrage dans les devis (acceptés, ou tous) */
let HISTO_TOUS = false; // « Inclure les devis non acceptés » : retenu en revenant sur la fiche
/** historique des prix d'un article : catalogue (dernière mise à jour) et prix pris dans tous les devis et factures,
 *  y compris les anciens (lignes de l'article et fournitures des ouvrages : même article ou même référence) */
function historiqueArticle(a, replie) {
  const zone = h("div");
  const charger = async () => {
    zone.replaceChildren(h("p", { class: "sous" }, "Recherche dans les devis et factures…"));
    try {
      const r = await api("GET", `/api/articles/${a.id}/historique`);
      const corps = h(
        "tbody",
        {},
        r.map(x =>
          h(
            "tr",
            {
              class: "cliquable",
              title: "Ouvrir ce document",
              onclick: () => {
                fermerModale();
                ouvrirDevisAvecRetour(x.id, "Article " + a.ref, () => {
                  CAT.onglet = "articles";
                  aller("catalogue", a.id);
                });
              },
            },
            h("td", { style: "white-space:nowrap" }, dateFr(x.date_doc)),
            h("td", {}, x.numero || "brouillon", h("span", { class: "sous" }, " · " + x.sorte)),
            h("td", {}, x.client_nom || ""),
            h("td", { class: "sous" }, x.dans ? "dans « " + x.dans + " »" : "ligne de l'article"),
            h("td", { style: "text-align:right" }, versChamp(x.quantite) + " " + (x.unite || "")),
            h("td", { style: "text-align:right" }, x.prix_achat === null || x.prix_achat === undefined ? "—" : euros(x.prix_achat)),
            h("td", { style: "text-align:right" }, x.prix_vente === null || x.prix_vente === undefined ? "—" : euros(x.prix_vente))
          )
        )
      );
      const table = r.length
        ? triableParTitres(
            h(
              "table",
              { class: "resultats" },
              h(
                "thead",
                {},
                h(
                  "tr",
                  {},
                  h("th", {}, "Date"),
                  h("th", {}, "Document"),
                  h("th", {}, "Client"),
                  h("th", {}, "Où"),
                  h("th", { style: "text-align:right" }, "Qté"),
                  h("th", { style: "text-align:right" }, "Achat U"),
                  h("th", { style: "text-align:right" }, "Vente U HT")
                )
              ),
              corps
            ),
            { i: 0, sens: -1 }
          )
        : null;
      const boite = h("div", { class: "cache" }, table);
      const bouton = r.length
        ? h(
            "button",
            {
              class: "btn petit",
              type: "button",
              onclick: () => {
                const c = boite.classList.toggle("cache");
                bouton.textContent = c ? `Voir les ${r.length} ligne(s) de devis et factures` : "Masquer la liste";
              },
            },
            `Voir les ${r.length} ligne(s) de devis et factures`
          )
        : null;
      zone.replaceChildren(
        h(
          "p",
          { class: "sous", style: "margin:0 0 6px" },
          `Catalogue : achat ${euros(a.prix_achat)}, vente ${euros(a.prix_vente)}` +
            (a.maj_le ? ` (prix mis à jour le ${dateFr(a.maj_le)})` : "")
        ),
        r.length ? courbePrixArticle(r, a) : h("p", { class: "aide" }, "Cet article n'apparaît dans aucun devis ni aucune facture."),
        bouton,
        boite
      );
    } catch (er) {
      zone.replaceChildren(h("p", { class: "aide" }, er.message));
    }
  };
  if (!replie) {
    charger();
    return h("div", { style: "margin-top:22px" }, h("h3", { style: "margin:0 0 6px" }, "Historique des prix"), zone);
  }
  const det = h(
    "details",
    { style: "margin-top:14px" },
    h("summary", { style: "cursor:pointer;font-weight:600" }, "Historique des prix (devis et factures)"),
    zone
  );
  det.addEventListener("toggle", () => {
    if (det.open && !zone.childNodes.length) charger();
  });
  return det;
}

/** courbe de l'évolution du prix d'achat d'un article (moyenne par jour), avec le prix actuel du catalogue */
function courbePrixArticle(lignes, a) {
  const parJour = {};
  for (const x of lignes) {
    const j = String(x.date_doc || "").slice(0, 10);
    if (!j) continue;
    const p = parJour[j] || (parJour[j] = { achat: [], vente: [] });
    if (x.prix_achat !== null && x.prix_achat !== undefined && x.prix_achat !== "") p.achat.push(Number(x.prix_achat));
    if (x.prix_vente !== null && x.prix_vente !== undefined && x.prix_vente !== "") p.vente.push(Number(x.prix_vente));
  }
  const moy = l => (l.length ? l.reduce((s, v) => s + v, 0) / l.length : null);
  const pts = Object.keys(parJour)
    .sort()
    .map(j => ({ j, achat: moy(parJour[j].achat), vente: moy(parJour[j].vente) }));
  const auj = (a.maj_le || "").slice(0, 10) || new Date().toISOString().slice(0, 10);
  pts.push({
    j: auj > (pts.length ? pts[pts.length - 1].j : "") ? auj : pts[pts.length - 1].j,
    achat: nombre(a.prix_achat),
    vente: nombre(a.prix_vente),
    catalogue: true,
  });
  const ns = "http://www.w3.org/2000/svg",
    L = 640,
    H = 220,
    g = 46,
    d = 14,
    hb = 26,
    hh = 12;
  const el = (t, at, txt) => {
    const e = document.createElementNS(ns, t);
    for (const [k, v] of Object.entries(at)) e.setAttribute(k, v);
    if (txt !== undefined) e.textContent = txt;
    return e;
  };
  const t = j => new Date(j + "T12:00:00").getTime();
  const t0 = t(pts[0].j),
    t1 = Math.max(t(pts[pts.length - 1].j), t0 + 86400000);
  const vals = pts.map(p => p.achat).filter(v => v !== null && isFinite(v));
  if (!vals.length) return h("p", { class: "aide" }, "Pas de prix d'achat dans les devis et factures de cet article.");
  let vmin = Math.min(...vals),
    vmax = Math.max(...vals);
  if (vmax - vmin < 0.01) {
    vmin = Math.max(0, vmin - 1);
    vmax = vmax + 1;
  }
  const marge = (vmax - vmin) * 0.1;
  vmin = Math.max(0, vmin - marge);
  vmax += marge;
  const fin_ = 16; // place à droite pour le bâton du prix actuel du catalogue
  const X = j => g + ((t(j) - t0) / (t1 - t0)) * (L - g - d - fin_),
    Y = v => hh + (1 - (v - vmin) / (vmax - vmin)) * (H - hh - hb);
  const svg = el("svg", {
    viewBox: `0 0 ${L} ${H}`,
    width: "100%",
    style: "max-width:720px;display:block;background:#fff;border:1px solid var(--bord);border-radius:6px",
  });
  for (let k = 0; k <= 4; k++) {
    const v = vmin + ((vmax - vmin) * k) / 4,
      y = Y(v);
    svg.append(
      el("line", { x1: g, x2: L - d, y1: y, y2: y, stroke: "#e5e7eb" }),
      el("text", { x: g - 5, y: y + 4, "text-anchor": "end", "font-size": 10, fill: "#6b7280" }, versChamp(v, 2))
    );
  }
  [pts[0].j, pts[pts.length - 1].j].forEach((j, k) =>
    svg.append(
      el("text", { x: k ? L - d : X(j), y: H - 8, "text-anchor": k ? "end" : "start", "font-size": 10, fill: "#6b7280" }, dateFr(j))
    )
  );
  // seulement les changements de prix (en escalier : le prix reste le même jusqu'au changement suivant)
  const resume = [];
  const serie = (cle, couleur, nom) => {
    const tous = pts.filter(x => x[cle] !== null && isFinite(x[cle]));
    if (!tous.length) return;
    const p = tous.filter((x, i) => i === 0 || Math.abs(x[cle] - tous[i - 1][cle]) > 0.004 || x.catalogue);
    const fin = tous[tous.length - 1];
    // histogramme : un bâton par prix, de son changement au suivant (bâtons jointifs), le dernier jusqu'au prix actuel
    const fond = Y(vmin),
      largMin = 8,
      batons = [];
    p.forEach((x, i) => {
      const x0 = X(x.j),
        x1 = i < p.length - 1 ? X(p[i + 1].j) : x.catalogue ? x0 + fin_ : Math.max(X(fin.j), x0 + largMin);
      const deb = x0;
      const r = el("rect", {
        x: deb,
        y: Y(x[cle]),
        width: Math.max(x1 - deb, largMin),
        height: Math.max(fond - Y(x[cle]), 1),
        fill: x.catalogue ? "#93b4f5" : couleur,
        "fill-opacity": x.catalogue ? 0.9 : 0.75,
        stroke: "#fff",
        "stroke-width": 1,
      });
      const jusqua = i < p.length - 1 ? " au " + dateFr(p[i + 1].j) : x.catalogue ? "" : " à aujourd'hui";
      r.append(el("title", {}, `${nom} ${euros(x[cle])} · ${x.catalogue ? "prix actuel du catalogue" : "du " + dateFr(x.j) + jusqua}`));
      svg.append(r);
      batons.push({ j: x.j, centre: deb + Math.max(x1 - deb, largMin) / 2 });
    });
    const vMin = tous.reduce((m, x) => (x[cle] < m[cle] ? x : m)),
      vMax = tous.reduce((m, x) => (x[cle] > m[cle] ? x : m));
    if (vMax[cle] - vMin[cle] <= 0.004)
      resume.push(h("span", { style: "color:" + couleur + ";font-weight:600" }, `${nom} : ${euros(vMax[cle])}, sans changement`));
    else
      resume.push(
        h(
          "span",
          { style: "color:" + couleur + ";font-weight:600" },
          `${nom} : mini ${euros(vMin[cle])} (${vMin.catalogue ? "catalogue" : dateFr(vMin.j)}) · maxi ${euros(vMax[cle])} (${vMax.catalogue ? "catalogue" : dateFr(vMax.j)})`
        )
      );
    if (vMax[cle] - vMin[cle] > 0.004)
      for (const [x, haut] of [
        [vMax, true],
        [vMin, false],
      ]) {
        const bt = batons.filter(z => z.j <= x.j).pop() || batons[0];
        svg.append(
          el(
            "text",
            {
              x: Math.min(Math.max(bt.centre, g + 22), L - d - 22),
              y: Y(x[cle]) - 5,
              "text-anchor": "middle",
              "font-size": 10,
              "font-weight": 700,
              fill: couleur,
            },
            (haut ? "maxi " : "mini ") + versChamp(x[cle], 2)
          )
        );
      }
  };
  serie("achat", "#1d4ed8", "Prix d'achat"); // (le prix de vente n'est pas tracé : seule l'évolution du prix d'achat compte ici)
  return h(
    "div",
    { style: "margin:4px 0 8px" },
    svg,
    h("div", { style: "display:flex;gap:18px;flex-wrap:wrap;font-size:12.5px;margin-top:4px" }, resume),
    h(
      "div",
      { class: "sous", style: "font-size:12px;margin-top:3px" },
      "Prix d'achat · un bâton par prix, de son changement au suivant · bâton clair : prix actuel du catalogue · survol : prix et période"
    )
  );
}

function historiqueOuvrage(o) {
  const tous = h("input", { type: "checkbox", checked: HISTO_TOUS });
  const zone = h("div");
  const charger = async () => {
    zone.innerHTML = "";
    try {
      const liste = await api("GET", `/api/ouvrages/${o.id}/historique?tous=${tous.checked ? 1 : 0}`);
      if (!liste.length) {
        zone.append(
          h("p", { class: "aide" }, tous.checked ? "Cet ouvrage n'est utilisé dans aucun devis." : "Aucun devis accepté avec cet ouvrage.")
        );
        return;
      }
      // une ligne par devis (prix moyen) ; la flèche à droite montre le détail de ses lignes
      const parDevis = [];
      for (const x of liste) {
        let g = parDevis.find(p => p.id === x.id);
        if (!g) {
          g = Object.assign({}, x, { lignes: [] });
          parDevis.push(g);
        }
        g.lignes.push(x);
      }
      const sansMarques = t =>
        String(t || "").replace(/\*\*|\[\/?(u|i|grand|petit)\]|\[couleur=#[0-9a-f]+\]|\[\/couleur\]|\[taille=\d+\]|\[\/taille\]/gi, "");
      const corps = h("tbody");
      for (const g of parDevis) {
        const L = g.lignes,
          qte = L.reduce((s, x) => s + Number(x.quantite || 0), 0);
        const prix = new Set(L.map(x => Number(x.prix_unitaire)));
        // moyenne pondérée par les quantités (moyenne simple si les quantités sont nulles)
        const moyenne =
          qte > 0
            ? L.reduce((s, x) => s + Number(x.quantite || 0) * Number(x.prix_unitaire || 0), 0) / qte
            : L.reduce((s, x) => s + Number(x.prix_unitaire || 0), 0) / L.length;
        const unites = [...new Set(L.map(x => x.unite || ""))];
        const details =
          L.length > 1
            ? L.map(x =>
                h(
                  "tr",
                  { class: "detail-historique cache" },
                  h("td"),
                  h("td", { colspan: 4, class: "sous" }, "↳ " + (x.lot ? sansMarques(x.lot) : "hors lot") + (x.option ? " (option)" : "")),
                  h("td", { style: "text-align:right" }, versChamp(x.quantite) + " " + (x.unite || "")),
                  h("td", { style: "text-align:right" }, euros(x.prix_unitaire))
                )
              )
            : [];
        const fleche =
          L.length > 1
            ? h(
                "button",
                {
                  class: "icone deplie",
                  type: "button",
                  title: "Voir le détail des " + L.length + " lignes de ce devis",
                  onclick: ev => {
                    ev.stopPropagation();
                    const ouvert = fleche.textContent === "▾";
                    fleche.textContent = ouvert ? "▸" : "▾";
                    details.forEach(d => d.classList.toggle("cache", ouvert));
                  },
                },
                "▸"
              )
            : null;
        corps.append(
          h(
            "tr",
            {
              class: "cliquable",
              title: "Ouvrir ce devis",
              onclick: () =>
                ouvrirDevisAvecRetour(g.id, "Ouvrage " + o.ref, () => {
                  CAT.onglet = "ouvrages";
                  aller("catalogue", o.id);
                }),
            },
            h("td", { style: "white-space:nowrap" }, fleche || h("span", { class: "place-fleche" }), dateFr(g.date_doc)),
            h("td", {}, g.numero, L.length > 1 ? h("span", { class: "sous" }, " · " + L.length + " lignes") : null),
            h("td", {}, g.client_nom || ""),
            h("td", { class: "sous" }, g.objet || ""),
            h("td", {}, h("span", { class: "puce " + g.statut }, STATUTS[g.statut] || g.statut)),
            h("td", { style: "text-align:right" }, versChamp(Math.round(qte * 1000) / 1000) + " " + (unites.length === 1 ? unites[0] : "")),
            h(
              "td",
              { style: "text-align:right;font-weight:600" },
              euros(moyenne),
              L.length > 1 && prix.size > 1 ? h("span", { class: "sous", style: "font-weight:400" }, " moyenne") : null,
              L.length === 1 && g.option ? h("span", { class: "sous" }, " (option)") : null
            )
          ),
          ...details
        );
      }
      zone.append(
        triableParTitres(
          h(
            "table",
            { class: "resultats" },
            h(
              "thead",
              {},
              h(
                "tr",
                {},
                h("th", {}, "Date"),
                h("th", {}, "N°"),
                h("th", {}, "Client"),
                h("th", {}, "Objet"),
                h("th", {}, "État"),
                h("th", { style: "text-align:right" }, "Qté"),
                h("th", { style: "text-align:right" }, "P.U. HT appliqué")
              )
            ),
            corps
          ),
          { i: 0, sens: -1 }
        )
      );
    } catch (er) {
      erreur(er);
    }
  };
  tous.addEventListener("change", () => {
    HISTO_TOUS = tous.checked;
    charger();
  });
  charger();
  return h(
    "div",
    { style: "margin-top:22px" },
    h(
      "div",
      { style: "display:flex;gap:16px;align-items:baseline" },
      h("h3", { style: "margin:0" }, "Prix appliqués dans les devis"),
      h("label", { class: "case sous" }, tous, "Inclure les devis non acceptés")
    ),
    zone
  );
}

/** bouton « Parcourir… » : ouvre la fenêtre Windows de choix de fichier (ou de dossier) */
function boutonParcourir(input, type) {
  return h(
    "button",
    {
      class: "btn",
      type: "button",
      onclick: async ev => {
        const b = ev.currentTarget;
        b.disabled = true;
        toast("Une fenêtre de choix s'ouvre (elle peut être derrière Firefox)…");
        try {
          const r = await api("POST", "/api/choisir-fichier", { type, initial: input.value });
          if (r.chemin) {
            input.value = r.chemin;
            input.dispatchEvent(new Event("input", { bubbles: true }));
          }
        } catch (e) {
          erreur(e);
        }
        b.disabled = false;
      },
    },
    "Parcourir…"
  );
}
function champChemin(libelle, valeur, type, aide) {
  const input = h("input", { type: "text", value: valeur || "", placeholder: "C:\\..." });
  const el = h(
    "label",
    { class: "champ large" },
    h("span", {}, libelle),
    h("div", { style: "display:flex;gap:6px" }, input, boutonParcourir(input, type)),
    aide ? h("span", { class: "aide" }, aide) : null
  );
  return { el, input };
}

function fenetreImport() {
  const p = PARAMS.catalogue || {};
  const sortie = h("div");
  const fichier = champChemin(
    "Fichier du catalogue Batifree (Catalogue.mdb)",
    p.batifree_mdb,
    "mdb",
    "Choisissez le vrai catalogue utilisé par Batifree (pas une copie de test). Il sera retenu pour les prochaines fois."
  );
  const table = h("input", { type: "text", value: p.batifree_table || "Produits", style: "width:160px" });
  const choix = champChemin(
    "Fichier des choix de l'extension prix (facultatif)",
    p.batifree_choix_extension,
    "json",
    "Pour reprendre les EAN et fournisseurs choisis dans l'extension. Laissez vide si vous ne l'avez pas."
  );
  const lancer = h(
    "button",
    {
      class: "btn principal",
      onclick: async () => {
        if (!fichier.input.value.trim()) {
          toast("Choisissez d'abord le fichier du catalogue.", true);
          return;
        }
        lancer.disabled = true;
        sortie.innerHTML = "";
        sortie.append(h("p", {}, "Import en cours…"));
        try {
          const r = await api("POST", "/api/import/batifree", {
            batifree_mdb: fichier.input.value,
            batifree_table: table.value || "Produits",
            batifree_choix_extension: choix.input.value,
          });
          await chargerParams();
          sortie.innerHTML = "";
          sortie.append(
            h(
              "div",
              { class: "compte-rendu" },
              `${r.total} ligne(s) lues dans ${r.fichier}\n` +
                `  ${r.crees} article(s) ajouté(s)\n  ${r.mis_a_jour} mis à jour (prix, désignation…)\n  ${r.inchanges} inchangé(s)\n` +
                `  ${r.archives} marqué(s) « à supprimer » (archivés ici)\n` +
                (r.conflits.length
                  ? `  ${r.conflits.length} ignoré(s) car créés à la main ici avec la même référence : ${r.conflits.slice(0, 10).join(", ")}\n`
                  : "") +
                (r.choix_extension ? `  Choix de l'extension prix repris (EAN, fournisseur) : ${r.choix_extension} référence(s)\n` : "") +
                (r.mo_ajoutes && r.mo_ajoutes.length ? `\nTaux de main d'œuvre ajoutés (Paramètres) : ${r.mo_ajoutes.join(", ")}\n` : "") +
                (r.mo_differents && r.mo_differents.length
                  ? `Taux différents de Batifree (non modifiés) : ${r.mo_differents.join(" ; ")}\n`
                  : "") +
                (r.taches
                  ? `\nOuvrages : ${r.taches.crees} ajouté(s), ${r.taches.mis_a_jour} mis à jour` +
                    (r.taches.titres_ignores ? `, ${r.taches.titres_ignores} ligne(s) de titre ignorée(s)` : "") +
                    "\n" +
                    (r.taches.conflits.length
                      ? `  ${r.taches.conflits.length} ignorée(s) car créées à la main ici avec la même référence : ${r.taches.conflits.slice(0, 10).join(", ")}\n`
                      : "") +
                    (r.taches.introuvables.length
                      ? `  ${r.taches.introuvables.length} élément(s) introuvable(s) dans le catalogue (mis à 0 €) : ${r.taches.introuvables.slice(0, 8).join(", ")}${r.taches.introuvables.length > 8 ? "…" : ""}\n`
                      : "")
                  : "")
            )
          );
          lancer.textContent = "Relancer";
        } catch (e) {
          sortie.innerHTML = "";
          sortie.append(h("p", { style: "color:var(--danger)" }, e.message));
        }
        lancer.disabled = false;
      },
    },
    "Lancer l'import"
  );
  ouvrirModale(
    "Mettre à jour depuis Batifree",
    h(
      "div",
      {},
      h(
        "p",
        { style: "margin-top:0" },
        "Lit votre catalogue Batifree (sans jamais le modifier) et l'ajoute ici : articles, ouvrages avec leur composition, taux de main d'œuvre. Les éléments déjà importés sont mis à jour. À relancer aussi souvent que vous voulez, par exemple après une mise à jour des prix avec l'extension."
      ),
      h("div", { class: "grille" }, fichier.el, h("label", { class: "champ" }, h("span", {}, "Table"), table), choix.el),
      h("p", { class: "sous" }, "Une sauvegarde de DF artisan est faite juste avant l'import."),
      sortie
    ),
    [
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            fermerModale();
            if (sectionActive === "catalogue") aller("catalogue");
          },
        },
        "Fermer"
      ),
      lancer,
    ]
  );
}

/* ---------- document libre : choisir le modèle, le client, le devis et/ou la facture, puis imprimer ou créer le PDF ---------- */
async function fenetreDocumentLibre(choix) {
  choix = Object.assign({}, choix || {});
  const [lib, devis, factures] = await Promise.all([
    api("GET", "/api/documents-libres"),
    api("GET", "/api/documents?type=devis"),
    api("GET", "/api/documents?type=factures"),
  ]);
  if (!lib.modeles.length) {
    toast("Aucun modèle de document : Catalogue > " + (lib.nom_onglet || "Documents") + " > « + Nouveau document ».", true);
    return;
  }
  const modele = h(
    "select",
    {},
    lib.modeles.map(m => h("option", { value: m.id }, m.nom))
  );
  modele.value = choix.modele && lib.modeles.some(m => m.id === choix.modele) ? choix.modele : lib.modeles[0].id;
  // client : recherche + liste
  let client = choix.client ? Number(choix.client) : null,
    clientNom = "";
  const d0 = choix.devis ? devis.find(x => x.id === Number(choix.devis)) : null,
    f0 = choix.facture ? factures.find(x => x.id === Number(choix.facture)) : null;
  if (!client && (d0 || f0)) client = (d0 || f0).client_id || null;
  const nomDoc = x => [x.numero || "(brouillon)", dateFr((x.date_doc || "").slice(0, 10)), x.objet].filter(Boolean).join(" · ");
  const choixDevis = h("select"),
    choixFacture = h("select");
  const remplirDocs = () => {
    const dv = devis.filter(x => !client || x.client_id === client),
      fc = factures.filter(x => !client || x.client_id === client);
    const garder = (sel, liste, v) => {
      sel.replaceChildren(
        h("option", { value: "" }, "— aucun —"),
        ...liste.slice(0, 300).map(x => h("option", { value: x.id }, nomDoc(x) + (client ? "" : " · " + (x.client_nom || ""))))
      );
      sel.value = liste.some(x => String(x.id) === String(v)) ? String(v) : "";
    };
    garder(choixDevis, dv, choixDevis.value || (d0 ? d0.id : ""));
    garder(choixFacture, fc, choixFacture.value || (f0 ? f0.id : ""));
  };
  const nomClient = h("b", {}, "");
  const resultats = h("div", { class: "pile", style: "max-height:180px;overflow:auto;gap:2px" });
  const recherche = h("input", { type: "search", placeholder: "Chercher un client (nom, ville, téléphone…)", style: "width:100%" });
  const majClient = async () => {
    if (client) {
      try {
        const c = await api("GET", "/api/clients/" + client);
        clientNom = c.nom_affiche || "";
      } catch (e) {
        clientNom = "?";
      }
    }
    nomClient.textContent = client ? clientNom : "aucun (ou celui du devis / de la facture)";
    remplirDocs();
  };
  let minuterie = null;
  recherche.addEventListener("input", () => {
    clearTimeout(minuterie);
    minuterie = setTimeout(async () => {
      const q = recherche.value.trim();
      if (!q) {
        resultats.replaceChildren();
        return;
      }
      const l = await api("GET", "/api/clients?q=" + encodeURIComponent(q));
      resultats.replaceChildren(
        ...l.slice(0, 30).map(c =>
          h(
            "button",
            {
              type: "button",
              class: "btn petit",
              style: "text-align:left;justify-content:flex-start",
              onclick: () => {
                client = c.id;
                recherche.value = "";
                resultats.replaceChildren();
                majClient();
              },
            },
            c.nom_affiche + (c.ville ? " · " + c.ville : "")
          )
        ),
        l.length ? null : h("span", { class: "sous" }, "Aucun client trouvé.")
      );
    }, 200);
  });
  await majClient();
  const lire = () => {
    const o = { modele: modele.value };
    if (client) o.client = client;
    if (choixDevis.value) o.devis = choixDevis.value;
    if (choixFacture.value) o.facture = choixFacture.value;
    return o;
  };
  const ouvrirApercu = () => {
    window.open("/impression.html?libre=1&" + new URLSearchParams(lire()).toString(), "_blank");
  };
  ouvrirModale(
    "Imprimer un document",
    h(
      "div",
      { class: "pile" },
      h("label", { class: "champ" }, h("span", {}, "Modèle"), modele),
      h(
        "div",
        {},
        h("span", { class: "sous" }, "Client : "),
        nomClient,
        " ",
        h(
          "button",
          {
            class: "btn petit",
            type: "button",
            onclick: () => {
              client = null;
              majClient();
            },
          },
          "Retirer"
        )
      ),
      recherche,
      resultats,
      h("label", { class: "champ" }, h("span", {}, "Devis"), choixDevis),
      h("label", { class: "champ" }, h("span", {}, "Facture"), choixFacture),
      h(
        "p",
        { class: "aide" },
        "Les {{champs}} du modèle sont remplis avec ce choix : le client (sinon celui du devis ou de la facture), la facture si elle est choisie, sinon le devis. Tout est facultatif."
      )
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Fermer"),
      h(
        "button",
        {
          class: "btn",
          title: "Crée le PDF dans le dossier des PDF des devis, sous-dossier « Documents »",
          onclick: async () => {
            try {
              const r = await api("POST", "/api/documents-libres/pdf", lire());
              if (!r.annule) toast("PDF créé : " + r.chemin);
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Créer le PDF"
      ),
      h(
        "button",
        {
          class: "btn principal",
          onclick: () => {
            ouvrirApercu();
            fermerModale();
          },
        },
        "Aperçu / Imprimer"
      ),
    ],
    { largeur: "min(620px, 96vw)" }
  );
  setTimeout(() => recherche.focus(), 50);
}
