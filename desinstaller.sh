#!/bin/sh
# ============================================================
#  Desinstalle DF artisan sous Linux :  sh desinstaller.sh
#  Vos donnees (dossier "donnees") sont gardees, sauf si vous
#  demandez de les effacer. Python n'est pas enleve.
# ============================================================
DEST=$(cd "$(dirname "$0")" && pwd)
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/df-artisan"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
echo
echo "Desinstallation de DF artisan"
echo "   dossier : $DEST"
echo
if [ ! -f "$DEST/app/serveur.py" ]; then
  echo "DF artisan n'est pas installe dans ce dossier."; exit 1
fi
printf "Desinstaller DF artisan ? [o/N] "
read r
case "$r" in o|O|oui|OUI) ;; *) exit 0 ;; esac
echo "Vos devis, factures, clients... sont dans : $DEST/donnees"
printf "G = les GARDER (conseille), E = les EFFACER definitivement [G/e] "
read r
DONNEES=garder
case "$r" in e|E) DONNEES=effacer ;; esac

# arreter DF artisan s'il tourne
pkill -f "$DEST/app/serveur.py" 2>/dev/null && sleep 1

for d in app web python extension-prix grammalecte grammalecte.nouveau tiquettes tiquettes.nouveau; do rm -rf "$DEST/$d"; done
for f in lancer.sh lancer.bat lancer.vbs installer.sh installer.bat explorer_batifree.bat desinstaller.bat README.md HISTORIQUE.md LICENCE.txt port.txt; do rm -f "$DEST/$f"; done
if [ "$DONNEES" = effacer ]; then
  rm -rf "$DEST/donnees"; rm -f "$DEST/emplacement_donnees.txt"
fi
rm -f "$APPS/df-artisan.desktop"
BUREAU=$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")
rm -f "$BUREAU/DF artisan.desktop"
rm -rf "$CONF"
rm -f "$DEST/desinstaller.sh"
rmdir "$DEST" 2>/dev/null
echo
echo "DF artisan est desinstalle."
[ "$DONNEES" = garder ] && echo "Vos donnees sont toujours dans : $DEST/donnees"
printf "(Entree pour fermer) "
read r
