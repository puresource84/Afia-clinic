# Manhel, 2 Jan 2027: plan from the chart; tooth notes follow the switch.
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestChartPlan(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.patient = cls.env['res.partner'].create({'name': 'Plan Patient', 'is_patient': True})
        cls.treatment = cls.env['dental.treatment'].create({'name': 'Root canal test', 'cost': 150000})
        cls.dentist = new_test_user(cls.env, login='plan_doc',
                                    groups='base.group_user,afia_dental_core.group_clinic_dentist')
        cls.desk = new_test_user(cls.env, login='plan_desk',
                                 groups='base.group_user,afia_dental_core.group_clinic_receptionist')

    def test_add_to_plan_from_chart(self):
        patient = self.patient.with_user(self.dentist)
        self.assertTrue(patient.dental_chart_rights()['can_plan'])
        res = patient.dental_add_to_plan(['36', '46'], 'root_canal', [], self.treatment.id)
        plan = self.env['dental.treatment.plan'].browse(res['plan_id'])
        self.assertEqual(len(plan.line_ids), 2)
        self.assertEqual(plan.total_cost, 300000)
        self.assertEqual(set(plan.line_ids.mapped('tooth_label')), {'36', '46'})
        recs = self.env['dental.tooth.record'].browse(res['tooth_record_ids'])
        self.assertEqual(set(recs.mapped('status')), {'planned'})
        panel = patient.dental_tooth_panel('36')
        self.assertEqual(len(panel['plan_lines']), 1)
        self.assertTrue(panel['plan_lines'][0]['cost_label'])
        # Second call reuses the open plan.
        res2 = patient.dental_add_to_plan(['11'], 'crown', [], False)
        self.assertEqual(res2['plan_id'], plan.id)

    def test_plan_session_done_turns_chart_done(self):
        res = self.patient.dental_add_to_plan(['36'], 'root_canal', [], self.treatment.id)
        plan = self.env['dental.treatment.plan'].browse(res['plan_id'])
        plan.line_ids.state = 'done'
        current = self.patient.tooth_record_ids.filtered('is_current')
        self.assertEqual(current.status, 'done')
        self.assertEqual(current.plan_line_id, plan.line_ids)

    def test_mark_done_on_chart_closes_session(self):
        res = self.patient.dental_add_to_plan(['36'], 'root_canal', [], self.treatment.id)
        planned = self.env['dental.tooth.record'].browse(res['tooth_record_ids'])
        planned.action_mark_done()
        self.assertEqual(planned.plan_line_id.state, 'done')

    def test_reception_tooth_notes_follow_switch(self):
        self.env['dental.tooth.record'].create({
            'patient_id': self.patient.id, 'tooth_fdi': '21', 'condition': 'caries', 'notes': 'Sensitive'})
        Tooth = self.env['dental.tooth.record'].with_user(self.desk)
        rec = Tooth.search([('patient_id', '=', self.patient.id)])
        with self.assertRaises(AccessError):
            rec.read(['notes'])
        self.assertEqual(self.patient.with_user(self.desk).dental_tooth_panel('21')['history'][0]['notes'], '')
        self.desk.groups_id = [(4, self.env.ref('dental_soap_notes.group_read_clinical_notes').id)]
        rec.invalidate_recordset()
        self.assertEqual(rec.read(['notes'])[0]['notes'], 'Sensitive')
        self.assertEqual(self.patient.with_user(self.desk).dental_tooth_panel('21')['history'][0]['notes'], 'Sensitive')
        self.assertFalse(self.patient.with_user(self.desk).dental_chart_rights()['can_chart'])
