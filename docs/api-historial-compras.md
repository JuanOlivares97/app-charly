# API: historial de compras

Contrato entre el backend (FastAPI) y la app (Expo). Las compras son las ventas de caja
(`pos.order`) del cliente en Odoo, en Súper Charly y en la Bomba de Charly.

Las dos rutas piden sesión (`Authorization: Bearer <access_token>`), igual que `/wallet`.

## Cuidar el servidor (Odoo comparte el VPS)

- La lista trae **20 compras por página** (máximo 30) y solo campos de cabecera.
- El detalle (productos y pagos) se pide **solo al abrir una compra**.
- Solo se muestran los **últimos 12 meses** (configurable en Odoo: Ajustes de la app,
  "Meses de historial de compras"). La respuesta trae `months` para decirlo en pantalla.
- El backend guarda en caché la lista (1 minuto) y el detalle (una compra cerrada no cambia).
  También manda `Cache-Control: private`, así que la app no necesita caché propia.
- La app debe cargar la siguiente página solo al llegar al final de la lista
  (`onEndReached`), nunca todas de una.

## `GET /purchases`

Parámetros (query), ambos opcionales:

| Parámetro | Tipo | Qué es |
|---|---|---|
| `cursor` | string | El `next_cursor` de la página anterior. Sin él, la primera página. |
| `limit` | int | Compras por página. Por defecto 20, máximo 30. |

Respuesta `200`:

```json
{
  "items": [
    {
      "id": 4521,
      "date": "2026-12-11 18:03:00",
      "store": "Súper Charly",
      "company_id": 9,
      "reference": "Orden 00012-003-0004",
      "total": 12990,
      "items_count": 5,
      "points": 12,
      "is_refund": false
    }
  ],
  "next_cursor": "4498",
  "months": 12
}
```

- `date`: UTC, mismo formato que los movimientos de `/wallet` (sirven `shortDate` y `longDate`
  de `src/lib/format.ts`).
- `total`: pesos con IVA. Negativo en una devolución (`is_refund: true`).
- `items_count`: cantidad de productos distintos (líneas), sin contar descuentos por puntos o cupones.
- `points`: Charly Points ganados con esa compra (negativo si fue devolución, 0 si no sumó).
- `next_cursor`: `null` cuando no hay más páginas.
- Orden: de la más nueva a la más antigua.
- Lista vacía (`items: []`, `next_cursor: null`) si el cliente no tiene compras en el periodo.

## `GET /purchases/{id}`

Respuesta `200`:

```json
{
  "id": 4521,
  "date": "2026-12-11 18:03:00",
  "store": "Súper Charly",
  "company_id": 9,
  "reference": "Orden 00012-003-0004",
  "total": 12990,
  "is_refund": false,
  "points": 12,
  "points_used": 0,
  "lines": [
    { "name": "Leche entera 1 L", "qty": 2, "unit_price": 1090, "discount": 0, "total": 2180, "is_reward": false },
    { "name": "Descuento Charly Points", "qty": 1, "unit_price": -500, "discount": 0, "total": -500, "is_reward": true }
  ],
  "payments": [
    { "method": "Efectivo", "amount": 13000 }
  ],
  "change": 10
}
```

- `lines[].qty`: puede tener decimales (productos a granel, ej. `0.535` kg).
- `lines[].discount`: porcentaje de descuento de la línea (0 a 100).
- `lines[].total`: lo pagado por la línea, con IVA y después del descuento.
- `lines[].is_reward`: línea de descuento por Charly Points, cupón o promoción; la app puede
  mostrarla aparte o en otro color.
- `points_used`: Charly Points gastados en esa compra.
- `payments[].amount`: lo entregado con cada medio de pago. `change`: vuelto (0 si no hubo).

## Errores

| Código | Cuándo |
|---|---|
| `401` | Sin sesión o token vencido (la app ya lo maneja). |
| `404` | La compra no existe, no es del cliente o es más antigua que el periodo. |
| `409` | La cuenta aún no está enlazada con la tienda (igual que `/wallet`). |
| `503` | Odoo no responde: mostrar "intenta en un rato". |

Todos traen `{"detail": "mensaje para mostrar"}`.

## Tipos para la app (TypeScript)

```ts
export type Purchase = {
  id: number; date: string; store: string | null; company_id: number | null; reference: string;
  total: number; items_count: number; points: number; is_refund: boolean;
};
export type PurchasePage = { items: Purchase[]; next_cursor: string | null; months: number };
export type PurchaseLine = { name: string; qty: number; unit_price: number; discount: number; total: number; is_reward: boolean };
export type PurchaseDetail = Omit<Purchase, 'items_count'> & {
  points_used: number; lines: PurchaseLine[]; payments: { method: string; amount: number }[]; change: number;
};
```

## Boleta en PDF

La boleta que ve el cliente es la misma representación impresa de la oficina y de
`/consulta-boleta` (`supercharly_reports.report_boleta_pdf`, formato SII de rollo):
recuadro rojo con RUT, tipo de documento y folio, unidad del SII, emisor (razón social,
giro, casa matriz y sucursal), detalle, IVA incluido, total y timbre electrónico PDF417
con la resolución. Si la venta se facturó, el folio y el timbre salen de la factura.

- `GET /purchases/{id}` trae `document`: `{type, sii_code, folio, has_pdf}` o `null`
  (ticket interno o venta sin timbrar: no hay boleta que mostrar).
- `GET /purchases/{id}/boleta.pdf` — PDF (`?download=1` lo baja como adjunto).
- `GET /purchases/{id}/boleta.png` — el mismo PDF como imagen (900 px de ancho, 16
  colores, ~120 KB) para verla en la app sin visor de PDF.
- 404 si la compra no es del cliente, es más antigua que la ventana o no tiene boleta.
- Odoo arma el PDF una sola vez por compra (`sc.app.api.purchase_pdf`); el backend lo
  guarda en `purchase_document_cache` porque una boleta emitida no cambia.
