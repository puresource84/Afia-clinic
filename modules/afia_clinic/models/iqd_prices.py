# Example treatment prices in Iraqi dinars (Manhel, 1 Jan 2027: "use example
# data, the prices are adjusted as per the clinic's needs"). The seed prices
# were bare numbers (15 to 120) that read as a few dinars in an IQD clinic.
# Figures come from public Basra price ranges gathered 31 Dec 2026 (mostly
# imdent.com's Basra estimates); each clinic edits them under
# Configuration > Treatments.
#
# Only touches a treatment whose price is still the old seed value, and only
# when the clinic works in IQD, so a price a clinic has set is never changed
# and a clinic in another currency keeps its numbers.

EXAMPLE_PRICES_IQD = {
    # xmlid: (old seed price, example price in IQD)
    'afia_dental_core.treatment_checkup': (15.0, 20000.0),
    'afia_dental_core.treatment_cleaning': (25.0, 25000.0),
    'afia_dental_core.treatment_filling': (40.0, 75000.0),
    'afia_dental_core.treatment_rootcanal': (120.0, 200000.0),
    'afia_dental_core.treatment_extraction': (30.0, 50000.0),
    'afia_dental_core.treatment_whitening': (80.0, 400000.0),
    # demo dataset
    'dental_demo_data.treat_cleaning': (25.0, 25000.0),
    'dental_demo_data.treat_filling': (35.0, 75000.0),
    'dental_demo_data.treat_rct': (90.0, 200000.0),
    'dental_demo_data.treat_extraction': (20.0, 50000.0),
    'dental_demo_data.treat_implant': (450.0, 2000000.0),
    'dental_demo_data.treat_veneer': (180.0, 450000.0),
}


def afia_iqd_example_prices(env):
    for xmlid, (old, new) in EXAMPLE_PRICES_IQD.items():
        treatment = env.ref(xmlid, raise_if_not_found=False)
        if not treatment:
            continue
        treatment = treatment.sudo()
        currency = treatment.currency_id or env.company.currency_id
        company_in_iqd = env.company.currency_id.name == 'IQD'
        # A database built in US dollars and switched to Iraq afterwards
        # keeps USD on its seed treatments; the company's currency decides.
        if (currency.name == 'IQD' or company_in_iqd) and treatment.cost == old:
            vals = {'cost': new}
            if company_in_iqd and currency != env.company.currency_id:
                vals['currency_id'] = env.company.currency_id.id
            treatment.write(vals)
