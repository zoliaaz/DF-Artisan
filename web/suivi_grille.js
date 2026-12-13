"use strict";
/* =====================================================================
   Grille façon Excel (suivi des factures) : sélection, saisie directe, listes, copier-coller,
   annuler / rétablir, recherche, raccourcis d'Excel. Remplace le tableau « tksheet » de l'ancien logiciel.

   colonnes : [{ cle, titre, largeur, type: "texte" | "num" | "date" | "ro", liste: [..] | () => [..],
                 fixe: true (liste fermée : la 1re lettre suffit), droite: true }]
   options  : { index: true (n° de ligne) | [libellés], surModif(changes), surSelection(), menu(r, c, ev),
                dblclic(r, c, ev) -> true si traité, style(r, c) -> {bg, fg, note, gras}, lectureSeule(r, c),
                largeurs(liste) (largeurs changées), entete(c, ev) (clic sur un titre), lignesVides: n }
   ===================================================================== */
class Grille {
  constructor(colonnes, options) {
    this.cols = colonnes;
    this.o = options || {};
    this.data = [];
    this.r = 0;
    this.c = 0;
    this.ar = 0;
    this.ac = 0; // case active, coin de départ de la sélection
    this.extra = []; // plages ajoutées par Ctrl+clic
    this.annuler = [];
    this.refaire = [];
    this.edition = null;
    this.el = h("div", { class: "tableur", tabindex: "0" });
    this.table = h("table", { class: "grille-table" });
    this.colgroup = h("colgroup");
    this.thead = h("thead");
    this.tbody = h("tbody");
    this.table.append(this.colgroup, this.thead, this.tbody);
    this.el.append(this.table);
    this._entetes();
    this._evenements();
  }

  /* ---------------- données ---------------- */
  charger(lignes, garderHistorique) {
    this.data = lignes.map(l => l.map(v => (v === null || v === undefined ? "" : String(v))));
    // rechargement après une saisie (même tableau) : on garde Annuler / Rétablir (lignes retrouvées par leur id)
    if (!garderHistorique) {
      this.annuler = [];
      this.refaire = [];
    }
    this.r = Math.min(this.r, Math.max(this.data.length - 1, 0));
    this.ar = this.r;
    this.ac = this.c;
    this.extra = [];
    this._corps();
  }
  valeur(r, c) {
    return (this.data[r] || [])[c] ?? "";
  }
  ligne(r) {
    return this.data[r];
  }
  majLigne(r, valeurs) {
    this.data[r] = valeurs.map(v => (v === null || v === undefined ? "" : String(v)));
    const tr = this.tbody.children[r];
    if (tr) tr.replaceWith(this._tr(r));
    this._montrerSelection();
  }
  ajouterLignes(n) {
    for (let i = 0; i < n; i++) {
      this.data.push(this.cols.map(() => ""));
      this.tbody.append(this._tr(this.data.length - 1));
    }
  }
  redessiner() {
    this._corps();
  }

