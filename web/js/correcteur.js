/* =====================================================================
   CORRECTEUR (orthographe, grammaire, conjugaison) avec Grammalecte
   Grammalecte (Olivier R., licence GPL v3) est un programme SÉPARÉ, installé à part (Paramètres > Général) :
   le serveur de DF artisan le lance dans son propre processus et lui envoie les textes (/api/grammalecte/...).
   - bouton « ABC » : souligner les fautes (survol : raison et corrections), vérifier tout le document,
     soulignement rouge de Firefox oui / non ;
   - les champs vérifiés sont les zones de texte modifiables (désignations de l'étude, textes mis en forme).
   ===================================================================== */
const GL = { actif: false, etat: null, champs: new Map(), calque: null, bulle: null, attente: new Map(), observateur: null };

/* ---------- texte d'un champ modifiable, et position de chaque caractère dans la page ---------- */
function glTexte(z) {
  const blocs = [...z.children].filter(b => b.tagName === "DIV" || b.tagName === "P");
  const sources = blocs.length ? blocs : [z];
  let texte = "";
  const pos = [];
  sources.forEach((b, k) => {
    if (k) {
      texte += "\n";
      pos.push(null);
    }
    const w = document.createTreeWalker(b, NodeFilter.SHOW_TEXT);
    let n;
    while ((n = w.nextNode()))
      for (let i = 0; i < n.nodeValue.length; i++) {
        texte += n.nodeValue[i];
        pos.push({ n, i });
      }
  });
  return { texte, pos };
}
function glPlage(info, debut, fin) {
  const a = info.pos[debut],
    b = info.pos[fin - 1];
  if (!a || !b) return null;
  const r = document.createRange();
  r.setStart(a.n, a.i);
  r.setEnd(b.n, b.i + 1);
  return r;
}
const glChampsDe = racine =>
  [...(racine || document.getElementById("contenu") || document.body).querySelectorAll('[contenteditable="true"]')].filter(
    z => z.isConnected && !z.closest(".modale, .gl-bulle")
  );

/* ---------- appels au serveur ---------- */
async function glEtat(forcer) {
  if (!GL.etat || forcer) GL.etat = await api("GET", "/api/grammalecte/etat");
  return GL.etat;
}
// mots ajoutés au dictionnaire personnel (sigles, marques, termes du métier : DCL, Legrand…), gardés dans les paramètres
const glDico = () =>
  new Set([...(((PARAMS && PARAMS.correcteur) || {}).dico_perso || []), ...(((PARAMS && PARAMS.general) || {}).dico_perso || [])]); // (section à part : pas écrasée par la page Paramètres)
async function glAjouterAuDico(mot) {
  const l = [...glDico(), mot].filter((x, i, t) => t.indexOf(x) === i).sort((a, b) => a.localeCompare(b, "fr"));
  majVersionParams(await api("PUT", "/api/parametres", { correcteur: { dico_perso: l } }));
  PARAMS.correcteur = Object.assign(PARAMS.correcteur || {}, { dico_perso: l });
  for (const v of GL.champs.values()) v.fautes = v.fautes.filter(f => !(f.type === "orthographe" && f.mot === mot));
  glDessiner();
  toast(`« ${mot} » ajouté au dictionnaire`);
}
async function glVerifierTextes(textes) {
  const dico = glDico();
  return (await api("POST", "/api/grammalecte/verifier", { textes })).resultats.map((fs, k) =>
    fs.filter(f => !(f.type === "orthographe" && dico.has(textes[k].slice(f.debut, f.fin))))
  );
}

