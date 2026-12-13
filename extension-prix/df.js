// Appel au serveur de DF artisan (remplace l'ancien « pont natif » de Batifree) : mêmes commandes
// (list, update, get_choices, save_choice, record_price, get_history, export_history, clear_history, ping).
// DF artisan doit être lancé (raccourci du Bureau). Adresse réglable dans les Réglages de l'extension.
const DF_ADRESSE_DEFAUT = "http://localhost:8765";

async function adresseDF() {
  try {
    const st = await browser.storage.local.get("dfUrl");
    return String(st.dfUrl || DF_ADRESSE_DEFAUT)
      .trim()
      .replace(/\/+$/, "");
  } catch (e) {
    return DF_ADRESSE_DEFAUT;
  }
}

async function appelDF(msg) {
  let r;
  try {
    r = await fetch((await adresseDF()) + "/api/extension", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", "X-BatiDevis": "1" },
      body: JSON.stringify(msg),
    });
  } catch (e) {
    return { error: "DF artisan injoignable : lancez DF artisan (raccourci du Bureau), puis réessayez." };
  }
  const j = await r.json().catch(() => null);
  if (!j) return { error: "DF artisan a répondu sans données (code " + r.status + ")." };
  if (!r.ok)
    return {
      error:
        j.erreur ||
        j.error ||
        "Erreur " + r.status + (r.status === 401 ? " : DF artisan est verrouillé, ouvrez-le avec votre mot de passe." : ""),
    };
  return j;
}
