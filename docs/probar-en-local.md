# Probar la app completa en local

Todo corre en tu equipo contra la **copia local** de Odoo. Nada toca producción.

## 1. Odoo local (módulo supercharly_app)

Con el Docker del ERP levantado (`supercharly-erp`):

```bash
bash odoo/instalar-local.sh        # copia el módulo al ERP local e instala/actualiza en la base "odoo"
bash odoo/seed-local.sh            # reglas de código de barras, horarios, usuario app-movil + llave en backend/.env,
                                   # y la promo "Descuento 10% Super Clientes" (Súper Charly)
```

El módulo queda en *App Charly Pay*: Beneficios (Misiones, Movimientos, Cupones canjeables, Puntos extra y
Banners) y Configuración > Ajustes.

> El repo del ERP también versiona `addons/supercharly_app`, así que la copia aparece allá como cambios sin commit:
> **un push a `main` del ERP la lleva a producción**. Si el ERP tiene una versión más nueva, el script se detiene.

## 2. Backend

```bash
cd backend
docker compose up -d                 # Postgres en el puerto 5433
python -m uv sync
python -m uv run alembic upgrade head
python -m uv run fastapi dev app/main.py --host 0.0.0.0 --port 8000
```

Primera vez, trae locales, catálogo y ofertas desde Odoo (después lo hace solo cada pocos minutos):

```bash
curl -X POST http://localhost:8000/admin/sync -H "X-Admin-Key: <ADMIN_API_KEY de backend/.env>"
```

Pruebas: `python -m uv run pytest`.

## 3. App

```bash
cd mobile
cp .env.example .env.local           # EXPO_PUBLIC_API_URL=http://localhost:8000
npm install
npx expo start
```

- **Navegador:** tecla `w`. Sirve para revisar todas las pantallas.
- **Teléfono con Expo Go:** en `.env.local` pon la IP de tu PC en la red (ej. `http://192.168.101.4:8000`) y en `backend/.env` `PUBLIC_BASE_URL` con la misma IP para que carguen las fotos. Escanea el QR de la terminal.
- **Push:** en Android, Expo Go ya no recibe push remoto. Hace falta un *development build*:
  `npx eas-cli@latest init` (agrega el projectId a app.json) y `npx eas-cli@latest build --profile development`.

## Usuarios de prueba (base local)

| Correo | Clave | Notas |
|---|---|---|
| camila@correo.cl | clave1234 | Adulta, RUT 12.345.678-5, ya canjeó un cupón de $1.000 |
| pedro@prueba.cl | clave1234 | Menor de 18: no ve alcohol |

Para crear una cuenta nueva, la app pide el código de 6 números que llega al correo. En local, sin SMTP,
el código aparece en la consola del backend (línea "SMTP sin configurar. Correo a …").

## Probar puntos en caja (PdV local)

1. Abre una sesión de PdV de Súper Charly o Bomba de Charly.
2. Escanea (o escribe) el código del QR de la app: identifica al cliente y aplica el 10% Super Cliente.
3. Paga: a los pocos segundos la app muestra "Sumaste $X" en la billetera ($1 por cada $1.000, sin tabaco).
4. Para usar el saldo: en el PdV elige la recompensa "Billetera Charly Points".
5. Cupón: en el PdV ingresa el código del cupón (ej. `044e-...`).

## Probar el historial de compras

Necesita el módulo actualizado (`bash odoo/instalar-local.sh -u`) y la migración del backend
(`python -m uv run alembic upgrade head` en `backend/`). Contrato: `docs/api-historial-compras.md`.

1. Haz una venta en el PdV local identificando al cliente con su QR (Camila ya tiene una).
2. En la app, Cuenta → Mis compras (o Billetera → Ver mis compras): la lista trae 20 por página; al tocar una compra se ve el detalle.
3. Sin app: `POST /auth/login` y luego `GET /purchases` y `GET /purchases/{id}` con el token
   (en http://localhost:8000/docs).
4. Cuántos meses se ven: Odoo → Ajustes de la app → "Meses de historial de compras" (12 por defecto).

En la app, para no cargar el servidor:
- La siguiente página se pide solo al llegar al final de la lista.
- El detalle se pide solo al abrir una compra y queda guardado: volver a abrirla no llama al servidor.
- Tirar hacia abajo refresca solo la primera página.
- Sin backend: `EXPO_PUBLIC_MOCK_PURCHASES=1` en `mobile/.env.local` muestra 47 compras de ejemplo.

## Probar las misiones

Contrato y reglas: `docs/api-misiones.md`. Necesita el módulo 1.6.0 y la migración `d19f6b3c7e52` del backend.

1. En Odoo: App Charly Pay → Beneficios → Misiones → Nueva. Para verla con cualquier cuenta, pon el grupo de control en 0.
2. Publica. La app la muestra en menos de 5 minutos (reiniciar el backend la muestra al tiro).
3. Vende en el PdV local identificando al cliente: el avance se mueve y el premio entra al saldo.
4. Pruebas del módulo (usan `supercharly_tests` del ERP, en una copia de la base):
   `odoo -d <copia> -u supercharly_app --test-tags /supercharly_app --stop-after-init`
