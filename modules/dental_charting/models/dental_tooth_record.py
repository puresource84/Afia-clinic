from odoo import api, fields, models
from odoo.osv import expression

# FDI two-digit notation: permanent (11-48) + deciduous/pediatric (51-85)
FDI_TEETH = [
    str(n) for quadrant in (10, 20, 30, 40) for n in range(quadrant + 1, quadrant + 9)
] + [
    str(n) for quadrant in (50, 60, 70, 80) for n in range(quadrant + 1, quadrant + 6)
]

CONDITIONS = [
    ('healthy', 'Healthy'),
    ('caries', 'Caries'),
    ('filled', 'Filled'),
    ('crown', 'Crown'),
    ('root_canal', 'Root Canal'),
    ('implant', 'Implant'),
    ('bridge', 'Bridge'),
    ('veneer', 'Veneer'),
    ('mobile', 'Mobility'),
    ('fractured', 'Fractured'),
    ('extracted', 'Extracted'),
    ('missing', 'Missing'),
]

# Findings that cover the whole tooth, whatever surfaces were ticked.
WHOLE_TOOTH_CONDITIONS = {'healthy', 'crown', 'implant', 'bridge', 'extracted', 'missing', 'root_canal', 'mobile'}

# Manhel, 2 Jan 2027 (all eleven chart changes): every finding is existing
# (found in the mouth), planned (to do) or done (treated here).
STATUSES = [
    ('existing', 'Existing'),
    ('planned', 'Planned'),
    ('done', 'Done'),
]
SURFACE_FIELDS = (('M', 'surface_mesial'), ('O', 'surface_occlusal'), ('D', 'surface_distal'),
                  ('B', 'surface_buccal'), ('L', 'surface_lingual'))


def finding_surfaces(rec):
    """Set of surface codes a finding covers; an empty set = whole tooth."""
    if rec.condition in WHOLE_TOOTH_CONDITIONS:
        return set()
    return {code for code, fname in SURFACE_FIELDS if rec[fname]}


def findings_overlap(a, b):
    sa, sb = finding_surfaces(a), finding_surfaces(b)
    return not sa or not sb or bool(sa & sb)


def replaces(new, old):
    """Does finding `new` take over from the earlier current finding `old`
    on the same tooth? Planned work never hides what is in the mouth; it only
    replaces an earlier plan for the same surfaces. An existing or done
    finding replaces anything on the surfaces it covers."""
    if not findings_overlap(new, old):
        return False
    if new.status == 'planned':
        return old.status == 'planned'
    return True


