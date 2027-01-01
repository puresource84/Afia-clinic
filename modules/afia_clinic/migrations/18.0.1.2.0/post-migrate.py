from odoo import SUPERUSER_ID, api

from odoo.addons.afia_clinic.models.iqd_prices import afia_iqd_example_prices
from odoo.addons.afia_clinic.models.tax_default import _afia_whole_dinars


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _afia_whole_dinars(env)
    afia_iqd_example_prices(env)
