"""Bring a clinic's patient list in from its old system.

Old clinic systems (EasyDent and the like) can all export a patient list
to Excel or CSV, with headers in English or Arabic. This wizard reads the
file, matches the columns by name, creates the patients, and skips anyone
already in Afia (same patient number, or same name and mobile), so the
import can be run again safely after fixing the sheet.
"""
import base64
import csv
import io
import re
from datetime import date, datetime

from odoo import _, fields, models
from odoo.exceptions import UserError

# Header aliases, compared after lower-casing and stripping spaces/_/-.
COLUMN_ALIASES = {
    'name': ['name', 'patientname', 'fullname', 'patient', 'الاسم', 'اسمالمريض', 'الاسمالكامل', 'المريض'],
    'mobile': ['mobile', 'phone', 'mobileno', 'phoneno', 'tel', 'telephone', 'cell',
               'الموبايل', 'الهاتف', 'رقمالهاتف', 'الجوال', 'رقمالموبايل', 'التلفون'],
    'gender': ['gender', 'sex', 'الجنس'],
    'dob': ['dob', 'birthdate', 'dateofbirth', 'birthday', 'تاريخالميلاد', 'المواليد', 'التولد'],
    'patient_no': ['patientno', 'patientnumber', 'fileno', 'filenumber', 'id', 'code',
                   'رقمالمريض', 'رقمالملف', 'الرقم'],
    'allergies': ['allergies', 'allergy', 'alerts', 'medicalalerts', 'الحساسية', 'حساسية', 'تنبيهات'],
    'notes': ['notes', 'note', 'remarks', 'medicalhistory', 'ملاحظات', 'التاريخالمرضي', 'الملاحظات'],
    'email': ['email', 'mail', 'البريد', 'البريدالالكتروني'],
    'city': ['city', 'address', 'المدينة', 'العنوان'],
}
MALE = {'m', 'male', 'man', 'ذكر', 'ذ', 'رجل'}
FEMALE = {'f', 'female', 'woman', 'انثى', 'أنثى', 'ا', 'امرأة', 'مرأة'}
DATE_FORMATS = ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d', '%d.%m.%Y', '%m/%d/%Y')
# Arabic-Indic and Persian digits, common in sheets typed on Arabic keyboards.
DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')


def _norm_header(value):
    return re.sub(r'[\s_\-\.]+', '', str(value or '')).lower()


def _norm_phone(value):
    digits = re.sub(r'\D', '', str(value or '').translate(DIGITS))
    # 0770..., 964770..., 00964770... all end in the same 10 digits.
    return digits[-10:] if len(digits) >= 10 else digits


