from odoo import api, fields, models, _
from odoo.exceptions import UserError


class RequisitionSlip(models.Model):
    _name = 'requisition.slip'
    _description = 'Requisition Slip'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order ='id desc'

    name = fields.Char(
        string='Requisition No.',
        required=True,
        copy=False,
        readonly=True,
        default=lambda self: _('New'),
        tracking=True,
    )

    work_order_id = fields.Many2one(
        'jss.work.order',
        string='Work Order',
        tracking=True,
    )
    product_id = fields.Many2one('product.product',string='Assy. Part Number',)
    serial_no = fields.Char(string='Assy. Serial Number',)

    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        domain=[('is_customer', '=', True)]
    )

    requested_by = fields.Many2one(
        'res.users',
        string='Requested By',
        required=True,
        default=lambda self: self.env.user,
        tracking=True,
    )

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        required=True,
        default=lambda self: self.env.company,
    )

    date = fields.Date(
        string='Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )

    status = fields.Selection(
        [
            ('pending', 'Pending'),
            ('issue', 'Issued'),
        ],
        string='Status',
        default='pending',
        tracking=True,
    )
    issue_by = fields.Many2one('res.users', string='Issue By')

    line_ids = fields.One2many(
        'requisition.slip.line',
        'requisition_id',
        string='Lines',
    )

    edit = fields.Boolean(string='Edit', default=True)

    def unlink(self):
        for record in self:
            if record.status == 'issue':
                raise UserError(
                    _("You cannot delete a Requisition Slip that has been Issued.")
                )
        return super(RequisitionSlip, self).unlink()


    def action_print_requsition_material_issue(self):
        self.ensure_one()
        self.env['user.model.access'].check_print_permission('requisition.slip')
        return self.env.ref('jss_store.action_report_requisition_material_issue').report_action(self)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', _('New')) == _('New'):
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'requisition.slip'
                ) or _('New')

        return super().create(vals_list)


class RequisitionSlipLine(models.Model):
    _name = 'requisition.slip.line'
    _description = 'Requisition Slip Line'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    requisition_id = fields.Many2one(
        'requisition.slip',
        string='Requisition',
        ondelete='cascade',
    )

    part_no = fields.Char(
        related='product_id.name',
        string='Part No.',
        readonly=True,
    )

    product_id = fields.Many2one(
        'product.product',
        string='Description',
        required=True,
    )

    required_qty = fields.Float(
        string='Required Qty',
    )

    indent_date = fields.Date(
        string='Indent Date',
        default=fields.Date.context_today,
        required=True,
        tracking=True,
    )

    issue_date = fields.Date(
        string='Issue Date',
        tracking=True,
    )

    issue_qty = fields.Float(
        string='Issue Qty',
        tracking=True,
    )

    serial_lot_batch_no = fields.Char(
        string='Serial No./ Lot No./ Batch No'
    )

    expiry_date = fields.Date(
        string='Expiry Date',
    )

    source = fields.Many2one(
        'res.partner',
        string='Source',
    )

    issue = fields.Boolean(
        string='Issue',
        default=False,
        tracking=True,
    )
    release_note = fields.Char(related='product_id.release_note', readonly=False)

    def action_material_issue(self):
        self.ensure_one()
        if self.issue:
            raise UserError(_('Material Issue has already been completed for this line.'))
        if not self.product_id:
            raise UserError(_('Please select a product.'))
        if self.required_qty <= 0:
            raise UserError(_('Required Quantity must be greater than zero.'))
        if self.issue_qty <= 0:
            raise UserError(_('Please enter Issue Quantity greater than zero.'))
        if self.issue_qty > self.required_qty:
            raise UserError(_('Issue Quantity (%s) cannot be greater than Required Quantity (%s).') % (self.issue_qty, self.required_qty))
        if not self.requisition_id or not self.requisition_id.partner_id:
            raise UserError(_('Please select a Customer on the Requisition.'))
        return {
            'type':'ir.actions.act_window',
            'name':_('Material Issue'),
            'res_model':'material.issue.wizard',
            'view_mode':'form',
            'view_id':self.env.ref('jss_maintenance.view_material_issue_wizard_form').id,
            'target':'new',
            'context':{'default_requisition_line_id':self.id}
        }
