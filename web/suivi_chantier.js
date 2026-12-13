"use strict";
/* =====================================================================
   SUIVI DE CHANTIER (temps passé) — l'onglet « Suivi par chantier » du fichier Excel.
   Colonnes réglables : nom, saisie ou formule, format, couleur, masquée, ordre, largeur.
   Formules : [Nom de colonne] ou [Nom de paramètre], + − * / ^ &, = <> < > <= >=,
   SI(c; a; b), ARRONDI(x; n), SOMME(…), MOYENNE(…), MIN, MAX, ABS, ET, OU, NON, ESTVIDE(x).
   Une valeur tapée dans une colonne formule remplace la formule pour cette ligne (Suppr : formule).
   ===================================================================== */
const CH = { filtre: "tout" };
function chApi(m, u, corps) {
  return api(m, "/api/" + u, corps);
}

/** rubrique « Chantiers » de la colonne de gauche */
async function sectionChantiers(zone) {
  const fiche = h("div", { class: "suivi" });
  const corps = h("div", { class: "sv-corps" });
  fiche.append(
    h("div", { class: "sv-barre" }, h("b", {}, "Rentabilité des chantiers"), zoomSuivi(fiche), h("span", { class: "puce-beta" }, "BÊTA")),
    corps,
    h("div", { class: "sv-statut-barre" }, h("span", { id: "sv-statut" }), h("span", { id: "sv-selection" }))
  );
  zone.append(fiche);
  SV.corps = corps;
  await ongletChantier();
}

