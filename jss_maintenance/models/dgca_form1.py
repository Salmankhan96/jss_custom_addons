from odoo import fields, models, api
from odoo.exceptions import ValidationError


class CAForm1(models.Model):
    _name = 'ca.form1'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'CA Form1'
    _order = 'id desc'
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
    user_certifying_staff_id = fields.Many2one('user.stamp',string='Certifying Staff',required=True)
    # remark = fields.Html(string='Remarks')
    remark1 = fields.Text(string='Remarks')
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
    serial_no = fields.Char(
        string='Serial/Batch No',
        compute='_compute_serial_no',
        store=True
    )

    work_order_type = fields.Selection(
        related='work_order_id.work_order_type',
        string='Work Order Type',
        store=True
    )

    @api.depends('work_order_type','line_ids','line_ids.serial_no')
    def _compute_serial_no(self):
        for rec in self:
            if rec.work_order_type == 'wb' and len(rec.line_ids) == 1:
                rec.serial_no = rec.line_ids[0].serial_no
            else:
                rec.serial_no = False



    def action_preview_ca_from1(self):
        self.ensure_one()
        self.env['user.model.access'].check_print_permission('jss.work.order')
        report = self.env.ref('jss_maintenance.action_report_ca_form1')
        url = f"/report/pdf/{report.report_name}/{self.id}"
        return {
            'type': 'ir.actions.act_url',
            'url': url,
            'target': 'new',
        }

    def action_done(self):

        for rec in self:

            # ==================================
            # STEP 1: GENERATE SEQUENCE
            # ==================================

            if rec.tracking_no == 'New':

                work_order_type = rec.work_order_id.work_order_type

                if work_order_type == 'wb':
                    sequence_code = 'ca.form1.wb'
                else:
                    sequence_code = 'ca.form1.sequence'

                rec.tracking_no = self.env['ir.sequence'].next_by_code(
                    sequence_code,
                    sequence_date=rec.date or fields.Date.today()
                ) or 'New'

            # ==================================
            # STEP 2: UPDATE STATUS
            # ==================================

            rec.write({
                'status': 'done',
                'edit': False,
            })

            if not rec.work_order_id:
                continue

            work_order = rec.work_order_id

            # ==================================
            # STEP 3: GET ALL DONE CA FORMS
            # ==================================

            ca_forms = self.env['ca.form1'].search([
                ('work_order_id', '=', work_order.id),
                ('status', '=', 'done'),
            ])

            # ==================================
            # STEP 4: CHECK PRODUCT
            # ==================================

            if work_order.product_id.name != 'AS PER ATTACHED LIST':

                # Normal Product: All CA Form quantities
                total_ca_qty = sum(
                    float(line.quantity or 0)
                    for line in ca_forms.mapped('line_ids')
                )

                # Work Order quantity
                work_order_qty = float(work_order.quantity or 0)

                # Compare quantities
                if total_ca_qty >= work_order_qty:
                    work_order.write({
                        'edit': False,
                        'state': 'close',
                    })

            else:

                # ==================================
                # STEP 5: ATTACHED LIST VALIDATION
                # ==================================

                attached_lists = self.env['cabin.attached'].search([
                    ('work_order_id', '=', work_order.id)
                ])

                if not attached_lists:
                    continue

                required_qty = {}
                completed_qty = {}

                # Required Quantity
                for attached in attached_lists:

                    for line in attached.line_ids:

                        if not line.product_id:
                            continue

                        product_id = line.product_id.id

                        required_qty[product_id] = (
                                required_qty.get(product_id, 0)
                                + float(line.product_qty or 0)
                        )

                # Completed Quantity
                for line in ca_forms.mapped('line_ids'):

                    if not line.product_id:
                        continue

                    product_id = line.product_id.id

                    completed_qty[product_id] = (
                            completed_qty.get(product_id, 0)
                            + float(line.quantity or 0)
                    )

                # Check all products
                all_completed = bool(required_qty) and all(
                    completed_qty.get(product_id, 0) >= required
                    for product_id, required in required_qty.items()
                )

                if all_completed:
                    work_order.write({
                        'edit': False,
                        'state': 'close',
                    })



    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        return res


    def write(self,vals):
        res = super().write(vals)
        return res


    @api.onchange('work_order_id')
    def _onchange_work_order_id(self):

        self.line_ids = [(5, 0, 0)]

        if not self.work_order_id:
            return

        work_order = self.work_order_id

        # ==================================
        # STEP 1: UPDATE ADDRESS
        # ==================================

        self.street = work_order.street
        self.street2 = work_order.street2
        self.city = work_order.city
        self.zip = work_order.zip
        self.state_id = work_order.state_id.id
        self.country_id = work_order.country_id.id

        # ==================================
        # STEP 2: STORE REQUISITION
        # ==================================

        if work_order.order_type != 'inspected':

            store_req = self.env['requisition.slip'].search([
                ('work_order_id', '=', work_order.id)
            ], limit=1)

            if not store_req:
                raise ValidationError(
                    "Please create Store Requisition first!!"
                )

        product = work_order.product_id

        if not product:
            return

        # ==================================
        # CASE 1: NORMAL PRODUCT
        # ==================================

        if product.name != 'AS PER ATTACHED LIST':

            # Calculate already used quantity
            ca_lines = self.env['ca.form1.line'].search([
                ('form_id.work_order_id', '=', work_order.id),
                ('form_id.status', '=', 'done'),
            ])

            used_qty = sum(
                float(line.quantity or 0)
                for line in ca_lines
            )

            remaining_qty = float(work_order.quantity or 0) - float(used_qty or 0)

            remaining_qty_display = f"{remaining_qty:02.0f}"

            if remaining_qty <= 0:
                raise ValidationError(
                    "Work Order quantity has already been completed!"
                )

            self.line_ids = [(0, 0, {
                'sr_no': '1',
                'product_id': product.id,
                'quantity': remaining_qty_display,
                'serial_no': work_order.serial_no or 'NA',
                'work_status': work_order.order_type or 'NA',
            })]

        # ==================================
        # CASE 2: AS PER ATTACHED LIST
        # ==================================

        else:

            attached_lists = self.env['cabin.attached'].search([
                ('work_order_id', '=', work_order.id)
            ])

            if not attached_lists:
                raise ValidationError(
                    "Please create Attached List first!"
                )

            lines = []
            sr_no = 1

            for attached in attached_lists:

                for line in attached.line_ids:

                    # Already used quantity product-wise
                    ca_lines = self.env['ca.form1.line'].search([
                        ('form_id.work_order_id', '=', work_order.id),
                        ('form_id.status', '=', 'done'),
                        ('product_id', '=', line.product_id.id),
                    ])

                    used_qty = sum(
                        float(ca_line.quantity or 0)
                        for ca_line in ca_lines
                    )

                    remaining_qty = (
                            float(line.product_qty or 0) - used_qty
                    )

                    if remaining_qty <= 0:
                        continue

                    lines.append((0, 0, {
                        'sr_no': str(sr_no),
                        'product_id': line.product_id.id,
                        'quantity': remaining_qty,
                        'serial_no': 'NA',
                        'work_status': work_order.order_type or 'NA',
                    }))

                    sr_no += 1

            if not lines:
                raise ValidationError(
                    "All Attached List quantities have been completed!"
                )

            self.line_ids = lines



