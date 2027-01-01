# -*- coding: utf-8 -*-
{'name': 'Afia Clinic Operations',
 'version': '18.0.1.0.0',
 'category': 'Healthcare',
 'summary': 'Daily automatic backups, patient import from an old system, '
            'and the end-of-day cash close for Afia Clinic.',
 'description': 'Afia Clinic Operations\n'
                '======================\n'
                '- Daily automatic backup of the clinic database and files, '
                'with a second copy to a USB disk or another drive, and '
                'old backups removed after a set number of days.\n'
                '- Import patients from a spreadsheet (CSV or Excel) exported '
                'from the clinic\'s old system, with Arabic or English '
                'column names, skipping patients already in Afia.\n'
                '- Daily cash close: what was collected today by cash and '
                'card, what was invoiced per dentist, and which visits are '
                'still unpaid, printable for the owner.\n',
 'author': 'ITCS (IT Corner Solutions)',
 'website': 'https://www.itcornersolutions.net/',
 'license': 'OPL-1',
 'depends': ['afia_dental_core', 'afia_menu', 'dental_patient_flow', 'account'],
 'data': ['security/ir.model.access.csv',
          'data/ir_cron.xml',
          'views/backup_views.xml',
          'views/appointment_views.xml',
          'wizard/patient_import_views.xml',
          'wizard/daily_close_views.xml',
          'report/daily_close_report.xml',
          'views/menus.xml'],
 'installable': True,
 'application': False,
 'auto_install': False}
