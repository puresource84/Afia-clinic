# Manhel, 1 Jan 2027: a new Afia install starts a 30-day trial licence.
from datetime import timedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestTrialLicence(TransactionCase):

    def test_new_install_starts_30_day_trial(self):
        licence = self.env['itcs.license'].sudo().search([])
        self.assertEqual(len(licence), 1)
        self.assertEqual(licence.clinic_code, 'AFIA-TRIAL')
        self.assertEqual(licence.expiry_date - fields.Date.today(), timedelta(days=30))
        self.assertEqual(licence.state, 'active')

    def test_trial_ends_in_read_only_after_grace(self):
        licence = self.env['itcs.license'].sudo().search([], limit=1)
        desk = new_test_user(self.env, login='trial_desk',
                             groups='base.group_user,afia_dental_core.group_clinic_receptionist')
        Partner = self.env['res.partner'].with_user(desk)
        Partner.create({'name': 'Trial Patient 1', 'is_patient': True})
        licence.expiry_date = fields.Date.today() - timedelta(days=licence.grace_days + 1)
        licence._refresh_read_only_flag()
        with self.assertRaises(UserError):
            Partner.create({'name': 'Trial Patient 2', 'is_patient': True})
        self.assertTrue(Partner.search_count([('name', '=', 'Trial Patient 1')]))
