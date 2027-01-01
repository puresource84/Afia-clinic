{
    # Manhel, 2 Jan 2027: "make the dental chart more interactive for the
    # dentist and the receptionist" -> all eleven chart changes. The chart
    # itself lives in dental_charting; this module joins it to the modules
    # that dental_charting cannot depend on: treatment plans (plan from the
    # chart, done turns blue) and the per-user "May read clinical notes"
    # switch from dental_soap_notes (tooth notes follow it too).
    'name': 'Afia Interactive Chart',
    'version': '18.0.1.0.0',
    'category': 'Healthcare/Dental',
    'summary': 'Plan treatment from the dental chart; tooth notes follow the clinical-notes switch.',
    'author': 'ITCS (IT Corner Solutions)',
    'website': 'https://www.itcornersolutions.net/',
    'license': 'OPL-1',
    'depends': ['dental_charting', 'dental_treatment_plan', 'dental_soap_notes', 'dental_clinical_permissions'],
    'data': ['views/treatment_plan_views.xml'],
    'installable': True,
    'application': False,
    'auto_install': True,
}
