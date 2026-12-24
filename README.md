# App Super Charly

App de fidelización para clientes de **Super Charly** y la botillería **Bomba de Charly**:
billetera de puntos compartida, cupones, ofertas, catálogo y notificaciones push.
Meta: publicada en App Store y Google Play en **febrero 2027**.

## Estructura

| Carpeta | Qué es | Stack |
|---|---|---|
| `mobile/` | App iOS y Android | Expo (React Native + TypeScript), Expo Router |
| `backend/` | API que usa la app; único que habla con Odoo | FastAPI (Python), PostgreSQL propio |
| `odoo/addons/supercharly_app/` | Módulo Odoo 16 con lo que Odoo no trae | Python, Odoo 16 Community |
| `docs/` | Plan, decisiones y diseño | Markdown |

```
App (Expo) ──HTTPS──> FastAPI (VPS) ──JSON-RPC──> Odoo 16
                         │                          ▲
                     Postgres app            PdV: cajero escanea el QR del cliente
```

La app **nunca** tiene la llave de Odoo. Ver [docs/arquitectura.md](docs/arquitectura.md).

## Desarrollo local

```bash
# Backend
cd backend
cp .env.example .env
docker compose up -d        # Postgres local en el puerto 5433
uv sync
uv run fastapi dev app/main.py
uv run pytest

# App
cd mobile
cp .env.example .env.local
npm install
npx expo start
```

## Documentos

- [Registro de cambios por versión](CHANGELOG.md)
- [Probar todo en local](docs/probar-en-local.md)
- [Plan hasta febrero 2027](docs/plan.md)
- [Decisiones tomadas](docs/decisiones.md)
- [Arquitectura y seguridad](docs/arquitectura.md)
- [Preparado para marketing](docs/marketing.md)
