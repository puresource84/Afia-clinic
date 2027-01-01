# Manhel, 2 Jan 2027: all eleven chart changes. Core chart rules.
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestInteractiveChart(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.patient = cls.env['res.partner'].create({'name': 'Chart Patient', 'is_patient': True})
        cls.Tooth = cls.env['dental.tooth.record']

    def _rec(self, fdi='36', condition='caries', status='existing', surfaces='', **kw):
        vals = {'patient_id': self.patient.id, 'tooth_fdi': fdi, 'condition': condition, 'status': status,
                'surface_mesial': 'M' in surfaces, 'surface_occlusal': 'O' in surfaces,
                'surface_distal': 'D' in surfaces, 'surface_buccal': 'B' in surfaces,
                'surface_lingual': 'L' in surfaces}
        vals.update(kw)
        return self.Tooth.create(vals)

    def test_several_findings_per_tooth(self):
        filling = self._rec(condition='filled', surfaces='O')
        caries = self._rec(condition='caries', surfaces='D')
        self.assertTrue(filling.is_current and caries.is_current)
        findings = self.patient.odontogram_data['36']['findings']
        self.assertEqual({f['condition'] for f in findings}, {'filled', 'caries'})

    def test_same_surface_replaces(self):
        caries = self._rec(condition='caries', surfaces='D')
        filling = self._rec(condition='filled', surfaces='DO')
        self.assertFalse(caries.is_current)
        self.assertTrue(filling.is_current)

    def test_plan_keeps_what_is_in_the_mouth(self):
        caries = self._rec(condition='caries', surfaces='D')
        plan = self._rec(condition='filled', status='planned', surfaces='D')
        self.assertTrue(caries.is_current, 'a plan never hides an existing finding')
        self.assertTrue(plan.is_current)
        replan = self._rec(condition='crown', status='planned')
        self.assertFalse(plan.is_current, 'a new plan on the same tooth replaces the old plan')
        self.assertTrue(replan.is_current and caries.is_current)

    def test_mark_done_keeps_history(self):
        self._rec(condition='caries', surfaces='D')
        plan = self._rec(condition='filled', status='planned', surfaces='D')
        done = plan.action_mark_done()
        self.assertEqual(done.status, 'done')
        self.assertTrue(done.surface_distal)
        self.assertFalse(plan.is_current)
        current = self.patient.tooth_record_ids.filtered('is_current')
        self.assertEqual(current, done, 'done filling replaces the caries and the plan')
        self.assertEqual(len(self.patient.tooth_record_ids), 3)

    def test_chart_on_past_date(self):
        old_day = fields.Date.today() - timedelta(days=30)
        self._rec(fdi='11', condition='caries', record_date=old_day)
        self._rec(fdi='11', condition='crown')
        past = self.patient.dental_chart_on(fields.Date.to_string(old_day + timedelta(days=1)))
        self.assertEqual(past['11']['condition'], 'caries')
        self.assertEqual(self.patient.odontogram_data['11']['condition'], 'crown')
        self.assertFalse(self.patient.dental_chart_on(fields.Date.to_string(old_day - timedelta(days=1))))

    def test_quick_buttons_seeded(self):
        names = self.env['dental.chart.quick.button'].search([]).mapped('name')
        self.assertIn('Root canal', names)
        self.assertIn('MO filling', names)

    def test_perio_skips_missing_teeth(self):
        self._rec(fdi='16', condition='missing')
        self._rec(fdi='26', condition='extracted', status='planned')
        exam = self.env['dental.perio.exam'].create({'patient_id': self.patient.id})
        teeth = exam.reading_ids.mapped('tooth_number')
        self.assertNotIn('16', teeth)
        self.assertIn('26', teeth, 'a planned extraction is still probed')
        self.assertEqual(len(teeth), 27)

    def test_reception_reads_chart_only(self):
        desk = new_test_user(self.env, login='chart_desk',
                             groups='base.group_user,afia_dental_core.group_clinic_receptionist')
        self._rec(condition='caries', surfaces='D', notes='Deep, near pulp')
        patient = self.patient.with_user(desk)
        rights = patient.dental_chart_rights()
        self.assertFalse(rights['can_chart'])
        self.assertFalse(rights['can_plan'])
        panel = patient.dental_tooth_panel('36')
        self.assertEqual(len(panel['history']), 1)
        self.assertEqual(panel['history'][0]['notes'], '')
        self.assertTrue(panel['history'][0]['condition'])
        with self.assertRaises(AccessError):
            self.Tooth.with_user(desk).create({'patient_id': self.patient.id, 'tooth_fdi': '11',
                                               'condition': 'caries'})

    def test_dentist_charts_and_sees_notes(self):
        doc = new_test_user(self.env, login='chart_doc',
                            groups='base.group_user,afia_dental_core.group_clinic_dentist')
        patient = self.patient.with_user(doc)
        self.assertTrue(patient.dental_chart_rights()['can_chart'])
        self.Tooth.with_user(doc).create({'patient_id': self.patient.id, 'tooth_fdi': '36',
                                          'condition': 'caries', 'notes': 'Deep'})
        panel = patient.dental_tooth_panel('36')
        self.assertEqual(panel['history'][0]['notes'], 'Deep')

    def test_book_visit_action(self):
        action = self.patient.action_dental_book_visit()
        self.assertEqual(action['res_model'], 'dental.appointment')
        self.assertEqual(action['context']['default_patient_id'], self.patient.id)
