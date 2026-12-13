/* =====================================================================
   CLIENTS
   ===================================================================== */
function tvaDepuisSiren(siren) {
  const ch = String(siren || "")
    .replace(/\D/g, "")
    .slice(0, 9);
  if (ch.length !== 9) return "";
  const n = Number(ch);
  return "FR" + String((12 + 3 * (n % 97)) % 97).padStart(2, "0") + ch;
}

const civilites_ = () => civilites();
function formulaireClient(c) {
  const contactsFournis = !c || !c.id || Array.isArray(c.contacts);
  c = Object.assign(
    {
      type: "particulier",
      civilite: "",
      nom: "",
      prenom: "",
      societe: "",
      adresse: "",
      cp: "",
      ville: "",
      email: "",
      telephone: "",
      portable: "",
      siren: "",
      tva_intra: "",
      notes: "",
      code: "",
      contacts: [],
    },
    c || {}
  );
  const champs = {};
  const e = (libelle, cle, attrs, classe) => {
    const i =
      cle === "adresse" || cle === "notes"
        ? h("textarea", Object.assign({ rows: 2 }, attrs || {}))
        : h("input", Object.assign({ type: "text" }, attrs || {}));
    i.value = c[cle] || "";
    champs[cle] = i;
    return h("label", { class: "champ " + (classe || "") }, h("span", {}, libelle), i);
  };
  const type = h(
    "select",
    {},
    h("option", { value: "particulier" }, "Particulier"),
    h("option", { value: "professionnel" }, "Professionnel")
  );
  type.value = c.type;
  champs.type = type;
  const civilites = civilites_();
  if (c.civilite && !civilites.includes(c.civilite)) civilites.push(c.civilite);
  const civ = h(
    "select",
    {},
    civilites.map(v => h("option", { value: v }, v || "—"))
  );
  civ.value = c.civilite || "";
  champs.civilite = civ;
  // délai de paiement propre au client (rare : ex. donneur d'ordre en sous-traitance, « 30 jours fin de mois ») ; vide = celui des Paramètres
  const finMois = h("input", { type: "checkbox", checked: !!c.echeance_fin_mois });
  champs.echeance_fin_mois = finMois;
  const champEcheance = e("Délai de paiement (jours)", "echeance_jours", {
    inputmode: "numeric",
    placeholder: "comme dans les Paramètres (" + ((PARAMS.facture || {}).delai_paiement ?? 30) + ")",
    title: "Seulement si ce client a un délai à lui : la date limite de paiement de ses nouvelles factures en tient compte",
  });
  if (c.echeance_jours === null || c.echeance_jours === undefined) champs.echeance_jours.value = "";
  const pro = [
    e("SIREN (ou SIRET)", "siren"),
    e("N° TVA intracommunautaire", "tva_intra"),
    e("Adresse de facturation électronique", "adresse_fe", {
      placeholder: "vide = son SIREN",
      title:
        "Seulement si le client vous a donné une adresse précise (ex. 853322915_COMPTA). Vide : son SIREN est utilisé, comme dans la plupart des cas.",
    }),
    champEcheance,
    h(
      "label",
      {
        class: "case",
        style: "align-self:end;margin-bottom:8px",
        title: "La date limite est reportée au dernier jour du mois (ex. 30 jours fin de mois)",
      },
      finMois,
      "fin de mois"
    ),
  ];
  // n° de TVA français = FR + clé + SIREN : proposé tout seul si le champ est vide
  const aideTva = h("span", { class: "aide" });
  pro[1].append(aideTva);
  champs.siren.addEventListener("input", () => {
    const t = tvaDepuisSiren(champs.siren.value);
    if (t && (!champs.tva_intra.value.trim() || champs.tva_intra.dataset.calcule === "1")) {
      champs.tva_intra.value = t;
      champs.tva_intra.dataset.calcule = "1";
      aideTva.textContent = "calculé depuis le SIREN";
    }
  });
  champs.tva_intra.addEventListener("input", () => {
    champs.tva_intra.dataset.calcule = "";
    aideTva.textContent = "";
  });
  // champs obligatoires sur les factures (et pour la facture électronique) : marqués * ;
  // e-mail conseillé pour un particulier (adresse électronique BT-49 de la facture Factur-X)
  const OBLIG = { particulier: ["nom", "adresse", "cp", "ville"], professionnel: ["societe", "adresse", "cp", "ville", "siren"] };
  const CONSEILLE = { particulier: ["email"], professionnel: ["email"] };
  const majObligatoires = () => {
    const t = type.value === "professionnel" ? "professionnel" : "particulier";
    Object.entries(champs).forEach(([cle, i]) => {
      const lab = i.closest("label.champ");
      if (!lab) return;
      const span = lab.querySelector(":scope > span");
      const ob = OBLIG[t].includes(cle),
        co = CONSEILLE[t].includes(cle);
      let m = span.querySelector(".marque-oblig");
      if (!m) {
        m = h("b", { class: "marque-oblig" });
        span.insertBefore(m, span.querySelector(".btn-carte"));
      } // (l'astérisque avant le bouton Itinéraire)
      m.textContent = ob ? " *" : co ? " (conseillé)" : "";
      m.style.color = co ? "var(--discret)" : "";
      m.style.fontWeight = co ? "400" : "";
      m.title = ob ? "Obligatoire sur les factures" : co ? "Conseillé : sert d'adresse électronique sur la facture Factur-X" : "";
    });
  };
  const majPro = () => {
    pro.forEach(p => p.classList.toggle("cache", type.value !== "professionnel"));
    majObligatoires();
  };
  type.addEventListener("change", majPro);
  Object.values(champs).forEach(i => i.addEventListener("input", majObligatoires));
  const el = h(
    "div",
    { class: "grille" },
    e("Code client", "code", {
      readonly: true,
      tabindex: "-1",
      class: "lecture-seule",
      placeholder: "donné à la création",
      title: "Code unique du client : la date de création (JJMMAAAA), donné par le logiciel",
    }),
    h("label", { class: "champ" }, h("span", {}, "Type"), type),
    h("label", { class: "champ" }, h("span", {}, "Civilité"), civ),
    e("Nom", "nom"),
    e("Prénom", "prenom"),
    e("Société", "societe", {}, "double"),
    (() => {
      const l = e("Adresse", "adresse", {}, "large");
      l.firstChild.append(
        " ",
        boutonItineraire(() =>
          [champs.adresse.value, [champs.cp.value, champs.ville.value].filter(Boolean).join(" ")].filter(Boolean).join(", ")
        )
      );
      return l;
    })(),
    e("Code postal", "cp"),
    e("Ville", "ville", {}, "double"),
    e("Téléphone", "telephone"),
    e("Portable", "portable"),
    e("E-mail", "email", {}, "double"),
    pro,
    e("Notes", "notes", {}, "large"),
    h(
      "p",
      { class: "aide large", style: "margin:0" },
      "* obligatoire sur les factures (professionnel : la société et son SIREN ; particulier : le nom). L'e-mail est conseillé : il sert d'adresse électronique sur la facture Factur-X quand il n'y a pas de SIREN."
    )
  );
  majPro();
  // interlocuteurs et adresses (ex. les résidences d'un syndic)
  const contacts = (c.contacts || []).map(k => Object.assign({}, k));
  const corpsContacts = h("tbody");
  // colonnes du tableau des contacts : clic droit sur les titres pour en enlever, bord droit d'un titre pour la largeur
  const COLS_CONTACT = [
    ["nom", "Nom", 24, "Nom ou résidence"],
    ["fonction", "Fonction", 10, "Fonction"],
    ["adresse", "Adresse", 20],
    ["cp", "CP", 6],
    ["ville", "Ville", 12],
    ["telephone", "Téléphone", 9],
    ["portable", "Portable", 9],
    ["email", "E-mail", 10],
  ];
  const reglagesG = () => {
    PARAMS.general = PARAMS.general || {};
    PARAMS.general.colonnes = PARAMS.general.colonnes || {};
    PARAMS.general.largeurs = PARAMS.general.largeurs || {};
    return PARAMS.general;
  };
  const colsVisibles = () => {
    const v = reglagesG().colonnes.contacts;
    return COLS_CONTACT.filter(c => !Array.isArray(v) || !v.length || v.includes(c[0]));
  };
  const tableContacts = h("table", { class: "lignes contacts" });
  const dessinerEnteteContacts = () => {
    const cols = colsVisibles(),
      larg = reglagesG().largeurs.contacts || null;
    const colgroup = h(
      "colgroup",
      {},
      cols.map(c => h("col", { style: "width:" + (larg && larg[c[0]] ? larg[c[0]] + "px" : c[2] + "%") })),
      h("col", { style: "width:62px" })
    );
    const tr = h("tr", { title: "Clic droit : choisir les colonnes · bord droit d'un titre : largeur (double-clic : largeur d'origine)" });
    cols.forEach((c, k) => {
      const p = h("span", { class: "poignee" });
      p.addEventListener("dblclick", e => {
        e.stopPropagation();
        delete reglagesG().largeurs.contacts;
        enregistrerColonnes();
        dessinerEnteteContacts();
      });
      p.addEventListener("mousedown", e => {
        e.preventDefault();
        // toutes les largeurs figées en pixels, puis celle-ci suit la souris
        const ths = [...tr.children].slice(0, cols.length);
        const l = Object.fromEntries(cols.map((cc, j) => [cc[0], Math.round(ths[j].getBoundingClientRect().width)]));
        const x0 = e.clientX,
          w0 = l[c[0]];
        document.body.classList.add("redimension");
        const bouger = ev => {
          l[c[0]] = Math.max(40, Math.round(w0 + ev.clientX - x0));
          cols.forEach((cc, j) => {
            colgroup.children[j].style.width = l[cc[0]] + "px";
          });
        };
        const lacher = () => {
          document.removeEventListener("mousemove", bouger);
          document.removeEventListener("mouseup", lacher);
          document.body.classList.remove("redimension");
          reglagesG().largeurs.contacts = l;
          enregistrerColonnes();
        };
        document.addEventListener("mousemove", bouger);
        document.addEventListener("mouseup", lacher);
      });
      tr.append(h("th", { style: "position:relative" }, c[1], p));
    });
    tr.append(h("th", { style: "position:relative" }, boutonColonnes()));
    tr.addEventListener("contextmenu", e => {
      e.preventDefault();
      ouvrirMenuContextuel(e.clientX, e.clientY, () => [
        { titre: "Colonnes des contacts" },
        ...COLS_CONTACT.map(c => ({
          libelle: c[1],
          coche: colsVisibles().includes(c),
          garder: true,
          action: () => {
            const v = colsVisibles().map(x => x[0]);
            const i = v.indexOf(c[0]);
            if (i >= 0) {
              if (v.length > 1) v.splice(i, 1);
            } else v.push(c[0]);
            reglagesG().colonnes.contacts = COLS_CONTACT.map(x => x[0]).filter(k => v.includes(k));
            enregistrerColonnes();
            dessinerEnteteContacts();
            dessinerContacts();
          },
        })),
        "-",
        {
          libelle: "Colonnes et largeurs par défaut",
          action: () => {
            delete reglagesG().colonnes.contacts;
            delete reglagesG().largeurs.contacts;
            enregistrerColonnes();
            dessinerEnteteContacts();
            dessinerContacts();
          },
        },
      ]);
    });
    tableContacts.innerHTML = "";
    tableContacts.append(colgroup, h("thead", {}, tr), corpsContacts);
  };
  const dessinerContacts = () => {
    corpsContacts.innerHTML = "";
    const cols = colsVisibles();
    contacts.forEach((k, i) => {
      const champ = (cle, attrs) => {
        const x = h("input", Object.assign({ type: "text" }, attrs || {}));
        x.value = (k[cle] || "").replace(/\n/g, ", ");
        x.title = x.value;
        const lire = () => {
          k[cle] = x.value;
          x.title = x.value;
        };
        x.addEventListener("input", lire);
        x.addEventListener("change", lire);
        return h("td", {}, x);
      };
      const tds = Object.fromEntries(cols.map(c => [c[0], champ(c[0], c[3] ? { placeholder: c[3] } : {})]));
      corpsContacts.append(
        h(
          "tr",
          {},
          cols.map(c => tds[c[0]]),
          h(
            "td",
            { class: "act", style: "white-space:nowrap" },
            h(
              "button",
              {
                class: "icone",
                title: "Monter",
                disabled: i === 0,
                onclick: () => {
                  [contacts[i - 1], contacts[i]] = [contacts[i], contacts[i - 1]];
                  dessinerContacts();
                },
              },
              "↑"
            ),
            h(
              "button",
              {
                class: "icone danger",
                title: "Retirer",
                onclick: () => {
                  contacts.splice(i, 1);
                  dessinerContacts();
                },
              },
              "✕"
            )
          )
        )
      );
      if (tds.cp && tds.ville) lierCpVille(tds.cp.firstChild, tds.ville.firstChild);
    });
    if (!contacts.length)
      corpsContacts.append(
        h("tr", {}, h("td", { colspan: cols.length + 1, class: "sous", style: "padding:8px" }, "Aucun contact ni adresse supplémentaire."))
      );
  };
  dessinerEnteteContacts();
  dessinerContacts();
  lierCpVille(champs.cp, champs.ville);
  const zoneContacts = h(
    "div",
    { class: "large", style: "margin-top:6px" },
    h(
      "div",
      { class: "sous", style: "font-weight:500;margin-bottom:4px" },
      "Contacts et adresses (interlocuteurs, adresses de chantier…) — clic droit sur les titres pour choisir les colonnes"
    ),
    tableContacts,
    h(
      "div",
      { class: "ajouts" },
      h(
        "button",
        {
          class: "btn petit",
          onclick: () => {
            contacts.push({});
            dessinerContacts();
          },
        },
        "+ Contact / adresse"
      ),
      h(
        "button",
        {
          class: "btn petit",
          title: "Classer les contacts par nom",
          onclick: () => {
            contacts.sort((a, b) => (a.nom || "").localeCompare(b.nom || "", "fr", { sensitivity: "base", numeric: true }));
            dessinerContacts();
          },
        },
        "Trier A → Z"
      )
    )
  );
  if (contactsFournis) el.append(zoneContacts);
  // les contacts ne sont envoyés que si la fiche les a chargés (sinon ils seraient effacés)
  const lire = () =>
    Object.assign(
      Object.fromEntries(Object.entries(champs).map(([k, i]) => [k, i.type === "checkbox" ? (i.checked ? 1 : 0) : i.value])),
      contactsFournis
        ? {
            contacts: contacts.map(k => ({
              civilite: k.civilite || "",
              nom: k.nom || "",
              fonction: k.fonction || "",
              adresse: k.adresse || "",
              cp: k.cp || "",
              ville: k.ville || "",
              telephone: k.telephone || "",
              portable: k.portable || "",
              email: k.email || "",
              notes: k.notes || "",
            })),
          }
        : {}
    );
  return { el, lire, champs };
}

