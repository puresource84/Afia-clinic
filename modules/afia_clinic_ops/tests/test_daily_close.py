from odoo import fields
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestDailyClose(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id |= cls.env.ref('afia_dental_core.group_clinic_admin')
        cls.patient = cls.env['res.partner'].create({'name': 'Close Patient', 'is_patient': True})
        cls.patient2 = cls.env['res.partner'].create({'name': 'Owing Patient', 'is_patient': True})
        cls.dentist = cls.env['hr.employee'].create({'name': 'Dr. Close', 'is_dentist': True})
        category = cls.env['treatment.category'].create({'name': 'General'})
        cls.filling = cls.env['dental.treatment'].create({
            'name': 'Filling', 'treatment_categ_id': category.id, 'cost': 50.0})

    def _visit(self, patient, hour):
        now = fields.Datetime.now().replace(hour=hour, minute=0, second=0, microsecond=0)
        apt = self.env['dental.appointment'].create({
            'patient_id': patient.id, 'dentist_id': self.dentist.id,
            'start_datetime': now, 'treatments': [(6, 0, self.filling.ids)],
        })
        apt.action_flow_done()
        return apt

    def test_close_counts_cash_dentist_and_unpaid(self):
        paid = self._visit(self.patient, 6)
        action = paid.action_flow_paid()
        invoice = paid.invoice_ids
        self.env['account.payment.register'].with_context(action['context']).create({
            'amount': invoice.amount_residual,
            'payment_date': paid.appointment_date,
        })._create_payments()
        self.assertEqual(invoice.payment_state in ('paid', 'in_payment'), True)
        unpaid = self._visit(self.patient2, 7)
        self.assertTrue(unpaid.is_unpaid)

        close = self.env['afia.daily.close'].create({'date': paid.appointment_date})
        self.assertEqual(close.visits_done, 2)
        self.assertAlmostEqual(close.net_collected, invoice.amount_total)
        self.assertAlmostEqual(close.total_unpaid, 50.0)
        self.assertEqual(len(close.unpaid_line_ids), 1)
        dentist_line = close.dentist_line_ids
        self.assertEqual(dentist_line.count, 2)
        self.assertAlmostEqual(dentist_line.amount, invoice.amount_total + 50.0)
        # The printed page renders.
        html = self.env['ir.actions.report']._render_qweb_html(
            'afia_clinic_ops.report_daily_close', close.ids)[0]
        self.assertIn(b'Daily Cash Close', html)

    def test_empty_day(self):
        close = self.env['afia.daily.close'].create({'date': '2020-01-01'})
        self.assertEqual(close.visits_done, 0)
        self.assertEqual(close.net_collected, 0)

    def test_desk_payment_dated_on_clinic_day(self):
        apt = self._visit(self.patient, 8)
        action = apt.action_flow_paid()
        clinic_today = fields.Date.context_today(
            apt.with_context(tz=apt._clinic_tz().zone))
        self.assertEqual(action['context']['default_payment_date'], clinic_today)
