from odoo import fields, models

class PartCmmRef(models.Model):
    _name = 'product.cmm.ref'
    _description = 'CMM Revision & Procedure Sheet'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'ref_no'

    product_id = fields.Many2one(
        comodel_name='product.template',
        string="Description",
        tracking=True
    )
    default_code = fields.Char(
        related='product_id.default_code',
        string="Part No.",
        store=True,
        tracking=True
    )
    ref_no = fields.Char(string="Reference No.", tracking=True)
    revision_no = fields.Char(string="Revision No.", tracking=True)
    issue_date = fields.Date(string="Issue Date", tracking=True)
    cmm_attachment = fields.Many2many(
        'ir.attachment',
        'work_order_cmm_attachment_rel',
        'work_order_id',
        'attachment_id',
        string='CMM Attachments',
    )

    procedure_sheet_attachment = fields.Many2many(
        'ir.attachment',
        'work_order_procedure_sheet_attachment_rel',
        'work_order_id',
        'attachment_id',
        string='Procedure Sheet Attachments',
    )