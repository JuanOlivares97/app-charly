odoo.define('supercharly_app.RedeemDiscount', function (require) {
    'use strict';

    /**
     * Canje de Charly Points y cupones como descuento por línea.
     *
     * pos_loyalty canjea un descuento agregando una línea de precio negativo,
     * pero la boleta electrónica no acepta ítems negativos (el SII tampoco, y
     * l10n_cl_dte_point_of_sale no deja validar: "No pueden ir valores
     * negativos"). Por eso, al validar, el monto de cada canje se reparte como
     * % de descuento en los productos (igual que las promociones y el Cambio) y
     * se quitan las líneas negativas; la boleta informa el detalle real.
     *
     * - Mientras se arma la venta la caja muestra el canje como siempre (línea
     *   de pos_loyalty), pero su monto ya se calcula sin cigarros ni productos
     *   de ticket interno: el tabaco no lleva promociones (Ley 19.419) y el
     *   ticket interno sale en otra venta sin documento.
     * - Lo canjeado viaja en el pedido (`sc_redeem`): el servidor descuenta los
     *   puntos de la billetera y deja el cupón en 0 al recibir la venta, también
     *   si se vendió sin conexión (pos_order.py, `_sc_apply_redeem`).
     * - Si la validación no termina (falta pagar, otro error) o se vuelve a los
     *   productos, se deshace: vuelven los descuentos de antes y el canje.
     */
    const { Order, Orderline } = require('point_of_sale.models');
    const PaymentScreen = require('point_of_sale.PaymentScreen');
    const ProductScreen = require('point_of_sale.ProductScreen');
    const Registries = require('point_of_sale.Registries');
    const { _t } = require('web.core');
    const { onMounted } = owl;

    const TOBACCO_WORDS = ['cigarr', 'tabac', 'tabaq', 'vapo'];
    const PAYMENT_PROGRAMS = ['ewallet', 'gift_card'];

    function isTobacco(product) {
        if (product.sc_is_cigarette) {
            return true;
        }
        const categ = (product.categ_id && product.categ_id[1]) || (product.categ && product.categ.name) || '';
        const path = String(categ).toLowerCase();
        return TOBACCO_WORDS.some((word) => path.includes(word));
    }

    /** Línea que puede llevar el descuento de un canje. */
    function isRedeemEligible(line) {
        if (line.is_reward_line || line.refunded_orderline_id) {
            return false;
        }
        const product = line.get_product();
        return (
            line.get_quantity() > 0 &&
            line.get_price_with_tax() > 0 &&
            !product.sc_internal_ticket &&
            !isTobacco(product)
        );
    }

    /** Canje que se pasa a descuento por línea: descuentos que no son medio de pago. */
    function isConvertibleReward(pos, line) {
        const reward = pos.reward_by_id[line.reward_id];
        return Boolean(
            reward &&
            reward.reward_type === 'discount' &&
            !PAYMENT_PROGRAMS.includes(reward.program_id.program_type)
        );
    }

    const ScRedeemOrderline = (Orderline) =>
        class extends Orderline {
            constructor() {
                super(...arguments);
                this.sc_reward_discount = this.sc_reward_discount || 0;
                this.sc_reward_points_discount = this.sc_reward_points_discount || 0;
            }
            export_as_JSON() {
                const json = super.export_as_JSON(...arguments);
                json.sc_reward_discount = this.sc_reward_discount || 0;
                json.sc_reward_points_discount = this.sc_reward_points_discount || 0;
                json.sc_reward_prev_discount = this.sc_reward_prev_discount;
                return json;
            }
            init_from_JSON(json) {
                super.init_from_JSON(...arguments);
                this.sc_reward_discount = json.sc_reward_discount || 0;
                this.sc_reward_points_discount = json.sc_reward_points_discount || 0;
                this.sc_reward_prev_discount = json.sc_reward_prev_discount;
            }
        };
    Registries.Model.extend(Orderline, ScRedeemOrderline);

    const ScRedeemOrder = (Order) =>
        class extends Order {
            export_as_JSON() {
                const json = super.export_as_JSON(...arguments);
                json.sc_redeem = this.sc_redeem || null;
                return json;
            }
            init_from_JSON(json) {
                super.init_from_JSON(...arguments);
                this.sc_redeem = json.sc_redeem || null;
            }

            /** El canje se calcula solo sobre lo que puede llevar descuento. */
            _getDiscountableOnOrder(reward) {
                if (PAYMENT_PROGRAMS.includes(reward.program_id.program_type)) {
                    return super._getDiscountableOnOrder(...arguments);
                }
                const allLines = this.get_orderlines;
                this.get_orderlines = () =>
                    allLines.call(this).filter((line) => line.is_reward_line || isRedeemEligible(line));
                try {
                    return super._getDiscountableOnOrder(...arguments);
                } finally {
                    delete this.get_orderlines;
                }
            }

            /**
             * Pasa los canjes a descuento por línea. Devuelve un mensaje si no se
             * puede (el canje queda como estaba).
             */
            scRedeemConvert() {
                if (this.finalized) {
                    return null;
                }
                const rewardLines = this._get_reward_lines().filter((line) => isConvertibleReward(this.pos, line));
                if (!rewardLines.length) {
                    return null;
                }
                const byCode = {};
                for (const line of rewardLines) {
                    const reward = this.pos.reward_by_id[line.reward_id];
                    const key = line.reward_identifier_code || `${line.reward_id}-${line.coupon_id}`;
                    const item = (byCode[key] = byCode[key] || {
                        reward_id: line.reward_id,
                        program_id: reward.program_id.id,
                        is_points: reward.program_id.program_type === 'loyalty',
                        coupon_id: line.coupon_id,
                        product_id: line.reward_product_id || false,
                        points: 0,
                        amount: 0,
                    });
                    item.points += line.points_cost || 0;
                    item.amount += -line.get_price_with_tax();
                }
                const items = Object.values(byCode).filter((item) => item.amount > 0);
                const lines = this.get_orderlines().filter(isRedeemEligible);
                const current = new Map(lines.map((line) => [line, line.get_price_with_tax()]));
                const base = [...current.values()].reduce((a, b) => a + b, 0);
                const total = Math.round(items.reduce((a, item) => a + item.amount, 0));
                if (total > 0 && total > Math.round(base)) {
                    return _t(
                        'El canje es mayor que lo que puede llevar descuento (sin cigarros ni ticket interno). ' +
                        'Quita el canje y vuelve a aplicarlo.'
                    );
                }
                // Se quitan las líneas negativas sin pasar por remove_orderline:
                // no deben recalcularse ni promociones ni canjes.
                const previous = new Map(lines.map((line) => [line, line.get_discount()]));
                for (const line of rewardLines) {
                    this.orderlines.remove(line); // PosCollection.remove: de a una
                }
                if (total > 0) {
                    const pointsAmount = Math.round(
                        items.filter((item) => item.is_points).reduce((a, item) => a + item.amount, 0)
                    );
                    const ordered = [...lines].sort((a, b) => current.get(b) - current.get(a));
                    const shares = new Map();
                    let left = total;
                    for (const line of ordered.slice(1)) {
                        const share = Math.min(Math.round((total * current.get(line)) / base), current.get(line), left);
                        shares.set(line, share);
                        left -= share;
                    }
                    shares.set(ordered[0], left);
                    let pointsLeft = pointsAmount;
                    for (const line of ordered) {
                        const share = shares.get(line);
                        const gross = line.get_all_prices().priceWithTaxBeforeDiscount;
                        const target = current.get(line) - share;
                        const pointsShare = line === ordered[ordered.length - 1]
                            ? pointsLeft
                            : Math.min(Math.round((pointsAmount * share) / total), pointsLeft);
                        pointsLeft -= pointsShare;
                        line.sc_reward_prev_discount = previous.get(line);
                        line.sc_reward_discount = share;
                        line.sc_reward_points_discount = pointsShare;
                        if (share && gross > 0) {
                            line.set_discount(Math.min(Math.max((1 - target / gross) * 100, 0), 100));
                        }
                    }
                }
                this.sc_redeem = items.map((item) => ({
                    reward_id: item.reward_id,
                    program_id: item.program_id,
                    coupon_id: item.coupon_id,
                    product_id: item.product_id,
                    points: item.points,
                    amount: Math.round(item.amount),
                }));
                return null;
            }

            /** Deshace la conversión: descuentos de antes y el canje de pos_loyalty. */
            scRedeemRevert() {
                if (!this.sc_redeem || this.finalized) {
                    return;
                }
                const redeemed = this.sc_redeem;
                this.sc_redeem = null;
                for (const line of this.get_orderlines()) {
                    if (line.sc_reward_prev_discount !== undefined && line.sc_reward_prev_discount !== null) {
                        line.set_discount(line.sc_reward_prev_discount);
                    }
                    line.sc_reward_prev_discount = undefined;
                    line.sc_reward_discount = 0;
                    line.sc_reward_points_discount = 0;
                }
                for (const item of redeemed) {
                    const reward = this.pos.reward_by_id[item.reward_id];
                    if (!reward) {
                        continue;
                    }
                    const args = item.product_id ? { product: item.product_id } : {};
                    const result = this._applyReward(reward, item.coupon_id, args);
                    if (result !== true && result) {
                        console.warn('Charly Points: no se pudo volver a aplicar el canje', result);
                    }
                }
            }

            /** Al cobrar, la billetera del cliente en la caja queda con el saldo descontado. */
            scRedeemUpdateCache() {
                for (const item of this.sc_redeem || []) {
                    const card = this.pos.couponCache && this.pos.couponCache[item.coupon_id];
                    if (card && item.points) {
                        card.balance = Math.max((card.balance || 0) - item.points, 0);
                    }
                }
            }
        };
    Registries.Model.extend(Order, ScRedeemOrder);

    const ScRedeemPaymentScreen = (PaymentScreen) =>
        class extends PaymentScreen {
            async _isOrderValid(isForceValidate) {
                const order = this.currentOrder;
                // Un intento anterior que no terminó deja la venta convertida: se
                // deshace y se vuelve a convertir con la venta como está ahora.
                order.scRedeemRevert();
                const error = order.scRedeemConvert();
                if (error) {
                    await this.showPopup('ErrorPopup', { title: this.env._t('Canje de puntos o cupón'), body: error });
                    return false;
                }
                const valid = await super._isOrderValid(...arguments);
                if (!valid) {
                    order.scRedeemRevert();
                }
                return valid;
            }
            async validateOrder(isForceValidate) {
                const order = this.currentOrder;
                try {
                    await super.validateOrder(...arguments);
                } finally {
                    if (order && !order.finalized) {
                        order.scRedeemRevert();
                    } else if (order && order.sc_redeem) {
                        order.scRedeemUpdateCache();
                    }
                }
            }
        };
    Registries.Component.extend(PaymentScreen, ScRedeemPaymentScreen);

    // Respaldo: al volver al carro con una venta convertida y sin cobrar, se deshace.
    const ScRedeemProductScreen = (ProductScreen) =>
        class extends ProductScreen {
            setup() {
                super.setup();
                onMounted(() => {
                    const order = this.env.pos.get_order();
                    if (order && order.sc_redeem && !order.finalized) {
                        order.scRedeemRevert();
                    }
                });
            }
        };
    Registries.Component.extend(ProductScreen, ScRedeemProductScreen);

    return { ScRedeemOrder, ScRedeemOrderline, isRedeemEligible };
});
