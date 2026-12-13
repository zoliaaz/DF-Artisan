// Remplit un élément à partir d'un texte HTML (sans innerHTML : demandé par la validation de Mozilla)
function setHTML(el, html) {
  const t = el.tagName; // le contenu d'une ligne ou d'un tableau doit être lu dans un tableau
  const avant = t === "TR" ? "<table><tbody><tr>" : t === "TBODY" || t === "THEAD" || t === "TABLE" ? "<table><tbody>" : "";
  const doc = new DOMParser().parseFromString("<body>" + avant + (html || "") + "</body>", "text/html");
  const src = t === "TR" ? doc.querySelector("tr") : avant ? doc.querySelector("tbody") : doc.body;
  el.replaceChildren(...Array.from(src.childNodes));
}
let currentProducts = []; // dernier lot chargé depuis DF artisan
const foundPrices = {}; // CodeProduit -> { rexel: prix|null, materielelectrique: prix|null, ambiguous: {...} }

/* ---------------------------------------------------------
   TRI PAR COLONNE (clic sur l'en-tête)
   Pour les 3 fournisseurs : les lignes où CE fournisseur est coché remontent TOUJOURS en
   premier (même avant toute recherche de prix), triées entre elles par prix trouvé quand il y
   en a un (sinon elles restent groupées, sans prix, juste après celles qui en ont un) ; les
   lignes réglées sur "Aucun" ou sur un autre fournisseur restent groupées en dernier.
--------------------------------------------------------- */
let currentSort = { key: null, dir: 1 };

function checkedSourceOf(tr) {
  const checked = tr.querySelector("input[type=radio]:checked");
  return checked ? checked.value : null;
}

function priceFor(tr, src) {
  const v = foundPrices[tr.dataset.ref] && foundPrices[tr.dataset.ref][src];
  return typeof v === "number" ? v : null;
}

// Comparateur dédié pour une colonne fournisseur : coché d'abord (peu importe le sens du tri),
// puis par prix (ordre du tri) parmi les lignes cochées, prix manquant toujours après.
function supplierComparator(src) {
  return (a, b, dir) => {
    const aChecked = checkedSourceOf(a) === src;
    const bChecked = checkedSourceOf(b) === src;
    if (aChecked !== bChecked) return aChecked ? -1 : 1;
    if (!aChecked) return 0; // ni l'un ni l'autre : on ne touche pas à leur ordre relatif
    const pa = priceFor(a, src),
      pb = priceFor(b, src);
    const aMissing = pa === null,
      bMissing = pb === null;
    if (aMissing && bMissing) return 0;
    if (aMissing) return 1;
    if (bMissing) return -1;
    return (pa - pb) * dir;
  };
}

// Regroupe simplement les lignes "Aucun" (ou sans choix) à part des autres — 1er clic : en bas,
// 2e clic : en haut. Ne regarde que le choix de fournisseur, pas les prix.
function noneComparator(a, b, dir) {
  const aNone = checkedSourceOf(a) === "none" || !checkedSourceOf(a);
  const bNone = checkedSourceOf(b) === "none" || !checkedSourceOf(b);
  if (aNone === bNone) return 0;
  return (aNone ? 1 : -1) * dir;
}

const SORT_COMPARATORS = {
  sonepar: supplierComparator("sonepar"),
  rexel: supplierComparator("rexel"),
  materielelectrique: supplierComparator("materielelectrique"),
  bricomarche: supplierComparator("bricomarche"),
  none: noneComparator,
};

const SORT_EXTRACT = {
  ref: tr => tr.dataset.ref || "",
  designation: tr => (tr.dataset.designation || "").toLocaleLowerCase("fr"),
  catalogPrice: tr => {
    const n = parseFloat(tr.dataset.catalogPrice);
    return isNaN(n) ? null : n;
  },
  statut: tr => ((tr.querySelector(".statutText") || {}).textContent || "").trim(),
};

function applyCurrentSort() {
  const key = currentSort.key;
  const tbody = document.getElementById("rows");
  const rows = [...tbody.querySelectorAll("tr")];

  if (SORT_COMPARATORS[key]) {
    const cmp = SORT_COMPARATORS[key];
    rows.sort((a, b) => cmp(a, b, currentSort.dir));
  } else if (SORT_EXTRACT[key]) {
    const extract = SORT_EXTRACT[key];
    rows.sort((a, b) => {
      const va = extract(a),
        vb = extract(b);
      const aMissing = va === null || va === "";
      const bMissing = vb === null || vb === "";
      if (aMissing && bMissing) return 0;
      if (aMissing) return 1; // valeur manquante toujours en dernier
      if (bMissing) return -1;
      if (typeof va === "number" && typeof vb === "number") return (va - vb) * currentSort.dir;
      return String(va).localeCompare(String(vb), "fr") * currentSort.dir;
    });
  } else {
    return;
  }
  rows.forEach(tr => tbody.appendChild(tr));
  updateSortIndicators();
}

function sortRows(key) {
  if (!SORT_COMPARATORS[key] && !SORT_EXTRACT[key]) return;
  if (currentSort.key === key) currentSort.dir *= -1;
  else {
    currentSort.key = key;
    currentSort.dir = 1;
  }
  applyCurrentSort();
}

function updateSortIndicators() {
  document.querySelectorAll("th[data-sort-key]").forEach(th => {
    if (!th.dataset.label) th.dataset.label = th.textContent.trim();
    th.textContent = th.dataset.label + (th.dataset.sortKey === currentSort.key ? (currentSort.dir === 1 ? " ▲" : " ▼") : "");
  });
}

function wireSortableHeaders() {
  document.querySelectorAll("th[data-sort-key]").forEach(th => {
    th.dataset.label = th.textContent.trim();
    th.onclick = () => sortRows(th.dataset.sortKey);
  });
}

/* ---------------------------------------------------------
   SÉLECTION MULTI-LIGNES (à la souris)
   Glisser sur plusieurs lignes (en dehors des cases/boutons) les sélectionne toutes ; Ctrl+clic
   ajoute/enlève une ligne ; Maj+clic sélectionne une plage depuis la dernière ligne cliquée.
   Les boutons "Appliquer à la sélection" cochent alors la même source pour toutes d'un coup.
--------------------------------------------------------- */
const selectedRows = new Set();
let dragAnchor = null;
let isDragging = false;

