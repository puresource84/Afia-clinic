# A database created in US dollars and switched to Iraq after Afia was
# installed (AFIA-QA-001) kept USD seed prices. On upgrade, follow the
# company currency once: treatments move to it, and a dinar clinic gets the
# example prices. Only untouched seed prices change.
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    for company in env['res.company'].search([]):
        others = env['dental.treatment'].sudo().search(
            [('currency_id', '!=', company.currency_id.id)]).currency_id
        for previous in others:
            company._afia_follow_currency(previous)
        if not others and company.currency_id.name == 'IQD':
            company._afia_follow_currency(company.currency_id)