/* ---------- soulignement des fautes ---------- */
async function glVerifierChamps(champs) {
  champs = champs.filter(z => z.isConnected);
  if (!champs.length) return;
  const infos = champs.map(glTexte);
  const res = await glVerifierTextes(infos.map(i => i.texte));
  champs.forEach((z, k) =>
    GL.champs.set(z, { texte: infos[k].texte, fautes: res[k].map(f => Object.assign(f, { mot: infos[k].texte.slice(f.debut, f.fin) })) })
  );
  glDessiner();
}
function glDessiner() {
  // un calque par zone qui défile (la fiche) : les traits défilent avec le texte et passent SOUS les
  // en-têtes et la barre du bas qui restent collés (ils ne débordent plus sur les boutons Étude, Achats…)
  GL.calques = GL.calques || new Map();
  for (const c of GL.calques.values()) c.replaceChildren();
  if (!GL.actif) return;
  const calqueDe = z => {
    const cont = z.closest(".fiche") || document.body;
    let c = GL.calques.get(cont);
    if (!c || !c.isConnected) {
      c = h("div", { class: "gl-calque" + (cont === document.body ? "" : " dans-fiche") });
      cont.append(c);
      GL.calques.set(cont, c);
    }
    return { c, cont };
  };
  for (const [z, v] of [...GL.champs]) {
    if (!z.isConnected) {
      GL.champs.delete(z);
      continue;
    }
    const info = glTexte(z);
    if (info.texte !== v.texte) continue; // modifié depuis : revérifié dans un instant
    const visible = z.getBoundingClientRect();
    if (!visible.width && !visible.height) continue;
    const { c, cont } = calqueDe(z);
    const rc0 = cont === document.body ? { left: -scrollX, top: -scrollY } : cont.getBoundingClientRect();
    const dx = cont === document.body ? 0 : cont.scrollLeft - rc0.left,
      dy = cont === document.body ? 0 : cont.scrollTop - rc0.top;
    for (const f of v.fautes) {
      const r = glPlage(info, f.debut, f.fin);
      f.rects = [];
      if (!r) continue;
      for (const rc of r.getClientRects()) {
        f.rects.push({ x: rc.left + scrollX, y: rc.top + scrollY, l: rc.width, h: rc.height });
        const x = cont === document.body ? rc.left + scrollX : rc.left + dx,
          y = cont === document.body ? rc.bottom + scrollY : rc.bottom + dy;
        c.append(
          h("div", {
            class: "gl-trait " + (f.type === "orthographe" ? "ortho" : "gram"),
            style: `left:${x}px;top:${y - 3}px;width:${rc.width}px`,
          })
        );
      }
    }
  }
}
let glDessinPrevu = false;
const glRedessiner = () => {
  if (glDessinPrevu || !GL.actif) return;
  glDessinPrevu = true;
  requestAnimationFrame(() => {
    glDessinPrevu = false;
    glDessiner();
  });
};
function glPlanifier(z, delai) {
  clearTimeout(GL.attente.get(z));
  GL.attente.set(
    z,
    setTimeout(() => {
      GL.attente.delete(z);
      if (GL.actif) glVerifierChamps([z]).catch(() => {});
    }, delai)
  );
}
async function glActiver(oui) {
  if (oui) {
    const e = await glEtat(true);
    if (!e.installe) {
      fenetreInstallerGrammalecte();
      return;
    }
  }
  GL.actif = !!oui;
  try {
    localStorage.setItem("dfa_gl_souligner", oui ? "1" : "0");
  } catch (er) {
    /* */
  }
  if (!oui) {
    GL.champs.clear();
    glCacherBulle();
    glDessiner();
    if (GL.observateur) GL.observateur.disconnect();
    return;
  }
  toast("Recherche des fautes…");
  await glVerifierChamps(glChampsDe());
  // champs dessinés plus tard (autre onglet, étude redessinée) : vérifiés à leur arrivée
  if (!GL.observateur)
    GL.observateur = new MutationObserver(() => {
      if (!GL.actif) return;
      const nouveaux = glChampsDe().filter(z => !GL.champs.has(z) && !GL.attente.has(z));
      nouveaux.forEach(z => glPlanifier(z, 500));
      glRedessiner();
    });
  GL.observateur.observe(document.getElementById("contenu") || document.body, { childList: true, subtree: true });
}
document.addEventListener(
  "input",
  e => {
    if (!GL.actif) return;
    const z = e.target.closest && e.target.closest('[contenteditable="true"]');
    if (z && !z.closest(".modale")) {
      glRedessiner();
      glPlanifier(z, 900);
    }
  },
  true
);
addEventListener("scroll", glRedessiner, true);
addEventListener("resize", glRedessiner);

