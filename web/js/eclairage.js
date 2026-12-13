"use strict";
/* Module Électricien > Étude d'éclairement : disposition de spots dans une pièce rectangulaire,
   éclairement moyen (flux total / surface) et carte des lux au sol (cône à intensité uniforme, E = I·cos³α / h²).
   Étude rudimentaire : ne tient pas compte de la couleur des murs et du sol (réflexions).
   Les configurations du « panier » sont enregistrées dans les paramètres (plans.eclairage). */

const ECL = { PLAN_W: 500, CW: 600, CH: 400 };
const ECL_DEFAUT = { mode: "centered", W: 5, L: 4, H: 2.5, hp: 0, n: 6, angle: 60, lm: 500, rows: "", heat: true, lux: "" };

function eclLignes(n, lignes) {
  // répartition symétrique des spots par ligne (ex. 5 spots sur 3 lignes : 2-1-2)
  const cnt = Array(lignes).fill(Math.floor(n / lignes));
  let extra = n % lignes;
  const pick = [];
  if (extra % 2 === 1 && lignes % 2 === 1) {
    pick.push((lignes - 1) / 2);
    extra--;
  }
  for (let i = 0; i < Math.floor(extra / 2); i++) pick.push(i, lignes - 1 - i);
  if (extra % 2 === 1) pick.push(Math.floor(extra / 2));
  pick.forEach(i => cnt[i]++);
  return cnt;
}
function eclDisposition(p, lignes, mode) {
  // « lignes » = lignes parallèles au mur le plus long
  lignes = Math.min(lignes, p.n);
  const alongX = p.W >= p.L;
  const lenA = alongX ? p.W : p.L,
    lenC = alongX ? p.L : p.W;
  const counts = eclLignes(p.n, lignes),
    maxA = Math.max(...counts);
  const k = mode === "centered" ? 1 : 0;
  const pA = lenA / (maxA + k),
    pC = lenC / (lignes + k);
  const oC = mode === "centered" ? pC : pC / 2;
  const pts = [];
  counts.forEach((m, i) => {
    for (let j = 0; j < m; j++) {
      const a = lenA / 2 + (j - (m - 1) / 2) * pA,
        c = oC + i * pC;
      pts.push(alongX ? { x: a, y: c } : { x: c, y: a });
    }
  });
  pts.sort((u, v) => (Math.abs(u.y - v.y) > 1e-9 ? u.y - v.y : u.x - v.x));
  return {
    W: p.W,
    L: p.L,
    n: p.n,
    pts,
    counts,
    mode,
    cols: alongX ? maxA : lignes,
    rows: alongX ? lignes : maxA,
    spX: alongX ? pA : pC,
    spY: alongX ? pC : pA,
    offX: pts[0].x,
    offY: pts[0].y,
    radius: p.radius,
    lm: p.lm,
    h: p.H - p.hp,
    half: ((p.angle / 2) * Math.PI) / 180,
    heat: p.heat,
  };
}
function eclLignesAuto(p) {
  let best = 1,
    bestScore = Infinity;
  for (let l = 1; l <= Math.min(p.n, 20); l++) {
    if (p.n % l !== 0) continue;
    const lay = eclDisposition(p, l, p.mode),
      score = Math.abs(lay.spX - lay.spY);
    if (score < bestScore) {
      bestScore = score;
      best = l;
    }
  }
  return best;
}
/** nombre de lignes : vide (ou « auto ») = automatique, sinon le nombre tapé (de 1 au nombre de spots) */
const eclLignesChoisies = p => {
  const n = Math.round(nombre(p.rows));
  return !n || p.rows === "auto" ? eclLignesAuto(p) : Math.max(1, Math.min(n, p.n));
};

