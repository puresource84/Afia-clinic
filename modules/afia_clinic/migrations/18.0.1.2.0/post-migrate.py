from odoo import SUPERUSER_ID, api

from odoo.addons.afia_clinic.models.tax_default import _afia_whole_dinars


def migrate(cr, version):
    _afia_whole_dinars(api.Environment(cr, SUPERUSER_ID, {}))
