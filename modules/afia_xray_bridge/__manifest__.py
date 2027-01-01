# -*- coding: utf-8 -*-
{'name': 'Afia X-ray and Camera Link',
 'version': '18.0.1.0.0',
 'category': 'Healthcare',
 'summary': 'Bring images from the clinic\'s X-ray sensor, panoramic unit or '
            'intraoral camera into the patient file automatically.',
 'description': 'Afia X-ray and Camera Link\n'
                '==========================\n'
                'Dental imaging software (EasyDent, Vatech, Sidexis, Carestream, '
                'camera apps) can save or export each new image to a folder. Afia '
                'watches that folder and files each image on its own:\n'
                '\n'
                '1. by the patient number in the file name or in the DICOM header,\n'
                '2. otherwise to the patient who is in the chair of that device,\n'
                '3. otherwise to an Unfiled Images list, where the front desk '
                'picks the patient in one click.\n'
                '\n'
                'X-rays are saved as X-ray reports on the patient and as images on '
                'the visit. JPEG, PNG, BMP, TIFF and DICOM (.dcm) are accepted. '
                'Software integration only: the device keeps its own driver and '
                'software.\n',
 'author': 'ITCS (IT Corner Solutions)',
 'website': 'https://www.itcornersolutions.net/',
 'license': 'OPL-1',
 'depends': ['afia_dental_core', 'afia_menu', 'dental_charting', 'dental_patient_flow',
             'dental_clinical_permissions', 'afia_chairs'],
 'data': ['security/ir.model.access.csv',
          'data/ir_cron.xml',
          'views/imaging_views.xml'],
 'installable': True,
 'application': False,
 'auto_install': False}