/* ---------- bulle au survol : raison et corrections ---------- */
function glCacherBulle() {
  if (GL.bulle) {
    GL.bulle.remove();
    GL.bulle = null;
  }
}
function glFauteSous(x, y) {
  for (const [z, v] of GL.champs)
    for (const f of v.fautes) {
      if ((f.rects || []).some(r => x >= r.x - 1 && x <= r.x + r.l + 1 && y >= r.y - 1 && y <= r.y + r.h + 3)) return { z, f };
    }
  return null;
}
let glMinuterie = null;
document.addEventListener("mousemove", e => {
  if (!GL.actif || !GL.champs.size) return;
  if (GL.bulle && GL.bulle.contains(e.target)) {
    clearTimeout(glMinuterie);
    return;
  }
  let t = glFauteSous(e.pageX, e.pageY);
  if (t && !t.z.contains(document.elementFromPoint(e.clientX, e.clientY))) t = null; // (mot caché sous un en-tête collé)
  if (t && GL.bulle && GL.bulle.faute === t.f) {
    clearTimeout(glMinuterie);
    return;
  }
  if (!t) {
    clearTimeout(glMinuterie);
    glMinuterie = setTimeout(glCacherBulle, 350);
    return;
  }
  clearTimeout(glMinuterie);
  glCacherBulle();
  const r = t.f.rects[0];
  const b = h(
    "div",
    { class: "gl-bulle", style: `left:${r.x}px;top:${r.y + r.h + 4}px` },
    h(
      "div",
      { class: "gl-type " + (t.f.type === "orthographe" ? "ortho" : "gram") },
      t.f.type === "orthographe" ? "Orthographe" : "Grammaire"
    ),
    h("div", { class: "gl-msg" }, t.f.message),
    h(
      "div",
      { class: "gl-sugg" },
      t.f.suggestions.length
        ? t.f.suggestions.map(s =>
            h(
              "button",
              {
                class: "btn petit principal",
                type: "button",
                onclick: () => {
                  glCacherBulle();
                  glCorriger(t.z, t.f, s);
                },
              },
              s
            )
          )
        : h("span", { class: "sous" }, "Pas de correction proposée.")
    ),
    h(
      "div",
      { style: "margin-top:4px" },
      h(
        "button",
        {
          class: "btn petit",
          type: "button",
          onclick: () => {
            const v = GL.champs.get(t.z);
            if (v) v.fautes = v.fautes.filter(x => x !== t.f);
            glCacherBulle();
            glDessiner();
          },
        },
        "Ignorer"
      ),
      t.f.type === "orthographe"
        ? h(
            "button",
            {
              class: "btn petit",
              type: "button",
              style: "margin-left:4px",
              title: "Ne plus jamais signaler ce mot (sigle, marque, terme du métier)",
              onclick: () => {
                glCacherBulle();
                glAjouterAuDico(t.f.mot).catch(erreur);
              },
            },
            "Ajouter au dictionnaire"
          )
        : null
    )
  );
  b.faute = t.f;
  document.body.append(b);
  GL.bulle = b;
  const rb = b.getBoundingClientRect();
  if (rb.right > innerWidth - 8) b.style.left = Math.max(8, r.x - (rb.right - innerWidth) - 8) + "px";
});

