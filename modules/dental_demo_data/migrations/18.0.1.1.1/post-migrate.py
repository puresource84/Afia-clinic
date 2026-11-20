# AUDIT-2026-11-20 (AF4): the demo dentists had no working shifts, so online booking and slot
# picking never found a free time in any demo database. demo_dentists.xml now assigns the
# morning and evening shifts; this gives them to demo dentists of existing databases too.
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    shifts = env.ref('afia_dental_core.time_shift_morning', raise_if_not_found=False) | \
        env.ref('afia_dental_core.time_shift_evening', raise_if_not_found=False)
    if not shifts:
        return
    for xmlid in ('dentist_ahmed', 'dentist_zainab', 'dentist_hassan'):
        dentist = env.ref('dental_demo_data.%s' % xmlid, raise_if_not_found=False)
        if dentist and not dentist.time_shift_ids:
            dentist.time_shift_ids = [(6, 0, shifts.ids)]
