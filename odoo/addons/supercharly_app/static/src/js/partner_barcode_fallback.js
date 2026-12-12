odoo.define('supercharly_app.PartnerBarcodeFallback', function (require) {
    'use strict';

    // Respaldo para clientes de la app registrados después de abrir la caja:
    // si el QR no está entre los clientes cargados, se pregunta al servidor.
    // Sin conexión se comporta como siempre (código no encontrado).
    const ProductScreen = require('point_of_sale.ProductScreen');
    const Registries = require('point_of_sale.Registries');

    const ScAppProductScreen = (ProductScreen) =>
        class extends ProductScreen {
            async _barcodePartnerAction(code) {
                if (this.env.pos.db.get_partner_by_barcode(code.code)) {
                    return super._barcodePartnerAction(code);
                }
                try {
                    const partners = await this.rpc({
                        model: 'pos.session',
                        method: 'sc_app_find_partner_by_barcode',
                        args: [[this.env.pos.pos_session.id], code.code],
                    }, { shadow: true, timeout: 5000 });
                    if (partners && partners.length) {
                        this.env.pos.addPartners(partners);
                    }
                } catch (_error) {
                    // sin conexión: sigue el flujo normal
                }
                return super._barcodePartnerAction(code);
            }
        };

    Registries.Component.extend(ProductScreen, ScAppProductScreen);
    return ScAppProductScreen;
});
