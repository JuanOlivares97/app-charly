# Publicar en la App Store

Textos y respuestas para App Store Connect, según lo que hace la versión 1.3.0. Preparado el 21-dic-2026.
Cada bloque de texto se copia tal cual en su campo.

## 1. Antes de enviar a revisión

| Pendiente | Por qué | Dónde |
|---|---|---|
| Crear la cuenta de prueba y revisar que entre | El revisor no tiene RUT chileno, así que no puede registrarse | App, con un correo que controlemos |
| Tomar las capturas en un iPhone | Son obligatorias | Sección 8 |

Ya corregido para la revisión (21-dic-2026): se quitó la pestaña "Escanear la caja", que solo decía "Muy
pronto"; la casilla de ofertas por notificación parte sin marcar; y el teléfono dice "(opcional)".

**Riesgo que hay que conocer: la app no muestra nada sin iniciar sesión.** Apple pide que lo que no
depende de una cuenta se pueda usar sin ella, y las ofertas y el consultor de precios
podrían entrar en eso. Las notas de la sección 7 explican por qué pedimos la cuenta: es un programa de
beneficios y la fecha de nacimiento evita mostrar alcohol a menores. Si Apple igual lo rechaza, la
salida es un modo invitado con ofertas y consultor de precios sin alcohol.

## 2. Datos de la app

| Campo | Valor |
|---|---|
| Plataforma | iOS |
| Nombre (máx. 30) | Charly Pay |
| Subtítulo (máx. 30) | Ahorra con Charly Points |
| Idioma principal | Español (México), o Español (España) si no está |
| Bundle ID | `cl.supercharly.app` |
| SKU | `supercharly-app` |
| Categoría principal | Compras |
| Categoría secundaria | Comida y bebidas |
| Precio | Gratis, sin compras dentro de la app |
| Disponibilidad | Solo Chile |
| Copyright | 2026 Sociedad Comercial Super Charly SpA |
| URL de soporte | https://supercharly.cl/atencion |
| URL de marketing | https://supercharly.cl |
| Política de privacidad | https://supercharly.cl/politica-de-privacidad |

Si el nombre ya está tomado: `Charly Pay Chile`.

## 3. Textos de la versión

### Texto promocional (máx. 170)

```text
Identifícate con tu QR en caja, suma Charly Points en cada compra y úsalos como descuento en Súper Charly y Bomba de Charly.
```

### Descripción (máx. 4000)

```text
Charly Pay es la app de beneficios de los locales Súper Charly y Bomba de Charly, en Chorombo Alto, María Pinto.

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

### Palabras clave (máx. 100 bytes)

```text
supermercado,ofertas,puntos,descuentos,cupones,precios,boletas,minimarket,Maria Pinto,Melipilla
```

Sin tildes, porque cada una ocupa dos bytes. El nombre y el subtítulo ya se buscan solos.

### Novedades de la versión

La primera versión no pide este texto. Para la siguiente, escribirlo según los cambios.

## 4. Privacidad de la app

Respuestas para el cuestionario **App Privacy**, sacadas de lo que la app envía y el backend guarda.

- **¿Recopila datos?** Sí.
- **¿Usa datos para rastrear (tracking)?** No, en ninguno. No hay publicidad de terceros ni venta de datos.
- **¿Vinculados a la identidad?** Sí, todos.

| Tipo de dato en Apple | Qué es en la app | Para qué se marca |
|---|---|---|
| Name | Nombre y apellido | App Functionality |
| Email Address | Correo | App Functionality; Developer's Advertising or Marketing (ofertas por correo, si acepta) |
| Phone Number | Teléfono opcional | App Functionality |
| User ID | RUT y código personal del QR | App Functionality |
| Device ID | Identificador para notificaciones | App Functionality; Developer's Advertising or Marketing (ofertas, si acepta) |
| Purchase History | Compras identificadas, puntos, cupones y boletas | App Functionality; Product Personalization; Developer's Advertising or Marketing (misiones según hace cuánto compró) |
| Product Interaction | Ofertas que abre, productos que escanea, uso del QR y notificaciones abiertas | Analytics |
| Photos or Videos | Captura que el cliente adjunta al avisar un error de la app (opcional) | App Functionality |
| Customer Support | Felicitaciones, reclamos, sugerencias y errores que envía desde la app | App Functionality |
| Other Data Types | Fecha de nacimiento, y la IP al iniciar sesión | App Functionality |

**No se marcan:**

- Ubicación, contactos y salud: la app no los usa.
- Historial de búsqueda: la app ya no tiene catálogo ni buscador de productos.
- Datos de pago: la 1.3.0 no tiene pagos. La política ya menciona Mercado Pago, así que **si se agregan
  pagos, hay que actualizar estas respuestas**.
- Fallas y rendimiento: no hay ninguna herramienta que los recopile.

## 5. Clasificación por edad

| Pregunta | Respuesta |
|---|---|
| Referencias a alcohol, tabaco o drogas | **Frequent**: Bomba de Charly es una botillería y sus ofertas con alcohol son permanentes; solo se muestran a mayores de 18 y con advertencia |
| Violencia, sexo, lenguaje, terror, temas médicos | None |
| Apuestas, apuestas simuladas, cajas de botín | None |
| Concursos | None: las misiones dan un premio fijo por cumplir la meta, sin azar ni competencia |
| Acceso libre a internet | No: solo abre los textos legales de supercharly.cl y el chat de soporte en WhatsApp |
| Contenido de usuarios, chat, redes sociales, publicidad de terceros | No |
| Controles parentales | No |
| Verificación de edad (Age Assurance) | Leer la definición al responder: la app pide la fecha de nacimiento, pero no la comprueba con un documento |

Con estas respuestas App Store Connect calculó **18+** (guardado el 23-12-2026).

## 6. Cifrado

La app solo usa HTTPS y el almacenamiento seguro del teléfono, que están exentos. Ya quedó declarado en
`mobile/app.json` (`usesNonExemptEncryption: false`), así que Apple no debería preguntarlo en cada versión.

## 7. Notas para el revisor

Van en **App Review Information**. Marca "Sign-in required" y escribe el usuario y la contraseña de prueba
**solo en App Store Connect**, nunca en este archivo ni en el repositorio.

La cuenta de prueba necesita:

- Fecha de nacimiento de mayor de 18, para que el revisor vea también la parte con alcohol.
- Algo de saldo, al menos una compra identificada y un cupón activo, para que las pantallas no salgan vacías.
- Seguir activa después de la aprobación: Apple la usa de nuevo en cada actualización.

```text
ABOUT THE APP
Charly Pay is the loyalty app for two physical stores in María Pinto, Chile: Súper Charly (supermarket) and Bomba de Charly (liquor store). Both belong to the same family business and share one loyalty program, Charly Points. The app is in Spanish and is intended for customers in Chile.

