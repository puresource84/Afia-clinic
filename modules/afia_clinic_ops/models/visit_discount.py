"""A discount on the dentist's fee for one visit.

Basra dentists often lower the fee for a relative, a colleague or a
patient paying for a long treatment. Take Payment posts the invoice at
once, so the discount has to be set on the visit before payment; it is
applied to the treatment lines of the visit invoice (medicines keep
their price) and to the amount shown as owed before the invoice exists.
"""
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class DentalAppointmentDiscount(models.Model):
    _inherit = 'dental.appointment'

    visit_discount = fields.Float(
        string='Discount (%)', digits=(5, 2), default=0.0, tracking=True,
        help='Discount on the treatments of this visit, applied when the '
             'invoice is made. Medicines keep their price.')

    @api.constrains('visit_discount')
    def _check_visit_discount(self):
        for apt in self:
            if not 0.0 <= apt.visit_discount <= 100.0:
                raise ValidationError(_('The discount must be between 0 and 100%.'))

    def _get_visit_invoice_line_vals(self):
        lines, prescriptions = super()._get_visit_invoice_line_vals()
        if self.visit_discount:
            service = self._get_dental_service_product()
            for _cmd, _id, vals in lines:
                if vals.get('product_id') == service.id:
                    vals['discount'] = self.visit_discount
        return lines, prescriptions

    def _visit_amount_due(self):
        due = super()._visit_amount_due()
        if due and self.visit_discount and not self.sudo()._get_active_invoices():
            due = due * (100.0 - self.visit_discount) / 100.0
        return due


class DentalAppointmentPaymentDate(models.Model):
    _inherit = 'dental.appointment'

    def action_flow_paid(self):
        """Date the desk payment on the clinic's own calendar day, not the
        server's (UTC) or a staff member's unset time zone, so a payment
        taken late in the evening counts in that day's cash close."""
        action = super().action_flow_paid()
        if isinstance(action, dict):
            clinic_today = fields.Date.context_today(
                self.with_context(tz=self._clinic_tz().zone))
            action['context'] = dict(action.get('context') or {},
                                     default_payment_date=clinic_today)
        return action