/** valeurs lues + contrôles ; renvoie { p } ou { erreurs } */
function eclVerifier(v) {
  const p = {
    ...v,
    W: nombre(v.W),
    L: nombre(v.L),
    H: nombre(v.H),
    hp: nombre(v.hp) || 0,
    n: Math.round(nombre(v.n)),
    angle: nombre(v.angle),
    lm: nombre(v.lm),
  };
  const err = [];
  if (!(p.W > 0 && p.L > 0)) err.push("Dimensions de la pièce invalides.");
  if (!(p.n >= 1)) err.push("Nombre de spots invalide.");
  if (!(p.angle > 0 && p.angle < 180)) err.push("Angle de diffusion invalide (entre 0 et 180°).");
  if (!(p.lm > 0)) err.push("Flux lumineux invalide.");
  if (!(p.H > p.hp)) err.push("La hauteur sous plafond doit être supérieure au plan de travail.");
  if (err.length) return { erreurs: err };
  p.radius = Math.tan(((p.angle / 2) * Math.PI) / 180) * (p.H - p.hp);
  return { p };
}
function eclInfos(p, lay) {
  const f = v => v.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const surface = p.W * p.L,
    total = p.n * p.lm;
  const lignes = [
    ["Surface", f(surface) + " m²"],
    ["Flux lumineux total", total.toLocaleString("fr-FR") + " lm"],
    ["Rayon de la zone éclairée", f(p.radius) + " m"],
    ["Éclairement moyen obtenu", (total / surface).toLocaleString("fr-FR", { maximumFractionDigits: 1 }) + " lux"],
  ];
  const alertes = [];
  if (Math.max(lay.cols > 1 ? lay.spX : 0, lay.rows > 1 ? lay.spY : 0) > 2 * p.radius)
    alertes.push("Les zones éclairées ne se touchent pas (entraxe > 2 × rayon) : risque de zones sombres.");
  return { lignes, alertes };
}

