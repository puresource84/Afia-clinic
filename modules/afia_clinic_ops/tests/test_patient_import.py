import base64
import io

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestPatientImport(TransactionCase):

    def _run(self, content, filename):
        wizard = self.env['afia.patient.import'].create({
            'file': base64.b64encode(content), 'filename': filename})
        wizard.action_import()
        return wizard

    def test_csv_arabic_headers(self):
        csv_text = (
            'الاسم,الموبايل,الجنس,تاريخ الميلاد,الحساسية\n'
            'علي حسن,07701234567,ذكر,15/03/1985,بنسلين\n'
            'زينب كاظم,٠٧٨٠١١١٢٢٢٣,أنثى,1990-07-01,\n'
        )
        wizard = self._run(csv_text.encode('utf-8'), 'patients.csv')
        self.assertEqual(wizard.created_count, 2)
        ali = self.env['res.partner'].search([('name', '=', 'علي حسن')])
        self.assertTrue(ali.is_patient)
        self.assertTrue(ali.patient_no)
        self.assertEqual(ali.gender, 'male')
        self.assertEqual(str(ali.dob), '1985-03-15')
        self.assertEqual(ali.allergy_alert, 'بنسلين')
        zainab = self.env['res.partner'].search([('name', '=', 'زينب كاظم')])
        self.assertEqual(zainab.mobile, '07801112223')
        self.assertEqual(zainab.gender, 'female')

    def test_reimport_skips_existing(self):
        content = b'Name,Mobile\nSara Ahmed,07709998877\n'
        self._run(content, 'a.csv')
        wizard = self._run(content.replace(b'0770', b'+964770'), 'a.csv')
        self.assertEqual(wizard.created_count, 0)
        self.assertEqual(wizard.skipped_count, 1)
        self.assertEqual(self.env['res.partner'].search_count([('name', '=', 'Sara Ahmed')]), 1)

    def test_xlsx_with_patient_number_and_bad_date(self):
        import openpyxl
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Patient No', 'Full Name', 'Phone', 'Birth Date'])
        ws.append([1001, 'Omar Salih', 7712223344, 'not a date'])
        ws.append([None, None, None, None])
        stream = io.BytesIO()
        wb.save(stream)
        wizard = self._run(stream.getvalue(), 'export.xlsx')
        self.assertEqual(wizard.created_count, 1)
        omar = self.env['res.partner'].search([('name', '=', 'Omar Salih')])
        self.assertEqual(omar.patient_no, '1001')
        self.assertFalse(omar.dob)
        self.assertIn('not a date', wizard.result)

    def test_missing_name_column(self):
        from odoo.exceptions import UserError
        with self.assertRaises(UserError):
            self._run(b'Mobile\n0770\n', 'x.csv')
