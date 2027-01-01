"""Daily automatic backup of the clinic database and its files.

A clinic runs Afia on one PC; if that disk dies, every patient file goes
with it. This keeps a dated zip (database + attachments, the same format
as Odoo's database manager backup, so it restores with the standard
"Restore Database" screen) in a local folder every night, copies it to a
second folder (a USB disk or another drive) when one is set, and removes
backups older than the number of days to keep.
"""
import glob
import json
import logging
import os
import shutil
import subprocess
import tempfile
import time
from datetime import timedelta

from odoo import _, api, fields, models, tools
from odoo.exceptions import UserError
from odoo.service import db as db_service
from odoo.tools import misc, osutil

from . import backup_crypto

_logger = logging.getLogger(__name__)

PARAM_DIR = 'afia_backup.directory'
PARAM_COPY_DIR = 'afia_backup.copy_directory'
PARAM_KEEP_DAYS = 'afia_backup.keep_days'
DEFAULT_KEEP_DAYS = 14
# Never delete the newest few, however old they are: a clinic closed for
# a month must still have its last good backups when it reopens.
MIN_KEPT = 3
# Security check 2027-01-02 (H2): the backup password lives in odoo.conf,
# never in the database, so a copied backup never carries its own key.
CONF_PASSWORD = 'afia_backup_password'


