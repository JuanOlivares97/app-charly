#!/usr/bin/env bash
# Corre odoo/seed-local.py en el Odoo LOCAL y deja la llave del usuario técnico en backend/.env
set -euo pipefail
export MSYS_NO_PATHCONV=1  # Git Bash: no convertir /tmp a rutas de Windows
ERP="${ODOO_ERP_DIR:-$HOME/Desktop/Odoo ERP}"
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$ERP"
docker compose cp "$(cygpath -w "$HERE/seed-local.py" 2>/dev/null || echo "$HERE/seed-local.py")" odoo:/tmp/seed-local.py
docker compose exec -T -e SC_KEY_FILE=/tmp/sc_app_key odoo sh -c 'odoo shell -d "$ODOO_DB" --db_host=db --db_user=odoo --db_password="$PASSWORD" --no-http < /tmp/seed-local.py' 2>&1 | grep -vE "WARNING|DeprecationWarning" | tail -5
KEY=$(docker compose exec -T odoo cat /tmp/sc_app_key)
docker compose exec -T odoo rm -f /tmp/sc_app_key
ENV="$HERE/../backend/.env"
touch "$ENV"
sed -i '/^ODOO_URL=/d;/^ODOO_DB=/d;/^ODOO_USER=/d;/^ODOO_API_KEY=/d' "$ENV"
DB=$(docker compose exec -T odoo sh -c 'echo $ODOO_DB')
printf 'ODOO_URL=http://localhost:8069\nODOO_DB=%s\nODOO_USER=app-movil\nODOO_API_KEY=%s\n' "$DB" "$KEY" >> "$ENV"
echo "backend/.env actualizado (ODOO_*)."
