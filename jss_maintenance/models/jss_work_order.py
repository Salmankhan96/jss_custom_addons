from odoo import api, fields, models


class JssWorkOrder(models.Model):
    _name = 'jss.work.order'
    _description = 'JSS Work Order'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'
    _rec_name = 'order_no'


    order_no = fields.Char(string='JSS Work Order No',readonly=True,copy=False,default='New')
    work_order_type = fields.Selection(
        selection=[
            ('cb', 'Cabin'),
            ('sfty', 'Safety Shop'),
            ('av', 'Avionics'),
            ('wb', 'Wheel & Break'),
        ],string='Component Category',default='wb',required=True,tracking=True)

    partner_id = fields.Many2one('res.partner',string='Customer',required=True,domain=[('is_customer', '=', True)],tracking=True)
    ro_so_po_no = fields.Char(string='RO/SO/PO No.',tracking=True)
    ro_so_po_date = fields.Date(string='Date',tracking=True)
    serial_no = fields.Char(string='Serial No',tracking=True)
    work_order_date = fields.Char(string='Work Order Date',default=lambda self: fields.Date.today().strftime('%d/%m/%Y'))
    product_id = fields.Many2one('product.template',string='Part No.',tracking=True)
    description = fields.Char(string='Description',related='product_id.name',readonly=True)
    manufacturer = fields.Char(string='Manufacturer',related='product_id.manufacturer_id.name',readonly=True)
    cmm_rev_no = fields.Char(string='Rev No')
    cmm_no = fields.Char(string='CMM No')
    cmm_date = fields.Date(string='CMM Date')
    quantity = fields.Char(string='Qty',tracking=True,default=1)
    reason_removal = fields.Text(string='Reason for removal')
    issue_by = fields.Many2one('res.users',string='Issued By',default=lambda self: self.env.user)
    accept_by_id = fields.Many2one('user.stamp',string='Accepted By')
    company_id = fields.Many2one('res.company',string='Company',default=lambda self: self.env.company)
    state = fields.Selection([
            ('open', 'Open'),
            ('scrap', 'Scrap'),
            ('return', 'Return As It Is'),
            ('close', 'Close'),
        ],string='Status',default='open',tracking=True)

    delivery_status = fields.Selection([
        ('pending', 'Pending'),
        ('delivered', 'Delivered'),
    ], string='Delivery Status', default='pending', tracking=True)

    # CONDITION LINES
    condition_line_ids = fields.One2many('work.order.condition.line','work_order_id',string='Condition Details',copy=True)

    # ACTION LINES
    action_line_ids = fields.One2many('work.order.action.line','work_order_id',string='Actions',copy=True,)

    edit = fields.Boolean(string='Edit',default=True)

    scrap_reason = fields.Text(string='Scrap Reason',tracking=True,)

    return_reason = fields.Text(string='Return As It Is Reason',tracking=True,)

    street = fields.Char(string='Street', default='C29, Sector-88')
    street2 = fields.Char(string='Street 2', default='Gautam Buddha Nagar')
    city = fields.Char(string='City', default='Noida')
    zip = fields.Char(string='Zip', default='201301')

    state_id = fields.Many2one(
        'res.country.state',
        string="State",
        domain="[('country_id.code', '=', 'IN')]",
        default=lambda self: self.env['res.country.state'].search([
            ('name', '=', 'Uttar Pradesh'),
            ('country_id.code', '=', 'IN')
        ], limit=1)
    )

    country_id = fields.Many2one(
        'res.country',
        string='Country',
        default=lambda self: self.env['res.country'].search([
            ('code', '=', 'IN')
        ], limit=1)
    )

    order_type = fields.Selection(
        selection=[
            ('inspection_test', 'INSPECTION/TESTING'),
            ('inspected', 'INSPECTED/TESTED'),
            ('inspect', 'INSPECTED'),
            ('overhauled', 'OVERHAULED'),
            ('overhaul', 'OVERHAUL'),
            ('repaired', 'REPAIRED'),
            ('repair', 'REPAIR'),
            ('repair_test', 'REPAIR/FABRICATION'),
            ('inspection', 'INSPECTION'),
            ('modified', 'MODIFIED'),
            ('capacity_test', 'CAPACITY TEST'),
        ],
        string='Order Type', tracking=True,required=True)


    def action_create_indent(self):
        self.ensure_one()

        Requisition = self.env['requisition.slip']
        RequisitionLine = self.env['requisition.slip.line']

        # =========================================================
        # CHECK EXISTING REQUISITION FOR THIS WORK ORDER
        # =========================================================
        requisition = Requisition.search(
            [('work_order_id', '=', self.id)],
            limit=1
        )

        # =========================================================
        # CREATE REQUISITION
        # =========================================================
        if not requisition:
            requisition = Requisition.create({
                'work_order_id': self.id,
                'partner_id': self.partner_id.id,
                'product_id': self.product_id.id,
                'serial_no': self.serial_no,
            })

        # =========================================================
        # OPEN REQUISITION
        # =========================================================
        return {
            'type': 'ir.actions.act_window',
            'name': 'Requisition Slip',
            'res_model': 'requisition.slip',
            'view_mode': 'form',
            'res_id': requisition.id,
            'target': 'current',
        }


    def action_open_scrap_wizard(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': 'Scrap Work Order',
            'res_model': 'jss.work.order.scrap',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_work_order_id': self.id,
            },
        }

    def action_open_return_wizard(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': 'Return As It Is Work Order',
            'res_model': 'jss.work.order.return',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_work_order_id': self.id,
            },
        }

    @api.model_create_multi
    def create(self, vals_list):
        sequence_codes = {
            'cb': 'jss.work.order.cb',
            'sfty': 'jss.work.order.sfty',
            'av': 'jss.work.order.av',
            'wb': 'jss.work.order',
        }
        for vals in vals_list:
            if vals.get('order_no', 'New') == 'New':
                work_order_type = vals.get('work_order_type')
                sequence_code = sequence_codes.get(work_order_type)
                if sequence_code:
                    vals['order_no'] = self.env['ir.sequence'].next_by_code(sequence_code,fields.Date.today())
        return super().create(vals_list)



    @api.onchange('product_id')
    def update_cmm_no_rev_no(self):
        self.cmm_rev_no = False
        self.cmm_no = False
        self.cmm_date = False
        if self.product_id:
            cmm_ref = self.env['product.cmm.ref'].search([('product_id', '=', self.product_id.id)],limit=1,)
            if cmm_ref:
                self.cmm_rev_no = cmm_ref.revision_no
                self.cmm_no = cmm_ref.ref_no
                self.cmm_date = cmm_ref.issue_date



    def action_view_ca_form1(self):
        self.ensure_one()

        return {
            'type': 'ir.actions.act_window',
            'name': 'CA Form1',
            'res_model': 'ca.form1',
            'view_mode': 'list,form',
            'domain': [
                ('work_order_id', '=', self.id)
            ],
            'context': {
                'default_work_order_id': self.id,
            },
        }

    def action_work_order_preview(self):
        self.ensure_one()
        self.env['user.model.access'].check_print_permission('jss.work.order')
        report = self.env.ref('jss_maintenance.action_report_jss_work_order')
        url = f"/report/pdf/{report.report_name}/{self.id}"
        return {
            'type': 'ir.actions.act_url',
            'url': url,
            'target': 'new',
        }


