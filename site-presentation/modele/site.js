/* Site de présentation : les boutons de la barre du haut montrent une fonctionnalité à la fois (comme les onglets
 * du logiciel) ; l'adresse garde l'onglet (#nom). Survol d'un point numéroté : son repère sur la capture.
 * Adresse terminée par ?reperes : un clic sur une capture donne la position à écrire dans la page (ex. [36,4]). */
(() => {
  const sections = [...document.querySelectorAll("main > .fonction")];
  const onglets = [...document.querySelectorAll(".onglets a")];
  const montrer = id => {
    const s = sections.find(x => x.id === id) || sections[0];
    if (!s) return;
    if (onglets.length) for (const x of sections) x.hidden = x !== s;
    for (const o of onglets) o.classList.toggle("actif", o.getAttribute("href") === "#" + s.id);
  };
  for (const o of onglets)
    o.addEventListener("click", e => {
      e.preventDefault();
      const id = o.getAttribute("href").slice(1);
      history.replaceState(null, "", "#" + id);
      montrer(id);
      window.scrollTo(0, 0);
    });
  window.addEventListener("hashchange", () => montrer(location.hash.slice(1)));
  montrer(decodeURIComponent(location.hash.slice(1)));

  // point de la liste ↔ repère sur la capture
  for (const li of document.querySelectorAll(".explication li[data-repere]")) {
    const r = () => li.closest(".fonction").querySelector('.repere[data-repere="' + li.dataset.repere + '"]');
    li.addEventListener("mouseenter", () => r() && r().classList.add("vu"));
    li.addEventListener("mouseleave", () => r() && r().classList.remove("vu"));
  }

  // aide pour placer les repères (adresse …?reperes)
  if (/[?&]reperes\b/.test(location.search))
    for (const f of document.querySelectorAll(".capture")) {
      f.style.cursor = "crosshair";
      f.addEventListener("click", e => {
        e.preventDefault();
        const b = f.getBoundingClientRect();
        const x = Math.round(((e.clientX - b.left) / b.width) * 1000) / 10,
          y = Math.round(((e.clientY - b.top) / b.height) * 1000) / 10;
        const t = "[" + x + "," + y + "]";
        if (navigator.clipboard) navigator.clipboard.writeText(t).catch(() => {});
        window.alert("Position du repère : " + t + "\n(copiée : à mettre au début du point, ex. « - " + t + " **Recherche** : … »)");
      });
    }
})();
