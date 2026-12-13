function setStatus(msg, cls) {
  const el = document.getElementById("status");
  el.textContent = msg;
  el.className = cls || "";
}

async function charger() {
  try {
    const st = await browser.storage.local.get(["dfUrl", "bricoStore"]);
    document.getElementById("dfUrl").value = st.dfUrl || DF_ADRESSE_DEFAUT;
    document.getElementById("bricoStore").value = st.bricoStore || "";
  } catch (e) {
    document.getElementById("dfUrl").value = DF_ADRESSE_DEFAUT;
  }
}

async function enregistrer() {
  try {
    await browser.storage.local.set({
      dfUrl: document.getElementById("dfUrl").value.trim() || DF_ADRESSE_DEFAUT,
      bricoStore: document.getElementById("bricoStore").value.trim(),
    });
    setStatus("Enregistré.", "ok");
  } catch (e) {
    setStatus("Erreur : " + e, "err");
  }
}

async function tester() {
  setStatus("Test en cours...");
  await enregistrer();
  const res = await appelDF({ cmd: "ping" });
  if (res.error) {
    setStatus("Erreur : " + res.error, "err");
    return;
  }
  setStatus("Base mise à jour : " + (res.cible || res.mdb_path) + "\nChoix et historique : " + res.config, "ok");
}

document.getElementById("btnSave").onclick = enregistrer;
document.getElementById("btnTest").onclick = tester;
async function reprendre(choisir) {
  setStatus(choisir ? "Choisissez le fichier dans la fenêtre de DF artisan..." : "Reprise en cours...");
  const res = await appelDF({ cmd: "reprendre_batifree", choisir });
  if (res.annule) {
    setStatus("");
    return;
  }
  if (res.error) {
    setStatus("Erreur : " + res.error, "err");
    return;
  }
  setStatus(
    `Fichier : ${res.source} (${res.dans_fichier} références)\n` +
      `Ajoutées ou complétées : ${res.choix} — déjà dans DF artisan avant : ${res.deja} — total maintenant : ${res.apres}` +
      (res.historique ? `\nHistorique des prix : ${res.historique} référence(s) ajoutée(s)` : "") +
      "\nRien n'a été écrasé. Rechargez la page des prix.",
    "ok"
  );
}
document.getElementById("btnReprendre").onclick = () => reprendre(false);
document.getElementById("btnChoisir").onclick = () => reprendre(true);
