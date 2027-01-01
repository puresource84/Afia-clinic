# -*- coding: utf-8 -*-
{'name': 'Afia Clinic Chairs',
 'version': '18.0.1.0.0',
 'category': 'Healthcare',
 'summary': 'Book appointments by dental chair as well as by dentist, so two '
            'dentists never share one chair at the same time.',
 'description': 'Afia Clinic Chairs\n'
                '==================\n'
                '- Dental chairs (operatories) as a list the clinic keeps.\n'
                '- Each dentist has a usual chair, filled in on every new booking.\n'
                '- A chair cannot be booked twice for the same time (urgent '
                'squeeze-ins excepted, as for dentists).\n'
                '- Online booking only offers times when the dentist\'s chair is free.\n'
                '- Chair on the appointment form, list, calendar and the patient flow board.\n',
 'author': 'ITCS (IT Corner Solutions)',
 'website': 'https://www.itcornersolutions.net/',
 'license': 'OPL-1',
 'depends': ['afia_dental_core', 'afia_menu', 'dental_patient_flow'],
 'data': ['security/ir.model.access.csv',
          'data/chair_data.xml',
          'views/chair_views.xml'],
 'installable': True,
 'application': False,
 'auto_install': False}
