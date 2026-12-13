// Remplit un élément à partir d'un texte HTML (sans innerHTML : demandé par la validation de Mozilla)
function setHTML(el, html) {
  const t = el.tagName; // le contenu d'une ligne ou d'un tableau doit être lu dans un tableau
  const avant = t === "TR" ? "<table><tbody><tr>" : t === "TBODY" || t === "THEAD" || t === "TABLE" ? "<table><tbody>" : "";
  const doc = new DOMParser().parseFromString("<body>" + avant + (html || "") + "</body>", "text/html");
  const src = t === "TR" ? doc.querySelector("tr") : avant ? doc.querySelector("tbody") : doc.body;
  el.replaceChildren(...Array.from(src.childNodes));
}
(function () {
  "use strict";

  function getEAN() {
    // Sélecteur ciblé (rapide) au lieu de lire l'innerHTML de tous les éléments
    const el = document.querySelector('[class*="gtinValue"], [id*="gtinValue"], [data-testid*="gtinValue"]');
    if (el) {
      const m = (el.textContent || "").match(/\d{8,14}/);
      if (m) return m[0];
    }
    // Secours : une seule sérialisation de la page (au lieu de milliers)
    const m = document.body && document.body.innerHTML.match(/gtinValue[^>]*>(\d{8,14})/);
    return m ? m[1] : null;
  }

  function getManufacturerRef() {
    // Sur une fiche produit Sonepar, la référence fabricant est affichée dans un bouton
    // "Réf.fab <référence>" (il y a aussi un bouton "Réf. <code Sonepar>" à côté, à ignorer).
    const els = document.querySelectorAll('.product-references_buttonText__ivZBy, [class*="buttonText"][data-cs-capture]');
    for (const el of els) {
      const txt = (el.textContent || "").trim();
      const m = txt.match(/Réf\.\s*fab\.?\s*(.+)/i);
      if (m && m[1].trim()) return m[1].trim();
    }
    return null;
  }

  function makeBoxDraggable(box) {
    const handle = box.querySelector("#drag-handle");
    let offsetX = 0,
      offsetY = 0,
      isDown = false;

    handle.addEventListener("mousedown", e => {
      isDown = true;
      offsetX = e.clientX - box.offsetLeft;
      offsetY = e.clientY - box.offsetTop;
      document.body.style.userSelect = "none";
    });

    document.addEventListener("mouseup", () => {
      if (isDown) {
        localStorage.setItem("boxX", box.offsetLeft);
        localStorage.setItem("boxY", box.offsetTop);
      }
      isDown = false;
      document.body.style.userSelect = "auto";
    });

    document.addEventListener("mousemove", e => {
      if (!isDown) return;
      box.style.left = e.clientX - offsetX + "px";
      box.style.top = e.clientY - offsetY + "px";
      box.style.right = "auto";
    });
  }
  function makeBoxResizable(box) {
    const handle = box.querySelector("#resize-handle");
    let isResizing = false;

    handle.addEventListener("mousedown", e => {
      isResizing = true;
      e.preventDefault();
    });

    document.addEventListener("mousemove", e => {
      if (!isResizing) return;

      const newWidth = e.clientX - box.offsetLeft;
      const newHeight = e.clientY - box.offsetTop;

      if (newWidth > 200) box.style.width = newWidth + "px";
      if (newHeight > 100) box.style.height = newHeight + "px";
    });

    document.addEventListener("mouseup", () => {
      if (isResizing) {
        localStorage.setItem("boxW", parseInt(box.style.width));
        localStorage.setItem("boxH", parseInt(box.style.height));
      }
      isResizing = false;
    });
  }

  function createBox() {
    if (document.getElementById("comparateur-box")) return;

    const box = document.createElement("div");
    box.id = "comparateur-box";

    // Charger position et taille sauvegardées
    const savedX = localStorage.getItem("boxX");
    const savedY = localStorage.getItem("boxY");
    const savedW = localStorage.getItem("boxW");
    const savedH = localStorage.getItem("boxH");

    box.style.position = "absolute"; // <-- essentiel
    box.style.top = savedY ? savedY + "px" : "140px";
    box.style.left = savedX ? savedX + "px" : "auto";
    box.style.right = savedX ? "auto" : "20px";
    box.style.width = savedW ? savedW + "px" : "360px";
    box.style.height = savedH ? savedH + "px" : "auto";

    box.style.background = "white";
    box.style.border = "2px solid #1976d2";
    box.style.padding = "10px";
    box.style.fontFamily = "Arial, sans-serif";
    box.style.fontSize = "15px";
    box.style.zIndex = "10"; // <-- pour passer au-dessus de Sonepar
    box.style.boxShadow = "0 4px 10px rgba(0,0,0,0.2)";
    box.style.resize = "none";

    setHTML(
      box,
      `
        <div id="drag-handle" style="cursor:move; padding:5px; background:#1976d2; color:white;">
            <b>Comparaison fournisseurs</b>
        </div>

        <p id="ean-status" style="display:flex;justify-content:space-between;align-items:center;gap:6px;margin:0 0 8px 0">
            <span id="ean-status-text">Recherche EAN...</span>
            <span id="batifree-sync-icon" style="font-size:16px;line-height:1;cursor:default"></span>
        </p>

        <div id="me-block">
         
            <div id="me-line">Prix : <i>chargement...</i></div>
        </div>

        <hr>

        <div id="rexel-block">
           
            <div id="rexel-line">Prix : <i>chargement...</i></div>
        </div>

      

        <div id="links"></div>

        <div id="df-ajout-bloc" style="position:relative;margin-top:8px;padding-top:6px;border-top:1px solid #ddd">
            <label style="cursor:pointer;display:flex;gap:6px;align-items:center">
                <input type="checkbox" id="df-ajout"> <span id="df-ajout-texte">Ajouter au catalogue DF artisan</span>
            </label>
            <div id="df-ajout-bulle" style="display:none;position:absolute;left:0;right:0;top:100%;margin-top:6px;background:#fff;border:1px solid #1976d2;border-radius:6px;box-shadow:0 4px 12px rgba(0,0,0,.25);padding:8px;z-index:11;font-size:14px">
                <div style="font-weight:bold;margin-bottom:4px">Depuis quel fournisseur ?</div>
                <label style="display:block"><input type="radio" name="df-src" value="sonepar"> Sonepar <span class="df-px" data-src="sonepar"></span></label>
                <label style="display:block"><input type="radio" name="df-src" value="rexel"> Rexel <span class="df-px" data-src="rexel"></span></label>
                <label style="display:block"><input type="radio" name="df-src" value="materielelectrique"> Matériel-Elec <span class="df-px" data-src="materielelectrique"></span></label>
                <div style="margin-top:6px">Réf. <input id="df-ref" style="width:150px"></div>
                <div style="margin-top:4px"><input id="df-des" style="width:100%;box-sizing:border-box" placeholder="Désignation"></div>
                <div style="margin-top:6px;display:flex;gap:6px;justify-content:flex-end">
                    <button type="button" id="df-annuler">Annuler</button>
                    <button type="button" id="df-valider" style="font-weight:bold">Ajouter</button>
                </div>
                <div id="df-ajout-etat" style="margin-top:4px;font-size:13px"></div>
            </div>
        </div>

        <div id="resize-handle"
             style="width:15px;height:15px;position:absolute;right:0;bottom:0;cursor:se-resize;background:#1976d2;">
        </div>
    `
    );

    document.body.appendChild(box);
    brancherAjout();

    makeBoxDraggable(box);
    makeBoxResizable(box);
  }

  /* Case « Ajouter au catalogue DF artisan » : une petite bulle demande le fournisseur (Sonepar, Rexel,
   * Matériel-Elec), la référence fabricant et la désignation (lues sur la fiche) ; l'article est créé dans DF artisan
   * avec le prix de ce fournisseur et ce fournisseur coché dans la page de revue. */
  const prixConnus = {}; // (prix trouvés par l'encadré : Rexel, Matériel-Elec)
  let eanCourant = null;
  function getDesignation() {
    const t = document.querySelector("h1");
    return t ? (t.textContent || "").replace(/\s+/g, " ").trim() : "";
  }
  function majPrixBulle() {
    for (const el of document.querySelectorAll(".df-px")) {
      const p = prixConnus[el.dataset.src];
      el.textContent = p > 0 ? "— " + p.toFixed(2).replace(".", ",") + " € HT" : "(prix cherché à l'ajout)";
    }
  }
  function brancherAjout() {
    const caseAjout = document.getElementById("df-ajout"),
      bulle = document.getElementById("df-ajout-bulle"),
      etat = document.getElementById("df-ajout-etat");
    const fermer = () => {
      bulle.style.display = "none";
      caseAjout.checked = false;
    };
    caseAjout.addEventListener("change", () => {
      if (!caseAjout.checked) return fermer();
      document.getElementById("df-ref").value = getManufacturerRef() || "";
      document.getElementById("df-des").value = getDesignation();
      etat.textContent = "";
      majPrixBulle();
      bulle.style.display = "block";
    });
    document.getElementById("df-annuler").addEventListener("click", fermer);
    document.getElementById("df-valider").addEventListener("click", () => {
      const src = (bulle.querySelector("input[name=df-src]:checked") || {}).value;
      const ref = document.getElementById("df-ref").value.trim();
      if (!src) return (etat.textContent = "Choisissez le fournisseur.");
      if (!ref) return (etat.textContent = "Indiquez la référence fabricant.");
      etat.textContent = "Ajout en cours…";
      chrome.runtime.sendMessage(
        {
          type: "ajouterArticle",
          ref,
          designation: document.getElementById("df-des").value.trim(),
          ean: eanCourant,
          source: src,
          prix: prixConnus[src] || null,
          url: src === "sonepar" ? location.href : "",
        },
        res => {
          if (!res || res.error) {
            etat.style.color = "#b45309";
            etat.textContent = "⚠️ " + ((res && res.error) || "pas de réponse");
            return;
          }
          etat.style.color = "";
          bulle.style.display = "none";
          caseAjout.checked = true;
          caseAjout.disabled = true;
          const txt = document.getElementById("df-ajout-texte");
          if (res.exists) {
            txt.textContent = "Déjà au catalogue (" + res.ref + ")";
            txt.title = res.designation || "";
          } else {
            const a = res.article || {};
            txt.textContent =
              "✅ Ajouté au catalogue (" +
              a.ref +
              ")" +
              (a.prix_tarif > 0 ? " — " + a.prix_tarif.toFixed(2).replace(".", ",") + " €" : " — prix à chercher");
            txt.title = a.designation || "";
          }
        }
      );
    });
  }

  // Enregistre automatiquement l'EAN pour la référence fabricant affichée, si cette référence
  // a déjà une ligne dans le stockage de l'extension (donc déjà vue dans la page de revue —
  // pas d'appel au pont natif ni à Catalogue.mdb ici, juste le stockage de l'extension).
  // Le résultat est affiché sous forme d'une petite icône à droite de l'EAN (avec l'explication
  // en info-bulle) plutôt qu'un bloc de texte.
  function setSyncIcon(icon, title, color) {
    const el = document.getElementById("batifree-sync-icon");
    if (!el) return;
    el.textContent = icon;
    el.title = title || "";
    el.style.color = color || "";
  }

  function syncEANWithBatifree(ean, ref) {
    if (!ref) {
      setSyncIcon("", "");
      return;
    }

    chrome.runtime.sendMessage({ type: "soneparSyncEAN", ref, ean }, res => {
      if (!res) {
        setSyncIcon("", "");
        return;
      }
      if (res.status === "saved") {
        setSyncIcon("✅", `EAN enregistré pour ${ref} (DF artisan)`, "#1a7f37");
      } else if (res.status === "already_saved") {
        setSyncIcon("✅", `EAN déjà enregistré pour ${ref}`, "#1a7f37");
      } else if (res.status === "queued") {
        setSyncIcon("🕓", `DF artisan est fermé : EAN gardé pour ${ref}, enregistré dès que DF artisan sera lancé`, "#2563eb");
      } else if (res.status === "unknown_ref") {
        setSyncIcon("❔", `Réf. fab. ${ref} — pas encore vue dans la page de revue`, "#888");
      } else if (res.status === "error") {
        setSyncIcon("⚠️", `Erreur de synchro DF artisan : ${res.error || "inconnue"}`, "#b45309");
      } else {
        setSyncIcon("", "");
      }
    });
  }

  function updateBox(ean) {
    console.log("🔍 updateBox EAN =", ean);

    const status = document.getElementById("ean-status-text");

    status.textContent = "EAN : " + ean;
    eanCourant = ean;
    for (const k of Object.keys(prixConnus)) delete prixConnus[k];
    {
      // (autre produit sur la même page : la case d'ajout repart à zéro)
      const c = document.getElementById("df-ajout"),
        t = document.getElementById("df-ajout-texte");
      if (c) {
        c.checked = false;
        c.disabled = false;
        document.getElementById("df-ajout-bulle").style.display = "none";
        t.textContent = "Ajouter au catalogue DF artisan";
        t.title = "";
      }
    }
    setSyncIcon("", ""); // remis à zéro le temps de retrouver la réf. fabricant
    // La référence fabricant peut s'afficher un peu après l'EAN (chargement asynchrone) :
    // on réessaie quelques fois avant d'abandonner.
    (function waitForRef(attemptsLeft) {
      const ref = getManufacturerRef();
      if (ref || attemptsLeft <= 0) {
        syncEANWithBatifree(ean, ref);
        return;
      }
      setTimeout(() => waitForRef(attemptsLeft - 1), 400);
    })(8);

    // ME
    chrome.runtime.sendMessage({ type: "fetchME", ean }, data => {
      const line = document.getElementById("me-line");
      const nme = data && parseFloat(String(data.price == null ? "" : data.price).replace(",", "."));
      if (nme > 0) prixConnus.materielelectrique = nme;

      let stockColor = "black";
      let stockText = "Stock inconnu";

      if (data.status === "Rupture temporaire") {
        stockColor = "orange";
        stockText = "Rupture temporaire";
      } else if (data.status === "A commander") {
        stockColor = "orange";
        stockText = "A commander";
      } else if (data.status === "Rupture") {
        stockColor = "red";
        stockText = "0 en stock";
      } else if (data.status === "Non géré en stock") {
        stockColor = "black";
        stockText = "Non géré en stock";
      } else if (data.status === "En stock") {
        if (data.stock !== null) {
          stockColor = "green";
          stockText = `${data.stock} ${data.unit ?? ""} en stock`;
        } else {
          stockColor = "green";
          stockText = "En stock";
        }
      }

      setHTML(
        line,
        `
        <b>MaterielElec :</b>
        <a href="${data.url}" target="_blank"><b>${data.price}</b></a>
        &nbsp; | &nbsp;
        <span style="color:${stockColor};font-weight:bold">${stockText}</span>
    `
      );
    });

    /* -------------------------
   REXEL
--------------------------*/
    chrome.runtime.sendMessage({ type: "fetchRexel", ean }, data => {
      const line = document.getElementById("rexel-line");
      if (!data) {
        setHTML(line, `<b>Rexel :</b> <span>Erreur</span>`);
        return;
      }
      if (data.disconnected) {
        setHTML(
          line,
          `
        <b>Rexel :</b>
        <a href="${data.url}" target="_blank"
           style="font-weight:bold;text-decoration:underline;">
           Déconnecté
        </a>
    `
        );
        return;
      }
      if (data.notfound) {
        setHTML(
          line,
          `
        <b>Rexel :</b>
        <span style="font-weight:bold">Article non trouvé</span>
    `
        );
        return;
      }

      if (!data || !data.price) {
        setHTML(
          line,
          `<b>Rexel :</b> <span>Prix non trouvé${data && data.debug ? " (" + data.debug + ")" : ""}${data && data.apiReason ? " — " + data.apiReason : ""}</span>`
        );
        return;
      }

      prixConnus.rexel = data.price;
      const agence = data.stockAgence ?? 0;
      const national = data.stockNational ?? 0;
      const total = agence + national;

      let stockColor = "black";
      let stockText = "Stock inconnu";

      if (total > 0) {
        stockColor = "green";
        stockText = `${total} en stock`;
      } else if (total === 0) {
        stockColor = "red";
        stockText = "Rupture";
      }

      setHTML(
        line,
        `
        <b>Rexel :</b>
        <a href="${data.url}" target="_blank">
            <b>${data.price.toFixed(2).replace(".", ",")} € HT</b>
        </a>
        &nbsp; | &nbsp;
        <span style="color:${stockColor};font-weight:bold">${stockText}</span>
    `
      );
    });
  }

  function watchEAN() {
    let lastEAN = null;

    setInterval(() => {
      if (document.hidden) return; // pas de travail si l'onglet est en arrière-plan
      const ean = getEAN();
      if (ean && ean !== lastEAN) {
        lastEAN = ean;
        updateBox(ean);
      }
    }, 1000);
  }

  createBox();
  watchEAN();
})();