class AfiaPatientImport(models.TransientModel):
    _name = 'afia.patient.import'
    _description = 'Import patients from a spreadsheet'

    file = fields.Binary(string='File (Excel or CSV)', required=True)
    filename = fields.Char()
    result = fields.Text(readonly=True)
    state = fields.Selection([('new', 'New'), ('done', 'Done')], default='new')
    created_count = fields.Integer(readonly=True)
    skipped_count = fields.Integer(readonly=True)

    # ------------------------------------------------------------------
    # Reading the file
    # ------------------------------------------------------------------
    def _read_rows(self):
        data = base64.b64decode(self.file or b'')
        name = (self.filename or '').lower()
        if name.endswith(('.xlsx', '.xlsm')) or data[:2] == b'PK':
            try:
                import openpyxl
            except ImportError as exc:
                raise UserError(_('Excel files need the openpyxl library; save the sheet as CSV instead.')) from exc
            wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
            sheet = wb.worksheets[0]
            return [list(row) for row in sheet.iter_rows(values_only=True)]
        if name.endswith('.xls'):
            raise UserError(_('Old .xls files are not supported. Open the file in Excel and save it as .xlsx or CSV.'))
        for encoding in ('utf-8-sig', 'cp1256', 'latin-1'):
            try:
                text = data.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        try:
            dialect = csv.Sniffer().sniff(text[:4096], delimiters=',;\t')
        except csv.Error:
            dialect = csv.excel
        return list(csv.reader(io.StringIO(text), dialect))

    def _map_columns(self, header):
        mapping = {}
        for index, title in enumerate(header):
            key = _norm_header(title)
            for field, aliases in COLUMN_ALIASES.items():
                if field not in mapping and key in aliases:
                    mapping[field] = index
        if 'name' not in mapping:
            raise UserError(_(
                'No patient name column was found. The first row must be the column '
                'titles, with one called "Name" or "الاسم".'))
        return mapping

    @staticmethod
    def _parse_date(value):
        if not value:
            return False
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        text = str(value).translate(DIGITS).strip().split(' ')[0]
        for fmt in DATE_FORMATS:
            try:
                parsed = datetime.strptime(text, fmt).date()
            except ValueError:
                continue
            if parsed.year < 1900 or parsed > date.today():
                return False
            return parsed
        return False

    @staticmethod
    def _parse_gender(value):
        text = str(value or '').strip().lower()
        if text in MALE:
            return 'male'
        if text in FEMALE:
            return 'female'
        return False

    # ------------------------------------------------------------------
    # Import
    # ------------------------------------------------------------------
    def action_import(self):
        self.ensure_one()
        rows = [r for r in self._read_rows() if r and any(str(c or '').strip() for c in r)]
        if len(rows) < 2:
            raise UserError(_('The file has no patient rows under the column titles.'))
        mapping = self._map_columns(rows[0])
        Partner = self.env['res.partner']

        existing = Partner.with_context(active_test=False).search_read(
            [('is_patient', '=', True)], ['name', 'mobile', 'patient_no'])
        known_no = {p['patient_no'] for p in existing if p['patient_no']}
        known_pairs = {(p['name'].strip().lower(), _norm_phone(p['mobile']))
                       for p in existing if p['name']}

        def cell(row, field):
            idx = mapping.get(field)
            if idx is None or idx >= len(row):
                return None
            value = row[idx]
            return value.strip() if isinstance(value, str) else value

        to_create, skipped, duplicates = [], [], []
        for line_no, row in enumerate(rows[1:], start=2):
            name = str(cell(row, 'name') or '').strip()
            if not name:
                skipped.append(_('Row %(row)s: no name', row=line_no))
                continue
            mobile = str(cell(row, 'mobile') or '').translate(DIGITS).strip()
            if mobile.endswith('.0'):  # Excel stores phone numbers as floats
                mobile = mobile[:-2]
            patient_no = str(cell(row, 'patient_no') or '').strip()
            if patient_no.endswith('.0'):
                patient_no = patient_no[:-2]
            pair = (name.lower(), _norm_phone(mobile))
            if (patient_no and patient_no in known_no) or pair in known_pairs:
                duplicates.append(name)
                continue
            vals = {'name': name, 'is_patient': True, 'mobile': mobile or False}
            gender = self._parse_gender(cell(row, 'gender'))
            if gender:
                vals['gender'] = gender
            raw_dob = cell(row, 'dob')
            dob = self._parse_date(raw_dob)
            if dob:
                vals['dob'] = dob
            elif raw_dob:
                skipped.append(_('Row %(row)s: birth date "%(value)s" not understood, '
                                 'patient imported without it', row=line_no, value=raw_dob))
            for field, target in (('allergies', 'allergy_alert'), ('notes', 'clinical_notes'),
                                  ('email', 'email'), ('city', 'city')):
                value = cell(row, field)
                if value:
                    vals[target] = str(value).strip()
            if patient_no:
                vals['patient_no'] = patient_no
                known_no.add(patient_no)
            known_pairs.add(pair)
            to_create.append(vals)

        if to_create:
            Partner.create(to_create)
        lines = [_('%(n)s patients imported.', n=len(to_create))]
        if duplicates:
            lines.append(_('%(n)s already in Afia, skipped: %(names)s',
                           n=len(duplicates), names=', '.join(duplicates[:20])))
        lines += skipped
        self.write({
            'state': 'done',
            'result': '\n'.join(lines),
            'created_count': len(to_create),
            'skipped_count': len(duplicates),
        })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'res_id': self.id,
            'view_mode': 'form',
            'target': 'new',
        }
