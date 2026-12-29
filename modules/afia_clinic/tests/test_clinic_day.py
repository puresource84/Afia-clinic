# AUDIT-2026-11-20: a real clinic day, each step done by the role that does it at the clinic.
# The older suites ran everything as the clinic administrator, which hid AF1-AF3.
from datetime import timedelta

from odoo import fields
from odoo.tests import Form, new_test_user, tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestClinicDayByRole(AccountTestInvoicingCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.receptionist = new_test_user(
            cls.env, login='audit_reception', company_id=cls.env.company.id,
            groups='base.group_user,afia_dental_core.group_clinic_receptionist')
        cls.dentist_user = new_test_user(
            cls.env, login='audit_dentist', company_id=cls.env.company.id,
            groups='base.group_user,afia_dental_core.group_clinic_dentist')
        # the accounting fixture runs as an accountant; set up clinic records as superuser
        shifts = cls.env['dental.time.shift'].sudo().create([
            {'shift_type': 'morning', 'start_time': 0.0, 'end_time': 12.0},
            {'shift_type': 'evening', 'start_time': 12.0, 'end_time': 23.5}])
        cls.dentist = cls.env['hr.employee'].sudo().create({
            'name': 'Dr. Audit', 'is_dentist': True, 'user_id': cls.dentist_user.id,
            'time_shift_ids': [(6, 0, shifts.ids)]})
        category = cls.env['treatment.category'].sudo().create({'name': 'General'})
        cls.filling = cls.env['dental.treatment'].sudo().create({
            'name': 'Filling', 'treatment_categ_id': category.id, 'cost': 50.0})

    def _book(self, user, hours_ahead=26):
        start = fields.Datetime.now().replace(minute=0, second=0, microsecond=0) + timedelta(hours=hours_ahead)
        patient = self.env['res.partner'].with_user(user).create(
            {'name': 'Day Patient %s' % hours_ahead, 'mobile': '+964 777 808 5161', 'is_patient': True})
        return self.env['dental.appointment'].with_user(user).create({
            'patient_id': patient.id, 'dentist_id': self.dentist.id,
            'start_datetime': start, 'duration': 0.5})

    def test_af1_receptionist_books_and_both_roles_open_the_appointment(self):
        apt = self._book(self.receptionist)
        self.assertTrue(apt.appointment_no)
        for user in (self.receptionist, self.dentist_user):
            rec = apt.with_user(user)
            rec.invalidate_recordset()
            # the fields the appointment form shows, including the dentist's working hours
            data = rec.read(['state', 'dentist_id', 'time_shift_ids', 'shift_id'])[0]
            self.assertEqual(len(data['time_shift_ids']), 2, user.login)
        apt.with_user(self.receptionist).action_confirm()
        self.assertEqual(apt.state, 'confirmed')

    def test_af3_receptionist_invoices_and_takes_cash_at_the_desk(self):
        apt = self._book(self.receptionist, hours_ahead=30)
        apt.with_user(self.receptionist).action_confirm()
        apt.with_user(self.receptionist).action_flow_arrived()
        apt.with_user(self.dentist_user).write({'treatments': [(6, 0, self.filling.ids)]})
        # the dentist also prescribes; billing it must not need the receptionist to edit the prescription
        medicine = self.env['product.template'].sudo().create(
            {'name': 'Paracetamol 500 mg', 'is_medicine': True, 'list_price': 3.0})
        rx = self.env['dental.prescription'].with_user(self.dentist_user).create({
            'patient_id': apt.patient_id.id, 'appointment_id': apt.id,
            'medicine_ids': [(0, 0, {'medicament_id': medicine.id, 'medicament_form': 'tablet', 'quantity': 2})]})
        apt.with_user(self.dentist_user).action_flow_done()
        self.assertEqual(apt.state, 'done')
        desk = apt.with_user(self.receptionist)
        desk.action_flow_invoice()
        invoice = apt.invoice_ids
        self.assertEqual((invoice.state, invoice.amount_untaxed), ('posted', 56.0))
        self.assertEqual(rx.state, 'invoiced')
        self.assertEqual(invoice.amount_tax, 0.0, 'medicines default to the 0% sales tax')
        action = desk.action_flow_paid()
        self.assertEqual(action['res_model'], 'account.payment.register')
        wizard = Form(self.env['account.payment.register'].with_user(self.receptionist).with_context(action['context']))
        wizard.save()._create_payments()
        self.assertIn(invoice.payment_state, ('paid', 'in_payment'))
        self.assertEqual(apt.flow_state, 'paid')

    def test_unpaid_visit_shows_as_owed(self):
        """18.0.1.2.0: a finished visit nobody took payment for shows what is
        owed on the visit, on the patient file and in Unpaid Visits, and
        stops showing once it is paid."""
        apt = self._book(self.receptionist, hours_ahead=34)
        apt.with_user(self.receptionist).action_confirm()
        apt.with_user(self.receptionist).action_flow_arrived()
        apt.with_user(self.dentist_user).write({'treatments': [(6, 0, self.filling.ids)]})
        apt.with_user(self.dentist_user).action_flow_done()
        desk = apt.with_user(self.receptionist)
        self.assertTrue(desk.is_unpaid)
        self.assertEqual(desk.amount_due, 50.0)
        patient = apt.patient_id.with_user(self.receptionist)
        self.assertEqual((patient.dental_unpaid_visit_count, patient.dental_amount_owed), (1, 50.0))
        self.assertIn(apt, self.env['dental.appointment'].with_user(self.receptionist).search(
            [('is_unpaid', '=', True)]))
        # a next visit for the same patient warns reception about the earlier debt
        nxt = self.env['dental.appointment'].with_user(self.receptionist).create({
            'patient_id': apt.patient_id.id, 'dentist_id': self.dentist.id,
            'start_datetime': apt.start_datetime + timedelta(days=7), 'duration': 0.5})
        self.assertEqual(nxt.patient_amount_owed, 50.0)
        action = desk.action_flow_paid()
        wizard = Form(self.env['account.payment.register'].with_user(self.receptionist).with_context(action['context']))
        wizard.save()._create_payments()
        apt.invalidate_recordset()
        patient.invalidate_recordset()
        self.assertFalse(apt.is_unpaid)
        self.assertEqual(patient.dental_amount_owed, 0.0)
