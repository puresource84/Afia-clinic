from odoo import _, api, fields, models


class DentalAppointmentUnpaid(models.Model):
    """A finished visit that nobody has paid for yet.

    In Basra a patient pays once, at the end of the visit, in cash or by card
    machine. A visit the dentist marks Done but reception never takes payment
    for used to leave no trace: no invoice is made until Take Payment is
    pressed, so nothing showed as owed and the card left the board at
    midnight. These fields make that visit visible on the visit, on the
    patient file and in an Unpaid Visits list.
    """
    _inherit = 'dental.appointment'

    is_unpaid = fields.Boolean(
        string='Unpaid', compute='_compute_is_unpaid', store=True, index=True,
        help='Treatment is finished but the visit is not paid yet.')
    amount_due = fields.Monetary(
        string='Amount Owed', compute='_compute_amount_due',
        currency_field='due_currency_id')
    due_currency_id = fields.Many2one(
        'res.currency', compute='_compute_amount_due')
    patient_amount_owed = fields.Monetary(
        string='Patient Owes (earlier visits)',
        compute='_compute_patient_amount_owed',
        currency_field='due_currency_id')

    @api.depends('state', 'flow_state')
    def _compute_is_unpaid(self):
        for apt in self:
            apt.is_unpaid = apt.state == 'done' and apt.flow_state == 'done'

    def _visit_amount_due(self):
        """What this visit still owes: the open amount of its invoice once it
        is posted, otherwise the price of its treatments."""
        self.ensure_one()
        if not self.is_unpaid:
            return 0.0
        invoices = self.sudo()._get_active_invoices()
        posted = invoices.filtered(lambda m: m.state == 'posted')
        if posted:
            return sum(posted.mapped('amount_residual'))
        if invoices:
            return sum(invoices.mapped('amount_total'))
        return sum(self.sudo().treatments.mapped('cost'))

    @api.depends('is_unpaid', 'treatments', 'invoice_ids')
    def _compute_amount_due(self):
        for apt in self:
            apt.due_currency_id = apt.company_id.currency_id or self.env.company.currency_id
            apt.amount_due = apt._visit_amount_due()

    @api.depends('patient_id')
    def _compute_patient_amount_owed(self):
        for apt in self:
            apt.patient_amount_owed = 0.0
            if not apt.patient_id:
                continue
            earlier = self.sudo().search([
                ('patient_id', '=', apt.patient_id.id),
                ('is_unpaid', '=', True),
                ('id', '!=', apt._origin.id or 0),
            ])
            apt.patient_amount_owed = sum(v._visit_amount_due() for v in earlier)


class ResPartnerUnpaidVisits(models.Model):
    _inherit = 'res.partner'

    dental_unpaid_visit_count = fields.Integer(
        string='Unpaid Visits', compute='_compute_dental_amount_owed')
    dental_amount_owed = fields.Monetary(
        string='Amount Owed', compute='_compute_dental_amount_owed',
        currency_field='dental_owed_currency_id')
    dental_owed_currency_id = fields.Many2one(
        'res.currency', compute='_compute_dental_amount_owed')

    def _compute_dental_amount_owed(self):
        Apt = self.env['dental.appointment'].sudo()
        for partner in self:
            partner.dental_owed_currency_id = self.env.company.currency_id
            visits = Apt.search([('patient_id', '=', partner.id),
                                 ('is_unpaid', '=', True)]) if partner.id else Apt
            partner.dental_unpaid_visit_count = len(visits)
            partner.dental_amount_owed = sum(v._visit_amount_due() for v in visits)

    def action_view_unpaid_visits(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _('Unpaid Visits'),
            'res_model': 'dental.appointment',
            'view_mode': 'list,form',
            'domain': [('patient_id', '=', self.id), ('is_unpaid', '=', True)],
            'target': 'current',
        }
