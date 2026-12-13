/* Module « Interventions » : suivi de maintenance (interphone, portail…), parfois plusieurs fois pour le même problème.
 * Un problème (panne d'une installation d'un client, éventuellement d'un de ses contacts : une résidence…) a une chronologie :
 * demandes du client (appel, SMS, mail ; genre « contact » dans la base) et passages.
 * Client, devis et facture sont facultatifs (une intervention peut démarrer par un simple appel). Rapport imprimable (PDF). */

const INT_STATUTS = [
  ["ouvert", "À traiter", "#b45309"],
  ["surveille", "À surveiller", "#2563eb"],
  ["resolu", "Résolu", "#15803d"],
];
const INT_FACTURATIONS = [
  ["", "À voir"],
  ["facture", "Facturé"],
  ["garantie", "Garantie"],
  ["offert", "Offert"],
];
const INT_CANAUX = ["Appel", "SMS", "Mail", "Sur place"];
const INT = { statut: "actifs", q: "" }; // filtre de la liste, gardé quand on revient dessus
const intStatut = s => INT_STATUTS.find(x => x[0] === s) || INT_STATUTS[0];
const intPuce = (texte, couleur) =>
  h(
    "span",
    { style: `display:inline-block;padding:1px 8px;border-radius:10px;font-size:.85em;color:#fff;background:${couleur};white-space:nowrap` },
    texte
  );
/** « 3 passages · 2 contacts · 1 retour » */
function intResume(p) {
  const pl = (n, mot) => `${n} ${mot}${n > 1 ? "s" : ""}`;
  return [pl(p.nb_passages, "passage"), pl(p.nb_contacts, "demande"), p.retours ? pl(p.retours, "retour") : ""].filter(Boolean).join(" · ");
}
/** une ligne de la liste des contacts d'une fiche client : « Résidence Les Lilas — gardien (La Rochelle) » */
const intLibContact = k => [k.nom, k.fonction ? "— " + k.fonction : "", k.ville ? "(" + k.ville + ")" : ""].filter(Boolean).join(" ");
/** « 3h sur place · 1h30 de trajet » (heures et minutes, comme dans les devis et factures : formatHeures / champHeures de devis.js) */
const intTemps = p =>
  [p.duree_h ? formatHeures(p.duree_h) + " sur place" : "", p.trajet_h ? formatHeures(p.trajet_h) + " de trajet" : ""].filter(Boolean).join(" · ");
const intAdresseClient = c =>
  [(c.adresse || "").replace(/\n/g, ", "), [c.cp, c.ville].filter(Boolean).join(" ")].filter(Boolean).join(", ");

/* ---------- liste ---------- */
async function sectionInterventions(zone, arg) {
  if (arg && arg.id) return ouvrirProbleme(zone, arg.id);
  const liste = await api("GET", "/api/interventions");
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  const recherche = h("input", { type: "search", placeholder: "Chercher (client, contact, installation, problème…)", value: INT.q, style: "flex:1;max-width:26em" });
  const selStatut = h(
    "select",
    {},
    h("option", { value: "actifs" }, "Non résolus"),
    h("option", { value: "tous" }, "Tous"),
    ...INT_STATUTS.map(([v, l]) => h("option", { value: v }, l))
  );
  selStatut.value = INT.statut;
  const corps = h("div", {});
  const visibles = () => {
    const q = sansAccents(INT.q.trim().toLowerCase());
    return liste.filter(
      p =>
        (INT.statut === "tous" || (INT.statut === "actifs" ? p.statut !== "resolu" : p.statut === INT.statut)) &&
        (!q || sansAccents([p.titre, p.installation, p.client_nom, p.contact_nom, p.adresse].join(" ").toLowerCase()).includes(q))
    );
  };
  const dessiner = () => {
    const l = visibles();
    nb.textContent = l.length + " problème(s)";
    corps.replaceChildren(
      l.length
        ? h(
            "table",
            { class: "resultats" },
            h("thead", {}, h("tr", {}, ["Problème", "Client / contact", "Suivi", "Dernier événement", "État"].map(t => h("th", {}, t)))),
            h(
              "tbody",
              {},
              l.map(p =>
                h(
                  "tr",
                  { class: "cliquable", onclick: () => aller("interventions", { id: p.id }) },
                  h("td", {}, h("b", {}, p.titre || "Problème"), p.installation ? h("div", { class: "sous" }, p.installation) : null),
                  h("td", {}, p.client_nom || "", p.contact_nom ? h("div", { class: "sous" }, p.contact_nom) : null),
                  h("td", {}, intResume(p), p.retours ? h("span", { title: "Le client a rappelé après un passage" }, " ↩") : ""),
                  h("td", { class: "sous" }, dateFr(p.dernier)),
                  h("td", {}, intPuce(intStatut(p.statut)[1], intStatut(p.statut)[2]))
                )
              )
            )
          )
        : h(
            "p",
            { class: "aide" },
            liste.length
              ? "Aucun problème ne correspond."
              : "Aucun problème suivi. « + Nouveau problème » : une panne chez un client (interphone, portail…), puis ses demandes et ses passages, dans l'ordre."
          )
    );
  };
  const nb = h("span", { class: "sous" });
  recherche.addEventListener("input", () => {
    INT.q = recherche.value;
    dessiner();
  });
  selStatut.addEventListener("change", () => {
    INT.statut = selStatut.value;
    dessiner();
  });
  fiche.append(
    entetePage(
      "Interventions",
      recherche,
      selStatut,
      h("button", { class: "btn principal", onclick: () => nouveauProbleme(liste).catch(erreur) }, "+ Nouveau problème"),
      h(
        "button",
        {
          class: "btn",
          title: "Rapport imprimable (PDF) des problèmes affichés : chronologie des contacts et des passages",
          onclick: () => rapportInterventions(visibles().map(p => p.id)),
        },
        "Rapport PDF…"
      ),
      h("span", { class: "espace" }),
      nb
    ),
    corps
  );
  dessiner();
}