// ---------- dessin ----------
function eclCote(ctx, x1, y1, x2, y2, texte, couleur = "red") {
  const dx = x2 - x1,
    dy = y2 - y1,
    len = Math.hypot(dx, dy);
  if (len < 12) return;
  ctx.save();
  ctx.strokeStyle = couleur;
  ctx.fillStyle = couleur;
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(x1, y1);
  ctx.lineTo(x2, y2);
  ctx.stroke();
  const fleche = (px, py, tx, ty) => {
    const a = Math.atan2(ty - py, tx - px),
      s = 8;
    ctx.beginPath();
    ctx.moveTo(px, py);
    ctx.lineTo(px + Math.cos(a + Math.PI / 6) * s, py + Math.sin(a + Math.PI / 6) * s);
    ctx.lineTo(px + Math.cos(a - Math.PI / 6) * s, py + Math.sin(a - Math.PI / 6) * s);
    ctx.closePath();
    ctx.fill();
  };
  fleche(x1, y1, x2, y2);
  fleche(x2, y2, x1, y1);
  ctx.font = "12px Arial";
  const w = ctx.measureText(texte).width;
  let tx, ty;
  if (Math.abs(dy) < 1e-3) {
    tx = Math.max(2, (x1 + x2) / 2 - w / 2);
    ty = y1 - 8;
  } else {
    tx = x1 - 6 - w;
    ty = (y1 + y2) / 2 + 4;
    if (tx < 2) tx = x1 + 6;
  }
  ctx.lineWidth = 3;
  ctx.strokeStyle = "rgba(255,255,255,0.9)";
  ctx.strokeText(texte, tx, ty);
  ctx.fillText(texte, tx, ty);
  ctx.restore();
}
function eclLux(lay, x, y) {
  const I = lay.lm / (2 * Math.PI * (1 - Math.cos(lay.half)));
  let e = 0;
  for (const s of lay.pts) {
    const d = Math.hypot(x - s.x, y - s.y);
    if (d <= lay.radius) {
      const c = lay.h / Math.hypot(d, lay.h);
      e += (I * c * c * c) / (lay.h * lay.h);
    }
  }
  return e;
}
const ECL_ORANGE = [
  [255, 232, 180],
  [255, 196, 100],
  [245, 140, 30],
  [200, 80, 0],
  [120, 35, 0],
];
function eclCouleur(t) {
  const x = Math.min(Math.max(t, 0), 1) * (ECL_ORANGE.length - 1);
  const i = Math.min(Math.floor(x), ECL_ORANGE.length - 2),
    f = x - i;
  return ECL_ORANGE[i].map((v, k) => Math.round(v + (ECL_ORANGE[i + 1][k] - v) * f));
}
let eclCacheCarte = null;
function eclCarte(lay) {
  const cle = [lay.W, lay.L, lay.n, lay.spX, lay.spY, lay.offX, lay.offY, lay.radius, lay.lm, lay.h].join();
  if (eclCacheCarte && eclCacheCarte.cle === cle) return eclCacheCarte;
  const large = lay.W >= lay.L,
    N = 400;
  const nx = large ? N : Math.max(8, Math.round((N * lay.W) / lay.L)),
    ny = large ? Math.max(8, Math.round((N * lay.L) / lay.W)) : N;
  const vals = new Float32Array(nx * ny);
  let min = Infinity,
    max = 0,
    somme = 0;
  for (let j = 0; j < ny; j++)
    for (let i = 0; i < nx; i++) {
      const v = eclLux(lay, ((i + 0.5) / nx) * lay.W, ((j + 0.5) / ny) * lay.L);
      vals[j * nx + i] = v;
      somme += v;
      if (v < min) min = v;
      if (v > max) max = v;
    }
  const c = document.createElement("canvas");
  c.width = nx;
  c.height = ny;
  const cx = c.getContext("2d"),
    img = cx.createImageData(nx, ny);
  for (let q = 0; q < vals.length; q++) if (vals[q] > 0) img.data.set([...eclCouleur(vals[q] / max), 210], q * 4);
  cx.putImageData(img, 0, 0);
  eclCacheCarte = { cle, canvas: c, min, max, moy: somme / vals.length };
  return eclCacheCarte;
}
function eclLegende(ctx, carte) {
  const x = ECL.PLAN_W + 18,
    haut = 42,
    bas = 340,
    w = 18;
  const g = ctx.createLinearGradient(0, haut, 0, bas);
  ECL_ORANGE.forEach((c, i) => g.addColorStop(1 - i / (ECL_ORANGE.length - 1), `rgba(${c},0.82)`));
  ctx.fillStyle = "#000";
  ctx.font = "bold 11px Arial";
  ctx.fillText("Éclairement", x, 18);
  ctx.fillText("au sol (lux)", x, 31);
  ctx.fillStyle = g;
  ctx.fillRect(x, haut, w, bas - haut);
  ctx.strokeStyle = "#666";
  ctx.lineWidth = 1;
  ctx.strokeRect(x, haut, w, bas - haut);
  ctx.fillStyle = "#000";
  ctx.font = "11px Arial";
  for (let i = 0; i <= 4; i++) {
    const y = haut + ((bas - haut) * i) / 4;
    ctx.beginPath();
    ctx.moveTo(x + w, y);
    ctx.lineTo(x + w + 4, y);
    ctx.stroke();
    ctx.fillText(Math.round(carte.max * (1 - i / 4)) + " lux", x + w + 8, y + 4);
  }
}
function eclDessiner(cv, lay, survol, dpr = window.devicePixelRatio || 1, souris = null) {
  const { CW, CH, PLAN_W } = ECL;
  cv.width = CW * dpr;
  cv.height = CH * dpr;
  cv.style.width = CW + "px";
  cv.style.height = CH + "px";
  const ctx = cv.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.fillStyle = "#fafafa";
  ctx.fillRect(0, 0, CW, CH);
  const { W, L, pts, radius } = lay;
  const sc = Math.min(PLAN_W / W, CH / L),
    ox = (PLAN_W - W * sc) / 2,
    oy = (CH - L * sc) / 2;
  let carte = null;
  if (lay.heat) {
    carte = eclCarte(lay);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(carte.canvas, ox, oy, W * sc, L * sc);
  } else {
    ctx.globalCompositeOperation = "multiply";
    pts.forEach(s => {
      ctx.beginPath();
      ctx.fillStyle = "rgba(255,165,0,0.25)";
      ctx.arc(ox + s.x * sc, oy + s.y * sc, radius * sc, 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.globalCompositeOperation = "source-over";
  }
  if (survol) {
    ctx.beginPath();
    ctx.strokeStyle = carte ? "#111" : "orange";
    ctx.lineWidth = 1.5;
    if (carte) ctx.setLineDash([5, 3]);
    ctx.arc(ox + survol.x * sc, oy + survol.y * sc, radius * sc, 0, Math.PI * 2);
    ctx.stroke();
    ctx.setLineDash([]);
  }
  ctx.strokeStyle = "#000";
  ctx.lineWidth = 1;
  ctx.strokeRect(ox, oy, W * sc, L * sc);
  const m = v => v.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " m";
  eclCote(ctx, ox + 10, oy + L * sc - 18, ox + W * sc - 10, oy + L * sc - 18, "A = " + m(W), "#0044aa");
  eclCote(ctx, ox + W * sc - 18, oy + 10, ox + W * sc - 18, oy + L * sc - 10, "B = " + m(L), "#0044aa");
  pts.forEach(s => {
    ctx.beginPath();
    ctx.fillStyle = survol === s ? "red" : "black";
    ctx.arc(ox + s.x * sc, oy + s.y * sc, 5, 0, Math.PI * 2);
    ctx.fill();
  });
  // cotes des spots
  const p0 = pts[0];
  const hn = pts.find(q => Math.abs(q.y - p0.y) < 1e-6 && q.x > p0.x + 1e-6),
    vn = pts.find(q => q.y > p0.y + 1e-6);
  const ex = hn ? hn.x - p0.x : lay.spX,
    ey = vn ? vn.y - p0.y : lay.spY;
  const pareil = Math.abs(ex - ey) < 0.005,
    nX = pareil ? "E" : "Ex",
    nY = pareil ? "E" : "Ey";
  const lab = (v, e, n) => (Math.abs(v - e / 2) < 0.005 ? n + "/2 = " : Math.abs(v - e) < 0.005 ? n + " = " : "") + m(v);
  const x1 = ox + p0.x * sc,
    y1 = oy + p0.y * sc;
  eclCote(ctx, ox, y1, x1, y1, lab(p0.x, ex, nX));
  eclCote(ctx, x1, oy, x1, y1, lab(p0.y, ey, nY));
  if (hn) eclCote(ctx, x1, y1, ox + hn.x * sc, y1, `${nX} = ${m(ex)}`);
  if (vn) eclCote(ctx, x1, y1, x1, oy + vn.y * sc, `${nY} = ${m(ey)}`);
  // lignes décalées (nombre impair de spots : 2-3-2…) : leur distance au mur et leur entraxe
  const enX = lay.W >= lay.L,
    ligneDe = q => (enX ? q.y : q.x),
    long = q => (enX ? q.x : q.y);
  const groupes = {};
  pts.forEach(q => {
    const k = ligneDe(q).toFixed(4);
    (groupes[k] = groupes[k] || []).push(q);
  });
  const faits = [Math.min(...(groupes[ligneDe(p0).toFixed(4)] || [p0]).map(long))];
  Object.values(groupes).forEach(g => {
    g.sort((u, w) => long(u) - long(w));
    const a0 = long(g[0]);
    if (faits.some(f => Math.abs(f - a0) < 0.005)) return;
    faits.push(a0);
    const e = enX ? ex : ey,
      n = enX ? nX : nY,
      c = ligneDe(g[0]);
    if (enX) {
      const y = oy + c * sc,
        xa = ox + a0 * sc;
      eclCote(ctx, ox, y, xa, y, lab(a0, e, n));
      if (g[1]) eclCote(ctx, xa, y, ox + g[1].x * sc, y, `${n} = ${m(g[1].x - a0)}`);
    } else {
      const x = ox + c * sc,
        ya = oy + a0 * sc;
      eclCote(ctx, x, oy, x, ya, lab(a0, e, n));
      if (g[1]) eclCote(ctx, x, ya, x, oy + g[1].y * sc, `${n} = ${m(g[1].y - a0)}`);
    }
  });
  if (carte) eclLegende(ctx, carte);
  if (carte && souris && souris.x >= ox && souris.x <= ox + W * sc && souris.y >= oy && souris.y <= oy + L * sc) {
    const txt = eclLux(lay, (souris.x - ox) / sc, (souris.y - oy) / sc).toFixed(0) + " lux";
    ctx.font = "bold 13px Arial";
    const w = ctx.measureText(txt).width + 12;
    let tx = souris.x + 12,
      ty = souris.y - 28;
    if (tx + w > PLAN_W) tx = souris.x - w - 12;
    if (ty < 0) ty = souris.y + 14;
    ctx.beginPath();
    ctx.strokeStyle = "#000";
    ctx.lineWidth = 1.5;
    ctx.arc(souris.x, souris.y, 3, 0, Math.PI * 2);
    ctx.stroke();
    ctx.fillStyle = "rgba(255,255,255,0.95)";
    ctx.fillRect(tx, ty, w, 20);
    ctx.strokeStyle = "#333";
    ctx.strokeRect(tx, ty, w, 20);
    ctx.fillStyle = "#000";
    ctx.fillText(txt, tx + 6, ty + 14);
  }
  return { sc, ox, oy };
}
const eclLibMode = m => (m === "centered" ? "espacement identique" : "E/2 du mur");

// ---------- page ----------
/* Les études sont enregistrées dans la table des plans (genre « eclairage ») : comme un plan, elles se rattachent
   à un client, un devis et une adresse, et apparaissent dans la fiche client et dans « Affaires associées… » du devis. */
async function sectionEclairage(zone, arg) {
  if (arg && arg.id) return ouvrirEtudeEclairage(zone, arg.id, arg);
  let liste = await api("GET", "/api/plans?genre=eclairage");
  // (version 0.7.211 : l'étude en cours et son panier étaient gardés dans les paramètres : on en fait une étude)
  const ancien = (PARAMS.plans || {}).eclairage;
  if (ancien && (ancien.dernier || (ancien.panier || []).length)) {
    await api("POST", "/api/plans", {
      genre: "eclairage",
      nom: "Étude d'éclairement",
      donnees: { v: ancien.dernier || {}, panier: ancien.panier || [] },
    });
    majVersionParams(await api("PUT", "/api/parametres", { plans: { eclairage: null } }));
    delete PARAMS.plans.eclairage;
    liste = await api("GET", "/api/plans?genre=eclairage");
  }
  const fiche = h("div", { class: "fiche" });
  zone.append(fiche);
  fiche.append(
    entetePage(
      h("span", {}, "Études d'éclairement ", h("span", { class: "puce-beta" }, "BÊTA")),
      h("button", { class: "btn principal", onclick: () => nouvelleEtudeEclairage({}, true).catch(erreur) }, "+ Nouvelle étude"),
      h("span", { class: "espace" }),
      h("span", { class: "sous" }, liste.length + " étude(s)")
    ),
    liste.length
      ? h(
          "table",
          { class: "resultats" },
          h(
            "thead",
            {},
            h(
              "tr",
              {},
              ["Étude", "Client", "Devis", "Adresse", "Modifiée le"].map(t => h("th", {}, t))
            )
          ),
          h(
            "tbody",
            {},
            liste.map(p =>
              h(
                "tr",
                { class: "cliquable", onclick: () => aller("eclairage", { id: p.id }) },
                h("td", {}, h("b", {}, p.nom || "Étude")),
                h("td", {}, p.client_nom || ""),
                h("td", {}, p.document_numero ? p.document_numero + (p.document_objet ? " · " + p.document_objet : "") : ""),
                h("td", { class: "sous" }, (p.adresse || "").split("\n")[0]),
                h("td", { class: "sous" }, dateFr((p.modifie_le || "").slice(0, 10)))
              )
            )
          )
        )
      : h(
          "p",
          { class: "aide" },
          "Aucune étude. « + Nouvelle étude » pour placer les spots d'une pièce et voir l'éclairement. Elle se rattache ensuite à un client, un devis et une adresse."
        )
  );
}
async function nouvelleEtudeEclairage(vals, rattacher) {
  const p = await api(
    "POST",
    "/api/plans",
    Object.assign({ genre: "eclairage", nom: "Étude d'éclairement", donnees: { v: { ...ECL_DEFAUT }, panier: [] } }, vals)
  );
  await aller("eclairage", { id: p.id, rattacher });
}
async function ouvrirEtudeEclairage(zone, id, arg) {
  const p = await api("GET", "/api/plans/" + id);
  const D = p.donnees || {};
  const v = { ...ECL_DEFAUT, ...(D.v || {}) };
  if (v.rows === "auto") v.rows = "";
  let panier = (D.panier || []).slice();
  let lay = null,
    vue = null,
    survol = null;
  const statut = h("span", { class: "sous" });
  let minuterie = null,
    enCours = Promise.resolve();
  const enregistrer = () => {
    clearTimeout(minuterie);
    enCours = enCours.then(() =>
      api("PUT", "/api/plans/" + p.id, { donnees: { v, panier }, _modifie_le: p.modifie_le })
        .then(r => {
          p.modifie_le = r.modifie_le;
          statut.textContent = "Enregistré ✓";
        })
        .catch(e => {
          statut.textContent = "Non enregistré";
          erreur(e);
        })
    );
    return enCours;
  };
  const plusTard = () => {
    clearTimeout(minuterie);
    statut.textContent = "…";
    minuterie = setTimeout(enregistrer, 900);
  };
  avantDeQuitter = async () => {
    if (statut.textContent === "…") await enregistrer();
    return true;
  };

  const champ = (lib, cle, unite, attrs) => {
    const i = h(
      "input",
      Object.assign(
        {
          type: "text",
          inputmode: "decimal",
          class: "nombre",
          value: v[cle] === "" ? "" : versChamp(v[cle]),
          style: "width:6em;text-align:right",
        },
        attrs || {}
      )
    );
    i.addEventListener("input", () => {
      v[cle] = i.value.trim() === "" ? "" : nombre(i.value);
      calculer();
      plusTard();
    });
    entrees[cle] = i;
    return h("label", { class: "ecl-ligne" }, h("span", {}, lib), h("span", {}, i, " ", unite || ""));
  };
  const choix = (lib, cle, options) => {
    const s = h(
      "select",
      {},
      options.map(([k, l]) => h("option", { value: k, selected: String(v[cle]) === k }, l))
    );
    s.addEventListener("change", () => {
      v[cle] = s.value;
      calculer();
      plusTard();
    });
    entrees[cle] = s;
    return h("label", { class: "ecl-ligne" }, h("span", {}, lib), s);
  };
  const entrees = {};
  const carteCb = h("input", { type: "checkbox", checked: v.heat !== false });
  carteCb.addEventListener("change", () => {
    v.heat = carteCb.checked;
    calculer();
    plusTard();
  });
  const canvas = h("canvas", { class: "ecl-canvas" });
  const resultats = h("div", { class: "ecl-resultats" }),
    besoin = h("div", { class: "sous" }),
    listePanier = h("div", {});

  function calculer() {
    const r = eclVerifier(v);
    if (r.erreurs) {
      resultats.replaceChildren(...r.erreurs.map(e => h("p", { class: "ecl-err" }, e)));
      return null;
    }
    const p = r.p;
    lay = eclDisposition(p, eclLignesChoisies(p), p.mode);
    survol = null;
    vue = eclDessiner(canvas, lay, null);
    const { lignes, alertes } = eclInfos(p, lay);
    resultats.replaceChildren(
      ...lignes.map(([k, x]) => h("p", {}, h("b", {}, k + " : "), x)),
      ...alertes.map(a => h("p", { class: "ecl-alerte" }, "⚠ " + a))
    );
    // spots nécessaires pour les lux souhaités
    const lux = nombre(v.lux);
    besoin.textContent =
      lux > 0
        ? (() => {
            const n = Math.ceil((lux * p.W * p.L) / p.lm);
            return `${n} spot(s) de ${p.lm} lm pour ${lux} lux (${((n * p.lm) / (p.W * p.L)).toLocaleString("fr-FR", { maximumFractionDigits: 1 })} lux obtenus).`;
          })()
        : "";
    return p;
  }
  canvas.addEventListener("mousemove", e => {
    if (!lay) return;
    const r = canvas.getBoundingClientRect(),
      mx = e.clientX - r.left,
      my = e.clientY - r.top;
    survol = null;
    lay.pts.forEach(s => {
      if (Math.hypot(mx - (vue.ox + s.x * vue.sc), my - (vue.oy + s.y * vue.sc)) < lay.radius * vue.sc) survol = s;
    });
    eclDessiner(canvas, lay, survol, undefined, { x: mx, y: my });
  });
  canvas.addEventListener("mouseleave", () => {
    if (lay) eclDessiner(canvas, lay, null);
  });

  // panier du rapport
  const nomConfig = (p, lignes) => {
    const c = eclLignes(p.n, lignes);
    return `${p.n} spots, ${lignes} ligne${lignes > 1 ? "s" : ""}${c.some(x => x !== c[0]) ? " (" + c.join("-") + ")" : ""}, ${eclLibMode(p.mode)}`;
  };
  const ajouter = (vals, lignes) =>
    panier.push({ nom: `Config ${panier.length + 1} : ` + nomConfig(eclVerifier(vals).p, lignes), v: { ...vals }, lignes });
  function dessinerPanier() {
    listePanier.replaceChildren(
      ...(panier.length
        ? [
            ...panier.map((b, i) => {
              const nom = h("input", { type: "text", value: b.nom });
              nom.addEventListener("change", () => {
                b.nom = nom.value;
                plusTard();
              });
              return h(
                "div",
                { class: "ecl-panier-ligne" },
                nom,
                h(
                  "button",
                  {
                    class: "btn petit",
                    title: "Remettre cette configuration dans le formulaire",
                    onclick: () => {
                      Object.assign(v, b.v, { rows: b.lignes });
                      for (const [k, el] of Object.entries(entrees))
                        el.value = el.tagName === "SELECT" ? String(v[k]) : v[k] === "" ? "" : versChamp(v[k]);
                      carteCb.checked = v.heat !== false;
                      calculer();
                      plusTard();
                    },
                  },
                  "Charger"
                ),
                h(
                  "button",
                  {
                    class: "icone",
                    title: "Retirer",
                    onclick: () => {
                      panier.splice(i, 1);
                      dessinerPanier();
                      plusTard();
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
                onclick: async () => {
                  if (await demanderOui("Vider le panier ?")) {
                    panier = [];
                    dessinerPanier();
                    plusTard();
                  }
                },
              },
              "Vider le panier"
            ),
          ]
        : [h("p", { class: "sous" }, "Panier vide : le rapport portera sur la configuration affichée.")])
    );
  }
  function rapport() {
    let items = panier;
    if (!items.length) {
      const p = calculer();
      if (!p) return;
      items = [{ nom: "Configuration retenue", v: { ...v }, lignes: eclLignesChoisies(p) }];
    }
    const E2 = PARAMS.entreprise || {},
      p0 = p;
    const pages = items.map((it, i) => {
      const p = eclVerifier(it.v).p;
      if (!p) return "";
      const l = eclDisposition(p, it.lignes, p.mode);
      const c = document.createElement("canvas");
      eclDessiner(c, l, null, 3);
      const { lignes, alertes } = eclInfos(p, l);
      const m = x => x.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
      const infos = [
        ["Disposition", p.mode === "centered" ? "Espacement identique (centré)" : "Écartement E/2 du mur"],
        ["Pièce", `${m(p.W)} × ${m(p.L)} m, hauteur ${m(p.H)} m, plan de travail ${m(p.hp)} m`],
        ["Spots", `${p.n} spots, ${p.angle}° de diffusion, ${p.lm} lm par spot`],
        ...lignes,
      ];
      const qui = [p0.client_nom, p0.document_numero && "Devis " + p0.document_numero, (p0.adresse || "").replace(/\n/g, ", ")]
        .filter(Boolean)
        .join(" · ");
      return `<section class="page"><div class="tete"><b>${echapperHtml(E2.nom || "")}</b><span>${new Date().toLocaleDateString("fr-FR")}</span></div>
        <h1>Étude d'éclairement${p0.nom ? " — " + echapperHtml(p0.nom) : ""}</h1>${qui ? `<p class="qui">${echapperHtml(qui)}</p>` : ""}<h2>${echapperHtml(it.nom)}</h2><img src="${c.toDataURL("image/png")}">
        ${infos.map(([k, x]) => `<p><b>${echapperHtml(k)} :</b> ${echapperHtml(x)}</p>`).join("")}
        ${alertes.map(a => `<p class="alerte">Attention : ${echapperHtml(a)}</p>`).join("")}
        <p class="note">Étude indicative : éclairement direct seulement, sans les réflexions sur les murs, le plafond et le sol.</p>
        <div class="num">${i + 1} / ${items.length}</div></section>`;
    });
    const w = window.open("", "_blank");
    if (!w) {
      toast("Autorisez les fenêtres surgissantes pour imprimer.", true);
      return;
    }
    w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>Étude d'éclairement</title><style>
      body { font-family: Arial, sans-serif; margin: 0; } .page { padding: 12mm 15mm; page-break-after: always; position: relative; min-height: 260mm; box-sizing: border-box; }
      .page:last-child { page-break-after: auto; } .tete { display: flex; justify-content: space-between; font-size: 12px; color: #444; }
      h1 { font-size: 20px; margin: 10px 0 4px; } h2 { font-size: 14px; font-weight: normal; margin: 0 0 8px; }
      img { width: 100%; max-width: 180mm; border: 1px solid #aaa; } p { margin: 4px 0; font-size: 13px; }
      .alerte { color: #b45309; } .qui { color: #333; } .note { color: #666; font-size: 11px; margin-top: 10px; } .num { position: absolute; bottom: 8mm; right: 15mm; font-size: 10px; }
      @page { size: A4; margin: 0; }
    </style></head><body>${pages.join("")}<script>setTimeout(() => window.print(), 400);<\/script></body></html>`);
    w.document.close();
  }

  const nomE = h("input", { type: "text", value: p.nom || "", style: "font-weight:600;flex:0 1 320px;min-width:160px" });
  nomE.addEventListener("change", () =>
    api("PUT", "/api/plans/" + p.id, { nom: nomE.value })
      .then(r => {
        p.modifie_le = r.modifie_le;
        p.nom = nomE.value;
      })
      .catch(erreur)
  );
  const infos = h("span", { class: "sous" });
  const majInfos = () => {
    infos.textContent =
      [p.client_nom, p.document_numero && "devis " + p.document_numero, (p.adresse || "").split("\n")[0]].filter(Boolean).join(" · ") ||
      "rattachée à aucun client ni devis";
  };
  majInfos();
  const rattacher = () => rattacherPlan(p, "Rattacher l'étude d'éclairement", majInfos);
  zone.append(
    h(
      "div",
      { class: "fiche ecl-page" },
      h(
        "div",
        { class: "entete-fiche" },
        h("button", { class: "btn", onclick: () => aller("eclairage") }, "← Études"),
        nomE,
        h("span", { class: "puce-beta", title: "Module en rodage : vos remarques sont bienvenues" }, "BÊTA"),
        infos,
        h("button", { class: "btn petit", onclick: () => rattacher().catch(erreur) }, "Client, devis, adresse…"),
        h("span", { class: "espace" }),
        statut,
        h(
          "button",
          {
            class: "btn",
            onclick: async () => {
              try {
                await enregistrer();
                const n = await api("POST", `/api/plans/${p.id}/dupliquer`, {});
                aller("eclairage", { id: n.id });
              } catch (e) {
                erreur(e);
              }
            },
          },
          "Dupliquer"
        ),
        h(
          "button",
          {
            class: "btn danger",
            onclick: async () => {
              if (!(await demanderOui("Supprimer cette étude ?"))) return;
              clearTimeout(minuterie);
              avantDeQuitter = null;
              await api("DELETE", "/api/plans/" + p.id);
              aller("eclairage");
            },
          },
          "Supprimer"
        )
      ),
      h(
        "div",
        { class: "ecl-grille" },
        h(
          "div",
          { class: "ecl-param" },
          h("h3", {}, "Pièce"),
          champ("Mur A", "W", "m"),
          champ("Mur B", "L", "m"),
          champ("Hauteur sous plafond", "H", "m"),
          champ("Plan de travail", "hp", "m"),
          h("h3", {}, "Spots"),
          choix("Disposition", "mode", [
            ["centered", "Espacement identique (centré)"],
            ["edge", "Écartement E/2 du mur"],
          ]),
          champ("Nombre de spots", "n"),
          champ("Angle de diffusion", "angle", "°"),
          champ("Flux d'un spot", "lm", "lm"),
          champ("Nombre de lignes", "rows", "", {
            placeholder: "auto",
            title: "Lignes parallèles au mur le plus long. Vide : automatique",
          }),
          h("label", { class: "case" }, carteCb, "Carte des lux au sol"),
          h("h3", {}, "Éclairement souhaité"),
          champ("Lux souhaités", "lux", "lux", { placeholder: "ex. 200" }),
          besoin,
          h(
            "button",
            {
              class: "btn",
              onclick: () => {
                const p = eclVerifier(v).p,
                  lux = nombre(v.lux);
                if (!p || !(lux > 0)) {
                  toast("Indiquez les dimensions, le flux et les lux souhaités.", true);
                  return;
                }
                v.n = Math.ceil((lux * p.W * p.L) / p.lm);
                entrees.n.value = v.n;
                calculer();
                plusTard();
              },
            },
            "Prendre ce nombre de spots"
          ),
          h("h3", {}, "Rapport"),
          h(
            "div",
            { style: "display:flex;gap:6px;flex-wrap:wrap" },
            h(
              "button",
              {
                class: "btn",
                onclick: () => {
                  const p = calculer();
                  if (!p) return;
                  ajouter(v, eclLignesChoisies(p));
                  dessinerPanier();
                  plusTard();
                },
              },
              "Ajouter cette configuration"
            ),
            h(
              "button",
              {
                class: "btn",
                title: "Les 2 dispositions × 1, 2 et 3 lignes",
                onclick: () => {
                  const p = calculer();
                  if (!p) return;
                  ["centered", "edge"].forEach(mode =>
                    [1, 2, 3].forEach(l => {
                      if (l <= p.n) ajouter({ ...v, mode }, l);
                    })
                  );
                  dessinerPanier();
                  plusTard();
                },
              },
              "Ajouter toutes les variantes"
            )
          ),
          listePanier,
          h("button", { class: "btn principal", style: "margin-top:8px", onclick: rapport }, "Imprimer le rapport…")
        ),
        h(
          "div",
          { class: "ecl-vue" },
          canvas,
          resultats,
          h(
            "p",
            { class: "aide" },
            "Survolez le plan pour lire les lux au sol. Étude indicative : éclairement direct seulement, la couleur des murs et du sol n'est pas prise en compte."
          )
        )
      )
    )
  );
  dessinerPanier();
  calculer();
  if (arg && arg.rattacher) rattacher().catch(erreur);
}
