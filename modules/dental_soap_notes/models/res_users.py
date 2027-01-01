"""Per-user switch: may this receptionist read clinical notes?

Clinical notes hold the patient's complaint, findings and diagnosis.
A receptionist does not see them unless the clinic administrator ticks
"May read clinical notes" on that person's user form. It only gives read
access; writing notes stays with dentists and hygienists.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class ResUsersClinicalNotes(models.Model):
    _inherit = 'res.users'

    afia_read_clinical_notes = fields.Boolean(
        string='May read clinical notes',
        compute='_compute_afia_read_clinical_notes',
        inverse='_inverse_afia_read_clinical_notes',
        help='Lets this receptionist read patients\' clinical notes (read only). '
             'Dentists, hygienists and administrators read them anyway.')

    @api.depends('groups_id')
    def _compute_afia_read_clinical_notes(self):
        group = self.env.ref('dental_soap_notes.group_read_clinical_notes')
        for user in self:
            user.afia_read_clinical_notes = group in user.sudo().groups_id

    def _inverse_afia_read_clinical_notes(self):
        self._afia_set_clinical_notes_access({u: u.afia_read_clinical_notes for u in self})

    def _afia_set_clinical_notes_access(self, wanted):
        actor = self.env.user
        if not (self.env.su or actor.has_group('afia_dental_core.group_clinic_admin')
                or actor.has_group('base.group_erp_manager')):
            raise AccessError(_('Only the clinic administrator can change who reads clinical notes.'))
        group = self.env.ref('dental_soap_notes.group_read_clinical_notes').sudo()
        for user, allowed in wanted.items():
            group.write({'users': [(4 if allowed else 3, user.id)]})

    def write(self, vals):
        # The clinic administrator manages staff but may not edit users in
        # general; this one switch is theirs, so it is applied here as the
        # system after the rights check in _afia_set_clinical_notes_access.
        if 'afia_read_clinical_notes' in vals:
            vals = dict(vals)
            allowed = bool(vals.pop('afia_read_clinical_notes'))
            self._afia_set_clinical_notes_access({u: allowed for u in self})
            if not vals:
                return True
        return super().write(vals)

    @property
    def SELF_READABLE_FIELDS(self):
        return super().SELF_READABLE_FIELDS + ['afia_read_clinical_notes']