async function fenetreClient(valeurs, apres) {
  if (valeurs && valeurs.id && !Array.isArray(valeurs.contacts)) {
    try {
      valeurs = await api("GET", "/api/clients/" + valeurs.id);
    } catch (er) {
      erreur(er);
      return;
    }
  }
  const f = formulaireClient(valeurs);
  const existant = valeurs && valeurs.id;
  ouvrirModale(existant ? "Fiche client" : "Nouveau client", f.el, [
    h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
    h(
      "button",
      {
        class: "btn principal",
        onclick: async () => {
          try {
            const cl = existant ? await api("PUT", "/api/clients/" + valeurs.id, f.lire()) : await api("POST", "/api/clients", f.lire());
            fermerModale();
            toast(existant ? "Client enregistré" : "Client créé");
            apres(cl);
          } catch (e) {
            erreur(e);
          }
        },
      },
      existant ? "Enregistrer" : "Créer le client"
    ),
  ]);
}

const CL = { q: "", courant: null };
async function sectionClients(zone, idAOuvrir) {
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  let liste = [],
    form = null,
    initial = "",
    tableau = null,
    resume = null;
  const sale = () => form && JSON.stringify(form.lire()) !== initial;
  avantDeQuitter = gardeFiche(sale);

  const recharger = async () => {
    liste = await api("GET", "/api/clients?q=" + encodeURIComponent(CL.q));
    if (tableau) {
      tableau.maj(liste);
      resume.textContent = liste.length + " client(s)";
    }
  };
  async function afficherTableau() {
    if (sale() && !confirm("Des modifications ne sont pas enregistrées. Les abandonner ?")) return;
    form = null;
    CL.courant = null;
    fiche.innerHTML = "";
    tableau = tableauDonnees({
      id: "clients",
      tri: { cle: "nom_affiche", sens: 1 },
      doubleClic: true,
      colonnes: [
        { cle: "nom_affiche", titre: "Nom", val: c => h("b", {}, c.nom_affiche) },
        { cle: "type", titre: "Type", val: c => (c.type === "professionnel" ? "Pro" : "Particulier") },
        { cle: "adresse", titre: "Adresse", val: c => (c.adresse || "").replace(/\n/g, ", "), defaut: false },
        { cle: "cp", titre: "CP" },
        { cle: "ville", titre: "Ville" },
        { cle: "telephone", titre: "Téléphone" },
        { cle: "portable", titre: "Portable" },
        { cle: "email", titre: "E-mail" },
        { cle: "siren", titre: "SIREN", defaut: false },
        { cle: "tva_intra", titre: "N° TVA", defaut: false },
        { cle: "code", titre: "Code client" },
        { cle: "notes", titre: "Notes", defaut: false, classe: "sous" },
        { cle: "modifie_le", titre: "Mis à jour", val: c => dateFr(c.modifie_le), classe: "sous", defaut: false, decroissant: true },
      ],
      clic: c => ouvrir(c.id),
      vide: CL.q
        ? "Aucun client ne correspond à la recherche."
        : "Aucun client. « + Nouveau » à côté de Clients, ou Paramètres > Reprise depuis Batifree pour les reprendre.",
    });
    resume = h("span", { class: "sous" });
    const recherche = champRecherche(CL.q, "Rechercher (nom, ville, téléphone, adresse d'un contact…)", async q => {
      CL.q = q;
      await recharger();
    });
    fiche.append(
      entetePage(
        "Clients",
        recherche,
        h("span", { class: "espace" }),
        resume,
        h(
          "button",
          {
            class: "btn",
            title: "Importer des contacts exportés de Google Contacts, Outlook ou d'un téléphone (fichier .vcf ou .csv)",
            onclick: () => importerContacts(recharger),
          },
          "Importer des contacts…"
        ),
        h(
          "button",
          {
            class: "btn",
            title: "Exporter tous les clients pour Google Contacts, Outlook ou un téléphone",
            onclick: e => menuExportContacts(e.currentTarget),
          },
          "Exporter ▾"
        )
      ),
      tableau.el,
      h("p", { class: "aide" }, "Double-clic sur une ligne : ouvrir la fiche · clic droit sur les titres : choisir et ranger les colonnes.")
    );
    await recharger();
    setTimeout(() => recherche.focus(), 30);
  }

  async function ouvrir(id) {
    if (sale() && !confirm("Des modifications ne sont pas enregistrées. Les abandonner ?")) return;
    CL.courant = id;
    tableau = null;
    const c = id ? await api("GET", "/api/clients/" + id) : null;
    form = formulaireClient(c);
    initial = JSON.stringify(form.lire());
    fiche.innerHTML = "";
    const docs = id ? (await api("GET", "/api/documents?type=devis")).filter(dd => dd.client_id === id) : [];
    const facts = id ? (await api("GET", "/api/documents?type=factures")).filter(dd => dd.client_id === id) : [];
    const avecPlans = id && modulesElecActifs(PARAMS.general || {});
    const plans = avecPlans ? await api("GET", "/api/plans?client_id=" + id).catch(() => []) : [];
    // interventions (module Interventions) : listées avec les devis et les factures
    const avecInterv = !!(id && (PARAMS.general || {}).module_interventions);
    const interventions = avecInterv ? await api("GET", "/api/interventions?client_id=" + id).catch(() => []) : null;
    ajouterA(
      fiche,
      h(
        "div",
        { class: "entete-fiche" },
        h("button", { class: "btn petit", onclick: () => afficherTableau().catch(erreur) }, "← Tous les clients"),
        h("h2", {}, c ? c.nom_affiche : "Nouveau client"),
        h("span", { class: "espace" }),
        h("button", { class: "btn principal", "data-enregistrer": true, onclick: enregistrer }, "Enregistrer"),
        c ? h("button", { class: "btn", onclick: () => devisPourClient(c.id) }, "+ Devis pour ce client") : null,
        c && avecInterv ? h("button", { class: "btn", onclick: () => nouveauProbleme(null, c.id).catch(erreur) }, "+ Problème (interventions)") : null,
        c ? h("button", { class: "btn danger", onclick: supprimer }, "Supprimer") : null
      ),
      form.el,
      c
        ? [
            h("h3", {}, "Documents associés"),
            tableDocsClient(docs, c.affaires_batifree || [], c, facts, avecPlans ? plans : null, interventions),
            documentsLibresActifs()
              ? h(
                  "div",
                  { style: "display:flex;gap:6px;margin-top:6px" },
                  h(
                    "button",
                    {
                      class: "btn petit",
                      title: "Attestation, formulaire… (Catalogue > Documents) rempli avec ce client",
                      onclick: () => fenetreDocumentLibre({ client: c.id }).catch(erreur),
                    },
                    "📄 Imprimer un document pour ce client…"
                  )
                )
              : null,
          ]
        : null
    );
    if (!c) setTimeout(() => form.champs.nom.focus(), 30);
  }
  CL.ouvrir = ouvrir;
  async function enregistrer() {
    try {
      const v = form.lire();
      const c = CL.courant ? await api("PUT", "/api/clients/" + CL.courant, v) : await api("POST", "/api/clients", v);
      initial = JSON.stringify(form.lire());
      CL.courant = c.id;
      await ouvrir(c.id);
      toast("Client enregistré");
    } catch (e) {
      erreur(e);
    }
  }
  async function supprimer() {
    if (!confirm("Supprimer ce client ?")) return;
    try {
      await api("DELETE", "/api/clients/" + CL.courant);
      initial = "";
      form = null;
      CL.courant = null;
      await afficherTableau();
    } catch (e) {
      erreur(e);
    }
  }
  async function devisPourClient(id) {
    if (sale()) await enregistrer();
    form = null;
    const d = await api("POST", "/api/documents", { client_id: id });
    DV.onglet = "client";
    aller("devis", d.id);
  }
  if (idAOuvrir) await ouvrir(idAOuvrir);
  else await afficherTableau();
}

