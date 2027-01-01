"""Warn the front desk before a patient is registered twice.

The same person registered twice splits their history: allergies on one
file, X-rays on the other. When a new patient's mobile number matches an
existing patient, the form says so before it is saved.
"""
import re

from odoo import _, api, models


def _phone_key(value):
    digits = re.sub(r'\D', '', value or '')
    return digits[-10:] if len(digits) >= 10 else ''


class ResPartnerDuplicate(models.Model):
    _inherit = 'res.partner'

    def _find_patient_duplicates(self):
        self.ensure_one()
        key = _phone_key(self.mobile) or _phone_key(self.phone)
        if not key:
            return self.browse()
        candidates = self.search([
            ('is_patient', '=', True),
            ('id', '!=', self._origin.id or 0),
            '|', ('mobile', 'ilike', key[-7:]), ('phone', 'ilike', key[-7:]),
        ], limit=20)
        return candidates.filtered(
            lambda p: key in (_phone_key(p.mobile), _phone_key(p.phone)))

    @api.onchange('mobile', 'phone')
    def _onchange_warn_duplicate_patient(self):
        if not self.is_patient:
            return
        duplicates = self._find_patient_duplicates()
        if duplicates:
            names = ', '.join('%s (%s)' % (p.name, p.patient_no or '-') for p in duplicates[:5])
            return {'warning': {
                'title': _('This number is already registered'),
                'message': _('Patients with the same mobile number: %s. '
                             'Open the existing file instead of creating a new one, '
                             'unless this is a family member sharing the number.', names),
            }}