/* ---------- corriger : remplace le mot dans le champ (comme une frappe : Ctrl+Z possible, enregistrement normal) ---------- */
function glCorriger(z, f, remplacement, sansVerif) {
  const info = glTexte(z);
  if (info.texte.slice(f.debut, f.fin) !== f.mot) {
    if (!sansVerif) glPlanifier(z, 50);
    return false;
  }
  const r = glPlage(info, f.debut, f.fin);
  if (!r) return false;
  z.focus();
  const sel = getSelection();
  sel.removeAllRanges();
  sel.addRange(r);
  document.execCommand("insertText", false, remplacement);
  if (!sansVerif && GL.actif) glPlanifier(z, 300);
  return true;
}

/* ---------- fenêtre : toutes les fautes du document ---------- */
async function fenetreVerifierDocument() {
  const e = await glEtat(true);
  if (!e.installe) {
    fenetreInstallerGrammalecte();
    return;
  }
  const champs = glChampsDe();
  if (!champs.length) {
    toast("Aucun texte modifiable à vérifier ici.", true);
    return;
  }
  const casesType = {
    orthographe: h("input", { type: "checkbox", checked: true }),
    grammaire: h("input", { type: "checkbox", checked: true }),
  };
  const corps = h("tbody");
  const resume = h("span", { class: "sous" });
  let lignes = [],
    choisie = null;
  const nomChamp = z => {
    const tr = z.closest("tr");
    const num = tr && tr.querySelector("td.num");
    if (num && num.textContent.trim()) return "Ligne " + num.textContent.trim();
    const lab = z.closest("label, .champ, .bloc-texte");
    const t = lab && lab.querySelector("span, h3, .titre-cadre");
    return t ? t.textContent.trim().slice(0, 30) : "Texte";
  };
  const extrait = (texte, f) => {
    const a = Math.max(0, f.debut - 35),
      b = Math.min(texte.length, f.fin + 35);
    return h(
      "span",
      {},
      (a ? "…" : "") + texte.slice(a, f.debut).replace(/\n/g, " ⏎ "),
      h("b", { class: "gl-faute-txt " + (f.type === "orthographe" ? "ortho" : "gram") }, texte.slice(f.debut, f.fin)),
      texte.slice(f.fin, b).replace(/\n/g, " ⏎ ") + (b < texte.length ? "…" : "")
    );
  };
  const dessiner = () => {
    const vues = lignes.filter(l => casesType[l.f.type].checked && !l.fait);
    resume.textContent = vues.length ? `${vues.length} faute(s)` : "Aucune faute trouvée.";
    corps.replaceChildren(
      ...vues.map(l => {
        const choix = h("select", {}, [
          ...l.f.suggestions.map(s => h("option", { value: s }, s)),
          h("option", { value: "" }, "(ne pas corriger)"),
        ]);
        choix.value = l.correction ?? (l.f.suggestions[0] || "");
        choix.addEventListener("change", () => {
          l.correction = choix.value;
        });
        l.correction = choix.value;
        const tr = h(
          "tr",
          {
            class: l === choisie ? "choisie" : "",
            onclick: ev => {
              if (ev.target.closest("select, input")) return;
              choisie = l;
              corps.querySelectorAll("tr.choisie").forEach(x => x.classList.remove("choisie"));
              tr.classList.add("choisie");
              l.z.scrollIntoView({ block: "center" });
            },
          },
          h(
            "td",
            {},
            (() => {
              const c = h("input", { type: "checkbox", checked: l.coche !== false });
              c.addEventListener("change", () => {
                l.coche = c.checked;
              });
              return c;
            })()
          ),
          h("td", { style: "white-space:nowrap" }, l.nom),
          h("td", {}, extrait(l.texte, l.f)),
          h("td", { class: "sous" }, l.f.message),
          h("td", {}, choix)
        );
        return tr;
      })
    );
  };
  const charger = async () => {
    corps.replaceChildren(h("tr", {}, h("td", { colspan: 5, class: "sous" }, "Vérification…")));
    const infos = champs.filter(z => z.isConnected).map(z => ({ z, info: glTexte(z) }));
    const res = await glVerifierTextes(infos.map(x => x.info.texte));
    lignes = [];
    infos.forEach((x, k) =>
      res[k].forEach(f => {
        f.mot = x.info.texte.slice(f.debut, f.fin);
        lignes.push({ z: x.z, nom: nomChamp(x.z), texte: x.info.texte, f });
      })
    );
    choisie = null;
    dessiner();
  };
  const appliquer = async liste => {
    // dans chaque champ, de la fin vers le début : les positions des fautes précédentes restent justes
    const parChamp = new Map();
    liste
      .filter(l => l.correction)
      .forEach(l => {
        if (!parChamp.has(l.z)) parChamp.set(l.z, []);
        parChamp.get(l.z).push(l);
      });
    let n = 0;
    for (const [z, ls] of parChamp) {
      ls.sort((a, b) => b.f.debut - a.f.debut);
      let fin = Infinity;
      for (const l of ls) {
        if (l.f.fin <= fin && glCorriger(z, l.f, l.correction, true)) {
          n++;
          fin = l.f.debut;
        }
      }
      z.blur();
    }
    toast(n + " correction(s) faite(s)");
    await charger();
    if (GL.actif) glVerifierChamps(glChampsDe()).catch(() => {});
  };
  ouvrirModale(
    "Vérifier l'orthographe et la grammaire",
    h(
      "div",
      { class: "pile" },
      h(
        "div",
        { style: "display:flex;gap:16px;align-items:center;flex-wrap:wrap" },
        h("label", { class: "case" }, casesType.orthographe, h("span", { class: "gl-faute-txt ortho" }, "Orthographe")),
        h("label", { class: "case" }, casesType.grammaire, h("span", { class: "gl-faute-txt gram" }, "Grammaire et conjugaison")),
        h("span", { class: "espace" }),
        resume
      ),
      h(
        "div",
        { class: "gl-liste" },
        h(
          "table",
          { class: "resultats" },
          h(
            "thead",
            {},
            h("tr", {}, h("th", {}, ""), h("th", {}, "Où"), h("th", {}, "Extrait"), h("th", {}, "Raison"), h("th", {}, "Correction"))
          ),
          corps
        )
      ),
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "Clic sur une ligne : la montrer dans le devis. Les corrections se font comme une frappe (Ctrl+Z dans le champ pour revenir en arrière). Correcteur : Grammalecte (programme séparé, licence GPL v3)."
      )
    ),
    [
      h("button", { class: "btn", onclick: () => charger().catch(erreur) }, "⟳ Revérifier"),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            if (!choisie) {
              toast("Cliquez d'abord sur une ligne.", true);
              return;
            }
            appliquer([choisie]).catch(erreur);
          },
        },
        "Corriger la ligne choisie"
      ),
      h(
        "button",
        { class: "btn", onclick: () => appliquer(lignes.filter(l => casesType[l.f.type].checked && l.coche !== false)).catch(erreur) },
        "Corriger les lignes cochées"
      ),
      h(
        "button",
        { class: "btn principal", onclick: () => appliquer(lignes.filter(l => casesType[l.f.type].checked)).catch(erreur) },
        "Tout corriger"
      ),
      h("button", { class: "btn", onclick: fermerModale }, "Fermer"),
    ],
    { largeur: "min(1100px, 96vw)" }
  );
  Object.values(casesType).forEach(c => c.addEventListener("change", dessiner));
  await charger();
}