class DentalToothRecord(models.Model):
    _name = 'dental.tooth.record'
    _description = 'Per-Tooth Clinical Record'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'record_date desc, id desc'
    _rec_name = 'display_label'

    patient_id = fields.Many2one(
        'res.partner', string='Patient', required=True, index=True,
        domain="[('is_patient', '=', True)]", ondelete='cascade')
    tooth_fdi = fields.Selection(
        [(t, t) for t in FDI_TEETH], string='Tooth (FDI)', required=True, index=True)
    condition = fields.Selection(
        CONDITIONS, string='Condition', required=True, default='healthy', tracking=True)
    status = fields.Selection(
        STATUSES, string='Status', required=True, default='existing', index=True, tracking=True,
        help='Existing: found in the mouth. Planned: work to do. Done: work done at this clinic.')
    # Tooth surfaces
    surface_mesial = fields.Boolean(string='Mesial (M)')
    surface_occlusal = fields.Boolean(string='Occlusal/Incisal (O)')
    surface_distal = fields.Boolean(string='Distal (D)')
    surface_buccal = fields.Boolean(string='Buccal/Labial (B)')
    surface_lingual = fields.Boolean(string='Lingual/Palatal (L)')

    appointment_id = fields.Many2one('dental.appointment', string='Appointment')
    treatment_id = fields.Many2one('dental.treatment', string='Treatment')
    doctor_id = fields.Many2one(
        'hr.employee', string='Doctor',
        domain="[('is_dentist', '=', True)]")
    record_date = fields.Date(string='Date', default=fields.Date.today, required=True)
    is_current = fields.Boolean(
        string='Current Status', default=True, index=True,
        help='Latest clinical status of this tooth. Older records form the history.')
    # Clinical words: clinicians only. The per-user switch "May read clinical
    # notes" widens this for reception (see afia_interactive_chart).
    notes = fields.Text(string='Clinical Notes', groups='afia_dental_core.group_dental_clinician')
    display_label = fields.Char(compute='_compute_display_label', store=True)
    surfaces_label = fields.Char(compute='_compute_surfaces_label', string='Surfaces')

    @api.depends('tooth_fdi', 'condition', 'patient_id')
    def _compute_display_label(self):
        cond = dict(CONDITIONS)
        for rec in self:
            rec.display_label = '%s — Tooth %s (%s)' % (
                rec.patient_id.name or '', rec.tooth_fdi or '', cond.get(rec.condition, ''))

    @api.depends('surface_mesial', 'surface_occlusal', 'surface_distal',
                 'surface_buccal', 'surface_lingual')
    def _compute_surfaces_label(self):
        for rec in self:
            parts = []
            if rec.surface_mesial:
                parts.append('M')
            if rec.surface_occlusal:
                parts.append('O')
            if rec.surface_distal:
                parts.append('D')
            if rec.surface_buccal:
                parts.append('B')
            if rec.surface_lingual:
                parts.append('L')
            rec.surfaces_label = ''.join(parts)

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # A tooth can hold several current findings (caries on D and an old
        # filling on O). A new finding only retires the current findings it
        # takes over from (see replaces()). One search per patient+tooth
        # pair, not per record, so bulk charting stays cheap.
        new_current = records.filtered('is_current')
        pairs = {(r.patient_id.id, r.tooth_fdi) for r in new_current}
        if pairs:
            domain = expression.OR([
                [('patient_id', '=', pid), ('tooth_fdi', '=', fdi), ('is_current', '=', True)]
                for pid, fdi in pairs
            ])
            current = self.search(domain) - new_current
            retire = self.browse()
            for rec in new_current.sorted('id'):
                for old in current:
                    if old.patient_id == rec.patient_id and old.tooth_fdi == rec.tooth_fdi \
                            and old not in retire and replaces(rec, old):
                        retire |= old
                # findings created in the same batch retire earlier ones too
                current |= rec
            if retire:
                retire.write({'is_current': False})
        return records

    def action_mark_done(self):
        """Planned finding treated today: log a new done finding (history
        keeps the plan) and retire the plan."""
        done = self.browse()
        for rec in self.filtered(lambda r: r.status == 'planned' and r.is_current):
            vals = {
                'patient_id': rec.patient_id.id,
                'tooth_fdi': rec.tooth_fdi,
                'condition': rec.condition,
                'status': 'done',
                'treatment_id': rec.treatment_id.id,
                'appointment_id': rec.appointment_id.id,
                'doctor_id': rec.doctor_id.id,
            }
            for _code, fname in SURFACE_FIELDS:
                vals[fname] = rec[fname]
            done |= self.create(vals)
            if rec.is_current:
                rec.is_current = False
        return done

    def _finding_dict(self):
        self.ensure_one()
        return {
            'id': self.id,
            'condition': self.condition,
            'status': self.status,
            'surfaces': [code for code, fname in SURFACE_FIELDS if self[fname]],
            'whole': not finding_surfaces(self),
            'date': fields.Date.to_string(self.record_date),
            'treatment': self.treatment_id.display_name or '',
            'treatment_id': self.treatment_id.id or False,
        }


