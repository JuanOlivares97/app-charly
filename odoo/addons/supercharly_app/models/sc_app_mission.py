import hashlib
from datetime import datetime, time, timedelta

import pytz
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .image_size import WIDE, size_warning
from .res_config_settings import get_param
from .sc_app_banner import COLOR_RE

TZ = pytz.timezone("America/Santiago")
PAID = ("paid", "done", "invoiced")
ALCOHOL_WORDS = ("licor", "cervez", "vino", "destilad", "pisco", "whisk", "vodka", "espumant", "alcohol")


def local_day(when):
    return pytz.utc.localize(when).astimezone(TZ).date()


def utc_start(day):
    """Las 00:00 de ese día en Chile, en UTC sin zona (como guarda Odoo)."""
    return TZ.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)


class ScAppWeekday(models.Model):
    _name = "sc.app.weekday"
    _description = "Día de la semana (app)"
    _order = "code"

    name = fields.Char(required=True)
    code = fields.Integer(required=True, help="0 = lunes … 6 = domingo")


class ScAppMission(models.Model):
    """Misión: una meta de compra con un premio en Charly Points.

    El encargado la crea y la publica desde aquí. Cada venta de caja con cliente de
    la app mueve el avance (pos_order.py); el premio entra solo a la billetera.
    """

    _name = "sc.app.mission"
    _description = "Misión de la app"
    _order = "sequence, id"

    # Lo que cambia las reglas del juego: queda fijo desde que se publica.
    LOCKED = {
        "goal_type", "target", "min_amount", "product_ids", "categ_ids", "weekday_ids", "company_ids", "date_from",
        "reward_type", "points", "tier_ids", "repeat", "segment", "segment_days", "control_pct",
    }

    name = fields.Char("Título en la app", required=True, help="Hasta 24 caracteres se ve completo en el inicio.")
    description = fields.Text("Descripción", help="Una o dos frases. Se ve en el detalle de la misión.")
    image = fields.Image("Imagen del detalle", max_width=WIDE[0], max_height=WIDE[1],
                         help="Opcional, 1200 × 550 px. Se ve en el detalle de la misión.")
    color = fields.Char("Color del avance", default="#0E1C97", required=True)
    sequence = fields.Integer("Orden", default=10)
    active = fields.Boolean(default=True)
    state = fields.Selection(
        [("draft", "Borrador"), ("published", "Publicada"), ("paused", "Pausada"), ("ended", "Terminada")],
        "Etapa", default="draft", required=True, copy=False, index=True,
    )
    status = fields.Selection(
        [("draft", "Borrador"), ("scheduled", "Programada"), ("live", "Activa"), ("paused", "Pausada"),
         ("ended", "Terminada")],
        "Estado", compute="_compute_status",
    )
    published_at = fields.Datetime("Publicada el", readonly=True, copy=False)
    end_reason = fields.Char("Motivo del término", readonly=True, copy=False)

    goal_type = fields.Selection([
        ("orders", "Hacer un número de compras"),
        ("amount", "Juntar un monto en pesos"),
        ("product_qty", "Llevar unidades de productos o categorías"),
        ("product_amount", "Juntar un monto en productos o categorías"),
    ], "Meta", default="orders", required=True)
    target = fields.Integer("Cuánto debe lograr", default=4, help="Compras, pesos o unidades, según la meta.")
    min_amount = fields.Integer(
        "Monto mínimo por compra",
        help="Lo pagado con IVA, sin tabaco ni lo pagado con puntos. Las compras bajo este monto no cuentan. "
             "0: sin mínimo.")
    product_ids = fields.Many2many("product.product", string="Productos")
    categ_ids = fields.Many2many("product.category", string="Categorías", help="Incluye las subcategorías.")

    reward_type = fields.Selection([("fixed", "Puntos fijos"), ("tiers", "Por escalones")], "Tipo de premio",
                                   default="fixed", required=True)
    points = fields.Integer("Puntos", default=500)
    tier_ids = fields.One2many("sc.app.mission.tier", "mission_id", "Escalones", copy=True)
    repeat = fields.Selection([
        ("once", "Una vez"), ("weekly", "Una vez por semana (lunes a domingo)"), ("monthly", "Una vez por mes"),
    ], "Se puede ganar", default="once", required=True)

    date_from = fields.Date("Inicio", help="Vacío: desde que se publica.")
    date_to = fields.Date("Término", help="Último día que cuenta. Vacío: hasta que se termine a mano.")
    company_ids = fields.Many2many("res.company", string="Locales", help="Vacío: todos los locales.")
    weekday_ids = fields.Many2many("sc.app.weekday", string="Días que cuentan", help="Sin marcar: todos los días.")

    segment = fields.Selection([
        ("all", "Todos"), ("new", "Nuevos en la app"), ("inactive", "Sin comprar hace tiempo"),
    ], "Clientes", default="all", required=True)
    segment_days = fields.Integer(
        "Días", default=30,
        help="Nuevos: registrados hasta estos días antes del inicio, o después. "
             "Sin comprar: ninguna compra identificada en estos días antes del inicio.")
    adults_only = fields.Boolean("Solo mayores de 18", help="Se marca sola si los productos o categorías son de alcohol.")
    control_pct = fields.Integer(
        "Grupo de control (%)", default=10,
        help="Porcentaje de clientes, al azar, que no ve la misión. Sirve para medir si funcionó.")
    max_customers = fields.Integer("Máximo de clientes", help="Cuántos clientes pueden ganar el premio. 0: sin máximo.")
    points_budget = fields.Integer("Presupuesto de puntos", help="Al agotarse, la misión termina sola. 0: sin límite.")
    monthly_cap = fields.Integer("Tope mensual por cliente", compute="_compute_monthly_cap")

    progress_ids = fields.One2many("sc.app.mission.progress", "mission_id", "Avance")
    participant_count = fields.Integer("Participantes", compute="_compute_stats")
    completed_count = fields.Integer("Completadas", compute="_compute_stats")
    points_given = fields.Integer("Puntos entregados", compute="_compute_stats")

    # ------------------------------------------------------------------ cálculos
    @api.model
    def _sc_today(self):
        return local_day(fields.Datetime.now())

    @api.depends("state", "date_from", "date_to")
    def _compute_status(self):
        today = self._sc_today()
        for m in self:
            if m.state in ("published", "paused") and m.date_to and m.date_to < today:
                m.status = "ended"
            elif m.state != "published":
                m.status = m.state
            else:
                m.status = "scheduled" if m.date_from and m.date_from > today else "live"

    def _compute_monthly_cap(self):
        cap = get_param(self.env, "mission_monthly_cap") or 0
        for m in self:
            m.monthly_cap = cap

    def _compute_stats(self):
        Progress = self.env["sc.app.mission.progress"].sudo()
        for m in self:
            domain = [("mission_id", "=", m.id)]
            m.participant_count = len(Progress.read_group(domain + [("value", ">", 0)], ["partner_id"], ["partner_id"]))
            m.completed_count = Progress.search_count(domain + [("completed_at", "!=", False)])
            m.points_given = m._sc_points_given()

    # ------------------------------------------------------------------ validaciones
    @api.onchange("image")
    def _onchange_image(self):
        return size_warning(self.image, WIDE, _("Imagen del detalle"))

    @api.constrains("color")
    def _check_color(self):
        for m in self:
            if not COLOR_RE.match(m.color or ""):
                raise ValidationError(_("El color debe ser como #0E1C97."))

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for m in self:
            if m.date_from and m.date_to and m.date_to < m.date_from:
                raise ValidationError(_("El término no puede ser antes del inicio."))

    @api.constrains("control_pct", "min_amount", "max_customers", "points_budget", "segment_days")
    def _check_numbers(self):
        for m in self:
            if not 0 <= m.control_pct <= 90:
                raise ValidationError(_("El grupo de control va de 0 a 90%."))
            if min(m.min_amount, m.max_customers, m.points_budget, m.segment_days) < 0:
                raise ValidationError(_("Los montos y límites no pueden ser negativos."))

    def _sc_is_alcohol(self):
        self.ensure_one()
        categs = self.categ_ids | self.product_ids.categ_id
        if any(w in (c.complete_name or "").lower() for c in categs for w in ALCOHOL_WORDS):
            return True
        tmpl = self.product_ids.product_tmpl_id
        return "sc_age_restricted" in tmpl._fields and any(tmpl.mapped("sc_age_restricted"))

    def _sc_force_adults(self):
        for m in self:
            if not m.adults_only and m.goal_type.startswith("product") and m._sc_is_alcohol():
                m.adults_only = True

    @api.model_create_multi
    def create(self, vals_list):
        missions = super().create(vals_list)
        missions._sc_force_adults()
        return missions

    def write(self, vals):
        touched = self.LOCKED & set(vals)
        if touched and any(m.state != "draft" for m in self):
            labels = ", ".join(self._fields[f].string for f in sorted(touched))
            raise UserError(_("La misión ya se publicó: no se puede cambiar %s. "
                              "Termínala y duplícala para usar otras reglas.") % labels)
        res = super().write(vals)
        if {"goal_type", "product_ids", "categ_ids", "adults_only"} & set(vals):
            self._sc_force_adults()
        return res

    def unlink(self):
        if self.sudo().progress_ids:
            raise UserError(_("Esta misión ya tiene clientes con avance. Archívala en vez de borrarla."))
        return super().unlink()

    # ------------------------------------------------------------------ botones
    def action_publish(self):
        today = self._sc_today()
        for m in self.filtered(lambda r: r.state == "draft"):
            if m.date_to and m.date_to < today:
                raise UserError(_("La fecha de término ya pasó."))
            if m.goal_type.startswith("product") and not (m.product_ids or m.categ_ids):
                raise UserError(_("Elige los productos o las categorías que cuentan."))
            prizes = m._sc_prizes()
            if not prizes:
                raise UserError(_("Agrega al menos un escalón."))
            if any(target <= 0 or points <= 0 for target, points in prizes):
                raise UserError(_("La meta y los puntos deben ser mayores que cero."))
            if m.points_budget and m.points_budget < min(p for _t, p in prizes):
                raise UserError(_("El presupuesto no alcanza para un premio."))
            m.write({"state": "published", "published_at": fields.Datetime.now(), "end_reason": False})

    def action_pause(self):
        self.filtered(lambda m: m.state == "published").write({"state": "paused"})

    def action_resume(self):
        self.filtered(lambda m: m.state == "paused").write({"state": "published"})

    def action_end(self):
        self.filtered(lambda m: m.state in ("published", "paused")).write(
            {"state": "ended", "end_reason": _("Terminada a mano")})

    def action_draft(self):
        for m in self:
            if m.sudo().progress_ids:
                raise UserError(_("Ya hay clientes con avance. Duplica la misión para cambiar sus reglas."))
            m.write({"state": "draft", "published_at": False, "end_reason": False})

    def action_duplicate(self):
        self.ensure_one()
        new = self.copy({"name": _("%s (copia)") % self.name})
        return {"type": "ir.actions.act_window", "res_model": self._name, "res_id": new.id, "view_mode": "form"}

    def action_view_progress(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("supercharly_app.action_sc_app_mission_progress")
        action["domain"] = [("mission_id", "=", self.id)]
        if self.env.context.get("only_completed"):
            action["domain"].append(("completed_at", "!=", False))
        return action

    def action_view_points(self):
        self.ensure_one()
        action = self.env["ir.actions.actions"]._for_xml_id("supercharly_app.action_sc_app_point_move")
        action["domain"] = [("mission_id", "=", self.id)]
        return action

    def action_report(self):
        self.ensure_one()
        report = self.env["sc.app.mission.report"].create({"mission_id": self.id})
        report._sc_compute()
        return {"type": "ir.actions.act_window", "name": _("Informe de la misión"), "res_model": report._name,
                "res_id": report.id, "view_mode": "form", "target": "new",
                "context": {"dialog_size": "extra-large"}}

    # ------------------------------------------------------------------ reglas
    def _sc_prizes(self):
        """[(meta, puntos)] de menor a mayor. Con premio fijo hay una sola."""
        self.ensure_one()
        if self.reward_type == "fixed":
            return [(self.target, self.points)]
        return [(t.target, t.points) for t in self.tier_ids.sorted("target")]

    def _sc_start(self):
        """Desde cuándo cuentan las compras: nunca antes de publicarla (no es retroactiva)."""
        self.ensure_one()
        published = self.published_at or fields.Datetime.now()
        return max(published, utc_start(self.date_from)) if self.date_from else published

    def _sc_period(self, day):
        """(clave, último día) del período de repetición que contiene ese día."""
        self.ensure_one()
        if self.repeat == "weekly":
            key, last = "%s-W%02d" % tuple(day.isocalendar()[:2]), day + timedelta(days=6 - day.weekday())
        elif self.repeat == "monthly":
            key, last = day.strftime("%Y-%m"), day + relativedelta(day=31)
        else:
            return "once", self.date_to or None
        return key, min(last, self.date_to) if self.date_to else last

    @api.model
    def _sc_live(self, day):
        return self.sudo().search([
            ("state", "=", "published"),
            "|", ("date_from", "=", False), ("date_from", "<=", day),
            "|", ("date_to", "=", False), ("date_to", ">=", day),
        ])

    def _sc_in_control(self, partner_id):
        """Grupo de control: fijo por cliente y misión, sin guardar nada."""
        self.ensure_one()
        digest = hashlib.sha1(("%s:%s" % (self.id, partner_id)).encode()).hexdigest()
        return int(digest[:8], 16) % 100 < self.control_pct

    def _sc_population(self, partner_ids=None):
        """Ids de clientes de la app que cumplen el segmento (incluye el grupo de control)."""
        self.ensure_one()
        start = self._sc_start()
        since = start - timedelta(days=self.segment_days)
        domain = [("x_app_registered", "=", True)]
        if partner_ids is not None:
            domain.append(("id", "in", list(partner_ids)))
        if self.adults_only:
            domain.append(("x_birthdate", "<=", self._sc_today() - relativedelta(years=18)))
        if self.segment == "new":
            domain.append(("x_app_registered_at", ">=", since))
        ids = set(self.env["res.partner"].sudo().search(domain).ids)
        if ids and self.segment == "inactive":
            groups = self.env["pos.order"].sudo().read_group([
                ("partner_id", "in", list(ids)), ("state", "in", PAID),
                ("date_order", ">=", since), ("date_order", "<", start),
            ], ["partner_id"], ["partner_id"])
            ids -= {g["partner_id"][0] for g in groups}
        return ids

    def _sc_visible_for(self, partner):
        self.ensure_one()
        if self._sc_in_control(partner.id) or not self._sc_population([partner.id]):
            return False
        if self.max_customers and self._sc_winner_count() >= self.max_customers:
            return bool(self.env["sc.app.mission.award"].sudo().search_count(
                [("mission_id", "=", self.id), ("partner_id", "=", partner.id)]))
        return True

    def _sc_points_given(self):
        group = self.env["sc.app.mission.award"].sudo().read_group([("mission_id", "in", self.ids)], ["points:sum"], [])
        return int(group[0]["points"] or 0) if group else 0

    def _sc_winner_count(self):
        return len(self.env["sc.app.mission.award"].sudo().read_group(
            [("mission_id", "in", self.ids)], ["partner_id"], ["partner_id"]))

    def _sc_matches(self, product):
        self.ensure_one()
        if product in self.product_ids:
            return True
        path = product.categ_id.parent_path or ""
        return any(c.parent_path and path.startswith(c.parent_path) for c in self.categ_ids)

    def _sc_order_value(self, order):
        """Cuánto aporta una venta a la meta, ya descontado lo que se devolvió después.

        Usa la misma base que los puntos: lo pagado con IVA, sin tabaco ni lo pagado con puntos.
        """
        self.ensure_one()
        app_programs = order._sc_app_app_programs()
        eligible = paid_with_points = product_qty = product_amount = 0.0
        for line in order.lines:
            if line.is_reward_line:
                if line.reward_id.program_id in app_programs:
                    paid_with_points += abs(line.price_subtotal_incl)
                continue
            if order._sc_app_is_tobacco(line.product_id):
                continue
            back = line.refund_orderline_ids.filtered(lambda l: l.order_id.state in PAID)
            amount = line.price_subtotal_incl + sum(back.mapped("price_subtotal_incl"))
            eligible += amount
            if self.goal_type.startswith("product") and self._sc_matches(line.product_id):
                product_qty += line.qty + sum(back.mapped("qty"))
                product_amount += amount
        paid = max(eligible - paid_with_points, 0.0)
        if round(paid) <= 0 or round(paid) < self.min_amount:
            return 0
        if self.goal_type == "orders":
            return 1
        if self.goal_type == "amount":
            return round(paid)
        if self.goal_type == "product_qty":
            return max(round(product_qty, 2), 0)
        return max(round(product_amount * paid / eligible), 0)

    @api.model
    def _sc_apply_order(self, order, partner):
        """Suma una venta al avance de las misiones vigentes ese día y entrega los premios."""
        day = local_day(order.date_order)
        for mission in self._sc_live(day):
            if order.date_order < mission._sc_start():
                continue
            if mission.company_ids and order.company_id not in mission.company_ids:
                continue
            if mission.weekday_ids and day.weekday() not in mission.weekday_ids.mapped("code"):
                continue
            value = mission._sc_order_value(order)
            if value <= 0 or not mission._sc_visible_for(partner):
                continue
            progress = mission._sc_progress(partner, mission._sc_period(day)[0], create=True)
            if order not in progress.entry_ids.pos_order_id:
                progress.write({"entry_ids": [(0, 0, {"pos_order_id": order.id, "value": value})]})
            progress._sc_award(order)

    @api.model
    def _sc_apply_refund(self, originals):
        """Una devolución baja el avance que dio la venta original. Lo ya ganado se mantiene."""
        for entry in self.env["sc.app.mission.entry"].sudo().search([("pos_order_id", "in", originals.ids)]):
            entry.value = entry.progress_id.mission_id._sc_order_value(entry.pos_order_id)

    def _sc_progress(self, partner, period, create=False):
        self.ensure_one()
        Progress = self.env["sc.app.mission.progress"].sudo()
        progress = Progress.search([
            ("mission_id", "=", self.id), ("partner_id", "=", partner.id), ("period", "=", period)], limit=1)
        if not progress and create:
            progress = Progress.create({"mission_id": self.id, "partner_id": partner.id, "period": period})
        return progress

    def _sc_close_if_done(self):
        """Termina sola cuando ya no puede entregar otro premio."""
        self.ensure_one()
        if self.points_budget and self.points_budget - self._sc_points_given() < min(p for _t, p in self._sc_prizes()):
            self.write({"state": "ended", "end_reason": _("Se agotó el presupuesto de puntos")})
        elif (self.max_customers and self.repeat == "once" and self.reward_type == "fixed"
              and self._sc_winner_count() >= self.max_customers):
            self.write({"state": "ended", "end_reason": _("Se llegó al máximo de clientes")})


class ScAppMissionTier(models.Model):
    _name = "sc.app.mission.tier"
    _description = "Escalón de una misión"
    _order = "target, id"

    mission_id = fields.Many2one("sc.app.mission", required=True, ondelete="cascade", index=True)
    target = fields.Integer("Al llegar a", required=True, help="Compras, pesos o unidades, según la meta.")
    points = fields.Integer("Gana (puntos)", required=True, help="Se suma a los escalones anteriores.")

    _sql_constraints = [("target_uniq", "unique(mission_id, target)", "Hay dos escalones con la misma meta.")]

    def _sc_check_draft(self):
        if any(t.mission_id.state != "draft" for t in self):
            raise UserError(_("La misión ya se publicó: no se pueden cambiar sus escalones."))

    @api.model_create_multi
    def create(self, vals_list):
        tiers = super().create(vals_list)
        tiers._sc_check_draft()
        return tiers

    def write(self, vals):
        self._sc_check_draft()
        return super().write(vals)

    def unlink(self):
        self._sc_check_draft()
        return super().unlink()


class ScAppMissionProgress(models.Model):
    """Avance de un cliente en una misión (uno por semana o mes si se repite)."""

    _name = "sc.app.mission.progress"
    _description = "Avance de misión"
    _order = "write_date desc, id desc"
    _rec_name = "mission_id"

    mission_id = fields.Many2one("sc.app.mission", "Misión", required=True, ondelete="cascade", index=True)
    partner_id = fields.Many2one("res.partner", "Cliente", required=True, ondelete="cascade", index=True)
    period = fields.Char("Período", required=True, default="once")
    entry_ids = fields.One2many("sc.app.mission.entry", "progress_id", "Compras que cuentan")
    award_ids = fields.One2many("sc.app.mission.award", "progress_id", "Premios")
    value = fields.Float("Avance", compute="_compute_value", store=True)
    awarded_points = fields.Integer("Puntos ganados", compute="_compute_awarded", store=True)
    completed_at = fields.Datetime("Completada el", readonly=True)

    _sql_constraints = [
        ("period_uniq", "unique(mission_id, partner_id, period)", "El cliente ya tiene avance en ese período."),
    ]

    @api.depends("entry_ids.value")
    def _compute_value(self):
        for p in self:
            p.value = sum(p.entry_ids.mapped("value"))

    @api.depends("award_ids.points")
    def _compute_awarded(self):
        for p in self:
            p.awarded_points = sum(p.award_ids.mapped("points"))

    def _sc_cap_left(self):
        """Puntos de misiones que el cliente todavía puede ganar este mes (None: sin tope)."""
        cap = get_param(self.env, "mission_monthly_cap") or 0
        if cap <= 0:
            return None
        month = utc_start(local_day(fields.Datetime.now()).replace(day=1))
        group = self.env["sc.app.point.move"].sudo().read_group([
            ("partner_id", "=", self.partner_id.id), ("mission_id", "!=", False), ("date", ">=", month),
        ], ["points:sum"], [])
        return max(cap - int(group[0]["points"] or 0), 0) if group else cap

    def _sc_award(self, order):
        """Entrega los premios alcanzados. Cada uno una sola vez (sc.app.mission.award)."""
        self.ensure_one()
        mission = self.mission_id
        prizes = mission._sc_prizes()
        given = set(self.award_ids.mapped("target"))
        won = [(t, p) for t, p in prizes if t not in given and self.value >= t]
        if not won:
            return
        for target, points in won:
            limits = [points]
            if mission.points_budget:
                limits.append(max(mission.points_budget - mission._sc_points_given(), 0))
            cap_left = self._sc_cap_left()
            if cap_left is not None:
                limits.append(cap_left)
            amount, move = min(limits), self.env["sc.app.point.move"]
            if amount > 0:
                card = self.env["loyalty.card"]._sc_wallet_card(self.partner_id)
                move = card._sc_add_points(
                    amount, "bonus", name=_("Misión: %s") % mission.name, mission_id=mission.id,
                    pos_order_id=order.id, company_id=order.company_id.id)
            self.write({"award_ids": [(0, 0, {"target": target, "points": amount, "move_id": move.id})]})
        if not self.completed_at and len(self.award_ids) >= len(prizes):
            self.completed_at = fields.Datetime.now()
        mission._sc_close_if_done()


class ScAppMissionEntry(models.Model):
    _name = "sc.app.mission.entry"
    _description = "Compra que cuenta para una misión"
    _order = "id desc"

    progress_id = fields.Many2one("sc.app.mission.progress", required=True, ondelete="cascade", index=True)
    pos_order_id = fields.Many2one("pos.order", "Venta", required=True, ondelete="cascade", index=True)
    value = fields.Float("Aporta")

    _sql_constraints = [("order_uniq", "unique(progress_id, pos_order_id)", "La venta ya cuenta para esta misión.")]


class ScAppMissionAward(models.Model):
    _name = "sc.app.mission.award"
    _description = "Premio entregado de una misión"
    _order = "id desc"

    progress_id = fields.Many2one("sc.app.mission.progress", required=True, ondelete="cascade", index=True)
    mission_id = fields.Many2one(related="progress_id.mission_id", store=True, index=True)
    partner_id = fields.Many2one(related="progress_id.partner_id", store=True, index=True)
    target = fields.Integer("Meta")
    points = fields.Integer("Puntos entregados", help="Puede ser menos que el premio si el cliente llegó al tope del mes.")
    move_id = fields.Many2one("sc.app.point.move", "Movimiento", ondelete="set null", index=True)

    _sql_constraints = [("target_uniq", "unique(progress_id, target)", "Ese premio ya se entregó.")]