  _entetes() {
    this.colgroup.innerHTML = "";
    this.thead.innerHTML = "";
    const tr = h("tr");
    if (this.o.index) {
      this.colgroup.append(h("col", { style: `width:${this.o.largeurIndex || 38}px` }));
      tr.append(h("th", { class: "g-coin" }));
    }
    this.cols.forEach((col, c) => {
      this.colgroup.append(h("col", { style: `width:${col.largeur || 90}px` }));
      const poignee = h("span", { class: "g-poignee", title: "Glisser pour élargir · double-clic : largeur automatique" });
      const th = h("th", { title: col.aide || col.titre }, h("span", { class: "g-titre" }, col.titre), poignee);
      poignee.addEventListener("mousedown", e => this._redim(e, c));
      poignee.addEventListener("dblclick", e => {
        e.stopPropagation();
        this._largeurAuto(c);
      });
      th.addEventListener("click", e => {
        if (!e.target.classList.contains("g-poignee") && this.o.entete) this.o.entete(c, e);
        else if (!e.target.classList.contains("g-poignee")) this._selColonne(c, e);
      });
      tr.append(th);
    });
    this.thead.append(tr);
    this._largeurTable();
  }
  _largeurTable() {
    this.table.style.width = this.cols.reduce((t, c) => t + (c.largeur || 90), 0) + (this.o.index ? this.o.largeurIndex || 38 : 0) + "px";
  }
  /** largeur d'une colonne fixée à la main (menu du titre) */
  largeurColonne(c, w) {
    this.cols[c].largeur = Math.max(28, Math.min(800, Math.round(w)));
    this.colgroup.children[c + (this.o.index ? 1 : 0)].style.width = this.cols[c].largeur + "px";
    this._largeurTable();
    if (this.o.largeurs) this.o.largeurs(this.largeurs());
  }
  menuColonne(c) {
    return [
      {
        libelle: "Largeur de la colonne…",
        action: () => {
          const v = prompt(`Largeur de « ${this.cols[c].titre} » (en pixels) :`, this.cols[c].largeur || 90);
          const n = Number(String(v || "").replace(",", "."));
          if (n > 0) this.largeurColonne(c, n);
        },
      },
      { libelle: "Largeur automatique (selon le contenu)", action: () => this._largeurAuto(c) },
      { libelle: "Élargir de 20 px", garder: true, action: () => this.largeurColonne(c, (this.cols[c].largeur || 90) + 20) },
      { libelle: "Rétrécir de 20 px", garder: true, action: () => this.largeurColonne(c, (this.cols[c].largeur || 90) - 20) },
    ];
  }
  titre(c, texte) {
    const s = this.thead.querySelectorAll(".g-titre")[c];
    if (s) s.textContent = texte;
  }
  largeurs() {
    return this.cols.map(c => c.largeur || 90);
  }
  zoom() {
    return parseFloat(getComputedStyle(this.el).zoom) || 1;
  }
  fixerLargeurs(l) {
    if (!Array.isArray(l)) return;
    l.forEach((w, i) => {
      if (this.cols[i] && w) this.cols[i].largeur = Number(w);
    });
    const cs = [...this.colgroup.children].slice(this.o.index ? 1 : 0);
    cs.forEach((col, i) => {
      col.style.width = this.cols[i].largeur + "px";
    });
    this._largeurTable();
  }
  _redim(e, c) {
    e.preventDefault();
    e.stopPropagation();
    const x0 = e.clientX,
      w0 = this.cols[c].largeur || 90;
    const col = this.colgroup.children[c + (this.o.index ? 1 : 0)];
    const z = this.zoom(),
      bouger = ev => {
        this.cols[c].largeur = Math.max(28, Math.round(w0 + (ev.clientX - x0) / z));
        col.style.width = this.cols[c].largeur + "px";
        this._largeurTable();
      };
    const lacher = () => {
      document.removeEventListener("mousemove", bouger);
      document.removeEventListener("mouseup", lacher);
      if (this.o.largeurs) this.o.largeurs(this.largeurs());
    };
    document.addEventListener("mousemove", bouger);
    document.addEventListener("mouseup", lacher);
  }
  _largeurAuto(c) {
    const mesure = h("span", { class: "g-mesure" });
    this.el.append(mesure);
    let w = 40;
    for (let r = 0; r < this.data.length; r++) {
      mesure.textContent = this.valeur(r, c);
      w = Math.max(w, mesure.offsetWidth + 14);
    }
    mesure.textContent = this.cols[c].titre;
    w = Math.max(w, Math.min(mesure.offsetWidth + 14, 160));
    mesure.remove();
    this.cols[c].largeur = Math.min(w, 600);
    this.colgroup.children[c + (this.o.index ? 1 : 0)].style.width = this.cols[c].largeur + "px";
    this._largeurTable();
    if (this.o.largeurs) this.o.largeurs(this.largeurs());
  }

  _corps() {
    const frag = document.createDocumentFragment();
    for (let r = 0; r < this.data.length; r++) frag.append(this._tr(r));
    this.tbody.innerHTML = "";
    this.tbody.append(frag);
    this._montrerSelection();
  }
  _tr(r) {
    const tr = h("tr", { class: r % 2 ? "g-alt" : "" });
    if (this.o.index) {
      const lib = Array.isArray(this.o.index) ? (this.o.index[r] ?? "") : String(r + 1);
      tr.append(h("th", { class: "g-index", title: lib }, lib));
    }
    for (let c = 0; c < this.cols.length; c++) {
      const col = this.cols[c];
      const ro = col.type === "ro" || (this.o.lectureSeule && this.o.lectureSeule(r, c));
      const td = h(
        "td",
        { class: (col.droite || col.type === "num" ? "g-d" : "") + (ro ? " g-ro" : "") + (col.liste && !ro ? " g-dd" : "") },
        this.valeur(r, c)
      );
      const st = this.o.style ? this.o.style(r, c) : null;
      if (st) {
        if (st.bg) td.style.background = st.bg;
        if (st.fg) td.style.color = st.fg;
        if (st.gras) td.style.fontWeight = "700";
        if (st.note) {
          td.classList.add("g-note");
          td.dataset.note = st.note;
        }
        if (st.centre) td.style.textAlign = "center";
        if (st.italique) td.style.fontStyle = "italic";
      }
      // commentaire de la case (comme Excel) : petit triangle rouge, texte au survol
      const com = this.o.commentaires && this.o.commentaires.lire(r, c);
      if (com) {
        td.classList.add("g-note", "g-commentaire");
        td.dataset.note = com + (td.dataset.note ? "\n\n" + td.dataset.note : "");
      }
      tr.append(td);
    }
    return tr;
  }
  _td(r, c) {
    const tr = this.tbody.children[r];
    return tr ? tr.children[c + (this.o.index ? 1 : 0)] : null;
  }

