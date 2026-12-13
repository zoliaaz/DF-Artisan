// Mode debug (mettre true pour voir les logs [Rexel] dans la console de l'extension)
const DEBUG = false;
// Hors mode debug, on retire les infos de diagnostic (debug / apiReason) avant de répondre à la page de revue,
// pour ne pas afficher d'infobulle technique sur les prix.
const stripDebug = d => {
  if (DEBUG || !d || typeof d !== "object") return d;
  const { debug, apiReason, ...rest } = d;
  return rest;
};

/* =========================================================
   APPELS À DF ARTISAN (appelDF, dans df.js : requêtes HTTP vers le logiciel)
   Les appels partent un par un, dans l'ordre (file d'attente) : « Appliquer à la
   sélection » en envoie plusieurs d'un coup, et DF artisan les traite ainsi dans
   l'ordre où ils ont été faits.
========================================================= */
let nativeQueue = Promise.resolve();

function nativeCall(msg) {
  const run = () => appelDF(msg);
  const result = nativeQueue.then(run, run);
  nativeQueue = result.catch(() => {});
  return result;
}

// Ouvre la page de revue quand on clique sur l'icône de l'extension
browser.browserAction.onClicked.addListener(() => {
  browser.tabs.create({ url: browser.runtime.getURL("review.html") });
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  try {
    if (message.type === "ping") {
      sendResponse({ ok: true, version: browser.runtime.getManifest().version });
      return true;
    }
    if (message.type === "listProducts") {
      nativeCall({ cmd: "list", filter: message.filter || "", limit: message.limit })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "applyUpdates") {
      nativeCall({ cmd: "update", rows: message.rows })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "fetchBrico") {
      Promise.race([
        fetchBrico(message.ean),
        new Promise(res => setTimeout(() => res({ price: null, url: message.ean, debug: "timeout" }), BRICO_TIMEOUT + 8000)),
      ])
        .then(d => sendResponse(stripDebug(d)))
        .catch(e => sendResponse(stripDebug({ price: null, url: message.ean, debug: String(e) })));
      return true;
    }
    if (message.type === "fetchME") {
      fetchME(message.ean)
        .then(sendResponse)
        .catch(e => sendResponse({ price: null, error: String(e) }));
      return true;
    }
    if (message.type === "nativeGetConfig") {
      nativeCall({ cmd: "get_config" })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeSetConfig") {
      nativeCall({ cmd: "set_config", config: message.config || {} })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeRecordPrice") {
      nativeCall({ cmd: "record_price", ref: message.ref, source: message.source, price: message.price })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeGetHistory") {
      nativeCall({ cmd: "get_history", ref: message.ref })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeExportHistory") {
      nativeCall({ cmd: "export_history", items: message.items })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeClearHistory") {
      nativeCall({ cmd: "clear_history", ref: message.ref, source: message.source })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeGetChoices") {
      // Lit le fichier de choix (source/EAN/prix par référence) géré par le pont natif —
      // remplace l'ancien stockage interne de l'extension (perdu à chaque redémarrage de
      // Firefox tant que l'extension est chargée en module temporaire).
      nativeCall({ cmd: "get_choices" })
        .then(sendResponse)
        .catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "nativeSaveChoice") {
      (async () => {
        const ref = String(message.ref || "").trim();
        if (!ref) return sendResponse({ error: "Référence manquante" });
        const res = await nativeCall({ cmd: "save_choice", ref, data: message.data || {} });
        if (!res || !res.error) {
          // Diffuse le changement aux autres pages ouvertes (ex. page de revue) pour
          // qu'elles mettent à jour leur copie en mémoire sans tout recharger.
          browser.runtime.sendMessage({ type: "choiceUpdated", ref, data: message.data || {} }).catch(() => {});
        }
        sendResponse(res);
      })().catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "soneparSyncEAN") {
      // Le content-script Sonepar demande à enregistrer l'EAN pour une référence (réf.
      // fabricant lue sur la fiche produit). On ne touche PAS à Catalogue.mdb : on regarde
      // uniquement si cette référence a déjà une ligne dans le fichier de choix géré par le
      // pont natif (créée dès qu'une source ou un choix a été coché pour elle dans la page
      // de revue — donc on sait qu'elle existe bien dans le catalogue). Si oui et que
      // l'EAN diffère, on l'enregistre automatiquement, au même endroit que la colonne EAN
      // de la page de revue.
      (async () => {
        const ref = String(message.ref || "").trim();
        const ean = String(message.ean || "").trim();
        if (!ref || !ean) return sendResponse({ status: "invalid" });
        const res = await nativeCall({ cmd: "get_choices" });
        // (DF artisan fermé : l'EAN est gardé par l'extension, enregistré dès que DF artisan répond)
        if (res.error && /injoignable/.test(res.error)) {
          await mettreEnAttente(ref, ean);
          return sendResponse({ status: "queued", ref });
        }
        if (res.error) return sendResponse({ status: "error", error: res.error });
        const current = (res.choices || {})[ref];
        if (!current) return sendResponse({ status: "unknown_ref", ref });
        if (current.ean === ean) return sendResponse({ status: "already_saved", ref });
        current.ean = ean;
        const saveRes = await nativeCall({ cmd: "save_choice", ref, data: current });
        if (saveRes.error) return sendResponse({ status: "error", error: saveRes.error });
        browser.runtime.sendMessage({ type: "choiceUpdated", ref, data: current }).catch(() => {});
        sendResponse({ status: "saved", ref });
      })().catch(e => sendResponse({ status: "error", error: String(e) }));
      return true;
    }
    if (message.type === "ajouterArticle") {
      // Fiche produit Sonepar, case « Ajouter au catalogue » : le prix du fournisseur choisi (cherché ici s'il n'est
      // pas déjà connu de l'encadré), puis l'article créé dans DF artisan avec ce fournisseur coché.
      (async () => {
        const src = message.source;
        let prix = message.prix;
        let url = message.url || "";
        if (!(prix > 0)) {
          const chercher = { sonepar: fetchSonepar, rexel: fetchRexel, materielelectrique: fetchME }[src];
          if (chercher && message.ean) {
            const d = await Promise.race([chercher(message.ean), new Promise(r => setTimeout(() => r(null), 40000))]).catch(() => null);
            const n = d && (typeof d.price === "number" ? d.price : parseFloat(String(d.price == null ? "" : d.price).replace(",", ".")));
            if (n > 0) prix = n;
            if (d && d.url && !url) url = d.url;
          }
        }
        const res = await nativeCall({
          cmd: "add_article",
          ref: message.ref,
          designation: message.designation,
          ean: message.ean,
          source: src,
          prix: prix > 0 ? Math.round(prix * 100) / 100 : null,
          url,
        });
        sendResponse(res);
      })().catch(e => sendResponse({ error: "Erreur interne : " + e }));
      return true;
    }
    if (message.type === "fetchSonepar") {
      const url = soneparSearchUrl(message.ean);
      Promise.race([
        fetchSonepar(message.ean, !!message.unitPrice),
        new Promise(res => setTimeout(() => res({ price: null, url, debug: "délai dépassé" }), 45000)),
      ])
        .then(d => sendResponse(stripDebug(d)))
        .catch(e => sendResponse(stripDebug({ price: null, url, debug: String(e) })));
      return true;
    }
    if (message.type === "fetchRexel") {
      const url = `https://www.rexel.fr/frx/search/?text=${message.ean}&maxProd=4`;
      Promise.race([
        fetchRexel(message.ean),
        new Promise(res => setTimeout(() => res({ price: null, url, debug: "délai dépassé" }), 40000)),
      ])
        .then(d => sendResponse(stripDebug(d)))
        .catch(e => sendResponse(stripDebug({ price: null, url, debug: String(e) })));
      return true;
    }
  } catch (e) {
    sendResponse({ error: "Exception dans le script d'arrière-plan : " + (e && e.message ? e.message : e) });
    return true;
  }
});

