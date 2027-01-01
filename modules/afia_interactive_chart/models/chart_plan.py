from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools.misc import formatLang

NOTES_GROUPS = 'afia_dental_core.group_dental_clinician,dental_soap_notes.group_read_clinical_notes'


class DentalToothRecord(models.Model):
    _inherit = 'dental.tooth.record'

    # Tooth notes are clinical words: they follow the same per-user switch
    # as SOAP notes (Manhel, 1 Jan 2027: "Per user.").
    notes = fields.Text(groups=NOTES_GROUPS)
    plan_line_id = fields.Many2one(
        'dental.treatment.plan.line', string='Treatment Plan Session',
        index=True, ondelete='set null')

    def action_mark_done(self):
        todo = self.filtered(lambda r: r.status == 'planned' and r.is_current)
        done = super().action_mark_done()
        lines = todo.mapped('plan_line_id')
        for new, old in zip(done, todo):
            new.plan_line_id = old.plan_line_id
        # A plan session is done when every tooth planned in it is done.
        for line in lines.filtered(lambda l: l.state != 'done'):
            still_planned = line.tooth_record_ids.filtered(
                lambda r: r.status == 'planned' and r.is_current)
            if not still_planned:
                line.with_context(afia_chart_sync=True).state = 'done'
        return done


class DentalTreatmentPlanLine(models.Model):
    _inherit = 'dental.treatment.plan.line'

    tooth_record_ids = fields.One2many('dental.tooth.record', 'plan_line_id', string='Teeth')
    tooth_label = fields.Char(string='Teeth', compute='_compute_tooth_label')

    @api.depends('tooth_record_ids.tooth_fdi')
    def _compute_tooth_label(self):
        for line in self:
            line.tooth_label = ', '.join(sorted(set(line.tooth_record_ids.mapped('tooth_fdi'))))

    def write(self, vals):
        res = super().write(vals)
        # Session marked done on the plan: the chart turns it blue.
        if vals.get('state') == 'done' and not self.env.context.get('afia_chart_sync'):
            planned = self.mapped('tooth_record_ids').filtered(
                lambda r: r.status == 'planned' and r.is_current)
            if planned:
                planned.with_context(afia_chart_sync=True).action_mark_done()
        return res


class ResPartner(models.Model):
    _inherit = 'res.partner'

    @api.model
    def _dental_can_read_tooth_notes(self):
        return super()._dental_can_read_tooth_notes() or self.env.user.has_group(
            'dental_soap_notes.group_read_clinical_notes')

    @api.model
    def _dental_can_plan(self):
        return self._dental_can_chart() and self.env['dental.treatment.plan.line'].has_access('create')

    def dental_chart_rights(self):
        rights = super().dental_chart_rights()
        rights['can_plan'] = self._dental_can_plan()
        return rights

    def dental_tooth_panel(self, fdi):
        data = super().dental_tooth_panel(fdi)
        data['can_plan'] = self._dental_can_plan()
        recs = self.env['dental.tooth.record'].search([
            ('patient_id', '=', self.id), ('tooth_fdi', '=', fdi), ('plan_line_id', '!=', False)])
        states = dict(self.env['dental.treatment.plan.line']._fields['state']._description_selection(self.env))
        currency = self.env.company.currency_id
        lines = []
        for line in recs.mapped('plan_line_id').sorted(lambda l: (l.plan_id.id, l.sequence, l.id)):
            lines.append({
                'id': line.id,
                'name': line.name,
                'plan': line.plan_id.name,
                'state': line.state,
                'state_label': states.get(line.state, ''),
                'cost': line.cost,
                'cost_label': formatLang(self.env, line.cost, currency_obj=currency),
            })
        data['plan_lines'] = lines
        return data

    def _dental_open_plan(self):
        """The patient's open treatment plan, or a new draft one."""
        self.ensure_one()
        Plan = self.env['dental.treatment.plan']
        plan = Plan.search([('patient_id', '=', self.id), ('state', 'in', ('draft', 'in_progress'))],
                           order='create_date desc, id desc', limit=1)
        if not plan:
            plan = Plan.create({'patient_id': self.id})
        return plan

    def dental_add_to_plan(self, teeth, condition, surfaces, treatment_id=False):
        """Plan the given teeth from the chart (change 5): one planned
        finding and one plan session per tooth, on the open plan. The
        session cost is the treatment's price."""
        self.ensure_one()
        if not self._dental_can_plan():
            raise UserError(self.env._('You cannot add to treatment plans.'))
        teeth = [t for t in (teeth or []) if t]
        if not teeth:
            raise UserError(self.env._('Select at least one tooth.'))
        Tooth = self.env['dental.tooth.record']
        treatment = self.env['dental.treatment'].browse(treatment_id or [])
        cond_label = dict(Tooth._fields['condition']._description_selection(self.env)).get(condition, condition)
        plan = self._dental_open_plan()
        surfaces = surfaces or []
        created = Tooth.browse()
        for fdi in teeth:
            name = self.env._('Tooth %(tooth)s: %(what)s', tooth=fdi,
                              what=treatment.name or cond_label)
            if surfaces and condition not in ('crown', 'implant', 'bridge', 'extracted', 'missing', 'root_canal', 'mobile', 'healthy'):
                name += ' (%s)' % ''.join(c for c in 'MODBL' if c in surfaces)
            line = self.env['dental.treatment.plan.line'].create({
                'plan_id': plan.id,
                'name': name,
                'treatment_ids': [(6, 0, treatment.ids)],
                'cost': treatment.cost or 0.0,
                'sequence': 10 + len(plan.line_ids),
            })
            created |= Tooth.create({
                'patient_id': self.id,
                'tooth_fdi': fdi,
                'condition': condition,
                'status': 'planned',
                'treatment_id': treatment.id or False,
                'plan_line_id': line.id,
                'surface_mesial': 'M' in surfaces,
                'surface_occlusal': 'O' in surfaces,
                'surface_distal': 'D' in surfaces,
                'surface_buccal': 'B' in surfaces,
                'surface_lingual': 'L' in surfaces,
            })
        return {'plan_id': plan.id, 'tooth_record_ids': created.ids}
