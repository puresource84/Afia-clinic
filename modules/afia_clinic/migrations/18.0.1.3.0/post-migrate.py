# A clinic already on 18.0.1.2.0 never runs the 18.0.1.2.0 script again, so
# the dinar example prices and whole dinars added to it on 1 Jan 2027 are
# applied here too. Both steps only touch untouched seed values.
from odoo import SUPERUSER_ID, api

from odoo.addons.afia_clinic.models.iqd_prices import afia_iqd_example_prices
from odoo.addons.afia_clinic.models.tax_default import _afia_whole_dinars


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    _afia_whole_dinars(env)
    afia_iqd_example_prices(env)
