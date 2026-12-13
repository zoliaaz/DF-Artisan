/* ---------------- démarrage ---------------- */
/* =====================================================================
   FACTURES (v0.7) : facture d'un devis, facture d'acompte, facture sans devis, avoir.
   Même fiche que les devis (Client et conclusion, Étude). Une facture reçoit son numéro
   quand on la valide ; ensuite elle ne se modifie plus (on la corrige par un avoir).
   ===================================================================== */
const estFact = d => !!d && (d.type === "facture" || d.type === "avoir");
const ETATS_FACTURE = {
  brouillon: "Brouillon",
  apayer: "Envoyée",
  partielle: "Payée en partie",
  retard: "En retard",
  payee: "Payée",
  avoir: "Avoir",
  annulee: "Annulée (avoir)",
  emise: "Émise",
};
const NATURES = [
  ["services", "Prestation de services"],
  ["biens", "Livraison de biens"],
  ["mixte", "Opération mixte (biens et services)"],
];
const MODES_REGLEMENT = [
  ["virement", "Virement"],
  ["cheque", "Chèque"],
  ["especes", "Espèces"],
  ["carte", "Carte bancaire"],
  ["autre", "Autre"],
];
const aujourdhui = () => {
  const t = new Date();
  return t.getFullYear() + "-" + String(t.getMonth() + 1).padStart(2, "0") + "-" + String(t.getDate()).padStart(2, "0");
};
/** « Facture FAC222 », « Facture d'acompte (brouillon) », « Avoir AV1 » */
/** accord : « émise » (facture) ou « émis » (avoir) */
const accordFact = (d, mot) => (d && d.type === "avoir" ? mot.replace(/e$/, "") : mot);
function libelleFact(d) {
  const genre =
    d.type === "avoir"
      ? "Avoir"
      : d.genre === "acompte"
        ? "Facture d'acompte"
        : d.genre === "situation"
          ? "Facture de situation"
          : "Facture";
  return genre + " " + (d.emise_le ? d.numero : "(brouillon)");
}
/** sorte de conclusion proposée : devis, facture, acompte ou avoir */
function typeConclusion(d) {
  return d.type === "avoir"
    ? "avoir"
    : d.type === "facture"
      ? d.genre === "acompte" || d.genre === "situation"
        ? d.genre
        : "facture"
      : "devis";
}
/** état affiché d'une facture : brouillon, à payer, en retard, payée… (d'après les règlements) */
function etatFacture(f) {
  if (!f.emise_le) return "brouillon";
  if (f.type === "avoir") return "avoir";
  if (Number(f.avoirs || 0) > 0 && Number(f.avoirs) >= Number(f.total_ttc || 0) - 0.004) return "annulee";
  const reste = Number(f.reste ?? Number(f.total_ttc || 0) - Number(f.paye || 0));
  if (reste <= 0.004) return "payee";
  if (f.date_echeance && f.date_echeance < aujourdhui()) return "retard";
  return Number(f.paye || 0) > 0 ? "partielle" : "apayer";
}

/** fiche d'une facture : devis d'origine (ou facture corrigée par l'avoir), règlements */
function lienOrigine(d) {
  const o = d.type === "avoir" ? d.facture_origine : d.devis_origine;
  const bouts = [];
  if (o)
    bouts.push(
      h(
        "button",
        {
          class: "btn petit toujours-actif",
          type: "button",
          title: "Ouvrir",
          onclick: () => aller(o.type === "devis" ? "devis" : "factures", o.id),
        },
        (o.type === "devis" ? "Devis d'origine : " : "Facture corrigée : ") + o.numero + " ↗"
      )
    );
  if (d.emise_le && d.type === "facture") {
    const etat = etatFacture(d);
    bouts.push(
      h("span", { class: "puce etat-fact " + etat }, ETATS_FACTURE[etat]),
      h("span", { class: "sous" }, `payé ${euros(d.paye || 0)} · reste ${euros(d.reste || 0)}`),
      h("button", { class: "btn petit toujours-actif", type: "button", onclick: () => fenetreReglements(d).catch(erreur) }, "Règlements…"),
      caseTamponPaye(d)
    );
  }
  if (d.emise_le && d.origine !== "batifree" && d.origine !== "import") {
    const pa = etatEnvoiPa(d);
    if (pa) bouts.push(pa);
  }
  return bouts.length ? h("div", { class: "ligne-origine" }, bouts) : null;
}

