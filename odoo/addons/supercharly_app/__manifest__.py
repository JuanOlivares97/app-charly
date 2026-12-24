{
    "name": "Super Charly App",
    "summary": "Billetera Charly Points, cupones y API para la app de fidelización (Odoo 16)",
    "description": """
Lo que la app de fidelización necesita dentro de Odoo:

- Contactos de la app compartidos entre las empresas, enlazados por RUT, con
  código propio para el QR (copiado al código de barras de cada empresa).
- Billetera Charly Points sobre el programa nativo de lealtad (sin reglas: los
  puntos los calcula este módulo al pagar la venta): 1 punto por cada $1.000
  pagados con IVA, hacia abajo, sin tabaco ni la parte pagada con puntos.
- Beneficios configurables: tasa, bono de bienvenida, vencimiento, cupones
  canjeables y multiplicadores de puntos (para campañas).
- Historial de movimientos, devoluciones que restan puntos y vencimiento tras
  6 meses sin movimientos.
- Respaldo en la caja: un QR de un cliente registrado hoy se busca en el
  servidor si la caja aún no lo tiene cargado.
- Historial de compras de caja del cliente (liviano: pocos campos, paginado).
- Banners del carrusel del inicio, administrables (campañas).
- Misiones: metas de compra con premio en puntos que crea el encargado, con
  escalones, segmentos, grupo de control, presupuesto, tope mensual e informe.
- Imagen propia de cada oferta para la app, con las medidas recomendadas.
- Consultor de precios de la app: precio con IVA y promociones de hoy por código
  de barras, con la lógica del consultor de la sala (supercharly_price_checker).
- Stock de la sala (sin galpón) para que la app no muestre productos ni ofertas agotados.
- Libro de felicitaciones, reclamos, sugerencias y errores de la app que envían los clientes.
- Notificaciones push que escribe el encargado: a todos, a clientes elegidos, por local o
  por comportamiento, con fecha de envío y resultados.
- API (modelo sc.app.api) para el backend FastAPI, con el usuario técnico.
""",
    "version": "16.0.1.9.0",
    "license": "LGPL-3",
    "author": "Super Charly",
    "category": "Sales/Point of Sale",
    "depends": ["contacts", "point_of_sale", "pos_loyalty", "l10n_cl_dte_point_of_sale", "supercharly_promotions"],
    "data": [
        "security/security.xml",
        "security/ir.model.access.csv",
        "data/loyalty_data.xml",
        "data/weekday_data.xml",
        "data/ir_cron.xml",
        "views/sc_app_views.xml",
        "views/sc_app_feedback_views.xml",
        "views/sc_app_mission_views.xml",
        "views/sc_app_push_views.xml",
        "views/sc_promotion_views.xml",
        "views/res_partner_views.xml",
        
    ],
    "assets": {
        "point_of_sale.assets": [
            "supercharly_app/static/src/js/partner_barcode_fallback.js",
            "supercharly_app/static/src/js/redeem_discount.js",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