function isInteractive(el) {
  return !!(el && el.closest && el.closest("input, button, a, label, textarea, select"));
}

function updateBulkBar() {
  const el = document.getElementById("bulkCount");
  if (el) el.textContent = `${selectedRows.size} ligne(s) sélectionnée(s)`;
}

function clearSelection() {
  selectedRows.forEach(tr => tr.classList.remove("rowSelected"));
  selectedRows.clear();
  updateBulkBar();
}

function setSelection(trs) {
  clearSelection();
  trs.forEach(tr => {
    tr.classList.add("rowSelected");
    selectedRows.add(tr);
  });
  updateBulkBar();
}

function toggleRowSelection(tr) {
  if (selectedRows.has(tr)) {
    tr.classList.remove("rowSelected");
    selectedRows.delete(tr);
  } else {
    tr.classList.add("rowSelected");
    selectedRows.add(tr);
  }
  updateBulkBar();
}

function rowsBetween(a, b) {
  // Seulement les lignes VISIBLES (pas celles masquées par le filtre en direct) : sinon un
  // glisser entre 2 lignes proches à l'écran sélectionne aussi toutes les lignes filtrées
  // entre les deux dans le tableau complet.
  const all = [...document.querySelectorAll("#rows tr")].filter(tr => tr.style.display !== "none");
  const ia = all.indexOf(a),
    ib = all.indexOf(b);
  if (ia === -1 || ib === -1) return [b];
  const [lo, hi] = ia < ib ? [ia, ib] : [ib, ia];
  return all.slice(lo, hi + 1);
}

// Un simple clic (sans glisser) doit pouvoir sélectionner du texte normalement (ex. copier
// une référence). On ne déclenche la sélection de lignes que si Ctrl/Maj est utilisé, ou si la
// souris bouge réellement (glisser) au-delà d'un petit seuil — dans ce cas seulement on coupe
// la sélection de texte native.
let pendingAnchor = null;
let pendingStartX = 0;
let pendingStartY = 0;
const DRAG_THRESHOLD = 4;

function beginDrag(tr) {
  isDragging = true;
  dragAnchor = tr;
  setSelection([tr]);
  document.body.style.userSelect = "none";
  const sel = window.getSelection && window.getSelection();
  if (sel && sel.removeAllRanges) sel.removeAllRanges();
}

function wireRowSelection(tr) {
  tr.addEventListener("mousedown", e => {
    if (isInteractive(e.target)) return; // laisse les cases/boutons/champs fonctionner normalement
    if (e.shiftKey && dragAnchor) {
      e.preventDefault();
      setSelection(rowsBetween(dragAnchor, tr));
      return;
    }
    if (e.ctrlKey || e.metaKey) {
      e.preventDefault();
      toggleRowSelection(tr);
      dragAnchor = tr;
      return;
    }
    // Clic simple : on ne sait pas encore si c'est un clic (→ sélection de texte) ou le
    // début d'un glisser (→ sélection de lignes). On attend un vrai mouvement de souris.
    pendingAnchor = tr;
    pendingStartX = e.clientX;
    pendingStartY = e.clientY;
  });
  tr.addEventListener("mouseenter", () => {
    if (!isDragging || !dragAnchor) return;
    setSelection(rowsBetween(dragAnchor, tr));
  });
}
document.addEventListener("mousemove", e => {
  if (isDragging || !pendingAnchor) return;
  if (Math.abs(e.clientX - pendingStartX) < DRAG_THRESHOLD && Math.abs(e.clientY - pendingStartY) < DRAG_THRESHOLD) return;
  beginDrag(pendingAnchor);
});
document.addEventListener("mouseup", () => {
  isDragging = false;
  pendingAnchor = null;
  document.body.style.userSelect = "";
});

function applyBulkSource(src) {
  if (!selectedRows.size) {
    setStatus("Aucune ligne sélectionnée (clique-glisse sur des lignes d'abord).");
    return;
  }
  selectedRows.forEach(tr => {
    const radio = tr.querySelector(`input[value="${src}"]`);
    if (!radio) return;
    radio.checked = true;
    updatePrefix(tr);
    saveChoice(tr.dataset.ref, currentChoice(tr));
  });
  setStatus(`Source "${src}" appliquée à ${selectedRows.size} ligne(s).`);
}

// Choix (source choisie / EAN / case "prix à l'unité") par référence, gardés dans un fichier
// par le pont natif (voir native_host.py : get_choices / save_choice) au lieu du stockage
// interne de l'extension — qui était perdu à chaque redémarrage de Firefox tant qu'elle est
// chargée en module temporaire. Chargé une fois en mémoire au démarrage de la page.
let allChoices = {};

function setStatus(msg) {
  document.getElementById("status").textContent = msg;
}

// Appel direct du pont natif depuis cette page (sans passer par le script d'arrière-plan)
function nativeCall(msg) {
  return appelDF(msg);
} // (DF artisan : voir df.js)

// Charge tous les choix depuis le fichier géré par le pont natif (un seul appel, au démarrage).
function loadAllChoices() {
  return new Promise(resolve => {
    chrome.runtime.sendMessage({ type: "nativeGetChoices" }, res => {
      if (res && res.error) setStatus("Erreur lecture des choix : " + res.error);
      allChoices = (res && res.choices) || {};
      resolve();
    });
  });
}
function loadChoice(ref) {
  return allChoices[ref] || { source: "none", note: "", ean: "", diviseur: "", urls: {} };
}
function saveChoice(ref, data) {
  allChoices[ref] = data;
  chrome.runtime.sendMessage({ type: "nativeSaveChoice", ref, data }, res => {
    if (res && res.error) setStatus("Erreur sauvegarde des choix : " + res.error);
  });
}
function currentChoice(tr) {
  const checked = tr.querySelector("input[type=radio]:checked");
  return {
    source: checked ? checked.value : "none",
    note: tr.querySelector(".note").value,
    ean: tr.querySelector(".ean").value.trim(),
    diviseur: tr.querySelector(".diviseur").value.trim(),
    supprimer: isDel(tr),
    urls: urlsOf(tr),
    coefBrico: tr.querySelector(".coefBrico").value.trim(),
  };
}