/* ---------- nouveau problème ---------- */
async function nouveauProbleme(liste, clientIdDefaut) {
  const [clients, existants, tousContacts] = await Promise.all([
    api("GET", "/api/clients"),
    liste ? null : api("GET", "/api/interventions"),
    api("GET", "/api/interventions/contacts"),
  ]);
  liste = liste || existants;
  let clientId = clientIdDefaut || null;
  const nomDe = c => nom_client_js(c) + (c.ville ? " (" + c.ville + ")" : "");
  // on peut taper un client, ou directement un contact de sa fiche (« Résidence Les Lilas ») : client et contact sont choisis
  const champC = h("input", { type: "text", autocomplete: "off", placeholder: "Client ou contact (résidence…) — facultatif" });
  const entrees = [
    ...clients.map(c => ({ lib: nomDe(c), clientId: c.id })),
    ...tousContacts.map(k => ({ lib: k.client_nom + " — " + intLibContact(k), clientId: k.client_id, contactNom: k.nom })),
  ];
  const installation = h("input", { type: "text", list: "int-installations", placeholder: "ex. Interphone résidence Les Lilas, Portail" });
  const datalist = h("datalist", { id: "int-installations" });
  const titre = h("input", { type: "text", placeholder: "ex. Le portail ne se ferme pas, platine muette…" });
  const adr = h("textarea", { rows: 2 });
  // contact de la fiche client (une résidence d'une agence, un interlocuteur) : son adresse devient celle du problème
  let contacts = [],
    adrAuto = true; // (adresse remplie par le logiciel, pas tapée : on peut la remplacer)
  const selContact = h("select", {});
  const blocContact = h("label", { class: "champ cache" }, h("span", {}, "Contact (résidence, interlocuteur…)"), selContact);
  const contactChoisi = () => contacts[selContact.value] || null;
  const poserAdresse = texte => {
    if (adrAuto || !adr.value.trim()) {
      adr.value = texte;
      adrAuto = true;
    }
  };
  adr.addEventListener("input", () => (adrAuto = false));
  const chargerContacts = async id => {
    contacts = id ? ((await api("GET", "/api/clients/" + id)).contacts || []).filter(k => k.nom) : [];
    selContact.replaceChildren(h("option", { value: "" }, "— aucun —"), ...contacts.map((k, i) => h("option", { value: i }, intLibContact(k))));
    blocContact.classList.toggle("cache", !contacts.length);
  };
  const deja = h("div", { class: "aide" });
  const majDeja = () => {
    const inst = installation.value.trim().toLowerCase(),
      k = contactChoisi();
    const m = liste.filter(
      p =>
        clientId &&
        p.client_id === clientId &&
        (!k || (p.contact_nom || "") === k.nom) &&
        inst &&
        (p.installation || "").trim().toLowerCase() === inst
    );
    deja.replaceChildren(
      ...(m.length
        ? [
            "Déjà suivi sur cette installation : ",
            ...m.flatMap(p => [
              h(
                "a",
                {
                  href: "#",
                  onclick: e => {
                    e.preventDefault();
                    fermerModale();
                    aller("interventions", { id: p.id });
                  },
                },
                `« ${p.titre} » (${intResume(p)})`
              ),
              " ",
            ]),
            "— c'est peut-être le même problème : ouvrez-le et ajoutez un contact.",
          ]
        : [])
    );
  };
  const choisirClient = async (id, contactNom) => {
    clientId = id;
    const c = clients.find(x => x.id === id);
    datalist.replaceChildren(
      ...[...new Set(liste.filter(p => p.client_id === id && p.installation).map(p => p.installation))].map(v => h("option", { value: v }))
    );
    await chargerContacts(id);
    const i = contactNom ? contacts.findIndex(k => k.nom === contactNom) : -1;
    if (i >= 0) selContact.value = i;
    const k = contactChoisi();
    poserAdresse((k && intAdresseClient(k)) || (c ? intAdresseClient(c) : ""));
    majDeja();
  };
  selContact.addEventListener("change", () => {
    const k = contactChoisi(),
      c = clients.find(x => x.id === clientId);
    poserAdresse((k && intAdresseClient(k)) || (c ? intAdresseClient(c) : ""));
    majDeja();
  });
  const listeC = listeSousChamp(
    champC,
    () => {
      const q = sansAccents(champC.value.trim().toLowerCase());
      return entrees
        .filter(x => !q || sansAccents(x.lib.toLowerCase()).includes(q))
        .map(x => x.lib)
        .slice(0, 60);
    },
    v => {
      const en = entrees.find(x => x.lib === v),
        c = en && clients.find(x => x.id === en.clientId);
      champC.value = c ? nomDe(c) : v;
      choisirClient(en ? en.clientId : null, en && en.contactNom).catch(erreur);
    }
  );
  champC.addEventListener("change", () => {
    if (!champC.value.trim()) choisirClient(null).catch(erreur);
  });
  installation.addEventListener("input", majDeja);
  const c0 = clients.find(x => x.id === clientId);
  if (c0) {
    champC.value = nomDe(c0);
    choisirClient(clientId).catch(erreur);
  }
  ouvrirModale(
    "Nouveau problème",
    h(
      "div",
      { class: "pile" },
      h("label", { class: "champ" }, h("span", {}, "Client"), h("div", { style: "position:relative" }, champC, listeC)),
      blocContact,
      h("label", { class: "champ" }, h("span", {}, "Installation"), installation, datalist),
      deja,
      h("label", { class: "champ" }, h("span", {}, "Problème"), titre),
      h("label", { class: "champ" }, h("span", {}, "Adresse"), adr)
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const p = await api("POST", "/api/interventions", {
                client_id: clientId,
                contact_nom: contactChoisi() ? contactChoisi().nom : "",
                installation: installation.value,
                titre: titre.value,
                adresse: adr.value,
              });
              fermerModale();
              await aller("interventions", { id: p.id });
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Créer"
      ),
    ],
    { largeur: "min(620px, 94vw)" }
  );
  champC.focus();
}