  /* ---------------- sélection ---------------- */
  plage() {
    return { r1: Math.min(this.r, this.ar), r2: Math.max(this.r, this.ar), c1: Math.min(this.c, this.ac), c2: Math.max(this.c, this.ac) };
  }
  plages() {
    return [this.plage(), ...this.extra];
  }
  cases() {
    const vu = new Set(),
      out = [];
    for (const p of this.plages())
      for (let r = p.r1; r <= p.r2; r++)
        for (let c = p.c1; c <= p.c2; c++) {
          const k = r + ":" + c;
          if (!vu.has(k)) {
            vu.add(k);
            out.push([r, c]);
          }
        }
    return out;
  }
  lignesChoisies() {
    return [...new Set(this.cases().map(x => x[0]))].sort((a, b) => a - b);
  }
  choisir(r, c, etendre, ajouter) {
    r = Math.max(0, Math.min(r, this.data.length - 1));
    c = Math.max(0, Math.min(c, this.cols.length - 1));
    if (ajouter) {
      this.extra.push(this.plage());
      this.ar = r;
      this.ac = c;
    } else if (!etendre) {
      this.ar = r;
      this.ac = c;
      this.extra = [];
    }
    this.r = r;
    this.c = c;
    this._montrerSelection();
    this.voir(r, c);
    if (this.o.surSelection) this.o.surSelection();
  }
  _selColonne(c, e) {
    this.ar = 0;
    this.ac = c;
    this.r = this.data.length - 1;
    this.c = c;
    if (!e.ctrlKey) this.extra = [];
    this._montrerSelection();
    if (this.o.surSelection) this.o.surSelection();
    this.el.focus({ preventScroll: true });
  }
  _montrerSelection() {
    this.tbody.querySelectorAll(".g-sel, .g-actif").forEach(x => x.classList.remove("g-sel", "g-actif"));
    this.tbody.querySelectorAll("tr.g-ligne-sel").forEach(x => x.classList.remove("g-ligne-sel"));
    for (const p of this.plages())
      for (let r = p.r1; r <= p.r2; r++) {
        for (let c = p.c1; c <= p.c2; c++) {
          const td = this._td(r, c);
          if (td) td.classList.add("g-sel");
        }
      }
    const td = this._td(this.r, this.c);
    if (td) td.classList.add("g-actif");
    if (this.o.surlignerLigne) {
      const tr = this.tbody.children[this.r];
      if (tr) tr.classList.add("g-ligne-sel");
    }
  }
  voir(r, c) {
    const td = this._td(r, c);
    if (!td) return;
    const boite = this.o.defilement || this.el;
    const t = td.offsetTop,
      b = t + td.offsetHeight,
      hEntete = this.thead.offsetHeight;
    if (t - hEntete < boite.scrollTop) boite.scrollTop = t - hEntete;
    else if (b > boite.scrollTop + boite.clientHeight - 2) boite.scrollTop = b - boite.clientHeight + 2;
    const l = td.offsetLeft,
      rr = l + td.offsetWidth;
    const gauche = this.o.index ? this.o.largeurIndex || 38 : 0;
    if (l - gauche < boite.scrollLeft) boite.scrollLeft = l - gauche;
    else if (rr > boite.scrollLeft + boite.clientWidth) boite.scrollLeft = rr - boite.clientWidth;
  }
  stats() {
    const cs = this.cases();
    if (cs.length < 2) return "";
    let nb = 0;
    const nums = [];
    for (const [r, c] of cs) {
      const v = String(this.valeur(r, c)).replace(/[▲▼]/g, "").trim();
      if (!v) continue;
      nb++;
      if (this.cols[c].type === "num" || this.cols[c].somme) {
        const n = lireNombreFr(v);
        if (n !== null) nums.push(n);
      }
    }
    let t = `Nombre : ${nb}`;
    if (nums.length)
      t = `Moyenne : ${montantFr(nums.reduce((a, b) => a + b, 0) / nums.length)}     ${t}     Somme : ${montantFr(nums.reduce((a, b) => a + b, 0))}`;
    return t;
  }

