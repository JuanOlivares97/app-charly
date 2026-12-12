# Paso 1: prueba de la billetera en una copia de Odoo

**Objetivo:** confirmar, antes de escribir la app, que el módulo nativo de Puntos y Cupones del PdV
de Odoo 16 funciona como billetera compartida entre las dos sociedades y no choca con tus promociones.

**Regla de oro:** todo se hace en una **copia** de la base. Nada en producción.

## 0. Preparar la copia (en el VPS)

1. Duplicar la base desde el gestor de bases (`/web/database/manager` → Duplicate) con nombre `charly_prueba_app`.
   Si el gestor está deshabilitado: `pg_dump` de la base y `createdb -T` / `pg_restore` en una nueva.
2. Levantar la copia en otro puerto o con `--db-filter=charly_prueba_app`, para no compartir sesión con producción.
3. En la copia: Ajustes → Técnico → Servidores de correo saliente → **desactivarlos**, y desactivar las
   tareas programadas que hablen con el SII o terceros, para que la copia no envíe nada real.
4. Anotar en un papel la hora de la copia: las ventas de prueba no se deben confundir con las reales.

## 1. Instalar y configurar el programa

1. Instalar el módulo **Punto de venta - Programas de lealtad** (`pos_loyalty`).
2. Ventas → Productos → Programas de descuento y lealtad → Nuevo:
   - Tipo: **Tarjetas de lealtad**
   - Nombre: `Billetera Super Charly`
   - Empresa: **vacía** (para que la vean las dos sociedades)
   - Punto de venta: Caja 1, Caja 2 y Caja Botilleria
   - Regla: **0,001 punto por cada $1 gastado** (equivale a 1 punto por cada $1.000)
   - Recompensa: **Descuento**, $1 por punto, sobre el pedido, mínimo 1 punto
3. En cada caja (Caja 1 y Caja Botilleria): Configuración → activar "Promociones, cupones y lealtad".
4. Crear un cliente de prueba compartido (empresa vacía): `Cliente Prueba App`, RUT de prueba, con código de barras `APPTEST0001`.

## 2. Casos de prueba

Marca cada caso con ✅ o ❌ y anota el resultado real.

| # | Caja | Qué hacer | Resultado esperado | Resultado real |
|---|---|---|---|---|
| 1 | Caja 1 | Venta de $50.000 con el cliente asignado escaneando `APPTEST0001` | Suma 50 puntos | |
| 2 | Caja Botilleria | Venta de $12.345 con el mismo cliente | Suma 12 puntos, redondeado hacia abajo (si Odoo deja 12,345, se corrige en el módulo del paso 2); saldo total 62 | |
| 3 | Caja Botilleria | Canjear 60 puntos en una venta de $10.000 | Descuento de $60 en pesos enteros; saldo baja a 2 | |
| 4 | Caja 1 | Ver el saldo del cliente | Muestra el saldo de 2, ya descontado en la otra caja | |
| 5 | Caja 1 | Venta de $10.000 con el cliente que tiene "Descuento 10% Super Clientes" | Se aplica el 10% y suma 9 puntos (sobre los $9.000 pagados) | |
| 6 | Caja 1 | Venta con "2x Galleta Nik" ($1.000 las 2) + canje de puntos | Primero la promo, después el canje sobre el total restante | |
| 6b | Caja 1 | Venta de $5.000 pagando $2.000 con puntos | Suma 3 puntos (sobre los $3.000 pagados), no 5 | |
| 7 | Caja Botilleria | Combo "Destilado + bebida 3 L + hielo" + canje | Ambos descuentos se aplican | |
| 8 | Caja 1 | Venta con un cliente que es Colaborador **y** Super Cliente | Se aplica un solo 10%. Si se aplican los dos, se corrige en el módulo de promociones | |
| 9 | Cualquiera | Canjear en la caja con internet cortado | La venta con canje no se puede cerrar (esperado, documentar el mensaje) | |
| 10 | Cualquiera | Devolución / nota de crédito de la venta del caso 1 | Resta los 50 puntos (si Odoo no lo hace, se programa en el paso 2) | |
| 11 | Caja 1 | Crear un cliente nuevo en el backoffice **con la caja ya abierta** y escanear su código | Esperado: no lo encuentra hasta recargar la caja (confirma el riesgo del paso 2) | |
| 12 | Backoffice | Revisar el asiento contable de las ventas con canje en cada sociedad | Cada sociedad registra su propio descuento; no hay cuentas entre empresas | |

## 3. Reglas que se validan

Las reglas de cálculo ya están decididas en [decisiones.md](decisiones.md#promociones-y-charly-points-12-dic-2026). La prueba muestra cuáles cumple Odoo solo y cuáles hay que programar en el paso 2.

## 4. Salida del paso

- Tabla de casos llena (puedes pegármela tal cual o mandar fotos de las pantallas).
- Si todo pasa: seguimos con el módulo `supercharly_app` (paso 2).
- Si algo falla en los casos 2 a 4 o 12 (billetera compartida): replanteamos la billetera antes de seguir.
