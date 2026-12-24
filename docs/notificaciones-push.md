# Notificaciones push

Todas salen del backend (`services/push.py`), quedan en la tabla `notifications` y se ven en la app, en
Menú > Notificaciones, aunque el teléfono no tenga permiso para recibirlas.

## Automáticas

| Aviso | Cuándo | A quién |
|---|---|---|
| Sumaste / Usaste saldo, Tu saldo venció | Con cada movimiento (se revisa cada minuto) | El cliente |
| Bono de bienvenida, puntos regalados, devolución, ajuste | Con cada movimiento | El cliente |
| ¡Misión completada! / ¡Ganaste un premio de tu misión! | Al ganar el premio, también si el tope del mes lo dejó en 0 puntos | El cliente |
| Tu cupón vence pronto | Quedan 3 días o menos | El dueño del cupón |
| ¡Te falta poco! | Después de una compra, si falta 1 compra o unidad, o ya lleva 3/4 del monto | El cliente, si aceptó ofertas |
| Nueva misión, Nuevo cupón | Al publicarse (hasta 10 minutos) | Quienes pueden verlos y aceptaron ofertas |
| Nueva oferta | El día que parte y tiene stock (hasta 30 minutos). Desde 3 juntas, va un solo aviso | Quienes aceptaron ofertas |

- Ofertas, misiones y cupones nuevos o por vencer se avisan de 9:00 a 21:00 de Chile (`PUSH_FROM_HOUR`,
  `PUSH_TO_HOUR`). Lo que aparece de noche sale a las 9. Lo ligado a una compra sale al momento.
- Lo de alcohol va solo a mayores de 18, con "Beber con moderación".
- Al activar esta versión no se avisa lo que ya estaba publicado.

## Personalizadas

Odoo → App Charly Pay → **Notificaciones push** → Nueva (módulo 16.0.1.9.0).

1. Escribe el título (65 caracteres) y el mensaje (240), y elige qué se abre al tocarla.
2. Elige a quién: todos, clientes que buscas por nombre o RUT, sin comprar hace X días o nuevos. "Compraron en"
   limita a quienes tienen una compra identificada en ese local en los últimos 12 meses.
3. Deja la fecha vacía para enviar ya, o prográmala. El horario de 9 a 21 no se aplica: manda la fecha elegida.
4. **Enviar**. Sale en uno o dos minutos. Mientras diga "Por enviar" se puede cancelar.

Llega solo a quienes aceptaron ofertas por notificación. El resultado muestra enviadas, abiertas (se actualiza
durante 7 días), quienes no aceptan ofertas, sin teléfono activo y con error. "Enviada" significa que Expo la aceptó.

Para probar, elige "Clientes que elijo" y búscate a ti.

## Orden para publicar

Primero el módulo de Odoo y después el backend. Con el módulo anterior el backend funciona igual, sin las
personalizadas ni los avisos de misiones y cupones nuevos. La app no cambia: no hace falta otra versión en las tiendas.