const TYPES_AFFAIRE = { D: "Devis", F: "Facture", A: "Acompte", S: "Situation" };
const ETATS_AFFAIRE = { 1: "brouillon", 2: "envoye", 3: "accepte", 4: "refuse", 5: "brouillon", 6: "annule" };
/** fiche client : ses devis et factures, une seule liste (ceux de DF artisan, et ceux de Batifree qui n'y ont pas été repris) */
/** petits tableaux (devis d'un client, prix appliqués d'un ouvrage) : clic sur un titre pour trier
    (dates, montants, quantités ou texte) ; les lignes de détail restent sous leur ligne */
function triableParTitres(table, initial) {
  let tri = initial || null;
  const ths = [...table.querySelectorAll("thead th")];
  const valeur = td => {
    // (case avec un champ — prix d'achat corrigeable… — : sa valeur)
    const champ = td && td.querySelector("input");
    const t = (champ ? champ.value : td ? td.textContent : "").replace(/^[\s▸▾]+/, "").trim(); // (sans la flèche de dépliage)
    const d = t.match(/^(\d{2})\/(\d{2})\/(\d{4})/);
    if (d) return Number(d[3] + d[2] + d[1]);
    const n = t.replace(/[\s\u00a0\u202f]/g, "").match(/^-?\d+(,\d+)?/);
    if (n && !/^[A-Za-zÀ-ÿ]/.test(t)) return parseFloat(n[0].replace(",", "."));
    return t.toLowerCase();
  };
  const appliquer = () => {
    ths.forEach((th, i) => {
      th.querySelector(".fleche-tri")?.remove();
      th.classList.toggle("trie", !!tri && tri.i === i);
      if (tri && tri.i === i) th.append(h("span", { class: "fleche-tri" }, tri.sens > 0 ? " ▲" : " ▼"));
    });
    if (!tri) return;
    const tb = table.querySelector("tbody"),
      groupes = [];
    [...tb.children].forEach(tr => {
      if (tr.classList.contains("detail-historique") && groupes.length) groupes[groupes.length - 1].push(tr);
      else groupes.push([tr]);
    });
    groupes.sort((a, b) => {
      const x = valeur(a[0].children[tri.i]),
        y = valeur(b[0].children[tri.i]);
      return (
        (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "fr", { numeric: true })) * tri.sens
      );
    });
    groupes.forEach(g => g.forEach(tr => tb.append(tr)));
  };
  ths.forEach((th, i) => {
    if (!th.textContent.trim()) return;
    th.classList.add("triable");
    th.title = "Cliquer pour trier";
    th.addEventListener("click", () => {
      tri = { i, sens: tri && tri.i === i ? -tri.sens : 1 };
      appliquer();
    });
  });
  appliquer();
  return table;
}
function tableDocsClient(docs, affaires, client, facts, plans, interventions) {
  const repris = new Set([...docs, ...(facts || [])].map(d => d.numero));
  const lignes = [
    ...(facts || []).map(f => {
      const e = etatFacture(f);
      return {
        date: f.date_doc,
        genre: "facture",
        el: h(
          "tr",
          { class: "cliquable fact-" + e, title: "Ouvrir", onclick: () => aller("factures", f.id) },
          h("td", {}, f.type === "avoir" ? "Avoir" : f.genre === "acompte" ? "Acompte" : f.genre === "situation" ? "Situation" : "Facture"),
          h("td", { style: "font-weight:600;white-space:nowrap" }, f.emise_le ? f.numero : "Brouillon", tagOrigine(f)),
          h("td", { style: "white-space:nowrap" }, dateFr(f.date_doc)),
          h("td", {}, f.objet || ""),
          h("td", {}, h("span", { class: "puce etat-fact " + e }, ETATS_FACTURE[e])),
          h("td", { class: "prix" }, euros(f.total_ht)),
          h("td", { class: "prix" }, euros(f.total_ttc)),
          h("td", { class: "prix" }, f.emise_le && f.type === "facture" && f.reste > 0.004 ? euros(f.reste) : ""),
          h("td", { class: "sous" }, f.origine_numero ? "← " + f.origine_numero : "")
        ),
      };
    }),
    ...docs.map(d => ({
      date: d.date_doc,
      genre: "devis",
      el: h(
        "tr",
        {
          class: "cliquable etat-" + d.statut,
          title: "Ouvrir le devis",
          onclick: () =>
            client ? ouvrirDevisAvecRetour(d.id, "Fiche " + client.nom_affiche, () => aller("clients", client.id)) : aller("devis", d.id),
        },
        h("td", {}, "Devis"),
        h("td", { style: "font-weight:600;white-space:nowrap" }, d.numero, tagOrigine(d)),
        h("td", { style: "white-space:nowrap" }, dateFr(d.date_doc)),
        h("td", {}, d.objet || ""),
        h("td", {}, h("span", { class: "puce " + d.statut }, STATUTS[d.statut] || d.statut)),
        h("td", { class: "prix" }, euros(d.total_ht)),
        h("td", { class: "prix" }, euros(d.total_ttc)),
        h("td"),
        h("td")
      ),
    })),
    // plans électriques (module Électricien)
    // (tableaux d'une même installation : une ligne, dépliable)
    ...regrouperTableaux(plans || [])
      .filter(x => x.groupe)
      .map(({ groupe }) => ({
        date: (groupe[0].modifie_le || "").slice(0, 10),
        genre: "plan",
        el: h(
          "tr",
          {},
          h("td", {}, "Tableaux"),
          h("td", { style: "font-weight:600" }, celluleTableaux(groupe)),
          h("td", { style: "white-space:nowrap" }, dateFr((groupe[0].modifie_le || "").slice(0, 10))),
          h(
            "td",
            {},
            [groupe[0].document_numero ? "Devis " + groupe[0].document_numero : "", (groupe[0].adresse || "").split("\n")[0]]
              .filter(Boolean)
              .join(" · ")
          ),
          h("td"),
          h("td"),
          h("td"),
          h("td"),
          h("td")
        ),
      })),
    ...regrouperTableaux(plans || [])
      .filter(x => x.plan)
      .map(x => x.plan)
      .map(pl => ({
        date: (pl.modifie_le || "").slice(0, 10),
        genre: "plan",
        el: h(
          "tr",
          { class: "cliquable", title: "Ouvrir", onclick: () => ouvrirPlanOuEtude(pl) },
          h("td", {}, { eclairage: "Éclairage", etiquettes: "Tableau", schema: "Schéma" }[pl.genre] || "Plan"),
          h("td", { style: "font-weight:600" }, pl.nom || "Plan"),
          h("td", { style: "white-space:nowrap" }, dateFr((pl.modifie_le || "").slice(0, 10))),
          h(
            "td",
            {},
            [pl.document_numero ? "Devis " + pl.document_numero : "", (pl.adresse || "").split("\n")[0]].filter(Boolean).join(" · ")
          ),
          h("td"),
          h("td"),
          h("td"),
          h("td"),
          h("td")
        ),
      })),
    // interventions (module Interventions) : le contact (résidence…) ou l'installation dans la colonne « N° »
    ...(interventions || []).map(p => ({
      date: p.dernier || (p.cree_le || "").slice(0, 10),
      genre: "intervention",
      el: h(
        "tr",
        { class: "cliquable", title: "Ouvrir", onclick: () => aller("interventions", { id: p.id }) },
        h("td", {}, "Intervention"),
        h("td", { style: "font-weight:600" }, p.contact_nom || p.installation || "—"),
        h("td", { style: "white-space:nowrap" }, dateFr(p.dernier)),
        h(
          "td",
          {},
          [p.titre, p.contact_nom ? p.installation : ""].filter(Boolean).join(" · "),
          h("div", { class: "sous" }, intResume(p))
        ),
        h("td", {}, intPuce(intStatut(p.statut)[1], intStatut(p.statut)[2])),
        h("td"),
        h("td"),
        h("td"),
        h("td")
      ),
    })),
    ...affaires
      .filter(a => !repris.has(a.code))
      .map(a => {
        const etat = a.type === "D" ? ETATS_AFFAIRE[a.etat] : null;
        return {
          date: a.date_doc,
          genre: a.type === "D" ? "devis" : "facture",
          el: h(
            "tr",
            { class: "batifree-seul", title: "Dans Batifree seulement (en-tête et montants)" },
            h("td", {}, TYPES_AFFAIRE[a.type] || a.type),
            h("td", { style: "white-space:nowrap" }, a.code, h("span", { class: "tag-batifree" }, "Batifree")),
            h("td", { style: "white-space:nowrap" }, dateFr(a.date_doc)),
            h("td", { class: "sous" }, a.descriptif || "", a.chantier ? h("div", {}, "Chantier : " + a.chantier) : null),
            h("td", {}, etat ? h("span", { class: "puce " + etat }, STATUTS[etat]) : null),
            h("td", { class: "prix" }, euros(a.montant_ht)),
            h("td", { class: "prix" }, euros(a.montant_ttc)),
            h("td", { class: "prix" }, a.type === "D" ? "" : euros(a.solde_du)),
            h("td", { class: "sous", style: "white-space:nowrap" }, a.code_transfert ? "→ " + a.code_transfert : "")
          ),
        };
      }),
  ].sort((x, y) => String(y.date || "").localeCompare(String(x.date || "")));
  if (!lignes.length)
    return h("p", { class: "sous" }, plans || interventions ? "Aucun devis, facture, plan ni intervention." : "Aucun devis ni facture.");
  const reste = affaires.filter(a => a.type !== "D").reduce((s, a) => s + Number(a.solde_du || 0), 0);
  // boutons : tout, seulement les devis, seulement les factures (acomptes et situations compris)
  const nb = g => lignes.filter(x => x.genre === g).length;
  const filtrer = g => {
    lignes.forEach(x => x.el.classList.toggle("cache", !!g && x.genre !== g));
    boutons.querySelectorAll("button").forEach(b => b.classList.toggle("actif", b.dataset.g === (g || "")));
    CL.filtreDocs = g;
  };
  const boutons = h(
    "div",
    { class: "sous-onglets", style: "margin-bottom:6px" },
    [
      ["", `Tout (${lignes.length})`],
      ["devis", `Devis (${nb("devis")})`],
      ["facture", `Factures (${nb("facture")})`],
      ...(plans ? [["plan", `Électricien (${nb("plan")})`]] : []),
      ...(interventions ? [["intervention", `Interventions (${nb("intervention")})`]] : []),
    ].map(([g, lib]) => h("button", { type: "button", "data-g": g, onclick: () => filtrer(g) }, lib))
  );
  setTimeout(() => filtrer(CL.filtreDocs || ""));
  return h(
    "div",
    {},
    boutons,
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
            ["Type", "N°", "Date", "Objet", "État"].map(t => h("th", {}, t)),
            h("th", { class: "prix" }, "HT"),
            h("th", { class: "prix" }, "TTC"),
            h("th", { class: "prix" }, "Reste dû"),
            h("th")
          )
        ),
        h(
          "tbody",
          {},
          lignes.map(x => x.el)
        )
      ),
      { i: 2, sens: -1 }
    ),
    reste ? h("p", { class: "sous" }, "Reste dû sur les factures Batifree : " + euros(reste)) : null,
    affaires.some(a => !repris.has(a.code))
      ? h(
          "p",
          { class: "aide" },
          "Les lignes « Batifree » ne sont que dans Batifree (en-tête et montants) ; les devis repris s'ouvrent ici d'un clic."
        )
      : null
  );
}