class WorkOrderConditionLine(models.Model):
    _name = 'work.order.condition.line'
    _description = 'Work Order Condition Line'
    _order = 'sr_no, id'


    work_order_id = fields.Many2one('jss.work.order',string='Work Order',required=True,ondelete='cascade')
    sr_no = fields.Integer(string='Sr No')
    condition_id = fields.Many2one('work.order.condition',string='CONDITION',ondelete='restrict')
    description = fields.Text(string='Description',related='condition_id.description',readonly=True)


class WorkOrderActionLine(models.Model):
    _name = 'work.order.action.line'
    _description = 'Work Order Action Line'
    _order = 'sr_no, id'

    work_order_id = fields.Many2one('jss.work.order',string='Work Order',required=True,ondelete='cascade')
    sr_no = fields.Integer(string='Sr No')
    action_id = fields.Many2one('work.order.action',string='ACTION TO BE TAKEN',ondelete='restrict')
    description = fields.Text(string='Description',related='action_id.description',readonly=True)


class WorkOrderCondition(models.Model):
    _name = 'work.order.condition'
    _description = 'Work Order Condition'
    _order = 'id'
    _rec_name = 'header'

    code = fields.Char(string='Code',required=True)
    header = fields.Char(string='Header',required=True)
    description = fields.Text(string='Description')



class WorkOrderAction(models.Model):
    _name = 'work.order.action'
    _description = 'Work Order Action'
    _order = 'id'
    _rec_name = 'header'

    code = fields.Char(string='Code',required=True)
    header = fields.Char(string='Header',required=True)
    description = fields.Text(string='Description')
