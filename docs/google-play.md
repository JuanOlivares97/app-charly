# Publicar en Google Play

Textos y respuestas para Play Console, según lo que hace la versión 1.2.0. Preparado el 23-dic-2026.
Cada bloque de texto se copia tal cual en su campo. Los de la App Store están en [app-store.md](app-store.md).

## 1. Ficha de la tienda

| Campo | Valor |
|---|---|
| Nombre (máx. 30) | Súper Charly |
| Idioma predeterminado | Español (Latinoamérica) |
| Tipo y precio | Aplicación, gratis |
| Categoría | Compras |
| Correo de contacto | El que revisen a diario: queda público en la ficha |
| Sitio web | https://supercharly.cl |
| Política de privacidad | https://supercharly.cl/politica-de-privacidad |
| Países | Solo Chile |

### Descripción breve (máx. 80)

```text
Suma Charly Points en cada compra y revisa ofertas, cupones, precios y boletas.
```

### Descripción completa (máx. 4000)

```text
Súper Charly es la app de beneficios de los locales Súper Charly y Bomba de Charly, en Chorombo Alto, María Pinto.

SUMA EN CADA COMPRA
Muestra tu QR en la caja y sumas 1 Charly Point por cada $1.000 de compra. Cada punto vale $1 de descuento y sirve en los dos locales.

TUS BENEFICIOS EN UN SOLO LUGAR
• Billetera: revisa tu saldo, tus movimientos y cuándo vence.
• Cupones: cambia tu saldo por los cupones disponibles.
• Misiones: cumple metas de compra y gana puntos extra, cuando haya misiones vigentes.
• Super Cliente: accede al descuento vigente al identificarte en caja.

COMPRA INFORMADO
• Ofertas vigentes de cada local.
• Consultor de precios: escanea el código de barras de un producto y mira su precio y sus promociones.

TUS COMPRAS Y BOLETAS
Revisa las compras que hiciste identificándote en caja, con su detalle y su boleta cuando esté disponible.

TE ESCUCHAMOS
Envía felicitaciones, reclamos, sugerencias o errores de la app desde tu cuenta.

TÚ DECIDES
Elige si quieres recibir ofertas por notificación o por correo. Puedes cambiarlo cuando quieras y eliminar tu cuenta desde la misma app.

INFORMACIÓN IMPORTANTE
• Para crear una cuenta necesitas RUT y tener al menos 14 años.
• La app no vende productos ni recibe pagos: las compras se hacen en los locales.
• Los Charly Points se usan solo como descuento, no se cambian por dinero y vencen tras 6 meses sin movimientos.
• Los productos con alcohol se muestran solo a mayores de 18 años. El tabaco no aparece ni suma puntos.

Términos y condiciones: https://supercharly.cl/terminos-y-condiciones
Política de privacidad: https://supercharly.cl/politica-de-privacidad
```

### Imágenes

| Imagen | Requisito | Estado |
|---|---|---|
| Ícono | PNG de 512 × 512, máx. 1 MB | [Listo](tiendas/google-play-icono-512.png) |
| Gráfico destacado | PNG o JPG de 1024 × 500, sin transparencia | [Listo](tiendas/google-play-grafico-1024x500.png) |
| Capturas de teléfono | De 2 a 8, PNG o JPG; el lado largo, máx. 2,3 veces el corto. Conviene subir 4 o más, de al menos 1080 px | Pendiente: tomarlas en un Android con la versión final |

Orden de las capturas: inicio, QR para la caja, billetera, ofertas, consultor de precios con un resultado, cupones y
detalle de una compra. Usar la cuenta de prueba, sin datos de clientes reales y **sin alcohol a la vista**.

## 2. Contenido de la app

| Sección | Respuesta |
|---|---|
| Acceso a la app | Restringido: hay que iniciar sesión. Entregar la cuenta de prueba y las instrucciones de abajo |
| Anuncios | No contiene anuncios de terceros |
| Apps gubernamentales | No |
| Funciones financieras | Ninguna: los puntos son un descuento, no dinero ni crédito |
| Salud | Ninguna |

El usuario y la contraseña de prueba se escriben **solo en Play Console**, nunca en este archivo ni en el repositorio.

