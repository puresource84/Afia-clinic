# Existing databases get the 0% sales tax default once (see models/tax_default.py).
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['res.company'].search([])._afia_zero_sale_tax(fix_products=True)