class CAForm1Line(models.Model):
    _name = 'ca.form1.line'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'CA Form1 Line'

    form_id = fields.Many2one(
        'ca.form1',
        string='CA Form1',
        ondelete='cascade'
    )

    sr_no = fields.Char(
        string='SR No',
        readonly=True,
        copy=False
    )

    product_id = fields.Many2one(
        'product.template',
        string='Part No.'
    )

    description = fields.Char(
        string='Description',
        related='product_id.name',
        readonly=True
    )

    quantity = fields.Char(
        string='Quantity'
    )

    serial_no = fields.Char(
        string='Serial/Batch No'
    )

    work_status = fields.Selection(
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
        string='Work Order Type',
        tracking=True
    )

    @api.constrains('product_id', 'quantity', 'form_id')
    def _check_attached_quantity(self):

        for rec in self:

            work_order = rec.form_id.work_order_id

            if not work_order:
                continue

            # ==================================
            # STEP 1: CHECK WORK ORDER TYPE
            # ==================================

            if work_order.work_order_type not in ('cb', 'wb', 'av', 'sfty'):
                continue

            # ==================================
            # STEP 2: CHECK PRODUCT NAME
            # ==================================

            if work_order.product_id.name != 'AS PER ATTACHED LIST':

                # Match with Work Order Quantity

                ca_lines = self.search([
                    ('form_id.work_order_id', '=', work_order.id),
                ])

                total_ca_qty = sum(
                    float(line.quantity or 0)
                    for line in ca_lines
                )

                work_order_qty = float(work_order.quantity or 0)

                if total_ca_qty > work_order_qty:
                    raise ValidationError(
                        "Work Order Quantity Exceeded!\n\n"
                        f"Work Order Quantity: {work_order_qty}\n"
                        f"CA Form Total Quantity: {total_ca_qty}\n"
                        f"Remaining Quantity: "
                        f"{work_order_qty - (total_ca_qty - float(rec.quantity or 0))}\n\n"
                        "You cannot create CA Form quantity greater "
                        "than Work Order quantity."
                    )

            else:

                # ==================================
                # STEP 3: MATCH WITH ATTACHED LIST
                # ==================================

                if not rec.product_id:
                    continue

                # Find Attached List
                attached_lists = self.env['cabin.attached'].search([
                    ('work_order_id', '=', work_order.id)
                ])

                if not attached_lists:
                    raise ValidationError(
                        "Please create Attached List first!"
                    )

                attached_lines = attached_lists.mapped(
                    'line_ids'
                ).filtered(
                    lambda line: line.product_id.id == rec.product_id.id
                )

                if not attached_lines:
                    raise ValidationError(
                        f"Product {rec.product_id.name} is not available "
                        "in Attached List!"
                    )

                # Attached quantity
                allowed_qty = sum(
                    float(line.product_qty or 0)
                    for line in attached_lines
                )

                # Get all CA Form lines for this Work Order and Product
                ca_lines = self.search([
                    ('form_id.work_order_id', '=', work_order.id),
                    ('product_id', '=', rec.product_id.id),
                ])

                total_ca_qty = sum(
                    float(line.quantity or 0)
                    for line in ca_lines
                )

                if total_ca_qty > allowed_qty:
                    raise ValidationError(
                        "Attached List Quantity Exceeded!\n\n"
                        f"Part No.: {rec.product_id.name}\n"
                        f"Attached Quantity: {allowed_qty}\n"
                        f"CA Form Total Quantity: {total_ca_qty}\n"
                        f"Remaining Quantity: "
                        f"{allowed_qty - (total_ca_qty - float(rec.quantity or 0))}\n\n"
                        "You cannot create CA Form quantity greater "
                        "than Attached List quantity."
                    )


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

