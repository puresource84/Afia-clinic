# Sales tax default of 0% (Manhel, 20 Nov 2026): Iraqi clinics do not charge VAT in practice.
# The tax field stays on products and invoices, so a clinic that must charge tax can set it,
# but out of the box every company sells at 0% instead of the chart's 15%.
from odoo import api, models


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


class AccountChartTemplate(models.AbstractModel):
    _inherit = 'account.chart.template'

    def _load(self, template_code, company, install_demo, force_create=True):
        res = super()._load(template_code, company, install_demo, force_create)
        company._afia_zero_sale_tax(fix_products=True)
        return res


def post_init_hook(env):
    env['res.company'].search([])._afia_zero_sale_tax(fix_products=True)