/* ---------- soulignement rouge de Firefox (son propre correcteur) ---------- */
function glCorrecteurNavigateur(oui) {
  if (oui === undefined) {
    try {
      oui = localStorage.getItem("dfa_spellcheck_navigateur") !== "0";
    } catch (e) {
      oui = true;
    }
  } else {
    try {
      localStorage.setItem("dfa_spellcheck_navigateur", oui ? "1" : "0");
    } catch (e) {
      /* */
    }
  }
  document.body.setAttribute("spellcheck", oui ? "true" : "false");
  return oui;
}
glCorrecteurNavigateur();

/* ---------- bouton « ABC » ---------- */
function boutonCorrecteur() {
  const b = h(
    "button",
    { class: "btn bouton-abc", type: "button", title: "Correcteur orthographique / grammaire (Grammalecte)" },
    h("span", {}, "ABC")
  );
  b.addEventListener("click", () => {
    const r = b.getBoundingClientRect();
    let navigateur = true;
    try {
      navigateur = localStorage.getItem("dfa_spellcheck_navigateur") !== "0";
    } catch (e) {
      /* */
    }
    ouvrirMenuContextuel(r.left, r.bottom, [
      {
        libelle: (GL.actif ? "✓ " : "") + "Souligner les fautes (survol : raison et corrections)",
        action: () => glActiver(!GL.actif).catch(erreur),
      },
      { libelle: "Vérifier tout le document…", action: () => fenetreVerifierDocument().catch(erreur) },
      "-",
      { libelle: (navigateur ? "✓ " : "") + "Soulignement rouge de Firefox", action: () => glCorrecteurNavigateur(!navigateur) },
      { libelle: "Installer / mettre à jour Grammalecte…", action: () => fenetreInstallerGrammalecte() },
    ]);
  });
  return b;
}
// soulignement gardé d'une fois sur l'autre
setTimeout(() => {
  try {
    if (localStorage.getItem("dfa_gl_souligner") === "1")
      glEtat()
        .then(e => {
          if (e.installe) glActiver(true);
        })
        .catch(() => {});
  } catch (e) {
    /* */
  }
}, 2500);