/* ---------- fiche d'un problème ---------- */
async function ouvrirProbleme(zone, id) {
  const p = await api("GET", "/api/interventions/" + id);
  const [clients, cl] = await Promise.all([api("GET", "/api/clients"), p.client_id ? api("GET", "/api/clients/" + p.client_id) : null]);
  const contacts = ((cl && cl.contacts) || []).filter(k => k.nom);
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  const enregistrer = async champs => {
    try {
      Object.assign(p, await api("PUT", "/api/interventions/" + id, champs), { evenements: p.evenements });
      etatEnregistrement("Enregistré");
    } catch (e) {
      erreur(e);
    }
  };
  const champ = (cle, libelle, el) => {
    el.value = p[cle] || "";
    el.addEventListener("change", () => enregistrer({ [cle]: el.value }));
    return h("label", { class: "champ" }, h("span", {}, libelle), el);
  };
  const selStatut = h("select", {}, ...INT_STATUTS.map(([v, l]) => h("option", { value: v }, l)));
  const clientTxt = h("b", {}, p.client_nom || "— aucun client —");
  const ligneClient = h(
    "div",
    { class: "champ" },
    h("span", {}, "Client"),
    h(
      "div",
      { style: "display:flex;gap:8px;align-items:center" },
      clientTxt,
      h(
        "button",
        { class: "btn petit", onclick: () => changerClient() },
        "Changer…"
      )
    )
  );
  // contact de la fiche client (résidence, interlocuteur) : choisi dans la liste de ses contacts ; l'adresse suit
  const selContact = h(
    "select",
    {},
    h("option", { value: "" }, "— aucun —"),
    ...(p.contact_nom && !contacts.some(k => k.nom === p.contact_nom)
      ? [h("option", { value: p.contact_nom }, p.contact_nom + " (n'est plus dans la fiche client)")]
      : []),
    ...contacts.map(k => h("option", { value: k.nom }, intLibContact(k)))
  );
  selContact.value = p.contact_nom || "";
  const infoContact = h("span", { class: "sous" });
  const majInfoContact = () => {
    const k = contacts.find(x => x.nom === p.contact_nom);
    infoContact.textContent = k ? [k.fonction, k.telephone, k.portable, k.email].filter(Boolean).join(" · ") : "";
  };
  selContact.addEventListener("change", async () => {
    const ancien = contacts.find(x => x.nom === p.contact_nom),
      k = contacts.find(x => x.nom === selContact.value);
    const adrClient = cl ? intAdresseClient(cl) : "";
    const champs = { contact_nom: selContact.value };
    // (l'adresse suit le contact, sauf si elle a été écrite à la main)
    if (!adr.value.trim() || adr.value.trim() === ((ancien && intAdresseClient(ancien)) || adrClient)) {
      champs.adresse = (k && intAdresseClient(k)) || adrClient;
      adr.value = champs.adresse;
    }
    await enregistrer(champs);
    majInfoContact();
  });
  const ligneContact =
    p.client_id && (contacts.length || p.contact_nom)
      ? h(
          "div",
          { class: "champ" },
          h("span", {}, "Contact"),
          h("div", { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" }, selContact, infoContact)
        )
      : null;
  function changerClient() {
    const nomDe = c => nom_client_js(c) + (c.ville ? " (" + c.ville + ")" : "");
    const champC = h("input", { type: "text", autocomplete: "off", placeholder: "Tapez le nom du client…" });
    let choisi = p.client_id || null;
    const c0 = clients.find(x => x.id === choisi);
    if (c0) champC.value = nomDe(c0);
    const listeC = listeSousChamp(
      champC,
      () =>
        clients
          .map(nomDe)
          .filter(n => !champC.value.trim() || n.toLowerCase().includes(champC.value.trim().toLowerCase()))
          .slice(0, 60),
      v => {
        champC.value = v;
        const c = clients.find(x => nomDe(x) === v);
        choisi = c ? c.id : null;
      }
    );
    champC.addEventListener("change", () => {
      if (!champC.value.trim()) choisi = null;
    });
    ouvrirModale(
      "Client du problème",
      // (hauteur réservée : la liste déroulante des clients ne doit pas être coupée par la fenêtre)
      h("div", { class: "pile", style: "min-height:19em" }, h("div", { style: "position:relative" }, champC, listeC)),
      [
        h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
        h(
          "button",
          {
            class: "btn principal",
            onclick: async () => {
              fermerModale();
              await enregistrer({ client_id: choisi });
              aller("interventions", { id });
            },
          },
          "Enregistrer"
        ),
      ],
      { largeur: "min(520px, 94vw)" }
    );
  }
  selStatut.value = p.statut;
  selStatut.addEventListener("change", () => enregistrer({ statut: selStatut.value }));
  const adr = h("textarea", { rows: 2 });
  const notes = h("textarea", { rows: 2, placeholder: "Notes sur ce problème (accès, code, particularité de l'installation…)" });
  const chrono = h("div", {});
  const dessiner = () => {
    chrono.replaceChildren(
      p.evenements.length
        ? h(
            "table",
            { class: "resultats" },
            h("thead", {}, h("tr", {}, ["Date", "", "Ce qui s'est passé", "Matériel", "Durée", "Trajet", "Facturation", ""].map(t => h("th", {}, t)))),
            h(
              "tbody",
              {},
              p.evenements.map(e => {
                const contact = e.genre === "contact";
                const texte = [
                  e.indication_client ? [h("b", {}, "Indication client :"), " " + e.indication_client] : null,
                  e.description ? (contact ? [e.description] : [h("b", {}, "Observations :"), " " + e.description]) : null,
                  e.cause ? [h("b", {}, "Cause :"), " " + e.cause] : null,
                  e.action ? [h("b", {}, "Fait :"), " " + e.action] : null,
                ]
                  .filter(Boolean)
                  .flatMap((x, i) => (i ? ["\n", ...x] : x));
                return h(
                  "tr",
                  {},
                  h("td", { style: "white-space:nowrap" }, dateFr(e.date)),
                  h("td", { style: "white-space:nowrap" }, contact ? "📞 " + (e.canal || "Demande") : "🔧 Passage"),
                  h("td", { style: "white-space:pre-wrap" }, texte),
                  h("td", { style: "white-space:pre-wrap" }, e.materiel || ""),
                  h("td", { style: "white-space:nowrap" }, e.duree_h ? formatHeures(e.duree_h) : ""),
                  h("td", { style: "white-space:nowrap" }, e.trajet_h ? formatHeures(e.trajet_h) : ""),
                  h(
                    "td",
                    {},
                    contact ? "" : (INT_FACTURATIONS.find(f => f[0] === e.facturation) || INT_FACTURATIONS[0])[1],
                    e.document_numero ? h("div", { class: "sous" }, e.document_numero) : null
                  ),
                  h(
                    "td",
                    { style: "white-space:nowrap" },
                    h("button", { class: "btn petit", title: "Modifier", onclick: () => fenetreEvenement(p, e, recharger) }, "✏️"),
                    " ",
                    h(
                      "button",
                      {
                        class: "btn petit",
                        title: "Supprimer",
                        onclick: async () => {
                          if (!(await demanderOui("Supprimer cet événement ?"))) return;
                          Object.assign(p, await api("DELETE", "/api/interventions/evenements/" + e.id));
                          recharger();
                        },
                      },
                      "🗑"
                    )
                  )
                );
              })
            )
          )
        : h("p", { class: "aide" }, "Rien pour l'instant : « + Demande du client » quand il appelle ou écrit, « + Passage » quand vous intervenez.")
    );
    resume.textContent = [
      intResume(p),
      intTemps(p),
      p.sans_facture ? p.sans_facture + " sans facturation (garantie ou offert)" : "",
    ]
      .filter(Boolean)
      .join(" · ");
  };
  const recharger = () => dessiner();
  const resume = h("p", { class: "sous" });
  fiche.append(
    entetePage(
      h("span", {}, "Problème"),
      h("button", { class: "btn", onclick: () => aller("interventions") }, "← Liste"),
      h("button", { class: "btn principal", onclick: () => fenetreEvenement(p, { genre: "contact" }, recharger) }, "+ Demande du client"),
      h("button", { class: "btn principal", onclick: () => fenetreEvenement(p, { genre: "passage" }, recharger) }, "+ Passage"),
      // l'état (À traiter, À surveiller, Résolu) : avec les autres boutons, en haut
      h("label", { class: "sous", style: "display:inline-flex;align-items:center;gap:6px", title: "État du problème" }, "État", selStatut),
      h("button", { class: "btn", onclick: () => rapportInterventions([id]) }, "Rapport PDF…"),
      h(
        "button",
        {
          class: "btn",
          onclick: async () => {
            if (!(await demanderOui("Supprimer ce problème et toute sa chronologie ?"))) return;
            await api("DELETE", "/api/interventions/" + id);
            aller("interventions");
          },
        },
        "Supprimer"
      )
    ),
    h(
      "div",
      { class: "pile" },
      champ("titre", "Problème", h("input", { type: "text" })),
      champ("installation", "Installation", h("input", { type: "text", placeholder: "ex. Interphone résidence Les Lilas, Portail" })),
      ligneClient,
      ligneContact,
      champ("adresse", "Adresse", adr),
      champ("notes", "Notes", notes)
    ),
    h("h3", {}, "Chronologie"),
    resume,
    chrono
  );
  dessiner();
  majInfoContact();
}

/* ---------- ajouter / modifier une demande du client ou un passage ---------- */
async function fenetreEvenement(p, e0, apres) {
  const e = Object.assign({ genre: "passage", date: new Date().toISOString().slice(0, 10), canal: "Appel", facturation: "" }, e0);
  const nouveau = !e.id;
  // devis et factures du client (pour relier le passage à un document, et reprendre son matériel)
  let docs = [];
  if (p.client_id) {
    const [f, d] = await Promise.all([api("GET", "/api/documents?type=factures"), api("GET", "/api/documents?type=devis")]);
    // (une facture, hors avoir, fait passer le passage en « Facturé » ; un devis, non)
    docs = [...f.map(x => Object.assign({}, x, { estFacture: x.type !== "avoir" })), ...d].filter(x => x.client_id === p.client_id);
  }
  const selGenre = h("select", {}, h("option", { value: "contact" }, "Demande du client (appel, SMS, mail)"), h("option", { value: "passage" }, "Passage (intervention)"));
  selGenre.value = e.genre;
  const date = h("input", { type: "date", value: e.date });
  const canal = h("select", {}, ...INT_CANAUX.map(c => h("option", { value: c }, c)));
  canal.value = INT_CANAUX.includes(e.canal) ? e.canal : "Appel";
  const description = h("textarea", { rows: 3 }, e.description || "");
  const indication = h("textarea", { rows: 2, placeholder: "ce que le client a indiqué" }, e.indication_client || "");
  const cause = h("textarea", { rows: 2 }, e.cause || "");
  const action = h("textarea", { rows: 2 }, e.action || "");
  const materiel = h("textarea", { rows: 3 }, e.materiel || "");
  // durée et trajet en heures et minutes, comme dans les devis et factures : 1h30, 1:30, 1,30 (= 1 h 30), 45min
  const champTemps = h_ => {
    const i = champHeures(h_ || "", () => {}, { placeholder: "ex. 1h30", style: "width:7em" });
    if (!h_) i.value = "";
    return i;
  };
  // même lieu à chaque passage : le trajet du premier passage est proposé pour les suivants (modifiable à la main)
  const trajetRepris = nouveau ? ((p.evenements || []).find(x => x.genre === "passage" && x.trajet_h > 0) || {}).trajet_h || 0 : 0;
  const duree = champTemps(e.duree_h);
  const trajet = champTemps(nouveau ? trajetRepris : e.trajet_h);
  if (trajetRepris) trajet.title = "Repris du premier passage : modifiable";
  const selFact = h("select", {}, ...INT_FACTURATIONS.map(([v, l]) => h("option", { value: v }, l)));
  selFact.value = e.facturation || "";
  const selDoc = h(
    "select",
    {},
    h("option", { value: "" }, p.client_id ? "— aucun —" : "— rattachez d'abord un client au problème —"),
    ...docs.map(d => h("option", { value: d.id }, [d.numero, d.objet, dateFr(d.date_doc)].filter(Boolean).join(" · ")))
  );
  selDoc.value = docs.some(d => d.id === e.document_id) ? e.document_id : "";
  // choisir une facture met la facturation sur « Facturé » (si elle était « À voir ») ; la retirer la remet comme avant
  let factureAuto = false;
  selFact.addEventListener("change", () => (factureAuto = false));
  selDoc.addEventListener("change", () => {
    const d = docs.find(x => String(x.id) === selDoc.value);
    if (d && d.estFacture) {
      if (selFact.value === "") {
        selFact.value = "facture";
        factureAuto = true;
      }
    } else if (factureAuto && selFact.value === "facture") {
      selFact.value = "";
      factureAuto = false;
    }
  });
  const reprendre = h(
    "button",
    {
      class: "btn petit",
      type: "button",
      title: "Ajoute au matériel les lignes du devis ou de la facture choisi",
      onclick: async () => {
        if (!selDoc.value) return toast("Choisissez d'abord le devis ou la facture.", true);
        try {
          const d = await api("GET", "/api/documents/" + selDoc.value);
          const l = (d.lignes || [])
            .filter(x => (x.type === "ligne" || x.type === "tache") && !x.option && (x.designation || "").trim())
            .map(x => `${versChamp(x.quantite)}${x.unite ? " " + x.unite : ""} ${x.designation.trim()}`);
          if (!l.length) return toast("Ce document n'a pas de ligne à reprendre.", true);
          materiel.value = [materiel.value.trim(), ...l].filter(Boolean).join("\n");
        } catch (err) {
          erreur(err);
        }
      },
    },
    "↧ Reprendre les lignes du document"
  );
  const champ = (libelle, ...el) => h("label", { class: "champ" }, h("span", {}, libelle), ...el);
  const blocContact = h("div", { class: "pile" }, champ("Moyen", canal));
  const blocIndication = h("div", { class: "pile" }, champ("Indication client", indication)); // (passage, avant le constaté)
  const blocPassage = h(
    "div",
    { class: "pile" },
    champ("Cause trouvée", cause),
    champ("Ce qui a été fait", action),
    champ("Matériel posé ou changé", materiel, reprendre),
    h(
      "div",
      { style: "display:flex;gap:16px;flex-wrap:wrap" },
      champ("Durée sur place (h)", duree),
      champ(trajetRepris ? "Trajet (h) · repris du 1er passage" : "Trajet (h)", trajet),
      champ("Facturation", selFact)
    ),
    champ("Devis ou facture lié (facultatif)", selDoc)
  );
  const majGenre = () => {
    blocContact.classList.toggle("cache", selGenre.value !== "contact");
    blocIndication.classList.toggle("cache", selGenre.value !== "passage");
    blocPassage.classList.toggle("cache", selGenre.value !== "passage");
    libDescription.textContent = selGenre.value === "contact" ? "Ce que demande le client" : "Constaté sur place";
  };
  const libDescription = h("span", {});
  selGenre.addEventListener("change", majGenre);
  ouvrirModale(
    nouveau ? "Nouvel événement" : "Modifier l'événement",
    h(
      "div",
      { class: "pile" },
      h("div", { style: "display:flex;gap:16px;flex-wrap:wrap" }, champ("Type", selGenre), champ("Date", date)),
      blocContact,
      blocIndication,
      h("label", { class: "champ" }, libDescription, description),
      blocPassage
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            const passage = selGenre.value === "passage";
            const dh = lireHeures(duree.value),
              th = lireHeures(trajet.value);
            if (passage && (dh === null || th === null))
              return toast("Durée ou trajet non reconnu : écrivez par exemple 1h30, 1:30 ou 45min.", true);
            const corps = {
              genre: selGenre.value,
              date: date.value,
              description: description.value,
              indication_client: passage ? indication.value : "",
              canal: passage ? "" : canal.value,
              cause: passage ? cause.value : "",
              action: passage ? action.value : "",
              materiel: passage ? materiel.value : "",
              duree_h: passage ? dh : 0,
              trajet_h: passage ? th : 0,
              facturation: passage ? selFact.value : "",
              document_id: passage && selDoc.value ? Number(selDoc.value) : null,
            };
            try {
              const r = nouveau
                ? await api("POST", "/api/interventions/" + p.id + "/evenements", corps)
                : await api("PUT", "/api/interventions/evenements/" + e.id, corps);
              Object.assign(p, r);
              fermerModale();
              if (apres) apres();
            } catch (err) {
              erreur(err);
            }
          },
        },
        "Enregistrer"
      ),
    ],
    { largeur: "min(680px, 94vw)" }
  );
  majGenre();
}

