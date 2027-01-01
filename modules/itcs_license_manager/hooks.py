from datetime import timedelta

from odoo import fields

# Manhel, 1 Jan 2027: every new Afia install starts a 30-day trial, so each
# clinic is under ITCS licence control from day one. Without a licence record
# the write guard never engages (fail-open), so the trial is that record.
# After the trial and the 7-day grace the clinic goes read-only (never a
# lockout) until ITCS applies a key. Before the first key, ITCS sets
# clinic_code to the code agreed with the clinic, because keys are signed
# for that code.
TRIAL_DAYS = 30
TRIAL_CLINIC_CODE = 'AFIA-TRIAL'


def start_trial_licence(env):
    License = env['itcs.license'].sudo()
    if License.search_count([]):
        return
    licence = License.create({
        'clinic_code': TRIAL_CLINIC_CODE,
        'clinic_name': env.company.name,
        'expiry_date': fields.Date.context_today(License) + timedelta(days=TRIAL_DAYS),
    })
    licence._refresh_read_only_flag()


def post_init_hook(env):
    start_trial_licence(env)