/** envoi à la plateforme agréée (Paramètres > Plateforme agréée) : état et bouton, sur une facture validée */
function apiPa() {
  return (PARAMS.facture || {}).envoi_pa_canal === "superpdp";
}
function apiAfnor() {
  return (PARAMS.facture || {}).envoi_pa_canal === "afnor";
}
function modeEnvoiPa() {
  const fp = PARAMS.facture || {};
  const pret = apiPa()
    ? (fp.superpdp_client_id || "").trim()
    : apiAfnor()
      ? (fp.afnor_url_flux || "").trim() && (fp.afnor_client_id || "").trim()
      : fp.envoi_pa_adresse;
  return ["manuel", "auto"].includes(fp.envoi_pa_mode) && pret ? fp.envoi_pa_mode : "";
}
const CHAMPS_PA = ["envoi_pa_etat", "envoi_pa_le", "envoi_pa_message", "envoi_pa_ref", "envoi_pa_statut", "envoi_pa_encaisse"];
function reprendrePa(d, x) {
  CHAMPS_PA.forEach(k => {
    d[k] = x[k];
  });
}
function etatEnvoiPa(d) {
  if (!modeEnvoiPa() && !d.envoi_pa_etat) return null;
  const zone = h("span", { class: "envoi-pa" });
  const dessiner = () => {
    const e = d.envoi_pa_etat;
    const bouton = modeEnvoiPa()
      ? h(
          "button",
          { class: "btn petit toujours-actif", type: "button", onclick: () => envoyerPa(d, () => dessiner()).catch(erreur) },
          e === "ok" || e === "erreur" ? "Renvoyer à la plateforme…" : "Envoyer à la plateforme…"
        )
      : null;
    zone.replaceChildren(
      e === "ok"
        ? h("span", { class: "puce envoi-ok", title: d.envoi_pa_message || "" }, "✓ Plateforme : envoyée le " + dateFr(d.envoi_pa_le))
        : e === "en_cours"
          ? h("span", { class: "puce envoi-cours" }, "⏳ Envoi à la plateforme…")
          : e === "erreur"
            ? h("span", { class: "puce envoi-erreur", title: d.envoi_pa_message || "" }, "⚠ Plateforme : non envoyée")
            : h("span", { class: "sous" }, "Plateforme : pas encore envoyée"),
      bouton,
      apiPa()
        ? h(
            "button",
            {
              class: "btn petit toujours-actif",
              type: "button",
              title: "Faire contrôler le PDF Factur-X par le validateur de SUPER PDP, sans envoyer la facture",
              onclick: () => controleSuperPdp(d).catch(erreur),
            },
            "Contrôler (SUPER PDP)"
          )
        : null
    );
    if (e === "erreur" && d.envoi_pa_message)
      zone.append(h("span", { class: "aide alerte", style: "margin-left:6px" }, d.envoi_pa_message));
    if (e === "ok" && d.envoi_pa_ref)
      zone.append(
        d.envoi_pa_statut
          ? h(
              "span",
              { class: d.envoi_pa_statut.startsWith("⚠") ? "aide alerte" : "sous", style: "margin-left:6px" },
              "Statut : " + d.envoi_pa_statut
            )
          : null,
        h(
          "button",
          {
            class: "btn petit toujours-actif",
            type: "button",
            title: "Demander à la plateforme où en est la facture (mise à disposition, approuvée, refusée, encaissée…)",
            onclick: async () => {
              try {
                reprendrePa(d, await api("POST", `/api/documents/${d.id}/statut-pa`));
                dessiner();
                toast("Statut : " + (d.envoi_pa_statut || "inconnu"));
              } catch (er) {
                erreur(er);
              }
            },
          },
          "⟳ Statut"
        ),
        apiPa() && d.type === "facture" && !d.envoi_pa_encaisse && d.reste !== null && d.reste !== undefined && d.reste <= 0.004
          ? h(
              "button",
              {
                class: "btn petit toujours-actif",
                type: "button",
                title:
                  "Signaler à SUPER PDP que la facture est encaissée (statut 212, déclaration des paiements). Normalement fait tout seul au dernier règlement.",
                onclick: async () => {
                  try {
                    reprendrePa(d, await api("POST", `/api/documents/${d.id}/encaissee-pa`));
                    dessiner();
                    toast("Encaissement signalé à SUPER PDP");
                  } catch (er) {
                    erreur(er);
                  }
                },
              },
              "Signaler encaissée"
            )
          : null
      );
  };
  dessiner();
  // envoi automatique en cours (juste après la validation) : on regarde où il en est
  if (d.envoi_pa_etat === "en_cours") {
    let n = 0;
    const suivre = async () => {
      if (!zone.isConnected || n++ > 40) return;
      try {
        const x = await api("GET", "/api/documents/" + d.id);
        reprendrePa(d, x);
      } catch (e) {
        return;
      }
      dessiner();
      if (d.envoi_pa_etat === "en_cours") setTimeout(suivre, 3000);
      else if (d.envoi_pa_etat === "ok") toast(`${d.numero} envoyée à la plateforme agréée`);
      else if (d.envoi_pa_etat === "erreur") toast(`${d.numero} : envoi à la plateforme impossible — ${d.envoi_pa_message || ""}`, true);
    };
    setTimeout(suivre, 3000);
  }
  return zone;
}
async function controleSuperPdp(d) {
  toast("Contrôle par SUPER PDP en cours…");
  const r = await api("POST", `/api/documents/${d.id}/controle-superpdp`);
  ouvrirModale(
    "Contrôle SUPER PDP — " + libelleFact(d),
    h(
      "div",
      {},
      h(
        "p",
        {},
        r.valide ? h("b", { style: "color:#1a7f37" }, "✓ Facture valide") : h("b", { style: "color:#b42318" }, "✗ Facture non valide"),
        ` · ${r.controles} règles contrôlées` + (r.niveau ? " · " + r.niveau : "")
      ),
      r.erreur ? h("p", { class: "aide alerte" }, r.erreur) : null,
      r.erreurs.length
        ? h(
            "table",
            { class: "resultats" },
            h(
              "tbody",
              {},
              r.erreurs.map(x =>
                h(
                  "tr",
                  {},
                  h("td", {}, x.message, x.endroit ? h("div", { class: "sous" }, x.endroit) : null),
                  h("td", { class: "sous" }, x.validateur)
                )
              )
            )
          )
        : null,
      h("p", { class: "aide" }, "Contrôle seul : la facture n'est pas envoyée. Copiez-moi les messages en cas d'erreur.")
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
    { largeur: "min(820px, 96vw)" }
  );
}
async function envoyerPa(d, apres) {
  const fp = PARAMS.facture || {};
  const deja = d.envoi_pa_etat === "ok";
  if (
    !confirm(
      `${deja ? "Renvoyer" : "Envoyer"} ${libelleFact(d)} (PDF Factur-X) à la plateforme agréée ?\n\n${apiPa() ? "SUPER PDP (par l'API)" : apiAfnor() ? "API AFNOR : " + (fp.afnor_url_flux || "") : fp.envoi_pa_adresse}` +
        (deja ? `\n\nElle a déjà été envoyée le ${dateFr(d.envoi_pa_le)}.` : "")
    )
  )
    return;
  d.envoi_pa_etat = "en_cours";
  if (apres) apres();
  toast("Envoi en cours…");
  try {
    const x = await api("POST", `/api/documents/${d.id}/envoyer-pa`);
    reprendrePa(d, x);
    toast(`${d.numero} envoyée à la plateforme agréée`);
  } catch (e) {
    const x = await api("GET", "/api/documents/" + d.id).catch(() => null);
    if (x) reprendrePa(d, x);
    erreur(e);
  }
  if (apres) apres();
  if (FA.majApres) FA.majApres();
}

/** cadre « Client et chantier » : onglets Client / Chantier (comme Batifree) ; l'onglet Chantier n'apparaît
    qu'avec la case « Adresse de chantier différente » */
function cadreClientChantier(d, blocClient, blocChantier, champChantier) {
  const case_ = h("input", { type: "checkbox", checked: !!String(d.chantier_adresse || "").trim() });
  const ongClient = h("button", { type: "button", class: "onglet-cadre actif toujours-actif" }, "Client");
  const ongChantier = h("button", { type: "button", class: "onglet-cadre toujours-actif", "data-champ": "chantier_adresse" }, "Chantier");
  const pageClient = h(
    "div",
    { class: "pile" },
    blocClient,
    h(
      "label",
      {
        class: "case",
        title: "Fait apparaître l'onglet « Chantier » pour indiquer l'adresse des travaux (imprimée sur le devis / la facture)",
      },
      case_,
      "Adresse de chantier différente"
    )
  );
  const pageChantier = h("div", { class: "pile cache" }, blocChantier);
  const montrer = chantier => {
    ongClient.classList.toggle("actif", !chantier);
    ongChantier.classList.toggle("actif", chantier);
    pageClient.classList.toggle("cache", chantier);
    pageChantier.classList.toggle("cache", !chantier);
    if (chantier)
      setTimeout(() => {
        autoHauteur(champChantier);
        champChantier.focus();
      });
  };
  const majOnglet = () => {
    ongChantier.classList.toggle("cache", !case_.checked);
    ongClient.classList.toggle("cache", !case_.checked);
    if (!case_.checked) montrer(false);
  };
  ongClient.addEventListener("click", () => montrer(false));
  ongChantier.addEventListener("click", () => montrer(true));
  case_.addEventListener("change", () => {
    if (!case_.checked && String(d.chantier_adresse || "").trim()) {
      if (!confirm("Retirer l'adresse du chantier ?\n\n" + d.chantier_adresse)) {
        case_.checked = true;
        return;
      }
      d.chantier_adresse = champChantier.value = "";
      modifie();
    }
    majOnglet();
    if (case_.checked) montrer(true);
  });
  majOnglet();
  return h(
    "div",
    { class: "encadre cadre-client" },
    h(
      "div",
      { class: "titre-cadre titre-onglets" },
      h("span", {}, "Client et chantier"),
      h("span", { class: "onglets-cadre" }, ongClient, ongChantier)
    ),
    pageClient,
    pageChantier
  );
}

/** case « Tampon Payée + signature » d'une facture validée (imprimés seulement quand elle est entièrement payée) */
function caseTamponPaye(d) {
  const auto = !!(PARAMS.facture || {}).tampon_auto;
  const cb = h("input", {
    type: "checkbox",
    class: "toujours-actif",
    checked: d.tampon_paye === null || d.tampon_paye === undefined ? auto : !!d.tampon_paye,
  });
  cb.addEventListener("change", async () => {
    try {
      await api("POST", `/api/documents/${d.id}/tampon`, { valeur: cb.checked });
      d.tampon_paye = cb.checked ? 1 : 0;
      toast(cb.checked ? "Tampon « Payée » et signature : imprimés quand elle est payée" : "Pas de tampon ni de signature");
    } catch (e) {
      erreur(e);
      cb.checked = !cb.checked;
    }
  });
  return h(
    "label",
    {
      class: "case",
      style: "margin-left:6px",
      title:
        "Imprimés sur la facture (et le PDF Factur-X) quand elle est entièrement payée. Décochez si elle est signée à la main chez le client. Paramètres > Personnalisation des documents > Factures.",
    },
    cb,
    "Tampon « Payée » + signature"
  );
}

/** champs utilisés par la conclusion d'une facture : type d'opération, date des travaux, date limite de paiement */
function champsFacture(d, entree) {
  const nature = h(
    "select",
    {},
    h("option", { value: "" }, "— à choisir —"),
    NATURES.map(([k, v]) => h("option", { value: k, selected: d.nature_operation === k }, v))
  );
  nature.addEventListener("change", () => {
    d.nature_operation = nature.value;
    modifie();
  });
  const acompte = d.genre === "acompte";
  return h(
    "div",
    { class: "champs-texte" },
    h(
      "label",
      { class: "champ", title: "Mention obligatoire sur les factures : {{type_operation}}" },
      h("span", {}, "Type d'opération"),
      nature
    ),
    entree(acompte ? "Début des travaux" : estSituation(d) ? "Avancement au" : "Fin des travaux", "date_travaux", {
      type: "date",
      title: "{{date_travaux}} dans la conclusion",
    }),
    d.type === "avoir"
      ? h("div")
      : entree("Paiement au plus tard le", "date_echeance", { type: "date", title: "{{date_echeance}} dans la conclusion" })
  );
}

/** facture émise : tout est en lecture seule (champs, boutons de l'étude, zones de texte) */
function rendreLectureSeule(corps, d) {
  const bandeau = h(
    "div",
    { class: "bandeau-verrou bandeau-emise" },
    `🔒 ${libelleFact(d)} ${accordFact(d, "émise")} le ${dateFr(d.emise_le)} : ${d.type === "avoir" ? "il" : "elle"} ne peut plus être ${accordFact(d, "modifiée")} ni ${accordFact(d, "supprimée")} (obligation légale). `,
    d.type === "facture"
      ? "Seuls la composition des ouvrages (matériel, main d'œuvre réellement passée) et le prix d'achat des articles se corrigent, pour que l'analyse soit juste. "
      : "",
    d.type === "facture" ? h("button", { class: "btn petit", onclick: () => fenetreCorriger(d) }, "Corriger…") : null
  );
  corps.prepend(bandeau);
  // (pas de fieldset désactivé : les boutons « Devis d'origine », « Affaires associées… », « Règlements… » restent cliquables)
  const fs = h("fieldset", { class: "lecture-seule" });
  // facture : l'onglet Client et conclusion est figé ; l'étude reste ouverte pour les compositions (voir restreindreEtude)
  const figes = DV.factureEmise ? [DV.zones.client] : [...corps.children].filter(x => x !== bandeau);
  corps.insertBefore(fs, bandeau.nextSibling);
  figes.forEach(x => fs.append(x));
  if (DV.factureEmise) DV.zones.etude.classList.add("facture-emise");
  const figer = () => {
    fs.querySelectorAll("[contenteditable]").forEach(e => {
      if (e.getAttribute("contenteditable") !== "false") e.setAttribute("contenteditable", "false");
    });
    fs.querySelectorAll("input, select, textarea, button").forEach(e => {
      if (!e.classList.contains("toujours-actif") && !e.disabled) e.disabled = true;
    });
  };
  figer();
  new MutationObserver(figer).observe(fs, { childList: true, subtree: true });
}

/* ---------- Paramètres > Personnalisation > Factures : tampon « Payée » et signature des factures payées ---------- */
/** image de signature : le fond blanc devient transparent, les bords vides sont coupés, 700 px de large au plus */
function preparerSignature(dataUrl) {
  return new Promise((ok, ko) => {
    const img = new Image();
    img.onload = () => {
      const k = Math.min(1, 1400 / img.width);
      const W = Math.round(img.width * k),
        H = Math.round(img.height * k);
      const cv = document.createElement("canvas");
      cv.width = W;
      cv.height = H;
      const cx = cv.getContext("2d");
      cx.drawImage(img, 0, 0, W, H);
      const px = cx.getImageData(0, 0, W, H),
        a = px.data;
      let x0 = W,
        y0 = H,
        x1 = -1,
        y1 = -1;
      for (let i = 0; i < a.length; i += 4) {
        const clair = Math.min(a[i], a[i + 1], a[i + 2]);
        if (clair > 215)
          a[i + 3] = 0; // blanc / papier : transparent
        else if (clair > 160) a[i + 3] = Math.round((a[i + 3] * (215 - clair)) / 55); // bords adoucis
        if (a[i + 3] > 20) {
          const p = i / 4,
            x = p % W,
            y = (p - x) / W;
          if (x < x0) x0 = x;
          if (x > x1) x1 = x;
          if (y < y0) y0 = y;
          if (y > y1) y1 = y;
        }
      }
      if (x1 < 0) {
        ko(new Error("L'image paraît vide (tout blanc)."));
        return;
      }
      cx.putImageData(px, 0, 0);
      const m = 6,
        w = Math.min(W, x1 - x0 + 1 + 2 * m),
        hh = Math.min(H, y1 - y0 + 1 + 2 * m);
      const k2 = Math.min(1, 700 / w);
      const out = document.createElement("canvas");
      out.width = Math.round(w * k2);
      out.height = Math.round(hh * k2);
      out.getContext("2d").drawImage(cv, Math.max(0, x0 - m), Math.max(0, y0 - m), w, hh, 0, 0, out.width, out.height);
      ok(out.toDataURL("image/png"));
    };
    img.onerror = () => ko(new Error("Image illisible."));
    img.src = dataUrl;
  });
}
function blocTamponPaye(FP) {
  if (FP.tampon_texte === undefined) FP.tampon_texte = "PAYÉE";
  if (FP.tampon_details === undefined) FP.tampon_details = true;
  if (!FP.tampon_couleur) FP.tampon_couleur = "#c62828";
  const apercu = h("div", { class: "apercu-tampon" });
  const dessinerApercu = () => {
    apercu.replaceChildren(
      h(
        "div",
        { class: "tampon-paye", style: `color:${FP.tampon_couleur};border-color:${FP.tampon_couleur}` },
        h("div", { class: "t1" }, FP.tampon_texte || "PAYÉE"),
        FP.tampon_details ? h("div", { class: "t2" }, "le " + dateFr(aujourdhui()) + " · par virement") : null
      ),
      FP.tampon_signature
        ? h("img", { class: "signature-img", src: FP.tampon_signature, alt: "" })
        : h("span", { class: "sous" }, "(pas de signature)")
    );
  };
  const auto = h("input", { type: "checkbox", checked: !!FP.tampon_auto });
  auto.addEventListener("change", () => {
    FP.tampon_auto = auto.checked;
  });
  const texte = h("input", { type: "text", value: FP.tampon_texte, placeholder: "PAYÉE", style: "max-width:200px" });
  texte.addEventListener("input", () => {
    FP.tampon_texte = texte.value;
    dessinerApercu();
  });
  const details = h("input", { type: "checkbox", checked: FP.tampon_details !== false });
  details.addEventListener("change", () => {
    FP.tampon_details = details.checked;
    dessinerApercu();
  });
  const couleurs = [
    ["#c62828", "Rouge"],
    ["#1d4ed8", "Bleu"],
    ["#15803d", "Vert"],
    ["#000000", "Noir"],
  ];
  const couleur = h(
    "select",
    { style: "max-width:140px" },
    couleurs.map(([v, l]) => h("option", { value: v, selected: FP.tampon_couleur === v }, l))
  );
  couleur.addEventListener("change", () => {
    FP.tampon_couleur = couleur.value;
    dessinerApercu();
  });
  const fichier = h("input", { type: "file", accept: "image/png,image/jpeg", style: "display:none" });
  fichier.addEventListener("change", () => {
    const f = fichier.files[0];
    fichier.value = "";
    if (!f) return;
    if (f.size > 8e6) {
      toast("Image trop lourde (8 Mo maximum)", true);
      return;
    }
    const lec = new FileReader();
    lec.onload = async () => {
      try {
        FP.tampon_signature = await preparerSignature(lec.result);
        dessinerApercu();
        toast("Signature prête : enregistrez les paramètres");
      } catch (e) {
        erreur(e);
      }
    };
    lec.readAsDataURL(f);
  });
  dessinerApercu();
  return h(
    "div",
    { class: "large tampon-reglage" },
    h(
      "p",
      { class: "aide", style: "margin-top:0" },
      "Sur une facture entièrement payée, un tampon « Payée » (avec la date et le mode de paiement) et votre signature sont imprimés sous les totaux, sur la facture et son PDF Factur-X : plus besoin de signer à la main et de scanner. La ligne « Facture acquittée… » de la conclusion ({{acquittee}}) n'est alors pas imprimée : c'est l'un ou l'autre. Chaque facture validée a sa case « Tampon « Payée » + signature », à décocher quand elle est signée à la main chez le client."
    ),
    h(
      "label",
      { class: "case" },
      auto,
      "Mettre le tampon et la signature sur les factures payées (case cochée par défaut sur chaque facture)"
    ),
    h(
      "div",
      { style: "display:flex;gap:16px;flex-wrap:wrap;align-items:flex-end;margin-top:8px" },
      h("label", { class: "champ" }, h("span", {}, "Texte du tampon"), texte),
      h("label", { class: "champ" }, h("span", {}, "Couleur"), couleur),
      h("label", { class: "case", style: "margin-bottom:8px" }, details, "Ajouter la date et le mode de paiement")
    ),
    h(
      "div",
      { style: "display:flex;gap:16px;flex-wrap:wrap;align-items:center;margin-top:10px" },
      apercu,
      h(
        "div",
        { style: "display:flex;flex-direction:column;gap:6px" },
        h(
          "button",
          { class: "btn", type: "button", onclick: () => fichier.click() },
          FP.tampon_signature ? "Changer la signature…" : "Ajouter ma signature…"
        ),
        h(
          "button",
          {
            class: "btn danger",
            type: "button",
            onclick: () => {
              FP.tampon_signature = "";
              dessinerApercu();
            },
          },
          "Retirer la signature"
        ),
        fichier
      )
    ),
    h(
      "p",
      { class: "aide" },
      "Signature : signez au feutre noir sur une feuille blanche, prenez-la en photo ou scannez-la (PNG ou JPEG). Le fond blanc devient transparent et les bords vides sont coupés automatiquement."
    )
  );
}

/* ---------- Paramètres > Plateforme agréée : envoi à la plateforme agréée par e-mail ---------- */
function blocEnvoiPa(FP) {
  const champ = (lib, cle, attrs, aide) => {
    const i = h("input", Object.assign({ type: "text", value: FP[cle] || "" }, attrs || {}));
    i.addEventListener("input", () => {
      FP[cle] = i.value.trim();
    });
    return h("label", { class: "champ" }, h("span", {}, lib), i, aide ? h("span", { class: "aide" }, aide) : null);
  };
  const mode = h(
    "select",
    {},
    [
      ["non", "Non (pas d'envoi)"],
      ["manuel", "Manuel : bouton « Envoyer à la plateforme » sur chaque facture"],
      ["auto", "Automatique : envoyée dès qu'elle est validée"],
    ].map(([k, l]) => h("option", { value: k, selected: (FP.envoi_pa_mode || "non") === k }, l))
  );
  // (seuls Gmail et « Autre » sont proposés ; un ancien choix Orange/Free/SFR/La Poste devient « Autre » avec son serveur)
  const ANCIENS = { orange: "smtp.orange.fr", free: "smtp.free.fr", sfr: "smtp.sfr.fr", laposte: "smtp.laposte.net" };
  if (ANCIENS[FP.smtp_fournisseur]) {
    FP.smtp_serveur = FP.smtp_serveur || ANCIENS[FP.smtp_fournisseur];
    FP.smtp_port = FP.smtp_port || "465";
    FP.smtp_securite = FP.smtp_securite || "ssl";
    FP.smtp_fournisseur = "autre";
  }
  const fourn = h(
    "select",
    {},
    [
      ["gmail", "Google (Gmail)"],
      ["autre", "Autre (serveur à indiquer)"],
    ].map(([k, l]) => h("option", { value: k, selected: (FP.smtp_fournisseur || "gmail") === k }, l))
  );
  const autre = h(
    "div",
    { class: "grille", style: "grid-column:1/-1" },
    champ("Serveur d'envoi (SMTP)", "smtp_serveur", { placeholder: "ex. smtp.monfournisseur.fr" }),
    champ("Port", "smtp_port", { placeholder: "587" }),
    (() => {
      const sel = h(
        "select",
        {},
        [
          ["starttls", "STARTTLS (port 587)"],
          ["ssl", "SSL/TLS (port 465)"],
        ].map(([k, l]) => h("option", { value: k, selected: (FP.smtp_securite || "starttls") === k }, l))
      );
      sel.addEventListener("change", () => {
        FP.smtp_securite = sel.value;
      });
      return h("label", { class: "champ" }, h("span", {}, "Chiffrement"), sel);
    })()
  );
  const majAutre = () => autre.classList.toggle("cache", fourn.value !== "autre");
  fourn.addEventListener("change", () => {
    FP.smtp_fournisseur = fourn.value;
    majAutre();
  });
  mode.addEventListener("change", () => {
    FP.envoi_pa_mode = mode.value;
  });
  majAutre();
  const etatMdp = h("span", { class: "sous" });
  const mdp = h("input", { type: "password", placeholder: "mot de passe d'application", autocomplete: "new-password" });
  const majEtat = async () => {
    try {
      const e = await api("GET", "/api/envoi/etat");
      etatMdp.textContent = e.mdp_defini ? "✓ enregistré dans ce PC (jamais réaffiché)" : "pas encore enregistré";
    } catch (e) {
      /* */
    }
  };
  majEtat();
  const copie = h("input", { type: "checkbox", checked: !!FP.envoi_pa_copie });
  copie.addEventListener("change", () => {
    FP.envoi_pa_copie = copie.checked;
  });
  // canal : e-mail (adresse de réception de la plateforme) ou API SUPER PDP
  const canal = h(
    "select",
    {},
    [
      ["email", "Par e-mail (adresse de réception de ma plateforme)"],
      ["superpdp", "Par l'API SUPER PDP"],
      ["afnor", "Par l'API standard AFNOR (XP Z12-013) — non testé"],
    ].map(([k, l]) => h("option", { value: k, selected: (FP.envoi_pa_canal || "email") === k }, l))
  );
  const etatSecret = h("span", { class: "sous" });
  const secret = h("input", { type: "password", placeholder: "secret de l'application", autocomplete: "new-password" });
  const majSecret = async () => {
    try {
      const e = await api("GET", "/api/envoi/etat");
      etatSecret.textContent = e.superpdp_secret_defini ? "✓ enregistré dans ce PC (jamais réaffiché)" : "pas encore enregistré";
    } catch (e) {
      /* */
    }
  };
  majSecret();
  const zoneApi = h(
    "div",
    { class: "grille large" },
    champ("Identifiant de l'application (client_id)", "superpdp_client_id", { placeholder: "ex. 1a2b3c…" }),
    h(
      "div",
      { class: "champ" },
      h("span", {}, "Secret de l'application (client_secret)"),
      h(
        "div",
        { style: "display:flex;gap:6px;align-items:center" },
        avecOeil(secret),
        h(
          "button",
          {
            class: "btn",
            type: "button",
            onclick: async () => {
              try {
                const r = await api("POST", "/api/superpdp/secret", { secret: secret.value });
                secret.value = "";
                toast(r.defini ? "Secret enregistré" : "Secret retiré");
                majSecret();
              } catch (e) {
                erreur(e);
              }
            },
          },
          "Enregistrer"
        )
      ),
      etatSecret
    ),
    h(
      "div",
      { class: "large", style: "display:flex;gap:10px;align-items:center" },
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: async () => {
            try {
              const r = await api("POST", "/api/superpdp/essai", FP);
              toast("Connexion à SUPER PDP réussie : " + r.societe);
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Tester la connexion"
      ),
      h("span", { class: "aide" }, "Puis « Enregistrer » en haut de la page.")
    ),
    h(
      "details",
      { class: "aide-details large" },
      h("summary", {}, "Comment obtenir l'identifiant et le secret"),
      h(
        "p",
        {},
        "Dans votre espace SUPER PDP : Développeurs > Applications > « Créer une application ». Le secret n'est affiché qu'une fois : recopiez-le ici tout de suite. Commencez par une application du bac à sable (sandbox) pour faire des essais sans valeur légale, puis créez une application de production pour les vraies factures : c'est l'application qui choisit l'environnement."
      ),
      h(
        "p",
        {},
        "La facture est déposée en PDF Factur-X (profil EN 16931) ; SUPER PDP la contrôle et la transmet à la plateforme du client. Le bouton « ⟳ Statut » sur la facture demande où elle en est (mise à disposition, approuvée, refusée, encaissée…). Le secret est rangé chiffré dans ce PC, comme le mot de passe d'envoi des e-mails."
      )
    )
  );
  // réception : factures reçues sur SUPER PDP enregistrées en PDF dans un dossier (lu ensuite par l'analyse de la Comptabilité)
  const dossierRecu = champChemin(
    "Factures reçues : dossier où les enregistrer (bouton dans le Suivi entrées-sorties)",
    FP.superpdp_reception_dossier || "",
    "dossier",
    "Facultatif (vide : pas de bouton). Le plus simple : choisir le même dossier que celui du Suivi entrées-sorties (celui qui contient les dossiers des années). Chaque facture téléchargée est alors rangée dans « Facture fournisseur » de son année (et dans le dossier de son mois s'il y en a). Ensuite, « Analyser le dossier des factures » crée sa ligne dans le tableau, comme pour vos autres factures."
  );
  dossierRecu.input.addEventListener("input", () => {
    FP.superpdp_reception_dossier = dossierRecu.input.value.trim().replace(/^"|"$/g, "");
  });
  const nomRecu = h("input", { type: "text", value: FP.superpdp_nom_fichier || "", placeholder: "{fournisseur} - {numero}" });
  nomRecu.addEventListener("input", () => {
    FP.superpdp_nom_fichier = nomRecu.value.trim();
  });
  zoneApi.insertBefore(
    h(
      "div",
      { class: "large" },
      dossierRecu.el,
      h(
        "label",
        { class: "champ" },
        h("span", {}, "Nom des fichiers des factures reçues"),
        nomRecu,
        h(
          "span",
          { class: "aide" },
          "Champs : {fournisseur} {numero} {date} (AAAA-MM-JJ) {jour} {mois} {annee} {ttc}. Ex. « {annee}-{mois}-{jour} {fournisseur} {numero} ». Vide : « {fournisseur} - {numero} »."
        )
      )
    ),
    zoneApi.lastChild
  );
  // API standard AFNOR XP Z12-013 : adresses données par la plateforme (non testé avec une vraie plateforme)
  const etatSecretAf = h("span", { class: "sous" });
  const secretAf = h("input", { type: "password", placeholder: "secret (client_secret)", autocomplete: "new-password" });
  const majSecretAf = async () => {
    try {
      const e = await api("GET", "/api/envoi/etat");
      etatSecretAf.textContent = e.afnor_secret_defini ? "✓ enregistré dans ce PC (jamais réaffiché)" : "pas encore enregistré";
    } catch (e) {
      /* */
    }
  };
  majSecretAf();
  const sirenAf = h("input", { type: "text", placeholder: "SIREN (9 chiffres)", style: "width:12em" });
  const zoneAfnor = h(
    "div",
    { class: "grille large" },
    h(
      "p",
      { class: "aide alerte large", style: "margin:0" },
      "⚠ Non testé : cette liaison est écrite d'après les fichiers officiels de l'API AFNOR XP Z12-013 (version 1.3.0), sans avoir pu l'essayer avec une vraie plateforme. Faites un premier essai avec une facture de test, et gardez l'envoi par e-mail sous la main."
    ),
    champ("Adresse du « Flow Service » (envoi et suivi)", "afnor_url_flux", {
      placeholder: "ex. https://api.maplateforme.fr/…/flow-service",
    }),
    champ("Adresse du « Directory Service » (annuaire, facultatif)", "afnor_url_annuaire", {
      placeholder: "ex. https://api.maplateforme.fr/…/directory-service",
    }),
    champ("Adresse du jeton (OAuth2)", "afnor_url_jeton", { placeholder: "ex. https://auth.maplateforme.fr/…/token" }),
    champ("Identifiant (client_id)", "afnor_client_id", { placeholder: "donné par la plateforme" }),
    champ("Identifiant d'organisation (facultatif)", "afnor_organisation", {
      placeholder: "si la plateforme le demande (Organization-Id)",
    }),
    h(
      "div",
      { class: "champ" },
      h("span", {}, "Secret (client_secret)"),
      h(
        "div",
        { style: "display:flex;gap:6px;align-items:center" },
        avecOeil(secretAf),
        h(
          "button",
          {
            class: "btn",
            type: "button",
            onclick: async () => {
              try {
                const r = await api("POST", "/api/afnor/secret", { secret: secretAf.value });
                secretAf.value = "";
                toast(r.defini ? "Secret enregistré" : "Secret retiré");
                majSecretAf();
              } catch (e) {
                erreur(e);
              }
            },
          },
          "Enregistrer"
        )
      ),
      etatSecretAf
    ),
    h(
      "div",
      { class: "large", style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" },
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: async () => {
            try {
              const r = await api("POST", "/api/afnor/essai", FP);
              toast("API AFNOR : " + r.message);
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Tester la connexion"
      ),
      sirenAf,
      h(
        "button",
        {
          class: "btn",
          type: "button",
          title: "Chercher une entreprise dans l'annuaire (Directory Service) : est-elle inscrite, et chez quelle plateforme ?",
          onclick: async () => {
            try {
              const r = await api("POST", "/api/afnor/annuaire", Object.assign({}, FP, { siren: sirenAf.value }));
              ouvrirModale(
                "Annuaire — SIREN " + sirenAf.value,
                h("pre", { style: "max-height:60vh;overflow:auto;white-space:pre-wrap;font-size:12px" }, JSON.stringify(r.fiche, null, 2)),
                [h("button", { class: "btn principal", onclick: fermerModale }, "Fermer")]
              );
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Chercher dans l'annuaire"
      ),
      h("span", { class: "aide" }, "Puis « Enregistrer » en haut de la page.")
    ),
    h(
      "details",
      { class: "aide-details large" },
      h("summary", {}, "À quoi ça sert, et quoi demander à votre plateforme"),
      h(
        "p",
        {},
        "L'API XP Z12-013 est le standard français (AFNOR) pour relier un logiciel de facturation à n'importe quelle plateforme agréée qui le propose : la même liaison sert pour toutes. Demandez à votre plateforme si elle propose « l'API AFNOR XP Z12-013 » et, si oui : l'adresse du Flow Service, celle du Directory Service (annuaire), l'adresse du jeton OAuth2, et un identifiant et un secret de type « client credentials »."
      ),
      h(
        "p",
        {},
        "La facture est déposée en PDF Factur-X (profil EN 16931). Le bouton « ⟳ Statut » sur la facture demande l'accusé de réception (contrôles de la plateforme) puis le dernier statut reçu (mise à disposition, approuvée, refusée, encaissée…). Pas encore fait par cette API : signaler « Encaissée », et recevoir les factures fournisseurs. Le secret est rangé chiffré dans ce PC."
      )
    )
  );
  const zoneEmail = h("div", { class: "large" });
  const majCanal = () => {
    zoneApi.classList.toggle("cache", canal.value !== "superpdp");
    zoneAfnor.classList.toggle("cache", canal.value !== "afnor");
    zoneEmail.classList.toggle("cache", canal.value !== "email");
  };
  canal.addEventListener("change", () => {
    FP.envoi_pa_canal = canal.value;
    majCanal();
  });
  const bloc = h(
    "div",
    { class: "large" },
    h(
      "p",
      { class: "aide", style: "margin-top:0" },
      "DF artisan peut envoyer à votre plateforme agréée le PDF Factur-X de chaque facture validée (et des avoirs) : par e-mail, si la plateforme a une adresse de réception, directement par l'API SUPER PDP, ou par l'API standard AFNOR si votre plateforme la propose. L'état de l'envoi est noté sur la facture."
    ),
    h(
      "div",
      { class: "grille" },
      h("label", { class: "champ double" }, h("span", {}, "Envoi"), mode),
      h("label", { class: "champ double" }, h("span", {}, "Comment"), canal)
    ),
    zoneApi,
    zoneAfnor,
    zoneEmail
  );
  majCanal();
  zoneEmail.append(
    h(
      "div",
      { class: "grille" },
      champ("Adresse de réception de la plateforme", "envoi_pa_adresse", { placeholder: "ex. depot-1234@maplateforme.fr", type: "email" }),
      h("label", { class: "champ" }, h("span", {}, "Votre messagerie"), fourn),
      autre,
      champ("Votre adresse e-mail (envoi)", "smtp_utilisateur", { placeholder: "ex. contact@monentreprise.fr", type: "email" }),
      h(
        "div",
        { class: "champ" },
        h("span", {}, "Mot de passe d'application"),
        h(
          "div",
          { class: "mdp-envoi", style: "display:flex;gap:6px;align-items:center" },
          avecOeil(mdp),
          h(
            "button",
            {
              class: "btn",
              type: "button",
              onclick: async () => {
                try {
                  const r = await api("POST", "/api/envoi/mot-de-passe", { mot_de_passe: mdp.value });
                  mdp.value = "";
                  toast(r.mdp_defini ? "Mot de passe enregistré" : "Mot de passe retiré");
                  majEtat();
                } catch (e) {
                  erreur(e);
                }
              },
            },
            "Enregistrer"
          )
        ),
        etatMdp
      ),
      h("label", { class: "case large" }, copie, "Me mettre en copie de chaque envoi (pour garder une trace dans ma messagerie)")
    ),
    h(
      "div",
      { style: "display:flex;gap:10px;align-items:center;margin-top:8px" },
      h(
        "button",
        {
          class: "btn",
          type: "button",
          onclick: async () => {
            toast("Envoi de l'e-mail d'essai…");
            try {
              const r = await api("POST", "/api/envoi/essai", FP);
              toast("E-mail d'essai envoyé à " + r.a + " : regardez votre messagerie");
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Envoyer un e-mail d'essai (à moi)"
      ),
      h("span", { class: "aide" }, "Puis « Enregistrer » en haut de la page.")
    ),
    h(
      "details",
      { class: "aide-details" },
      h("summary", {}, "Sécurité, et comment obtenir un mot de passe d'application"),
      h(
        "p",
        {},
        "Ne mettez pas votre mot de passe habituel : créez un « mot de passe d'application », un code fait exprès pour ce logiciel, qui ne sert qu'à envoyer des e-mails et que vous pouvez annuler à tout moment depuis votre compte, sans changer votre vrai mot de passe."
      ),
      h(
        "p",
        {},
        "Gmail : la validation en deux étapes doit être activée sur le compte Google, puis ouvrez directement la page https://myaccount.google.com/apppasswords (elle n'apparaît plus dans les menus du compte) ; donnez-lui un nom (ex. DF artisan) et recopiez le code de 16 lettres ici. Orange, Free, SFR, La Poste… : en général, le mot de passe de la boîte (ou un mot de passe de messagerie dans l'espace client) suffit. Outlook / Hotmail ne marche pas : depuis septembre 2024, Microsoft n'accepte plus que la connexion « Se connecter avec Microsoft » (OAuth) pour les logiciels comme DF artisan."
      ),
      h(
        "p",
        {},
        "Le code est rangé dans le fichier des données de ce PC, brouillé (illisible si on ouvre le fichier), jamais réaffiché ni envoyé ailleurs qu'à votre messagerie. Mais la clé qui le débrouille est dans ce même fichier, pour que DF artisan puisse envoyer tout seul : quelqu'un qui copierait ce fichier pourrait le retrouver, avec ou sans mot de passe DF artisan. Ce qui le protège vraiment : le chiffrement de Windows (BitLocker / chiffrement de l'appareil) et le mot de passe de votre session Windows ; dans les sauvegardes et copies, l'option « Chiffrer les sauvegardes et les copies » (Paramètres > Général > Sécurité). Et si un doute : annulez ce mot de passe d'application dans votre compte de messagerie, votre vrai mot de passe ne risque rien."
      )
    )
  );
  return bloc;
}

/* ---------- Paramètres > Réglages > Factures : supprimer la dernière facture validée (erreur à refaire) ---------- */
/* suppression d'une facture validée : seulement la dernière, si elle n'a été envoyée nulle part (numéro repris) */
function libelleDerniere(d) {
  return `${d.numero} du ${dateFr(d.date_doc)} · ${d.client}${d.objet ? " · " + d.objet : ""} · ${euros(d.total_ttc)} TTC`;
}
function confirmerSuppressionFacture(d, apres) {
  const nature =
    d.type === "avoir"
      ? "l'avoir"
      : d.genre === "acompte"
        ? "la facture d'acompte"
        : d.genre === "situation"
          ? "la facture de situation"
          : "la facture";
  const cb = h("input", { type: "checkbox" });
  const ok = h(
    "button",
    {
      class: "btn danger",
      disabled: true,
      onclick: async () => {
        try {
          const r = await api("POST", "/api/factures/supprimer-emise", { id: d.id });
          fermerModale();
          toast(`Supprimé : ${r.numero}. La prochaine facture validée prendra ce numéro.`);
          if (apres) await apres(r);
        } catch (e) {
          erreur(e);
        }
      },
    },
    "Supprimer définitivement"
  );
  cb.addEventListener("change", () => {
    ok.disabled = !cb.checked;
  });
  ouvrirModale(
    "Supprimer " + nature + " " + d.numero,
    h(
      "div",
      {},
      h("p", { style: "margin-top:0" }, libelleDerniere(d)),
      h(
        "p",
        { class: "aide alerte" },
        "Une facture validée ne doit être supprimée que si elle n'a été envoyée nulle part : ni déposée sur la plateforme agréée (facturation électronique), ni transmise au client. Sinon, faites un avoir."
      ),
      d.reglements ? h("p", {}, `Ses règlements (${d.reglements}) seront supprimés aussi.`) : null,
      h(
        "p",
        {},
        `Le numéro ${d.numero} sera repris par la prochaine facture validée. Un PDF déjà enregistré n'est pas effacé : à supprimer.`
      ),
      h("label", { class: "case" }, cb, h("span", {}, "Elle n'a été envoyée ni à la plateforme agréée, ni au client"))
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Annuler"), ok],
    { largeur: "min(560px, 94vw)" }
  );
}
/** depuis la liste ou « Corriger… » : vérifie que c'est la dernière, sinon explique pourquoi */
async function supprimerFactureValidee(f, apres) {
  const { document: d } = await api("GET", "/api/factures/derniere-emise");
  const refus = texte =>
    ouvrirModale(
      "Supprimer " + libelleFact(f),
      h("div", {}, h("p", { style: "margin-top:0" }, texte)),
      [h("button", { class: "btn principal", onclick: fermerModale }, "Compris")],
      { largeur: "min(520px, 94vw)" }
    );
  if (!d || d.id !== f.id)
    return refus(
      `Seule la dernière facture validée${d ? " (" + d.numero + ")" : ""} peut être supprimée : sinon la numérotation aurait un trou, ce qui est interdit. Pour annuler celle-ci, faites un avoir (« Corriger… »).`
    );
  if (d.refus) return refus(d.refus);
  if (d.empechements.length) return refus("Pour la supprimer, supprimez d'abord " + d.empechements.join(", ") + ".");
  confirmerSuppressionFacture(d, apres);
}
function blocSupprimerFacture(apresSuppression) {
  const bloc = h("div", { class: "large" });
  const dessiner = async () => {
    const { document: d } = await api("GET", "/api/factures/derniere-emise");
    const aide = h(
      "p",
      { class: "aide", style: "margin:4px 0 0" },
      "En cas d'erreur, la dernière facture (ou le dernier avoir) validée peut être supprimée tant qu'elle n'a pas été déposée sur la plateforme agréée : son numéro est repris par la prochaine facture, pour la refaire. Aussi par clic droit dans la liste des factures, ou « Corriger… ». Une seule à la fois : celle d'avant ne peut pas être supprimée ensuite. Une facture plus ancienne ne se supprime pas (la numérotation aurait un trou) : faites un avoir."
    );
    if (!d) {
      bloc.replaceChildren(h("p", { class: "sous", style: "margin:0" }, "Aucune facture validée."), aide);
      return;
    }
    const bouton = h(
      "button",
      {
        class: "btn danger",
        type: "button",
        disabled: d.empechements.length > 0 || !!d.refus,
        onclick: () =>
          confirmerSuppressionFacture(d, async r => {
            if (r.prochain) apresSuppression(r.prochain);
            await dessiner();
          }),
      },
      "Supprimer…"
    );
    bloc.replaceChildren(
      h(
        "div",
        { style: "display:flex;gap:10px;align-items:center;flex-wrap:wrap" },
        h("span", {}, h("b", {}, "Dernière : "), libelleDerniere(d)),
        bouton
      ),
      ...(d.refus
        ? [h("p", { class: "aide alerte", style: "margin:4px 0 0" }, d.refus)]
        : d.empechements.length
          ? [
              h(
                "p",
                { class: "aide alerte", style: "margin:4px 0 0" },
                "Pour la supprimer, supprimez d'abord " + d.empechements.join(", ") + "."
              ),
            ]
          : []),
      aide
    );
  };
  dessiner().catch(erreur);
  return bloc;
}

/* ---------- sécurité (Paramètres > Général) : mot de passe, code de récupération, copies chiffrées ---------- */
function blocSecurite() {
  const bloc = h("div", { class: "encadre" }, h("p", { class: "sous", style: "margin:0" }, "…"));
  const montrerCode = (code, titre) =>
    ouvrirModale(
      titre || "Code de récupération",
      h(
        "div",
        {},
        h(
          "p",
          { style: "margin-top:0" },
          "Notez ce code et gardez-le à part (papier rangé, coffre…). C'est le seul moyen de choisir un nouveau mot de passe si vous l'oubliez, et d'ouvrir une sauvegarde chiffrée sur un autre PC."
        ),
        h("p", { class: "code-recup" }, code),
        h(
          "p",
          { class: "aide alerte" },
          "Il ne sera plus affiché. Sans le mot de passe ni ce code, les sauvegardes chiffrées ne peuvent plus être ouvertes par personne."
        )
      ),
      [
        h(
          "button",
          {
            class: "btn",
            onclick: () => {
              const w = window.open("", "_blank");
              if (w) {
                w.document.write(
                  `<title>Code de récupération DF artisan</title><body style="font-family:sans-serif;padding:30px"><h2>DF artisan : code de récupération</h2><p style="font-size:24px;font-family:monospace;letter-spacing:2px">${code}</p><p>Profil : ${echapperHtml((PARAMS.entreprise && PARAMS.entreprise.nom_commercial) || "")} — noté le ${dateFr(aujourdhui())}</p></body>`
                );
                w.document.close();
                w.print();
              }
            },
          },
          "Imprimer"
        ),
        h("button", { class: "btn principal", onclick: fermerModale }, "Je l'ai noté"),
      ],
      { largeur: "min(560px, 94vw)" }
    );
  const demander = (titre, champs, action, bouton) => {
    const msg = h("p", { class: "aide alerte cache" });
    const inputs = champs.map(([lib]) => h("input", { type: "password", autocomplete: "off" }));
    ouvrirModale(
      titre,
      h(
        "div",
        {},
        ...champs.map(([lib, aide], k) =>
          h("label", { class: "champ" }, h("span", {}, lib), avecOeil(inputs[k]), aide ? h("span", { class: "aide" }, aide) : null)
        ),
        msg
      ),
      [
        h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
        h(
          "button",
          {
            class: "btn principal",
            onclick: async () => {
              try {
                await action(inputs.map(i => i.value));
              } catch (e) {
                msg.textContent = e.message;
                msg.classList.remove("cache");
              }
            },
          },
          bouton || "Valider"
        ),
      ],
      { largeur: "min(480px, 94vw)" }
    );
  };
  const dessiner = async () => {
    const e = await api("GET", "/api/securite/etat");
    const option = (cle, lib, aide) => {
      const cb = h("input", { type: "checkbox", checked: !!e[cle] });
      cb.addEventListener("change", async () => {
        try {
          await api("POST", "/api/securite/options", { [cle]: cb.checked });
          toast("Enregistré");
        } catch (er) {
          erreur(er);
          cb.checked = !cb.checked;
        }
      });
      return h("label", { class: "case", style: "align-items:flex-start" }, cb, h("span", {}, lib, h("div", { class: "sous" }, aide)));
    };
    if (!e.mot_de_passe) {
      bloc.replaceChildren(
        h(
          "p",
          { style: "margin-top:0" },
          "Aucun mot de passe. Les données (clients, devis, factures) sont dans un fichier lisible par quelqu'un qui aurait accès à ce PC ou à vos copies."
        ),
        h(
          "button",
          {
            class: "btn principal",
            type: "button",
            onclick: () =>
              demander(
                "Définir un mot de passe",
                [["Mot de passe (6 caractères ou plus)"], ["Le même, encore une fois"]],
                async ([a, b]) => {
                  if (a !== b) throw new Error("Les deux mots de passe ne sont pas pareils.");
                  const r = await api("POST", "/api/securite/definir", { mot_de_passe: a, verrou: true, chiffrer_copies: true });
                  fermerModale();
                  await dessiner();
                  montrerCode(r.code, "Mot de passe défini : votre code de récupération");
                },
                "Définir"
              ),
          },
          "Définir un mot de passe…"
        ),
        noteDisque()
      );
      return;
    }
    bloc.replaceChildren(
      h("p", { style: "margin-top:0" }, "Un mot de passe protège ce profil."),
      h(
        "div",
        { style: "display:flex;flex-direction:column;gap:8px" },
        option(
          "verrou",
          "Demander le mot de passe à l'ouverture de DF artisan",
          "À chaque démarrage, et après « Verrouiller maintenant »."
        ),
        option(
          "chiffrer_copies",
          "Chiffrer les sauvegardes et les copies",
          "Dossier « sauvegardes », copie supplémentaire (OneDrive…) et « Enregistrer une copie dans… » (clé USB) : illisibles sans le mot de passe ou le code de récupération. Les anciennes copies restent telles quelles."
        )
      ),
      h(
        "div",
        { style: "display:flex;gap:8px;flex-wrap:wrap;margin-top:12px" },
        h(
          "button",
          {
            class: "btn",
            type: "button",
            onclick: () =>
              demander(
                "Changer le mot de passe",
                [["Mot de passe actuel"], ["Nouveau mot de passe (6 caractères ou plus)"], ["Le nouveau, encore une fois"]],
                async ([a, b, c2]) => {
                  if (b !== c2) throw new Error("Les deux nouveaux mots de passe ne sont pas pareils.");
                  await api("POST", "/api/securite/changer", { ancien: a, nouveau: b });
                  fermerModale();
                  toast("Mot de passe changé");
                }
              ),
          },
          "Changer le mot de passe…"
        ),
        h(
          "button",
          {
            class: "btn",
            type: "button",
            onclick: () =>
              demander(
                "Nouveau code de récupération",
                [["Mot de passe", "L'ancien code ne servira plus pour les prochaines copies (les copies déjà faites gardent l'ancien)."]],
                async ([a]) => {
                  const r = await api("POST", "/api/securite/code", { mot_de_passe: a });
                  fermerModale();
                  montrerCode(r.code, "Nouveau code de récupération");
                }
              ),
          },
          "Nouveau code de récupération…"
        ),
        h(
          "button",
          {
            class: "btn",
            type: "button",
            title: "Ferme DF artisan dans ce navigateur : le mot de passe sera redemandé",
            onclick: async () => {
              try {
                await api("POST", "/api/securite/verrouiller");
                location.reload();
              } catch (er) {
                erreur(er);
              }
            },
          },
          "🔒 Verrouiller maintenant"
        ),
        h(
          "button",
          {
            class: "btn danger",
            type: "button",
            onclick: () =>
              demander(
                "Retirer le mot de passe",
                [
                  [
                    "Mot de passe",
                    "Les sauvegardes déjà chiffrées se restaurent toujours sur ce PC ; ailleurs, il faudra l'ancien mot de passe ou l'ancien code.",
                  ],
                ],
                async ([a]) => {
                  await api("POST", "/api/securite/retirer", { mot_de_passe: a });
                  fermerModale();
                  toast("Mot de passe retiré");
                  await dessiner();
                },
                "Retirer"
              ),
          },
          "Retirer le mot de passe…"
        )
      ),
      noteDisque()
    );
  };
  const noteDisque = () =>
    h(
      "p",
      { class: "aide" },
      "Le fichier des données sur ce PC n'est pas chiffré (il doit rester ouvert pendant le travail). Pour le protéger aussi, activez le chiffrement de Windows : Paramètres > Confidentialité et sécurité > Chiffrement de l'appareil (ou BitLocker), avec le code PIN de votre session Windows."
    );
  dessiner().catch(erreur);
  return bloc;
}

/* ---------- civilités des clients (Paramètres) : ajouter, supprimer, renommer, ordre ---------- */
function editeurCivilites(G, ch) {
  const liste = civilites()
    .slice(1)
    .map(v => ({ v, avant: v }));
  const corps = h("div", { class: "liste-civilites" });
  const dessiner = () => {
    corps.innerHTML = "";
    liste.forEach((x, k) => {
      const i = h("input", { type: "text", value: x.v, style: "width:220px" });
      i.addEventListener("input", () => {
        x.v = i.value;
      });
      corps.append(
        h(
          "div",
          { class: "ligne-civilite" },
          i,
          h(
            "button",
            {
              class: "icone",
              type: "button",
              title: "Monter",
              disabled: k === 0,
              onclick: () => {
                [liste[k - 1], liste[k]] = [liste[k], liste[k - 1]];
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
              disabled: k === liste.length - 1,
              onclick: () => {
                [liste[k + 1], liste[k]] = [liste[k], liste[k + 1]];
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
              title: "Retirer de la liste (les clients qui l'ont la gardent)",
              onclick: () => {
                liste.splice(k, 1);
                dessiner();
              },
            },
            "✕"
          )
        )
      );
    });
  };
  dessiner();
  // à l'enregistrement des paramètres : la liste, et les clients d'une civilité renommée passent à la nouvelle
  ch.push(() => {
    const v = liste.map(x => x.v.trim()).filter((x, k, t) => x && t.indexOf(x) === k);
    G.civilites = v;
    G._civilites_renommees = liste.filter(x => x.avant && x.v.trim() && x.v.trim() !== x.avant).map(x => [x.avant, x.v.trim()]);
  });
  return h(
    "div",
    { class: "encadre" },
    h(
      "p",
      { style: "margin-top:0" },
      "Proposées dans la fiche de chaque client. Une civilité renommée est aussi changée chez les clients qui l'ont ; une civilité retirée reste chez les clients qui l'ont déjà."
    ),
    corps,
    h(
      "div",
      { style: "display:flex;gap:8px;margin-top:8px" },
      h(
        "button",
        {
          class: "btn petit",
          type: "button",
          onclick: () => {
            liste.push({ v: "", avant: "" });
            dessiner();
            corps.querySelector(".ligne-civilite:last-child input").focus();
          },
        },
        "+ Ajouter une civilité"
      ),
      h(
        "button",
        {
          class: "btn petit",
          type: "button",
          onclick: () => {
            liste.splice(0, liste.length, ...CIVILITES_DEPART.map(v => ({ v, avant: liste.some(x => x.avant === v) ? v : "" })));
            dessiner();
          },
        },
        "Remettre la liste de départ"
      )
    )
  );
}

/* ---------- affaire : le devis, ses factures (acomptes, situations, solde), avoirs et copies, et où en est le paiement ---------- */
async function fenetreAffaire(d) {
  const r = await api("GET", `/api/documents/${d.id}/associes`);
  const liste = r.documents || [];
  const R = r.recap,
    t = R ? (R.ht ? " HT" : " TTC") : "";
  // plans, études d'éclairement et tableaux rattachés aux devis de l'affaire (module Électricien) : pour y aller
  const G = PARAMS.general || {};
  let plans = [];
  if (modulesElecActifs(G)) {
    const ids = [...new Set([...liste.filter(x => !estFact(x)).map(x => x.id), estFact(d) ? d.origine_id : d.id].filter(Boolean))];
    plans = (await Promise.all(ids.map(id => api("GET", "/api/plans?document_id=" + id).catch(() => [])))).flat();
    plans = plans.filter((p, i) => plans.findIndex(q => q.id === p.id) === i);
  }
  const etat = x =>
    estFact(x)
      ? x.annulee
        ? h("span", { class: "puce etat-fact annulee" }, "Annulée")
        : h("span", { class: "puce etat-fact " + (x.emise_le ? "emise" : "brouillon") }, x.emise_le ? "Émise" : "Brouillon")
      : h("span", { class: "puce " + x.statut }, STATUTS[x.statut] || x.statut);
  ouvrirModale(
    "Affaire " + (liste[0] ? liste[0].numero : d.numero),
    h(
      "div",
      {},
      liste.length > 1
        ? h(
            "table",
            { class: "resultats" },
            h(
              "tbody",
              {},
              liste.map(x =>
                h(
                  "tr",
                  {
                    class: "cliquable etat-" + x.statut + (x.ici ? " ici" : ""),
                    title: x.ici ? "Le document ouvert" : "Ouvrir",
                    onclick: () => {
                      if (x.ici) {
                        fermerModale();
                        return;
                      }
                      fermerModale();
                      aller(estFact(x) ? "factures" : "devis", x.id);
                    },
                  },
                  h("td", { style: "font-weight:600" }, x.numero, x.ici ? h("span", { class: "sous" }, " (ouvert)") : null),
                  h("td", {}, dateFr(x.date_doc)),
                  h("td", { class: "sous" }, x.lien),
                  h("td", {}, etat(x)),
                  h("td", { style: "text-align:right" }, euros(x.total_ttc))
                )
              )
            )
          )
        : h("p", { class: "sous" }, "Aucun autre document dans cette affaire pour l'instant (devis d'origine, copies, factures, avoirs)."),
      plans.length
        ? h(
            "div",
            {},
            h("h3", { style: "margin:12px 0 4px;font-size:14px" }, "Plans, études et tableaux"),
            h(
              "table",
              { class: "resultats" },
              h(
                "tbody",
                {},
                regrouperTableaux(plans).map(({ plan: p, groupe }) =>
                  groupe
                    ? h(
                        "tr",
                        {},
                        h("td", {}, "Tableaux électriques"),
                        h("td", { style: "font-weight:600" }, celluleTableaux(groupe, fermerModale)),
                        h("td", { class: "sous" }, groupe[0].modifie_le ? dateFr(groupe[0].modifie_le) : "")
                      )
                    : h(
                        "tr",
                        {
                          class: "cliquable",
                          title: "Ouvrir",
                          onclick: () => {
                            fermerModale();
                            ouvrirPlanOuEtude(p);
                          },
                        },
                        h("td", {}, LIB_GENRE_PLAN[p.genre] || "Plan"),
                        h("td", { style: "font-weight:600" }, p.nom || ""),
                        h("td", { class: "sous" }, p.modifie_le ? dateFr(p.modifie_le) : "")
                      )
                )
              )
            )
          )
        : null,
      R
        ? h(
            "table",
            { class: "recap-affaire" },
            h(
              "tbody",
              {},
              h("tr", {}, h("td", {}, "Montant total" + t, h("div", { class: "sous" }, "d'après " + R.base)), h("td", {}, euros(R.total))),
              h("tr", {}, h("td", {}, "Déjà facturé" + t), h("td", {}, euros(R.facture))),
              h("tr", {}, h("td", {}, "Reste à facturer" + t), h("td", {}, euros(R.reste_a_facturer))),
              h("tr", {}, h("td", {}, "Déjà payé"), h("td", {}, euros(R.paye))),
              h("tr", { class: "fort" }, h("td", {}, "Reste à payer" + t), h("td", {}, euros(R.reste_a_payer)))
            )
          )
        : null
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Fermer")],
    { largeur: "min(680px, 94vw)" }
  );
}

/* ---------- facturer un devis ---------- */
function boutonFacturer(d) {
  return h(
    "button",
    {
      class: "btn",
      title: "Faire une facture d'acompte ou la facture de ce devis",
      onclick: e => menuFacturer(d, e.currentTarget).catch(erreur),
    },
    "Facturer ▾"
  );
}
async function menuFacturer(d, bouton) {
  if (!(await enregistrerAvant("de facturer"))) return;
  const r = bouton.getBoundingClientRect();
  ouvrirMenuContextuel(r.left, r.bottom + 2, [
    { titre: "Facturer le devis " + d.numero },
    { libelle: "Facture d'acompte…", action: () => fenetreAcompte(d).catch(erreur) },
    { libelle: "Facture de situation (avancement des travaux)…", action: () => fenetreSituation(d).catch(erreur) },
    { libelle: "Facture (totale, ou solde après acomptes et situations)", action: () => facturerDevis(d).catch(erreur) },
  ]);
}
async function fenetreAcompte(d) {
  const f = await api("GET", `/api/devis/${d.id}/facturation`);
  const pct = h("input", { type: "text", class: "nombre", inputmode: "decimal", value: versChamp(f.pct_suggere), style: "width:80px" });
  const ttc = h("input", { type: "text", class: "nombre", inputmode: "decimal", style: "width:110px", placeholder: "ou montant" });
  const lib = h("input", { type: "text", value: "Facture d'acompte avant début des travaux" });
  const calcul = h("p", { class: "sous" });
  const maj = src => {
    if (src === "pct") ttc.value = nombre(pct.value) ? versChamp(arrondi((f.total_ttc * nombre(pct.value)) / 100)) : "";
    else if (src === "ttc")
      pct.value = nombre(ttc.value) && f.total_ttc ? versChamp(Math.round((nombre(ttc.value) / f.total_ttc) * 10000) / 100) : "";
    calcul.textContent =
      `Devis : ${euros(f.total_ttc)} TTC` + (f.acomptes_ttc ? ` · acomptes déjà facturés : ${euros(f.acomptes_ttc)}` : "");
  };
  let source = "pct";
  pct.addEventListener("input", () => {
    source = "pct";
    maj("pct");
  });
  ttc.addEventListener("input", () => {
    source = "ttc";
    maj("ttc");
  });
  maj("pct");
  ouvrirModale(
    "Facture d'acompte — devis " + d.numero,
    h(
      "div",
      {},
      calcul,
      h(
        "div",
        { class: "grille" },
        h(
          "label",
          { class: "champ" },
          h("span", {}, "Pourcentage du devis"),
          h("span", { style: "display:flex;gap:6px;align-items:center" }, pct, "%")
        ),
        h(
          "label",
          { class: "champ" },
          h("span", {}, "Montant TTC de l'acompte"),
          h("span", { style: "display:flex;gap:6px;align-items:center" }, ttc, "€")
        ),
        h("label", { class: "champ large" }, h("span", {}, "Libellé de la ligne"), lib)
      ),
      h("p", { class: "aide" }, "L'acompte est réparti sur les taux de TVA du devis. Il sera déduit automatiquement de la facture finale.")
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const corps = { devis_id: d.id, genre: "acompte", designation: lib.value };
              if (source === "ttc") corps.montant_ttc = nombre(ttc.value);
              else corps.pct = nombre(pct.value);
              const fa = await api("POST", "/api/factures", corps);
              fermerModale();
              toast("Facture d'acompte créée (brouillon) : vérifiez-la puis validez-la");
              await aller("factures", fa.id);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Créer la facture d'acompte"
      ),
    ],
    { largeur: "min(560px, 94vw)" }
  );
  setTimeout(() => pct.select(), 50);
}
async function fenetreSituation(d) {
  const f = await api("GET", `/api/devis/${d.id}/facturation`);
  const sits = f.documents.filter(x => x.genre === "situation" && x.type !== "avoir");
  const brouillon = sits.find(x => !x.emise_le);
  if (brouillon) {
    if (confirm("Une facture de situation de ce devis est déjà en brouillon. L'ouvrir ?")) await aller("factures", brouillon.id);
    return;
  }
  if (
    f.documents.some(x => x.type !== "avoir" && !x.genre && x.emise_le) &&
    !confirm(`Le devis ${d.numero} a déjà une facture finale. Faire quand même une situation ?`)
  )
    return;
  const emises = sits.filter(x => x.emise_le);
  const pct = h("input", {
    type: "text",
    class: "nombre",
    inputmode: "decimal",
    style: "width:80px",
    placeholder: emises.length ? "" : "ex. 40",
  });
  ouvrirModale(
    "Facture de situation — devis " + d.numero,
    h(
      "div",
      {},
      h(
        "p",
        { class: "sous" },
        `Devis : ${euros(f.total_ht)} HT` +
          (f.acomptes_ttc ? ` · acomptes facturés : ${euros(f.acomptes_ttc)} TTC` : "") +
          (emises.length
            ? ` · ${emises.length === 1 ? "situation déjà faite" : emises.length + " situations déjà faites"} : ${emises.map(x => x.numero).join(", ")}`
            : "")
      ),
      h(
        "label",
        { class: "champ", style: "max-width:300px" },
        h("span", {}, "Avancement cumulé de toutes les lignes (facultatif)"),
        h("span", { style: "display:flex;gap:6px;align-items:center" }, pct, "%")
      ),
      h(
        "p",
        { class: "aide" },
        (emises.length
          ? "Les lignes reprennent l'avancement de la situation " + emises[emises.length - 1].numero + ", qui est déduite. "
          : "") +
          "Dans l'étude, indiquez ensuite le % réalisé de chaque ligne (ou d'un lot entier). Les acomptes sont déduits en entier (sur la 1re situation, ou les suivantes si elle ne suffit pas) ; la facture finale déduira la dernière situation."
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
              const corps = { devis_id: d.id, genre: "situation" };
              if (pct.value.trim()) corps.pct = nombre(pct.value);
              const fa = await api("POST", "/api/factures", corps);
              fermerModale();
              toast("Facture de situation créée (brouillon) : indiquez l'avancement de chaque ligne dans l'étude");
              DV.ongletSuivant = "etude";
              await aller("factures", fa.id);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Créer la situation"
      ),
    ],
    { largeur: "min(560px, 94vw)" }
  );
  setTimeout(() => pct.focus(), 50);
}
async function facturerDevis(d) {
  const f = await api("GET", `/api/devis/${d.id}/facturation`);
  const deja = f.documents.filter(x => !x.genre && x.type !== "avoir");
  if (
    deja.length &&
    !confirm(
      `Le devis ${d.numero} a déjà une facture (${deja.map(x => (x.emise_le ? x.numero : "brouillon")).join(", ")}). En faire une autre ?`
    )
  )
    return;
  if (d.statut !== "accepte" && !confirm(`Le devis ${d.numero} n'est pas marqué « Accepté ». Le facturer quand même ?`)) return;
  const fa = await api("POST", "/api/factures", { devis_id: d.id });
  toast(
    "Facture créée (brouillon)" + (f.acomptes_ttc ? " : acomptes déduits" : "") + " — indiquez la date de fin des travaux, puis validez-la"
  );
  await aller("factures", fa.id);
}
async function nouvelleFactureLibre() {
  const fa = await api("POST", "/api/factures", {});
  DV.onglet = "client";
  await aller("factures", fa.id);
  setTimeout(() => {
    const i = $("#champ-client");
    if (i) i.focus();
  }, 80);
}

/* ---------- valider (numéroter) ---------- */
async function validerFacture(depuisListe) {
  const d = depuisListe || DV.courant;
  if (!depuisListe && DV.sale) await enregistrerDevis();
  const c = await api("GET", `/api/documents/${d.id}/controle`);
  const quoi = d.type === "avoir" ? "l'avoir" : "la facture";
  if (c.problemes.length) {
    ouvrirModale(
      "Avant de valider " + quoi,
      h(
        "div",
        {},
        h("p", {}, "Il manque encore :"),
        h(
          "ul",
          {},
          c.problemes.map(p => h("li", {}, p))
        )
      ),
      [h("button", { class: "btn principal", onclick: fermerModale }, "Compris")],
      { largeur: "min(560px, 94vw)" }
    );
    return;
  }
  const date = h("input", {
    type: "date",
    value: d.date_doc > aujourdhui() ? aujourdhui() : d.date_doc,
    min: c.derniere_date || "",
    max: aujourdhui(),
  });
  const avert = [];
  if (d.type === "facture" && !d.date_travaux)
    avert.push(
      d.genre === "acompte"
        ? "Date de début des travaux non indiquée."
        : d.genre === "situation"
          ? "Date de l'avancement des travaux non indiquée."
          : "Date de fin des travaux non indiquée (mention à faire figurer si elle diffère de la date de la facture)."
    );
  const cl = d.client_fige || d.client || {};
  if (cl.type === "professionnel" && !cl.siren)
    avert.push(
      "Client professionnel sans SIREN : il est obligatoire sur les factures entre entreprises (il sert aussi d'adresse électronique BT-49 de la facture Factur-X)."
    );
  else if (cl.type !== "professionnel" && !cl.email)
    avert.push("Client particulier sans e-mail : la facture Factur-X n'a pas d'adresse électronique (BT-49).");
  avert.push(...avertTvaReduite(d));
  ouvrirModale(
    "Valider " + quoi,
    h(
      "div",
      {},
      h(
        "p",
        {},
        h("b", {}, `${quoi[0].toUpperCase() + quoi.slice(1)} va recevoir le numéro ${c.numero}.`),
        d.type === "avoir"
          ? " Ensuite, il ne pourra plus être modifié ni supprimé."
          : " Ensuite, elle ne pourra plus être modifiée ni supprimée : pour la corriger, on fait un avoir."
      ),
      h("label", { class: "champ", style: "max-width:220px" }, h("span", {}, "Date de " + quoi), date),
      avert.length
        ? h(
            "div",
            { class: "aide alerte" },
            avert.map(a => h("div", {}, "⚠ " + a))
          )
        : null
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Pas encore"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              const r = await api("POST", `/api/documents/${d.id}/emettre`, { date_doc: date.value });
              fermerModale();
              toast(`${libelleFact(r)} ${accordFact(r, "validée")} ✓`);
              if (depuisListe) {
                await DV.rechargerListe();
                return;
              }
              DV.sale = false;
              await ouvrirDevis(r.id, DV.fiche);
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Valider : n° " + c.numero
      ),
    ],
    { largeur: "min(600px, 94vw)" }
  );
}

/* ---------- règlements ---------- */
async function fenetreReglements(d) {
  let deja = false; // (redessinée après un ajout : la fenêtre est remplacée, pas empilée)
  const dessiner = doc => {
    const remplacer = deja;
    deja = true;
    const date = h("input", { type: "date", value: aujourdhui() });
    const montant = h("input", {
      type: "text",
      class: "nombre",
      inputmode: "decimal",
      value: doc.reste > 0 ? versChamp(doc.reste) : "",
      style: "width:110px",
    });
    const mode = h(
      "select",
      {},
      MODES_REGLEMENT.map(([k, v]) => h("option", { value: k }, v))
    );
    const numero = h("input", {
      type: "text",
      class: "num-cheque cache",
      placeholder: "n° du chèque",
      title: "Imprimé sur le tampon « Payée » et dans « Facture acquittée par chèque n° … »",
    });
    const notes = h("input", { type: "text", placeholder: "remarque…" });
    mode.addEventListener("change", () => numero.classList.toggle("cache", mode.value !== "cheque"));
    const ajouter = async () => {
      try {
        const r = await api("POST", `/api/documents/${doc.id}/reglements`, {
          date_reglement: date.value,
          montant: nombre(montant.value),
          mode: mode.value,
          numero: numero.value,
          notes: notes.value,
        });
        apres(r);
      } catch (er) {
        erreur(er);
      }
    };
    const apres = r => {
      Object.assign(d, { reglements: r.reglements, paye: r.paye, reste: r.reste });
      dessiner(r);
      if (DV.courant && DV.courant.id === r.id) {
        Object.assign(DV.courant, { reglements: r.reglements, paye: r.paye, reste: r.reste });
      }
      if (FA.majApres) FA.majApres();
    };
    const lignes = (doc.reglements || []).map(x =>
      h(
        "tr",
        {},
        h("td", {}, dateFr(x.date_reglement)),
        h("td", {}, (MODES_REGLEMENT.find(m => m[0] === x.mode) || [0, x.mode])[1] + (x.numero ? " n° " + x.numero : "")),
        h("td", { class: "sous" }, x.notes || ""),
        h("td", { class: "prix" }, euros(x.montant)),
        h(
          "td",
          {},
          h(
            "button",
            {
              class: "icone danger",
              title: "Retirer ce règlement",
              onclick: async () => {
                if (!confirm("Retirer ce règlement ?")) return;
                try {
                  apres(await api("DELETE", "/api/reglements/" + x.id));
                } catch (er) {
                  erreur(er);
                }
              },
            },
            "✕"
          )
        )
      )
    );
    const etat = etatFacture(doc);
    ouvrirModale(
      "Règlements — " + libelleFact(doc),
      h(
        "div",
        {},
        h(
          "p",
          {},
          `Total ${euros(doc.totaux.total_ttc)} · payé ${euros(doc.paye || 0)} · `,
          h("b", {}, `reste ${euros(doc.reste || 0)}`),
          " ",
          h("span", { class: "puce etat-fact " + etat }, ETATS_FACTURE[etat]),
          doc.date_echeance ? h("span", { class: "sous" }, " · à payer au plus tard le " + dateFr(doc.date_echeance)) : null
        ),
        lignes.length
          ? h("table", { class: "resultats" }, h("tbody", {}, lignes))
          : h("p", { class: "sous" }, "Aucun règlement enregistré."),
        h("h3", {}, "Ajouter un règlement"),
        h(
          "div",
          { class: "ligne-reglement" },
          date,
          montant,
          h("span", {}, "€"),
          mode,
          numero,
          notes,
          h("button", { class: "btn principal", onclick: ajouter }, "Ajouter")
        ),
        h(
          "p",
          { class: "aide" },
          "Quand la facture est entièrement payée, {{acquittee}} écrit « Facture acquittée par … le … » dans la conclusion (réimpression)."
        )
      ),
      [
        h(
          "button",
          {
            class: "btn",
            onclick: () => {
              fermerModale();
              if (DV.courant && DV.courant.id === doc.id && !DV.vueTableau) ouvrirDevis(doc.id, DV.fiche).catch(erreur);
            },
          },
          "Fermer"
        ),
      ],
      { largeur: "min(720px, 94vw)", remplacer }
    );
  };
  dessiner(d.reglements ? d : await api("GET", "/api/documents/" + d.id));
}

/* ---------- corriger une facture validée ---------- */
function fenetreCorriger(f) {
  const choix = (titre, texte, action) =>
    h(
      "button",
      {
        class: "choix-correction",
        type: "button",
        onclick: () => {
          fermerModale();
          action().catch(erreur);
        },
      },
      h("b", {}, titre),
      h("span", {}, texte)
    );
  ouvrirModale(
    "Corriger " + libelleFact(f),
    h(
      "div",
      {},
      h(
        "p",
        { style: "margin-top:0" },
        "Une facture validée ne se modifie plus (obligation légale, et elle ne pourra plus l'être du tout une fois déposée sur la plateforme de facturation électronique)."
      ),
      h(
        "div",
        { class: "choix-corrections" },
        choix(
          "Corriger la facture",
          "Un avoir l'annule (validé tout de suite), et une copie modifiable s'ouvre : corrigez-la puis validez-la, elle prend le numéro suivant. Les règlements passent sur la nouvelle facture.",
          () => corrigerFacture(f)
        ),
        choix(
          "Faire un avoir seulement",
          "Pour annuler la facture sans la refaire, ou pour un remboursement ou une remise après coup (retirez les lignes qui ne sont pas concernées).",
          () => creerAvoir(f, true)
        ),
        choix(
          "Supprimer la facture",
          "Seulement si c'est la dernière validée et qu'elle n'a été envoyée ni à la plateforme agréée, ni au client : son numéro est repris par la prochaine facture.",
          () => supprimerFactureValidee(f, () => aller("factures"))
        )
      )
    ),
    [h("button", { class: "btn", onclick: fermerModale }, "Annuler")],
    { largeur: "min(640px, 94vw)" }
  );
}
async function corrigerFacture(f) {
  if (DV.sale) await enregistrerDevis();
  const r = await api("POST", `/api/documents/${f.id}/corriger`);
  toast(`Avoir ${r.avoir_numero} fait : corrigez la nouvelle facture puis validez-la`);
  await aller("factures", r.id);
}

/* ---------- avoir ---------- */
async function creerAvoir(f, sansQuestion) {
  if (
    !sansQuestion &&
    !confirm(
      `Créer un avoir sur ${libelleFact(f)} ?\n\nL'avoir reprend toute la facture (annulation complète). Pour un avoir partiel, retirez ou modifiez des lignes avant de le valider.`
    )
  )
    return;
  const av = await api("POST", `/api/documents/${f.id}/avoir`);
  toast("Avoir créé (brouillon) : vérifiez-le puis validez-le");
  await aller("factures", av.id);
}

/* ---------- liste des factures ---------- */
const FA = { q: "", filtre: "", periode: { type: "" } };
async function sectionFactures(zone, idAOuvrir) {
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  DV.fiche = fiche;
  DV.section = "factures";
  DV.afficherListe = afficherTableauFactures;
  DV.rechargerListe = async () => {
    DV.liste = await api("GET", "/api/documents?type=factures&q=" + encodeURIComponent(FA.q));
    if (DV.vueTableau && FA.majTableau) FA.majTableau();
  };
  avantDeQuitter = () => avantDeChangerDeDevis();
  if (idAOuvrir) await ouvrirDevis(idAOuvrir, fiche);
  else await afficherTableauFactures(fiche);
}
async function afficherTableauFactures(fiche) {
  fiche = fiche || DV.fiche;
  if (!(await avantDeChangerDeDevis())) return;
  DV.vueTableau = true;
  DV.courant = null;
  DV.liste = await api("GET", "/api/documents?type=factures&q=" + encodeURIComponent(FA.q));
  fiche.innerHTML = "";
  document.title = "Factures — DF artisan";
  const sorte = f => (f.type === "avoir" ? "Avoir" : f.genre === "acompte" ? "Acompte" : f.genre === "situation" ? "Situation" : "Facture");
  const t = tableauDonnees({
    id: "factures",
    tri: { cle: "date_doc", sens: -1 },
    colonnes: [
      {
        cle: "numero",
        titre: "N°",
        val: f => (f.emise_le ? ajouterA(h("span"), h("b", {}, f.numero), tagOrigine(f)) : h("span", { class: "sous" }, "Brouillon")),
        tri: f => (f.emise_le ? f.numero : "~"),
        decroissant: true,
      },
      { cle: "sorte", titre: "Type", val: sorte, tri: sorte },
      {
        cle: "date_doc",
        titre: "Date",
        val: f => dateFr(f.date_doc),
        decroissant: true,
        outil: () =>
          h(
            "button",
            {
              class: "outil-col" + (FA.periode && FA.periode.type ? " actif" : ""),
              type: "button",
              title: "Trier par date, choisir une période",
              onclick: e =>
                menuDates(
                  e.currentTarget,
                  FA,
                  () => FA.tableau,
                  () => FA.majTableau()
                ),
            },
            "⚙"
          ),
      },
      { cle: "client_nom", titre: "Client" },
      { cle: "objet", titre: "Objet" },
      { cle: "origine_numero", titre: "Origine", val: f => f.origine_numero || "", classe: "sous" },
      { cle: "ref_libre", titre: "Réf. libre", defaut: false },
      { cle: "chantier_adresse", titre: "Chantier", val: f => (f.chantier_adresse || "").split("\n")[0], classe: "sous", defaut: false },
      { cle: "total_ht", titre: "HT", val: f => euros(f.total_ht), classe: "d", decroissant: true },
      { cle: "total_ttc", titre: "TTC", val: f => euros(f.total_ttc), classe: "d", decroissant: true },
      { cle: "paye", titre: "Payé", val: f => (f.type === "avoir" ? "" : euros(f.paye)), classe: "d", defaut: false },
      {
        cle: "reste",
        titre: "Reste dû",
        val: f => (f.emise_le && f.type === "facture" && f.reste > 0.004 ? euros(f.reste) : ""),
        tri: f => (f.emise_le && f.type === "facture" ? f.reste : 0),
        classe: "d",
        decroissant: true,
      },
      {
        cle: "date_echeance",
        titre: "Échéance",
        val: f => (f.type === "facture" ? dateFr(f.date_echeance) : ""),
        classe: "sous",
        decroissant: true,
      },
      { cle: "etat", titre: "État", val: f => choixEtatFacture(f), tri: f => etatFacture(f) },
    ],
    classeLigne: f => "fact-" + etatFacture(f),
    doubleClic: true,
    clic: f => ouvrirDevis(f.id, fiche).catch(erreur),
    menu: (f, ev) => menuListeFactures(f, ev),
    vide: FA.q
      ? "Aucune facture ne correspond à la recherche."
      : "Aucune facture. Pour facturer un devis : bouton « Facturer ▾ » du devis. Pour une facture sans devis : « + Nouveau » à côté de Factures.",
  });
  FA.tableau = t;
  const resume = h("span", { class: "sous" });
  const etiquette = h("span", { class: "etiquette-periode cache" });
  FA.majTableau = () => {
    const p = FA.periode || {};
    etiquette.classList.toggle("cache", !p.type);
    const [du, au] = bornesPeriode(p);
    if (p.type)
      etiquette.replaceChildren(
        h(
          "span",
          {},
          p.type === "perso" ? (du ? dateFr(du) : "…") + " – " + (au ? dateFr(au) : "…") : (PERIODES.find(x => x[0] === p.type) || [])[1]
        ),
        h(
          "button",
          {
            class: "icone",
            type: "button",
            title: "Retirer la période",
            onclick: () => {
              FA.periode = { type: "" };
              FA.majTableau();
            },
          },
          "✕"
        )
      );
    const liste = DV.liste.filter(f => {
      const e = etatFacture(f);
      const ok =
        (!FA.filtre || (FA.filtre === "apayer" ? ["apayer", "partielle", "retard"].includes(e) : e === FA.filtre)) &&
        (!FA.sorte || sorte(f) === FA.sorte);
      return ok && (!du || (f.date_doc || "") >= du) && (!au || (f.date_doc || "").slice(0, 10) <= au);
    });
    t.maj(liste);
    const emises = liste.filter(f => f.emise_le);
    const ca = emises.reduce((s, f) => s + (f.type === "avoir" ? -1 : 1) * Number(f.total_ht || 0), 0);
    const du_ = emises.filter(f => f.type === "facture").reduce((s, f) => s + Math.max(0, Number(f.reste || 0)), 0);
    resume.textContent = `${liste.length} document(s) · facturé ${euros(ca)} HT (avoirs déduits) · reste dû ${euros(du_)}`;
  };
  FA.majApres = () => {
    if (DV.vueTableau) DV.rechargerListe();
  };
  // sorte de facture : boutons (toutes, normales, acomptes, situations) ; état : liste déroulante
  if (FA.sorte === "Avoir") FA.sorte = "";
  const filtres = h(
    "div",
    { class: "sous-onglets" },
    [
      ["", "Toutes"],
      ["Facture", "Normales"],
      ["Acompte", "Acomptes"],
      ["Situation", "Situations"],
    ].map(([k, v]) =>
      h(
        "button",
        {
          class: (FA.sorte || "") === k ? "actif" : "",
          onclick: e => {
            FA.sorte = k;
            filtres.querySelectorAll("button").forEach(b => b.classList.remove("actif"));
            e.currentTarget.classList.add("actif");
            FA.majTableau();
          },
        },
        v
      )
    )
  );
  const recherche = champRecherche(FA.q, "Rechercher (n°, client, objet, réf., ville)…", async q => {
    FA.q = q;
    await DV.rechargerListe();
  });
  const choixSorte = h(
    "select",
    { class: "choix-sorte", title: "Afficher seulement les factures dans cet état" },
    [
      ["", "Tous les états"],
      ["brouillon", "Brouillons"],
      ["apayer", "Envoyées"],
      ["retard", "En retard"],
      ["payee", "Payées"],
    ].map(([k, v]) => h("option", { value: k, selected: (FA.filtre || "") === k }, v))
  );
  choixSorte.addEventListener("change", () => {
    FA.filtre = choixSorte.value;
    FA.majTableau();
  });
  fiche.append(
    entetePage("Factures", recherche, filtres, choixSorte, etiquette, h("span", { class: "espace" }), resume),
    t.el,
    h(
      "p",
      { class: "aide" },
      "Double-clic sur une ligne : ouvrir la facture · facturer un devis : bouton « Facturer ▾ » dans le devis (acompte, situation, facture totale ou solde) · facture sans devis : « + Nouveau » · clic droit sur une ligne : règlements, PDF, corriger… · une facture validée ne se modifie plus : « Corriger… » l'annule par un avoir et en fait une copie à modifier."
    )
  );
  FA.majTableau();
  setTimeout(() => recherche.focus(), 30);
}
/** état d'une facture modifiable dans la liste : brouillon -> valider ; envoyée <-> payée (règlement du reste) */
function choixEtatFacture(f) {
  const e = etatFacture(f);
  if (["avoir", "annulee"].includes(e)) return h("span", { class: "puce etat-fact " + e }, ETATS_FACTURE[e]);
  const options =
    e === "brouillon"
      ? [
          ["brouillon", "Brouillon"],
          ["valider", "✓ Valider…"],
        ]
      : [
          [e === "payee" ? "apayer" : e, ETATS_FACTURE[e === "payee" ? "apayer" : e]],
          ["payee", "Payée"],
        ];
  const sel = h(
    "select",
    { class: "choix-etat etat-fact " + e, title: "Changer l'état de la facture" },
    options.map(([k, v]) => h("option", { value: k, selected: k === e }, v))
  );
  ["click", "mousedown", "contextmenu"].forEach(t => sel.addEventListener(t, ev => ev.stopPropagation()));
  sel.addEventListener("change", async () => {
    const v = sel.value;
    sel.value = e;
    try {
      if (v === "valider") return validerFacture(await api("GET", "/api/documents/" + f.id));
      const doc = await api("GET", "/api/documents/" + f.id);
      if (v === "payee") return fenetrePaye(doc);
      // « n'est plus payée » : on retire les règlements
      if (!confirm(`Retirer les règlements de ${libelleFact(doc)} (${euros(doc.paye)}) ? Elle repassera « Envoyée ».`)) return;
      for (const x of doc.reglements || []) await api("DELETE", "/api/reglements/" + x.id);
      toast("Règlements retirés");
      await DV.rechargerListe();
    } catch (er) {
      erreur(er);
    }
  });
  return sel;
}
/** marquer payée : un règlement du reste dû (date et mode à choisir) */
function fenetrePaye(doc) {
  const date = h("input", { type: "date", value: aujourdhui() });
  const mode = h(
    "select",
    {},
    MODES_REGLEMENT.map(([k, v]) => h("option", { value: k }, v))
  );
  ouvrirModale(
    "Facture payée — " + libelleFact(doc),
    h(
      "div",
      { class: "pile" },
      h("p", { style: "margin:0" }, `Règlement du reste dû : `, h("b", {}, euros(doc.reste))),
      h(
        "div",
        { class: "ligne-reglement" },
        h("label", { class: "champ" }, h("span", {}, "Payée le"), date),
        h("label", { class: "champ" }, h("span", {}, "Par"), mode)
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
              await api("POST", `/api/documents/${doc.id}/reglements`, {
                date_reglement: date.value,
                montant: doc.reste,
                mode: mode.value,
              });
              fermerModale();
              toast(libelleFact(doc) + " payée ✓");
              await DV.rechargerListe();
            } catch (er) {
              erreur(er);
            }
          },
        },
        "Enregistrer le paiement"
      ),
    ],
    { largeur: "min(460px, 94vw)" }
  );
}
function menuListeFactures(f, ev) {
  ouvrirMenuContextuel(ev.clientX, ev.clientY, [
    { titre: libelleFact(f) },
    { libelle: "Ouvrir", action: () => ouvrirDevis(f.id, DV.fiche).catch(erreur) },
    "-",
    { libelle: "Aperçu", action: () => apercu(f.id) },
    {
      libelle: "PDF" + (f.emise_le && f.origine !== "batifree" && f.origine !== "import" ? " (Factur-X)" : ""),
      action: () => exporterPdf(f.id),
    },
    "-",
    { libelle: "Règlements…", desactive: !f.emise_le || f.type !== "facture", action: () => fenetreReglements(f).catch(erreur) },
    { libelle: "Corriger…", desactive: !f.emise_le || f.type !== "facture", action: () => fenetreCorriger(f) },
    ...(modeEnvoiPa()
      ? [
          {
            libelle: f.envoi_pa_etat === "ok" ? "Renvoyer à la plateforme…" : "Envoyer à la plateforme…",
            desactive: !f.emise_le || f.origine === "batifree" || f.origine === "import",
            action: () => envoyerPa(f, () => DV.rechargerListe && DV.rechargerListe()).catch(erreur),
          },
        ]
      : []),
    "-",
    f.emise_le
      ? {
          libelle: "Supprimer…",
          danger: true,
          aide: "Seulement la dernière validée, si elle n'a été envoyée ni à la plateforme agréée ni au client",
          action: () => supprimerFactureValidee(f, () => DV.rechargerListe()).catch(erreur),
        }
      : {
          libelle: "Supprimer le brouillon",
          danger: true,
          action: async () => {
            if (!confirm("Supprimer ce brouillon ?")) return;
            try {
              await api("DELETE", "/api/documents/" + f.id);
              await DV.rechargerListe();
              toast("Brouillon supprimé");
            } catch (er) {
              erreur(er);
            }
          },
        },
  ]);
}
