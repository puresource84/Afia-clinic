# AUDIT-2026-11-20: the prescription allergy hard stop is a clinical-safety feature that had no tests.
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestAllergyGuard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dentist_user = new_test_user(
            cls.env, login='audit_rx_dentist', company_id=cls.env.company.id,
            groups='base.group_user,afia_dental_core.group_clinic_dentist')
        cls.patient = cls.env['res.partner'].create({'name': 'Allergic Patient', 'is_patient': True})
        cls.penicillin = cls.env.ref('dental_allergy_guard.substance_penicillin', raise_if_not_found=False) or \
            cls.env['dental.allergy.substance'].search([('name', '=', 'Penicillin')], limit=1)
        cls.amox = cls.env['product.template'].create({'name': 'Amoxicillin 500 mg', 'is_medicine': True})
        cls.augmentin_ar = cls.env['product.template'].create({'name': 'أوجمنتين 625', 'is_medicine': True})
        cls.paracetamol = cls.env['product.template'].create({'name': 'Paracetamol 500 mg', 'is_medicine': True})
        dentist = cls.env['hr.employee'].create({'name': 'Dr. Rx', 'is_dentist': True})
        cls.appointment = cls.env['dental.appointment'].create({'patient_id': cls.patient.id, 'dentist_id': dentist.id})

    def _rx(self, medicine, user=None, **extra):
        Rx = self.env['dental.prescription'].with_user(user) if user else self.env['dental.prescription']
        return Rx.create(dict({'patient_id': self.patient.id, 'appointment_id': self.appointment.id, 'medicine_ids': [
            (0, 0, {'medicament_id': medicine.id, 'medicament_form': 'capsule', 'quantity': 1})]}, **extra))

    def test_af2_allergy_can_be_recorded_directly_and_is_audited(self):
        allergy = self.env['dental.patient.allergy'].create({
            'partner_id': self.patient.id, 'substance_id': self.penicillin.id, 'severity': 'severe'})
        self.assertTrue(allergy)
        self.assertIn('Allergy added', self.patient.message_ids[0].body)

    def test_dentist_records_allergy_from_the_patient_form(self):
        self.patient.with_user(self.dentist_user).write({'allergy_ids': [
            (0, 0, {'substance_id': self.penicillin.id, 'severity': 'severe', 'reaction': 'rash'})]})
        self.assertEqual(self.patient.allergy_ids.substance_id, self.penicillin)

    def test_hard_stop_blocks_cross_reactive_medicine_in_english_and_arabic(self):
        self.patient.allergy_ids = [(0, 0, {'substance_id': self.penicillin.id, 'severity': 'severe'})]
        for medicine in (self.amox, self.augmentin_ar):
            with self.assertRaises(ValidationError, msg=medicine.name):
                self._rx(medicine, user=self.dentist_user)
        self.assertTrue(self._rx(self.paracetamol, user=self.dentist_user), 'unrelated medicine is allowed')

    def test_override_with_reason_is_saved_and_logged(self):
        self.patient.allergy_ids = [(0, 0, {'substance_id': self.penicillin.id, 'severity': 'severe'})]
        rx = self._rx(self.amox, user=self.dentist_user, allergy_override_reason='Tolerance test done')
        self.assertTrue(rx)
        self.assertTrue(any('ALLERGY OVERRIDE' in (m.body or '') for m in rx.message_ids))

    def test_adding_a_conflicting_line_later_is_blocked(self):
        self.patient.allergy_ids = [(0, 0, {'substance_id': self.penicillin.id, 'severity': 'severe'})]
        rx = self._rx(self.paracetamol, user=self.dentist_user)
        with self.assertRaises(ValidationError):
            rx.with_user(self.dentist_user).write({'medicine_ids': [
                (0, 0, {'medicament_id': self.amox.id, 'medicament_form': 'capsule', 'quantity': 1})]})

    def test_af7_staff_login_without_email_can_record_allergy_and_override(self):
        no_mail = new_test_user(self.env, login='dentist_no_email', company_id=self.env.company.id,
                                groups='base.group_user,afia_dental_core.group_clinic_dentist')
        no_mail.partner_id.email = False
        self.env['dental.patient.allergy'].with_user(no_mail).create({
            'partner_id': self.patient.id, 'substance_id': self.penicillin.id, 'severity': 'severe'})
        self.assertEqual(self.patient.allergy_ids.substance_id, self.penicillin)
        rx = self._rx(self.amox, user=no_mail, allergy_override_reason='Tolerance test done')
        self.assertTrue(any('ALLERGY OVERRIDE' in (m.body or '') for m in rx.message_ids))

    def test_free_text_alert_also_triggers_the_stop(self):
        self.patient.allergy_alert = 'Allergic to penicillin'
        with self.assertRaises(ValidationError):
            self._rx(self.amox)