const CIVILITES_DEPART = [
  "Monsieur",
  "Madame",
  "Monsieur et Madame",
  "Mlle",
  "M.",
  "Mme",
  "Société",
  "Entreprise",
  "École",
  "Centre",
  "Mairie",
];
/** civilités proposées dans les fiches clients (Paramètres > Réglages > Civilités), la 1re vide */
function civilites() {
  const v = ((PARAMS && PARAMS.general) || {}).civilites;
  return ["", ...(Array.isArray(v) && v.length ? v : CIVILITES_DEPART)];
}

/* reprise des anciens devis de Batifree */
function fenetreImportDevis(sorte) {
  // sorte : "devis" (par défaut) ou "factures" (factures, acomptes et situations de Batifree)
  const F = sorte === "factures",
    mot = F ? "factures" : "devis",
    url = F ? "/api/import/batifree-factures" : "/api/import/batifree-devis";
  const cat = PARAMS.catalogue || {};
  const dossierDef = cat.batifree_affaires || (cat.batifree_clients_mdb || "").replace(/[\\/][^\\/]*$/, "");
  const f = champChemin(
    F
      ? "Dossier des affaires de Batifree (fichiers FFAC….mdb des factures)"
      : "Dossier des affaires de Batifree (fichiers DDE….mdb des devis)",
    dossierDef,
    "dossier",
    F
      ? "Chaque facture Batifree a son fichier « F » + numéro (ex. FFAC012.mdb). Reprenez d'abord les devis : chaque facture est reliée à son devis d'origine."
      : "Chaque devis Batifree a son fichier « D » + numéro (ex. DDE144.mdb). L'en-tête (client, objet, intro, conclusion) vient de Clients.mdb, déjà repris avec les clients."
  );
  const remplacer = h("input", { type: "checkbox" });
  const zone = h("div", { class: "pile" });
  // interlocuteurs : Batifree ne garde qu'un numéro, on donne le nom de chacun (retenu pour la prochaine fois)
  const zoneInterloc = h("div");
  let noms = Object.assign({}, cat.batifree_interlocuteurs || {});
  const dessinerInterloc = r => {
    zoneInterloc.innerHTML = "";
    const nums = Object.keys(r.interlocuteurs || {}).sort((a, b) => Number(a) - Number(b));
    if (!nums.length) return;
    ajouterA(
      zoneInterloc,
      h(
        "div",
        { class: "sous", style: "font-weight:500;margin-bottom:4px" },
        "Interlocuteurs : Batifree ne garde qu'un numéro caché. Ouvrez un des devis cités dans Batifree pour voir de qui il s'agit, et tapez son nom"
      ),
      h(
        "table",
        { class: "resultats" },
        h(
          "tbody",
          {},
          nums.map(n => {
            if (!noms[n] && (r.interlocuteurs_noms || {})[n]) noms[n] = r.interlocuteurs_noms[n]; // (nom lu dans Parametres.mdb de Batifree)
            const i = h("input", { type: "text", value: noms[n] || "", placeholder: "Nom (ex. Pierre)" });
            i.addEventListener("input", () => {
              noms[n] = i.value;
            });
            const ex = (r.interlocuteurs_exemples || {})[n] || [];
            return h(
              "tr",
              {},
              h("td", { style: "width:220px;vertical-align:top" }, i),
              h(
                "td",
                { class: "sous", style: "font-size:12px" },
                `${r.interlocuteurs[n]} devis, par exemple :`,
                ex.map(e => h("div", {}, h("b", {}, e.code), ` · ${dateFr(e.date)} · ${e.client}${e.objet ? " — " + e.objet : ""}`))
              )
            );
          })
        )
      )
    );
  };
  const resume = r =>
    ajouterA(
      h("div", { class: "pile" }),
      h(
        "p",
        {},
        `${r.devis} ${mot} dans Batifree · `,
        h("b", {}, `${r.a_importer} à reprendre`),
        r.deja ? ` · ${r.deja} déjà repris` : "",
        r.sans_fichier.length ? ` · ${r.sans_fichier.length} sans fichier` : ""
      ),
      r.conflits.length
        ? h(
            "p",
            { class: "aide alerte" },
            `Numéros déjà utilisés par ${F ? "une facture faite" : "un devis fait"} ici (non repris) : ${r.conflits.join(", ")}`
          )
        : null,
      r.sans_fichier.length
        ? h(
            "details",
            {},
            h("summary", { class: "sous" }, (F ? "Factures" : "Devis") + " sans fichier dans ce dossier"),
            h("p", { class: "sous" }, r.sans_fichier.join(", "))
          )
        : null,
      r.erreurs && r.erreurs.length ? h("p", { class: "aide alerte" }, "Erreurs : " + r.erreurs.join(" ; ")) : null
    );
  const analyser = async () => {
    try {
      const r = await api("POST", url, { dossier: f.input.value.trim(), analyse: true, remplacer: remplacer.checked });
      noms = Object.assign({}, r.interlocuteurs_choisis || {}, noms);
      zone.innerHTML = "";
      zone.append(resume(r));
      if (!F) dessinerInterloc(r);
      lancer.disabled = !r.a_importer;
    } catch (e) {
      erreur(e);
    }
  };
  const lancer = h(
    "button",
    {
      class: "btn principal",
      disabled: true,
      onclick: async () => {
        lancer.disabled = true;
        zone.innerHTML = "";
        zone.append(h("p", { class: "sous" }, "Reprise en cours… (une sauvegarde est faite avant)"));
        try {
          const r = await api("POST", url, { dossier: f.input.value.trim(), remplacer: remplacer.checked, interlocuteurs: noms });
          zone.innerHTML = "";
          zoneInterloc.innerHTML = "";
          ajouterA(
            zone,
            h(
              "p",
              {},
              h("b", {}, `${r.importes} ${F ? "facture(s) reprise(s)" : "devis repris"}`),
              r.prochain_numero ? ` · prochain numéro : ${r.prochain_numero}` : ""
            ),
            (r.acomptes_une_ligne || []).length
              ? h(
                  "p",
                  { class: "aide" },
                  `Facture(s) d'acompte dont les lignes ne retombaient pas sur le montant de Batifree, refaite(s) sur une ligne « Facture d'acompte » au montant de Batifree : ${r.acomptes_une_ligne.join(", ")}.`
                )
              : null,
            r.acomptes_sans_fichier
              ? h(
                  "p",
                  { class: "aide" },
                  `${r.acomptes_sans_fichier} facture(s) d'acompte sans fichier dans Batifree : refaite(s) d'après leur montant (onglet Affaire du fichier Clients), sur une ligne « Facture d'acompte » au taux de TVA de l'onglet TVA.`
                )
              : null,
            (r.sans_devis || []).length
              ? h(
                  "p",
                  { class: "aide alerte" },
                  "Devis d'origine pas encore repris (reprenez les devis, puis refaites cette reprise en cochant « Remplacer ») : " +
                    r.sans_devis.join(", ")
                )
              : null,
            r.ecarts.length
              ? [
                  h("p", { class: "aide alerte" }, `${r.ecarts.length} ${mot} dont le total diffère de Batifree :`),
                  h(
                    "table",
                    { class: "resultats" },
                    h(
                      "thead",
                      {},
                      h(
                        "tr",
                        {},
                        h("th", {}, F ? "Facture" : "Devis"),
                        h("th", { class: "prix" }, "HT Batifree"),
                        h("th", { class: "prix" }, "HT ici"),
                        h("th", { class: "prix" }, "TTC Batifree"),
                        h("th", { class: "prix" }, "TTC ici")
                      )
                    ),
                    h(
                      "tbody",
                      {},
                      r.ecarts.map(x =>
                        h(
                          "tr",
                          {},
                          h("td", {}, x.code),
                          h("td", { class: "prix" }, euros(x.ht_batifree)),
                          h("td", { class: "prix" }, euros(x.ht)),
                          h("td", { class: "prix" }, euros(x.ttc_batifree)),
                          h("td", { class: "prix" }, euros(x.ttc))
                        )
                      )
                    )
                  ),
                ]
              : h("p", { class: "aide" }, "✓ Tous les totaux sont identiques à ceux de Batifree."),
            Object.keys(r.champs_inconnus || {}).length
              ? h(
                  "p",
                  { class: "aide alerte" },
                  "Champs automatiques de Batifree non reconnus (laissés tels quels dans les textes) : " +
                    Object.keys(r.champs_inconnus)
                      .map(k => `[${k}]`)
                      .join(", ")
                )
              : null,
            (r.tva_inhabituelle || []).length
              ? h(
                  "p",
                  { class: "aide alerte" },
                  "TVA inhabituelle (reprise telle quelle, à corriger si vous réutilisez ces devis) : " +
                    r.tva_inhabituelle.map(x => `${x.code} (${x.taux.map(t => String(t).replace(".", ",") + " %").join(", ")})`).join(" ; ")
                )
              : null,
            r.taches_prix_different
              ? h(
                  "p",
                  { class: "aide" },
                  `${r.taches_prix_different} ouvrage(s) dont la composition ne retombe pas exactement sur le prix Batifree : le prix Batifree est gardé (prix figé 🔒).`
                )
              : null,
            Object.keys(r.types_inconnus || {}).length
              ? h("p", { class: "aide" }, "Types de lignes inconnus (repris en ligne libre ou texte) : " + JSON.stringify(r.types_inconnus))
              : null,
            r.erreurs.length ? h("p", { class: "aide alerte" }, "Erreurs : " + r.erreurs.join(" ; ")) : null
          );
          await chargerParams();
          if (sectionDocs() && DV.vueTableau && DV.rechargerListe) await DV.rechargerListe();
        } catch (e) {
          erreur(e);
        }
      },
    },
    F ? "Reprendre les factures" : "Reprendre les devis"
  );
  remplacer.addEventListener("change", analyser);
  ouvrirModale(
    F ? "Reprendre les anciennes factures de Batifree" : "Reprendre les anciens devis de Batifree",
    h(
      "div",
      { class: "pile" },
      f.el,
      h(
        "label",
        { class: "case" },
        remplacer,
        F
          ? "Remplacer les factures déjà reprises (les règlements ajoutés ici sur ces factures seraient perdus)"
          : "Remplacer les devis déjà repris (sinon ils sont laissés tels quels)"
      ),
      h("div", {}, h("button", { class: "btn", onclick: analyser }, "Analyser le dossier")),
      zone,
      zoneInterloc,
      h(
        "p",
        { class: "aide" },
        F
          ? "Les factures reprises sont validées (verrouillées) avec leur numéro de Batifree, leur devis d'origine et ce qui a été payé. Chaque total est comparé à celui de Batifree. Les factures faites ici ne sont jamais modifiées."
          : "Les prix, les postes (+/-) et les textes de Batifree sont gardés tels quels ; chaque total est comparé à celui de Batifree. Les devis faits ici ne sont jamais modifiés."
      )
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer"), lancer],
    { largeur: "min(760px, 94vw)" }
  );
  if (dossierDef) analyser();
}

/** Paramètres > Reprise depuis Batifree : coordonnées et logo de l'entreprise (Parametres.mdb, onglet « Infos générales ») */
function fenetreImportEntreprise() {
  const p = PARAMS.catalogue || {};
  const devine = (p.batifree_clients_mdb || p.batifree_mdb || "").replace(/[^\\/]*$/, "") + "Parametres.mdb";
  const fichier = champChemin(
    "Fichier Parametres.mdb de Batifree",
    p.batifree_clients_mdb || p.batifree_mdb ? devine : "",
    "mdb",
    "Dans le dossier de Batifree, à côté de Clients.mdb. Il n'est jamais modifié."
  );
  const zone = h("div");
  const remplacer = h("input", { type: "checkbox" });
  const NOMS = {
    nom_commercial: "Nom",
    forme: "Forme juridique",
    adresse: "Adresse",
    cp: "Code postal",
    ville: "Ville",
    telephone: "Téléphone",
    email: "E-mail",
    siret: "SIRET",
    siren: "SIREN",
    tva_intra: "N° TVA",
    rm: "RM / RCS",
  };
  const lancer = h(
    "button",
    {
      class: "btn principal",
      disabled: true,
      onclick: async () => {
        try {
          const r = await api("POST", "/api/import/batifree-entreprise", { chemin: fichier.input.value, remplacer: remplacer.checked });
          fermerModale();
          await chargerParams();
          toast(
            r.repris.length
              ? `Repris de Batifree : ${r.repris.map(k => (k === "logo" ? "logo" : NOMS[k] || k)).join(", ")}`
              : "Rien à reprendre (champs déjà remplis)"
          );
          aller("reglages");
        } catch (e) {
          erreur(e);
        }
      },
    },
    "2. Reprendre"
  );
  const lire = h(
    "button",
    {
      class: "btn",
      onclick: async () => {
        zone.replaceChildren(h("p", {}, "Lecture du fichier…"));
        try {
          const r = await api("POST", "/api/import/batifree-entreprise", { chemin: fichier.input.value, analyse: true });
          fichier.input.value = r.fichier;
          zone.replaceChildren(
            h(
              "table",
              { class: "resultats" },
              h("thead", {}, h("tr", {}, h("th", {}, ""), h("th", {}, "Dans Batifree"), h("th", {}, "Actuellement ici"))),
              h(
                "tbody",
                {},
                Object.entries(r.valeurs).map(([k, v]) =>
                  h(
                    "tr",
                    {},
                    h("td", {}, NOMS[k] || k),
                    h("td", { style: "white-space:pre-line" }, v),
                    h("td", { class: "sous", style: "white-space:pre-line" }, r.actuel[k] || "— vide —")
                  )
                ),
                h(
                  "tr",
                  {},
                  h("td", {}, "Logo"),
                  h("td", {}, r.logo ? h("img", { src: r.logo, style: "max-height:60px;max-width:220px" }) : "—"),
                  h("td", { class: "sous" }, r.logo_actuel ? "un logo est déjà choisi" : "— aucun —")
                )
              )
            ),
            Object.keys(r.non_repris).length
              ? h(
                  "p",
                  { class: "sous" },
                  "Non repris (pas de case pour cela ici) : " +
                    Object.entries(r.non_repris)
                      .map(([k, v]) => `${k} : ${v}`)
                      .join(" · ")
                )
              : null,
            h(
              "label",
              { class: "case" },
              remplacer,
              "Remplacer aussi ce qui est déjà rempli ici (sinon seules les cases vides sont remplies)"
            )
          );
          lancer.disabled = false;
        } catch (e) {
          zone.replaceChildren(h("p", { style: "color:var(--danger)" }, e.message));
        }
      },
    },
    "1. Lire le fichier"
  );
  ouvrirModale(
    "Coordonnées de l'entreprise depuis Batifree",
    h("div", { class: "pile" }, fichier.el, h("div", {}, lire), zone),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer"), lancer],
    { largeur: "min(820px, 94vw)" }
  );
}

function fenetreImportClients(apres) {
  const p = PARAMS.catalogue || {};
  const devine = (p.batifree_mdb || "").replace(/[^\\/]*$/, "Clients.mdb");
  const fichier = champChemin(
    "Fichier des clients Batifree (Clients.mdb)",
    p.batifree_clients_mdb || (p.batifree_mdb ? devine : ""),
    "mdb",
    "Dans le même dossier que Catalogue.mdb en général. Il n'est jamais modifié."
  );
  const zoneCodes = h("div");
  const sortie = h("div");
  let choixCiv = {},
    choixAct = {};
  const analyser = h(
    "button",
    {
      class: "btn",
      onclick: async () => {
        if (!fichier.input.value.trim()) {
          toast("Choisissez d'abord le fichier.", true);
          return;
        }
        zoneCodes.innerHTML = "";
        sortie.innerHTML = "";
        zoneCodes.append(h("p", {}, "Lecture du fichier…"));
        try {
          const r = await api("POST", "/api/import/batifree-clients", { chemin: fichier.input.value, analyse: true });
          zoneCodes.innerHTML = "";
          choixCiv = {};
          choixAct = {};
          const tableCodes = (titre, codes, options, choisis, dest, defaut) =>
            h(
              "div",
              { style: "margin-top:10px" },
              h("b", {}, titre),
              h(
                "table",
                { class: "resultats" },
                h(
                  "tbody",
                  {},
                  Object.entries(codes).map(([code, info]) => {
                    const opts = options.slice();
                    if (choisis[code] && !opts.some(o => o[0] === choisis[code])) opts.push([choisis[code], choisis[code]]); // (civilité de Batifree absente des Paramètres)
                    const sel = h(
                      "select",
                      {},
                      opts.map(([v, lib]) => h("option", { value: v }, lib))
                    );
                    sel.value = choisis[code] ?? defaut(code);
                    dest[code] = sel.value;
                    sel.addEventListener("change", () => {
                      dest[code] = sel.value;
                    });
                    return h(
                      "tr",
                      {},
                      h("td", { style: "width:220px" }, sel),
                      h(
                        "td",
                        { class: "sous" },
                        info.libelle ? h("b", {}, `n° ${code} = « ${info.libelle} » dans Batifree · `) : null,
                        `${info.nombre} client(s) : ${info.exemples.join(", ")}${info.nombre > info.exemples.length ? "…" : ""}`
                      )
                    );
                  })
                )
              )
            );
          ajouterA(
            zoneCodes,
            h(
              "p",
              { class: "aide", style: "margin:8px 0 0" },
              r.parametres
                ? `Batifree range la civilité et l'activité sous forme de numéros : leur sens est repris de ${r.parametres} (vérifiez, et corrigez si besoin ; vos choix sont retenus).`
                : "Batifree range la civilité et l'activité sous forme de numéros. Indiquez à quoi correspond chacun, d'après les clients en exemple (vos choix sont retenus pour les prochaines fois). Parametres.mdb de Batifree introuvable à côté de Clients.mdb : il aurait donné leur sens."
            ),
            Object.keys(r.civilites).length
              ? tableCodes(
                  "Civilités",
                  r.civilites,
                  civilites().map(v => [v, v || "— aucune —"]),
                  r.civilites_choisies,
                  choixCiv,
                  () => ""
                )
              : null,
            Object.keys(r.activites).length
              ? tableCodes(
                  "Activités",
                  r.activites,
                  [
                    ["particulier", "Particulier"],
                    ["professionnel", "Professionnel"],
                  ],
                  r.activites_choisies,
                  choixAct,
                  code => (code === "1" ? "particulier" : "professionnel")
                )
              : null
          );
          lancer.disabled = false;
        } catch (e) {
          zoneCodes.innerHTML = "";
          zoneCodes.append(h("p", { style: "color:var(--danger)" }, e.message));
        }
      },
    },
    "1. Lire le fichier"
  );
  const lancer = h(
    "button",
    {
      class: "btn principal",
      disabled: true,
      onclick: async () => {
        lancer.disabled = true;
        sortie.innerHTML = "";
        sortie.append(h("p", {}, "Import en cours…"));
        try {
          const r = await api("POST", "/api/import/batifree-clients", {
            chemin: fichier.input.value,
            civilites: choixCiv,
            activites: choixAct,
          });
          await chargerParams();
          sortie.innerHTML = "";
          sortie.append(
            h(
              "div",
              { class: "compte-rendu" },
              `${r.total} contact(s) lus dans ${r.fichier}\n  ${r.crees} client(s) ajouté(s)\n  ${r.mis_a_jour} mis à jour\n` +
                (r.relies.length
                  ? `  ${r.relies.length} relié(s) à un client déjà créé ici (non modifié) : ${r.relies.slice(0, 8).join(", ")}\n`
                  : "") +
                (r.fournisseurs ? `  ${r.fournisseurs} fournisseur(s) non repris\n` : "") +
                (r.tva_calculees ? `  ${r.tva_calculees} n° de TVA calculé(s) depuis le SIREN\n` : "") +
                (r.gardes ? `  ${r.gardes} champ(s) modifié(s) ici depuis le dernier import : gardés\n` : "") +
                (r.contacts_gardes ? `  ${r.contacts_gardes} client(s) dont vous avez modifié les contacts ici : gardés\n` : "") +
                `  ${r.contacts} contact(s) / adresse(s) supplémentaire(s)\n  ${r.affaires} ancien(s) devis et facture(s) (historique)` +
                (r.civilites_ajoutees ? `\n  Civilité(s) ajoutée(s) à la liste des Paramètres : ${r.civilites_ajoutees.join(", ")}` : "")
            )
          );
          lancer.textContent = "Relancer l'import";
          if (apres) apres();
        } catch (e) {
          sortie.innerHTML = "";
          sortie.append(h("p", { style: "color:var(--danger)" }, e.message));
        }
        lancer.disabled = false;
      },
    },
    "2. Lancer l'import"
  );
  ouvrirModale(
    "Clients depuis Batifree",
    h(
      "div",
      {},
      h(
        "p",
        { style: "margin-top:0" },
        "Reprend vos clients (coordonnées, SIREN, n° de TVA), leurs contacts et adresses, et la liste de leurs devis et factures Batifree avec les montants. À relancer quand vous voulez : les clients déjà importés sont mis à jour, ceux créés ici ne sont jamais écrasés."
      ),
      h("div", { class: "grille" }, fichier.el),
      zoneCodes,
      h("p", { class: "sous" }, "Une sauvegarde de DF artisan est faite juste avant l'import."),
      sortie
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer"), analyser, lancer],
    { largeur: "min(860px, 94vw)" }
  );
}

/* ---------- contacts : import / export manuels (Google Contacts, Outlook, téléphone) ---------- */
function menuExportContacts(bouton) {
  const r = bouton.getBoundingClientRect();
  const telecharger = async fmt => {
    try {
      const x = await api("GET", "/api/contacts/export?format=" + fmt);
      const a = h("a", { href: URL.createObjectURL(new Blob([x.contenu], { type: x.type + ";charset=utf-8" })), download: x.nom });
      document.body.append(a);
      a.click();
      a.remove();
      toast("Fichier « " + x.nom + " » enregistré dans vos Téléchargements.");
    } catch (e) {
      erreur(e);
    }
  };
  ouvrirMenuContextuel(r.left, r.bottom + 2, [
    { libelle: "vCard (.vcf) : Google Contacts, Outlook, téléphone", action: () => telecharger("vcf") },
    { libelle: "CSV au format Google Contacts", action: () => telecharger("csv") },
  ]);
}
function importerContacts(apres) {
  const fichier = h("input", { type: "file", accept: ".vcf,.csv,text/vcard,text/csv" });
  const zone = h("div", {});
  let liste = [];
  fichier.addEventListener("change", async () => {
    const f = fichier.files[0];
    if (!f) return;
    try {
      // (UTF-8 en général ; un CSV d'Outlook peut être en Windows-1252)
      const brut = await f.arrayBuffer();
      let texte = new TextDecoder("utf-8").decode(brut);
      if (texte.includes("\uFFFD")) texte = new TextDecoder("windows-1252").decode(brut);
      liste = (await api("POST", "/api/contacts/analyser", { texte, nom_fichier: f.name })).contacts;
      dessiner();
    } catch (e) {
      erreur(e);
    }
  });
  const LIB = {
    civilite: "civilité",
    prenom: "prénom",
    societe: "société",
    adresse: "adresse",
    cp: "code postal",
    ville: "ville",
    email: "e-mail",
    telephone: "téléphone",
    portable: "portable",
    notes: "notes",
  };
  const cases = [];
  function dessiner() {
    cases.length = 0;
    const nouveaux = liste.filter(x => !x.existant_id).length,
      acompleter = liste.filter(x => x.existant_id && Object.keys(x.ajouts).length).length;
    zone.replaceChildren(
      h(
        "p",
        {},
        `${liste.length} contact(s) lu(s) : ${nouveaux} nouveau(x) client(s), ${acompleter} client(s) existant(s) à compléter, ${liste.length - nouveaux - acompleter} déjà à jour.`
      ),
      h(
        "div",
        { style: "max-height:50vh;overflow:auto" },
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
              ["Contact", "E-mail", "Téléphone", "Ville", "Dans DF artisan"].map(t => h("th", {}, t))
            )
          ),
          h(
            "tbody",
            {},
            liste.map(x => {
              const c = x.client,
                utile = !x.existant_id || Object.keys(x.ajouts).length;
              const cb = h("input", { type: "checkbox", checked: !!utile, disabled: !utile });
              cases.push([cb, x]);
              return h(
                "tr",
                {},
                h("td", {}, cb),
                h("td", {}, h("b", {}, [c.societe, [c.nom, c.prenom].filter(Boolean).join(" ")].filter(Boolean).join(" — "))),
                h("td", {}, c.email || ""),
                h("td", {}, c.portable || c.telephone || ""),
                h("td", {}, [c.cp, c.ville].filter(Boolean).join(" ")),
                h(
                  "td",
                  { class: x.existant_id ? "sous" : "" },
                  !x.existant_id
                    ? "Nouveau client"
                    : Object.keys(x.ajouts).length
                      ? "« " +
                        x.existant_nom +
                        " » : ajouter " +
                        Object.keys(x.ajouts)
                          .map(k => LIB[k] || k)
                          .join(", ")
                      : "« " + x.existant_nom + " » : déjà à jour"
                )
              );
            })
          )
        )
      ),
      h(
        "p",
        { class: "aide" },
        "Un contact est reconnu comme un client existant par son e-mail, son téléphone ou son nom. Pour un client existant, seuls les champs vides de sa fiche sont remplis : rien n'est écrasé."
      )
    );
  }
  ouvrirModale(
    "Importer des contacts",
    h(
      "div",
      { class: "pile" },
      h(
        "p",
        { style: "margin:0" },
        "Depuis Google Contacts : « Exporter » > format « vCard » ou « Google CSV ». Depuis Outlook : Fichier > Ouvrir et exporter > Exporter (CSV). Depuis un téléphone : partager les contacts en .vcf."
      ),
      h("label", { class: "champ" }, h("span", {}, "Fichier .vcf ou .csv"), fichier),
      zone
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            const choisis = cases.filter(([cb]) => cb.checked).map(([, x]) => ({ client: x.client, existant_id: x.existant_id }));
            if (!choisis.length) {
              toast("Rien à importer.", true);
              return;
            }
            try {
              const r = await api("POST", "/api/contacts/importer", { contacts: choisis });
              fermerModale();
              toast(`${r.crees} client(s) créé(s), ${r.completes} complété(s).`);
              if (apres) await apres();
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Importer"
      ),
    ],
    { largeur: "min(980px, 96vw)" }
  );
}
