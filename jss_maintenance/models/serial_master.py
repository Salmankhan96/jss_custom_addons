from odoo import fields, models, api


class SerialMaster(models.Model):
    _name = 'serial.master'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Serial Master'
    _rec_name = 'partner_id'

    partner_id = fields.Many2one('res.partner', string="Customer",domain=[('is_customer', '=', True)])
    product_id = fields.Many2one(comodel_name='product.template',string="Description",tracking=True)
    default_code = fields.Char(related='product_id.default_code',string="Part No.",store=True,tracking=True)
    serial_number = fields.Char(string="Serial Number")
    manufacturing_date = fields.Date(string="Manufacturing Date")
    scrap_date = fields.Date(string="Scrap Date")
    mro_category = fields.Selection(related='product_id.mro_category',string="MRO Category",readonly=True)

    last_oh_date = fields.Date(string="Last OH")
    oh_due_date = fields.Date(string="OH Due On")
    last_hst_date = fields.Date(string="Last HST")
    hst_due_date = fields.Date(string="HST Due On")

    line_ids = fields.One2many(comodel_name='serial.master.line',inverse_name='serial_master_id',string="Serial Lines")


class SerialMasterLine(models.Model):
    _name = 'serial.master.line'
    _description = 'Serial Master Line'


    serial_master_id = fields.Many2one(comodel_name='serial.master',string="Serial Master Reference",ondelete='cascade')

    sr_number = fields.Char(string="Sr. No.")
    product_id = fields.Many2one(comodel_name='product.template', string="Part No./Description",tracking=True)
    serial_number = fields.Char(string="Serial No.")
    manufacturing_date = fields.Date(string="Manufacturing Date")
    scrap_date = fields.Date(string="Scrap Date")


