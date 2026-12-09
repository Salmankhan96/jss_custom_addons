from odoo import fields, models, api


class DeliveryNote(models.Model):
    _name = "delivery.note"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = "Delivery Note"
    _rec_name = "delivery_no"

    delivery_no = fields.Char(string="Delivery Note No.",required=True,copy=False,readonly=True,default="New",)
    date = fields.Date(string="Date",default=fields.Date.context_today,required=True,tracking=True)
    company_id = fields.Many2one('res.company',string='Company',default=lambda self: self.env.company)
    partner_id = fields.Many2one('res.partner',string='Customer',required=True,tracking=True,domain=[('is_customer', '=', True),('parent_id', '=', False)])
    partner_shipping_addr = fields.Many2one(comodel_name='res.partner',string='Delivery Address',compute='_compute_partner_shipping_id',store=True,readonly=False,precompute=True,check_company=True,help="Delivery address.",domain=[('is_customer', '=', True)])
    work_order_ids = fields.Many2many('jss.work.order','delivery_note_work_order_rel','delivery_note_id','work_order_id',string='Work Order No.')
    line_ids = fields.One2many(comodel_name='delivery.note.line',inverse_name='delivery_note_id',string='Delivery Lines',)
    ca_form1_id = fields.Many2one(comodel_name='ca.form1',string='CA Form 1')
    status = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done'),
        ('sent', 'Email sent'),
    ], string='Status', default='draft', tracking=True)

    edit = fields.Boolean(string='Edit', default=True)

    @api.depends('partner_id')
    def _compute_partner_shipping_id(self):
        for record in self:
            record.partner_shipping_addr = False

            if record.partner_id:
                delivery_address = record.partner_id.child_ids.filtered(
                    lambda p: p.type == 'delivery'
                )[:1]

                if delivery_address:
                    record.partner_shipping_addr = delivery_address


    def action_sent_email(self):
        template = self.env.ref('jss_store.email_template_delivery_note')

        for record in self:
            template.send_mail(record.id,force_send=True,)
            record.status = 'sent'

        return True


    def action_print_delivery_note(self):
        self.ensure_one()
        self.env['user.model.access'].check_print_permission('delivery.note')
        return self.env.ref('jss_store.action_report_delivery_note').report_action(self)

    def action_done(self):
        for rec in self:
            # Generate Delivery Number
            if rec.delivery_no == 'New':
                rec.delivery_no = (
                        self.env['ir.sequence'].next_by_code('delivery.note') or 'New'
                )

            # Update Delivery Note
            rec.write({
                'status': 'done',
                'edit': False,
            })

            # Update CA Form 1
            ca_form1_id = self.env['ca.form1'].search([
                ('work_order_id', 'in', rec.work_order_ids.ids)
            ])

            if ca_form1_id:
                ca_form1_id.write({
                    'status': 'done',
                    'edit': False,
                })

            # Update Work Order Delivery Status
            if rec.work_order_ids:
                rec.work_order_ids.write({
                    'delivery_status': 'delivered',
                })

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        return records

    @api.onchange('partner_id')
    def _onchange_partner_id(self):
        self.work_order_ids = [(5, 0, 0)]
        self.line_ids = [(5, 0, 0)]

    @api.onchange('work_order_ids')
    def _onchange_work_order_ids(self):
        lines = []
        for index, work_order in enumerate(self.work_order_ids, start=1):
            work_order_id = work_order.id.origin or work_order.id

            ca_form = self.env['ca.form1'].search([('work_order_id', '=', work_order_id)],order='id desc',limit=1)
            if work_order.state == 'close':
                remark = 'Serviceable'
            elif work_order.state == 'scrap':
                remark = 'Scrap'
            elif work_order.state == 'return':
                remark = 'Unserviceable'
            else:
                remark = ''

            lines.append((0, 0, {
                'sr_no': str(index),
                'ro_so_po_no': work_order.ro_so_po_no,
                'ro_so_po_date': work_order.ro_so_po_date,
                'product_id': work_order.product_id.id,
                'quantity': work_order.quantity,
                'batch_no_serial_no': work_order.serial_no or 'NA',
                'ca_form_no': ca_form.tracking_no if ca_form else 'NA',
                'work_order_no': work_order.order_no,
                'remark': remark,
            }))

        self.line_ids = [(5, 0, 0)] + lines



class DeliveryNoteLine(models.Model):
    _name = "delivery.note.line"
    _description = "Delivery Note Line"

    delivery_note_id = fields.Many2one('delivery.note',string='Delivery Note',ondelete='cascade',required=True,)
    sr_no = fields.Char(string="S/No")
    ro_so_po_no = fields.Char(string='RO/SO/PO No.',tracking=True)
    ro_so_po_date = fields.Date(string='Date',tracking=True)
    product_id = fields.Many2one('product.template',string='Part No.',tracking=True)
    description = fields.Char(string='Description',related='product_id.name',readonly=True)
    quantity = fields.Char(string='Qty',tracking=True)
    batch_no_serial_no = fields.Char(string='Batch No./Serial No.',tracking=True)
    ca_form_no = fields.Char(string='CA Form No.',tracking=True)
    work_order_no = fields.Char(string='Work Order No.',tracking=True)
    remark = fields.Char(string='Remark',tracking=True)