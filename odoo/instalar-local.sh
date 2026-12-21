#!/usr/bin/env bash
# Copia el módulo al Odoo LOCAL (Docker de "Odoo ERP") y lo instala o actualiza.
# Nunca usar contra producción. Uso: bash odoo/instalar-local.sh [-i|-u]
set -euo pipefail
export MSYS_NO_PATHCONV=1  # Git Bash: no convertir /tmp a rutas de Windows
ERP="${ODOO_ERP_DIR:-$HOME/Desktop/Odoo ERP}"
MODE="${1:--u}"
HERE="$(cd "$(dirname "$0")" && pwd)"
# El repo del ERP también versiona este módulo: si allá está más nuevo, copiar el nuestro borraría ese trabajo
version() { sed -n 's/.*"version": *"\([^"]*\)".*/\1/p' "$1/__manifest__.py" 2>/dev/null; }
OURS="$(version "$HERE/addons/supercharly_app")"; THEIRS="$(version "$ERP/addons/supercharly_app")"
if [ -n "$THEIRS" ] && [ "$OURS" != "$THEIRS" ] && [ "$(printf '%s\n%s\n' "$OURS" "$THEIRS" | sort -V | tail -1)" = "$THEIRS" ]; then
  echo "El ERP tiene supercharly_app $THEIRS y aquí está la $OURS: trae primero esos cambios." >&2
  exit 1
fi
rm -rf "$ERP/addons/supercharly_app"
cp -r "$HERE/addons/supercharly_app" "$ERP/addons/supercharly_app"
find "$ERP/addons/supercharly_app" -name __pycache__ -prune -exec rm -rf {} +
echo "Ojo: el repo del ERP queda con cambios sin commit en addons/supercharly_app. Un push a main los lleva a producción."
cd "$ERP"
docker compose exec -T odoo sh -c "odoo -d \"\$ODOO_DB\" --db_host=db --db_user=odoo --db_password=\"\$PASSWORD\" $MODE supercharly_app --stop-after-init --http-port=8070 --no-http"
docker compose restart odoo
