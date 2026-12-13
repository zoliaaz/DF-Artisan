#!/bin/sh
# ============================================================
#  Installe (ou met a jour) DF artisan sous Linux, pour votre compte :
#    sh installer.sh
#  - dossier par defaut : ~/.local/share/df-artisan (ou celui de l'installation precedente)
#  - vos donnees (dossier "donnees") ne sont JAMAIS remplacees ni effacees
#  - ajoute DF artisan au menu des applications (et sur le Bureau)
#  Version autonome : le dossier "python" fourni est utilise (rien a installer).
#  Sinon il faut Python 3 (presque toujours deja la). Fenetres de choix de fichier :
#  zenity (GNOME) ou kdialog (KDE), sinon tkinter (paquet python3-tk).
# ============================================================
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/df-artisan"
MEMO="$CONF/installation.txt"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"

# --- Python
if [ -x "$SRC/python/bin/python3" ]; then
  PY="$SRC/python/bin/python3"
elif command -v python3 >/dev/null 2>&1 && python3 -c "import sqlite3" >/dev/null 2>&1; then
  PY=python3
else
  echo "Python 3 est necessaire."
  if command -v apt-get >/dev/null 2>&1; then
    printf "L'installer maintenant (sudo apt-get install python3) ? [O/n] "
    read r
    case "$r" in n|N) exit 1 ;; esac
    sudo apt-get install -y python3
  elif command -v dnf >/dev/null 2>&1; then
    printf "L'installer maintenant (sudo dnf install python3) ? [O/n] "
    read r
    case "$r" in n|N) exit 1 ;; esac
    sudo dnf install -y python3
  else
    echo "Installez le paquet python3 puis relancez : sh installer.sh"
    exit 1
  fi
  PY=python3
fi

# --- Chromium : indispensable pour creer les PDF et les factures electroniques (Factur-X)
if ! command -v chromium >/dev/null 2>&1 && ! command -v chromium-browser >/dev/null 2>&1 \
   && ! command -v google-chrome >/dev/null 2>&1 && ! command -v google-chrome-stable >/dev/null 2>&1 \
   && ! command -v microsoft-edge >/dev/null 2>&1 && [ ! -x /snap/bin/chromium ]; then
  echo
  echo "Chromium (ou Google Chrome) n'est pas installe."
  echo "Vous utilisez DF artisan avec votre navigateur habituel, pas avec Chromium : DF artisan s'en sert"
  echo "seulement en arriere-plan, sans l'ouvrir, pour fabriquer les PDF. Il est donc INDISPENSABLE pour"
  echo "generer les factures (PDF et factures electroniques Factur-X obligatoires) et les devis en PDF."
  if command -v apt-get >/dev/null 2>&1; then CMD="sudo apt-get install -y chromium"
  elif command -v dnf >/dev/null 2>&1; then CMD="sudo dnf install -y chromium"
  elif command -v pacman >/dev/null 2>&1; then CMD="sudo pacman -S --noconfirm chromium"
  elif command -v zypper >/dev/null 2>&1; then CMD="sudo zypper install -y chromium"
  else CMD=""; fi
  if [ -n "$CMD" ]; then
    printf "L'installer maintenant ($CMD) ? [O/n] "
    read r
    case "$r" in
      n|N) echo "(a installer plus tard : $CMD)" ;;
      *) $CMD || { [ "$CMD" = "sudo apt-get install -y chromium" ] && sudo apt-get install -y chromium-browser; } \
           || echo "Chromium n'a pas pu etre installe : installez-le vous-meme (logitheque de votre Linux)." ;;
    esac
  else
    echo "Installez Chromium avec la logitheque de votre Linux."
  fi
fi

# --- dossier
DEFAUT="$HOME/.local/share/df-artisan"
[ -f "$MEMO" ] && DEFAUT=$(cat "$MEMO")
echo
echo "Dossier d'installation de DF artisan :"
echo "   $DEFAUT"
printf "Entree = ce dossier, ou tapez un autre dossier : "
read DEST
[ -z "$DEST" ] && DEST="$DEFAUT"
case "$DEST" in "~"*) DEST="$HOME${DEST#\~}" ;; esac
mkdir -p "$DEST" "$CONF" "$APPS"
echo "$DEST" > "$MEMO"

echo "Installation de DF artisan dans $DEST ..."
for d in app web extension-prix python; do
  if [ -d "$SRC/$d" ] && [ "$SRC" != "$DEST" ]; then
    rm -rf "$DEST/$d.ancien"
    [ -d "$DEST/$d" ] && mv "$DEST/$d" "$DEST/$d.ancien"
    cp -R "$SRC/$d" "$DEST/$d"
    rm -rf "$DEST/$d.ancien"
  fi
done
if [ "$SRC" != "$DEST" ]; then
  for f in lancer.sh installer.sh desinstaller.sh README.md HISTORIQUE.md LICENCE.txt; do
    [ -f "$SRC/$f" ] && cp "$SRC/$f" "$DEST/$f"
  done
fi
find "$DEST/app" -name __pycache__ -type d -prune -exec rm -rf {} + 2>/dev/null || true
mkdir -p "$DEST/donnees"
rm -rf "$DEST/tiquettes" "$DEST/tiquettes.nouveau"  # (anciennes versions : Tiquettes n'est plus utilisé)
chmod +x "$DEST"/*.sh 2>/dev/null || true

# --- menu des applications (avec « Desinstaller » au clic droit) et Bureau
VERSION=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$DEST/app/serveur.py")
ICONE="$DEST/app/icone.png"
cat > "$APPS/df-artisan.desktop" <<FIN
[Desktop Entry]
Type=Application
Name=DF artisan
Comment=Devis et factures (version $VERSION)
Exec=sh "$DEST/lancer.sh"
Icon=$ICONE
Terminal=false
Categories=Office;Finance;
Actions=desinstaller;

[Desktop Action desinstaller]
Name=Désinstaller DF artisan
Exec=sh -c 'x-terminal-emulator -e sh "$DEST/desinstaller.sh" || sh "$DEST/desinstaller.sh"'
FIN
BUREAU=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
if [ -d "$BUREAU" ]; then
  cp "$APPS/df-artisan.desktop" "$BUREAU/DF artisan.desktop"
  chmod +x "$BUREAU/DF artisan.desktop"
  command -v gio >/dev/null 2>&1 && gio set "$BUREAU/DF artisan.desktop" metadata::trusted true 2>/dev/null || true
fi
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" 2>/dev/null || true

# --- pyodbc : seulement pour lire Batifree (Windows) ; inutile ici
echo
echo "Termine. Lancez DF artisan depuis le menu des applications (ou : sh \"$DEST/lancer.sh\")."
echo "Vos donnees sont dans : $DEST/donnees"
echo "Pour desinstaller : clic droit sur DF artisan dans le menu > Desinstaller, ou : sh \"$DEST/desinstaller.sh\""
