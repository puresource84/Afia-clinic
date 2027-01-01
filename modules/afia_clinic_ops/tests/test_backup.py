import os
import shutil
import tempfile
import time
import zipfile

from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestBackup(TransactionCase):

    def setUp(self):
        super().setUp()
        self.main = tempfile.mkdtemp(prefix='afia_bk_')
        self.copy = tempfile.mkdtemp(prefix='afia_bk_copy_')
        self.addCleanup(shutil.rmtree, self.main, True)
        self.addCleanup(shutil.rmtree, self.copy, True)
        icp = self.env['ir.config_parameter'].sudo()
        icp.set_param('afia_backup.directory', self.main)
        icp.set_param('afia_backup.copy_directory', self.copy)
        icp.set_param('afia_backup.keep_days', '14')

    def test_backup_writes_restorable_zip_and_copy(self):
        record = self.env['afia.backup']._run_backup(trigger='auto')
        self.assertEqual(record.state, 'done', record.message)
        path = os.path.join(self.main, record.name)
        self.assertTrue(os.path.isfile(path))
        self.assertTrue(os.path.isfile(os.path.join(self.copy, record.name)))
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
        # Same layout as Odoo's own database-manager backup, so the
        # standard Restore screen accepts it.
        self.assertIn('dump.sql', names)
        self.assertIn('manifest.json', names)
        self.assertGreater(record.size_mb, 0)
        self.assertTrue(self.env['afia.backup'].get_backup_health()['ok'])

    def test_rotation_keeps_recent_and_minimum(self):
        db = self.env.cr.dbname
        old = time.time() - 30 * 86400
        for i in range(5):
            path = os.path.join(self.main, '%s_2020-01-0%d_000000.zip' % (db, i + 1))
            with open(path, 'wb') as fh:
                fh.write(b'x')
            os.utime(path, (old + i, old + i))
        stranger = os.path.join(self.main, 'other_db_2020-01-01_000000.zip')
        with open(stranger, 'wb') as fh:
            fh.write(b'x')
        os.utime(stranger, (old, old))
        self.env['afia.backup']._rotate(self.main, 14)
        left = sorted(f for f in os.listdir(self.main) if f.startswith(db + '_'))
        # All five are old, but the newest three are always kept.
        self.assertEqual(len(left), 3)
        self.assertIn('%s_2020-01-05_000000.zip' % db, left)
        # Files of another database are never touched.
        self.assertTrue(os.path.exists(stranger))

    def test_missing_copy_drive_does_not_fail_backup(self):
        self.env['ir.config_parameter'].sudo().set_param(
            'afia_backup.copy_directory', '/proc/afia-no-such-drive')
        record = self.env['afia.backup']._run_backup()
        self.assertEqual(record.state, 'done')
        self.assertFalse(record.copy_path)
        self.assertIn('afia-no-such-drive', record.message)

    def test_failure_is_recorded(self):
        self.env['ir.config_parameter'].sudo().set_param(
            'afia_backup.directory', '/proc/afia-cannot-write')
        record = self.env['afia.backup']._run_backup()
        self.assertEqual(record.state, 'failed')
        self.assertTrue(record.message)
