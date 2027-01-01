from odoo import fields, models

from .dental_tooth_record import CONDITIONS, STATUSES


class DentalChartQuickButton(models.Model):
    """One-click charting (Manhel, 2 Jan 2027, change 6): the clinic's most
    used findings as buttons on the chart. The clinic administrator keeps
    the list under Configuration > Chart Quick Buttons."""
    _name = 'dental.chart.quick.button'
    _description = 'Dental Chart Quick Button'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    condition = fields.Selection(CONDITIONS, required=True, default='filled')
    status = fields.Selection(STATUSES, required=True, default='planned')
    treatment_id = fields.Many2one('dental.treatment', string='Treatment')
    surface_mesial = fields.Boolean(string='Mesial (M)')
    surface_occlusal = fields.Boolean(string='Occlusal/Incisal (O)')
    surface_distal = fields.Boolean(string='Distal (D)')
    surface_buccal = fields.Boolean(string='Buccal/Labial (B)')
    surface_lingual = fields.Boolean(string='Lingual/Palatal (L)')

    def _button_dict(self):
        return [{
            'id': b.id,
            'name': b.name,
            'condition': b.condition,
            'status': b.status,
            'treatment_id': b.treatment_id.id or False,
            'surfaces': [code for code, fname in (
                ('M', 'surface_mesial'), ('O', 'surface_occlusal'), ('D', 'surface_distal'),
                ('B', 'surface_buccal'), ('L', 'surface_lingual')) if b[fname]],
        } for b in self]
