"""End-of-day cash close.

At closing time the owner wants three numbers: what came in today (cash
and card, as they should match the drawer and the card machine), what
each dentist billed, and which finished visits are still unpaid. This
wizard computes them for one day and prints them on one page.
"""
from odoo import _, api, fields, models


class AfiaDailyClose(models.TransientModel):
    _name = 'afia.daily.close'
    _description = 'Daily cash close'

    date = fields.Date(required=True, default=fields.Date.context_today)
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    line_ids = fields.One2many('afia.daily.close.line', 'close_id', readonly=True)
    payment_line_ids = fields.One2many(
        'afia.daily.close.line', 'close_id', domain=[('kind', '=', 'journal')], readonly=True)
    dentist_line_ids = fields.One2many(
        'afia.daily.close.line', 'close_id', domain=[('kind', '=', 'dentist')], readonly=True)
    unpaid_line_ids = fields.One2many(
        'afia.daily.close.line', 'close_id', domain=[('kind', '=', 'unpaid')], readonly=True)
    total_collected = fields.Monetary(readonly=True)
    total_refunded = fields.Monetary(readonly=True)
    net_collected = fields.Monetary(readonly=True)
    total_invoiced = fields.Monetary(readonly=True)
    total_unpaid = fields.Monetary(readonly=True)
    visits_done = fields.Integer(readonly=True)
    computed = fields.Boolean(readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._compute_close()
        return records

    def _compute_close(self):
        Line = self.env['afia.daily.close.line']
        for close in self:
            close.line_ids.unlink()
            # sudo: a receptionist closes the day but has no access to
            # payments of other journals; the figures are company-scoped.
            payments = self.env['account.payment'].sudo().search([
                ('company_id', '=', close.company_id.id),
                ('date', '=', close.date),
                ('partner_type', '=', 'customer'),
                ('state', 'not in', ('draft', 'canceled', 'rejected')),
            ])
            lines, collected, refunded = [], 0.0, 0.0
            for journal in payments.journal_id:
                jp = payments.filtered(lambda p, j=journal: p.journal_id == j)
                inbound = sum(jp.filtered(lambda p: p.payment_type == 'inbound').mapped('amount_company_currency_signed'))
                outbound = -sum(jp.filtered(lambda p: p.payment_type == 'outbound').mapped('amount_company_currency_signed'))
                collected += inbound
                refunded += outbound
                lines.append({'close_id': close.id, 'kind': 'journal', 'name': journal.name,
                              'count': len(jp), 'amount': inbound - outbound})

            visits = self.env['dental.appointment'].sudo().search([
                ('company_id', '=', close.company_id.id),
                ('appointment_date', '=', close.date),
                ('state', '=', 'done'),
            ])
            invoiced_total = 0.0
            for dentist in visits.dentist_id:
                dv = visits.filtered(lambda v, d=dentist: v.dentist_id == d)
                invoices = dv.invoice_ids.filtered(
                    lambda m: m.state == 'posted' and m.move_type == 'out_invoice')
                billed = sum(invoices.mapped('amount_total_signed'))
                # A finished visit not invoiced yet is still work done today.
                billed += sum(v._visit_amount_due() for v in dv if not v.invoice_ids.filtered(
                    lambda m: m.state == 'posted'))
                invoiced_total += billed
                lines.append({'close_id': close.id, 'kind': 'dentist', 'name': dentist.name,
                              'count': len(dv), 'amount': billed})
            unpaid_total = 0.0
            for visit in visits.filtered('is_unpaid'):
                due = visit._visit_amount_due()
                unpaid_total += due
                lines.append({'close_id': close.id, 'kind': 'unpaid',
                              'name': '%s - %s' % (visit.appointment_no or '', visit.patient_id.name or ''),
                              'count': 1, 'amount': due})
            Line.create(lines)
            close.write({
                'total_collected': collected,
                'total_refunded': refunded,
                'net_collected': collected - refunded,
                'total_invoiced': invoiced_total,
                'total_unpaid': unpaid_total,
                'visits_done': len(visits),
                'computed': True,
            })

    def action_refresh(self):
        self._compute_close()
        return {
            'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
            'view_mode': 'form', 'target': 'new', 'name': _('Daily Cash Close'),
        }

    def action_print(self):
        self._compute_close()
        return self.env.ref('afia_clinic_ops.action_report_daily_close').report_action(self)


class AfiaDailyCloseLine(models.TransientModel):
    _name = 'afia.daily.close.line'
    _description = 'Daily cash close line'
    _order = 'kind, amount desc'

    close_id = fields.Many2one('afia.daily.close', required=True, ondelete='cascade')
    kind = fields.Selection(
        [('journal', 'Payment method'), ('dentist', 'Dentist'), ('unpaid', 'Unpaid visit')],
        required=True)
    name = fields.Char()
    count = fields.Integer()
    amount = fields.Monetary(currency_field='currency_id')
    currency_id = fields.Many2one(related='close_id.currency_id')
