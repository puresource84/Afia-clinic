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
