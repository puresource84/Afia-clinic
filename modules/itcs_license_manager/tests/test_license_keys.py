# Manhel, 2 Jan 2027: keep fixed-date keys and add activation keys that carry
# only a length; the paid period starts the day the clinic enters the key.
from datetime import timedelta
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.itcs_license_manager import license_codes

SECRET = b"test-secret-for-afia-licence-tests"
CODE = "AFIA-TESTCLINIC"


@tagged('post_install', '-at_install')
class TestLicenseKeys(TransactionCase):

    def setUp(self):
        super().setUp()
        patcher = patch('odoo.addons.itcs_license_manager.models.itcs_license._LICENSE_SECRET', SECRET)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.today = fields.Date.context_today(self.env['itcs.license'])
        self.licence = self.env['itcs.license'].sudo().search([], limit=1)
        self.licence.write({'clinic_code': CODE, 'expiry_date': self.today + timedelta(days=20)})
        self.licence.renewal_ids.unlink()
        self.env['ir.config_parameter'].sudo().set_param('itcs_license.last_seen', False)

    def _activation(self, length, code=CODE, nonce=None):
        return license_codes.make_activation_key(SECRET, code, length, nonce=nonce)

    def test_fixed_date_key_still_works(self):
        target = self.today + timedelta(days=200)
        key = license_codes.make_date_key(SECRET, CODE, target)
        self.assertEqual(self.licence.action_apply_renewal_code(key), target)
        self.assertEqual(self.licence.expiry_date, target)
        self.assertEqual(self.licence.renewal_ids.key_type, 'date')
        with self.assertRaises(UserError):
            self.licence.action_apply_renewal_code(key)

    def test_activation_key_starts_today_during_trial(self):
        key = self._activation('12M')
        new_expiry = self.licence.action_apply_renewal_code(key)
        self.assertEqual(new_expiry, self.today + relativedelta(months=12) - timedelta(days=1))
        self.assertEqual(self.licence.renewal_ids.period_start, self.today)
        self.assertEqual(self.licence.state, 'active')

    def test_activation_key_after_running_paid_period(self):
        paid_end = self.today + timedelta(days=40)
        self.licence.action_apply_renewal_code(license_codes.make_date_key(SECRET, CODE, paid_end))
        self.licence.action_apply_renewal_code(self._activation('30D'))
        self.assertEqual(self.licence.expiry_date, paid_end + timedelta(days=30))

    def test_activation_key_after_expiry_starts_today(self):
        self.licence.action_apply_renewal_code(
            license_codes.make_date_key(SECRET, CODE, self.today + timedelta(days=25)))
        self.licence.expiry_date = self.today - timedelta(days=30)
        self.licence._refresh_read_only_flag()
        self.assertEqual(self.licence.state, 'read_only')
        self.licence.action_apply_renewal_code(self._activation('1M'))
        self.assertEqual(self.licence.expiry_date, self.today + relativedelta(months=1) - timedelta(days=1))
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_param('itcs_license.read_only'), '0')

    def test_activation_key_works_once(self):
        key = self._activation('6M')
        self.licence.action_apply_renewal_code(key)
        with self.assertRaisesRegex(UserError, 'already been used'):
            self.licence.action_apply_renewal_code(key)

    def test_refused_keys(self):
        with self.assertRaises(UserError):
            self.licence.action_apply_renewal_code(self._activation('12M', code='AFIA-OTHER'))
        other = license_codes.make_activation_key(b"not-the-itcs-secret", CODE, '12M')
        with self.assertRaises(UserError):
            self.licence.action_apply_renewal_code(other)
        good = self._activation('12M')
        tampered = good[:-1] + ('A' if good[-1] != 'A' else 'B')
        with self.assertRaises(UserError):
            self.licence.action_apply_renewal_code(tampered)
        with self.assertRaises(ValueError):
            license_codes.make_activation_key(SECRET, CODE, '99Y')

    def test_clock_rollback_does_not_revive_licence(self):
        self.licence.expiry_date = self.today + timedelta(days=5)
        # The database has already seen a date 20 days ahead, then the PC clock was turned back.
        self.env['ir.config_parameter'].sudo().set_param(
            'itcs_license.last_seen', fields.Date.to_string(self.today + timedelta(days=20)))
        self.licence.invalidate_recordset(['state', 'days_to_expiry'])
        self.assertEqual(self.licence.state, 'read_only')
        self.licence._refresh_read_only_flag()
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_param('itcs_license.read_only'), '1')
        # The cron never moves the remembered day backwards.
        self.env['itcs.license'].sudo().cron_check_licenses()
        self.assertEqual(self.env['ir.config_parameter'].sudo().get_param('itcs_license.last_seen'),
                         fields.Date.to_string(self.today + timedelta(days=20)))

    def test_clinic_admin_activates_key_while_read_only(self):
        admin = new_test_user(self.env, login='key_admin',
                              groups='base.group_user,afia_dental_core.group_clinic_admin')
        self.licence.expiry_date = self.today - timedelta(days=30)
        self.licence._refresh_read_only_flag()
        wizard = self.env['itcs.license.activate.wizard'].with_user(admin).create(
            {'code': self._activation('12M')})
        result = wizard.action_activate()
        self.assertEqual(result['params']['type'], 'success')
        self.assertEqual(self.licence.expiry_date, self.today + relativedelta(months=12) - timedelta(days=1))
        # Clinic staff still cannot open the licence record itself.
        with self.assertRaises(Exception):
            self.env['itcs.license'].with_user(admin).search([]).read(['clinic_code'])