// Nombre par lequel diviser le prix trouvé (Sonepar ET Rexel), pour un produit vendu par lot
// de N (ex. 2 ou 5 m) : plus simple et plus fiable que d'aller chercher un prix "à l'unité"
// différent sur chaque site. Vide, 0 ou invalide = pas de division.
// Coefficient propre à Bricomarché (multiplie le prix lu) : même article vendu en 50 m là où les
// autres fournisseurs le vendent en 100 m, par exemple. Vide, 0 ou invalide = pas de coefficient.
function coefBricoFor(tr) {
  const n = parseFloat((tr.querySelector(".coefBrico").value || "").replace(",", "."));
  return !isNaN(n) && n > 0 ? n : 1;
}

function diviseurFor(tr) {
  const n = parseFloat((tr.querySelector(".diviseur").value || "").replace(",", "."));
  return !isNaN(n) && n > 0 ? n : 1;
}

// Préfixe affiché devant la désignation pour voir d'un coup d'œil quelle source est cochée.
const SOURCES = ["sonepar", "rexel", "materielelectrique", "bricomarche"];
const SOURCE_PREFIX = { sonepar: "(S)", rexel: "(R)", materielelectrique: "(M)", bricomarche: "(Bricomarché)" };
const HISTORY_COLORS = { sonepar: "#1976d2", rexel: "#d97706", materielelectrique: "#7c3aed", bricomarche: "#15803d" };
const HISTORY_LABELS = { sonepar: "Sonepar", rexel: "Rexel", materielelectrique: "Matériel-Elec.", bricomarche: "Bricomarché" };
// Bricomarché affiche des prix grand public TTC : on les ramène en HT (TVA 20 %) avant tout le reste.
const BRICO_TVA = 1.2;
// Fournisseurs dont le prix affiché est celui du lot complet (ex. 100 m) : le « ÷ » de la ligne s'y applique.
const DIVISABLE = ["sonepar", "bricomarche"];

// Un lien par fournisseur (certains articles, surtout fils et câbles, n'ont pas la même référence
// partout). Le champ est replié derrière le bouton 🔗 pour ne pas élargir le tableau.
function urlOf(tr, src) {
  const i = tr.querySelector(`.urlInp[data-src="${src}"]`);
  return i ? i.value.trim() : "";
}
function urlsOf(tr) {
  const o = {};
  for (const s of SOURCES) {
    const v = urlOf(tr, s);
    if (v) o[s] = v;
  }
  return o;
}
function refreshUrlBtn(tr, src) {
  const v = urlOf(tr, src);
  const b = tr.querySelector(`.btnUrl[data-src="${src}"]`);
  if (!b) return;
  b.style.background = v ? "#dbeafe" : "";
  b.title = v ? "Lien enregistré : " + v + " (clic pour modifier)" : "Ajouter le lien de la fiche chez ce fournisseur";
}
// Marqueur "à supprimer" : écrit en tête de la désignation dans Batifree, pour repérer dans le
// logiciel de devis les articles à supprimer sans les supprimer (ils peuvent servir ailleurs).
const DELETE_MARK = "(ARTICLE A SUPPRIMER)";
const DELETE_MARK_RE = /^\s*\(\s*ARTICLE A SUPPRIMER\s*\)\s*/i;
function isMarkedDelete(desc) {
  return DELETE_MARK_RE.test(desc || "");
}
function stripDeleteMark(desc) {
  return (desc || "").replace(DELETE_MARK_RE, "");
}
function isDel(tr) {
  return tr.dataset.del === "1";
}
function refreshDeleteMark(tr) {
  const del = isDel(tr);
  tr.classList.toggle("rowDel", del);
  tr.querySelector(".delMark").textContent = del ? DELETE_MARK + " " : "";
  const b = tr.querySelector(".btnDelete");
  b.title = del
    ? "Annuler : ne plus marquer cet article « à supprimer » (appliqué dans DF artisan avec « Appliquer »)"
    : "Marquer « (ARTICLE A SUPPRIMER) » devant la désignation (appliqué dans DF artisan avec « Appliquer »)";
  b.style.background = del ? "#fecaca" : "";
}
function setDelete(tr, del) {
  tr.dataset.del = del ? "1" : "";
  refreshDeleteMark(tr);
}

function updatePrefix(tr) {
  const checked = tr.querySelector("input[type=radio]:checked");
  const span = tr.querySelector(".prefix");
  if (!span) return;
  const label = checked && SOURCE_PREFIX[checked.value];
  span.textContent = label ? label + " " : "";
}

function catalogPriceValue(p) {
  const n = typeof p.PrixTarif === "number" ? p.PrixTarif : parseFloat(p.PrixTarif);
  return isNaN(n) ? null : n;
}
function formatCatalogPrice(p) {
  const n = catalogPriceValue(p);
  return n == null ? "—" : n.toFixed(2).replace(".", ",") + " €";
}

