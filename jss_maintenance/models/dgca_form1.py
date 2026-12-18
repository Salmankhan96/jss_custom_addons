from odoo import fields, models, api
from odoo.exceptions import ValidationError


class CAForm1(models.Model):
    _name = 'ca.form1'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'CA Form1'
    _rec_name = 'tracking_no'

    tracking_no = fields.Char(string='Form Tracking Number',readonly=True,copy=False,default='New')
    work_order_id = fields.Many2one('jss.work.order',string='Work Order')
    date = fields.Date(string='Date',default=lambda self: fields.Date.today())
    issue_by = fields.Many2one(
        'res.users',
        string='Issued By',
        default=lambda self: self.env.user,
        tracking=True
    )
    user_certifying_staff_id = fields.Many2one('user.stamp',string='Certifying Staff')
    remark = fields.Html(string='Remarks')
    company_id = fields.Many2one('res.company', string='Company', default=lambda self: self.env.company)
    approval_id = fields.Many2one('approval.number', string='Approval Number')
    line_ids = fields.One2many('ca.form1.line','form_id',string='Lines')
    street = fields.Char(string='Street')
    street2 = fields.Char(string='Street 2')
    city = fields.Char(string='City')
    zip = fields.Char(string='Zip')
    state_id = fields.Many2one('res.country.state', string="State", domain="[('country_id.code', '=', 'IN')]")
    country_id = fields.Many2one('res.country', string='Country')

    status = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
    ], string='Status', default='draft', tracking=True)

    edit = fields.Boolean(string='Edit',default=True)
    work_status = fields.Selection(
        string='Work Order Status',
        related='work_order_id.order_type',
        store=True
    )




    def action_print_ca_form1(self):
        self.ensure_one()
        self.env['user.model.access'].check_print_permission('ca.form1')
        return self.env.ref('jss_maintenance.action_report_ca_form1').report_action(self)


    def action_done(self):
        for rec in self:

            if rec.tracking_no == 'New':
                rec.tracking_no = self.env['ir.sequence'].next_by_code(
                    'ca.form1.sequence'
                ) or 'New'

            rec.write({
                'status': 'done'
            })

            if rec.work_order_id:
                work_order = rec.work_order_id

                # Get all Done CA Forms
                ca_forms = self.env['ca.form1'].search([
                    ('work_order_id', '=', work_order.id),
                    ('status', '=', 'done'),
                ])

                # Calculate total CA Form quantity
                total_ca_qty = sum(
                    float(qty or 0)
                    for qty in ca_forms.mapped('line_ids.quantity')
                )

                # Work Order quantity
                work_order_qty = float(work_order.quantity or 0)

                # Compare quantities
                if total_ca_qty >= work_order_qty:
                    work_order.write({
                        'edit': False,
                        'state': 'close',
                    })

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        return res

    @api.onchange('work_order_id')
    def _onchange_work_order_id(self):
        self.line_ids = [(5, 0, 0)]

        if not self.work_order_id:
            return

        # Update address fields from Work Order
        self.street = self.work_order_id.street
        self.street2 = self.work_order_id.street2
        self.city = self.work_order_id.city
        self.zip = self.work_order_id.zip
        self.state_id = self.work_order_id.state_id.id
        self.country_id = self.work_order_id.country_id.id

        # Store Requisition Validation
        if self.work_order_id.order_type != 'inspected':
            store_req = self.env['requisition.slip'].search([
                ('work_order_id', '=', self.work_order_id.id)
            ], limit=1)

            if not store_req:
                raise ValidationError(
                    "Please create Store Requisition first!!"
                )

        # Update Product Lines
        product = self.work_order_id.product_id

        if product and product.name != 'AS PER ATTACHED LIST':
            self.line_ids = [(0, 0, {
                'sr_no': '1',
                'product_id': product.id,
                'quantity': self.work_order_id.quantity,
                'serial_no': self.work_order_id.serial_no or 'NA',
                'work_status': self.work_order_id.order_type or 'NA',
            })]


class CAForm1Line(models.Model):
    _name = 'ca.form1.line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'CA Form1 Line'

    form_id = fields.Many2one('ca.form1',string='CA Form1',ondelete='cascade')
    sr_no = fields.Char(string='SR No',readonly=True,copy=False)
    product_id = fields.Many2one('product.template',string='Part No.')
    description = fields.Char(string='Description',related='product_id.name',readonly=True)
    quantity = fields.Char(string='Quantity')
    serial_no = fields.Char(string='Serial/Batch No')
    work_status = fields.Selection(
        selection=[
            ('inspected', 'Inspected/Tested'),
            ('overhauled', 'Overhauled'),
            ('repaired', 'Repaired'),
            ('inspection', 'Inspection'),
            ('modified', 'Modified'),
        ],
        string='Work Order Type',tracking=True)


    def get_status_work_display(self):
        """Returns the display label for the current status_work value."""
        return dict(self._fields['work_status'].selection).get(self.work_status, '')

    @api.model_create_multi
    def create(self, vals_list):
        # Group existing sequence numbers by CA Form
        next_numbers = {}
        for vals in vals_list:
            if vals.get('sr_no'):
                continue
            form_id = vals.get('form_id')
            if not form_id:
                vals['sr_no'] = '1'
                continue
            # Calculate next number only once for this form
            if form_id not in next_numbers:
                existing_lines = self.search([('form_id', '=', form_id)])

                numbers = []
                for line in existing_lines:
                    try:
                        numbers.append(int(line.sr_no))
                    except (ValueError, TypeError):
                        pass
                next_numbers[form_id] = max(numbers, default=0) + 1
            # Assign current number
            vals['sr_no'] = str(next_numbers[form_id])
            # Increment for next line in the same create() call
            next_numbers[form_id] += 1
        return super().create(vals_list)


    def write(self, vals):
        result = super().write(vals)

        for record in self:
            # Generate SR No if it is blank
            if not record.sr_no:
                if record.form_id:
                    existing_lines = self.search([('form_id', '=', record.form_id.id),('id', '!=', record.id)])
                    numbers = []
                    for line in existing_lines:
                        try:
                            numbers.append(int(line.sr_no))
                        except (ValueError, TypeError):
                            pass

                    record.sr_no = str(max(numbers, default=0) + 1)
                else:
                    record.sr_no = '1'
        return result



class UserStamp(models.Model):
    _name = 'user.stamp'
    _description = 'User Stamp'

    name = fields.Char(string='Stamp Name')
    stamp = fields.Image(string='Stamp', max_width=1024, max_height=1024)