  /* ---------------- saisie ---------------- */
  modifiable(r, c) {
    return this.cols[c].type !== "ro" && !(this.o.lectureSeule && this.o.lectureSeule(r, c));
  }
  ouvrir(texte, garder) {
    const r = this.r,
      c = this.c;
    if (!this.modifiable(r, c)) return;
    const td = this._td(r, c);
    if (!td) return;
    this.fermer(true);
    const col = this.cols[c];
    const inp = h("input", { type: "text", class: "g-editeur" + (col.type === "num" ? " g-d" : "") });
    inp.value = garder ? this.valeur(r, c) : (texte ?? "");
    const boite = this.el;
    const rb = td.getBoundingClientRect(),
      rg = boite.getBoundingClientRect(),
      z = this.zoom();
    Object.assign(inp.style, {
      left: (rb.left - rg.left) / z + boite.scrollLeft + "px",
      top: (rb.top - rg.top) / z + boite.scrollTop + "px",
      width: Math.max(rb.width / z, 60) + "px",
      height: rb.height / z + "px",
    });
    boite.append(inp);
    this.edition = { r, c, inp, garder: !!garder, liste: null, choix: -1 };
    inp.focus();
    if (garder) inp.setSelectionRange(inp.value.length, inp.value.length);
    if (col.liste) {
      if (!garder && texte)
        setTimeout(() => {
          if (this.edition && this.edition.inp === inp) {
            completer();
            this._liste();
          }
        }, 0);
      else this._liste();
    }
    // comme Excel : le début tapé est complété avec le premier nom connu (Entrée ou Tab pour le garder)
    const completer = () => {
      if (col.fixe || inp.selectionStart !== inp.value.length) return;
      const q = sansAccents(inp.value).toLowerCase();
      const t = q && this._valeursListe(c).find(v => sansAccents(v).toLowerCase().startsWith(q));
      if (t && t.length > inp.value.length) {
        const n = inp.value.length;
        inp.value = inp.value + t.slice(n);
        inp.setSelectionRange(n, inp.value.length);
      }
    };
    inp.addEventListener("input", e => {
      if (this.edition) this.edition.tape = true;
      if (!col.liste) return;
      if (e.inputType && e.inputType.startsWith("insert")) completer();
      this._liste();
    });
    inp.addEventListener("keydown", e => this._toucheEditeur(e));
    inp.addEventListener("blur", () =>
      setTimeout(() => {
        if (this.edition && this.edition.inp === inp && document.activeElement !== inp) this.fermer(true);
      }, 120)
    );
  }
  _valeursListe(c) {
    const l = this.cols[c].liste;
    return (typeof l === "function" ? l() : l) || [];
  }
  _liste() {
    const ed = this.edition;
    if (!ed) return;
    const i = ed.inp,
      tape =
        ed.garder && !ed.tape
          ? ""
          : i.selectionEnd === i.value.length && i.selectionStart < i.selectionEnd
            ? i.value.slice(0, i.selectionStart)
            : i.value;
    const q = sansAccents(tape).toLowerCase();
    let vals = this._valeursListe(ed.c);
    if (q && !this.cols[ed.c].fixe)
      vals = vals
        .filter(v => sansAccents(v).toLowerCase().includes(q))
        .sort((a, b) => sansAccents(b).toLowerCase().startsWith(q) - sansAccents(a).toLowerCase().startsWith(q));
    if (ed.liste) ed.liste.remove();
    if (!vals.length) {
      ed.liste = null;
      return;
    }
    const l = h("div", { class: "g-liste" });
    vals.slice(0, 200).forEach((v, i) =>
      l.append(
        h(
          "div",
          {
            class: "g-item",
            onmousedown: e => {
              e.preventDefault();
              ed.inp.value = v;
              this.fermer(true);
            },
          },
          v || " "
        )
      )
    );
    // liste posée sur la page (pas dans le tableau) : jamais coupée en bas du tableau
    const ri = ed.inp.getBoundingClientRect();
    l.style.position = "fixed";
    l.style.left = ri.left + "px";
    l.style.minWidth = ri.width + "px";
    document.body.append(l);
    const hl = Math.min(l.offsetHeight, 240);
    l.style.top = (ri.bottom + hl > window.innerHeight - 4 && ri.top - hl > 4 ? ri.top - hl : ri.bottom) + "px";
    ed.liste = l;
    ed.choix = -1;
    ed.vals = vals.slice(0, 200);
    if (ed.garder && !ed.tape) {
      const k = ed.vals.indexOf(i.value);
      if (k >= 0) {
        ed.choix = k;
        l.children[k].classList.add("sel");
        l.children[k].scrollIntoView({ block: "nearest" });
      }
    }
  }
  _toucheEditeur(e) {
    const ed = this.edition;
    if (!ed) return;
    e.stopPropagation();
    if (e.code === "NumpadDecimal") {
      // comme Excel : le point du pavé numérique écrit une virgule
      e.preventDefault();
      const i = ed.inp,
        a = i.selectionStart,
        b = i.selectionEnd;
      i.value = i.value.slice(0, a) + "," + i.value.slice(b);
      i.setSelectionRange(a + 1, a + 1);
      i.dispatchEvent(new Event("input"));
      return;
    }
    if (
      ed.liste &&
      (e.key === "ArrowDown" || e.key === "ArrowUp") &&
      (ed.choix >= 0 || (e.key === "ArrowDown" && (ed.garder || e.altKey || !ed.inp.value)))
    ) {
      e.preventDefault();
      ed.choix = Math.max(0, Math.min(ed.choix + (e.key === "ArrowDown" ? 1 : -1), ed.vals.length - 1));
      [...ed.liste.children].forEach((x, i) => x.classList.toggle("sel", i === ed.choix));
      ed.liste.children[ed.choix].scrollIntoView({ block: "nearest" });
      return;
    }
    const fin = (dr, dc) => {
      e.preventDefault();
      if (ed.liste && ed.choix >= 0) ed.inp.value = ed.vals[ed.choix];
      this.fermer(true);
      this.choisir(this.r + dr, this.c + dc);
      this.el.focus({ preventScroll: true });
    };
    if (e.key === "Enter") return fin(e.shiftKey ? -1 : 1, 0);
    if (e.key === "Tab") return fin(0, e.shiftKey ? -1 : 1);
    if (e.key === "Escape") {
      e.preventDefault();
      this.fermer(false);
      this.el.focus({ preventScroll: true });
      return;
    }
    // après avoir tapé (sans F2), les flèches valident et passent à la case voisine
    if (!ed.garder && !ed.liste) {
      const fl = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[e.key];
      if (fl && !e.shiftKey) return fin(fl[0], fl[1]);
    }
    if (!ed.garder && ed.liste && (e.key === "ArrowLeft" || e.key === "ArrowRight") && !e.shiftKey)
      return fin(0, e.key === "ArrowLeft" ? -1 : 1);
  }
  fermer(valider) {
    const ed = this.edition;
    if (!ed) return;
    this.edition = null;
    if (ed.liste) ed.liste.remove();
    ed.inp.remove();
    if (!valider) return;
    let v = ed.inp.value;
    const col = this.cols[ed.c];
    if (col.fixe && v) {
      const l = this._valeursListe(ed.c);
      const t = l.find(x => sansAccents(x).toLowerCase().startsWith(sansAccents(v).toLowerCase()));
      if (t !== undefined) v = t;
    }
    if (v === this.valeur(ed.r, ed.c)) return;
    this.appliquer([{ r: ed.r, c: ed.c, nouveau: v }]);
  }
  /** change des cases (avec annulation) puis prévient : changes = [{r, c, nouveau}] */
  appliquer(changes, pile) {
    const faits = [];
    for (const ch of changes) {
      if (ch.r >= this.data.length) this.ajouterLignes(ch.r - this.data.length + 1);
      if (!this.modifiable(ch.r, ch.c)) continue;
      const ancien = this.valeur(ch.r, ch.c);
      if (ancien === ch.nouveau) continue;
      this.data[ch.r][ch.c] = ch.nouveau;
      const td = this._td(ch.r, ch.c);
      if (td) td.textContent = ch.nouveau;
      faits.push({ r: ch.r, c: ch.c, ancien, nouveau: ch.nouveau, id: this.o.idLigne ? this.o.idLigne(ch.r) : undefined });
    }
    if (!faits.length) return;
    if (pile !== "aucune") {
      (pile === "refaire" ? this.refaire : this.annuler).push(faits);
      if (!pile) this.refaire = [];
      if (this.annuler.length > 60) this.annuler.shift();
    }
    if (this.o.surModif) this.o.surModif(faits);
  }
  defaire(sens) {
    const src = sens > 0 ? this.refaire : this.annuler,
      dst = sens > 0 ? this.annuler : this.refaire;
    const lot = src.pop();
    if (!lot) return;
    const ligne = x => (x.id !== undefined && x.id !== null && this.o.ligneDe ? this.o.ligneDe(x.id) : x.r);
    const inv = lot
      .map(x => ({ r: ligne(x), c: x.c, nouveau: sens > 0 ? x.nouveau : x.ancien, id: x.id }))
      .filter(x => x.r >= 0 && x.r < this.data.length);
    const faits = [];
    for (const ch of inv) {
      const ancien = this.valeur(ch.r, ch.c);
      this.data[ch.r][ch.c] = ch.nouveau;
      const td = this._td(ch.r, ch.c);
      if (td) td.textContent = ch.nouveau;
      faits.push({ r: ch.r, c: ch.c, ancien, nouveau: ch.nouveau, id: ch.id });
    }
    dst.push(lot);
    if (faits.length) {
      this.choisir(faits[0].r, faits[0].c);
      if (this.o.surModif) this.o.surModif(faits);
    }
  }