function renderRow(p) {
  const tr = document.createElement("tr");
  tr.dataset.ref = p.CodeProduit;
  const shownDesc = stripSourcePrefix(stripDeleteMark(p.DescriptionProduit));
  tr.dataset.designation = shownDesc; // pour trier, indépendant des préfixes (S)/(R)/(M) et « à supprimer »
  const catalogPrice = catalogPriceValue(p);
  if (catalogPrice != null) tr.dataset.catalogPrice = catalogPrice;
  setHTML(
    tr,
    `
      <td>${p.CodeProduit}</td>
      <td style="display:flex;justify-content:space-between;align-items:center;gap:6px">
        <span><span class="delMark"></span><span class="prefix"></span><span class="descText"></span><span class="fluctAlert" title=""></span></span>
        <span style="display:flex;gap:2px">
          <button class="btnDelete" type="button" aria-label="À supprimer"><svg viewBox="0 0 16 16" width="13" height="13" aria-hidden="true" style="vertical-align:-2px"><path d="M2.5 4h11M6 4V2.6h4V4M4 4l.7 9.4h6.6L12 4M6.6 6.5v4.5M9.4 6.5v4.5" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg></button>
          <button class="btnHistory" type="button" title="Voir l'historique des prix">📈</button>
          <button class="btnRowFetch" type="button" title="Chercher le prix (source cochée) pour cette ligne seule">🔍</button>
          <button class="btnRowFetch3" type="button" title="Chercher tous les prix (Sonepar + Rexel + Matériel-Elec., + Bricomarché si un lien est renseigné) pour cette ligne seule">🔍³</button>
        </span>
      </td>
      <td class="catalogPrice">${formatCatalogPrice(p)}</td>
      <td><input type="text" class="diviseur" placeholder="÷" style="width:36px;text-align:center"
          title="Diviser le prix trouvé par ce nombre (Sonepar et Bricomarché uniquement — Rexel et Matériel-Elec. affichent déjà un prix au mètre/à l'unité), pour un produit vendu par lot de N (ex. 2, 5 ou 100 m). Vide = pas de division."></td>
      <td><label><input type="radio" name="src_${p.CodeProduit}" value="sonepar"> <span class="px" data-src="sonepar">...</span></label> <button class="btnUrl" data-src="sonepar" type="button">🔗</button><div class="urlWrap" style="display:none"><input type="text" class="urlInp" data-src="sonepar" placeholder="lien de la fiche" style="width:120px"></div></td>
      <td><label><input type="radio" name="src_${p.CodeProduit}" value="rexel"> <span class="px" data-src="rexel">...</span></label> <button class="btnUrl" data-src="rexel" type="button">🔗</button><div class="urlWrap" style="display:none"><input type="text" class="urlInp" data-src="rexel" placeholder="lien de la fiche" style="width:120px"></div></td>
      <td><label><input type="radio" name="src_${p.CodeProduit}" value="materielelectrique"> <span class="px" data-src="materielelectrique">...</span></label> <button class="btnUrl" data-src="materielelectrique" type="button">🔗</button><div class="urlWrap" style="display:none"><input type="text" class="urlInp" data-src="materielelectrique" placeholder="lien de la fiche" style="width:120px"></div></td>
      <td><label><input type="radio" name="src_${p.CodeProduit}" value="bricomarche"> <span class="px" data-src="bricomarche">...</span></label> <button class="btnUrl" data-src="bricomarche" type="button">🔗</button><input type="text" class="coefBrico" placeholder="×" style="width:30px;text-align:center" title="Coefficient propre à Bricomarché : le prix lu est multiplié par ce nombre (ex. 2 si Bricomarché vend 50 m là où les autres vendent 100 m). Vide = pas de coefficient. S'ajoute au « ÷ » de la ligne, sans le remplacer."><div class="urlWrap" style="display:none"><input type="text" class="urlInp" data-src="bricomarche" placeholder="lien de la fiche" style="width:120px"></div></td>
      <td><input type="radio" name="src_${p.CodeProduit}" value="none"></td>
      <td><input type="text" class="ean" placeholder="EAN si ambigu"></td>
      <td><input type="text" class="note" placeholder="réf. ou URL"></td>
      <td class="statut"><span class="statutText"></span></td>
    `
  );
  tr.querySelector(".descText").textContent = shownDesc;
  setDelete(tr, isMarkedDelete(p.DescriptionProduit)); // état de départ = ce qui est déjà dans DF artisan
  wireRowSelection(tr);
  return tr;
}

async function loadProducts() {
  setStatus("Chargement...");
  clearSelection(); // les lignes vont être détruites et recréées
  dragAnchor = null;
  const filter = document.getElementById("search").value.trim();
  const limit = parseInt(document.getElementById("limit").value, 10) || 15;
  const res = await nativeCall({ cmd: "list", filter, limit });
  if (res.error) {
    setStatus("Erreur : " + res.error);
    return;
  }
  currentProducts = res.products || [];
  const tbody = document.getElementById("rows");
  tbody.replaceChildren();
  for (const p of currentProducts) {
    const tr = renderRow(p);
    tbody.appendChild(tr);
    const saved = loadChoice(p.CodeProduit);
    const radio = tr.querySelector(`input[value="${saved.source}"]`);
    if (radio) radio.checked = true;
    tr.querySelector(".note").value = saved.note || "";
    tr.querySelector(".ean").value = saved.ean || p.BarCode || ""; // (sinon l'EAN de la fiche de l'article dans DF artisan)
    tr.querySelector(".diviseur").value = saved.diviseur || "";
    if (typeof saved.supprimer === "boolean") setDelete(tr, saved.supprimer);
    tr.querySelector(".coefBrico").value = saved.coefBrico || "";
    for (const src of SOURCES) {
      const inp = tr.querySelector(`.urlInp[data-src="${src}"]`);
      inp.value = (saved.urls && saved.urls[src]) || "";
      refreshUrlBtn(tr, src);
    }
    updatePrefix(tr);
    // Crée l'entrée pour CETTE référence même si l'utilisateur ne coche rien, pour que la
    // synchro EAN automatique (content.js sur Sonepar) puisse la reconnaître dès qu'elle est
    // passée une fois par le tableau de revue — pas seulement les lignes dont une source a
    // été cochée. On ne réécrit pas les références déjà connues : rien à faire pour elles,
    // ça évite des écritures inutiles dans le fichier à chaque recherche.
    if (!allChoices[p.CodeProduit]) saveChoice(p.CodeProduit, saved);
    const persist = () => {
      updatePrefix(tr);
      saveChoice(p.CodeProduit, currentChoice(tr));
    };
    tr.querySelectorAll("input[type=radio]").forEach(r => (r.onchange = persist));
    tr.querySelector(".note").onchange = persist;
    tr.querySelector(".ean").onchange = persist;
    tr.querySelector(".diviseur").onchange = persist;
    tr.querySelector(".coefBrico").onchange = persist;
    for (const src of SOURCES) {
      const inp = tr.querySelector(`.urlInp[data-src="${src}"]`);
      const wrap = inp.parentElement;
      tr.querySelector(`.btnUrl[data-src="${src}"]`).onclick = () => {
        wrap.style.display = wrap.style.display === "none" ? "" : "none";
        if (wrap.style.display === "") inp.focus();
      };
      inp.onchange = () => {
        refreshUrlBtn(tr, src);
        persist();
      };
      inp.onkeydown = e => {
        if (e.key === "Enter") {
          inp.blur();
          wrap.style.display = "none";
        }
      };
    }
    tr.querySelector(".btnDelete").onclick = () => {
      setDelete(tr, !isDel(tr));
      persist();
    };
    tr.querySelector(".btnRowFetch").onclick = () => fetchPriceForRow(tr);
    tr.querySelector(".btnRowFetch3").onclick = () => fetchPriceForRow(tr, true);
    tr.querySelector(".btnHistory").onclick = () => showPriceHistory(p.CodeProduit, p.DescriptionProduit || "");
  }
  setStatus(`${currentProducts.length} produit(s) affiché(s).`);
  if (currentSort.key) applyCurrentSort(); // garde le tri choisi d'une recherche à l'autre
  applyLiveFilter();
}

