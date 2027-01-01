# Example dinar prices replace the bare seed numbers, never a clinic's own price.
from odoo.tests import TransactionCase, tagged

from odoo.addons.afia_clinic.models.iqd_prices import afia_iqd_example_prices


@tagged('post_install', '-at_install')
class TestIqdExamplePrices(TransactionCase):

    def test_seed_prices_become_dinars_and_clinic_prices_stay(self):
        iqd = self.env.ref('base.IQD')
        usd = self.env.ref('base.USD')
        filling = self.env.ref('afia_dental_core.treatment_filling')
        checkup = self.env.ref('afia_dental_core.treatment_checkup')
        rootcanal = self.env.ref('afia_dental_core.treatment_rootcanal')
        filling.write({'cost': 40.0, 'currency_id': iqd.id})
        checkup.write({'cost': 18000.0, 'currency_id': iqd.id})  # set by the clinic
        rootcanal.write({'cost': 120.0, 'currency_id': usd.id})  # clinic not in dinars
        afia_iqd_example_prices(self.env)
        self.assertEqual(filling.cost, 75000.0)
        self.assertEqual(checkup.cost, 18000.0)
        self.assertEqual(rootcanal.cost, 120.0)


@tagged('post_install', '-at_install')
class TestCurrencySwitch(TransactionCase):

    def test_switching_company_to_dinars_loads_example_prices(self):
        usd = self.env.ref('base.USD')
        iqd = self.env.ref('base.IQD')
        company = self.env['res.company'].create({'name': 'Switch Clinic', 'currency_id': usd.id})
        env = self.env(context=dict(self.env.context, allowed_company_ids=[company.id]))
        filling = env.ref('afia_dental_core.treatment_filling')
        filling.sudo().write({'cost': 40.0, 'currency_id': usd.id})
        own = env['dental.treatment'].sudo().create({
            'name': 'Clinic own', 'cost': 33.0, 'currency_id': usd.id,
            'treatment_categ_id': filling.treatment_categ_id.id})
        company.currency_id = iqd
        self.assertEqual(filling.cost, 75000.0)
        self.assertEqual(filling.currency_id, iqd)
        self.assertEqual(own.currency_id, iqd)
        self.assertEqual(own.cost, 33.0)