/* ---------- formules ---------- */
const CACHE_F = new Map();
function normNom(t) {
  return sansAccents(String(t || ""))
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}
function analyserFormule(texte) {
  if (CACHE_F.has(texte)) return CACHE_F.get(texte);
  const t = String(texte || "");
  let i = 0;
  const err = m => {
    throw new Error(m);
  };
  const blanc = () => {
    while (i < t.length && /\s/.test(t[i])) i++;
  };
  const voir = s => {
    blanc();
    return t.startsWith(s, i);
  };
  const prendre = s => {
    if (voir(s)) {
      i += s.length;
      return true;
    }
    return false;
  };
  const expr = () => comparaison();
  const comparaison = () => {
    let a = concat();
    for (const op of ["<=", ">=", "<>", "=", "<", ">"]) if (prendre(op)) return { op, a, b: concat() };
    return a;
  };
  const concat = () => {
    let a = addition();
    while (prendre("&")) a = { op: "&", a, b: addition() };
    return a;
  };
  const addition = () => {
    let a = terme();
    for (;;) {
      if (prendre("+")) a = { op: "+", a, b: terme() };
      else if (prendre("-")) a = { op: "-", a, b: terme() };
      else return a;
    }
  };
  const terme = () => {
    let a = unaire();
    for (;;) {
      if (prendre("*")) a = { op: "*", a, b: unaire() };
      else if (prendre("/")) a = { op: "/", a, b: unaire() };
      else return a;
    }
  };
  const unaire = () => {
    if (prendre("-")) return { op: "neg", a: unaire() };
    if (prendre("+")) return unaire();
    const a = primaire();
    if (prendre("^")) return { op: "^", a, b: unaire() };
    return a;
  };
  const primaire = () => {
    blanc();
    if (prendre("(")) {
      const e = expr();
      if (!prendre(")")) err("parenthèse « ) » manquante");
      return e;
    }
    if (prendre("[")) {
      const j = t.indexOf("]", i);
      if (j < 0) err("crochet « ] » manquant");
      const nom = t.slice(i, j);
      i = j + 1;
      return { ref: nom };
    }
    if (prendre('"')) {
      const j = t.indexOf('"', i);
      if (j < 0) err("guillemet manquant");
      const v = t.slice(i, j);
      i = j + 1;
      return { val: v };
    }
    const mn = /^\d+(?:[.,]\d+)?/.exec(t.slice(i));
    if (mn) {
      i += mn[0].length;
      return { val: Number(mn[0].replace(",", ".")) };
    }
    const mf = /^[A-Za-zÀ-ÿ_]+/.exec(t.slice(i));
    if (mf) {
      i += mf[0].length;
      const f = sansAccents(mf[0]).toUpperCase();
      if (!prendre("(")) err(`« ${mf[0]} » : pour une colonne, écrivez [${mf[0]}]`);
      const args = [];
      if (!prendre(")")) {
        do {
          args.push(expr());
        } while (prendre(";"));
        if (!prendre(")")) err(`parenthèse « ) » manquante après ${mf[0]}(`);
      }
      if (!["SI", "ARRONDI", "SOMME", "MOYENNE", "MIN", "MAX", "ABS", "ET", "OU", "NON", "ESTVIDE"].includes(f))
        err(`fonction inconnue : ${mf[0]}`);
      return { f, args };
    }
    err(i < t.length ? `caractère inattendu « ${t[i]} »` : "formule incomplète");
  };
  let arbre;
  if (!t.trim()) arbre = { val: "" };
  else {
    arbre = expr();
    blanc();
    if (i < t.length) err(`caractère inattendu « ${t[i]} »`);
  }
  CACHE_F.set(texte, arbre);
  return arbre;
}
class ErreurDiv extends Error {}
function nombreDe(v) {
  if (v === "" || v === null || v === undefined) return 0;
  if (typeof v === "number") return v;
  const n = lireNombreFr(String(v).replace(/[€%h\s]/g, ""));
  if (n === null) throw new Error("#VALEUR");
  return n;
}
function evaluer(n, lire) {
  if ("val" in n) return n.val;
  if (n.ref !== undefined) return lire(n.ref);
  if (n.f) {
    const a = n.args,
      ev = x => evaluer(x, lire);
    const nums = () =>
      a
        .map(ev)
        .filter(v => v !== "" && (typeof v === "number" || lireNombreFr(String(v)) !== null))
        .map(nombreDe);
    switch (n.f) {
      case "SI":
        return vrai(ev(a[0])) ? (a.length > 1 ? ev(a[1]) : true) : a.length > 2 ? ev(a[2]) : false;
      case "ARRONDI": {
        const p = Math.pow(10, a.length > 1 ? nombreDe(ev(a[1])) : 0);
        return Math.round(nombreDe(ev(a[0])) * p) / p;
      }
      case "SOMME":
        return nums().reduce((x, y) => x + y, 0);
      case "MOYENNE": {
        const l = nums();
        if (!l.length) throw new ErreurDiv();
        return l.reduce((x, y) => x + y, 0) / l.length;
      }
      case "MIN": {
        const l = nums();
        return l.length ? Math.min(...l) : 0;
      }
      case "MAX": {
        const l = nums();
        return l.length ? Math.max(...l) : 0;
      }
      case "ABS":
        return Math.abs(nombreDe(ev(a[0])));
      case "ET":
        return a.every(x => vrai(ev(x)));
      case "OU":
        return a.some(x => vrai(ev(x)));
      case "NON":
        return !vrai(ev(a[0]));
      case "ESTVIDE":
        return ev(a[0]) === "";
    }
  }
  const A = () => evaluer(n.a, lire),
    B = () => evaluer(n.b, lire);
  switch (n.op) {
    case "neg":
      return -nombreDe(A());
    case "+":
      return nombreDe(A()) + nombreDe(B());
    case "-":
      return nombreDe(A()) - nombreDe(B());
    case "*":
      return nombreDe(A()) * nombreDe(B());
    case "/": {
      const d = nombreDe(B());
      if (d === 0) throw new ErreurDiv();
      return nombreDe(A()) / d;
    }
    case "^":
      return Math.pow(nombreDe(A()), nombreDe(B()));
    case "&":
      return String(A() ?? "") + String(B() ?? "");
    default: {
      // comparaisons
      let x = A(),
        y = B();
      if (x !== "" && y !== "" && (typeof x === "number" || typeof y === "number")) {
        try {
          x = nombreDe(x);
          y = nombreDe(y);
        } catch (e) {
          x = String(x);
          y = String(y);
        }
      } else if (x === "" && typeof y === "number") x = 0;
      else if (y === "" && typeof x === "number") y = 0;
      return { "=": x === y, "<>": x !== y, "<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y }[n.op];
    }
  }
}
function vrai(v) {
  return typeof v === "boolean" ? v : typeof v === "number" ? v !== 0 : !!v;
}

/** valeurs calculées d'une ligne : { idColonne: valeur } (nombre, texte ou "") */
function calculerLigne(ligne, cols, params) {
  const parNom = new Map(cols.map(c => [normNom(c.titre), c]));
  const pNom = new Map(params.map(p => [normNom(p.nom), p]));
  const memo = {},
    enCours = new Set();
  const brut = c => {
    const v = ligne[c.id];
    if (v === undefined || v === "") return "";
    if (c.type === "texte" || c.type === "date") return v;
    const n = lireNombreFr(String(v).replace(/[€\s]/g, "").replace(/%$/, ""));
    if (n === null) return v;
    return /%\s*$/.test(String(v)) ? n / 100 : n;
  };
  const valeur = c => {
    if (c.id in memo) return memo[c.id];
    if (c.type !== "formule" || (ligne[c.id] !== undefined && ligne[c.id] !== "")) return (memo[c.id] = brut(c));
    if (enCours.has(c.id)) throw new Error("#BOUCLE");
    enCours.add(c.id);
    let v;
    try {
      v = evaluer(analyserFormule(c.formule || ""), lireRef);
    } catch (e) {
      v = e instanceof ErreurDiv ? "" : e.message.startsWith("#") ? e.message : "#ERREUR";
    }
    enCours.delete(c.id);
    if (typeof v === "boolean") v = v ? "VRAI" : "FAUX";
    if (typeof v === "number" && !isFinite(v)) v = "";
    return (memo[c.id] = v);
  };
  const lireRef = nom => {
    const c = parNom.get(normNom(nom));
    if (c) {
      const v = valeur(c);
      if (typeof v === "string" && v.startsWith("#")) throw new Error(v);
      return v;
    }
    const p = pNom.get(normNom(nom));
    if (p) {
      const n = lireNombreFr(String(p.valeur || ""));
      return n === null ? p.valeur || "" : n;
    }
    throw new Error("#NOM?");
  };
  for (const c of cols) valeur(c);
  memo._lire = lireRef;
  return memo;
}
function formater(v, f) {
  if (v === "" || v === null || v === undefined) return "";
  if (typeof v === "string") return f === "date" ? dateFrIso(v) : v;
  switch (f) {
    case "euro":
      return montantFr(v) + " €";
    case "euro0":
      return Math.round(v).toLocaleString("fr-FR") + " €";
    case "pourcent":
      return Math.round(v * 100).toLocaleString("fr-FR") + " %";
    case "heures":
      return nombreFr(Math.round(v * 100) / 100) + " h";
    case "date":
      return dateFrIso(String(v));
    default:
      return nombreFr(Math.round(v * 100) / 100);
  }
}
function nouvelId() {
  try {
    return crypto.randomUUID().replace(/-/g, "");
  } catch (e) {
    return Date.now().toString(36) + Math.random().toString(36).slice(2);
  }
}
function dateSaisie(t) {
  const s = String(t || "").trim();
  if (!s) return "";
  let m = /^(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?$/.exec(s);
  if (m) {
    let a = m[3] ? Number(m[3]) : new Date().getFullYear();
    if (a < 100) a += 2000;
    return `${a}-${String(m[2]).padStart(2, "0")}-${String(m[1]).padStart(2, "0")}`;
  }
  return /^\d{4}-\d{2}-\d{2}$/.test(s) ? s : s;
}

/* ---------- l'onglet ---------- */
async function ongletChantier() {
  const R = await chApi("GET", "chantiers");
  CH.R = R;
  const cols = R.colonnes,
    params = R.params;
  if (!cols.some(c => "source" in c)) {
    const S = {
      c1: "date",
      c2: "numero",
      c3: "client",
      c4: "materiel",
      c6: "entree",
      c8: "heures",
      c9: "temps_passe",
      c10: "temps_devis",
      c11: "trajet",
    };
    cols.forEach(c => {
      c.source = S[c.id] || "";
    });
  }
  // (temps passé, relevé et devis, trajet : chacun relié à sa colonne — le serveur a déplacé les anciens réglages)
  cols.forEach(c => {
    if (c.id === "c13" && c.couleur === "seuil" && !c.echelle && normNom(c.titre) === "taux horaire") {
      c.couleur = "echelle";
      c.echelle = ["25", "26", "33"];
    }
  });
  // colonnes enregistrées avant 0.7.76 : on leur donne le remplissage depuis DF artisan des colonnes d'origine
  const vis = cols.filter(c => !c.cache);
  const colDate = cols.find(c => c.type === "date");
  // exercice d'une date (option « Début de l'exercice comptable » de la comptabilité : « 2026-2027 » ou « 2026 »)
  const md = Number(R.mois_debut_exercice) || 10;
  const exDe = iso => {
    if (!iso || !/^\d{4}-\d{2}/.test(iso)) return "";
    const a = Number(iso.slice(0, 4)),
      m = Number(iso.slice(5, 7));
    if (md === 1) return String(a);
    return m >= md ? `${a}-${a + 1}` : `${a - 1}-${a}`;
  };
  const exercices = [...new Set(R.lignes.map(l => exDe(colDate && l[colDate.id])).filter(Boolean))].sort();
  let lignes = R.lignes;
  if (CH.filtre !== "tout" && colDate) lignes = lignes.filter(l => exDe(l[colDate.id]) === CH.filtre);
  // tri par une colonne (clic sur son titre ; 2e clic : ordre inverse ; 3e clic : ordre d'origine)
  if (CH.tri && cols.some(c => c.id === CH.tri.id)) {
    const k = new Map(lignes.map(l => [l, calculerLigne(l, cols, params)[CH.tri.id]]));
    const sens = CH.tri.desc ? -1 : 1;
    lignes = lignes.slice().sort((a, b) => {
      const x = k.get(a),
        y = k.get(b);
      if (x === "" || x === undefined) return y === "" || y === undefined ? 0 : 1; // cases vides toujours en bas
      if (y === "" || y === undefined) return -1;
      if (typeof x === "number" && typeof y === "number") return (x - y) * sens;
      return String(x).localeCompare(String(y), "fr", { numeric: true, sensitivity: "base" }) * sens;
    });
  }
  const vides = () => Array.from({ length: 20 }, () => ({ _id: nouvelId(), _neuve: true }));
  const L = lignes.concat(vides());
  let calc = L.map(l => calculerLigne(l, cols, params));
  const texte = (l, k) => vis.map(c => (l._neuve && !Object.keys(l).some(x => !x.startsWith("_")) ? "" : formater(k[c.id], c.format)));
  const seuil = (c, k) => {
    try {
      return nombreDe(evaluer(analyserFormule(c.seuil || "0"), k._lire));
    } catch (e) {
      return null;
    }
  };
  const g = new Grille(
    vis.map(c => ({
      cle: c.id,
      titre: c.titre + (c.type === "formule" ? " ƒ" : "") + (CH.tri && CH.tri.id === c.id ? (CH.tri.desc ? " ▼" : " ▲") : ""),
      largeur: c.largeur || 90,
      type: c.type === "date" ? "date" : c.type === "texte" ? "texte" : "num",
      aide: c.type === "formule" ? `${c.titre} = ${c.formule}` : c.titre,
    })),
    {
      index: true,
      largeurIndex: 38,
      entete: c => {
        const id = vis[c].id;
        CH.tri = !CH.tri || CH.tri.id !== id ? { id, desc: false } : !CH.tri.desc ? { id, desc: true } : null;
        ongletChantier();
      },
      style: (r, ci) => {
        const c = vis[ci],
          l = L[r],
          k = calc[r];
        if (!l || !k) return null;
        const v = k[c.id],
          st = {};
        if (c.type === "formule" && l[c.id] !== undefined && l[c.id] !== "") {
          st.fg = "#6d28d9";
          st.italique = true;
          st.note = `Valeur tapée à la place de la formule (${c.formule}). Suppr : revenir à la formule.`;
        } else if (c.type === "formule") st.bg = r % 2 ? "#E4E9F1" : "#F3F5F9";
        if (typeof v === "string" && v.startsWith("#")) {
          st.fg = "#B42318";
          st.note =
            v === "#NOM?"
              ? "Nom de colonne ou de paramètre inconnu dans la formule"
              : v === "#VALEUR"
                ? "Un texte est utilisé dans un calcul"
                : v === "#BOUCLE"
                  ? "La formule se sert d'elle-même"
                  : "Formule incorrecte";
        }
        if (typeof v === "number") {
          if (c.couleur === "positif_rouge" && Math.abs(v) > 1e-9) st.fg = v > 0 ? "#C00000" : "#00803A";
          if (c.couleur === "positif_vert" && Math.abs(v) > 1e-9) st.fg = v > 0 ? "#00803A" : "#C00000";
          if (c.couleur === "echelle") {
            // dégradé rouge → jaune → vert, comme la mise en forme du fichier Excel
            const e = (c.echelle || []).map(x => {
              try {
                return nombreDe(evaluer(analyserFormule(String(x || "0")), k._lire));
              } catch (er) {
                return null;
              }
            });
            if (e.length === 3 && e.every(x => x !== null)) st.bg = degrade(Math.max(e[0], Math.min(e[2], v)), e[0], e[1], e[2]);
          }
          if (c.couleur === "seuil") {
            const s = seuil(c, k);
            if (s !== null) {
              st.bg = v < s ? "#FFC7CE" : "#C6EFCE";
              st.fg = v < s ? "#9C0006" : "#006100";
            }
          }
        }
        return st;
      },
      surSelection: () => {
        svSelection(g.stats());
        const c = vis[g.c];
        svStatut(c ? (c.type === "formule" ? `${c.titre} = ${c.formule}` : c.titre) : "");
      },
      surModif: ch => {
        const touches = new Map();
        for (const x of ch) {
          const c = vis[x.c],
            l = L[x.r];
          if (!c || !l) continue;
          let v = String(x.nouveau ?? "").trim();
          if (c.type === "date") v = dateSaisie(v);
          else if (c.type !== "texte" && v) {
            const brut = v.replace(/[€\s]/g, "");
            const n = lireNombreFr(brut.replace(/%$|h$/, ""));
            if (n !== null) v = /%$/.test(brut) ? nombreFr(n) + " %" : String(n).replace(".", ",");
          }
          if (v) l[c.id] = v;
          else delete l[c.id];
          if (Array.isArray(l.auto)) l.auto = l.auto.filter(k => k !== c.id); // case modifiée à la main : elle est à vous
          delete l._neuve;
          touches.set(x.r, l);
        }
        for (const [r, l] of touches) {
          calc[r] = calculerLigne(l, cols, params);
          g.majLigne(r, texte(l, calc[r]));
        }
        CH.majTotaux();
        if (L.length - Math.max(...[...touches.keys()], 0) < 6) {
          const n = vides();
          L.push(...n);
          calc.push(...n.map(l => calculerLigne(l, cols, params)));
          g.ajouterLignes(n.length);
        }
        const colNum = cols.find(c => c.source === "numero");
        // (temps reliés au devis, dans les 2 sens : intervention, relevé et devis, trajets)
        const colsTemps = cols.filter(c => ["temps_passe", "temps_devis", "trajet"].includes(c.source));
        // temps de la ligne envoyés au devis quand ils changent
        const tempsTapes =
          colsTemps.length && colNum ? [...touches.entries()].filter(([r, l]) => l[colNum.id]).map(([r, l]) => [r, l]) : [];
        const aRemplir = colNum
          ? ch.filter(x => vis[x.c] && vis[x.c].id === colNum.id && String(x.nouveau || "").trim()).map(x => [x.r, L[x.r]])
          : [];
        return enFile(async () => {
          for (const [r, l] of aRemplir) {
            let d;
            try {
              d = await chApi("GET", "chantiers/devis?numero=" + encodeURIComponent(l[colNum.id] || ""));
            } catch (er) {
              continue;
            }
            if (!d || !d.numero) {
              svStatut(`Pas de devis ni de facture « ${l[colNum.id]} » dans DF artisan.`);
              continue;
            }
            // même chantier déjà dans le tableau (même n°, ou son devis / sa facture) : pas de ligne en double
            let dbl = -1;
            try {
              const x = await chApi("GET", `chantiers/doublon?numero=${encodeURIComponent(l[colNum.id])}&id=${l._id}`);
              if (x.id) dbl = L.findIndex(y => y._id === x.id);
            } catch (er) {
              /* */
            }
            if (dbl >= 0) {
              if (
                confirm(
                  `Ce chantier est déjà dans le tableau, ligne ${dbl + 1} (n° ${L[dbl][colNum.id]}).\n\nOK : aller à cette ligne (la ligne en double est retirée).\nAnnuler : garder les deux lignes.`
                )
              ) {
                const autres = Object.keys(l).filter(k => !k.startsWith("_") && k !== colNum.id && k !== "auto");
                if (!autres.length) {
                  try {
                    await chApi("POST", "chantiers/supprimer", { ids: [l._id] });
                  } catch (er) {
                    /* */
                  }
                  touches.delete(r);
                  CH.allerA = L[dbl]._id;
                  await ongletChantier();
                } else {
                  delete l[colNum.id];
                  calc[r] = calculerLigne(l, cols, params);
                  g.majLigne(r, texte(l, calc[r]));
                  g.choisir(dbl, 0);
                  continue;
                }
                return;
              }
            }
            const remplies = [];
            for (const c of cols) {
              const v = d[c.source];
              if (
                !c.source ||
                c.source === "numero" ||
                v === null ||
                v === undefined ||
                v === "" ||
                (typeof v === "number" && v === 0 && c.source !== "materiel")
              )
                continue;
              // jamais par-dessus ce qui est tapé ; ce qui avait été rempli depuis un autre n° est remplacé
              const auto = Array.isArray(l.auto) ? l.auto : [];
              // colonne calculée (ex. temps total) : rien à forcer si ses éléments sont déjà dans la ligne
              if (
                c.type === "formule" &&
                [...String(c.formule || "").matchAll(/\[([^\]]*)\]/g)].some(m => {
                  const x = cols.find(y => normNom(y.titre) === normNom(m[1]));
                  return x && l[x.id] !== undefined && l[x.id] !== "";
                })
              )
                continue;
              if (l[c.id] !== undefined && l[c.id] !== "" && !auto.includes(c.id)) continue;
              l[c.id] = typeof v === "number" ? String(v).replace(".", ",") : String(v);
              remplies.push(c.titre);
              l.auto = [...new Set([...auto, c.id])];
            }
            if (remplies.length) {
              calc[r] = calculerLigne(l, cols, params);
              g.majLigne(r, texte(l, calc[r]));
              CH.majTotaux();
              touches.set(r, l);
              svStatut(
                `Rempli depuis ${d.numero}${d.devis && d.devis !== d.numero ? " (devis " + d.devis + ")" : ""} : ${remplies.join(", ")}.`
              );
            }
          }
          for (const l of touches.values()) {
            const v = {};
            for (const k in l) if (!k.startsWith("_")) v[k] = l[k];
            try {
              await chApi("POST", "chantiers/ligne", { id: l._id, valeurs: v });
            } catch (er) {
              svStatut(er.message, true);
            }
          }
          // temps passé : reporté dans le devis de DF artisan (et l'analyse du devis le montre)
          for (const [r, l] of tempsTapes)
            for (const colTps of colsTemps) {
              const v = calc[r] ? calc[r][colTps.id] : "";
              const val = typeof v === "number" ? String(Math.round(v * 100) / 100).replace(".", ",") : "";
              l._pousse = l._pousse && typeof l._pousse === "object" ? l._pousse : {};
              const avant = l._pousse[colTps.source];
              if (val === (avant ?? null) || (!val && avant === undefined)) continue;
              l._pousse[colTps.source] = val;
              try {
                const x = await chApi("POST", "chantiers/temps", { numero: l[colNum.id], valeur: val, champ: colTps.source });
                if (x.ok) svStatut(`${colTps.titre} (${val || "vide"}) reporté dans ${x.devis} (DF artisan).`);
              } catch (er) {
                /* */
              }
            }
        });
      },
      menu: (r, c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          {
            libelle: "Supprimer la ligne",
            danger: true,
            action: async () => {
              const ids = g
                .lignesChoisies()
                .map(i => L[i])
                .filter(l => l && !l._neuve)
                .map(l => l._id);
              if (!ids.length) return;
              if (!confirm(`Supprimer ${ids.length} chantier(s) ?`)) return;
              await chApi("POST", "chantiers/supprimer", { ids });
              ongletChantier();
            },
          },
          {
            libelle: "Insérer la date du jour",
            raccourci: "Ctrl+;",
            desactive: vis[c] && vis[c].type !== "date",
            action: () => g.o.dateDuJour(),
          },
          "-",
          ...g.menuStandard(),
        ]),
      menuEntete: (c, ev) =>
        ouvrirMenuContextuel(ev.clientX, ev.clientY, [
          {
            libelle: "Renommer la colonne…",
            action: async () => {
              const t = prompt("Nom de la colonne :", vis[c].titre);
              if (t && t.trim()) {
                renommerColonne(cols, params, vis[c], t.trim());
                await sauverConfig(cols, params);
                ongletChantier();
              }
            },
          },
          vis[c].type === "formule" ? { libelle: "Modifier la formule…", action: () => fenetreColonnes(vis[c].id) } : null,
          {
            libelle: "Masquer la colonne",
            action: async () => {
              vis[c].cache = true;
              await sauverConfig(cols, params);
              ongletChantier();
            },
          },
          { libelle: "Colonnes et formules…", action: () => fenetreColonnes() },
          "-",
          ...g.menuColonne(c),
        ]),
      dateDuJour: () => {
        if (vis[g.c] && vis[g.c].type === "date")
          g.appliquer([{ r: g.r, c: g.c, nouveau: dateFrIso(new Date().toISOString().slice(0, 10)) }]);
      },
      largeurs: debounce(l => {
        l.forEach((w, i) => {
          vis[i].largeur = w;
        });
        sauverConfig(cols, params);
      }, 600),
    }
  );
  g.charger(L.map((l, i) => texte(l, calc[i])));
  // ligne des totaux : somme, moyenne, ou la formule calculée sur les totaux (ex. taux horaire = Σ bénéfice / Σ temps)
  const modeTotal = c =>
    c.total ||
    (c.type === "texte" || c.type === "date"
      ? "aucun"
      : c.type === "formule" && (c.format === "pourcent" || c.couleur === "seuil")
        ? "formule"
        : "somme");
  const somme = c => {
    let s = 0,
      n = 0;
    calc.forEach(k => {
      if (typeof k[c.id] === "number") {
        s += k[c.id];
        n++;
      }
    });
    return [s, n];
  };
  const texteTotaux = () => {
    const tot = {};
    for (const c of cols) {
      const m = modeTotal(c);
      if (m === "somme" || m === "moyenne") {
        const [s, n] = somme(c);
        if (n) tot[c.id] = String(m === "moyenne" ? s / n : s).replace(".", ",");
      }
    }
    const kTot = calculerLigne(
      tot,
      cols.map(c => (modeTotal(c) === "formule" ? c : c.type === "formule" ? Object.assign({}, c, { type: "nombre" }) : c)),
      params
    );
    const n = L.filter(l => Object.keys(l).some(x => !x.startsWith("_"))).length;
    return (
      `${n} chantier(s)      ` +
      vis
        .filter(c => modeTotal(c) !== "aucun" && typeof kTot[c.id] === "number")
        .map(c => `${c.titre}${modeTotal(c) === "moyenne" ? " (moyenne)" : ""} : ${formater(kTot[c.id], c.format)}`)
        .join("      ")
    );
  };
  const bas = h("div", { class: "sv-bas-syn" });
  CH.majTotaux = () => {
    bas.textContent = texteTotaux();
  };
  const choix = h(
    "select",
    {},
    h("option", { value: "tout" }, "Tous les chantiers"),
    exercices.map(x => h("option", { value: x, selected: x === CH.filtre }, "Exercice " + x))
  );
  choix.value = CH.filtre;
  choix.addEventListener("change", () => {
    CH.filtre = choix.value;
    ongletChantier();
  });
  const cachees = cols.filter(c => c.cache);
  SV.corps.replaceChildren(
    h(
      "div",
      { class: "sv-plein" },
      h(
        "div",
        { class: "sv-titre-onglet" },
        choix,
        h("button", { class: "btn", onclick: () => fenetreColonnes() }, "Colonnes et formules…"),
        cachees.length ? h("span", { class: "sous" }, `${cachees.length} colonne(s) masquée(s)`) : null,
        h("span", { class: "espace" }),
        params.map(p => {
          const i = h("input", { type: "text", class: "nombre", value: p.valeur, style: "width:80px" });
          i.addEventListener("change", async () => {
            p.valeur = i.value;
            await sauverConfig(cols, params);
            ongletChantier();
          });
          return h("label", { class: "sv-saisie-haut", title: `Utilisable dans les formules : [${p.nom}]` }, p.nom + " :", i);
        }),
        h(
          "button",
          {
            class: "btn",
            title: "Reprendre l'onglet « Suivi par chantier » d'un fichier Excel",
            onclick: async () => {
              try {
                const r = await chApi("POST", "chantiers/importer", {});
                if (r.annule) return;
                toast(r.message);
                ongletChantier();
              } catch (er) {
                erreur(er);
              }
            },
          },
          "Reprendre depuis Excel…"
        )
      ),
      h("div", { class: "sv-zone-grille" }, g.el),
      bas,
      h(
        "p",
        { class: "aide", style: "margin:0" },
        "Clic sur un titre : trier (2e clic : ordre inverse, 3e : ordre d'origine). Tapez le n° d'un devis de DF artisan : la date, le client, le matériel, le montant HT et les heures prévues se remplissent (cases vides seulement). Les colonnes ƒ sont calculées (fond gris) ; une valeur tapée à leur place est gardée pour cette ligne (en violet), Suppr remet la formule. Clic droit sur un titre : renommer, modifier la formule, masquer."
      )
    )
  );
  CH.g = g;
  CH.majTotaux();
  const cible = CH.allerA ? L.findIndex(x => x._id === CH.allerA) : -1;
  CH.allerA = null;
  if (cible >= 0) setTimeout(() => g.choisir(cible, 0), 0);
  else if (CH.filtre === "tout") {
    const d = lignes.length;
    setTimeout(() => {
      g.choisir(Math.max(d, 0), 0);
    }, 0);
  }
  g.el.focus();
}
function renommerColonne(cols, params, c, nouveau) {
  const ancien = c.titre;
  c.titre = nouveau;
  const re = new RegExp("\\[\\s*" + ancien.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/\s+/g, "\\s+") + "\\s*\\]", "gi");
  for (const x of cols) {
    if (x.formule) x.formule = x.formule.replace(re, `[${nouveau}]`);
    if (x.seuil) x.seuil = x.seuil.replace(re, `[${nouveau}]`);
  }
}
async function sauverConfig(cols, params) {
  CACHE_F.clear();
  await chApi("POST", "chantiers/config", { colonnes: cols, params });
}

