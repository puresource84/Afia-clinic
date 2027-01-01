"""Watched-folder link to the clinic's imaging devices.

Most dental imaging software, EasyDent included, can save or export each
new image to a folder. Afia reads that folder every minute and files each
image: by the patient number in the file name or the DICOM header, else
to the patient in the chair the device serves, else to the Unfiled Images
list. Imported files move to a "imported" subfolder so nothing is read
twice and nothing is deleted.
"""
import base64
import logging
import mimetypes
import os
import re
import shutil

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .dicom import read_patient_tags

_logger = logging.getLogger(__name__)

IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.bmp', '.tif', '.tiff', '.dcm'}
DONE_DIR = 'imported'
MAX_FILE_MB = 60
MAX_FILES_PER_SCAN = 200


class DentalImagingDevice(models.Model):
    _name = 'dental.imaging.device'
    _description = 'Imaging device (X-ray sensor, camera)'
    _order = 'sequence, id'

    name = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    kind = fields.Selection([
        ('xray', 'Intraoral X-ray sensor'),
        ('pano', 'Panoramic / CBCT'),
        ('camera', 'Intraoral camera'),
        ('other', 'Other'),
    ], required=True, default='xray')
    folder = fields.Char(
        string='Watched folder', required=True,
        help='The folder the imaging software saves or exports new images to, '
             'as seen by the Afia server (e.g. C:\\EasyDent\\Export).')
    chair_id = fields.Many2one(
        'dental.chair', string='Chair',
        help='Images with no patient number go to the patient who is in this chair.')
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    last_scan = fields.Datetime(readonly=True)
    last_result = fields.Char(readonly=True)
    imported_count = fields.Integer(readonly=True)

    # ------------------------------------------------------------------
    @api.model
    def _cron_scan(self):
        for device in self.search([]):
            try:
                with self.env.cr.savepoint():
                    device._scan()
            except Exception as exc:  # noqa: BLE001 - one bad device must not stop the others
                _logger.exception('Afia imaging scan failed for %s', device.name)
                device.write({'last_scan': fields.Datetime.now(), 'last_result': str(exc)[:250]})

    def action_scan_now(self):
        self.ensure_one()
        result = self._scan()
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {'title': self.name, 'message': result, 'type': 'info', 'sticky': False},
        }

    def _scan(self):
        self.ensure_one()
        folder = (self.folder or '').strip()
        if not folder or not os.path.isdir(folder):
            raise UserError(_('The folder %s cannot be read from the Afia server.', folder or '-'))
        done_dir = os.path.join(folder, DONE_DIR)
        os.makedirs(done_dir, exist_ok=True)
        filed = unfiled = skipped = 0
        names = sorted(os.listdir(folder))[:MAX_FILES_PER_SCAN]
        for name in names:
            path = os.path.join(folder, name)
            ext = os.path.splitext(name)[1].lower()
            if not os.path.isfile(path) or ext not in IMAGE_EXTENSIONS:
                continue
            size = os.path.getsize(path)
            if size == 0 or size > MAX_FILE_MB * 1024 * 1024:
                skipped += 1
                continue
            with open(path, 'rb') as fh:
                data = fh.read()
            if self._import_image(name, data):
                filed += 1
            else:
                unfiled += 1
            target = os.path.join(done_dir, name)
            if os.path.exists(target):
                base, extension = os.path.splitext(name)
                target = os.path.join(done_dir, '%s_%s%s' % (
                    base, fields.Datetime.now().strftime('%Y%m%d%H%M%S'), extension))
            shutil.move(path, target)
        result = _('%(filed)s filed to patients, %(unfiled)s waiting in Unfiled Images, %(skipped)s skipped',
                   filed=filed, unfiled=unfiled, skipped=skipped)
        self.write({'last_scan': fields.Datetime.now(), 'last_result': result,
                    'imported_count': self.imported_count + filed + unfiled})
        return result

    # ------------------------------------------------------------------
    def _match_patient(self, filename, data):
        """Returns (patient, appointment, how), strongest evidence first:
        1. the patient ID in the DICOM header, or an Afia number written in
           the file name (PAT-00012, PAT_00012, PAT00012);
        2. the patient in this device's chair right now;
        3. a file name that is exactly an imported patient number (the old
           system's chart number), unless it looks like a camera's own
           counter (IMG_0001, DSC0001), which would file to a stranger."""
        Partner = self.env['res.partner'].sudo()

        def find(number):
            return Partner.search([('is_patient', '=', True), ('patient_no', '=', number)], limit=1)

        base = os.path.splitext(filename)[0]
        strong = []
        if filename.lower().endswith('.dcm'):
            tag = read_patient_tags(data).get('patient_id')
            if tag:
                strong.append(tag)
        for match in re.finditer(r'PAT[\s_\-/]?(\d+)', base, re.I):
            strong.append('PAT/' + match.group(1).zfill(5))
        for number in strong:
            patient = find(number)
            if patient:
                return patient, self._current_visit(patient), 'patient_no'
        if self.chair_id:
            visit = self.env['dental.appointment'].sudo().search([
                ('chair_id', '=', self.chair_id.id),
                ('flow_state', '=', 'in_chair'),
                ('appointment_date', '=', fields.Date.context_today(self)),
            ], order='flow_state_changed_at desc, id desc', limit=1)
            if visit:
                return visit.patient_id, visit, 'chair'
        if not re.match(r'(IMG|DSC|DCIM|PXL|VID|SCAN|IMAGE|PHOTO)', base, re.I):
            for piece in [base] + re.split(r'[\s_.]+', base):
                if re.search(r'\d', piece):
                    patient = find(piece)
                    if patient:
                        return patient, self._current_visit(patient), 'patient_no'
        return Partner.browse(), self.env['dental.appointment'].browse(), False

    def _current_visit(self, patient):
        return self.env['dental.appointment'].sudo().search([
            ('patient_id', '=', patient.id),
            ('appointment_date', '=', fields.Date.context_today(self)),
            ('state', '!=', 'cancelled'),
        ], order='start_datetime desc', limit=1)

    def _import_image(self, filename, data):
        patient, visit, how = self._match_patient(filename, data)
        mimetype = 'application/dicom' if filename.lower().endswith('.dcm') else (
            mimetypes.guess_type(filename)[0] or 'application/octet-stream')
        attachment = self.env['ir.attachment'].sudo().create({
            'name': filename, 'datas': base64.b64encode(data), 'mimetype': mimetype,
        })
        if not patient:
            self.env['dental.imaging.inbox'].sudo().create({
                'attachment_id': attachment.id, 'device_id': self.id, 'name': filename,
            })
            return False
        self.env['dental.imaging.inbox']._file_to_patient(attachment, patient, visit, self, how)
        return True


