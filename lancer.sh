#!/bin/sh
# DF artisan sous Linux : lance le logiciel (sans fenetre) puis ouvre la page dans Firefox.
# Il s'arrete avec le bouton Quitter ou en fermant son onglet.
DIR=$(cd "$(dirname "$0")" && pwd)
cd "$DIR"
if [ -x "$DIR/python/bin/python3" ]; then
  PY="$DIR/python/bin/python3"          # version autonome : Python fourni
elif command -v python3 >/dev/null 2>&1; then
  PY=python3
else
  MSG="Python 3 est introuvable : relancez installer.sh (il propose de l'installer)."
  command -v notify-send >/dev/null 2>&1 && notify-send "DF artisan" "$MSG"
  echo "$MSG"
  exit 1
fi
mkdir -p "$DIR/donnees"
nohup "$PY" "$DIR/app/serveur.py" --sans-navigateur >>"$DIR/donnees/journal_lancement.txt" 2>&1 &
PORT=8765
[ -f "$DIR/port.txt" ] && PORT=$(tr -dc 0-9 < "$DIR/port.txt")
URL="http://localhost:${PORT:-8765}/"
i=0
while [ $i -lt 20 ]; do   # au plus 10 secondes pour demarrer
  if "$PY" -c "import urllib.request,sys; urllib.request.urlopen(sys.argv[1]+'api/sante', timeout=1)" "$URL" >/dev/null 2>&1; then break; fi
  sleep 0.5; i=$((i+1))
done
if command -v firefox >/dev/null 2>&1; then
  firefox "$URL" >/dev/null 2>&1 &
else
  xdg-open "$URL" >/dev/null 2>&1 &
fi
