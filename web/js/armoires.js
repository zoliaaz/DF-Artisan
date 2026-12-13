"use strict";
/* Installations à plusieurs tableaux (armoires) : regroupement, alimentation d'une armoire par une autre (ou une
   source), schéma synoptique imprimable. Pour le module Tableaux électriques (genre
   « etiquettes »). Les tableaux sont lus
   dans la forme du format Tiquettes (etVersTiquettes), pour le synoptique et les départs. */

/* ---------- armoires d'une installation : hiérarchie, alimentation, schéma synoptique ---------- */
/** liste des tableaux rangée par installation (mêmes règles que les onglets : même devis, même client sans devis,
 *  ou reliés par « + Armoire » / plan → tableaux) ; dans une installation : de la tête vers les divisionnaires */
/** bouton « 🗑 Supprimer les N tableaux… » d'une installation de la liste (après confirmation, puis la liste est refaite) */
function boutonSupprimerInstallation(groupe, quoi, apres) {
  return h(
    "button",
    {
      class: "btn petit danger",
      style: "float:right;font-weight:400",
      title: "Supprimer tous les tableaux de cette installation",
      onclick: async e => {
        e.stopPropagation();
        const noms = groupe.map(x => "• " + (x.t.nom || "Tableau")).join("\n");
        if (!(await demanderOui("Supprimer ces " + groupe.length + " " + quoi + " ? C'est définitif.\n" + noms))) return;
        try {
          for (const x of groupe) await api("DELETE", "/api/plans/" + x.t.id);
          toast(groupe.length + " " + quoi + " supprimés.");
        } catch (err) {
          erreur(err);
        }
        apres();
      },
    },
    "🗑 Supprimer les " + groupe.length + " " + quoi + "…"
  );
}
function installationsDe(liste) {
  const pere = new Map();
  const trouve = k => {
    while (pere.get(k) !== k) {
      pere.set(k, pere.get(pere.get(k)));
      k = pere.get(k);
    }
    return k;
  };
  const union = (a, b) => {
    [a, b].forEach(k => {
      if (!pere.has(k)) pere.set(k, k);
    });
    const ra = trouve(a),
      rb = trouve(b);
    if (ra !== rb) pere.set(ra, rb);
  };
  for (const t of liste) {
    const k = "t" + t.id;
    union(k, k);
    if (t.armoire_groupe) union(k, String(t.armoire_groupe));
    if (t.armoire_parent) union(k, "t" + t.armoire_parent);
    if (t.document_id) union(k, "d" + t.document_id);
    else if (t.client_id) union(k, "c" + t.client_id);
  }
  const groupes = new Map();
  for (const t of liste) {
    const r = trouve("t" + t.id);
    if (!groupes.has(r)) groupes.set(r, []);
    groupes.get(r).push(t);
  }
  return [...groupes.values()].map(g => {
    const ids = new Set(g.map(t => t.id)),
      enf = id =>
        g.filter(t => t.armoire_parent === id).sort((a, b) => String(a.nom).localeCompare(String(b.nom), "fr", { numeric: true }));
    const res = [],
      vus = new Set(),
      aj = (t, prof) => {
        if (vus.has(t.id)) return;
        vus.add(t.id);
        res.push({ t, prof });
        enf(t.id).forEach(c => aj(c, prof + 1));
      };
    g.filter(t => !t.armoire_parent || !ids.has(t.armoire_parent)).forEach(t => aj(t, 0));
    g.forEach(t => aj(t, 0));
    return res;
  });
}
/** tableaux de la même installation (même devis, sinon même client ; sinon celui-ci seul), avec leurs données */
async function armoiresDe(p) {
  const genre = "etiquettes";
  const liste = await api("GET", "/api/plans?genre=" + genre);
  // (même devis, sinon même client sans devis, sinon même installation faite depuis un plan : « groupe »)
  // (sans client ni devis : « groupe » = « t » + id de l'armoire de tête, donné par « + Armoire »)
  const grp = (p.armoire && p.armoire.groupe) || "t" + p.id;
  const memes = liste.filter(
    t =>
      t.id === p.id ||
      t.armoire_groupe === grp ||
      "t" + t.id === grp ||
      (p.document_id ? t.document_id === p.document_id : p.client_id ? t.client_id === p.client_id && !t.document_id : false)
  );
  // (module maison : ses sources — disjoncteur de branchement, compteur — proposées pour alimenter une armoire)
  const sourcesEt = t =>
    ((t.donnees || {}).rangees || [])
      .flatMap(r => r.modules || [])
      .filter(m => m && m.rep && ["agcp", "compteur"].includes(typeof etAppareil === "function" ? etAppareil(m) : m.appareil))
      .map(m => ({
        id: m.rep,
        name: (typeof etAppareil === "function" && etAppareil(m) === "compteur" ? "Compteur" : "Disjoncteur de branchement") + " " + m.rep,
        current: String(m.calibre || "").replace(/\s+/g, ""),
      }));
  const complets = (await Promise.all(memes.map(t => api("GET", "/api/plans/" + t.id).catch(() => null)))).filter(Boolean).map(t => ({
    id: t.id,
    nom: t.nom,
    genre,
    armoire: (t.donnees || {}).armoire || null,
    // (module maison : ses rangées lues dans la forme de Tiquettes — départs, synoptique)
    switchboard:
      typeof etVersTiquettes === "function" && t.donnees && t.donnees.rangees
        ? {
            ...etVersTiquettes(t.nom, { ...t.donnees, format: { pas: 18, hauteur: 30, modules: 13, ...(t.donnees.format || {}) } }, true),
            sources: sourcesEt(t),
          }
        : null,
    modifie_le: t.modifie_le,
  }));
  const prof = t => {
    let n = 0,
      x = t;
    while (x && x.armoire && x.armoire.parent && n < 20) {
      x = complets.find(y => y.id === x.armoire.parent);
      n++;
    }
    return n;
  };
  return complets.sort((a, b) => prof(a) - prof(b) || String(a.nom).localeCompare(String(b.nom), "fr", { numeric: true }));
}
const batimentDe = t => String((t.armoire && t.armoire.batiment) || "").trim();
/** modules d'un tableau qui peuvent alimenter une autre armoire (disjoncteurs, interrupteurs…) */
const departsDe = swb =>
  ((swb && swb.rows) || [])
    .flat()
    .filter(
      m =>
        m &&
        !m.free &&
        m.id &&
        m.appareil !== "etiquette" &&
        ["q", "dd", "id", "o", "kc", "sa", "sw", "fus", "i", "cc", "cpt"].includes(m.func || "q")
    );
const libDepart = m =>
  [m.id, m.current, String(m.text || "").replace(/\n/g, " "), String(m.desc || "").replace(/\n/g, " ")].filter(Boolean).join(" · ");
