"""Dental chairs (operatories).

A Basra clinic often has fewer chairs than dentists on a busy evening, or
two dentists sharing one room. Booking only by dentist lets two patients
land in one chair at the same time. Each appointment now carries a chair,
filled from the dentist's usual chair, and a chair cannot be double-booked
(urgent squeeze-ins are the deliberate exception, as for dentists).
"""
from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class DentalChair(models.Model):
    _name = 'dental.chair'
    _description = 'Dental chair'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', default=lambda self: self.env.company)
    color = fields.Integer()
    note = fields.Char(string='Room / notes')
    dentist_ids = fields.One2many('hr.employee', 'default_chair_id', string='Usual dentists')

    _sql_constraints = [
        ('name_company_uniq', 'unique(name, company_id)', 'Each chair needs its own name.'),
    ]


class HrEmployeeChair(models.Model):
    _inherit = 'hr.employee'

    default_chair_id = fields.Many2one(
        'dental.chair', string='Usual chair',
        help='Filled in on each new booking for this dentist; the front desk can change it.')


class HrEmployeePublicChair(models.Model):
    # Front-desk users read dentists through the public employee profile;
    # a field missing there makes every booking fail for them.
    _inherit = 'hr.employee.public'

    default_chair_id = fields.Many2one('dental.chair', string='Usual chair', readonly=True)


class DentalAppointmentChair(models.Model):
    _inherit = 'dental.appointment'

    chair_id = fields.Many2one(
        'dental.chair', string='Chair', index=True, tracking=True,
        compute='_compute_chair_id', store=True, readonly=False, precompute=True)

    @api.depends('dentist_id')
    def _compute_chair_id(self):
        for apt in self:
            usual = apt.dentist_id.sudo().default_chair_id
            previous = apt._origin.dentist_id.sudo().default_chair_id
            if usual and (not apt.chair_id or apt.chair_id == previous):
                apt.chair_id = usual
            elif not apt.chair_id:
                apt.chair_id = False

    @api.model
    def _chair_busy_appointments(self, chair_id, start, stop, exclude_ids=()):
        return self.sudo().search([
            ('id', 'not in', list(exclude_ids)),
            ('chair_id', '=', chair_id),
            ('state', '!=', 'cancelled'),
            ('start_datetime', '<', stop),
            ('stop_datetime', '>', start),
        ])

    @api.constrains('chair_id', 'start_datetime', 'duration', 'state', 'urgency')
    def _check_chair_double_booking(self):
        for apt in self:
            if apt.state == 'cancelled' or apt.urgency == 'urgent' \
                    or not (apt.chair_id and apt.start_datetime and apt.stop_datetime):
                continue
            clash = self._chair_busy_appointments(
                apt.chair_id.id, apt.start_datetime, apt.stop_datetime, exclude_ids=apt.ids,
            ).filtered(lambda a: a.urgency != 'urgent')
            if clash:
                local = fields.Datetime.context_timestamp(
                    apt.with_context(tz=self._clinic_tz().zone), clash[0].start_datetime)
                raise ValidationError(_(
                    '%(chair)s is already booked at %(when)s (%(ref)s, Dr. %(dentist)s). '
                    'Pick another chair or time, or mark the appointment Urgent.',
                    chair=apt.chair_id.name,
                    when=local.strftime('%Y-%m-%d %H:%M'),
                    ref=clash[0].appointment_no or clash[0].patient_id.name,
                    dentist=clash[0].dentist_id.name or '-'))

    @api.model
    def get_available_slots(self, dentist_id, date_val, duration=None):
        """Only offer times when the dentist's usual chair is free too."""
        args = (dentist_id, date_val) if duration is None else (dentist_id, date_val, duration)
        slots = super().get_available_slots(*args)
        dentist = self.env['hr.employee'].sudo().browse(dentist_id)
        chair = dentist.default_chair_id
        if not chair or not slots:
            return slots
        length = duration if duration is not None else self._chair_slot_hours()
        day_start = self._local_to_utc(date_val, 0)
        day_stop = self._local_to_utc(date_val, 24)
        busy = [(a.start_datetime, a.stop_datetime) for a in self._chair_busy_appointments(
            chair.id, day_start, day_stop).filtered(lambda a: a.dentist_id.id != dentist_id)]
        free = []
        for t in slots:
            start = self._local_to_utc(date_val, t)
            stop = start + timedelta(hours=length)
            if not any(b0 < stop and b1 > start for b0, b1 in busy):
                free.append(t)
        return free

    @api.model
    def _chair_slot_hours(self):
        from odoo.addons.afia_dental_core.models import dental_appointment as core
        return getattr(core, 'SLOT_HOURS', 0.5)