/* ---------- installation (Paramètres > Général, ou au premier usage) ---------- */
function fenetreInstallerGrammalecte(apres) {
  const fichier = champChemin(
    "Ou le fichier .zip déjà téléchargé",
    "",
    "zipgl",
    "Version « serveur / CLI » de Grammalecte, par exemple Grammalecte-fr-v2.3.0.zip."
  );
  const etat = h("p", { class: "sous" }, "…");
  glEtat(true)
    .then(e => {
      etat.textContent = e.installe ? `Installé (version ${e.version || "?"}), dans ${e.dossier}.` : "Pas encore installé.";
    })
    .catch(() => {});
  const installer = async chemin => {
    etat.textContent = chemin ? "Installation…" : "Téléchargement et installation (environ 6 Mo)…";
    try {
      const e = await api("POST", "/api/grammalecte/installer", chemin ? { chemin } : {});
      GL.etat = e;
      fermerModale();
      toast(`Grammalecte ${e.version} installé`);
      if (apres) apres();
    } catch (er) {
      etat.textContent = er.message;
    }
  };
  ouvrirModale(
    "Correcteur Grammalecte",
    h(
      "div",
      { class: "pile" },
      h(
        "p",
        { style: "margin-top:0" },
        "Grammalecte vérifie l'orthographe, la grammaire et la conjugaison, hors connexion une fois installé. ",
        "C'est un programme séparé, d'Olivier R., sous licence GPL v3, téléchargé depuis son site officiel (grammalecte.net) : il n'est pas fourni avec DF artisan."
      ),
      etat,
      fichier.el
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Fermer"),
      h(
        "button",
        {
          class: "btn",
          onclick: () => {
            if (!fichier.input.value.trim()) {
              toast("Choisissez d'abord le fichier .zip.", true);
              return;
            }
            installer(fichier.input.value.trim());
          },
        },
        "Installer depuis le fichier .zip"
      ),
      h("button", { class: "btn principal", onclick: () => installer("") }, "Télécharger et installer"),
    ],
    { largeur: "min(640px, 94vw)" }
  );
}

