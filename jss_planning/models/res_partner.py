from odoo import models, fields


class ResPartner(models.Model):
    _inherit = "res.partner"

    is_customer = fields.Boolean(string="Customer",default=False,)
    is_vendor = fields.Boolean(string="Vendor",default=False,)


class ResCompany(models.Model):
    _inherit = "res.company"

    watermark_logo = fields.Binary(string="Watermark Logo")
