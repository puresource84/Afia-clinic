# Sales tax default 0% (Manhel, 20 Nov 2026): the field stays, the default is 0.
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestZeroSalesTaxDefault(TransactionCase):

    def test_company_sells_at_zero_but_tax_field_stays(self):
        company = self.env.company
        if not company.chart_template:
            self.skipTest('no chart of accounts installed')
        self.assertEqual(company.account_sale_tax_id.amount, 0.0)
        product = self.env['product.template'].create({'name': 'Mouthwash', 'list_price': 4.0})
        self.assertTrue(product.taxes_id, 'the tax field is still filled, with the 0% tax')
        self.assertEqual(set(product.taxes_id.mapped('amount')), {0.0})
        arch = self.env['product.template'].get_views([(False, 'form')])['views']['form']['arch']
        self.assertIn('taxes_id', arch)

    def test_clinic_can_still_choose_a_real_tax(self):
        company = self.env.company
        if not company.chart_template:
            self.skipTest('no chart of accounts installed')
        vat = self.env['account.tax'].create({'name': 'VAT 5%', 'amount': 5, 'type_tax_use': 'sale',
                                              'company_id': company.id})
        product = self.env['product.template'].create({'name': 'Whitening kit', 'taxes_id': [(6, 0, vat.ids)]})
        self.assertEqual(product.taxes_id, vat)
