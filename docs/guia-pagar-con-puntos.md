# Pagar con Charly Points: guía para el cliente y el cajero

**Versión de la app:** 1.1.1 · **Odoo:** 16 (Punto de Venta con Programas de lealtad)

## Lo esencial

- **No es un medio de pago.** En la pantalla **Pago** no aparece "Charly Points". El saldo se usa
  como un **descuento** que el cajero agrega con el botón **Recompensa** (en inglés, *Reward*)
  en la pantalla de productos, **antes** de pasar a Pago.
- 1 punto = $1 de descuento. El canje usa **todo el saldo disponible**, hasta el total de la
  compra. No se puede elegir usar solo una parte.
- Se canjea **al final**: primero todos los productos y las promociones; después el saldo, sobre
  el total que queda.
- La caja necesita **internet** para cerrar una venta con canje (Odoo revisa el saldo en el servidor).
- La parte pagada con puntos no suma puntos nuevos. El tabaco y los vapers nunca suman.

## Paso a paso del cliente

1. Abre la app y revisa en **Billetera** que tienes saldo (más de 0).
2. Al llegar a la caja, **antes de que te cobren**, toca **Identificarme en caja** y muestra el QR.
   Sin señal: dile tu RUT al cajero.
3. Dile al cajero: **"Quiero usar mi saldo de Charly Points"**.
4. Revisa en la pantalla de la caja o en la boleta la línea **Charly Points ($1 por punto)** con el
   descuento.
5. Paga lo que queda con el medio de pago que quieras (efectivo, tarjeta, etc.).
6. En unos minutos verás en **Billetera** el movimiento **Usaste saldo**, y los puntos que sumó la
   parte que pagaste.

## Paso a paso del cajero

1. **Asigna el cliente primero.** Escanea el QR de la app (o busca al cliente con el botón
   **Cliente**). El nombre del cliente debe quedar en la venta.
2. **Escanea todos los productos.** Deja que se apliquen las promociones y el 10% Super Cliente.
3. Si el cliente quiere usar su saldo, toca **Recompensa** (está junto a los botones de la venta,
   en la pantalla de productos).
4. Elige **Charly Points ($1 por punto)**. Aparece una línea de descuento en negativo por el saldo
   del cliente, como máximo el total de la venta.
5. Toca **Pago** y cobra **el resto** con el medio de pago normal. Si el saldo cubre todo, el total
   queda en $0: valida sin agregar pagos.
6. Toca **Validar**. Si la caja no tiene internet, no dejará cerrar la venta con el canje: quita la
   línea de descuento y cobra normal, o espera a que vuelva la conexión.

Si el cliente se arrepiente antes de validar, borra la línea de descuento como cualquier otra línea.
Si agregas productos después del canje, revisa que el descuento siga correcto.

## Si no se puede canjear

| Qué pasa | Causa probable | Qué hacer |
|---|---|---|
| No aparece el botón **Recompensa**, o dice que no hay recompensas | La venta no tiene cliente asignado | Escanea el QR o busca al cliente por RUT, y vuelve a tocar Recompensa |
| No aparece Charly Points en la lista | El cliente tiene saldo 0 en esta caja, o el total de la venta es $0 | Revisa el saldo en la app. Si en la app tiene saldo, ver la fila siguiente |
| La app muestra saldo pero la caja no (o muestra menos) | La caja guarda el saldo que leyó al abrirse; los puntos sumados en la otra caja, el bono de bienvenida o un cupón canjeado después no se ven hasta recargar | Con la venta vacía, recarga la caja (F5) con internet y vuelve a asignar al cliente |
| Error al **Validar** diciendo que no hay puntos suficientes | El saldo cambió en el servidor (se usó en otra caja, venció o canjeó un cupón en la app) | Quita la línea de descuento, vuelve a asignar al cliente y repite el canje |
| Error de conexión al validar | Sin internet | Quita la línea de descuento y cobra normal, o espera la conexión |
| Busca "Charly Points" en la pantalla **Pago** | No es un medio de pago | Vuelve a la pantalla de productos y usa **Recompensa** |

## Cómo se configura (para administración)

- Programa **Billetera Charly Points** (Punto de venta → Productos → Programas de lealtad), tipo
  *Lealtad*, disponible en el PdV, sin reglas (los puntos los suma el módulo `supercharly_app`) y
  con una recompensa de descuento **$1 por punto, sobre el pedido, mínimo 1 punto**.
- El campo **Puntos de venta** del programa debe estar vacío (todas las cajas) o incluir la caja.
- Cada caja debe tener activados los programas de lealtad (Configuración del PdV →
  *Promociones, cupones y lealtad*).