  /* ---------------- clavier, souris ---------------- */
  _evenements() {
    let glisse = false;
    this.el.addEventListener("mousedown", e => {
      const td = e.target.closest("td");
      const thI = e.target.closest("th.g-index");
      if (e.target.closest(".g-editeur, .g-liste")) return;
      if (thI) {
        const r = [...this.tbody.children].indexOf(thI.parentElement);
        if (r >= 0) {
          this.fermer(true);
          this.ar = r;
          this.ac = 0;
          this.r = r;
          this.c = this.cols.length - 1;
          if (!e.ctrlKey) this.extra = [];
          this._montrerSelection();
          if (this.o.surSelection) this.o.surSelection();
        }
        this.el.focus({ preventScroll: true });
        e.preventDefault();
        return;
      }
      if (!td) return;
      const tr = td.parentElement;
      const r = [...this.tbody.children].indexOf(tr);
      const c = [...tr.children].indexOf(td) - (this.o.index ? 1 : 0);
      if (r < 0 || c < 0) return;
      if (e.button === 0 && td.classList.contains("g-dd") && !e.shiftKey && !e.ctrlKey) {
        const rb = td.getBoundingClientRect();
        if (e.clientX > rb.right - 16 * this.zoom()) {
          e.preventDefault();
          this.fermer(true);
          this.choisir(r, c);
          this.ouvrir("", true);
          return;
        }
      }
      if (e.button === 2) {
        const dedans = this.cases().some(([a, b]) => a === r && b === c);
        if (!dedans) this.choisir(r, c);
        return;
      }
      this.fermer(true);
      this.choisir(r, c, e.shiftKey, e.ctrlKey || e.metaKey);
      glisse = true;
      e.preventDefault();
      this.el.focus({ preventScroll: true });
    });
    this.el.addEventListener("mouseover", e => {
      if (!glisse) return;
      const td = e.target.closest("td");
      if (!td) return;
      const tr = td.parentElement;
      const r = [...this.tbody.children].indexOf(tr);
      const c = [...tr.children].indexOf(td) - (this.o.index ? 1 : 0);
      if (r >= 0 && c >= 0 && (r !== this.r || c !== this.c)) {
        this.r = r;
        this.c = c;
        this._montrerSelection();
        if (this.o.surSelection) this.o.surSelection();
      }
    });
    document.addEventListener("mouseup", () => {
      glisse = false;
    });
    this.el.addEventListener("dblclick", e => {
      const td = e.target.closest("td");
      if (!td || e.target.closest(".g-editeur")) return;
      if (this.o.dblclic && this.o.dblclic(this.r, this.c, e)) return;
      this.ouvrir("", true);
    });
    this.el.addEventListener("contextmenu", e => {
      if (!e.target.closest("td, th")) {
        e.preventDefault();
        this._menuClavier();
        return;
      } // (touche Menu : pas de case visée)
      const thE = e.target.closest("thead th");
      if (thE) {
        const c = [...thE.parentElement.children].indexOf(thE) - (this.o.index ? 1 : 0);
        if (c >= 0) {
          e.preventDefault();
          if (this.o.menuEntete) this.o.menuEntete(c, e);
          else ouvrirMenuContextuel(e.clientX, e.clientY, this.menuColonne(c));
        }
        return;
      }
      if (!this.o.menu) return;
      const td = e.target.closest("td, th.g-index");
      if (!td) return;
      e.preventDefault();
      this.o.menu(this.r, this.c, e);
    });
    this.el.addEventListener("keydown", e => this._touche(e));
    this.el.addEventListener("copy", e => {
      if (this.edition) return;
      e.preventDefault();
      e.clipboardData.setData("text/plain", this._tsv());
    });
    this.el.addEventListener("cut", e => {
      if (this.edition) return;
      e.preventDefault();
      e.clipboardData.setData("text/plain", this._tsv());
      this._effacer();
    });
    this.el.addEventListener("paste", e => {
      if (this.edition) return;
      e.preventDefault();
      this._coller(e.clipboardData.getData("text/plain"));
    });
    // note (case jaune) : explication au survol
    this.el.addEventListener("mouseover", e => {
      const td = e.target.closest("td.g-note");
      if (td) td.title = td.dataset.note;
    });
  }
  _tsv() {
    const p = this.plage();
    const lignes = [];
    for (let r = p.r1; r <= p.r2; r++) {
      const l = [];
      for (let c = p.c1; c <= p.c2; c++) l.push(this.valeur(r, c));
      lignes.push(l.join("\t"));
    }
    return lignes.join("\r\n");
  }
  _coller(texte) {
    if (!texte) return;
    const lignes = texte
      .replace(/\r/g, "")
      .replace(/\n$/, "")
      .split("\n")
      .map(l => l.split("\t"));
    const p = this.plage();
    const changes = [];
    // une seule valeur copiée : collée dans toute la sélection
    if (lignes.length === 1 && lignes[0].length === 1) {
      for (const [r, c] of this.cases()) changes.push({ r, c, nouveau: lignes[0][0] });
    } else {
      lignes.forEach((l, i) =>
        l.forEach((v, j) => {
          const c = p.c1 + j;
          if (c < this.cols.length) changes.push({ r: p.r1 + i, c, nouveau: v });
        })
      );
    }
    this.appliquer(changes);
  }
  _menuClavier() {
    if (!this.o.menu) return;
    const td = this._td(this.r, this.c);
    const rb = td ? td.getBoundingClientRect() : this.el.getBoundingClientRect();
    this.o.menu(this.r, this.c, { clientX: rb.left + 12, clientY: rb.bottom, preventDefault() {}, target: td || this.el });
  }
  _effacer() {
    this.appliquer(this.cases().map(([r, c]) => ({ r, c, nouveau: "" })));
  }
  copier() {
    try {
      navigator.clipboard.writeText(this._tsv());
    } catch (e) {
      document.execCommand("copy");
    }
  }
  async coller() {
    try {
      this._coller(await navigator.clipboard.readText());
    } catch (e) {
      toast("Collez avec Ctrl+V", true);
    }
  }
  _plein(r, c) {
    return String(this.valeur(r, c)).trim() !== "";
  }
  _saut(dr, dc, etendre) {
    let r = this.r,
      c = this.c;
    const nr = this.data.length,
      nc = this.cols.length,
      etat = this._plein(r, c);
    while (r + dr >= 0 && r + dr < nr && c + dc >= 0 && c + dc < nc) {
      const suiv = this._plein(r + dr, c + dc);
      if (etat && !suiv) break;
      r += dr;
      c += dc;
      if (!etat && suiv) break;
    }
    this.choisir(r, c, etendre);
  }
  derniereLigne() {
    for (let r = this.data.length - 1; r >= 0; r--) if (this.data[r].some(v => String(v).trim())) return r;
    return 0;
  }
  _touche(e) {
    if (this.edition) return;
    const k = e.key,
      ctrl = e.ctrlKey || e.metaKey;
    const stop = () => {
      e.preventDefault();
      e.stopPropagation();
    };
    const fl = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1] }[k];
    if (fl) {
      stop();
      if (ctrl) this._saut(fl[0], fl[1], e.shiftKey);
      else this.choisir(this.r + fl[0], this.c + fl[1], e.shiftKey);
      return;
    }
    if (k === "Tab") {
      stop();
      this.choisir(this.r, this.c + (e.shiftKey ? -1 : 1));
      return;
    }
    // Entrée : comme l'ancien logiciel, ouvre la case (et sa liste de choix) ; Maj+Entrée : case du dessus
    if (k === "Enter") {
      stop();
      if (!e.shiftKey && !ctrl && this.cases().length === 1 && this.modifiable(this.r, this.c)) this.ouvrir("", true);
      else this.choisir(this.r + (e.shiftKey ? -1 : 1), this.c);
      return;
    }
    // touche Menu du clavier (ou Maj+F10) : le menu du clic droit, à l'emplacement de la case
    if (k === "ContextMenu" || (k === "F10" && e.shiftKey)) {
      stop();
      this._menuClavier();
      return;
    }
    if (k === "Home") {
      stop();
      if (ctrl) this.choisir(0, 0, e.shiftKey);
      else this.choisir(this.r, 0, e.shiftKey);
      return;
    }
    if (k === "End") {
      stop();
      if (ctrl) this.choisir(this.derniereLigne(), this.cols.length - (this.o.finAvant || 1), e.shiftKey);
      else this.choisir(this.r, this.cols.length - (this.o.finAvant || 1), e.shiftKey);
      return;
    }
    if (k === "PageDown" || k === "PageUp") {
      stop();
      const n = Math.max(1, Math.floor((this.o.defilement || this.el).clientHeight / 24) - 1);
      this.choisir(this.r + (k === "PageDown" ? n : -n), this.c, e.shiftKey);
      return;
    }
    if (k === "F2") {
      stop();
      this.ouvrir("", true);
      return;
    }
    if (k === "Delete" || k === "Backspace") {
      stop();
      if (k === "Backspace" && this.cases().length === 1) {
        this.ouvrir("", false);
        return;
      }
      this._effacer();
      return;
    }
    if (ctrl && (k === "a" || k === "A")) {
      stop();
      this.ar = 0;
      this.ac = 0;
      this.r = this.data.length - 1;
      this.c = this.cols.length - 1;
      this.extra = [];
      this._montrerSelection();
      if (this.o.surSelection) this.o.surSelection();
      return;
    }
    if (ctrl && (k === "z" || k === "Z") && !e.shiftKey) {
      stop();
      this.defaire(-1);
      return;
    }
    if (ctrl && (k === "y" || k === "Y" || ((k === "z" || k === "Z") && e.shiftKey))) {
      stop();
      this.defaire(1);
      return;
    }
    if (ctrl && (k === "f" || k === "F")) {
      stop();
      this.rechercher();
      return;
    }
    if (ctrl && (k === "b" || k === "B")) {
      stop();
      this._recopier();
      return;
    }
    if (ctrl && (k === ";" || e.code === "Semicolon" || k === ",") && this.o.dateDuJour) {
      stop();
      this.o.dateDuJour();
      return;
    }
    if (this.o.touche && this.o.touche(e)) {
      stop();
      return;
    }
    if (ctrl || e.altKey) return;
    if (k.length === 1) {
      if (!this.modifiable(this.r, this.c)) return;
      const col = this.cols[this.c];
      if (col.fixe) {
        // liste fermée : la 1re lettre choisit (« d » = débit, « c » = crédit)
        stop();
        const l = this._valeursListe(this.c).filter(Boolean);
        const t = l.find(x => sansAccents(x).toLowerCase().startsWith(sansAccents(k).toLowerCase()));
        if (t !== undefined) this.appliquer([{ r: this.r, c: this.c, nouveau: t }]);
        return;
      }
      stop();
      this.ouvrir(e.code === "NumpadDecimal" ? "," : k, false);
    }
  }
  _recopier() {
    // Ctrl+B : recopie la case du dessus (ou la 1re ligne de la sélection vers le bas)
    const parCol = {};
    for (const [r, c] of this.cases()) (parCol[c] = parCol[c] || []).push(r);
    const changes = [];
    for (const [c, rows] of Object.entries(parCol)) {
      rows.sort((a, b) => a - b);
      const src = rows.length === 1 ? rows[0] - 1 : rows[0],
        cibles = rows.length === 1 ? rows : rows.slice(1);
      if (src < 0) continue;
      for (const r of cibles) changes.push({ r, c: Number(c), nouveau: this.valeur(src, Number(c)) });
    }
    this.appliquer(changes);
  }
  rechercher() {
    const boite = h("div", { class: "g-recherche" });
    const inp = h("input", { type: "text", placeholder: "Rechercher… (Entrée : suivant, Échap : fermer)" });
    let dernier = [this.r, this.c];
    const suivant = () => {
      const q = sansAccents(inp.value).toLowerCase();
      if (!q) return;
      const nr = this.data.length,
        nc = this.cols.length;
      let i = dernier[0] * nc + dernier[1];
      for (let n = 0; n < nr * nc; n++) {
        i = (i + 1) % (nr * nc);
        const r = Math.floor(i / nc),
          c = i % nc;
        if (sansAccents(this.valeur(r, c)).toLowerCase().includes(q)) {
          dernier = [r, c];
          this.choisir(r, c);
          return;
        }
      }
      toast("Pas trouvé : " + inp.value);
    };
    inp.addEventListener("keydown", e => {
      e.stopPropagation();
      if (e.key === "Enter") {
        e.preventDefault();
        suivant();
      }
      if (e.key === "Escape") {
        e.preventDefault();
        boite.remove();
        this.el.focus({ preventScroll: true });
      }
    });
    boite.append(
      inp,
      h("button", { class: "btn petit", onclick: suivant }, "Suivant"),
      h(
        "button",
        {
          class: "icone",
          onclick: () => {
            boite.remove();
            this.el.focus({ preventScroll: true });
          },
        },
        "✕"
      )
    );
    (this.o.zoneRecherche || this.el.parentElement).append(boite);
    inp.focus();
  }
  /** entrées standard du menu clic droit (comme tksheet) */
  menuStandard() {
    return [
      { libelle: "Copier", raccourci: "Ctrl+C", action: () => this.copier() },
      {
        libelle: "Couper",
        raccourci: "Ctrl+X",
        action: () => {
          this.copier();
          this._effacer();
        },
      },
      { libelle: "Coller", raccourci: "Ctrl+V", action: () => this.coller() },
      { libelle: "Effacer", raccourci: "Suppr", action: () => this._effacer() },
      "-",
      { libelle: "Annuler", raccourci: "Ctrl+Z", desactive: !this.annuler.length, action: () => this.defaire(-1) },
      { libelle: "Rétablir", raccourci: "Ctrl+Y", desactive: !this.refaire.length, action: () => this.defaire(1) },
      { libelle: "Rechercher", raccourci: "Ctrl+F", action: () => this.rechercher() },
      ...(this.o.commentaires && this.o.commentaires.cle(this.r, this.c)
        ? [
            "-",
            {
              libelle: this.o.commentaires.lire(this.r, this.c) ? "Modifier le commentaire…" : "Ajouter un commentaire…",
              action: () => this._commenter(this.r, this.c),
            },
          ]
        : []),
    ];
  }
  /** commentaire d'une case (option commentaires : { cle(r, c), lire(r, c), ecrire(r, c, texte) }) ; vide : supprimé */
  async _commenter(r, c) {
    const t = await demanderTexte(
      "Commentaire de la case (vu au survol de la souris ; vide : supprimé) :",
      this.o.commentaires.lire(r, c) || ""
    );
    if (t === null || t === undefined) return;
    await this.o.commentaires.ecrire(r, c, t.trim());
    this.charger(this.data, true);
  }
}

