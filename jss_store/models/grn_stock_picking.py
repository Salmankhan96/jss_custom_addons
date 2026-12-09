from odoo import models, fields,api


class StockPicking(models.Model):
    _inherit = 'stock.picking'


    product_location_id = fields.Many2one('product.location',string="Location")
    received_date = fields.Date(string="Received Date")
    issue_date = fields.Date(string="Issue Date")
    work_order_id = fields.Many2one(
        'jss.work.order',
        string='Work Order',
        tracking=True,
    )

    def action_print_grn(self):
        self.ensure_one()
        return self.env.ref('jss_store.action_report_grn').report_action(self)


class StockMove(models.Model):
    _inherit = 'stock.move'

    batch_lot_serial_no = fields.Char(
        string='Batch/Lot/Serial No.',
        compute='_compute_batch_lot_serial_no',
        store=False,
    )

    expiry_date = fields.Date(string='Expiry Date', readonly=True)

    remarks = fields.Char(string="Remarks")

    # release_note = fields.Char(related='product_id.release_note', readonly=False)

    @api.depends(
        'move_line_ids',
        'move_line_ids.lot_id',
        'move_line_ids.lot_id.name',
        'move_line_ids.lot_id.expiration_date',
    )
    def _compute_batch_lot_serial_no(self):
        for move in self:
            lots = move.move_line_ids.mapped('lot_id')

            move.batch_lot_serial_no = ', '.join(lots.mapped('name'))
            move.expiry_date = (lots[0].expiration_date if lots else False)


class ProductLocation(models.Model):
    _name = 'product.location'
    _description = 'Product Location'

    name = fields.Char(string="Location")