async function fenetreAlimentation(p, groupe, apres) {
  const moi = groupe.find(t => t.id === p.id);
  const autres = groupe.filter(t => t.id !== p.id && !descendDe(t, p.id, groupe));
  // (sources de toutes les armoires de l'installation — disjoncteurs de branchement, compteurs — : une source d'un
  //  tableau sert aux autres)
  const sources = [];
  for (const [tid, sw] of [[p.id, (moi || {}).switchboard], ...groupe.filter(t => t.id !== p.id).map(t => [t.id, t.switchboard])])
    for (const x of (sw || {}).sources || [])
      if (x && (x.id || x.name) && !sources.some(y => libSource(y) === libSource(x)))
        sources.push({ ...x, _t: tid, _cle: tid + ":" + (x.id || x.name) });
  function libSource(x) {
    return [x.name || x.label || x.id, x.current, x.pole].filter(Boolean).join(" ");
  }
  const selA = h(
    "select",
    {},
    h("option", { value: "" }, "— armoire de tête (réseau) —"),
    autres.length
      ? h(
          "optgroup",
          { label: "Armoires" },
          autres.map(t => h("option", { value: t.id }, t.nom || "Tableau"))
        )
      : null,
    h(
      "optgroup",
      { label: "Sources d'alimentation" },
      sources.map(x =>
        h(
          "option",
          { value: "s:" + x._cle },
          libSource(x) + (x._t !== p.id ? " (" + ((groupe.find(t => t.id === x._t) || {}).nom || "autre armoire") + ")" : "")
        )
      ),
      h("option", { value: "libre" }, "Autre source (disjoncteur sans armoire…)")
    )
  );
  const srcLibre = h("input", {
    type: "text",
    placeholder: "ex. Compteur Linky, Tarif jaune, Disjoncteur de branchement, Panneaux solaires",
  });
  const selD = h("select", {});
  const majD = () => {
    const t = /^\d+$/.test(selA.value) && groupe.find(x => x.id === Number(selA.value));
    const ds = t ? departsDe(t.switchboard) : [];
    selD.replaceChildren(
      h("option", { value: "" }, ds.length ? "— départ —" : "(aucun disjoncteur dans cette armoire)"),
      ...ds.map(m => h("option", { value: m.id }, libDepart(m)))
    );
    selD.disabled = !t;
  };
  const srcA = moi && moi.armoire && !moi.armoire.parent && moi.armoire.source;
  const srcTrouvee =
    srcA &&
    sources.find(x => (srcA.tableau ? x._cle === srcA.tableau + ":" + srcA.id : (x.id || x.name) === srcA.id) || libSource(x) === srcA.nom);
  selA.value =
    moi && moi.armoire && moi.armoire.parent ? String(moi.armoire.parent) : srcA ? (srcTrouvee ? "s:" + srcTrouvee._cle : "libre") : "";
  if (srcA && selA.value === "libre") srcLibre.value = srcA.nom || "";
  const ligneLibre = h("label", { class: "champ" }, h("span", {}, "Source"), srcLibre);
  const majL = () => {
    ligneLibre.style.display = selA.value === "libre" ? "" : "none";
  };
  selA.addEventListener("change", majL);
  majL();
  majD();
  if (moi && moi.armoire && moi.armoire.depart) selD.value = moi.armoire.depart;
  selA.addEventListener("change", majD);
  const nomA = h("input", { type: "text", value: p.nom || "", placeholder: "TGBT, TD garage…" });
  const bats = [...new Set(groupe.map(batimentDe).filter(Boolean))];
  const bat = h("input", {
    type: "text",
    value: moi ? batimentDe(moi) : "",
    list: "liste-batiments",
    placeholder: "ex. Maison, Garage, Atelier, Bâtiment B",
  });
  const sansCoffret = h("input", { type: "checkbox", checked: !!(moi && moi.armoire && moi.armoire.sans_coffret) });
  ouvrirModale(
    "Armoire « " + (p.nom || "Tableau") + " »",
    h(
      "div",
      { class: "pile" },
      h(
        "datalist",
        { id: "liste-batiments" },
        bats.map(b => h("option", { value: b }))
      ),
      h(
        "div",
        { class: "deux" },
        h("label", { class: "champ" }, h("span", {}, "Nom de l'armoire"), nomA),
        h("label", { class: "champ" }, h("span", {}, "Bâtiment"), bat)
      ),
      h(
        "label",
        {
          class: "case",
          title:
            "Gros appareils posés seuls (tarif jaune : inter-sectionneur, disjoncteur général, disjoncteurs des bâtiments…) : dans le synoptique, la suite des appareils de tête en symboles, sans rectangle d'armoire",
        },
        sansCoffret,
        "Appareils sans coffret (pas d'armoire)"
      ),
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "L'armoire qui alimente celle-ci, et le départ (disjoncteur) d'où part son alimentation. Le départ reçoit « → nom de l'armoire » dans sa description ; le schéma synoptique montre la hiérarchie, les armoires regroupées par bâtiment."
      ),
      h("label", { class: "champ" }, h("span", {}, "Alimentée par"), selA),
      ligneLibre,
      h("label", { class: "champ" }, h("span", {}, "Depuis le départ"), selD),
      h(
        "p",
        { class: "sous", style: "margin:0" },
        "Tableau de tête : sa source, choisie parmi les disjoncteurs de branchement (AGCP) et compteurs des tableaux de l'installation, ou écrite dans « Autre source » (tarif jaune, panneaux…). Plusieurs tableaux peuvent avoir la même source : le synoptique ne la dessine qu'une fois."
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
              if (nomA.value.trim() && nomA.value.trim() !== p.nom) {
                const r0 = await api("PUT", "/api/plans/" + p.id, { nom: nomA.value.trim() });
                p.nom = nomA.value.trim();
                p.modifie_le = r0.modifie_le;
              }
              const parent = /^\d+$/.test(selA.value) ? Number(selA.value) : null,
                t = parent && groupe.find(x => x.id === parent),
                m = t && departsDe(t.switchboard).find(x => x.id === selD.value);
              const sx = selA.value.startsWith("s:") ? sources.find(x => x._cle === selA.value.slice(2)) : null;
              const source = sx
                ? { id: sx.id || sx.name, nom: libSource(sx), tableau: sx._t }
                : selA.value === "libre" && srcLibre.value.trim()
                  ? { nom: srcLibre.value.trim() }
                  : null;
              const ancien = moi && moi.armoire;
              // (ancien départ : on retire la mention ; nouveau : « → nom »)
              const marquer = async (tid, mid, ajouter) => {
                // (le départ garde le nom de l'armoire qu'il alimente — « → TD garage » au schéma)
                const q = await api("GET", "/api/plans/" + tid);
                const mod = ((q.donnees || {}).rangees || []).flatMap(r => r.modules || []).find(x => x && x.rep === mid);
                if (!mod) return;
                if (ajouter) mod.alimente = p.nom || "Tableau";
                else delete mod.alimente;
                await api("PUT", "/api/plans/" + tid, { donnees: q.donnees });
              };
              if (ancien && ancien.parent && ancien.depart && (ancien.parent !== parent || ancien.depart !== (m && m.id)))
                await marquer(ancien.parent, ancien.depart, false);
              if (m) await marquer(parent, m.id, true);
              const q = await api("GET", "/api/plans/" + p.id);
              const r = await api("PUT", "/api/plans/" + p.id, {
                donnees: {
                  ...(q.donnees || {}),
                  armoire: {
                    ...((q.donnees || {}).armoire || {}),
                    parent,
                    depart: m ? m.id : "",
                    libelle: m ? [m.id, m.current].filter(Boolean).join(" ") : "",
                    batiment: bat.value.trim(),
                    source: source || undefined,
                    sans_coffret: sansCoffret.checked || undefined,
                  },
                },
              });
              p.armoire = {
                ...(p.armoire || {}),
                parent,
                depart: m ? m.id : "",
                batiment: bat.value.trim(),
                source: source || undefined,
                sans_coffret: sansCoffret.checked || undefined,
              };
              p.modifie_le = r.modifie_le;
              fermerModale();
              toast("Armoire enregistrée.");
              await apres();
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
/** t est-il en dessous de l'armoire id (pour ne pas faire de boucle) ? */
function descendDe(t, id, groupe) {
  let x = t,
    n = 0;
  while (x && x.armoire && x.armoire.parent && n++ < 30) {
    if (x.armoire.parent === id) return true;
    x = groupe.find(y => y.id === x.armoire.parent);
  }
  return false;
}
/** schéma synoptique : les armoires en arbre (tête en haut), chaque liaison avec le départ qui l'alimente */
/** dessin du synoptique (SVG) : pour la fenêtre et pour l'impression du dossier */
function synoptiqueDessin(groupe) {
  const parId = new Map(groupe.map(t => [t.id, t]));
  const parBat = (a, b) =>
    batimentDe(a).localeCompare(batimentDe(b), "fr") || String(a.nom).localeCompare(String(b.nom), "fr", { numeric: true });
  const enfants = id => groupe.filter(t => t.armoire && t.armoire.parent === id && parId.has(id)).sort(parBat);
  const racines = groupe.filter(t => !(t.armoire && t.armoire.parent && parId.has(t.armoire.parent))).sort(parBat);
  const L = 170,
    H = 74,
    EX = 56, // (place entre deux armoires : leurs cadres de bâtiment ne se touchent pas)
    EY = groupe.some(t => t.armoire && t.armoire.sans_coffret) ? 136 : 84,
    PAS_APP = 46;
  // (appareils sans coffret : la suite des appareils de tête — ceux qui n'alimentent pas directement une autre armoire —, en symboles)
  const chaineDe = t => {
    if (!(t.armoire && t.armoire.sans_coffret)) return null;
    const vers = new Set(groupe.filter(x => x.armoire && x.armoire.parent === t.id && x.armoire.depart).map(x => x.armoire.depart));
    // (répartiteur compris : il n'alimente pas une armoire lui-même, il distribue)
    const tous = ((t.switchboard && t.switchboard.rows) || []).flat().filter(m => m && !m.free && m.id);
    const liste = tous.filter(m => !vers.has(m.id) && (m.func === "rp" || departsDe({ rows: [[m]] }).length));
    // (têtes — général, appareils qui en alimentent d'autres, répartiteur — en série ; les autres départs, en
    //  parallèle, branchés sur un jeu de barres sous les têtes ; sans « alimenté par » connu : tout en série)
    const parents = new Set(tous.map(m => m.parentId).filter(Boolean));
    if (!parents.size) return { tetes: liste.slice(0, 7), feuilles: [] };
    const estTete = m => ["sw", "o", "rp"].includes(m.func) || parents.has(m.id);
    return { tetes: liste.filter(estTete).slice(0, 7), feuilles: liste.filter(m => !estTete(m)).slice(0, 12) };
  };
  const PX = 78, // (largeur d'un départ branché sur le jeu de barres d'appareils sans coffret)
    HF = 96; // (sa hauteur : symbole et trois lignes de texte)
  const extraDe = t => {
    const c = chaineDe(t);
    return c && c.feuilles.length ? Math.max(0, 30 + c.feuilles.length * PX - L / 2) : 0;
  };
  // (armoire en coffret : son appareil de tête et ses têtes de groupe — ceux qui en alimentent d'autres —, une ligne chacun)
  const modsDe = t => ((t.switchboard && t.switchboard.rows) || []).flat().filter(m => m && !m.free);
  const tetesDe = t => {
    const mods = modsDe(t);
    const parents = new Set(mods.map(m => m.parentId).filter(Boolean));
    const tete = mods.find(m => ["sw", "o", "q", "id", "dd"].includes(m.func) && (m.func === "sw" || m.func === "o" || parents.has(m.id)));
    return { mods, parents, tetes: mods.filter(m => m === tete || (parents.has(m.id) && m.func !== "kc")).slice(0, 5) };
  };
  // (appareils sans coffret : leurs départs vers d'autres armoires, en rangée sous eux — un disjoncteur chacun)
  const PXL = 96, // (largeur d'un de ces départs)
    HL = 66; // (hauteur de la rangée : jeu de barres, symbole, texte)
  const liensDe = t =>
    t.armoire && t.armoire.sans_coffret
      ? enfants(t.id)
          .map(c => ({ c, m: c.armoire.depart && departsDe(t.switchboard).find(x => x.id === c.armoire.depart) }))
          .filter(l => l.m)
      : [];
  const hautDe = t => {
    const c = chaineDe(t);
    return c ? Math.max(30, c.tetes.length * PAS_APP + (c.feuilles.length ? HF : 0) + (liensDe(t).length ? HL : 0)) : H - 14;
  };
  const departsPlaces = new Map(); // (armoire alimentée → point bas de son disjoncteur, sous les appareils sans coffret)
  const pos = new Map(),
    niv = new Map();
  let col = 0,
    prof = 0;
  const placer = (t, n) => {
    prof = Math.max(prof, n);
    niv.set(t.id, n);
    const ch = enfants(t.id);
    if (!ch.length) {
      pos.set(t.id, { x: col });
      col += L + extraDe(t) + EX;
      return;
    }
    ch.forEach(c => placer(c, n + 1));
    const xs = ch.map(c => pos.get(c.id).x);
    pos.set(t.id, { x: (Math.min(...xs) + Math.max(...xs)) / 2 });
    // (ses propres départs branchés à droite : la place est gardée, pas prise sur l'armoire voisine)
    col = Math.max(col, pos.get(t.id).x + L + extraDe(t) + EX);
  };
  racines.forEach(r => placer(r, 0));
  const rangH = [];
  for (const t of groupe) if (niv.has(t.id)) rangH[niv.get(t.id)] = Math.max(rangH[niv.get(t.id)] || 0, hautDe(t));
  const yRang = n => {
    let y = 0;
    for (let k = 0; k < n; k++) y += (rangH[k] || H) + EY;
    return y;
  };
  for (const t of groupe)
    if (pos.has(t.id)) {
      const v = pos.get(t.id);
      v.y = yRang(niv.get(t.id));
      v.h = hautDe(t);
    }
  // (sources d'alimentation : un cartouche au-dessus de l'armoire de tête ; tout descend d'une rangée)
  const avecSource = racines.filter(t => t.armoire && t.armoire.source && t.armoire.source.nom),
    DY = avecSource.length ? 40 + EY * 0.6 : 0;
  for (const v of pos.values()) v.y += DY;
  const W =
      Math.max(L + EX, col) -
      EX +
      40 +
      (avecSource.length ? Math.max(0, ...avecSource.map(t => String(t.armoire.source.nom).length * 7.5 + 50 - L / 2)) : 0),
    HT = yRang(prof + 1) - EY + 52 + DY;
  // nom d'une armoire dans son cadre : trop long, il passe à la ligne (réduit seulement s'il le faut : jamais dehors)
  const nomDansCadre = nom => {
    const larg = (txt, fs) => String(txt).length * fs * 0.6; // (largeur approchée, en gras)
    let fs = 14;
    while (fs > 13 && larg(nom, fs) > L - 14) fs -= 0.5;
    if (larg(nom, fs) <= L - 14)
      return `<text x="${L / 2}" y="24" text-anchor="middle" font-size="${fs}" font-weight="700">${esc(nom)}</text>`;
    // (deux lignes, coupées à un espace près du milieu)
    const mots = String(nom).split(" ");
    let l1 = "",
      k = 0;
    while (k < mots.length - 1 && (l1 + " " + mots[k]).trim().length <= String(nom).length / 2 + 3) l1 = (l1 + " " + mots[k++]).trim();
    if (!l1) l1 = mots[k++] || "";
    const l2 = mots.slice(k).join(" ");
    fs = 13;
    while (fs > 9 && Math.max(larg(l1, fs), larg(l2, fs)) > L - 14) fs -= 0.5;
    return `<text x="${L / 2}" y="${l2 ? 15 : 24}" text-anchor="middle" font-size="${fs}" font-weight="700">${esc(l1)}${l2 ? `<tspan x="${L / 2}" dy="${fs * 1.1}">${esc(l2)}</tspan>` : ""}</text>`;
  };
  const esc = t =>
    String(t ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;");
  let svg = "";
  // bâtiments : cadre pointillé autour de leurs armoires, nom en haut à gauche, dans le cadre
  const nomsBat = [...new Set(groupe.map(batimentDe).filter(Boolean))];
  if (nomsBat.length)
    for (const b of nomsBat) {
      const ps = groupe
        .filter(t => batimentDe(t) === b)
        .filter(t => pos.has(t.id))
        .map(t => ({ ...pos.get(t.id), e: extraDe(t) }));
      // (appareils sans coffret : les disjoncteurs dessinés sur les liaisons vers leurs armoires sont avec eux, dans
      //  leur bâtiment)
      for (const t of groupe.filter(t => batimentDe(t) === b && pos.has(t.id) && liensDe(t).length)) {
        const pt = pos.get(t.id),
          cxa = pt.x + 20 + L / 2,
          wr = (liensDe(t).length - 1) * PXL,
          x = cxa - wr / 2 - 26;
        ps.push({ x, y: pt.y, h: pt.h, e: cxa + wr / 2 + 100 - x - L - 32 });
      }
      if (!ps.length) continue;
      // (un cadre par groupe d'éléments voisins : jamais autour d'une armoire d'un autre bâtiment — pas de bâtiment
      //  dessiné dans un autre)
      const rectDe = q => ({ x1: q.x + 8, y1: q.y + 4, x2: q.x + q.e + L + 32, y2: q.y + q.h + 34 });
      const autres = groupe.filter(t => batimentDe(t) !== b && pos.has(t.id)).map(t => rectDe({ ...pos.get(t.id), e: extraDe(t) }));
      const coupe = (a, c) => a.x1 < c.x2 && c.x1 < a.x2 && a.y1 < c.y2 && c.y1 < a.y2;
      const union = (a, c) => ({ x1: Math.min(a.x1, c.x1), y1: Math.min(a.y1, c.y1), x2: Math.max(a.x2, c.x2), y2: Math.max(a.y2, c.y2) });
      let cadres = ps.map(rectDe);
      for (let fusion = true; fusion; ) {
        fusion = false;
        for (let i = 0; i < cadres.length && !fusion; i++)
          for (let k = i + 1; k < cadres.length && !fusion; k++) {
            const u = union(cadres[i], cadres[k]);
            if (!autres.some(o => coupe(u, o))) {
              cadres[i] = u;
              cadres.splice(k, 1);
              fusion = true;
            }
          }
      }
      // (parties éloignées d'un même bâtiment : un cadre chacune, au même nom — sur papier, un bâtiment par folio)
      const formes = cadres.map(r => [r]);
      for (const f of formes) {
        if (f.length === 1) {
          const { x1, y1, x2, y2 } = f[0];
          svg += `<rect x="${x1}" y="${y1}" width="${x2 - x1}" height="${y2 - y1}" rx="10" fill="none" stroke="#64748b" stroke-width="1.2" stroke-dasharray="6 4"/>`;
        } else {
          // contour de la réunion des rectangles : les bords des cases couvertes qui touchent une case vide
          const xs = [...new Set(f.flatMap(r => [r.x1, r.x2]))].sort((u, v) => u - v),
            ys = [...new Set(f.flatMap(r => [r.y1, r.y2]))].sort((u, v) => u - v);
          const pris = (i, j) =>
            i >= 0 &&
            j >= 0 &&
            i < xs.length - 1 &&
            j < ys.length - 1 &&
            f.some(r => r.x1 <= xs[i] && xs[i + 1] <= r.x2 && r.y1 <= ys[j] && ys[j + 1] <= r.y2);
          let d = "";
          for (let i = 0; i < xs.length - 1; i++)
            for (let j = 0; j < ys.length - 1; j++) {
              if (!pris(i, j)) continue;
              if (!pris(i, j - 1)) d += `M${xs[i]} ${ys[j]}H${xs[i + 1]}`;
              if (!pris(i, j + 1)) d += `M${xs[i]} ${ys[j + 1]}H${xs[i + 1]}`;
              if (!pris(i - 1, j)) d += `M${xs[i]} ${ys[j]}V${ys[j + 1]}`;
              if (!pris(i + 1, j)) d += `M${xs[i + 1]} ${ys[j]}V${ys[j + 1]}`;
            }
          svg += `<path d="${d}" fill="none" stroke="#64748b" stroke-width="1.2" stroke-dasharray="6 4"/>`;
        }
        const haut = f.reduce((m, r) => (r.y1 < m.y1 || (r.y1 === m.y1 && r.x1 < m.x1) ? r : m));
        svg += `<text x="${haut.x1 + 8}" y="${haut.y1 + 14}" font-size="11" font-weight="700" fill="#475569">${esc(b)}</text>`;
      }
    }
  const parSource = new Map();
  for (const t of avecSource) {
    const k = String(t.armoire.source.nom).trim().toLowerCase();
    if (!parSource.has(k)) parSource.set(k, []);
    parSource.get(k).push(t);
  }
  for (const ts of parSource.values()) {
    const cxs = ts.map(t => pos.get(t.id).x + 20 + L / 2),
      cx = (Math.min(...cxs) + Math.max(...cxs)) / 2,
      y = 20,
      ym = y + 40 + (DY - 40) / 2;
    const nomS = ts[0].armoire.source.nom;
    if (/compteur|comptage|agcp|linky|tarif|kwh|enedis|branchement/i.test(nomS))
      // (compteur : son symbole, le nom à côté)
      svg += `<rect x="${cx - 22}" y="${y}" width="44" height="40" fill="#fff" stroke="#111" stroke-width="1.6"/><line x1="${cx - 22}" y1="${y + 14}" x2="${cx + 22}" y2="${y + 14}" stroke="#111" stroke-width="1.2"/>
        <text x="${cx}" y="${y + 31}" text-anchor="middle" font-size="12" font-weight="700">kWh</text><text x="${cx + 30}" y="${y + 24}" font-size="12" font-weight="700">${esc(nomS)}</text>`;
    else
      svg += `<rect x="${cx - L / 2 + 15}" y="${y}" width="${L - 30}" height="40" rx="20" fill="#f8fafc" stroke="#111" stroke-width="1.4"/><text x="${cx}" y="${y + 25}" text-anchor="middle" font-size="12" font-weight="700">${esc(nomS)}</text>`;
    for (const t of ts) {
      const a = pos.get(t.id),
        x2 = a.x + 20 + L / 2;
      svg += `<path d="M${cx} ${y + 40} V${ym} H${x2} V${a.y + 20}" fill="none" stroke="#111" stroke-width="1.4"/>`;
    }
  }
  // symbole d'un appareil (disjoncteur : contact et croix ; sectionneur, interrupteur : contact ; fusible : rectangle)
  // (sansTexte : appareils de tête d'une armoire — leurs caractéristiques suffisent, pas leur désignation)
  const symbApp = (m, cx, y, sansTexte) => {
    const f = m.func || "q";
    // (contact ouvert : le trait oblique part du conducteur du bas et monte vers la gauche ; la croix du disjoncteur ou la
    //  barre du sectionneur est au bout du conducteur du haut, sur la ligne)
    let g = `<line x1="${cx}" y1="${y}" x2="${cx}" y2="${y + 13}" stroke="#111" stroke-width="1.6"/><line x1="${cx}" y1="${y + 29}" x2="${cx - 10}" y2="${y + 12}" stroke="#111" stroke-width="1.6"/><line x1="${cx}" y1="${y + 29}" x2="${cx}" y2="${y + 40}" stroke="#111" stroke-width="1.6"/>`;
    if (f === "rp")
      g =
        `<line x1="${cx}" y1="${y}" x2="${cx}" y2="${y + 40}" stroke="#111" stroke-width="1.6"/><rect x="${cx - 16}" y="${y + 15}" width="32" height="10" fill="#111"/>` +
        [-10, 0, 10].map(dx => `<circle cx="${cx + dx}" cy="${y + 20}" r="1.8" fill="#fff"/>`).join("");
    // (répartiteur : barre de répartition)
    else if (f === "cc")
      g =
        `<line x1="${cx}" y1="${y}" x2="${cx}" y2="${y + 40}" stroke="#111" stroke-width="1.6"/><rect x="${cx - 5}" y="${y + 9}" width="10" height="22" fill="#fff" stroke="#111" stroke-width="1.6"/>` +
        `<line x1="${cx}" y1="${y + 9}" x2="${cx}" y2="${y + 31}" stroke="#111" stroke-width="1.2"/><line x1="${cx - 8}" y1="${y + 9}" x2="${cx + 8}" y2="${y + 9}" stroke="#111" stroke-width="1.6"/>`;
    // (coupe-circuit à fusible, type AD45)
    else if (f === "cpt")
      g =
        // (rectangle debout, bandeau en haut sur toute la largeur, « kWh » dessous)
        `<line x1="${cx}" y1="${y}" x2="${cx}" y2="${y + 4}" stroke="#111" stroke-width="1.6"/><rect x="${cx - 11}" y="${y + 4}" width="22" height="32" fill="#fff" stroke="#111" stroke-width="1.6"/>` +
        `<line x1="${cx - 11}" y1="${y + 11}" x2="${cx + 11}" y2="${y + 11}" stroke="#111" stroke-width="1.4"/><text x="${cx}" y="${y + 27}" text-anchor="middle" font-size="8.5" font-weight="700">kWh</text>` +
        `<line x1="${cx}" y1="${y + 36}" x2="${cx}" y2="${y + 40}" stroke="#111" stroke-width="1.6"/>`;
    // (sous-comptage : compteur)
    else if (f === "fus")
      g = `<line x1="${cx}" y1="${y}" x2="${cx}" y2="${y + 40}" stroke="#111" stroke-width="1.6"/><rect x="${cx - 5}" y="${y + 10}" width="10" height="20" fill="#fff" stroke="#111" stroke-width="1.6"/>`;
    else if (["q", "dd"].includes(f))
      g += `<path d="M${cx - 3.5} ${y + 9.5} l7 7 M${cx + 3.5} ${y + 9.5} l-7 7" stroke="#111" stroke-width="1.6"/>`;
    else if (["sw", "i", "id"].includes(f)) {
      // (barre du sectionneur au bout du conducteur, rond de l'interrupteur juste dessous ; l'interrupteur seul : le rond)
      const rond = `<circle cx="${cx}" cy="${y + 15.4}" r="2.4" fill="#fff" stroke="#111" stroke-width="1.4"/>`;
      const barre = `<line x1="${cx - 4.5}" y1="${y + 13}" x2="${cx + 4.5}" y2="${y + 13}" stroke="#111" stroke-width="1.6"/>`;
      g +=
        m.appareil === "inter_sectionneur"
          ? barre + rond
          : m.appareil === "interrupteur" || m.appareil === "inter_differentiel" || f === "id"
            ? rond
            : barre;
    }
    const dx = f === "cpt" || f === "rp" ? 20 : 14;
    if (sansTexte === "court") {
      // (départ vers une armoire, en rangée : repère et calibre, puis ce qu'il alimente, à droite du symbole)
      const l1 = [m.id, [m.crb, m.current].filter(Boolean).join("")].filter(Boolean).join(" · "),
        l2 = String(m.desc || m.text || "").replace(/\n/g, " ");
      return (
        g +
        `<text x="${cx + 12}" y="${y + 17}" font-size="10.5" font-weight="700">${esc(l1.slice(0, 14))}</text>` +
        (l2 ? `<text x="${cx + 12}" y="${y + 29}" font-size="9" fill="#444">${esc(l2.slice(0, 16))}</text>` : "")
      );
    }
    if (sansTexte === "dessous") {
      // (départ en parallèle, colonne étroite : repère et calibre, puis type de circuit et pièces, sous le symbole)
      const l = [
        [[m.id, [m.crb, m.current].filter(Boolean).join("")].filter(Boolean).join(" · "), 'font-weight="700" font-size="10.5"'],
        [String(m.text || "").replace(/\n/g, " "), 'font-size="9.5"'],
        [String(m.desc || "").replace(/\n/g, " "), 'font-size="9" fill="#444"'],
      ].filter(x => x[0]);
      return (
        g +
        l.map(([t, st], i) => `<text x="${cx}" y="${y + 53 + i * 12}" text-anchor="middle" ${st}>${esc(t.slice(0, 15))}</text>`).join("")
      );
    }
    return (
      g +
      `<text x="${cx + dx}" y="${y + 18}" font-size="11" font-weight="700">${esc([m.id, m.current, m.pole, m.wire ? String(m.wire).replace(".", ",") + " mm²" : ""].filter(Boolean).join(" · "))}</text>` +
      (sansTexte ? "" : `<text x="${cx + dx}" y="${y + 31}" font-size="10" fill="#444">${esc((m.text || "").slice(0, 26))}</text>`)
    );
  };
  for (const t of groupe) {
    const a = pos.get(t.id);
    if (!a) continue;
    const chaine = chaineDe(t);
    if (chaine) {
      // appareils sans coffret : nom au-dessus à gauche, puis les appareils de tête en symboles, l'un sous l'autre
      const cx = a.x + 20 + L / 2;
      // (nom à droite de la ligne, au-dessus du premier appareil : pas sur le nom du bâtiment, en haut à gauche du cadre)
      svg += `<text x="${cx + 14}" y="${a.y + 15}" font-size="12" font-weight="700">${esc(t.nom || "")}</text>`;
      const { tetes, feuilles } = chaine;
      tetes.forEach((m, k) => {
        svg +=
          symbApp(m, cx, a.y + 20 + k * PAS_APP, true) +
          (k < tetes.length - 1
            ? `<line x1="${cx}" y1="${a.y + 60 + k * PAS_APP}" x2="${cx}" y2="${a.y + 20 + (k + 1) * PAS_APP}" stroke="#111" stroke-width="1.6"/>`
            : "");
      });
      const yFin = a.y + 20 + Math.max(0, tetes.length * PAS_APP - 6);
      if (feuilles.length) {
        // (départs en parallèle : un jeu de barres vers la droite, chacun avec son repère, son calibre, ce qu'il alimente)
        const yb = yFin + 8,
          xs = feuilles.map((m, k) => cx + 40 + k * PX);
        svg += `<path d="M${cx} ${yFin} V${yb} H${xs[xs.length - 1]}" fill="none" stroke="#111" stroke-width="2.2"/><circle cx="${cx}" cy="${yb}" r="2.6" fill="#111"/>`;
        feuilles.forEach((m, k) => {
          const x = xs[k];
          svg +=
            `<line x1="${x}" y1="${yb}" x2="${x}" y2="${yb + 6}" stroke="#111" stroke-width="1.6"/>` + symbApp(m, x, yb + 6, "dessous");
        });
      }
      // (départs vers les armoires : une rangée de disjoncteurs sur un jeu de barres, sous les appareils, dans leur
      //  cadre ; la ligne de chaque armoire part de son disjoncteur)
      const liens = liensDe(t).sort((u, v) => (pos.get(u.c.id) || { x: 0 }).x - (pos.get(v.c.id) || { x: 0 }).x);
      // (un même appareil qui alimente plusieurs armoires — compteur A2… — : dessiné une fois, ses lignes partent de lui)
      const apps = [...new Set(liens.map(l => l.m.id))];
      if (liens.length) {
        const yBus = a.y + 20 + a.h - HL + 8,
          xA = new Map(apps.map((id, k) => [id, cx + (k - (apps.length - 1) / 2) * PXL])),
          xs = liens.map(l => xA.get(l.m.id));
        svg += `<line x1="${cx}" y1="${yFin}" x2="${cx}" y2="${yBus}" stroke="#111" stroke-width="1.6"/>`;
        if (apps.length > 1)
          svg += `<line x1="${Math.min(...xs)}" y1="${yBus}" x2="${Math.max(...xs)}" y2="${yBus}" stroke="#111" stroke-width="2.2"/>`;
        svg += `<circle cx="${cx}" cy="${yBus}" r="2.6" fill="#111"/>`;
        const faits = new Set();
        liens.forEach((l, k) => {
          if (!faits.has(l.m.id)) {
            faits.add(l.m.id);
            svg +=
              `<line x1="${xs[k]}" y1="${yBus}" x2="${xs[k]}" y2="${yBus + 6}" stroke="#111" stroke-width="1.6"/>` +
              symbApp(l.m, xs[k], yBus + 6, "court");
          }
          departsPlaces.set(l.c.id, { x: xs[k], y: yBus + 46 });
        });
        // (hauteur où chaque ligne tourne vers son armoire : décalées, pour qu'elles ne se recouvrent ni ne se
        //  croisent — vers la gauche, la plus à gauche tourne en premier ; vers la droite, la plus à droite)
        const versG = liens.map((l, k) => ({ l, k })).filter(o => (pos.get(o.l.c.id) || { x: 0 }).x + 20 + L / 2 < xs[o.k] - 0.5),
          versD = liens
            .map((l, k) => ({ l, k }))
            .filter(o => !versG.includes(o))
            .reverse();
        for (const lot of [versG, versD]) lot.forEach((o, n) => (departsPlaces.get(o.l.c.id).tourne = 14 + n * 9));
      }
      if (!liens.length && enfants(t.id).length)
        // (la ligne continue vers les armoires qu'elle alimente)
        svg += `<line x1="${cx}" y1="${yFin}" x2="${cx}" y2="${a.y + 20 + a.h}" stroke="#111" stroke-width="1.6"/>`;
      if (!tetes.length && !feuilles.length)
        svg += `<text x="${cx}" y="${a.y + 40}" text-anchor="middle" font-size="11" fill="#555">(aucun appareil)</text>`;
    } else {
      // (un appareil qui en alimente d'autres est une tête — général, groupe —, pas un départ)
      const { mods, parents, tetes } = tetesDe(t);
      const nq = mods.filter(m => ["q", "dd", "fus", "cc"].includes(m.func) && !tetes.includes(m) && !parents.has(m.id)).length,
        nid = mods.filter(m => ["id", "dd"].includes(m.func)).length;
      svg += `<g transform="translate(${a.x + 20} ${a.y + 20})"><rect width="${L}" height="${a.h}" rx="6" fill="#fff" stroke="#111" stroke-width="1.6"/>
      ${nomDansCadre(t.nom || "Tableau")}
      ${
        t.renvoi
          ? `<text x="${L / 2}" y="48" text-anchor="middle" font-size="11" font-weight="700" fill="#1e3a8a">→ suite : folio ${t.renvoi}</text>`
          : `<text x="${L / 2}" y="48" text-anchor="middle" font-size="11" fill="#333">${nq} départ${nq > 1 ? "s" : ""}${nid ? " · " + nid + " différentiel" + (nid > 1 ? "s" : "") : ""}</text>`
      }</g>`;
    }
    // (zone cliquable à l'écran : ouvre ce tableau ; invisible à l'impression)
    if (typeof t.id === "number" || /^\d+$/.test(String(t.id)))
      svg += `<rect class="syn-cible" data-tableau="${t.id}" x="${a.x + 14}" y="${a.y + 10}" width="${L + 12 + (chaine ? extraDe(t) : 0)}" height="${a.h + 16}" fill="transparent" stroke="none"><title>Ouvrir ${esc(t.nom || "le tableau")}</title></rect>`;
    const par = t.armoire && pos.get(t.armoire.parent);
    if (par) {
      const x1 = par.x + 20 + L / 2,
        y1 = par.y + 20 + par.h,
        x2 = a.x + 20 + L / 2,
        y2 = a.y + 20,
        ym = (y1 + y2) / 2;
      const pere = parId.get(t.armoire.parent),
        m = pere && departsDe(pere.switchboard).find(x => x.id === t.armoire.depart);
      const lib = m
        ? [m.id, m.current, m.wire ? m.wire.replace(".", ",") + " mm²" : ""].filter(Boolean).join(" · ")
        : t.armoire.libelle || "";
      const dp = departsPlaces.get(t.id);
      if (dp) {
        // (départ d'appareils sans coffret : la ligne part de son disjoncteur, dans la rangée sous eux)
        const yv = dp.y + (dp.tourne || 14);
        svg += `<path d="M${dp.x} ${dp.y} V${yv} H${x2} V${y2}" fill="none" stroke="#111" stroke-width="1.4"/>`;
      } else
        svg += `<path d="M${x1} ${y1} V${ym} H${x2} V${y2}" fill="none" stroke="#111" stroke-width="1.4"/><circle cx="${x1}" cy="${y1}" r="3" fill="#111"/>
        <text x="${x2 + 6}" y="${ym + 15}" font-size="11" font-weight="600">${esc(lib)}</text>`;
    }
  }
  return { svg, W, HT };
}
/** synoptique en folios pour l'impression : tout sur une feuille s'il tient ; sinon une vue d'ensemble (la tête et ses
 *  départs, chaque armoire alimentée en renvoi « → suite : folio n ») puis un folio par armoire alimentée avec tout ce
 *  qu'elle alimente (son bâtiment), la liaison d'arrivée rappelée en tête (« ← F1 · EDF · Q2 160A ») */
function synoptiqueFolios(groupe, forcer) {
  const tout = synoptiqueDessin(groupe);
  const parId = new Map(groupe.map(t => [t.id, t]));
  const racines = groupe.filter(t => !(t.armoire && t.armoire.parent && parId.has(t.armoire.parent)));
  const enfantsDe = id => groupe.filter(t => t.armoire && t.armoire.parent === id);
  const sousArbre = t => [t, ...enfantsDe(t.id).flatMap(sousArbre)];
  const suites = racines.flatMap(r => enfantsDe(r.id).map(c => ({ c, pere: r })));
  // (tient sur une A4 paysage à une échelle lisible, ou rien à découper)
  if (!suites.length || (!forcer && tout.W <= 1500 && tout.HT <= 1000)) return [{ ...tout, titre: "" }];
  const num = new Map(suites.map((x, k) => [x.c.id, k + 2]));
  const folios = [
    { ...synoptiqueDessin([...racines, ...suites.map(x => ({ ...x.c, renvoi: num.get(x.c.id) }))]), titre: "vue d'ensemble" },
  ];
  for (const { c, pere } of suites) {
    const m = departsDe(pere.switchboard).find(x => x.id === (c.armoire || {}).depart);
    const arrivee = ["← F1", pere.nom || "", m ? [m.id, m.current].filter(Boolean).join(" ") : (c.armoire || {}).libelle || ""]
      .filter(Boolean)
      .join(" · ");
    const tete = { ...c, armoire: { ...(c.armoire || {}), parent: "", source: { nom: arrivee } } };
    folios.push({ ...synoptiqueDessin([tete, ...sousArbre(c).slice(1)]), titre: c.nom || "" });
  }
  return folios;
}
/** impression du synoptique : A4 ou A3, portrait ou paysage, ou A3 paysage en 2 feuilles A4 à assembler ;
 *  le schéma ajusté à la feuille (proportions gardées), cartouche en haut (installation, client, adresse, date, feuille n/N) */
const FORMATS_SYNOPTIQUE = {
  A4a: ["A4, portrait ou paysage selon le dessin", 297, 210],
  A4p: ["A4 portrait", 210, 297],
  A4l: ["A4 paysage", 297, 210],
  A3p: ["A3 portrait", 297, 420],
  A3l: ["A3 paysage", 420, 297],
  A3en2: ["A3 paysage en 2 feuilles A4 (à assembler)", 420, 297],
};
async function fenetreImprimerSynoptique(groupe, svg, W, HT) {
  let memo = {};
  try {
    memo = JSON.parse(localStorage.getItem("synoptique_impression") || "{}");
  } catch (e) {
    /* */
  }
  const fmt = h(
    "select",
    {},
    Object.entries(FORMATS_SYNOPTIQUE).map(([k, [l]]) => h("option", { value: k }, l))
  );
  fmt.value = FORMATS_SYNOPTIQUE[memo.format] ? memo.format : "A4a";
  const info = h("p", { class: "sous", style: "margin:0" });
  // (installation qui ne tient pas sur une feuille : en folios d'office)
  const parFolio = h("input", { type: "checkbox", checked: synoptiqueFolios(groupe).length > 1 });
  const maj = () => {
    const [, fw, fh] = FORMATS_SYNOPTIQUE[fmt.value],
      aw = fmt.value === "A3en2" ? 2 * 190 - 10 : fw - 20,
      ah = fh - 20 - 22;
    const k = Math.min(aw / ((W * 25.4) / 96), ah / ((HT * 25.4) / 96));
    info.textContent =
      "Schéma à " +
      Math.round(k * 100) +
      " % de sa taille à l'écran" +
      (k < 0.6 ? " : petit, essayez l'A3 ou l'A3 en 2 feuilles" : "") +
      ".";
  };
  fmt.addEventListener("change", maj);
  maj();
  const t0 = groupe[0] ? await api("GET", "/api/plans/" + groupe[0].id).catch(() => ({})) : {};
  ouvrirModale(
    "Imprimer le schéma synoptique",
    h(
      "div",
      { class: "pile" },
      h("label", { class: "champ" }, h("span", {}, "Format"), fmt),
      info,
      h(
        "label",
        { class: "et-impr-sous", style: groupe.length > 1 ? "" : "display:none" },
        parFolio,
        " Un folio par armoire alimentée (vue d'ensemble, puis chaque bâtiment ; renvois « → folio n »)"
      ),
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "Dans la fenêtre d'impression du navigateur : même format de papier et même orientation, échelle 100 % (« Taille réelle »), marges par défaut. A3 en 2 feuilles A4 : deux feuilles A4 en portrait, qui se recouvrent de 1 cm (repères « Assembler ici »)."
      )
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h(
        "button",
        {
          class: "btn principal",
          onclick: () => {
            try {
              localStorage.setItem("synoptique_impression", JSON.stringify({ format: fmt.value }));
            } catch (e) {
              /* */
            }
            const w = window.open("", "_blank");
            if (!w) {
              toast("La fenêtre d'impression a été bloquée par le navigateur.", true);
              return;
            }
            w.document.write(pageSynoptique(groupe, svg, W, HT, fmt.value, t0, parFolio.checked ? synoptiqueFolios(groupe, true) : null));
            w.document.close();
            fermerModale();
          },
        },
        "Ouvrir l'aperçu"
      ),
    ]
  );
}
function pageSynoptique(groupe, svg, W, HT, format, t0, folios) {
  const esc = x =>
    String(x ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;");
  const M = 10,
    HC = 18;
  const titre =
    "Schéma synoptique — " + (groupe.length > 1 ? "installation de " + groupe.length + " armoires" : (groupe[0] && groupe[0].nom) || "");
  const infos = [
    t0.client_nom,
    (t0.adresse || "").split("\n").join(", "),
    t0.document_numero ? "devis " + t0.document_numero : "",
    new Date().toLocaleDateString("fr-FR"),
  ]
    .filter(Boolean)
    .map(esc)
    .join(" · ");
  // (format d'une feuille : « A4, portrait ou paysage selon le dessin » choisit pour chaque dessin)
  const feuilleDe = (w, hh) => {
    if (format === "A4a") return w >= hh ? [297, 210] : [210, 297];
    const [, fw, fh] = FORMATS_SYNOPTIQUE[format === "A3en2" && folios ? "A3l" : format] || FORMATS_SYNOPTIQUE.A4l;
    return [fw, fh];
  };
  const svgDe = (d, aw, ah) =>
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${d.W} ${d.HT}" width="${aw}mm" height="${ah}mm" preserveAspectRatio="xMidYMin meet" font-family="Arial, sans-serif">${d.svg}</svg>`;
  const cartouche = (sous, num) =>
    `<div class="cart"><div><b>${esc(titre)}${sous ? " — " + esc(sous) : ""}</b><div class="sous">${infos}</div></div><div class="num">${esc(num || "")}</div></div>`;
  const pages = [];
  const page = (pw, ph, contenu) => pages.push({ pw, ph, contenu });
  if (folios && folios.length > 1)
    folios.forEach((f, k) => {
      const [pw, ph] = feuilleDe(f.W, f.HT);
      const aw = pw - 2 * M,
        ah = ph - 2 * M - HC - 4;
      page(
        pw,
        ph,
        cartouche(f.titre, "Folio " + (k + 1) + " / " + folios.length) +
          `<div class="zone" style="width:${aw}mm;height:${ah}mm">${svgDe(f, aw, ah)}</div>`
      );
    });
  else {
    const deux = format === "A3en2";
    const [fw, fh] = feuilleDe(W, HT);
    const pw = deux ? 210 : fw,
      ph = deux ? 297 : fh;
    const aw = deux ? 2 * (pw - 2 * M) - 10 : pw - 2 * M,
      ah = ph - 2 * M - HC - 4; // (zone du schéma, mm ; 2 feuilles : 1 cm de recouvrement)
    const dessin = svgDe({ svg, W, HT }, aw, ah);
    const feuilles = deux ? [0, 1] : [0];
    for (const n of feuilles)
      page(
        pw,
        ph,
        cartouche("", feuilles.length > 1 ? "Feuille " + (n + 1) + " / " + feuilles.length + (n === 0 ? " (gauche)" : " (droite)") : "") +
          `<div class="zone" style="width:${pw - 2 * M}mm;height:${ah}mm">${
            deux
              ? `<div class="glisse" style="width:${aw}mm;left:${n === 0 ? 0 : -(aw - (pw - 2 * M))}mm">${dessin}</div><div class="assembler ${n === 0 ? "d" : "g"}">Assembler ici</div>`
              : dessin
          }</div>`
      );
  }
  // (une règle @page par format de feuille : portrait et paysage peuvent se suivre)
  const formats = [...new Set(pages.map(p => p.pw + "x" + p.ph))];
  return `<!doctype html><meta charset="utf-8"><title>Schéma synoptique</title><style>
@page { size: ${pages[0].pw}mm ${pages[0].ph}mm; margin: 0; }
${formats.map((f, k) => `@page f${k} { size: ${f.split("x")[0]}mm ${f.split("x")[1]}mm; margin: 0; }`).join("\n")}
* { box-sizing: border-box; } body { margin: 0; font-family: Arial, sans-serif; background: #e5e7eb; }
.barre { padding: 10px; } @media print { .barre { display: none; } body { background: #fff; } }
.feuille { padding: ${M}mm; background: #fff; margin: 0 auto 10px; overflow: hidden; break-after: page; page-break-after: always; position: relative; }
.feuille:last-child { break-after: auto; page-break-after: auto; }
@media print { .feuille { margin: 0; } }
.cart { height: ${HC}mm; display: flex; justify-content: space-between; align-items: flex-start; border-bottom: 0.4mm solid #111; margin-bottom: 4mm; font-size: 11pt; }
.cart .sous { color: #444; font-size: 9pt; margin-top: 1mm; } .cart .num { font-size: 9pt; color: #444; white-space: nowrap; }
.zone { position: relative; overflow: hidden; }
.glisse { position: absolute; top: 0; }
.assembler { position: absolute; top: 0; bottom: 0; width: 10mm; border: 0.3mm dashed #888; color: #666; font-size: 7pt; writing-mode: vertical-rl; text-align: center; }
.assembler.d { right: 0; border-right: 0; } .assembler.g { left: 0; border-left: 0; }
</style><div class="barre"><button onclick="print()">Imprimer</button> <span style="font:13px Arial;color:#444">Format ${esc(FORMATS_SYNOPTIQUE[format][0])} — dans la fenêtre d'impression : échelle 100 % (« Taille réelle »), marges par défaut.</span></div>${pages
    .map(
      p =>
        `<section class="feuille" style="width:${p.pw}mm;height:${p.ph}mm;page:f${formats.indexOf(p.pw + "x" + p.ph)}">${p.contenu}</section>`
    )
    .join("")}`;
}