SIGN-IN
Please use the demo account provided. New accounts require a Chilean national ID number (RUT), which is how the stores identify customers in the loyalty program, and a 6-digit code sent by email.

WHY AN ACCOUNT IS REQUIRED
The app is built around a personal loyalty account: QR code, points balance, coupons, missions, purchase history and receipts. The date of birth is required because the offers and price checker include alcohol, which we only show to customers aged 18 or older.

HOW TO TEST
1. Home: points balance, offers and coupons.
2. Center button (Escáner): opens the customer's personal QR code. The customer shows it to the cashier at the store to earn or use points.
3. Billetera (Wallet): balance and transactions.
4. Precios (Prices tab): the price checker (Consultor de precios). Scan a product barcode or type this one: 7801420220138.
5. Account menu (circle with the user's initial, top right): purchases, notification preferences, personal data, and Comentarios y reclamos (feedback form sent to our team).

ACCOUNT DELETION
Account menu > Mis datos (My data) > Eliminar mi cuenta (Delete my account). Deletion is immediate. Please do not delete the demo account, as it is needed for the rest of the review.

PURCHASES
The app does not sell anything or process payments. Points are earned with in-store purchases of physical goods, only work as a discount in our stores, cannot be bought and have no cash value.

ALCOHOL AND TOBACCO
Alcohol is hidden from users under 18 and shown with the health warning required in Chile. The app does not sell alcohol. Tobacco products are not shown and earn no points.

PERMISSIONS
Camera: only to scan product barcodes; no camera images are stored or sent. Photos: the system picker shares only the screenshot the user chooses to attach to an app error report. Notifications: account activity and, if the user opts in, offers.
```

**Contacto para la revisión:** nombre, teléfono con +56 y correo de quien pueda responder en el día.

## 8. Capturas de pantalla

Entre 1 y 10 por tamaño, en PNG o JPG, sin transparencia. No hacen falta de iPad, porque la app es solo de iPhone.

| Tamaño | Píxeles (vertical) |
|---|---|
| Dynamic Island mediana, obligatoria | 1206 × 2622 o 1179 × 2556 |
| Dynamic Island grande | 1320 × 2868, 1290 × 2796 o 1260 × 2736 |
| Face ID grande, solo si no se sube la anterior | 1284 × 2778 o 1242 × 2688 |

Orden propuesto:

1. Inicio, con saldo y ofertas: "Tus beneficios en un solo lugar"
2. QR para la caja: "Muestra tu QR y suma puntos"
3. Billetera: "Tu saldo, siempre a mano"
4. Ofertas: "Las ofertas de tus locales"
5. Consultor de precios con un resultado: "Escanea y conoce el precio"
6. Cupones: "Cambia tu saldo por cupones"
7. Detalle de una compra: "Tus compras y boletas"

Usar la cuenta de prueba, sin datos de clientes reales, y **sin alcohol a la vista**.

## 9. Compilar y subir

Los paquetes de Expo quedaron al día el 23-dic-2026 y `npx expo-doctor` pasa sin avisos. Hay que compilar de nuevo:
la compilación 3 de TestFlight es anterior a esa actualización y al botón de soporte por WhatsApp.

La membresía está activa desde el 21-dic-2026. Se puede hacer desde Linux, porque Expo compila en la nube.

1. Desde `mobile/`, compilar. La primera vez pide la cuenta Apple para crear los certificados y la llave de
   notificaciones push (hecho el 21-dic-2026, versión 1.2.0, compilación 1):

   ```bash
   npx eas-cli@latest build --platform ios --profile production
   ```

2. Subir la última compilación. Si la app no existe en App Store Connect, la crea con el nombre, el idioma y el
   SKU de `mobile/eas.json`:

   ```bash
   npx eas-cli@latest submit --platform ios --latest
   ```

3. En App Store Connect, completar los datos de la sección 2.
4. Probar en TestFlight, en un iPhone real: registro, código por correo, QR, cámara, notificaciones,
   abrir una boleta y eliminar una cuenta que no sea la de prueba.
5. Completar la ficha, elegir la compilación y enviar a revisión.

## Fuentes

Requisitos revisados el 21-dic-2026 en las páginas de Apple:
[datos de la app](https://developer.apple.com/help/app-store-connect/reference/app-information/app-information/),
[datos de la versión](https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/),
[capturas](https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications/),
[privacidad](https://developer.apple.com/app-store/app-privacy-details/),
[edades](https://developer.apple.com/help/app-store-connect/reference/app-information/age-ratings-values-and-definitions/) y
[normas de revisión](https://developer.apple.com/app-store/review/guidelines/).