class ResPartnerDental(models.Model):
    _inherit = 'res.partner'

    tooth_record_ids = fields.One2many(
        'dental.tooth.record', 'patient_id', string='Tooth Records')
    odontogram_data = fields.Json(
        compute='_compute_odontogram_data', string='Odontogram')
    tooth_record_count = fields.Integer(
        string='Dental Chart', compute='_compute_tooth_record_count')

    @api.depends('tooth_record_ids')
    def _compute_tooth_record_count(self):
        for partner in self:
            partner.tooth_record_count = len(partner.tooth_record_ids)

    def action_view_dental_chart(self):
        """Open the dedicated full-page Dental Chart view for this patient —
        the standalone page (chart + Print Chart button + full history list)
        that used to be reached only via the Appointment form's stat button.
        Restored 2026-08-24 as a stat button directly on the patient profile,
        matching how it worked before dental_charting_pro was refactored to
        the notebook-tab-only layout (see
        project_afia_odontogram_smart_button_restore memory)."""
        self.ensure_one()
        view = self.env.ref('dental_charting.view_partner_form_dental_chart')
        return {
            'type': 'ir.actions.act_window',
            'name': 'Dental Chart',
            'res_model': 'res.partner',
            'res_id': self.id,
            'view_mode': 'form',
            'views': [(view.id, 'form')],
            'target': 'current',
        }

    @api.model
    def _dental_tooth_summary(self, findings):
        """Chart data for one tooth from its current findings (dicts from
        _finding_dict). 'condition'/'surfaces' stay for the printed chart
        and older callers: the newest finding that is in the mouth
        (existing or done), else the newest plan."""
        if not findings:
            return None
        ordered = sorted(findings, key=lambda f: (f['date'] or '', f['id']))
        in_mouth = [f for f in ordered if f['status'] != 'planned']
        main = (in_mouth or ordered)[-1]
        return {
            'condition': main['condition'],
            'surfaces': main['surfaces'],
            'findings': ordered,
        }

    @api.depends('tooth_record_ids.condition', 'tooth_record_ids.is_current',
                 'tooth_record_ids.status',
                 'tooth_record_ids.surface_mesial', 'tooth_record_ids.surface_occlusal',
                 'tooth_record_ids.surface_distal', 'tooth_record_ids.surface_buccal',
                 'tooth_record_ids.surface_lingual')
    def _compute_odontogram_data(self):
        for partner in self:
            by_tooth = {}
            for rec in partner.tooth_record_ids.filtered('is_current'):
                by_tooth.setdefault(rec.tooth_fdi, []).append(rec._finding_dict())
            partner.odontogram_data = {
                fdi: self._dental_tooth_summary(found) for fdi, found in by_tooth.items()
            }

    def dental_chart_on(self, on_date):
        """The chart as it stood at the end of on_date: replays every finding
        up to that day with the same rules as create(). Read only."""
        self.ensure_one()
        on_date = fields.Date.to_date(on_date)
        recs = self.tooth_record_ids.filtered(lambda r: r.record_date <= on_date).sorted(
            lambda r: (r.record_date, r.id))
        current = {}
        for rec in recs:
            kept = [old for old in current.get(rec.tooth_fdi, []) if not replaces(rec, old)]
            current[rec.tooth_fdi] = kept + [rec]
        return {
            fdi: self._dental_tooth_summary([r._finding_dict() for r in found])
            for fdi, found in current.items() if found
        }

    @api.model
    def _dental_can_read_tooth_notes(self):
        return self.env.user.has_group('afia_dental_core.group_dental_clinician')

    @api.model
    def _dental_can_chart(self):
        return self.env['dental.tooth.record'].has_access('create')

    def dental_chart_rights(self):
        """What the chart widget may offer this user. Only a convenience for
        the screen: the server still checks every write."""
        return {
            'can_chart': self._dental_can_chart(),
            'can_notes': self._dental_can_read_tooth_notes(),
            'can_plan': False,
        }

    def dental_tooth_panel(self, fdi):
        """Everything the chart's tooth panel shows for one tooth. Runs as
        the user, so access rules apply; clinical notes only for those who
        may read them."""
        self.ensure_one()
        Tooth = self.env['dental.tooth.record']
        recs = Tooth.search([('patient_id', '=', self.id), ('tooth_fdi', '=', fdi)],
                            order='record_date desc, id desc')
        can_notes = self._dental_can_read_tooth_notes()
        history = []
        images = []
        for rec in recs:
            item = rec._finding_dict()
            item.update({
                'current': rec.is_current,
                'dentist': rec.doctor_id.name or '',
                'notes': (rec.sudo().notes or '') if can_notes else '',
            })
            history.append(item)
            for att in rec.image_ids:
                images.append({'id': att.id, 'name': att.name})
        return {
            'fdi': fdi,
            'history': history,
            'images': images,
            'can_chart': self._dental_can_chart(),
            'can_notes': can_notes,
            'plan_lines': [],
            'can_plan': False,
        }

    def action_dental_book_visit(self):
        """Open a new appointment for this patient (reception and clinicians)."""
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Book Visit',
            'res_model': 'dental.appointment',
            'view_mode': 'form',
            'views': [(False, 'form')],
            'target': 'current',
            'context': {'default_patient_id': self.id},
        }