```text
Sign in with the demo account provided. New accounts require a Chilean national ID number (RUT) and a 6-digit code sent by email.
Center button: opens the customer's QR code, shown to the cashier at the store to earn or use points.
Precios tab: price checker. Scan a product barcode or type 7801420220138.
Account menu (circle with the user's initial, top right): purchases, notification preferences, personal data, feedback form and account deletion (Mis datos > Eliminar mi cuenta). Please do not delete the demo account.
The app does not sell anything or process payments.
```

### Clasificación de contenido

Cuestionario IARC, tipo de app de compras o utilidad. Las preguntas pueden cambiar; esto es lo que hace la app:

- **Alcohol: sí.** Muestra ofertas y precios de productos con alcohol, solo a mayores de 18 y con advertencia. No los vende.
- Tabaco y drogas, violencia, sexo, lenguaje, apuestas y premios al azar: no.
- Usuarios que hablan entre sí o publican contenido: no. Los comentarios solo los lee la empresa.
- Comparte la ubicación: no.
- Compras digitales: no.

### Público objetivo

Recomendación: marcar **solo 18 años o más** y **no activar** la restricción de acceso para menores.

La app está pensada para quien hace las compras del hogar y muestra alcohol a los adultos. Desde los 14 años se puede
crear una cuenta, pero eso es a quién se le permite, no a quién se dirige. Incluir los grupos de 13 a 17 puede sumar
exigencias de Google por menores. Con la restricción activada, los clientes de 14 a 17 no podrían instalarla.

## 3. Seguridad de los datos

- **¿Recopila datos?** Sí. **¿Los comparte con terceros?** No: los proveedores (Google, Expo, Blue Hosting) trabajan por
  cuenta de la empresa, y Google no cuenta eso como compartir.
- **¿Se cifran en tránsito?** Sí, todo va por HTTPS.
- **¿Se puede pedir el borrado?** Sí, desde la app y en https://supercharly.cl/eliminar-cuenta

| Tipo de dato en Google | Qué es en la app | ¿Obligatorio? | Para qué |
|---|---|---|---|
| Nombre | Nombre y apellido | Sí | Funciones de la app, gestión de la cuenta |
| Correo electrónico | Correo | Sí | Funciones de la app, gestión de la cuenta, marketing (si acepta) |
| ID de usuario | RUT y código personal del QR | Sí | Funciones de la app, gestión de la cuenta |
| Teléfono | Teléfono | No | Funciones de la app |
| Otra información personal | Fecha de nacimiento, y la IP al iniciar sesión | Sí | Funciones de la app |
| Historial de compras | Compras identificadas, puntos, cupones y boletas | Sí | Funciones de la app, personalización, marketing |
| Fotos | Imagen adjunta al avisar un error de la app | No | Funciones de la app |
| Interacciones con la app | Ofertas que abre, productos que consulta, uso del QR y notificaciones abiertas | Sí | Estadísticas |
| Otro contenido generado por el usuario | Felicitaciones, reclamos, sugerencias y errores | No | Funciones de la app |
| ID de dispositivo u otros | Identificador para notificaciones | No | Funciones de la app, marketing (si acepta) |

No se marcan ubicación, contactos, mensajes, audio, archivos, salud, historial de búsqueda, datos de pago ni fallas. La
1.2.0 no tiene pagos: **si se agregan, hay que actualizar estas respuestas**.

## 4. Subir la versión

1. Generar el build final desde `mobile/` (perfil `production`, entrega un `.aab`).
2. Play Console > Prueba interna: crear la versión, subir el `.aab` y agregar los correos de los verificadores.
3. Probar en un Android real.
4. Con todo lo anterior completo, crear la versión de producción y enviar a revisión.

Notas de la versión (máx. 500):

```text
Primera versión de la app Súper Charly: suma Charly Points con tu QR, revisa ofertas, cupones, precios, compras y boletas.
```

## Fuentes

Revisadas el 23-dic-2026 en la ayuda de Play Console:
[imágenes](https://support.google.com/googleplay/android-developer/answer/9866151),
[ficha](https://support.google.com/googleplay/android-developer/answer/9859152),
[seguridad de los datos](https://support.google.com/googleplay/android-developer/answer/10787469) y
[público objetivo](https://support.google.com/googleplay/android-developer/answer/9867159).
