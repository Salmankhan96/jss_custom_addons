from odoo import api, fields, models, _


class CabinAttached(models.Model):
    _name = 'cabin.attached'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Cabin Attached List'
    _rec_name = 'work_order_id'
    _order = 'id desc'

    operator_id = fields.Many2one(
        'res.partner',
        string="Operator's Name",
        required=True,domain=[('is_customer', '=', True)],
    )

    operator_wo_no = fields.Char(
        string="Operator's W/O No.",
        required=True
    )

    operator_issue_date = fields.Date(
        string="Operator Issued Date",
        required=True
    )
    aircraft_type = fields.Char(
        string="Aircraft Type",
        default='-----------',
    )

    work_order_id = fields.Many2one(
        'jss.work.order',
        string="AMO's W/O No.",
        required=True
    )

    issue_date = fields.Date(
        string="Issued Date",
        required=True
    )
    company_id = fields.Many2one('res.company', string="Company",default=lambda self: self.env.user.company_id.id)

    line_ids = fields.One2many(
        'cabin.attached.list',
        'cabin_attached_id',
        string="Attached Items"
    )


    def action_print_cabin_attached_list(self):
        self.ensure_one()
        return self.env.ref('jss_planning.action_report_attached_list').report_action(self)

    @api.onchange('work_order_id')
    def onchange_work_order_id(self):
        if self.work_order_id:
            self.operator_id = self.work_order_id.partner_id
            self.operator_wo_no = self.work_order_id.ro_so_po_no
            self.operator_issue_date = self.work_order_id.ro_so_po_date
        else:
            self.operator_id = False
            self.operator_wo_no = False
            self.operator_issue_date = False


class CabinAttachedList(models.Model):
    _name = 'cabin.attached.list'
    _description = 'Cabin Attached Item List'
    _order = 'id'

    cabin_attached_id = fields.Many2one(
        'cabin.attached',
        string="Cabin Attached",
        ondelete='cascade'
    )

    sr_no = fields.Integer(
        string="SO No.",
        readonly=True,
        compute='_compute_serial_no'
    )

    product_id = fields.Many2one(
        'product.template',
        string='Part No.',
        tracking=True
    )

    description = fields.Char(
        string='Description',
        related='product_id.name',
        readonly=True
    )

    product_qty = fields.Char(
        string='Qty',
        tracking=True
    )

    @api.depends('cabin_attached_id.line_ids')
    def _compute_serial_no(self):
        for attach_line in self:
            # if not so_line.serial_no:
            serial_no = 1
            for line in attach_line.mapped('cabin_attached_id').line_ids:
                if line.product_id:
                    line.sr_no = serial_no
                    serial_no += 1
                else:
                    line.sr_no = 1