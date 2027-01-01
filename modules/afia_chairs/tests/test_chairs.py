from datetime import date, timedelta

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestChairs(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.chair_a = cls.env['dental.chair'].create({'name': 'Test Chair A'})
        cls.chair_b = cls.env['dental.chair'].create({'name': 'Test Chair B'})
        cls.dr_one = cls.env['hr.employee'].create(
            {'name': 'Dr. One', 'is_dentist': True, 'default_chair_id': cls.chair_a.id})
        cls.dr_two = cls.env['hr.employee'].create({'name': 'Dr. Two', 'is_dentist': True})
        cls.patient = cls.env['res.partner'].create({'name': 'Chair Patient', 'is_patient': True})
        cls.patient2 = cls.env['res.partner'].create({'name': 'Chair Patient 2', 'is_patient': True})

    def _book(self, dentist, hour, chair=None, **vals):
        values = {'patient_id': self.patient.id, 'dentist_id': dentist.id,
                  'start_datetime': '2030-03-04 %02d:00:00' % hour}
        if chair is not None:
            values['chair_id'] = chair.id
        values.update(vals)
        return self.env['dental.appointment'].create(values)

    def test_dentist_usual_chair_filled_in(self):
        apt = self._book(self.dr_one, 6)
        self.assertEqual(apt.chair_id, self.chair_a)
        self.assertFalse(self._book(self.dr_two, 6).chair_id)

    def test_same_chair_same_time_blocked(self):
        self._book(self.dr_one, 7)
        with self.assertRaises(ValidationError):
            self._book(self.dr_two, 7, chair=self.chair_a, patient_id=self.patient2.id)

    def test_other_chair_or_urgent_allowed(self):
        self._book(self.dr_one, 8)
        other = self._book(self.dr_two, 8, chair=self.chair_b, patient_id=self.patient2.id)
        self.assertEqual(other.chair_id, self.chair_b)
        urgent = self._book(self.dr_two, 8, chair=self.chair_a, patient_id=self.patient2.id,
                            urgency='urgent', start_datetime='2030-03-04 08:30:00')
        self.assertEqual(urgent.chair_id, self.chair_a)

    def test_cancelled_frees_the_chair(self):
        first = self._book(self.dr_one, 9)
        first.state = 'cancelled'
        again = self._book(self.dr_two, 9, chair=self.chair_a, patient_id=self.patient2.id)
        self.assertEqual(again.chair_id, self.chair_a)

    def test_online_slots_skip_busy_chair(self):
        shift = self.env['dental.time.shift'].create({
            'shift_type': 'morning', 'start_time': 9.0, 'end_time': 12.0})
        self.dr_one.time_shift_ids = [(6, 0, shift.ids)]
        day = date.today() + timedelta(days=30)
        Apt = self.env['dental.appointment']
        before = Apt.get_available_slots(self.dr_one.id, day)
        self.assertIn(9.0, before)
        # Dr. Two takes Dr. One's usual chair at 09:00 clinic time.
        start = Apt._local_to_utc(day, 9.0)
        Apt.create({'patient_id': self.patient2.id, 'dentist_id': self.dr_two.id,
                    'chair_id': self.chair_a.id, 'start_datetime': start})
        after = Apt.get_available_slots(self.dr_one.id, day)
        self.assertNotIn(9.0, after)

    def test_receptionist_books_with_usual_chair(self):
        receptionist = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Chair Desk', 'login': 'chair_desk',
            'groups_id': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('afia_dental_core.group_clinic_receptionist').id])]})
        apt = self.env['dental.appointment'].with_user(receptionist).create({
            'patient_id': self.patient.id, 'dentist_id': self.dr_one.id,
            'start_datetime': '2030-03-05 06:00:00'})
        self.assertEqual(apt.chair_id, self.chair_a)
        apt.with_user(receptionist).action_confirm()
        self.assertEqual(apt.state, 'confirmed')
