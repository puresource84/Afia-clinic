# Sales tax default of 0% (Manhel, 20 Nov 2026): Iraqi clinics do not charge VAT in practice.
# The tax field stays on products and invoices, so a clinic that must charge tax can set it,
# but out of the box every company sells at 0% instead of the chart's 15%.
import logging

from odoo import api, models

from .iqd_prices import afia_iqd_example_prices

_logger = logging.getLogger(__name__)


class ResCompany(models.Model):
    _inherit = 'res.company'

    def _afia_zero_sale_tax(self, fix_products=False):
        Tax = self.env['account.tax'].sudo().with_context(active_test=False)
        for company in self.sudo():
            if not company.chart_template:
                continue  # no chart yet: there are no taxes; the chart hook below runs when one is loaded
            old_default = company.account_sale_tax_id
            tax = Tax.search([('company_id', '=', company.id), ('type_tax_use', '=', 'sale'),
                              ('amount_type', '=', 'percent'), ('amount', '=', 0.0)], limit=1)
            if not tax:
                vals = {'name': '0%', 'amount': 0.0, 'amount_type': 'percent',
                        'type_tax_use': 'sale', 'company_id': company.id}
                if old_default:
                    vals.update(tax_group_id=old_default.tax_group_id.id, country_id=old_default.country_id.id)
                tax = Tax.create(vals)
            elif not tax.active:
                tax.active = True
            if company.account_sale_tax_id != tax:
                company.account_sale_tax_id = tax
            if fix_products and old_default and old_default != tax:
                # products created during installation (e.g. demo medicines) carry the old default
                products = self.env['product.template'].sudo().with_context(active_test=False).search(
                    [('taxes_id', 'in', old_default.ids)])
                for product in products:
                    if product.taxes_id.filtered(lambda t: t.company_id == company) == old_default:
                        product.taxes_id = [(3, old_default.id), (4, tax.id)]


class ResCompanyCurrency(models.Model):
    _inherit = 'res.company'

    def write(self, vals):
        old = {company.id: company.currency_id for company in self} if 'currency_id' in vals else {}
        res = super().write(vals)
        for company in self.filtered(lambda c: c.id in old and c.currency_id != old[c.id]):
            company._afia_follow_currency(old[company.id])
        return res

    def _afia_follow_currency(self, previous):
        """A clinic switched to another currency after Afia was installed
        (e.g. a database created in US dollars, then set to Iraq): move its
        treatments to the new currency and, for dinars, load the example
        prices and whole-dinar display that a dinar install gets."""
        self.ensure_one()
        env = self.env(context=dict(self.env.context, allowed_company_ids=[self.id]))
        env['dental.treatment'].sudo().search([('currency_id', '=', previous.id)]).write(
            {'currency_id': self.currency_id.id})
        if self.currency_id.name == 'IQD':
            _afia_whole_dinars(env)
            afia_iqd_example_prices(env)


class AccountChartTemplate(models.AbstractModel):
    _inherit = 'account.chart.template'

    def _load(self, template_code, company, install_demo, force_create=True):
        res = super()._load(template_code, company, install_demo, force_create)
        company._afia_zero_sale_tax(fix_products=True)
        return res


def _afia_whole_dinars(env):
    """Iraqi dinars have no fils in practice, so show whole dinars
    (25,000 not 25,000.000). Odoo refuses to change a currency's decimals
    once journal entries exist in it, so this only applies on a fresh clinic
    database; a database that already has dinar entries keeps its setting."""
    iqd = env.ref('base.IQD', raise_if_not_found=False)
    if not iqd or iqd.rounding >= 1.0:
        return
    if env['account.move.line'].sudo().search_count([('currency_id', '=', iqd.id)], limit=1):
        return
    try:
        with env.cr.savepoint():
            iqd.sudo().rounding = 1.0
    except Exception:  # noqa: BLE001 - a display nicety must never block the install
        _logger.info('Afia: left IQD decimals unchanged (entries already exist)')


def post_init_hook(env):
    env['res.company'].search([])._afia_zero_sale_tax(fix_products=True)
    _afia_whole_dinars(env)
    afia_iqd_example_prices(env)