/* nombres et dates au format français (comme formats.py de l'ancien logiciel) */
function montantFr(v, vide) {
  if (v === null || v === undefined || v === "") return vide ?? "";
  const n = Number(v);
  if (isNaN(n)) return String(v);
  const s = Math.abs(n).toFixed(2).split(".");
  return (n < -0.004 ? "-" : "") + s[0].replace(/\B(?=(\d{3})+(?!\d))/g, " ") + "," + s[1];
}
function nombreFr(v) {
  if (v === null || v === undefined || v === "") return "";
  const n = Number(v);
  if (isNaN(n)) return String(v);
  if (Math.abs(n - Math.round(n)) < 1e-9) return String(Math.round(n));
  return String(Math.round(n * 1e6) / 1e6).replace(".", ",");
}
function dateFrIso(iso) {
  const s = String(iso || "");
  return s.length >= 10 && s[4] === "-" ? `${s.slice(8, 10)}/${s.slice(5, 7)}/${s.slice(0, 4)}` : s;
}
function lireNombreFr(t) {
  let s = String(t ?? "").replace(/[\s  €%]/g, "");
  if (!s) return null;
  if ((s.match(/,/g) || []).length === 1 && s.includes(".")) s = s.replace(/\./g, "");
  s = s.replace(",", ".");
  const n = Number(s);
  return isNaN(n) ? null : Math.round(n * 100) / 100;
}