const BRICO_URL_RE = /^https?:\/\/([a-z0-9-]+\.)*bricomarche\.com\//i;
function searchTermFor(tr, ref, src) {
  // 1) le lien propre à ce fournisseur (bouton 🔗), s'il y en a un
  const own = urlOf(tr, src);
  if (own) return own;
  const note = tr.querySelector(".note").value.trim();
  // Bricomarché ne fonctionne qu'avec un lien : le sien, ou un lien Bricomarché collé dans « Réf./lien manuel »
  if (src === "bricomarche") return BRICO_URL_RE.test(note) ? note : "";
  // 2) l'EAN prime sur le lien générique de « Réf./lien manuel »
  const ean = tr.querySelector(".ean").value.trim();
  if (ean) return ean;
  // 3) faute d'EAN : le lien générique (sauf s'il pointe vers Bricomarché), sinon la référence
  if (/^https?:\/\//i.test(note) && !BRICO_URL_RE.test(note)) return note;
  return ref;
}

// Les 3 sources suivent exactement le même parcours : message -> résultat normalisé -> affichage -> statut
const MESSAGE_TYPE = { rexel: "fetchRexel", materielelectrique: "fetchME", sonepar: "fetchSonepar", bricomarche: "fetchBrico" };

// Ramène la réponse de n'importe quelle source à { price, ambiguous, count, disconnected }
function normalizePriceResult(data) {
  if (!data) return { price: null };
  if (data.disconnected) return { price: null, disconnected: true };
  if (data.ambiguous || data.price === "Plusieurs résultats") return { price: null, ambiguous: true, count: data.count };
  const n = typeof data.price === "number" ? data.price : parseFloat(String(data.price == null ? "" : data.price).replace(",", "."));
  return { price: isNaN(n) ? null : n };
}

// Cherche le prix chez UNE source donnée pour une ligne. Le prix brut renvoyé par le
// fournisseur est divisé par le "÷" de la ligne (produit vendu par lot de N, ex. 2 ou 5 m) —
// commun à Sonepar et Rexel, plus simple et plus fiable qu'aller chercher un prix "à l'unité"
// différent sur chaque site.
function fetchOneSource(tr, ref, src) {
  const term = searchTermFor(tr, ref, src);
  foundPrices[ref] = foundPrices[ref] || {};
  // Rexel et Matériel-Elec. affichent déjà un prix net par unité de vente (au mètre) : le
  // diviseur ne s'applique qu'à Sonepar, qui affiche le prix du lot complet.
  const diviseur = DIVISABLE.includes(src) ? diviseurFor(tr) : 1;

  const msg = { type: MESSAGE_TYPE[src], ean: term };

  const span = tr.querySelector(`.px[data-src="${src}"]`);
  span.textContent = "...";
  if (!term) {
    // Bricomarché sans lien : rien à chercher
    foundPrices[ref][src] = null;
    span.textContent = "lien requis";
    span.title = "Ajoute le lien de la fiche Bricomarché avec le bouton 🔗";
    return Promise.resolve(null);
  }

  return new Promise(resolve => {
    chrome.runtime.sendMessage(msg, data => {
      if (data && data.wrongStore) {
        // Bricomarché : prix lu pour un autre magasin que celui attendu
        foundPrices[ref][src] = null;
        foundPrices[ref].state = "wrongstore";
        span.textContent = "";
        const w = document.createElement("span");
        w.className = "warn";
        w.textContent = "mauvais magasin";
        w.title =
          "Magasin lu sur la page : " +
          (data.store || "introuvable") +
          " — attendu : " +
          (data.expected || "?") +
          ". Choisis le bon magasin sur bricomarche.com (ou change le réglage dans ⚙️ Réglages).";
        span.appendChild(w);
        return resolve(null);
      }
      const r = normalizePriceResult(data);
      if (r.price != null && src === "bricomarche") r.price = (r.price / BRICO_TVA) * coefBricoFor(tr); // TTC -> HT, puis coefficient Bricomarché
      if (r.price != null && diviseur > 1) r.price = r.price / diviseur;
      foundPrices[ref][src] = r.price;
      foundPrices[ref].state = r.disconnected ? "disconnected" : r.ambiguous ? "ambiguous" : "";

      const label = r.count ? r.count + " résultats" : "plusieurs résultats";
      const url = data && data.url;

      if (r.disconnected) {
        setHTML(
          span,
          url ? `<a class="warn" href="${url}" target="_blank" rel="noopener">déconnecté</a>` : `<span class="warn">déconnecté</span>`
        );
        return resolve(null);
      } else if (r.ambiguous) {
        setHTML(
          span,
          url
            ? `<a class="warn" href="${url}" target="_blank" rel="noopener" title="Voir les résultats">${label}</a>`
            : `<span class="warn">${label}</span>`
        );
        return resolve(null);
      } else if (r.price != null) {
        const priceText = r.price.toFixed(2).replace(".", ",") + " €";
        setHTML(
          span,
          url ? `<a href="${url}" target="_blank" rel="noopener" title="Voir la fiche chez le fournisseur">${priceText}</a>` : priceText
        );
        span.title = url ? "" : (data && data.apiReason) || "";
        span.classList.remove("priceUp", "priceDown", "priceSame");
        span.classList.add("priceFound");
        const catalogPrice = parseFloat(tr.dataset.catalogPrice);
        if (!isNaN(catalogPrice)) {
          const diff = r.price - catalogPrice;
          if (Math.abs(diff) < 0.005) span.classList.add("priceSame");
          else if (diff < 0) span.classList.add("priceDown");
          else span.classList.add("priceUp");
        }
        return resolve({ src, price: r.price });
      } else {
        span.textContent = "non trouvé";
        span.title = (data && data.debug) || (data && data.apiReason) || "";
        return resolve(null);
      }
    });
  });
}

// Cherche le(s) prix pour une ligne : seulement la source cochée (utilisé par "Chercher les
// prix" en boucle sur toutes les lignes affichées, et par le bouton 🔍 d'une seule ligne), ou
// les 3 fournisseurs à la fois si forceAll est vrai (bouton 🔍³, ligne par ligne seulement —
// pour ne pas tripler le temps d'une recherche groupée sur beaucoup de lignes). Le choix du
// fournisseur pour la mise à jour du catalogue reste celui coché sur la ligne, inchangé.
async function fetchPriceForRow(tr, forceAll) {
  const checkedSrc = (tr.querySelector("input[type=radio]:checked") || {}).value;
  if (!SOURCES.includes(checkedSrc)) return;

  // 🔍³ : les 3 fournisseurs "classiques", plus Bricomarché seulement si un lien est renseigné
  const sources = forceAll
    ? ["sonepar", "rexel", "materielelectrique"].concat(urlOf(tr, "bricomarche") ? ["bricomarche"] : [])
    : [checkedSrc];

  const ref = tr.dataset.ref;
  const results = await Promise.all(sources.map(src => fetchOneSource(tr, ref, src)));

  // Historique + alerte de variation : une fois par source ayant renvoyé un prix.
  const alerts = [];
  for (const res of results) {
    if (!res) continue;
    const info = await recordPriceHistory(tr, ref, res.src, res.price);
    if (info && info.significant) alerts.push(info);
  }
  const alertSpan = tr.querySelector(".fluctAlert");
  if (alertSpan) {
    if (alerts.length) {
      alertSpan.textContent = " ⚡";
      alertSpan.title = alerts
        .map(a => {
          const pct = Math.round(((a.price - a.prev_price) / a.prev_price) * 100);
          const sign = pct > 0 ? "+" : "";
          return (
            `${HISTORY_LABELS[a.src] || a.src} : ${sign}${pct}% depuis le dernier prix connu ` +
            `(${a.prev_price.toFixed(2).replace(".", ",")} €)`
          );
        })
        .join(" — ");
    } else {
      alertSpan.textContent = "";
      alertSpan.title = "";
    }
  }

  checkStatus(tr, ref);
}

/* ---------------------------------------------------------
   HISTORIQUE DES PRIX
   Chaque prix trouvé est envoyé au pont, qui le compacte (min/max de tous les temps,
   2 points par année passée, 1 point par mois pour l'année en cours). Si le nouveau prix
   s'écarte d'au moins 10% du dernier prix connu, une icône d'alerte apparaît à côté de la
   désignation. Le bouton 📈 ouvre une fenêtre flottante avec la courbe complète.
--------------------------------------------------------- */
// Envoie le prix (déjà divisé si besoin) au pont pour qu'il soit ajouté à l'historique de ce
// (référence, fournisseur). Renvoie { significant, prev_price, src, price } si la variation
// dépasse 10% par rapport au dernier prix connu CHEZ CE FOURNISSEUR, sinon null — l'appelant
// décide comment l'afficher (plusieurs fournisseurs peuvent être en cause à la fois).
function recordPriceHistory(tr, ref, source, price) {
  return new Promise(resolve => {
    chrome.runtime.sendMessage({ type: "nativeRecordPrice", ref, source, price }, res => {
      if (res && res.significant && res.prev_price != null) {
        resolve({ significant: true, prev_price: res.prev_price, src: source, price });
      } else {
        resolve(null);
      }
    });
  });
}

// Export Excel de l'historique (récapitulatif + un onglet avec courbe par référence), fait par le
// pont natif : le fichier est écrit dans le dossier « exports » du pont puis ouvert dans Excel.
function exportHistory(items) {
  if (!items.length) {
    setStatus("Aucune ligne sélectionnée (clique-glisse sur des lignes d'abord).");
    return;
  }
  setStatus(`Export de l'historique de ${items.length} référence(s)...`);
  chrome.runtime.sendMessage({ type: "nativeExportHistory", items }, res => {
    if (!res || res.error) {
      setStatus("Erreur export : " + ((res && res.error) || "pas de réponse de DF artisan"));
      return;
    }
    const skipped =
      res.empty && res.empty.length ? ` — sans historique (ignorée${res.empty.length > 1 ? "s" : ""}) : ${res.empty.join(", ")}` : "";
    setStatus(`Export prêt : ${res.exported} référence(s)${res.opened ? " (ouvert dans Excel)" : ""} — fichier : ${res.path}${skipped}`);
  });
}
function exportSelectedHistory() {
  const items = [...selectedRows].map(tr => {
    const p = currentProducts.find(x => x.CodeProduit === tr.dataset.ref);
    return { ref: tr.dataset.ref, designation: stripSourcePrefix(stripDeleteMark((p && p.DescriptionProduit) || "")) };
  });
  exportHistory(items);
}

function closePriceHistory() {
  const panel = document.getElementById("historyPanel");
  if (panel) panel.remove();
}

function showPriceHistory(ref, designation) {
  closePriceHistory();
  const panel = document.createElement("div");
  panel.id = "historyPanel";
  setHTML(
    panel,
    `
      <div class="historyHead">
        <strong>${designation || ref}</strong>
        <span>
          <button class="historyExport" type="button" title="Exporter l'historique de cette référence dans un classeur Excel (tableau + courbe)">📤</button>
          <button class="historyClear" type="button" title="Effacer l'historique de cette référence (ex. données mélangées par l'ancienne case &quot;u.&quot;)">🗑</button>
          <button class="historyClose" type="button" title="Fermer">✕</button>
        </span>
      </div>
      <div class="historyBody">Chargement…</div>
    `
  );
  document.body.appendChild(panel);
  panel.querySelector(".historyClose").onclick = closePriceHistory;
  panel.querySelector(".historyExport").onclick = () =>
    exportHistory([{ ref, designation: stripSourcePrefix(stripDeleteMark(designation || "")) }]);
  panel.querySelector(".historyClear").onclick = () => {
    if (!confirm(`Effacer tout l'historique de prix de ${designation || ref} (tous fournisseurs) ?`)) return;
    chrome.runtime.sendMessage({ type: "nativeClearHistory", ref }, () => showPriceHistory(ref, designation));
  };

  chrome.runtime.sendMessage({ type: "nativeGetHistory", ref }, res => {
    const body = panel.querySelector(".historyBody");
    if (!body) return; // fermé entretemps
    if (res && res.error) {
      body.textContent = "Erreur : " + res.error;
      return;
    }
    const sources = (res && res.sources) || {};
    const nonEmpty = Object.entries(sources).filter(([, pts]) => pts && pts.length);
    const totalPoints = nonEmpty.reduce((n, [, pts]) => n + pts.length, 0);

    if (totalPoints === 0) {
      body.textContent = "Pas encore d'historique pour cette référence — relance une recherche de prix.";
      return;
    }
    if (totalPoints === 1) {
      const [source, pts] = nonEmpty[0];
      const p = pts[0];
      body.textContent =
        `Un seul prix connu pour l'instant chez ${HISTORY_LABELS[source] || source} : ` +
        `${p.price.toFixed(2).replace(".", ",")} € (${p.date}).`;
      return;
    }
    body.replaceChildren();
    body.appendChild(buildHistorySvg(sources));
  });
}

function buildHistorySvg(sourcesMap) {
  const W = 380,
    H = 180,
    PAD = 32;
  const entries = Object.entries(sourcesMap).filter(([, pts]) => pts && pts.length);
  const allPoints = entries.flatMap(([, pts]) => pts);
  const prices = allPoints.map(p => p.price);
  const minP = Math.min(...prices),
    maxP = Math.max(...prices);
  const span = maxP - minP || 1;
  const dates = allPoints.map(p => new Date(p.date).getTime());
  const minD = Math.min(...dates),
    maxD = Math.max(...dates);
  const dSpan = maxD - minD || 1;

  const x = d => PAD + ((new Date(d.date).getTime() - minD) / dSpan) * (W - 2 * PAD);
  const y = d => H - PAD - ((d.price - minP) / span) * (H - 2 * PAD);

  let inner = `
      <line x1="${PAD}" y1="${H - PAD}" x2="${W - PAD}" y2="${H - PAD}" stroke="#ccc"></line>
      <line x1="${PAD}" y1="${PAD / 2}" x2="${PAD}" y2="${H - PAD}" stroke="#ccc"></line>
    `;
  for (const [source, pts] of entries) {
    const color = HISTORY_COLORS[source] || "#444";
    const sorted = [...pts].sort((a, b) => a.date.localeCompare(b.date));
    if (sorted.length > 1) {
      const pathD = sorted.map((p, i) => `${i === 0 ? "M" : "L"}${x(p).toFixed(1)},${y(p).toFixed(1)}`).join(" ");
      inner += `<path d="${pathD}" fill="none" stroke="${color}" stroke-width="2"></path>`;
    }
    inner += sorted
      .map(
        p =>
          `<circle cx="${x(p).toFixed(1)}" cy="${y(p).toFixed(1)}" r="3" fill="${color}">` +
          `<title>${HISTORY_LABELS[source] || source} — ${p.date} — ${p.price.toFixed(2).replace(".", ",")} €</title></circle>`
      )
      .join("");
  }
  inner += `
      <text x="${PAD}" y="${H - PAD / 4}" font-size="10" fill="#666">${new Date(minD).toISOString().slice(0, 10)}</text>
      <text x="${W - PAD}" y="${H - PAD / 4}" font-size="10" fill="#666" text-anchor="end">${new Date(maxD).toISOString().slice(0, 10)}</text>
      <text x="2" y="${PAD / 2}" font-size="10" fill="#666">${maxP.toFixed(2).replace(".", ",")} €</text>
      <text x="2" y="${H - PAD}" font-size="10" fill="#666">${minP.toFixed(2).replace(".", ",")} €</text>
    `;

  const legend = entries
    .map(
      ([source]) => `<span style="color:${HISTORY_COLORS[source] || "#444"};font-weight:bold">● ${HISTORY_LABELS[source] || source}</span>`
    )
    .join(" &nbsp; ");

  const wrap = document.createElement("div");
  setHTML(
    wrap,
    `
      <svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">${inner}</svg>
      <div style="margin-top:4px;font-size:11px">${legend}</div>
    `
  );
  return wrap;
}

let fetchCancelled = false;
let fetchRunning = false;

// Traite les lignes une par une (pas en parallèle) : plus facile à arrêter proprement sur
// plusieurs centaines de lignes, et moins agressif envers les sites fournisseurs.
async function fetchPricesForVisible() {
  if (fetchRunning) return;
  const tbody = document.getElementById("rows");
  const targets = [...tbody.querySelectorAll("tr")].filter(tr => {
    if (tr.style.display === "none") return false; // masquée par le filtre en direct : ignorée
    const src = (tr.querySelector("input[type=radio]:checked") || {}).value;
    return SOURCES.includes(src);
  });

  if (!targets.length) {
    setStatus("Aucune ligne affichée avec un fournisseur coché (coche une source par ligne, et vérifie le filtre).");
    return;
  }

  fetchCancelled = false;
  fetchRunning = true;
  document.getElementById("btnFetch").disabled = true;
  document.getElementById("btnStop").style.display = "";

  const progressWrap = document.getElementById("progressWrap");
  const progressBar = document.getElementById("progressBar");
  const progressLabel = document.getElementById("progressLabel");
  progressWrap.style.display = "flex";
  progressBar.max = targets.length;

  const updateProgress = done => {
    progressBar.value = done;
    const pct = Math.round((done / targets.length) * 100);
    progressLabel.textContent = `${done}/${targets.length} (${pct}%)`;
  };

  let done = 0;
  updateProgress(done);
  for (const tr of targets) {
    if (fetchCancelled) break;
    setStatus(`Recherche du prix... ${done}/${targets.length} (ligne en cours : ${tr.dataset.ref})`);
    await fetchPriceForRow(tr);
    done++;
    updateProgress(done);
  }

  fetchRunning = false;
  document.getElementById("btnFetch").disabled = false;
  document.getElementById("btnStop").style.display = "none";
  progressWrap.style.display = "none";
  setStatus(fetchCancelled ? `Arrêté : ${done}/${targets.length} ligne(s) traitée(s).` : `Terminé : ${done} ligne(s) traitée(s).`);
}

function stopFetchPrices() {
  fetchCancelled = true;
  setStatus("Arrêt demandé, fin de la ligne en cours...");
}

function checkStatus(tr, ref) {
  const fp = foundPrices[ref] || {};
  const cell = tr.querySelector(".statutText");
  if (fp.state === "disconnected") {
    setHTML(cell, '<span class="warn">⚠ déconnecté — connecte-toi sur le site du fournisseur</span>');
    return;
  }
  if (fp.state === "wrongstore") {
    setHTML(cell, '<span class="warn">⚠ Bricomarché : mauvais magasin</span>');
    return;
  }
  if (fp.state === "ambiguous") {
    setHTML(cell, '<span class="warn">⚠ ambigu — précise un EAN</span>');
    return;
  }
  const anyFound = fp.rexel || fp.materielelectrique || fp.sonepar || fp.bricomarche;
  setHTML(cell, anyFound ? "" : '<span class="warn">⚠ non trouvé</span>');
}

// Retire un éventuel préfixe (S)/(R)/(M) déjà écrit en base lors d'une application précédente,
// pour ne jamais l'empiler (ex. "(S) (S) Câble XYZ").
function stripSourcePrefix(desc) {
  return (desc || "").replace(/^\(\s*(?:[SRMB]|Bricomarch[eé])\s*\)\s*/, "");
}

async function applyUpdates() {
  const byRef = Object.fromEntries(currentProducts.map(p => [p.CodeProduit, p]));
  const tbody = document.getElementById("rows");
  const rows = [];
  for (const tr of tbody.querySelectorAll("tr")) {
    const ref = tr.dataset.ref;
    const p = byRef[ref];
    const curDesc = (p && p.DescriptionProduit) || "";
    const del = isDel(tr);
    const markPart = del ? DELETE_MARK + " " : "";
    const checked = tr.querySelector("input[type=radio]:checked");
    const prix = checked && checked.value !== "none" ? (foundPrices[ref] || {})[checked.value] : null;
    if (prix != null) {
      const baseDesc = stripSourcePrefix(stripDeleteMark(curDesc));
      const prefix = SOURCE_PREFIX[checked.value] || "";
      rows.push({ CodeProduit: ref, PrixTarif: prix, DescriptionProduit: markPart + (prefix ? `${prefix} ${baseDesc}` : baseDesc) });
    } else if (del !== isMarkedDelete(curDesc)) {
      // pas de prix trouvé : seule la mention « à supprimer » change (désignation seule, prix intacts)
      rows.push({ CodeProduit: ref, DescriptionProduit: markPart + stripDeleteMark(curDesc) });
    }
  }
  if (!rows.length) {
    setStatus("Aucune ligne à appliquer (fais une sélection + recherche de prix d'abord).");
    return;
  }
  setStatus(`Envoi de ${rows.length} mise(s) à jour...`);
  const res = await nativeCall({ cmd: "update", rows });
  if (res && !res.error && res.updated === rows.length) {
    for (const r of rows) {
      const p = byRef[r.CodeProduit];
      if (p) p.DescriptionProduit = r.DescriptionProduit;
    }
  }
  setStatus(res && res.error ? "Erreur : " + res.error : `OK : ${res.updated} mise(s) à jour, ${res.skipped || 0} ignorée(s).`);
}

async function testConnection() {
  setStatus("Test en cours...");
  const lines = [];
  // a) le script d'arrière-plan répond-il ? (utile pour la recherche de prix Rexel / Matériel-Elec.)
  const bg = await Promise.race([
    browser.runtime.sendMessage({ type: "ping" }),
    new Promise(r => setTimeout(() => r("timeout"), 3000)),
  ]).catch(e => "erreur : " + e);
  lines.push(
    "Script d'arrière-plan : " +
      (bg && bg.ok
        ? "OK (version " + bg.version + ")"
        : "NE REPOND PAS (" + JSON.stringify(bg) + ") -> recharge l'extension avec TOUS les fichiers à jour")
  );
  // b) le pont natif répond-il ?
  const nat = await nativeCall({ cmd: "ping" });
  if (nat.error) lines.push("DF artisan : ERREUR — " + nat.error);
  else lines.push("DF artisan : OK — " + nat.mdb_path + ", " + nat.mode);
  setHTML(document.getElementById("status"), lines.map(l => "• " + l).join("<br>"));
}

function applyLiveFilter() {
  const q = document.getElementById("liveFilter").value.trim().toLowerCase();
  const rows = document.querySelectorAll("#rows tr");
  rows.forEach(tr => {
    if (!q) {
      tr.style.display = "";
      return;
    }
    const ref = (tr.dataset.ref || "").toLowerCase();
    const desig = (tr.children[1] ? tr.children[1].textContent : "").toLowerCase();
    tr.style.display = ref.includes(q) || desig.includes(q) ? "" : "none";
  });
}
document.getElementById("liveFilter").oninput = applyLiveFilter;

document.getElementById("btnTest").onclick = testConnection;
document.getElementById("btnOptions").onclick = () => browser.runtime.openOptionsPage();

document.getElementById("bulkSonepar").onclick = () => applyBulkSource("sonepar");
document.getElementById("bulkRexel").onclick = () => applyBulkSource("rexel");
document.getElementById("bulkME").onclick = () => applyBulkSource("materielelectrique");
document.getElementById("bulkBrico").onclick = () => applyBulkSource("bricomarche");
document.getElementById("bulkNone").onclick = () => applyBulkSource("none");
document.getElementById("bulkClear").onclick = clearSelection;
document.getElementById("bulkExport").onclick = exportSelectedHistory;
document.getElementById("btnSearch").onclick = loadProducts;
document.getElementById("btnFetch").onclick = fetchPricesForVisible;
document.getElementById("btnStop").onclick = stopFetchPrices;
document.getElementById("btnApply").onclick = applyUpdates;

// Met à jour la colonne EAN en direct si un EAN est enregistré pour une référence affichée
// pendant qu'on navigue sur une fiche produit Sonepar (voir content.js), diffusé par le script
// d'arrière-plan après écriture dans le fichier de choix (remplace l'ancienne écoute de
// browser.storage.onChanged, qui ne s'applique plus puisque les choix vivent dans un fichier).
chrome.runtime.onMessage.addListener(message => {
  if (!message || message.type !== "choiceUpdated") return;
  allChoices[message.ref] = message.data;
  const tr = document.querySelector(`tr[data-ref="${CSS.escape(message.ref)}"]`);
  if (!tr) return;
  const eanInput = tr.querySelector(".ean");
  const newEan = (message.data && message.data.ean) || "";
  if (eanInput && document.activeElement !== eanInput && eanInput.value !== newEan) {
    eanInput.value = newEan;
  }
});

wireSortableHeaders();
loadAllChoices().then(loadProducts);
// base mise à jour (installation, profil, dossier des données) : affichée en haut de la page
appelDF({ cmd: "ping" }).then(r => {
  document.getElementById("cibleDF").textContent = r.error ? "⚠ " + r.error : "Base mise à jour : " + (r.cible || r.mdb_path);
});
