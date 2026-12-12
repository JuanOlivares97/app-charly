#!/usr/bin/env bash
# Copia el módulo al Odoo LOCAL (Docker de "Odoo ERP") y lo instala o actualiza.
# Nunca usar contra producción. Uso: bash odoo/instalar-local.sh [-i|-u]
set -euo pipefail
export MSYS_NO_PATHCONV=1  # Git Bash: no convertir /tmp a rutas de Windows
ERP="${ODOO_ERP_DIR:-$HOME/Desktop/Odoo ERP}"
MODE="${1:--u}"
HERE="$(cd "$(dirname "$0")" && pwd)"
rm -rf "$ERP/addons/supercharly_app"
cp -r "$HERE/addons/supercharly_app" "$ERP/addons/supercharly_app"
find "$ERP/addons/supercharly_app" -name __pycache__ -prune -exec rm -rf {} +
# Que el repo del ERP (que despliega a producción) no lo suba por error
grep -qx "addons/supercharly_app/" "$ERP/.git/info/exclude" 2>/dev/null || echo "addons/supercharly_app/" >> "$ERP/.git/info/exclude"
cd "$ERP"
docker compose exec -T odoo sh -c "odoo -d \"\$ODOO_DB\" --db_host=db --db_user=odoo --db_password=\"\$PASSWORD\" $MODE supercharly_app --stop-after-init --http-port=8070 --no-http"
docker compose restart odoo