/* =========================================================
   MATERIELELECTRIQUE.COM
========================================================= */
function parseMEStock(html) {
  const blockMatch = html.match(/<p class="available-count[\s\S]*?<\/p>/i);
  const block = blockMatch ? blockMatch[0] : "";

  let m = block.match(/(\d+)\s+produit\(s\)\s+disponible\(s\)/i);
  if (m) return { stock: parseInt(m[1], 10), unit: "", status: "En stock" };

  m = block.match(/(\d+)\s+mètre\(s\)\s+disponible\(s\)/i);
  if (m) return { stock: parseInt(m[1], 10), unit: "m", status: "En stock" };

  m = block.match(/En stock[\s\S]*?(\d+)\s*(produit|mètre)\(s\)/i);
  if (m) return { stock: parseInt(m[1], 10), unit: m[2] + "(s)", status: "En stock" };

  if (/Non géré en stock/i.test(block)) return { stock: null, unit: null, status: "Non géré en stock" };
  if (/En stock/i.test(block)) return { stock: null, unit: null, status: "En stock" };
  if (/Rupture temporaire/i.test(block)) return { stock: 0, unit: null, status: "Rupture temporaire" };
  if (/A commander/i.test(block)) return { stock: 0, unit: null, status: "A commander" };

  return { stock: null, unit: null, status: "Inconnu" };
}

function fetchME(ean) {
  // "ean" peut être un EAN/une référence (recherche) OU un lien collé par l'utilisateur :
  // une fiche produit ou une page de résultats de recherche de materielelectrique.com.
  const isUrl = /^https?:\/\//i.test(String(ean || "").trim());
  const url = isUrl ? String(ean).trim() : `https://www.materielelectrique.com/recherche/?product_search%5Bterm%5D=${ean}`;
  if (isUrl && !/^https?:\/\/([a-z0-9-]+\.)*materielelectrique\.com\//i.test(url)) {
    return Promise.resolve({ price: "Erreur résultats", stock: null, url, debug: "lien non Matériel-Elec." });
  }

  return fetch(url)
    .then(r => r.text())
    .then(html => {
      const resultMatch = html.match(/<strong>(\d+)\s+résultats<\/strong>/i);
      // Lien vers une fiche produit : pas de compteur de résultats, on lit le prix directement.
      const isProductPage = isUrl && !resultMatch;
      if (!resultMatch && !isProductPage) return { price: "Erreur résultats", stock: null, url };

      if (resultMatch && parseInt(resultMatch[1], 10) !== 1) {
        return { price: "Plusieurs résultats", stock: null, url };
      }

      let price = "Prix non trouvé";
      const priceMatch = html.match(/<span class="ex-vat">([^<]+)/);
      if (priceMatch) {
        const raw = priceMatch[1].trim().replace("€", "").trim();
        let num = parseFloat(raw.replace(/\s/g, "").replace(",", "."));
        if (!isNaN(num)) {
          num = Math.round(num * 100) / 100;
          price = num.toFixed(2).replace(".", ",") + " € HT";
        }
      }

      const s = parseMEStock(html);
      return {
        price,
        stock: s.stock,
        unit: s.unit,
        status: s.status,
        url,
        debug: price === "Prix non trouvé" && isProductPage ? "fiche produit : balise ex-vat introuvable" : undefined,
      };
    })
    .catch(() => ({ price: "Erreur réseau", stock: null, url }));
}

/* =========================================================
   BRICOMARCHÉ (uniquement à partir d'un lien de fiche produit)
   1) lecture du HTML brut (données JSON-LD / balises meta)
   2) sinon onglet invisible : on attend le rendu de la page puis on lit le prix
   Le prix lu est celui du site grand public (TTC) : la conversion en HT et la division
   éventuelle (÷) se font côté page de revue.
========================================================= */
const BRICO_TIMEOUT = 20000;
const BRICO_URL_RE = /^https?:\/\/([a-z0-9-]+\.)*bricomarche\.com\//i;

function bricoWalkLd(node) {
  if (!node || typeof node !== "object") return null;
  if (Array.isArray(node)) {
    for (const n of node) {
      const v = bricoWalkLd(n);
      if (v != null) return v;
    }
    return null;
  }
  for (const k of ["price", "lowPrice"]) {
    if (node[k] != null) {
      const v = parseFloat(String(node[k]).replace(/\s/g, "").replace(",", "."));
      if (!isNaN(v) && v > 0) return v;
    }
  }
  for (const k of Object.keys(node)) {
    const v = bricoWalkLd(node[k]);
    if (v != null) return v;
  }
  return null;
}

function parseBricoHtml(html) {
  // Bloc prix de la fiche : <span content="87.99" class="Price-amount bold">87</span>
  // Sans magasin choisi, le bloc porte la mention « Prix conseillé » : ce n'est pas le prix de
  // ton magasin, on renvoie alors null pour passer par l'onglet (où ton magasin est connu).
  const bi = html.indexOf("BuyBox-price");
  if (bi >= 0) {
    const zone = html.slice(bi, bi + 2500);
    if (/conseill/i.test(zone.slice(0, 900))) return null;
    const pm =
      zone.match(/<span[^>]*\bcontent=["']([\d.,]+)["'][^>]*class=["'][^"']*Price-amount/i) ||
      zone.match(/<span[^>]*class=["'][^"']*Price-amount[^"']*["'][^>]*\bcontent=["']([\d.,]+)["']/i);
    if (pm) {
      const v = parseFloat(pm[1].replace(",", "."));
      if (!isNaN(v) && v > 0) return v;
    }
    return null; // bloc présent mais prix pas encore affiché : l'onglet attendra le rendu
  }
  const re = /<script[^>]+type=["']application\/ld\+json["'][^>]*>([\s\S]*?)<\/script>/gi;
  let m;
  while ((m = re.exec(html))) {
    try {
      const v = bricoWalkLd(JSON.parse(m[1]));
      if (v != null) return v;
    } catch (e) {}
  }
  m =
    html.match(/<meta[^>]+(?:property|name|itemprop)=["'](?:product:price:amount|price)["'][^>]+content=["']([\d.,\s]+)["']/i) ||
    html.match(/<meta[^>]+content=["']([\d.,\s]+)["'][^>]+(?:property|name|itemprop)=["'](?:product:price:amount|price)["']/i) ||
    html.match(/itemprop=["']price["'][^>]+content=["']([\d.,\s]+)["']/i);
  if (m) {
    const v = parseFloat(m[1].replace(/\s/g, "").replace(",", "."));
    if (!isNaN(v) && v > 0) return v;
  }
  return null;
}

// Code injecté dans la page rendue : mêmes sources que ci-dessus, puis le premier bloc "prix" visible.
const BRICO_PAGE_CODE = `(() => new Promise(resolve => {
  const num = s => { const t = String(s).replace(/[\\s\\u00a0]/g, "");
    let m = t.match(/(\\d+)[,.](\\d{1,2})/); if (m) return parseFloat(m[1] + "." + m[2]);
    m = t.match(/(\\d+)€(\\d{2})/); if (m) return parseFloat(m[1] + "." + m[2]);
    return null; };
  const walk = n => { if (!n || typeof n !== "object") return null;
    if (Array.isArray(n)) { for (const x of n) { const v = walk(x); if (v != null) return v; } return null; }
    for (const k of ["price", "lowPrice"]) if (n[k] != null) { const v = num(n[k]); if (v) return v; }
    for (const k of Object.keys(n)) { const v = walk(n[k]); if (v != null) return v; }
    return null; };
  const find = () => {
    const box = document.querySelector('.BuyBox-price');
    if (box) {
      if (/conseill/i.test(box.textContent || "")) return null; // pas encore le prix de ton magasin
      const pa = box.querySelector('.Price-amount[content]');
      return pa ? (num(pa.getAttribute("content")) || null) : null;
    }
    for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
      try { const v = walk(JSON.parse(s.textContent)); if (v != null) return v; } catch (e) {} }
    const meta = document.querySelector('meta[property="product:price:amount"],meta[itemprop="price"],[itemprop="price"]');
    if (meta) { const v = num(meta.getAttribute("content") || meta.textContent); if (v) return v; }
    for (const el of document.querySelectorAll('[class*="price" i],[class*="prix" i],[data-testid*="price" i],[id*="price" i]')) {
      const t = (el.textContent || "").trim();
      if (t.length < 40 && /€/.test(t)) { const v = num(t); if (v) return v; } }
    return null; };
  const readStore = () => { const loc = document.querySelector('.BuyBox-deliveryLocation');
    return loc ? (loc.textContent || "").replace(/\\s+/g, " ").trim().replace(/^à\\s*/i, "") : ""; };
  const t0 = Date.now();
  const tick = () => { const v = find();
    if (v != null) { const store = readStore();
      if (store || Date.now() - t0 > 6000) return resolve({ price: v, store }); }
    if (Date.now() - t0 > 12000) return resolve({ price: null, timeout: true, conseille: !!document.querySelector('.BuyBox-price') });
    setTimeout(tick, 500); };
  tick();
}))()`;

function bricoViaTab(url) {
  return new Promise(resolve => {
    let tabId = null,
      done = false,
      timer = null;
    const finish = d => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      browser.tabs.onUpdated.removeListener(onUpdated);
      if (tabId != null) browser.tabs.remove(tabId).catch(() => {});
      resolve({ ...d, url });
    };
    const onUpdated = (id, info) => {
      if (id !== tabId || info.status !== "complete") return;
      browser.tabs
        .executeScript(tabId, { code: BRICO_PAGE_CODE, runAt: "document_idle" })
        .then(res => {
          const r = res && res[0];
          finish(
            r && r.price
              ? { price: r.price, store: r.store || "" }
              : {
                  price: null,
                  debug:
                    r && r.conseille
                      ? "seulement le prix conseillé : choisis ton magasin sur bricomarche.com"
                      : "prix introuvable dans la page rendue",
                }
          );
        })
        .catch(e => finish({ price: null, debug: "lecture de la page impossible : " + e }));
    };
    browser.tabs.onUpdated.addListener(onUpdated);
    timer = setTimeout(() => finish({ price: null, debug: "timeout" }), BRICO_TIMEOUT);
    browser.tabs
      .create({ url, active: false })
      .then(t => {
        tabId = t.id;
      })
      .catch(() => finish({ price: null, debug: "tab-error" }));
  });
}

// Magasin affiché sur la fiche : <div class="BuyBox-deliveryLocation"><span>à&nbsp;</span> NomDuMagasin</div>
function bricoStoreFromHtml(html) {
  const m = html.match(/BuyBox-deliveryLocation[^>]*>([\s\S]*?)<\/div>/i);
  if (!m) return "";
  return m[1]
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;/gi, " ")
    .replace(/\s+/g, " ")
    .trim()
    .replace(/^à\s*/i, "");
}
const normStore = s =>
  String(s || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
async function bricoExpectedStore() {
  try {
    const st = await browser.storage.local.get("bricoStore");
    return (st.bricoStore || "").trim();
  } catch (e) {
    return "";
  }
}
// Un prix n'est valable que si le magasin lu sur la page est bien celui attendu (réglage « magasin »).
async function bricoCheckStore(d) {
  if (!d || d.price == null) return d;
  const expected = await bricoExpectedStore();
  const got = normStore(d.store);
  if (got && got.includes(normStore(expected))) return d;
  return { price: null, wrongStore: true, store: d.store || "", expected, url: d.url };
}

// Réponse « fragments » de Fasterize (le CDN de Bricomarché) : fasterizeNs.processFragments({...}).
// C'est elle qui contient les données propres à TON magasin (prix + nom du magasin).
function parseBricoFragments(text) {
  const m = String(text).match(/^\s*fasterizeNs\.processFragments\(([\s\S]*)\)\s*;?\s*$/);
  if (!m) return null;
  let frags;
  try {
    frags = JSON.parse(m[1]);
  } catch (e) {
    return null;
  }
  let price = null,
    all = "";
  for (const k of Object.keys(frags)) {
    const c = (frags[k] && frags[k].content) || "";
    all += c + "\n";
    if (price == null && /@context/.test(c) && /"@type"\s*:\s*"Product"/.test(c)) {
      try {
        price = bricoWalkLd(JSON.parse(c));
      } catch (e) {}
    }
  }
  if (price == null) {
    const dm = all.match(/defaultPrice:\{[^}]*?\bvalue:([\d.]+)/);
    if (dm) price = parseFloat(dm[1]);
  }
  return { price, store: bricoStoreFromHtml(all) };
}

async function fetchBrico(url) {
  url = String(url || "").trim();
  if (!BRICO_URL_RE.test(url)) return { price: null, url, debug: "lien Bricomarché requis" };
  // 1) requête « fragments » (sans onglet) : même adresse + frz-smartcache-fragment=true…
  try {
    const fragUrl =
      url +
      (url.includes("?") ? "&" : "?") +
      "frz-smartcache-fragment=true&frz-smartcache-placeholders-number=10&frz-smartcache-v=2&frz-timeout=5000";
    const r = await fetch(fragUrl, { credentials: "include" });
    const f = parseBricoFragments(await r.text());
    if (f && f.price != null && f.store) return bricoCheckStore({ price: f.price, store: f.store, url });
  } catch (e) {
    /* on essaie la suite */
  }
  // 2) HTML brut de la fiche
  try {
    const r = await fetch(url, { credentials: "include" });
    const html = await r.text();
    const p = parseBricoHtml(html);
    const store = bricoStoreFromHtml(html);
    if (p != null && store) return bricoCheckStore({ price: p, store, url });
  } catch (e) {
    /* on tente l'onglet */
  }
  // 3) onglet invisible (dernier recours)
  return bricoCheckStore(await bricoViaTab(url));
}

/* =========================================================
   REXEL (onglet invisible, optimisé)
   - file d'attente : 1 seul onglet Rexel à la fois
   - cache 5 min + dédoublonnage des requêtes identiques
   - images / médias / polices bloqués dans l'onglet
   - attente de la fin de chargement (pas de polling depuis le background)
   - le polling se fait DANS la page (1 seul executeScript)
========================================================= */
const REXEL_CACHE_TTL = 5 * 60 * 1000;
const REXEL_TIMEOUT = 25000;

const rexelCache = new Map(); // ean -> { time, data }
const rexelPending = new Map(); // ean -> Promise
const rexelTabs = new Set();
const rexelTabHooks = new Map(); // tabId -> fonction appelée quand l'onglet va charger /p/<SKU>
// ids des onglets à alléger
let rexelQueue = Promise.resolve();

// Bloque les ressources lourdes uniquement dans nos onglets Rexel
try {
  browser.webRequest.onBeforeRequest.addListener(
    details => ({ cancel: rexelTabs.has(details.tabId) }),
    {
      urls: ["https://*.rexel.fr/*", "https://*.rexel.com/*"],
      types: ["image", "imageset", "media", "font"],
    },
    ["blocking"]
  );
} catch (e) {
  console.error("webRequest listener non enregistré:", e);
}

// Code exécuté DANS la page Rexel (sérialisé via toString)
function rexelPageScraper() {
  return new Promise(resolve => {
    const start = Date.now();
    let priceSeenAt = 0;

    const tick = () => {
      const onListing = !/\/p\/\d+/.test(location.pathname);
      if (onListing) {
        const skus = new Set(
          [...document.querySelectorAll('a[href*="/p/"]')]
            .map(a => (a.getAttribute("href") || "").match(/\/p\/(\d+)/))
            .filter(Boolean)
            .map(m => m[1])
        );
        if (skus.size > 1) return resolve({ ambiguous: true, count: skus.size });
      }

      const txt = document.body ? document.body.innerText : "";

      if (/Connectez-vous|pour voir vos prix|Identifiez-vous/i.test(txt)) {
        return resolve({ disconnected: true });
      }
      if (/Désolé, nous n'avons pas trouvé|pas trouvé de résultats|correspondant à votre recherche/i.test(txt)) {
        return resolve({ notfound: true });
      }
      // Résultat unique mais page de liste (pas encore redirigée) : on attend la redirection
      if (onListing) {
        if (Date.now() - start > 20000) return resolve({ timeout: true });
        return setTimeout(tick, 300);
      }

      const pm = txt.match(/(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)\s*€/);
      if (pm) {
        if (!priceSeenAt) priceSeenAt = Date.now();

        const ag = txt.match(/(\d+)\s+Dans\s+\d+h/i);
        const na = txt.match(/(\d+)\s+Le\s+/i);

        // On attend un peu que le stock s'affiche, sans bloquer plus de 1,5 s
        if (ag || na || Date.now() - priceSeenAt > 1500) {
          return resolve({
            price: pm[1],
            stockAgence: ag ? parseInt(ag[1], 10) : null,
            stockNational: na ? parseInt(na[1], 10) : null,
          });
        }
      }

      if (Date.now() - start > 20000) return resolve({ timeout: true });
      setTimeout(tick, 300);
    };
    tick();
  });
}

function scrapeRexel(ean) {
  const url = `https://www.rexel.fr/frx/search/?text=${ean}&maxProd=4`;

  return new Promise(resolve => {
    let tabId = null;
    let finished = false;
    let timer = null;
    let skuFromTab = null;
    let allowCancel = true;

    const finish = data => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      browser.tabs.onUpdated.removeListener(onUpdated);
      if (tabId !== null) {
        rexelTabs.delete(tabId);
        rexelTabHooks.delete(tabId);
        browser.tabs.remove(tabId).catch(() => {});
      }
      resolve({ url, ...data });
    };

    const onUpdated = (id, info, tab) => {
      if (id !== tabId) return;

      // Rexel redirige vers .../p/<SKU> : on mémorise le SKU et on tente l'API sans attendre l'affichage du prix
      const sm = tab.url && tab.url.match(/\/p\/(\d+)(?:[/?#]|$)/);
      if (sm && !skuFromTab) {
        skuFromTab = sm[1];
        skuCache.set(ean, skuFromTab);
        dbg("SKU lu dans l'URL de l'onglet", ean, "->", skuFromTab);
        rexelApiForSku(ean, skuFromTab, {})
          .then(d => {
            if (d) finish({ ...d, source: "api (SKU via onglet)" });
          })
          .catch(() => {});
      }

      if (info.status !== "complete") return;
      if (!tab.url || !tab.url.startsWith("http")) return; // ignore about:blank

      browser.tabs
        .executeScript(tabId, {
          code: `(${rexelPageScraper.toString()})()`,
          runAt: "document_idle",
        })
        .then(res => {
          const data = res && res[0];
          if (!data) return finish({ price: null, stockAgence: null, stockNational: null, debug: "empty" });

          if (data.disconnected) return finish({ disconnected: true, price: null });
          if (data.notfound) return finish({ notfound: true, price: null });
          if (data.ambiguous) return finish({ ambiguous: true, count: data.count, price: null });
          if (data.timeout || !data.price) return finish({ price: null, stockAgence: null, stockNational: null, debug: "timeout" });

          const price = parseFloat(data.price.replace(/[\s\u00a0]/g, "").replace(",", "."));
          finish({
            price: isNaN(price) ? null : price,
            stockAgence: data.stockAgence,
            stockNational: data.stockNational,
          });
        })
        .catch(() => {
          // Page remplacée par la redirection : on attend le prochain chargement
          if (/rexel\.fr/.test(tab.url) && !/\/login/.test(tab.url)) return;
          finish({ disconnected: true, price: null });
        });
    };

    browser.tabs.onUpdated.addListener(onUpdated);
    timer = setTimeout(() => finish({ price: null, stockAgence: null, stockNational: null, debug: "timeout" }), REXEL_TIMEOUT);

    // On crée l'onglet vide, on l'enregistre pour le blocage, puis on navigue
    browser.tabs
      .create({ url: "about:blank", active: false })
      .then(tab => {
        tabId = tab.id;
        rexelTabs.add(tabId);

        // Quand l'onglet va charger la page produit (/p/<SKU>) : on prend le SKU,
        // on annule le chargement (pas de CPU) et on demande le prix à l'API.
        rexelTabHooks.set(tabId, sku => {
          if (finished || !allowCancel || !rexelApiUsable()) return false;
          skuFromTab = sku;
          skuCache.set(ean, sku);
          dbg("SKU lu à la redirection, chargement annulé", ean, "->", sku);

          const reload = () => {
            allowCancel = false;
            browser.tabs.update(tabId, { url }).catch(() => {});
          };
          rexelApiForSku(ean, sku, {})
            .then(d => {
              if (d) finish({ ...d, source: "api (SKU via redirection)" });
              else reload();
            })
            .catch(reload);
          return true;
        });
        return browser.tabs.update(tabId, { url });
      })
      .catch(() => finish({ price: null, stockAgence: null, stockNational: null, debug: "tab-error" }));
  });
}

/* ---------------------------------------------------------
   REXEL : API directe (priceandavailability)
   - jeton + corps de requête captés sur tes propres requêtes vers eu.dif.rexel.com
   - EAN -> SKU via la redirection de la page de recherche
   - repli automatique sur l'onglet invisible
--------------------------------------------------------- */
const dbg = (...a) => {
  if (DEBUG) console.log("[Rexel]", ...a);
};
const skip = (ctx, ...a) => {
  ctx.reason = a.join(" ");
  dbg(...a);
};
const REXEL_API = "https://eu.dif.rexel.com/web/api/v3/product/priceandavailability";

let rexelAuth = null; // { token, exp }
let rexelBodyTemplate = null; // corps JSON de priceandavailability (compte, agence, CP...)
const skuCache = new Map(); // ean -> sku (stable, sans expiration)

const stateReady = browser.storage.local
  .get(["rexelAuth", "rexelBody"])
  .then(st => {
    if (st.rexelAuth && !rexelAuth) rexelAuth = st.rexelAuth;
    if (st.rexelBody && !rexelBodyTemplate) rexelBodyTemplate = st.rexelBody;
  })
  .catch(() => {});

function jwtExp(token) {
  try {
    const p = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(p)).exp * 1000;
  } catch (e) {
    return 0;
  }
}

function isOwnRequest(details) {
  return !!details.originUrl && details.originUrl.startsWith("moz-extension://");
}

// Capture du jeton + réécriture Origin/Referer pour les appels de l'extension
try {
  browser.webRequest.onBeforeSendHeaders.addListener(
    details => {
      const headers = details.requestHeaders;

      if (isOwnRequest(details)) {
        const set = (name, value) => {
          const h = headers.find(x => x.name.toLowerCase() === name);
          if (h) h.value = value;
          else headers.push({ name, value });
        };
        set("origin", "https://www.rexel.fr");
        set("referer", "https://www.rexel.fr/");
        return { requestHeaders: headers };
      }

      const h = headers.find(x => x.name.toLowerCase() === "authorization");
      if (h && /^Bearer\s+/i.test(h.value)) {
        const token = h.value.replace(/^Bearer\s+/i, "");
        if (!rexelAuth || rexelAuth.token !== token) {
          rexelAuth = { token, exp: jwtExp(token) };
          dbg("jeton capté, expire le", new Date(rexelAuth.exp));
          browser.storage.local.set({ rexelAuth }).catch(() => {});
        }
      }
    },
    { urls: ["https://eu.dif.rexel.com/*"] },
    ["blocking", "requestHeaders"]
  );
} catch (e) {
  console.error("webRequest listener non enregistré:", e);
}

// Capture du corps de priceandavailability (compte, agence, code postal)
try {
  browser.webRequest.onBeforeRequest.addListener(
    details => {
      if (isOwnRequest(details) || details.method !== "POST") return;
      try {
        const raw = details.requestBody && details.requestBody.raw;
        if (!raw || !raw[0] || !raw[0].bytes) return;
        const body = JSON.parse(new TextDecoder().decode(raw[0].bytes));
        if (body && Array.isArray(body.lines) && body.lines.length) {
          rexelBodyTemplate = body;
          dbg("corps priceandavailability capté");
          browser.storage.local.set({ rexelBody: body }).catch(() => {});
        }
      } catch (e) {}
    },
    { urls: [REXEL_API] },
    ["requestBody"]
  );
} catch (e) {
  console.error("webRequest listener non enregistré:", e);
}

// La recherche par EAN de l'extension doit ressembler à une vraie navigation,
// sinon Rexel renvoie une page vide (200) au lieu de la redirection 301.
try {
  browser.webRequest.onBeforeSendHeaders.addListener(
    details => {
      if (details.tabId !== -1) return;
      const headers = details.requestHeaders;
      const set = (name, value) => {
        const h = headers.find(x => x.name.toLowerCase() === name);
        if (h) h.value = value;
        else headers.push({ name, value });
      };
      set("sec-fetch-dest", "document");
      set("sec-fetch-mode", "navigate");
      set("sec-fetch-site", "none");
      set("sec-fetch-user", "?1");
      set("upgrade-insecure-requests", "1");
      return { requestHeaders: headers };
    },
    { urls: ["https://www.rexel.fr/frx/search/*"] },
    ["blocking", "requestHeaders"]
  );
} catch (e) {
  console.error("webRequest listener non enregistré:", e);
}

try {
  browser.webRequest.onBeforeRedirect.addListener(
    details => {
      if (details.tabId !== -1) return;
      const e = details.url.match(/[?&]text=(\d{8,14})/);
      const m = (details.redirectUrl || "").match(/\/p\/(\d+)(?:[/?#]|$)/);
      dbg("redirection", details.statusCode, details.url, "->", details.redirectUrl);
      if (e && m) skuCache.set(e[1], m[1]);
    },
    { urls: ["https://www.rexel.fr/frx/search/*"] }
  );
} catch (e) {
  console.error("webRequest listener non enregistré:", e);
}

function rexelApiUsable() {
  return !!rexelAuth && rexelAuth.exp - 30000 > Date.now() && !!rexelBodyTemplate;
}

try {
  browser.webRequest.onBeforeRequest.addListener(
    details => {
      const hook = rexelTabHooks.get(details.tabId);
      if (!hook) return;
      const m = details.url.match(/\/p\/(\d+)(?:[/?#]|$)/);
      if (!m) return;
      return { cancel: hook(m[1]) };
    },
    { urls: ["https://www.rexel.fr/*"], types: ["main_frame"] },
    ["blocking"]
  );
} catch (e) {
  console.error("webRequest listener non enregistré:", e);
}

async function findRexelSku(ean, ctx) {
  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 4000);
  try {
    const r = await fetch(`https://www.rexel.fr/frx/search/?text=${ean}&maxProd=4`, {
      credentials: "include",
      redirect: "follow",
      signal: ctrl.signal,
      headers: { Accept: "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8" },
    });
    dbg("recherche EAN", ean, "-> HTTP", r.status, r.url);

    // Cas 1 : redirection vers la page produit .../p/<SKU>
    const m = r.url.match(/\/p\/(\d+)(?:[/?#]|$)/);
    if (m) return m[1];

    // Cas 2 : un seul SKU distinct dans le HTML
    const html = await r.text();
    const skus = new Set([...html.matchAll(/\/p\/(\d{5,})/g)].map(x => x[1]));
    let path = r.url;
    try {
      path = new URL(r.url).pathname.slice(0, 50);
    } catch (e) {}
    ctx.searchInfo = `HTTP ${r.status}, ${r.redirected ? "redirigé vers " + path : "sans redirection"}, ${skus.size} SKU dans le HTML`;
    return skus.size === 1 ? [...skus][0] : null;
  } finally {
    clearTimeout(t);
  }
}

function parseRexelApi(json, url) {
  const line = json && json.lines && json.lines[0];
  if (!line) return null;

  const prices = line.prices || [];
  const p = prices.find(x => x.priceLabel === "LINE_TOTAL_PRICE_NOVAT") || prices.find(x => x.priceLabel === "UNIT_LIST_PRICE");
  if (!p || !p.price || typeof p.price.amount !== "number") return null;

  let stockAgence = null,
    stockNational = null;
  for (const a of line.availabilities || []) {
    if (a.type !== "PICKUP_BRANCH_AVAILABILITY" || !a.quantity) continue;
    const n = a.quantity.available;
    if (/^\s*Dans\s+\d+\s*h/i.test(a.label || "")) stockAgence = (stockAgence || 0) + n;
    else stockNational = (stockNational || 0) + n;
  }

  return { price: Math.round(p.price.amount * 100) / 100, stockAgence, stockNational, url };
}

async function fetchRexelApi(ean, ctx) {
  await stateReady;
  if (!rexelAuth) {
    skip(ctx, "pas de jeton");
    return null;
  }
  if (rexelAuth.exp - 30000 < Date.now()) {
    skip(ctx, "jeton expiré", new Date(rexelAuth.exp).toLocaleTimeString());
    return null;
  }
  if (!rexelBodyTemplate) {
    skip(ctx, "corps non capté");
    return null;
  }

  let sku = skuCache.get(ean);
  if (!sku) {
    sku = (await findRexelSku(ean, ctx).catch(() => null)) || skuCache.get(ean);
    if (!sku) {
      skip(ctx, "SKU introuvable (" + (ctx.searchInfo || "?") + ")");
      return null;
    }
    dbg("SKU", ean, "->", sku);
    skuCache.set(ean, sku);
  }

  return rexelApiForSku(ean, sku, ctx);
}

async function rexelApiForSku(ean, sku, ctx) {
  await stateReady;
  if (!rexelAuth || rexelAuth.exp - 30000 < Date.now() || !rexelBodyTemplate) return null;

  const body = JSON.parse(JSON.stringify(rexelBodyTemplate));
  body.lines = [{ sku, quantity: { number: 1 } }];

  const ctrl = new AbortController();
  const t = setTimeout(() => ctrl.abort(), 8000);
  try {
    const r = await fetch(REXEL_API, {
      method: "POST",
      signal: ctrl.signal,
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        Authorization: "Bearer " + rexelAuth.token,
        "X-Banner": "frx",
        "x-client-name": "mfe-pdp",
        "Content-Language": "fr",
      },
      body: JSON.stringify(body),
    });

    dbg("priceandavailability HTTP", r.status);
    if (r.status === 401 || r.status === 403) {
      rexelAuth = null;
      skip(ctx, "API refuse (HTTP " + r.status + ")");
      return null;
    }
    if (!r.ok) {
      skip(ctx, "API HTTP " + r.status);
      return null;
    }

    const parsed = parseRexelApi(await r.json(), `https://www.rexel.fr/frx/search/?text=${ean}&maxProd=4`);
    if (!parsed) skip(ctx, "réponse inattendue");
    return parsed;
  } finally {
    clearTimeout(t);
  }
}

function fetchRexel(ean) {
  const cached = rexelCache.get(ean);
  if (cached && Date.now() - cached.time < REXEL_CACHE_TTL) {
    return Promise.resolve(cached.data);
  }
  if (rexelPending.has(ean)) return rexelPending.get(ean);

  const p = (async () => {
    // 1) API directe (rapide, sans onglet)
    const ctx = {};
    let data = await fetchRexelApi(ean, ctx).catch(e => {
      skip(ctx, "erreur API", String(e));
      return null;
    });
    if (data) {
      data.source = "api";
      dbg("prix via API", data.price);
    }

    // 2) Repli : onglet invisible (met aussi à jour le jeton capté)
    if (!data) {
      const job = rexelQueue.then(() => scrapeRexel(ean));
      rexelQueue = job.catch(() => {});
      data = await job;
      data.source = data.source || "onglet";
      data.apiReason = ctx.reason || "";
      dbg("résultat onglet", JSON.stringify(data));
    }

    // Seuls les résultats fiables sont mis en cache
    if (data.price != null || data.notfound) {
      rexelCache.set(ean, { time: Date.now(), data });
    }
    return data;
  })().finally(() => rexelPending.delete(ean));

  rexelPending.set(ean, p);
  return p;
}

/* =========================================================
   SONEPAR (onglet invisible)
   ---------------------------------------------------------
   Comme Rexel, Sonepar est un site qui charge le prix EN JAVASCRIPT après
   le chargement de la page (le HTML renvoyé par le serveur affiche toujours
   "Connectez-vous pour accéder au prix..." tant que ce script n'a pas
   tourné, connecté ou non) : une simple requête ne suffit donc pas ici,
   contrairement à Matériel-Elec. Il faut un onglet réel, avec les cookies
   de session, où on laisse le JavaScript s'exécuter avant de lire le prix.

   La recherche ( https://www.sonepar.fr/catalog/fr-fr/search/<terme> ) ne
   redirige jamais vers une fiche produit : elle affiche toujours une page
   de résultats, et pour un résultat unique le prix apparaît directement
   dans la carte du produit sur cette même page (pas besoin d'ouvrir la
   fiche). Structure observée (une fois hydratée par le JavaScript) :
     - lien vers la fiche      : a[href*="/catalog/fr-fr/products/"]
     - prix à l'unité/au mètre : [data-testid^="priceunit-"]  (présent
       seulement pour les produits vendus par lot/au mètre — c'est celui-là
       qu'il faut utiliser quand il existe, sinon le prix principal)
     - prix principal          : [data-testid^="main-price-display-"]
     - "Connectez-vous pour accéder au prix et commander" = pas encore de
       prix affiché (page pas encore chargée, ou vraiment pas connecté)

   Si "Réf./lien manuel" contient un lien (http...), il est utilisé tel
   quel comme adresse de l'onglet, à la place de reconstruire une recherche.
========================================================= */
function soneparSearchUrl(term) {
  if (/^https?:\/\//i.test(term)) return term;
  return `https://www.sonepar.fr/catalog/fr-fr/search/${encodeURIComponent(term)}`;
}

const SONEPAR_CACHE_TTL = 5 * 60 * 1000;
const SONEPAR_TIMEOUT = 10000;
const soneparCache = new Map(); // terme -> { time, data }
const soneparPending = new Map(); // terme -> Promise
const soneparTabs = new Set();
let soneparQueue = Promise.resolve();

// Allège les onglets Sonepar (images / médias / polices bloqués), comme pour Rexel
try {
  browser.webRequest.onBeforeRequest.addListener(
    details => ({ cancel: soneparTabs.has(details.tabId) }),
    {
      urls: ["https://*.sonepar.fr/*", "https://*.sonepar.com/*"],
      types: ["image", "imageset", "media", "font"],
    },
    ["blocking"]
  );
} catch (e) {
  console.error("webRequest Sonepar non enregistré:", e);
}

// Code exécuté DANS l'onglet Sonepar, après que le JavaScript de la page a tourné
function soneparPageScraper(preferUnit) {
  return new Promise(resolve => {
    const start = Date.now();

    const toNum = raw => {
      const m = (raw || "").replace(/\u00a0/g, " ").match(/(\d+(?:[ ]\d{3})*(?:[.,]\d+)?)\s*€/);
      return m ? m[1] : null;
    };

    // "ambigu" et "non trouvé" ne sont retenus que s'ils sont observés 2 fois de suite :
    // la page peut afficher un état transitoire (ex. produits recommandés déjà chargés
    // avant le vrai résultat de recherche) pendant les tout premiers instants.
    let ambiguousStreak = 0;
    let notfoundStreak = 0;

    const readPrice = () => {
      const unitEl = document.querySelector('[data-testid^="priceunit-"]');
      const mainEl = document.querySelector('[data-testid^="main-price-display-"]');
      const unitTxt = () => toNum(unitEl && unitEl.textContent);
      const mainTxt = () => toNum(mainEl && mainEl.textContent);
      // Par défaut : prix principal (unité de vente affichée, ex. le lot de 20).
      // Coché "prix à l'unité" : priceunit d'abord (prix ramené à 1 pièce quand vendu par lot).
      return preferUnit ? unitTxt() || mainTxt() : mainTxt() || unitTxt();
    };

    // Fiche produit ouverte directement (lien collé dans "Réf./lien manuel") : le prix affiché
    // est forcément celui de CE produit, pas besoin de vérifier l'absence d'ambiguïté (les liens
    // "produits associés" ailleurs sur la page ne concernent pas le produit affiché ici).
    const isProductPage = /\/catalog\/fr-fr\/products\//i.test(location.pathname);

    const tick = () => {
      const elapsed = Date.now() - start;
      const txt = document.body ? document.body.innerText : "";

      if (isProductPage) {
        const raw = readPrice();
        if (raw) return resolve({ price: raw, productUrl: location.href });
        if (elapsed > 4000 && /connectez-vous pour accéder au prix/i.test(txt)) return resolve({ disconnected: true });
        if (elapsed > SONEPAR_TIMEOUT - 1000) return resolve({ timeout: true });
        setTimeout(tick, 200);
        return;
      }

      const isNotfound = /(^|\s)0\s+produits?(\s|$)/i.test(txt) || /aucun résultat|aucun produit/i.test(txt);
      notfoundStreak = isNotfound ? notfoundStreak + 1 : 0;
      if (notfoundStreak >= 2) return resolve({ notfound: true });

      const links = new Set([...document.querySelectorAll('a[href*="/catalog/fr-fr/products/"]')].map(a => a.getAttribute("href")));
      const cm = txt.match(/(\d+)\s+produits?\b/i);
      const count = cm ? parseInt(cm[1], 10) : null;
      const isAmbiguous = (count && count > 1) || links.size > 1;
      ambiguousStreak = isAmbiguous ? ambiguousStreak + 1 : 0;
      if (ambiguousStreak >= 2) return resolve({ ambiguous: true, count: count || links.size });

      // On ne lit le prix que si on est CERTAIN qu'il n'y a qu'un seul produit sur la page :
      // chaque carte affiche son propre prix, donc sur une page à plusieurs résultats,
      // prendre "le premier prix trouvé" reviendrait à prendre celui du mauvais article.
      if (links.size === 1) {
        const raw = readPrice();
        if (raw) return resolve({ price: raw, productUrl: [...links][0] });
      }

      if (elapsed > 4000 && /connectez-vous pour accéder au prix/i.test(txt)) {
        // Le prix, chez Sonepar, est déjà présent dès le chargement de la page (contrairement
        // à Rexel) : un petit délai suffit pour laisser la page finir de s'afficher.
        return resolve({ disconnected: true });
      }
      if (elapsed > SONEPAR_TIMEOUT - 1000) return resolve({ timeout: true });
      setTimeout(tick, 200);
    };
    tick();
  });
}

function scrapeSonepar(term, preferUnit) {
  const url = soneparSearchUrl(term);

  return new Promise(resolve => {
    let tabId = null,
      finished = false,
      timer = null;

    const finish = data => {
      if (finished) return;
      finished = true;
      clearTimeout(timer);
      browser.tabs.onUpdated.removeListener(onUpdated);
      if (tabId !== null) {
        soneparTabs.delete(tabId);
        browser.tabs.remove(tabId).catch(() => {});
      }
      resolve({ url, ...data });
    };

    const onUpdated = (id, info, tab) => {
      if (id !== tabId || info.status !== "complete") return;
      if (!tab.url || !tab.url.startsWith("http")) return;

      browser.tabs
        .executeScript(tabId, {
          code: `(${soneparPageScraper.toString()})(${JSON.stringify(!!preferUnit)})`,
          runAt: "document_idle",
        })
        .then(res => {
          const d = res && res[0];
          if (!d) return finish({ price: null, debug: "réponse vide" });
          if (d.disconnected) return finish({ disconnected: true, price: null });
          if (d.notfound) return finish({ notfound: true, price: null });
          if (d.ambiguous) return finish({ ambiguous: true, count: d.count, price: null });
          if (d.timeout || !d.price) return finish({ price: null, debug: "prix introuvable après chargement (" + tab.url + ")" });

          const price = parseFloat(d.price.replace(/[\s\u00a0]/g, "").replace(",", "."));
          let productUrl = tab.url;
          try {
            if (d.productUrl) productUrl = new URL(d.productUrl, tab.url).href;
          } catch (e) {}
          finish({ price: isNaN(price) ? null : price, url: productUrl });
        })
        .catch(() => {
          /* page remplacée par une navigation : on attend la suivante */
        });
    };

    browser.tabs.onUpdated.addListener(onUpdated);
    timer = setTimeout(() => finish({ price: null, debug: "délai dépassé" }), SONEPAR_TIMEOUT);

    browser.tabs
      .create({ url: "about:blank", active: false })
      .then(tab => {
        tabId = tab.id;
        soneparTabs.add(tabId);
        return browser.tabs.update(tabId, { url });
      })
      .catch(() => finish({ price: null, debug: "tab-error" }));
  });
}

function fetchSonepar(term, preferUnit) {
  term = String(term || "").trim();
  const cacheKey = term + "|" + (preferUnit ? "u" : "p");
  const cached = soneparCache.get(cacheKey);
  if (cached && Date.now() - cached.time < SONEPAR_CACHE_TTL) return Promise.resolve(cached.data);
  if (soneparPending.has(cacheKey)) return soneparPending.get(cacheKey);

  const p = (async () => {
    const job = soneparQueue.then(() => scrapeSonepar(term, preferUnit));
    soneparQueue = job.catch(() => {});
    const data = await job;
    if (data.price != null || data.notfound) soneparCache.set(cacheKey, { time: Date.now(), data });
    return data;
  })().finally(() => soneparPending.delete(cacheKey));

  soneparPending.set(cacheKey, p);
  return p;
}

// ---------- EAN lus sur Sonepar quand DF artisan est fermé : gardés ici, enregistrés dès qu'il répond ----------
async function mettreEnAttente(ref, ean) {
  try {
    const st = await browser.storage.local.get("eanEnAttente");
    const l = st.eanEnAttente || {};
    l[ref] = ean;
    await browser.storage.local.set({ eanEnAttente: l });
  } catch (e) {
    /* (stockage indisponible) */
  }
}
let videEnCours = false;
async function viderAttente() {
  if (videEnCours) return;
  videEnCours = true;
  try {
    const st = await browser.storage.local.get("eanEnAttente");
    const l = st.eanEnAttente || {};
    if (!Object.keys(l).length) return;
    const res = await nativeCall({ cmd: "get_choices" });
    if (res.error) return; // (DF artisan toujours fermé : on réessaiera)
    const choix = res.choices || {};
    for (const [ref, ean] of Object.entries(l)) {
      const cur = choix[ref];
      if (cur && cur.ean !== ean) {
        cur.ean = ean;
        const r = await nativeCall({ cmd: "save_choice", ref, data: cur });
        if (r.error) continue;
        browser.runtime.sendMessage({ type: "choiceUpdated", ref, data: cur }).catch(() => {});
      }
      delete l[ref]; // (enregistré, déjà là, ou référence inconnue de la page de revue : rien à garder)
    }
    await browser.storage.local.set({ eanEnAttente: l });
  } catch (e) {
    /* (on réessaiera) */
  } finally {
    videEnCours = false;
  }
}
setTimeout(viderAttente, 5000);
setInterval(viderAttente, 120000);
