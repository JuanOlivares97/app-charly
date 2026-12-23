# Desplegar el backend en Coolify (prueba)

El backend se despliega con `backend/docker-compose.prod.yml`: la API (FastAPI) y su propio Postgres.
Al arrancar, el contenedor aplica las migraciones (`alembic upgrade head`) y luego levanta uvicorn.

## Crear el recurso

1. En Coolify: **+ New → Public/Private Repository** → `JuanOlivares97/app-charly`, rama `main`.
2. **Build Pack:** Docker Compose.
3. **Base Directory:** `/backend` · **Docker Compose Location:** `/docker-compose.prod.yml`.
4. En el servicio `api`, **Domains:** `https://api-prueba.tudominio.cl:8000`
   (el `:8000` le dice a Coolify a qué puerto interno mandar el tráfico; él pone el HTTPS).
   No pongas dominio al servicio `db`.

## Variables (pestaña Environment Variables)

| Variable | Valor |
|---|---|
| `POSTGRES_PASSWORD` | clave larga al azar |
| `JWT_SECRET` | clave larga al azar (`openssl rand -hex 32`) |
| `ADMIN_API_KEY` | clave larga al azar, protege `/admin` |
| `PUBLIC_BASE_URL` | el dominio de arriba, ej. `https://api-prueba.tudominio.cl` (para las fotos) |
| `ODOO_URL`, `ODOO_DB`, `ODOO_USER`, `ODOO_API_KEY` | el Odoo que tenga instalado el módulo `supercharly_app` |
| `SMTP_*` | **obligatorio**: envía el código de 6 dígitos para crear la cuenta y el de recuperar clave. Sin SMTP en producción, `/auth/register/code` responde 503 y nadie puede registrarse |
| `FEEDBACK_EMAIL` | correo que recibe un aviso por cada comentario de la app. Vacío: solo quedan en Odoo |
| `PUSH_DRY_RUN` | `true` mientras pruebas, si no quieres enviar push reales |

Si `ODOO_URL` queda vacío, la API levanta igual pero sin sincronizar catálogo ni puntos.

## Después del primer deploy

```bash
curl https://api-prueba.tudominio.cl/health
curl -X POST https://api-prueba.tudominio.cl/admin/sync -H "X-Admin-Key: <ADMIN_API_KEY>"
```

En la app: `mobile/.env.local` → `EXPO_PUBLIC_API_URL=https://api-prueba.tudominio.cl`.

Los volúmenes `pgdata` (base) y `media` (fotos) persisten entre deploys.

## Probar el mismo stack en local

```bash
docker compose -f docker-compose.prod.yml --env-file <archivo con las variables> up -d --build
```
