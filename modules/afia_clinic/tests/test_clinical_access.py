# -*- coding: utf-8 -*-
"""Security check 2027-01-02 (finding H1): patient records must not be
readable by an Odoo login that holds no clinic role.

Before this, prescriptions, X-ray reports, medical questionnaires,
allergies, treatment plans, tooth charts, lab orders, insurance policies
and claims, consent forms and the imaging inbox granted read (and for
consent forms, full) access to base.group_user: every internal user,
including an accountant or any other non-clinic login on the same
database. They now start at the Receptionist role. How much of the
clinical file reception itself sees is decided per user by the clinical
records switch (AFIA-QA-002), not here."""
from odoo.tests import TransactionCase, new_test_user, tagged

PATIENT_MODELS = [
    'dental.prescription',
    'dental.prescription_lines',
    'xray.report',
    'medical.questionnaire',
    'dental.patient.allergy',
    'dental.treatment.plan',
    'dental.treatment.plan.line',
    'dental.tooth.record',
    'dental.lab.order',
    'dental.policy',
    'dental.claim',
    'dental.consent.form',
    'dental.imaging.inbox',
]

# By design (dental_clinical_permissions) reception never opens X-ray reports.
RECEPTION_NEVER = ['xray.report']


@tagged('post_install', '-at_install')
class TestClinicalAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company.id
        cls.bare_user = new_test_user(
            cls.env, login='sec_bare_internal', company_id=company,
            groups='base.group_user')
        cls.receptionist = new_test_user(
            cls.env, login='sec_reception', company_id=company,
            groups='base.group_user,afia_dental_core.group_clinic_receptionist')
        cls.dentist = new_test_user(
            cls.env, login='sec_dentist', company_id=company,
            groups='base.group_user,afia_dental_core.group_clinic_dentist')

    def _can(self, user, model, operation='read'):
        return self.env['ir.model.access'].with_user(user).check(
            model, operation, raise_exception=False)

    def test_login_without_clinic_role_cannot_read_patient_records(self):
        for model in PATIENT_MODELS:
            with self.subTest(model=model):
                self.assertFalse(self._can(self.bare_user, model),
                                 '%s is readable without a clinic role' % model)

    def test_clinic_roles_keep_their_access(self):
        for model in PATIENT_MODELS:
            with self.subTest(model=model):
                self.assertTrue(self._can(self.dentist, model))
                if model not in RECEPTION_NEVER:
                    self.assertTrue(self._can(self.receptionist, model))

    def test_reception_never_reads_xray_reports(self):
        for model in RECEPTION_NEVER:
            self.assertFalse(self._can(self.receptionist, model))

    def test_consent_forms_need_a_clinic_role(self):
        self.assertFalse(self._can(self.bare_user, 'dental.consent.form', 'write'))
        self.assertTrue(self._can(self.receptionist, 'dental.consent.form', 'create'))
        self.assertFalse(self._can(self.receptionist, 'dental.consent.form', 'unlink'))
        self.assertFalse(self._can(self.bare_user, 'dental.consent.template', 'write'))
