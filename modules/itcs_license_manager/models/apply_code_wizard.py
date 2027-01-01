from odoo import fields, models
from odoo.exceptions import UserError


class ItcsLicenseApplyCodeWizard(models.TransientModel):
    _name = "itcs.license.apply.code.wizard"
    _description = "Apply ITCS License Renewal Code (internal)"

    license_id = fields.Many2one("itcs.license", required=True)
    code = fields.Char(required=True, help="Paste the AFIA-... renewal code here.")

    def action_apply(self):
        self.ensure_one()
        if not self.code:
            raise UserError("Enter a renewal code first.")
        new_expiry = self.license_id.action_apply_renewal_code(self.code)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "License renewed",
                "message": "New expiry date: %s" % new_expiry,
                "type": "success",
                "sticky": False,
            },
        }


class ItcsLicenseActivateWizard(models.TransientModel):
    """Clinic-facing: the clinic administrator enters an activation key
    that ITCS handed over, on the day they want the paid period to start.
    Shows only the result, never the licence record itself."""
    _name = "itcs.license.activate.wizard"
    _description = "Activate Afia Subscription Key"

    code = fields.Char(string="Subscription key", required=True,
                       help="The AFIA-... key you received from ITCS.")

    def action_activate(self):
        self.ensure_one()
        licence = self.env["itcs.license"].get_active_license()
        if not licence:
            raise UserError(self.env._("No Afia licence is set up on this system yet. Please contact ITCS."))
        new_expiry = licence.sudo().action_apply_renewal_code(self.code)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": self.env._("Subscription key accepted"),
                "message": self.env._("Your Afia subscription now runs until %(date)s.",
                                      date=fields.Date.to_string(new_expiry)),
                "type": "success",
                "sticky": True,
                "next": {"type": "ir.actions.act_window_close"},
            },
        }
