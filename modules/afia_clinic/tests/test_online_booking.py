# AUDIT-2026-11-20: the public booking page end to end (date-only and slot paths), and the demo
# dentists having working hours (AF4).
import re
from datetime import timedelta

from odoo import fields
from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestOnlineBooking(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        shift = cls.env['dental.time.shift'].create({'shift_type': 'morning', 'start_time': 9.0, 'end_time': 13.0})
        cls.dentist = cls.env['hr.employee'].create({
            'name': 'Dr. Online', 'is_dentist': True, 'time_shift_ids': [(6, 0, shift.ids)]})
        # keep other dentists (e.g. demo ones) out of the date-only search
        cls.env['hr.employee'].search([('is_dentist', '=', True), ('id', '!=', cls.dentist.id)]).write(
            {'is_dentist': False})
        cls.day = fields.Date.context_today(cls.dentist) + timedelta(days=3)

    def _token(self):
        page = self.url_open('/dental/book').text
        return re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)

    def _submit(self, **data):
        data.setdefault('patient_mobile', '+964 777 808 5161')
        data['csrf_token'] = self._token()
        return self.url_open('/dental/book/submit', data=data)

    def test_date_only_booking_creates_online_appointment(self):
        direct = self.env['dental.appointment'].get_available_slots(self.dentist.id, self.day)
        res = self._submit(patient_name='Online Date Patient', appointment_date=str(self.day))
        self.assertEqual(res.status_code, 200)
        apt = self.env['dental.appointment'].search([('patient_id.name', '=', 'Online Date Patient')])
        err = re.search(r'alert-danger[^>]*>(.*?)</div>', res.text, re.S)
        self.assertEqual((len(apt), apt.booking_source, apt.dentist_id), (1, 'online', self.dentist),
                         'direct slots %s; page said: %s' % (direct[:3], err and err.group(1).strip()[:150]))

    def test_slot_booking_and_taken_slot(self):
        res = self.url_open('/dental/book/slots?date=%s&dentist_id=%s' % (self.day, self.dentist.id))
        slots = res.json()['slots']
        direct = self.env['dental.appointment'].get_available_slots(self.dentist.id, self.day)
        self.assertTrue(slots, 'HTTP slot map empty; direct call gives %s; response %s' % (direct[:3], res.text[:200]))
        value = slots[0]['value']
        self._submit(patient_name='Online Slot Patient', appointment_date=str(self.day),
                     slot_value=str(value), dentist_id=str(self.dentist.id))
        self.assertEqual(self.env['dental.appointment'].search_count(
            [('patient_id.name', '=', 'Online Slot Patient')]), 1)
        again = self._submit(patient_name='Second Patient', appointment_date=str(self.day),
                             slot_value=str(value), dentist_id=str(self.dentist.id))
        self.assertIn('just taken', again.text)
        self.assertFalse(self.env['dental.appointment'].search_count([('patient_id.name', '=', 'Second Patient')]))

    def test_af4_demo_dentists_have_working_hours(self):
        dentist = self.env.ref('dental_demo_data.dentist_ahmed', raise_if_not_found=False)
        if not dentist:
            self.skipTest('demo data not installed')
        self.assertTrue(dentist.time_shift_ids)