/* ---------- dictionnaire personnel : voir, ajouter, retirer des mots ---------- */
function fenetreDicoPerso() {
  let mots = [...glDico()];
  const liste = h("div", { class: "gl-dico" });
  const saisie = h("input", { type: "text", placeholder: "Nouveau mot (ex. DCL, Legrand)" });
  const dessiner = () =>
    liste.replaceChildren(
      ...(mots.length
        ? mots.map(m =>
            h(
              "span",
              { class: "puce", style: "display:inline-flex;align-items:center;gap:4px;margin:2px" },
              m,
              h(
                "button",
                {
                  class: "icone",
                  title: "Retirer du dictionnaire",
                  onclick: () => {
                    mots = mots.filter(x => x !== m);
                    dessiner();
                  },
                },
                "✕"
              )
            )
          )
        : [h("p", { class: "sous" }, "Aucun mot. Ils s'ajoutent par « Ajouter au dictionnaire » dans la bulle d'une faute, ou ici.")])
    );
  const ajouter = () => {
    const m = saisie.value.trim();
    if (m && !mots.includes(m)) {
      mots.push(m);
      mots.sort((a, b) => a.localeCompare(b, "fr"));
    }
    saisie.value = "";
    dessiner();
    saisie.focus();
  };
  saisie.addEventListener("keydown", e => {
    if (e.key === "Enter") {
      e.preventDefault();
      ajouter();
    }
  });
  dessiner();
  ouvrirModale(
    "Dictionnaire personnel du correcteur",
    h(
      "div",
      { class: "pile" },
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "Ces mots ne sont jamais signalés comme fautes d'orthographe (majuscules respectées). « Ignorer » dans la bulle, lui, ne vaut que jusqu'à la prochaine vérification."
      ),
      h("div", { style: "display:flex;gap:6px" }, saisie, h("button", { class: "btn", onclick: ajouter }, "Ajouter")),
      liste
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: async () => {
            try {
              majVersionParams(await api("PUT", "/api/parametres", { correcteur: { dico_perso: mots } }));
              PARAMS.correcteur = Object.assign(PARAMS.correcteur || {}, { dico_perso: mots });
              fermerModale();
              toast("Dictionnaire enregistré");
              if (GL.actif) glVerifierChamps(glChampsDe()).catch(() => {});
            } catch (e) {
              erreur(e);
            }
          },
        },
        "Enregistrer"
      ),
    ],
    { largeur: "min(620px, 94vw)" }
  );
  setTimeout(() => saisie.focus(), 30);
}

/* ---------- couleurs du soulignement (Paramètres > Général > Correcteur) ---------- */
const GL_COULEURS = { ortho: "#dc2626", gram: "#d97706" };
function glAppliquerCouleurs(c) {
  c = c || (PARAMS && PARAMS.correcteur) || {};
  document.documentElement.style.setProperty("--gl-ortho", c.couleur_ortho || GL_COULEURS.ortho);
  document.documentElement.style.setProperty("--gl-gram", c.couleur_gram || GL_COULEURS.gram);
}
function choixCouleursCorrecteur() {
  const c = (PARAMS && PARAMS.correcteur) || {};
  const champ = (cle, lib, def) => {
    const i = h("input", { type: "color", value: c[cle] || def, style: "width:46px;height:28px;padding:1px" });
    i.addEventListener("input", () => glAppliquerCouleurs(Object.assign({}, (PARAMS && PARAMS.correcteur) || {}, { [cle]: i.value })));
    i.addEventListener("change", async () => {
      try {
        majVersionParams(await api("PUT", "/api/parametres", { correcteur: { [cle]: i.value } }));
        PARAMS.correcteur = Object.assign(PARAMS.correcteur || {}, { [cle]: i.value });
        glAppliquerCouleurs();
        glDessiner();
      } catch (e) {
        erreur(e);
      }
    });
    return h("label", { style: "display:inline-flex;align-items:center;gap:6px" }, i, lib);
  };
  return h(
    "span",
    { style: "display:inline-flex;gap:14px;align-items:center" },
    h("span", { class: "sous" }, "Soulignement :"),
    champ("couleur_ortho", "orthographe", GL_COULEURS.ortho),
    champ("couleur_gram", "grammaire", GL_COULEURS.gram)
  );
}
