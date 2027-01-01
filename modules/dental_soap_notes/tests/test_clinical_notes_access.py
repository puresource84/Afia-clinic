from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestClinicalNotesAccess(TransactionCase):
    """AFIA-QA-002: reception reads clinical notes only when the clinic
    administrator allows it for that person (Manhel, 1 Jan 2027: per user)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Users = cls.env['res.users'].with_context(no_reset_password=True)

        def user(login, group):
            return Users.create({'name': login, 'login': login, 'groups_id': [
                (6, 0, [cls.env.ref('base.group_user').id, cls.env.ref(group).id])]})
        cls.reception = user('notes_reception', 'afia_dental_core.group_clinic_receptionist')
        cls.reception2 = user('notes_reception2', 'afia_dental_core.group_clinic_receptionist')
        cls.admin = user('notes_admin', 'afia_dental_core.group_clinic_admin')
        cls.dentist_user = user('notes_dentist', 'afia_dental_core.group_clinic_dentist')
        dentist = cls.env['hr.employee'].create({'name': 'Dr. Notes', 'is_dentist': True})
        patient = cls.env['res.partner'].create({'name': 'Notes Patient', 'is_patient': True})
        cls.apt = cls.env['dental.appointment'].create({
            'patient_id': patient.id, 'dentist_id': dentist.id,
            'start_datetime': '2030-05-06 06:00:00'})
        cls.note = cls.env['dental.soap.note'].create({'appointment_id': cls.apt.id})

    def test_reception_blocked_by_default(self):
        self.assertFalse(self.reception.afia_read_clinical_notes)
        with self.assertRaises(AccessError):
            self.note.with_user(self.reception).read(['appointment_id'])
        # The appointment form still opens and shows the count.
        data = self.apt.with_user(self.reception).read(['soap_note_count'])[0]
        self.assertEqual(data['soap_note_count'], 1)

    def test_admin_allows_one_receptionist_read_only(self):
        self.reception.with_user(self.admin).write({'afia_read_clinical_notes': True})
        self.assertTrue(self.reception.afia_read_clinical_notes)
        self.note.with_user(self.reception).read(['appointment_id'])
        with self.assertRaises(AccessError):
            self.note.with_user(self.reception).write({'state': 'draft'})
        # The other receptionist is still blocked.
        with self.assertRaises(AccessError):
            self.note.with_user(self.reception2).read(['appointment_id'])
        # Taking it back blocks again.
        self.reception.with_user(self.admin).write({'afia_read_clinical_notes': False})
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            self.note.with_user(self.reception).read(['appointment_id'])

    def test_only_admin_can_change_it(self):
        with self.assertRaises(AccessError):
            self.reception.with_user(self.reception).write({'afia_read_clinical_notes': True})
        with self.assertRaises(AccessError):
            self.reception.with_user(self.dentist_user).write({'afia_read_clinical_notes': True})

    def test_dentist_keeps_access(self):
        self.note.with_user(self.dentist_user).read(['appointment_id'])
