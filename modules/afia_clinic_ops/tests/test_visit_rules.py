from odoo.exceptions import ValidationError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestVisitRules(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.groups_id |= cls.env.ref('afia_dental_core.group_clinic_admin')
        cls.patient = cls.env['res.partner'].create(
            {'name': 'Rule Patient', 'is_patient': True, 'mobile': '07705556677'})
        cls.dentist = cls.env['hr.employee'].create({'name': 'Dr. Rule', 'is_dentist': True})
        category = cls.env['treatment.category'].create({'name': 'General'})
        cls.rct = cls.env['dental.treatment'].create({
            'name': 'Root canal', 'treatment_categ_id': category.id, 'cost': 200.0})
        cls.medicine = cls.env['product.template'].create({
            'name': 'Ibuprofen', 'is_medicine': True, 'list_price': 10.0})

    def _done_visit(self, **vals):
        apt = self.env['dental.appointment'].create(dict({
            'patient_id': self.patient.id, 'dentist_id': self.dentist.id,
            'treatments': [(6, 0, self.rct.ids)],
        }, **vals))
        apt.action_flow_done()
        return apt

    def test_discount_applies_to_treatments_only(self):
        apt = self._done_visit(visit_discount=25.0)
        self.env['dental.prescription'].create({
            'appointment_id': apt.id,
            'medicine_ids': [(0, 0, {'medicament_id': self.medicine.id, 'quantity': 1,
                                         'medicament_form': 'tablet'})],
        })
        self.assertAlmostEqual(apt.amount_due, 150.0)
        apt.action_flow_invoice()
        invoice = apt.invoice_ids
        self.assertAlmostEqual(invoice.amount_untaxed, 150.0 + 10.0)
        with self.assertRaises(ValidationError):
            apt.visit_discount = 120.0

    def test_partial_payment_keeps_visit_owed(self):
        apt = self._done_visit()
        action = apt.action_flow_paid()
        self.env['account.payment.register'].with_context(action['context']).create({
            'amount': 120.0,
        })._create_payments()
        apt.invalidate_recordset()
        self.assertTrue(apt.is_unpaid)
        self.assertAlmostEqual(apt.amount_due, 80.0)
        self.assertAlmostEqual(self.patient.dental_amount_owed, 80.0)

    def test_duplicate_mobile_warns(self):
        new = self.env['res.partner'].new({'is_patient': True, 'mobile': '+964 770 555 6677'})
        result = new._onchange_warn_duplicate_patient()
        self.assertTrue(result and 'warning' in result)
        self.assertIn('Rule Patient', result['warning']['message'])
        other = self.env['res.partner'].new({'is_patient': True, 'mobile': '07801234000'})
        self.assertFalse(other._onchange_warn_duplicate_patient())
