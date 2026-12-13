/* =====================================================================
   PROFILS : plusieurs entreprises (une base chacune) et un profil d'essai aux données fictives
   ===================================================================== */
let PROFIL_ACTIF = null;
async function majProfil() {
  const zone = $("#profil");
  if (!zone) return;
  let P;
  try {
    P = await api("GET", "/api/profils");
  } catch (e) {
    return;
  }
  const actif = P.profils.find(x => x.actif) || P.profils[0];
  PROFIL_ACTIF = actif.id;
  document.body.classList.toggle("profil-essai", !!actif.essai);
  zone.replaceChildren();
  if (P.profils.length < 2 && !actif.essai) return; // un seul profil : rien à afficher
  zone.append(
    h(
      "button",
      {
        class: "bouton-profil" + (actif.essai ? " essai" : ""),
        title: "Changer de profil (entreprise)",
        onclick: e => menuProfils(e.currentTarget, P),
      },
      actif.essai ? "🧪 PROFIL D'ESSAI" : actif.nom,
      h("span", { class: "fleche" }, " ▴")
    )
  );
}
function menuProfils(bouton, P) {
  const r = bouton.getBoundingClientRect();
  ouvrirMenuContextuel(r.left, r.top - 8, [
    { titre: "Profils" },
    ...P.profils.map(x => ({
      libelle: (x.actif ? "✓ " : "") + (x.essai ? "🧪 " : "") + x.nom,
      desactive: x.actif,
      action: () => changerProfil(x.id),
    })),
    "-",
    {
      libelle: "Gérer les profils…",
      action: async () => {
        REGLAGES_ONGLET = "general";
        await aller("reglages");
        setTimeout(() => {
          const t = $("#reglages-profils");
          if (t) t.scrollIntoView({ block: "start" });
        }, 100);
      },
    },
  ]);
}
async function changerProfil(id) {
  if (avantDeQuitter) {
    const ok = await avantDeQuitter();
    if (ok === false) return;
    avantDeQuitter = null;
  }
  try {
    await api("POST", "/api/profils/activer", { id });
    DV.sale = false;
    location.reload();
  } catch (e) {
    erreur(e);
  }
}
/** Paramètres > Général : la liste des profils */
function blocProfils() {
  const zone = h("div", { class: "encadre", id: "reglages-profils" });
  const dessiner = async () => {
    const P = await api("GET", "/api/profils");
    const essai = P.profils.find(x => x.essai);
    zone.replaceChildren(
      h(
        "p",
        { style: "margin-top:0" },
        "Chaque profil a ses propres données (coordonnées, catalogue, clients, devis, factures, numérotation, sauvegardes). Le profil d'essai contient des données fictives pour tout essayer, y compris valider des factures et faire des PDF Factur-X ; tout y est imprimé avec « ESSAI » en travers."
      ),
      h(
        "table",
        { class: "resultats" },
        h(
          "tbody",
          {},
          P.profils.map(x =>
            h(
              "tr",
              {},
              h(
                "td",
                {},
                x.essai ? "🧪 " : "",
                h("b", {}, x.nom),
                x.actif ? h("span", { class: "puce accepte", style: "margin-left:8px" }, "ouvert") : null,
                x.id === "principal" ? h("span", { class: "sous" }, "  (profil principal)") : null
              ),
              h(
                "td",
                { style: "text-align:right;white-space:nowrap" },
                x.actif ? null : h("button", { class: "btn petit principal", onclick: () => changerProfil(x.id) }, "Ouvrir"),
                " ",
                x.essai
                  ? null
                  : h(
                      "button",
                      {
                        class: "btn petit",
                        onclick: async () => {
                          const nom = prompt("Nom du profil :", x.nom);
                          if (nom === null) return;
                          try {
                            await api("POST", "/api/profils/renommer", { id: x.id, nom });
                            dessiner();
                            majProfil();
                          } catch (er) {
                            erreur(er);
                          }
                        },
                      },
                      "Renommer"
                    ),
                " ",
                x.id === "principal" || x.actif
                  ? null
                  : h(
                      "button",
                      {
                        class: "btn petit danger",
                        onclick: async () => {
                          if (
                            !confirm(
                              `Retirer le profil « ${x.nom} » de la liste ?\n\nSes données ne sont pas effacées : son dossier est gardé (renommé) dans le dossier « donnees\\profils ».`
                            )
                          )
                            return;
                          try {
                            await api("POST", "/api/profils/supprimer", { id: x.id });
                            dessiner();
                            majProfil();
                          } catch (er) {
                            erreur(er);
                          }
                        },
                      },
                      "Retirer"
                    )
              )
            )
          )
        )
      ),
      h(
        "div",
        { style: "margin-top:10px;display:flex;gap:8px;flex-wrap:wrap" },
        h("button", { class: "btn", onclick: () => fenetreNouveauProfil(dessiner) }, "+ Nouvelle entreprise…"),
        essai
          ? h(
              "button",
              {
                class: "btn",
                title: "Remet les données fictives de départ (vos essais sont effacés)",
                onclick: async e => {
                  if (!confirm("Remettre le profil d'essai à neuf ? Ce que vous y avez fait est effacé (données fictives seulement)."))
                    return;
                  e.currentTarget.disabled = true;
                  try {
                    await api("POST", "/api/profils/essai/recreer");
                    toast("Profil d'essai remis à neuf");
                    if (PROFIL_ACTIF === essai.id) location.reload();
                    else dessiner();
                  } catch (er) {
                    erreur(er);
                  }
                  e.currentTarget.disabled = false;
                },
              },
              "↺ Recréer les données d'essai"
            )
          : h(
              "button",
              {
                class: "btn",
                onclick: async e => {
                  e.currentTarget.disabled = true;
                  try {
                    await api("POST", "/api/profils", { nom: "Essai", essai: true });
                    toast("Profil d'essai créé");
                    dessiner();
                    majProfil();
                  } catch (er) {
                    erreur(er);
                  }
                  e.currentTarget.disabled = false;
                },
              },
              "🧪 Créer le profil d'essai"
            )
      )
    );
  };
  dessiner().catch(erreur);
  return zone;
}
function fenetreNouveauProfil(apres) {
  const nom = h("input", { type: "text", placeholder: "ex. nom de l'autre entreprise" });
  const cat = h("input", { type: "checkbox" });
  ouvrirModale(
    "Nouvelle entreprise",
    h(
      "div",
      { class: "pile" },
      h("label", { class: "champ" }, h("span", {}, "Nom du profil"), nom),
      h("label", { class: "case" }, cat, "Reprendre le catalogue du profil ouvert (articles, ouvrages, taux de main d'œuvre)"),
      h(
        "p",
        { class: "aide" },
        "Le nouveau profil part vide : coordonnées à remplir dans Paramètres, numéros de devis et de factures à 1 (modifiables)."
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
              const r = await api("POST", "/api/profils", { nom: nom.value, catalogue: cat.checked });
              fermerModale();
              toast("Profil créé");
              if (confirm("Ouvrir le nouveau profil maintenant ?")) changerProfil(r.nouveau);
              else {
                apres();
                majProfil();
              }
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Créer"
      ),
    ],
    { largeur: "min(520px, 94vw)" }
  );
  setTimeout(() => nom.focus(), 50);
}
// retour dans cette fenêtre après un changement de profil fait ailleurs (autre onglet) : on recharge
window.addEventListener("focus", async () => {
  if (!PROFIL_ACTIF) return;
  try {
    const r = await api("GET", "/api/sante");
    if (r.profil && r.profil !== PROFIL_ACTIF && !DV.sale) location.reload();
  } catch (e) {
    /* */
  }
});

const SECTIONS = {
  devis: sectionDevis,
  factures: sectionFactures,
  clients: sectionClients,
  catalogue: sectionCatalogue,
  reglages: sectionReglages,
  suivi: (z, a) => sectionSuivi(z, a),
  chantiers: z => sectionChantiers(z),
  plans: (z, a) => sectionPlans(z, a),
  eclairage: (z, a) => sectionEclairage(z, a),
  etiquettes: (z, a) => sectionEtiquettes(z, a),
  schemas: (z, a) => sectionSchemas(z, a),
  interventions: (z, a) => sectionInterventions(z, a),
};
(async () => {
  try {
    await chargerParams();
    await aller("devis");
    verifierMiseAJour();
    majProfil();
  } catch (e) {
    erreur(e);
  }
})();