/* ---------- colonnes et formules ---------- */
function fenetreColonnes(focusId) {
  const cols = JSON.parse(JSON.stringify(CH.R.colonnes)),
    params = JSON.parse(JSON.stringify(CH.R.params));
  const titresAvant = new Map(cols.map(c => [c.id, c.titre]));
  const corps = h("tbody"),
    corpsP = h("tbody"),
    msg = h("p", { class: "sous" });
  const TYPES = [
    ["texte", "Saisie (texte)"],
    ["nombre", "Saisie (nombre)"],
    ["date", "Date"],
    ["formule", "Formule ƒ"],
  ];
  const FORMATS = [
    ["nombre", "Nombre"],
    ["euro", "€ (2 décimales)"],
    ["euro0", "€ (arrondi)"],
    ["heures", "Heures (h)"],
    ["pourcent", "Pourcentage"],
    ["texte", "Texte"],
    ["date", "Date"],
  ];
  const SOURCES = [
    ["", "—"],
    ["numero", "N° du devis (clé)"],
    ["date", "Date du document tapé"],
    ["client", "Client - objet"],
    ["materiel", "Achats (fournitures)"],
    ["entree", "Montant HT du devis"],
    ["heures", "Heures prévues"],
    ["temps_passe", "Temps passé du devis : intervention (relié dans les 2 sens)"],
    ["temps_devis", "Temps du relevé et du devis (relié dans les 2 sens)"],
    ["trajet", "Trajets du devis, en heures (relié dans les 2 sens)"],
  ];
  const TOTAUX = [
    ["", "Auto"],
    ["somme", "Somme"],
    ["moyenne", "Moyenne"],
    ["formule", "Formule sur les totaux"],
    ["aucun", "Aucun"],
  ];
  const COULEURS = [
    ["", "—"],
    ["positif_rouge", "Rouge si > 0, vert si < 0"],
    ["positif_vert", "Vert si > 0, rouge si < 0"],
    ["seuil", "Rouge si < seuil, vert sinon"],
    ["echelle", "Dégradé rouge → jaune → vert"],
  ];
  const sel = (vals, v, f) => {
    const s = h(
      "select",
      {},
      vals.map(([k, l]) => h("option", { value: k, selected: k === (v || "") }, l))
    );
    s.addEventListener("change", () => f(s.value));
    return s;
  };
  const dessiner = () => {
    corps.replaceChildren(
      ...cols.map((c, i) => {
        const titre = h("input", { type: "text", value: c.titre, style: "width:230px" });
        titre.addEventListener("input", () => {
          c.titre = titre.value;
        });
        const f = h("input", {
          type: "text",
          value: c.formule || "",
          style: "width:100%;font-family:monospace;font-size:12px",
          disabled: c.type !== "formule",
          placeholder: c.type === "formule" ? "ex. [entrée] - [Matériel]" : "",
        });
        f.addEventListener("input", () => {
          c.formule = f.value;
          tester();
        });
        const seuilI = h("input", {
          type: "text",
          value: c.seuil || "",
          style: "width:120px;font-size:12px",
          placeholder: "[Taux horaire visé]",
          class: c.couleur === "seuil" ? "" : "cache",
        });
        seuilI.addEventListener("input", () => {
          c.seuil = seuilI.value;
        });
        const tr = h(
          "tr",
          { class: c.id === focusId ? "sel" : "" },
          h(
            "td",
            {},
            (() => {
              const cb = h("input", { type: "checkbox", checked: !c.cache, title: "Afficher la colonne" });
              cb.addEventListener("change", () => {
                c.cache = !cb.checked;
              });
              return cb;
            })()
          ),
          h("td", {}, titre),
          h(
            "td",
            {},
            sel(TYPES, c.type, v => {
              c.type = v;
              if (v === "date") c.format = "date";
              if (v === "texte") c.format = "texte";
              dessiner();
            })
          ),
          h(
            "td",
            {},
            sel(FORMATS, c.format, v => {
              c.format = v;
            })
          ),
          h("td", { style: "min-width:280px" }, f),
          h(
            "td",
            {},
            sel(COULEURS, c.couleur, v => {
              c.couleur = v;
              if (v === "echelle" && !c.echelle) c.echelle = ["25", "26", "33"];
              dessiner();
            }),
            seuilI,
            c.couleur === "echelle"
              ? h(
                  "div",
                  {
                    style: "display:flex;gap:3px;margin-top:3px",
                    title: "Rouge en dessous du 1er, jaune au 2e, vert au-dessus du 3e (nombre ou [paramètre])",
                  },
                  [0, 1, 2].map(j => {
                    const i2 = h("input", {
                      type: "text",
                      value: (c.echelle || [])[j] || "",
                      style: "width:52px;font-size:12px",
                      placeholder: ["rouge", "jaune", "vert"][j],
                    });
                    i2.addEventListener("input", () => {
                      c.echelle = c.echelle || ["", "", ""];
                      c.echelle[j] = i2.value;
                    });
                    return i2;
                  })
                )
              : null
          ),
          h(
            "td",
            {},
            sel(TOTAUX, c.total, v => {
              c.total = v;
            })
          ),
          h(
            "td",
            {},
            sel(SOURCES, c.source, v => {
              c.source = v;
            })
          ),
          h(
            "td",
            { style: "white-space:nowrap" },
            h(
              "button",
              {
                class: "btn petit",
                title: "Monter",
                onclick: () => {
                  if (i > 0) {
                    [cols[i - 1], cols[i]] = [cols[i], cols[i - 1]];
                    dessiner();
                  }
                },
              },
              "▲"
            ),
            h(
              "button",
              {
                class: "btn petit",
                title: "Descendre",
                onclick: () => {
                  if (i < cols.length - 1) {
                    [cols[i + 1], cols[i]] = [cols[i], cols[i + 1]];
                    dessiner();
                  }
                },
              },
              "▼"
            ),
            h(
              "button",
              {
                class: "btn petit danger",
                title: "Supprimer la colonne (ses valeurs restent enregistrées dans les lignes)",
                onclick: () => {
                  if (confirm(`Supprimer la colonne « ${c.titre} » ?`)) {
                    cols.splice(i, 1);
                    dessiner();
                  }
                },
              },
              "✕"
            )
          )
        );
        if (c.id === focusId) setTimeout(() => (c.type === "formule" ? f : titre).focus(), 50);
        return tr;
      })
    );
    corpsP.replaceChildren(
      ...params.map((p, i) => {
        const n = h("input", { type: "text", value: p.nom, style: "width:200px" }),
          v = h("input", { type: "text", class: "nombre", value: p.valeur, style: "width:100px" });
        n.addEventListener("input", () => {
          p.nom = n.value;
        });
        v.addEventListener("input", () => {
          p.valeur = v.value;
        });
        return h(
          "tr",
          {},
          h("td", {}, n),
          h("td", {}, v),
          h(
            "td",
            {},
            h(
              "button",
              {
                class: "btn petit danger",
                onclick: () => {
                  params.splice(i, 1);
                  dessiner();
                },
              },
              "✕"
            )
          )
        );
      })
    );
    tester();
  };
  const tester = () => {
    const err = [];
    for (const c of cols)
      if (c.type === "formule") {
        try {
          analyserFormule(c.formule || "");
        } catch (e) {
          err.push(`« ${c.titre} » : ${e.message}`);
        }
      }
    const noms = new Set([...cols.map(c => normNom(c.titre)), ...params.map(p => normNom(p.nom))]);
    for (const c of cols)
      if (c.type === "formule")
        for (const m of (c.formule || "").matchAll(/\[([^\]]*)\]/g))
          if (!noms.has(normNom(m[1]))) err.push(`« ${c.titre} » : [${m[1]}] n'est ni une colonne ni un paramètre`);
    msg.textContent = err.length ? "⚠ " + err.join(" ; ") : "✔ Formules correctes";
    msg.style.color = err.length ? "#B42318" : "#1E7B34";
    return !err.length;
  };
  const enregistrer = async () => {
    CACHE_F.clear();
    if (!tester() && !confirm("Certaines formules ont une erreur (la case affichera #ERREUR ou #NOM?). Enregistrer quand même ?")) return;
    // nom de colonne changé : les formules qui l'utilisent suivent
    for (const c of cols) {
      const avant = titresAvant.get(c.id);
      if (avant && avant !== c.titre) {
        const t = c.titre;
        c.titre = avant;
        renommerColonne(cols, params, c, t);
      }
    }
    try {
      await sauverConfig(cols, params);
      fermerModale();
      ongletChantier();
    } catch (er) {
      erreur(er);
    }
  };
  dessiner();
  ouvrirModale(
    "Colonnes et formules — rentabilité des chantiers",
    h(
      "div",
      {},
      h(
        "p",
        { class: "sous", style: "margin-top:0" },
        "Rempli depuis DF artisan : en tapant le n° d'un devis (ou d'une facture) dans la colonne « clé », les cases vides des colonnes choisies se remplissent depuis le devis. Total (ligne du bas) : la somme, la moyenne, ou la formule appliquée aux totaux (ex. taux horaire = total des bénéfices ÷ total des heures). Formules : [Nom de colonne] ou [Nom de paramètre], + − * / ^, comparaisons = <> < > <= >=, & pour coller du texte, \"texte\", et SI(condition; si oui; si non), ARRONDI(x; décimales), SOMME(a; b; …), MOYENNE, MIN, MAX, ABS, ET, OU, NON, ESTVIDE(x). Séparateur : « ; ». Renommer une colonne met à jour les formules qui l'utilisent."
      ),
      h(
        "div",
        { class: "sv-liste-fact", style: "height:min(46vh,430px)" },
        h(
          "table",
          { class: "resultats sv-cols" },
          h(
            "thead",
            {},
            h(
              "tr",
              {},
              ["Visible", "Nom", "Type", "Format", "Formule", "Couleur", "Total", "Rempli depuis DF artisan", ""].map(x => h("th", {}, x))
            )
          ),
          corps
        )
      ),
      h(
        "div",
        { style: "display:flex;gap:8px;margin-top:6px" },
        h(
          "button",
          {
            class: "btn",
            onclick: () => {
              const n = Math.max(0, ...cols.map(c => Number(String(c.id).slice(1)) || 0)) + 1;
              cols.push({ id: "c" + n, titre: "Nouvelle colonne", type: "nombre", format: "nombre", largeur: 90 });
              focusId = "c" + n;
              dessiner();
            },
          },
          "+ Ajouter une colonne"
        ),
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              if (!confirm("Remettre les colonnes et formules d'origine (celles du fichier Excel) ? Les valeurs des lignes sont gardées."))
                return;
              await chApi("POST", "chantiers/config", { defaut: true });
              CACHE_F.clear();
              fermerModale();
              ongletChantier();
            },
          },
          "Rétablir les colonnes d'origine"
        )
      ),
      msg,
      h("h4", { style: "margin:10px 0 4px" }, "Paramètres (utilisables dans les formules)"),
      h("table", { class: "resultats", style: "width:auto" }, corpsP),
      h(
        "button",
        {
          class: "btn petit",
          onclick: () => {
            params.push({ nom: "Nouveau paramètre", valeur: "0" });
            dessiner();
          },
        },
        "+ Ajouter un paramètre"
      )
    ),
    [
      h("button", { class: "btn", onclick: fermerModale }, "Annuler"),
      h("button", { class: "btn principal", onclick: enregistrer }, "Enregistrer"),
    ],
    { largeur: "min(1250px, 98vw)" }
  );
}
