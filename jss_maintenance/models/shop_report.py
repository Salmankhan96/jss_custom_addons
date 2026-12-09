from odoo import api, fields, models, _
from odoo.exceptions import UserError


class ShopReport(models.Model):
    _name = 'shop.report'
    _description = 'Shop Report'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order ='id desc'

    name = fields.Char(
        string='Shop No.',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        tracking=True,
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        domain=[('is_customer', '=', True)]
    )

    work_order_id = fields.Many2one(
        'jss.work.order',
        string='Work Order',
        tracking=True,
    )
    repair_order_no = fields.Char(string='Repair Order No.')
    product_id = fields.Many2one('product.template', string='Part No.', tracking=True)
    description = fields.Char(string='Description', related='product_id.name', readonly=True)
    serial_no = fields.Char(string='Serial No.', tracking=True)
    receipt_date = fields.Date(string='Receipt Date', tracking=True)
    inspection_date = fields.Date(string='Inspection Date', tracking=True)
    manufacturer = fields.Char(string='Manufacturer', related='product_id.manufacturer_id.name', readonly=True)
    cmm_no = fields.Char(string='CMM No')
    received_from = fields.Char(string='Received From')
    snag_defect = fields.Char(string='SNAG/DEFECT')
    ad_sb = fields.Char(string='AD/SB')
    conditions = fields.Text(string='Conditions')
    work_performed = fields.Text(string='Work Performed')
    company_id = fields.Many2one('res.company',string='Company',default=lambda self: self.env.company)


    @api.onchange('product_id')
    def update_cmm_no(self):
        self.cmm_no = False
        if self.product_id:
            cmm_ref = self.env['product.cmm.ref'].search([('product_id', '=', self.product_id.id)], limit=1, )
            if cmm_ref:
                self.cmm_no = cmm_ref.ref_no





    def action_print_shop_report(self):
        self.ensure_one()
        self.env['user.model.access'].check_print_permission('shop.report')
        return self.env.ref('jss_maintenance.action_report_shop_report').report_action(self)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'shop.report'
                ) or _('New')

        return super().create(vals_list)





