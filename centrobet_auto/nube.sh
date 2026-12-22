#!/usr/bin/env bash
# Una vuelta en GitHub Actions: baja la base de la rama centrobet-datos, corre la orden y la vuelve a guardar.
# Si otra corrida guardó mientras tanto, se toma lo suyo y se repite encima: nunca se pisa ni se duplica nada.
set -euo pipefail
cd "$(dirname "$0")"
RAMA=centrobet-datos
export CENTROBET_ORIGEN="${CENTROBET_ORIGEN:-$(cd .. && pwd)}"
git config user.name "centro-mando-bot"
git config user.email "actions@users.noreply.github.com"

for intento in 1 2 3 4 5; do
  TRABAJO=$(mktemp -d)   # carpeta nueva en cada intento
  export CENTROBET_DB="$TRABAJO/centrobet.db"
  # existe la rama: se baja; no existe: primera vez. Si no se puede saber, se corta (nunca se empieza de cero por un fallo de red)
  linea=$(git ls-remote origin "refs/heads/$RAMA")
  antes=${linea%%[[:space:]]*}
  if [ -n "$antes" ]; then
    git fetch -q --depth 1 origin "$antes"
    git show "$antes:centrobet.db" > "$CENTROBET_DB"
    git show "$antes:respaldo.db" > "$TRABAJO/respaldo.db"
    python - "$CENTROBET_DB" "$TRABAJO/respaldo.db" <<'PY'
import shutil, sqlite3, sys, datetime as d
a, b = sys.argv[1:]
c = sqlite3.connect(a)
assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "la base llegó dañada: no se toca nada"
ultimo = (c.execute("SELECT MAX(inicio) FROM ciclos").fetchone()[0] or "")[:10]
c.close()
if ultimo < (d.datetime.now(d.timezone.utc) - d.timedelta(hours=4)).strftime("%Y-%m-%d"):
    shutil.copy(a, b)      # primera vuelta del día: el respaldo pasa a ser cómo quedó ayer
PY
  fi
  read -ra partes <<< "${DETALLE:-}" || true
  case "${ORDEN:-revisar}" in
    revisar) ;;
    pausar|reanudar) python -m centrobet "$ORDEN" ;;
    cambiar) [ ${#partes[@]} -gt 0 ] || { echo "Falta nombre=valor"; exit 1; }; python -m centrobet config "${partes[@]}" ;;
    reiniciar) python -m centrobet reiniciar ${partes[0]:+"${partes[0]}"} ;;
    *) echo "Orden desconocida"; exit 1 ;;
  esac
  python -m centrobet ciclo
  python -m centrobet publicar "$TRABAJO/estado.json"
  [ -f "$TRABAJO/respaldo.db" ] || cp "$CENTROBET_DB" "$TRABAJO/respaldo.db"
  arbol=$(for f in centrobet.db estado.json respaldo.db; do printf '100644 blob %s\t%s\n' "$(git hash-object -w "$TRABAJO/$f")" "$f"; done | git mktree)
  nuevo=$(git commit-tree "$arbol" -m "Simulador $(TZ=America/Caracas date '+%d-%b %H:%M')")
  if git push -q --force-with-lease="refs/heads/$RAMA:$antes" origin "$nuevo:refs/heads/$RAMA"; then
    python -m centrobet estado
    exit 0
  fi
  echo "Otra corrida guardó primero; se repite sobre lo suyo ($intento)"
  sleep $((intento * 3))
done
exit 1