class AfiaBackup(models.Model):
    _name = 'afia.backup'
    _description = 'Clinic backup'
    _order = 'create_date desc, id desc'

    name = fields.Char(string='File', readonly=True)
    state = fields.Selection(
        [('done', 'Done'), ('failed', 'Failed')], readonly=True, required=True)
    size_mb = fields.Float(string='Size (MB)', digits=(12, 1), readonly=True)
    path = fields.Char(string='Saved in', readonly=True)
    copy_path = fields.Char(string='Second copy in', readonly=True)
    message = fields.Text(readonly=True)
    encrypted = fields.Boolean(
        readonly=True,
        help='Saved with the backup password from the server settings. '
             'Open it with tools/afia_backup_decrypt.py before restoring.')
    trigger = fields.Selection(
        [('auto', 'Nightly'), ('manual', 'Manual')], readonly=True,
        default='manual')

    # ------------------------------------------------------------------
    # Settings
    # ------------------------------------------------------------------
    @api.model
    def _default_backup_dir(self):
        return os.path.join(tools.config['data_dir'], 'backups', self.env.cr.dbname)

    @api.model
    def _get_settings(self):
        icp = self.env['ir.config_parameter'].sudo()
        keep = icp.get_param(PARAM_KEEP_DAYS) or DEFAULT_KEEP_DAYS
        try:
            keep = max(int(keep), 1)
        except (TypeError, ValueError):
            keep = DEFAULT_KEEP_DAYS
        return {
            'directory': (icp.get_param(PARAM_DIR) or '').strip() or self._default_backup_dir(),
            'copy_directory': (icp.get_param(PARAM_COPY_DIR) or '').strip(),
            'keep_days': keep,
        }

    # ------------------------------------------------------------------
    # Backup
    # ------------------------------------------------------------------
    @api.model
    def _backup_filename(self):
        stamp = fields.Datetime.context_timestamp(
            self, fields.Datetime.now()).strftime('%Y-%m-%d_%H%M%S')
        return '%s_%s.zip' % (self.env.cr.dbname, stamp)

    @staticmethod
    def _backup_filename_base(filename):
        suffix = backup_crypto.ENCRYPTED_SUFFIX
        return filename[:-len(suffix)] if filename.endswith(suffix) else filename

    @api.model
    def _run_backup(self, trigger='manual'):
        settings = self._get_settings()
        dbname = self.env.cr.dbname
        filename = self._backup_filename()
        target = os.path.join(settings['directory'], filename)
        vals = {'name': filename, 'trigger': trigger, 'path': settings['directory']}
        try:
            os.makedirs(settings['directory'], exist_ok=True)
            tmp = target + '.part'
            with open(tmp, 'wb') as stream:
                self._dump_zip(dbname, stream)
            password = tools.config.get(CONF_PASSWORD)
            if password:
                # Encrypt the finished zip, then drop the plain one, so no
                # readable copy of the patient files stays on the disk.
                enc_tmp = target + backup_crypto.ENCRYPTED_SUFFIX + '.part'
                try:
                    backup_crypto.encrypt_file(tmp, enc_tmp, password)
                finally:
                    os.remove(tmp)
                tmp = enc_tmp
                filename += backup_crypto.ENCRYPTED_SUFFIX
                target += backup_crypto.ENCRYPTED_SUFFIX
                vals.update(name=filename, encrypted=True)
            os.replace(tmp, target)
            vals['size_mb'] = os.path.getsize(target) / (1024.0 * 1024.0)
            vals['state'] = 'done'
            messages = []
            if settings['copy_directory']:
                try:
                    os.makedirs(settings['copy_directory'], exist_ok=True)
                    shutil.copy2(target, os.path.join(settings['copy_directory'], filename))
                    vals['copy_path'] = settings['copy_directory']
                    self._rotate(settings['copy_directory'], settings['keep_days'])
                except OSError as exc:
                    # The main backup is fine; a missing USB disk must not
                    # mark the night as failed, but it must be visible.
                    messages.append(_('Second copy failed: %s', exc))
            self._rotate(settings['directory'], settings['keep_days'])
            vals['message'] = '\n'.join(messages) or False
        except Exception as exc:  # noqa: BLE001 - recorded and shown, never silent
            _logger.exception('Afia backup failed')
            vals.update(state='failed', message=str(exc))
            plain = os.path.join(settings['directory'], self._backup_filename_base(filename))
            for leftover in (plain + '.part',
                             plain + backup_crypto.ENCRYPTED_SUFFIX + '.part'):
                if os.path.exists(leftover):
                    os.remove(leftover)
        return self.sudo().create(vals)

    @api.model
    def _dump_zip(self, dbname, stream):
        """Same zip as Odoo's database manager backup (dump.sql, filestore/,
        manifest.json), so the standard Restore Database screen takes it.

        Odoo's own dump_db and dump_db_manifest refuse to run when list_db
        is off, which a clinic server sets so the database manager is not
        exposed on the network. That guard is for the HTTP screens, so this
        scheduled job does the same steps with the undecorated helpers."""
        manifest_fn = getattr(db_service.dump_db_manifest, '__wrapped__',
                              db_service.dump_db_manifest)
        with tempfile.TemporaryDirectory() as dump_dir:
            filestore = tools.config.filestore(dbname)
            if os.path.exists(filestore):
                shutil.copytree(filestore, os.path.join(dump_dir, 'filestore'))
            with open(os.path.join(dump_dir, 'manifest.json'), 'w') as fh:
                json.dump(manifest_fn(self.env.cr), fh, indent=4)
            cmd = [misc.find_pg_tool('pg_dump'), '--no-owner',
                   '--file=' + os.path.join(dump_dir, 'dump.sql'), dbname]
            subprocess.run(cmd, env=misc.exec_pg_environ(), stdout=subprocess.DEVNULL,
                           stderr=subprocess.PIPE, check=True)
            osutil.zip_dir(dump_dir, stream, include_dir=False,
                           fnct_sort=lambda name: name != 'dump.sql')

    @api.model
    def _rotate(self, directory, keep_days):
        """Delete this database's backups older than keep_days, keeping at
        least MIN_KEPT of the newest. Only files this module wrote (named
        <db>_<date>.zip) are touched."""
        base = os.path.join(glob.escape(directory), '%s_*.zip' % glob.escape(self.env.cr.dbname))
        files = glob.glob(base) + glob.glob(base + backup_crypto.ENCRYPTED_SUFFIX)
        files = sorted(files, key=os.path.getmtime, reverse=True)
        cutoff = time.time() - keep_days * 86400
        for path in files[MIN_KEPT:]:
            if os.path.getmtime(path) < cutoff:
                try:
                    os.remove(path)
                except OSError:
                    _logger.warning('Could not remove old backup %s', path)

    @api.model
    def _cron_backup(self):
        self._run_backup(trigger='auto')

    def action_backup_now(self):
        if not self.env.user.has_group('afia_dental_core.group_clinic_admin') \
                and not self.env.is_superuser():
            raise UserError(_('Only the clinic administrator can run a backup.'))
        record = self.browse()._run_backup(trigger='manual')
        if record.state == 'failed':
            raise UserError(_('The backup failed: %s', record.message))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Backup saved'),
                'message': record.name,
                'type': 'success',
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }

    # ------------------------------------------------------------------
    # Health: shown to the clinic admin so a silent failure is noticed
    # ------------------------------------------------------------------
    @api.model
    def get_backup_health(self):
        last_ok = self.sudo().search([('state', '=', 'done')], limit=1)
        if not last_ok:
            return {'ok': False, 'last': False}
        age = fields.Datetime.now() - last_ok.create_date
        return {'ok': age <= timedelta(days=2), 'last': last_ok.create_date}


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    afia_backup_directory = fields.Char(
        string='Backup folder', config_parameter=PARAM_DIR,
        help='Folder on the clinic PC where the nightly backup is saved. '
             'Empty = the Odoo data folder (backups/<database>).')
    afia_backup_copy_directory = fields.Char(
        string='Second copy folder', config_parameter=PARAM_COPY_DIR,
        help='A USB disk or a second drive. Each backup is copied here too, '
             'so a dead main disk does not take the backups with it.')
    afia_backup_keep_days = fields.Integer(
        string='Keep backups for (days)', config_parameter=PARAM_KEEP_DAYS,
        default=DEFAULT_KEEP_DAYS)
    afia_backup_last = fields.Char(
        string='Last good backup', compute='_compute_afia_backup_last')

    def _compute_afia_backup_last(self):
        health = self.env['afia.backup'].get_backup_health()
        for rec in self:
            if health['last']:
                local = fields.Datetime.context_timestamp(rec, health['last'])
                rec.afia_backup_last = local.strftime('%Y-%m-%d %H:%M') + (
                    '' if health['ok'] else _('  (more than 2 days ago)'))
            else:
                rec.afia_backup_last = _('No backup yet')

    def action_afia_backup_now(self):
        self.execute()
        return self.env['afia.backup'].action_backup_now()
