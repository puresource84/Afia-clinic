import os
import shutil
import struct
import tempfile

from odoo import fields
from odoo.tests import TransactionCase, tagged

from odoo.addons.afia_xray_bridge.models.dicom import read_patient_tags

PNG = (b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00'
       b'\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x35\x81\x84'
       b'\x00\x00\x00\x00IEND\xaeB`\x82')


def _elem(group, elem, vr, value):
    if len(value) % 2:
        value += b' '
    return struct.pack('<HH', group, elem) + vr + struct.pack('<H', len(value)) + value


def make_dicom(patient_id, patient_name='DOE^JOHN'):
    ts = b'1.2.840.10008.1.2.1\x00'
    meta = _elem(0x0002, 0x0010, b'UI', ts)
    body = _elem(0x0010, 0x0010, b'PN', patient_name.encode()) + _elem(0x0010, 0x0020, b'LO', patient_id.encode())
    return b'\x00' * 128 + b'DICM' + meta + body + _elem(0x0020, 0x000D, b'UI', b'1.2.3')


@tagged('post_install', '-at_install')
class TestImagingBridge(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.chair = cls.env['dental.chair'].create({'name': 'Imaging Chair'})
        cls.dentist = cls.env['hr.employee'].create(
            {'name': 'Dr. Image', 'is_dentist': True, 'default_chair_id': cls.chair.id})
        cls.patient = cls.env['res.partner'].create({'name': 'Image Patient', 'is_patient': True})
        cls.other = cls.env['res.partner'].create({'name': 'Chair Patient', 'is_patient': True})

    def setUp(self):
        super().setUp()
        self.folder = tempfile.mkdtemp(prefix='afia_img_')
        self.addCleanup(shutil.rmtree, self.folder, True)
        self.device = self.env['dental.imaging.device'].create({
            'name': 'Sensor 1', 'kind': 'xray', 'folder': self.folder, 'chair_id': self.chair.id})

    def _drop(self, name, data=PNG):
        with open(os.path.join(self.folder, name), 'wb') as fh:
            fh.write(data)

    def _visit(self, patient):
        apt = self.env['dental.appointment'].create({
            'patient_id': patient.id, 'dentist_id': self.dentist.id,
            'start_datetime': fields.Datetime.now().replace(minute=0, second=0, microsecond=0)})
        apt.action_confirm()
        apt.action_flow_arrived()
        apt.action_flow_in_chair()
        return apt

    def test_dicom_header_reader(self):
        tags = read_patient_tags(make_dicom('PAT/00042', 'HASAN^ALI'))
        self.assertEqual(tags['patient_id'], 'PAT/00042')
        self.assertEqual(tags['patient_name'], 'HASAN ALI')
        self.assertEqual(read_patient_tags(PNG), {})

    def test_file_name_with_patient_number(self):
        number = self.patient.patient_no            # e.g. PAT/00012
        self._drop('%s_bitewing.png' % number.replace('/', '-'))
        self.device._scan()
        report = self.env['xray.report'].search([('patient_id', '=', self.patient.id)])
        self.assertEqual(len(report), 1)
        self.assertTrue(report.scan_image)
        self.assertFalse(os.path.exists(os.path.join(self.folder, '%s_bitewing.png' % number.replace('/', '-'))))
        self.assertEqual(len(os.listdir(os.path.join(self.folder, 'imported'))), 1)

    def test_no_number_goes_to_patient_in_chair(self):
        visit = self._visit(self.other)
        self._drop('IMG_0001.png')
        self.device._scan()
        self.assertEqual(len(visit.visit_image_ids), 1)
        inbox = self.env['dental.imaging.inbox'].search([('name', '=', 'IMG_0001.png')])
        self.assertEqual(inbox.state, 'filed')
        self.assertEqual(inbox.filed_how, 'chair')
        self.assertEqual(inbox.patient_id, self.other)

    def test_dicom_filed_by_header(self):
        self._drop('scan.dcm', make_dicom(self.patient.patient_no))
        self.device._scan()
        report = self.env['xray.report'].search([('patient_id', '=', self.patient.id)])
        self.assertEqual(report.image_filename, 'scan.dcm')

    def test_unmatched_waits_then_filed_by_hand(self):
        self._drop('unknown.png')
        self.device._scan()
        inbox = self.env['dental.imaging.inbox'].search([('name', '=', 'unknown.png')])
        self.assertEqual(inbox.state, 'new')
        inbox.patient_id = self.patient
        inbox.action_file()
        self.assertEqual(inbox.state, 'filed')
        self.assertEqual(inbox.filed_how, 'manual')
        self.assertTrue(self.env['xray.report'].search([('patient_id', '=', self.patient.id)]))

    def test_bad_folder_recorded_by_cron(self):
        self.device.folder = '/proc/afia-no-folder'
        self.env['dental.imaging.device']._cron_scan()
        self.assertTrue(self.device.last_result)

    def test_imported_chart_number_and_camera_counter(self):
        old = self.env['res.partner'].create({'name': 'Old Chart', 'is_patient': True, 'patient_no': '1001'})
        self._drop('1001_pano.png')
        self._drop('IMG_1001.png')
        self.device._scan()
        self.assertTrue(self.env['xray.report'].search([('patient_id', '=', old.id)]))
        waiting = self.env['dental.imaging.inbox'].search([('name', '=', 'IMG_1001.png')])
        self.assertEqual(waiting.state, 'new')

    def test_non_images_ignored(self):
        self._drop('notes.txt', b'hello')
        self.device._scan()
        self.assertTrue(os.path.exists(os.path.join(self.folder, 'notes.txt')))