class DentalImagingInbox(models.Model):
    _name = 'dental.imaging.inbox'
    _description = 'Image waiting to be filed'
    _order = 'create_date desc, id desc'

    name = fields.Char(string='File', readonly=True)
    device_id = fields.Many2one('dental.imaging.device', readonly=True, ondelete='set null')
    attachment_id = fields.Many2one('ir.attachment', readonly=True, ondelete='cascade')
    preview = fields.Binary(related='attachment_id.datas', string='Image')
    is_dicom = fields.Boolean(compute='_compute_is_dicom')
    patient_id = fields.Many2one('res.partner', domain=[('is_patient', '=', True)])
    appointment_id = fields.Many2one(
        'dental.appointment', string='Visit',
        domain="[('patient_id', '=', patient_id), ('state', '!=', 'cancelled')]")
    state = fields.Selection([('new', 'Waiting'), ('filed', 'Filed')], default='new', readonly=True)
    filed_how = fields.Selection([
        ('patient_no', 'Patient number'), ('chair', 'Patient in the chair'), ('manual', 'By hand')],
        readonly=True)

    def _compute_is_dicom(self):
        for rec in self:
            rec.is_dicom = rec.attachment_id.mimetype == 'application/dicom'

    @api.onchange('patient_id')
    def _onchange_patient_pick_visit(self):
        if self.patient_id:
            self.appointment_id = self.env['dental.imaging.device']._current_visit(self.patient_id)

    def action_file(self):
        for rec in self:
            if not rec.patient_id:
                raise UserError(_('Choose the patient first.'))
            self._file_to_patient(rec.attachment_id, rec.patient_id, rec.appointment_id,
                                  rec.device_id, 'manual', inbox=rec)
        return True

    @api.model
    def _file_to_patient(self, attachment, patient, visit, device, how, inbox=None):
        attachment = attachment.sudo()
        attachment.write({'res_model': 'res.partner', 'res_id': patient.id})
        if visit and attachment.mimetype.startswith('image/'):
            visit.sudo().visit_image_ids = [(4, attachment.id)]
        if not device or device.kind in ('xray', 'pano') or attachment.mimetype == 'application/dicom':
            kind = dict(device._fields['kind'].selection).get(device.kind) if device else _('Image')
            self.env['xray.report'].sudo().create({
                'patient_id': patient.id,
                'description': '%s: %s' % (kind, attachment.name),
                'scan_image': attachment.datas,
                'image_filename': attachment.name,
            })
        values = {'state': 'filed', 'filed_how': how, 'patient_id': patient.id,
                  'appointment_id': visit.id if visit else False}
        if inbox:
            inbox.write(values)
        else:
            self.sudo().create(dict(values, name=attachment.name, attachment_id=attachment.id,
                                    device_id=device.id if device else False))