/* ---------- rapport imprimable (PDF) : chronologie des problèmes choisis, groupés par client ---------- */
const INT_CLE_DUREES = "dfartisan_interventions_rapport_durees";
function rapportInterventions(ids) {
  if (!ids.length) return toast("Aucun problème à mettre dans le rapport.", true);
  let avec = true; // (dernier choix retenu)
  try {
    avec = localStorage.getItem(INT_CLE_DUREES) !== "0";
  } catch (_) {}
  const cb = h("input", { type: "checkbox" });
  cb.checked = avec;
  ouvrirModale(
    "Rapport des interventions",
    h(
      "div",
      { class: "pile" },
      h("p", { class: "sous" }, ids.length + " problème(s) dans le rapport."),
      h("label", { class: "case large" }, cb, "Afficher les durées (temps passé sur place et trajets)"),
      h("p", { class: "aide" }, "Décochez pour un rapport sans les colonnes d'heures ni de trajets (par exemple pour le remettre au client).")
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: () => {
            try {
              localStorage.setItem(INT_CLE_DUREES, cb.checked ? "1" : "0");
            } catch (_) {}
            fermerModale();
            // (la fenêtre est ouverte tout de suite, dans le clic : sinon le navigateur peut la bloquer)
            const w = window.open("", "_blank");
            if (!w) return toast("Autorisez les fenêtres surgissantes pour imprimer.", true);
            construireRapport(ids, cb.checked, w).catch(err => {
              w.close();
              erreur(err);
            });
          },
        },
        "Imprimer / PDF"
      ),
    ],
    { largeur: "min(480px, 94vw)" }
  );
}
async function construireRapport(ids, avecDurees, w) {
  const problemes = await Promise.all(ids.map(i => api("GET", "/api/interventions/" + i)));
  const E2 = PARAMS.entreprise || {};
  const e = echapperHtml;
  const br = t => e(t || "").replace(/\r?\n/g, "<br>"); // (les retours à la ligne saisis dans les champs sont gardés)
  const parClient = new Map();
  for (const p of problemes) {
    const k = p.client_id || 0;
    if (!parClient.has(k)) parClient.set(k, []);
    parClient.get(k).push(p);
  }
  const blocs = [...parClient.values()].map(
    liste => `<h2>${e(liste[0].client_nom || "(sans client)")}</h2>${liste
      .sort(
        (a, b) =>
          (a.contact_nom || "").localeCompare(b.contact_nom || "", "fr", { sensitivity: "base", numeric: true }) ||
          (a.titre || "").localeCompare(b.titre || "", "fr", { sensitivity: "base", numeric: true })
      )
      .map(
        (p, i, l) => `${
          p.contact_nom && (i === 0 || l[i - 1].contact_nom !== p.contact_nom)
            ? `<h4>${e(p.contact_nom)}${e([p.contact_fonction, p.contact_tel].filter(Boolean).map(x => " · " + x).join(""))}</h4>`
            : ""
        }<div class="probleme"><h3>${e(p.titre || "Problème")}${p.installation ? " — " + e(p.installation) : ""}
        <span class="etat" style="background:${intStatut(p.statut)[2]}">${e(intStatut(p.statut)[1])}</span></h3>
        ${p.adresse ? `<p class="adr">${e(p.adresse).replace(/\n/g, ", ")}</p>` : ""}
        <p class="resume">${e(
          [intResume(p), avecDurees ? intTemps(p) : "", p.sans_facture ? p.sans_facture + " sans facturation" : ""]
            .filter(Boolean)
            .join(" · ")
        )}</p>
        ${p.notes ? `<p class="notes">${br(p.notes)}</p>` : ""}
        <table><thead><tr><th>Date</th><th></th><th>Ce qui s'est passé</th><th>Matériel</th>${avecDurees ? "<th>Durée</th><th>Trajet</th>" : ""}<th>Facturation</th></tr></thead><tbody>
        ${p.evenements
          .map(
            ev => `<tr><td>${e(dateFr(ev.date))}</td><td>${ev.genre === "contact" ? "Demande (" + e(ev.canal || "") + ")" : "Passage"}</td>
          <td>${[ev.indication_client ? "<b>Indication client :</b> " + br(ev.indication_client) : "", ev.description ? (ev.genre === "passage" ? "<b>Observations :</b> " : "") + br(ev.description) : "", ev.cause ? "<b>Cause :</b> " + br(ev.cause) : "", ev.action ? "<b>Fait :</b> " + br(ev.action) : ""]
            .filter(Boolean)
            .join("<br>")}</td>
          <td>${br(ev.materiel)}</td>${
            avecDurees
              ? `<td>${ev.duree_h ? e(formatHeures(ev.duree_h)) : ""}</td><td>${ev.trajet_h ? e(formatHeures(ev.trajet_h)) : ""}</td>`
              : ""
          }
          <td>${ev.genre === "passage" ? e((INT_FACTURATIONS.find(f => f[0] === ev.facturation) || INT_FACTURATIONS[0])[1]) : ""}${
            ev.document_numero ? "<br>" + e(ev.document_numero) : ""
          }</td></tr>`
          )
          .join("")}
        </tbody></table></div>`
      )
      .join("")}`
  );
  w.document.open();
  w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>Suivi des interventions</title><style>
    @page { size: A4; margin: 14mm; }
    html, body { margin: 0; font-family: Arial, sans-serif; font-size: 12px; color: #111; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
    .entete { display: flex; justify-content: space-between; border-bottom: 2px solid #333; padding-bottom: 6px; margin-bottom: 10px; }
    h1 { font-size: 18px; margin: 0; } h2 { font-size: 15px; margin: 16px 0 4px; border-bottom: 1px solid #999; }
    h4 { font-size: 13px; margin: 12px 0 0; color: #333; } h3 { font-size: 13px; margin: 6px 0 2px; } .etat { color: #fff; font-size: 10px; padding: 1px 7px; border-radius: 9px; margin-left: 8px; font-weight: normal; }
    .adr, .resume, .notes { margin: 1px 0; color: #444; } .notes { font-style: italic; }
    .probleme { page-break-inside: avoid; break-inside: avoid-page; margin-bottom: 8px; }
    table { width: 100%; border-collapse: collapse; margin-top: 4px; } th, td { border: 1px solid #999; padding: 3px 5px; text-align: left; vertical-align: top; }
    th { background: #eee; } @media screen { body { max-width: 190mm; margin: 10px auto; } }
  </style></head><body>
    <div class="entete"><div><h1>Suivi des interventions</h1>${new Date().toLocaleDateString("fr-FR")}</div>
    <div style="text-align:right"><b>${e(E2.nom_commercial || "")}</b><br>${e([E2.telephone, E2.email].filter(Boolean).join(" · "))}</div></div>
    ${blocs.join("")}
    <script>setTimeout(() => window.print(), 400);<\/script></body></html>`);
  w.document.close();
}
