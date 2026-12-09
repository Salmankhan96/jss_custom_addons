from odoo import api, fields, models, _
from odoo.exceptions import UserError
from odoo.tools.float_utils import float_compare


class MaterialIssueWizard(models.TransientModel):
    _name = 'material.issue.wizard'
    _description = 'Material Issue Wizard'

    requisition_line_id = fields.Many2one('requisition.slip.line', required=True, readonly=True)
    requisition_id = fields.Many2one('requisition.slip', related='requisition_line_id.requisition_id', readonly=True)
    issue_qty = fields.Float(related='requisition_line_id.issue_qty', readonly=True)
    line_ids = fields.One2many('material.issue.wizard.line', 'wizard_id', string='Available Stock')

    @api.model
    def default_get(self, fields_list):
        vals = super().default_get(fields_list)
        line = self.env['requisition.slip.line'].browse(self.env.context.get('default_requisition_line_id')).exists()

        if not line:
            return vals

        vals['requisition_line_id'] = line.id

        # =========================================================
        # GET AVAILABLE INTERNAL STOCK
        # =========================================================

        quants = self.env['stock.quant'].search([
            ('product_id', '=', line.product_id.id),
            ('location_id.usage', '=', 'internal'),
            ('quantity', '>', 0),
        ])

        # =========================================================
        # GROUP STOCK
        #
        # Vendor/source is also part of the grouping.
        # =========================================================

        grouped = {}
        for quant in quants:
            received_partner = False

            # -----------------------------------------------------
            # Find the incoming receipt for this product + lot
            # -----------------------------------------------------

            if quant.lot_id:
                incoming_move_line = self.env['stock.move.line'].search([
                    ('product_id', '=', quant.product_id.id),
                    ('lot_id', '=', quant.lot_id.id),
                    ('state', '=', 'done'),
                    ('picking_id.picking_type_id.code', '=', 'incoming'),
                    ('picking_id.partner_id', '!=', False),
                ], order='date desc, id desc', limit=1)

                if incoming_move_line:
                    received_partner = (
                        incoming_move_line.picking_id.partner_id
                    )

            # -----------------------------------------------------
            # Fallback
            # -----------------------------------------------------

            if not received_partner:
                if quant.owner_id:
                    received_partner = quant.owner_id
                else:
                    received_partner = (line.requisition_id.company_id.partner_id or self.env.company.partner_id)

            # -----------------------------------------------------
            # IMPORTANT:
            # Include source/vendor in grouping key
            # -----------------------------------------------------

            key = (
                quant.owner_id.id or 0,
                quant.lot_id.id or 0,
                quant.location_id.id,
                received_partner.id or 0,
            )

            grouped[key] = grouped.get(key, 0.0) + (quant.quantity - quant.reserved_quantity)

        # =========================================================
        # CREATE WIZARD LINES
        # =========================================================

        line_vals = []

        for (owner_id,lot_id,location_id,source_id,), available_qty in grouped.items():
            if available_qty <= 0:
                continue

            lot = (self.env['stock.lot'].browse(lot_id) if lot_id else self.env['stock.lot'])

            owner = (self.env['res.partner'].browse(owner_id) if owner_id else self.env['res.partner'])

            source = (self.env['res.partner'].browse(source_id) if source_id else self.env['res.partner'])

            # -----------------------------------------------------
            # Get representative quant
            # -----------------------------------------------------

            representative_quant = self.env['stock.quant'].search([
                ('product_id', '=', line.product_id.id),
                ('location_id', '=', location_id),
                ('lot_id', '=', lot_id),
                ('owner_id', '=', owner_id),
                ('quantity', '>', 0),
            ], order='id', limit=1)

            if not representative_quant:
                continue

            # -----------------------------------------------------
            # CREATE WIZARD LINE
            # -----------------------------------------------------

            line_vals.append((0, 0, {
                'quant_id': representative_quant.id,
                'product_id': line.product_id.id,
                'lot_id': (lot.id if lot_id else False),
                'expiry_date': ( lot.expiration_date if lot_id else False),
                'owner_id': (owner.id if owner_id else False ),
                'source_id': (source.id if source else False),
                'location_id': (representative_quant.location_id.id),
                'available_qty': available_qty,
            }))

        vals['line_ids'] = line_vals
        return vals

    def _get_selected_quant(self, stock_line, source_root=None, required_qty=0.0):
        """Resolve a *current* quant for the selected product/lot/owner.

        The wizard is transient and a stock.quant row may be merged/recreated
        after the wizard was opened. Therefore quant_id/location_id are only
        hints. The current database stock is authoritative.

        Preference order:
        1. The exact location stored on the wizard line, if still valid.
        2. The internal transfer operation's default source location tree.
        3. Any internal location carrying the selected product/lot/owner.
        """
        Quant = self.env['stock.quant']
        product = stock_line.product_id
        if not product:
            raise UserError(_('No product was found for the selected stock line.'))

        base_domain = [
            ('product_id', '=', product.id),
            ('lot_id', '=', stock_line.lot_id.id if stock_line.lot_id else False),
            ('owner_id', '=', stock_line.owner_id.id if stock_line.owner_id else False),
            ('quantity', '>', 0),
            ('location_id.usage', '=', 'internal'),
        ]

        candidate_domains = []
        if stock_line.location_id and stock_line.location_id.exists() and stock_line.location_id.usage == 'internal':
            candidate_domains.append(base_domain + [('location_id', '=', stock_line.location_id.id)])

        if source_root and source_root.exists():
            candidate_domains.append(base_domain + [('location_id', 'child_of', source_root.id)])

        candidate_domains.append(base_domain)

        candidates = self.env['stock.quant']
        seen = set()
        for domain in candidate_domains:
            for quant in Quant.search(domain, order='id'):
                if quant.id not in seen:
                    candidates |= quant
                    seen.add(quant.id)

        if not candidates:
            raise UserError(_(
                'No current stock was found for the selected Part/Lot/Source.'
            ))

        # Prefer a location that can satisfy the complete issue quantity.
        # This avoids selecting a partially available quant when another
        # matching location has enough free stock.
        rounding = product.uom_id.rounding
        ordered = sorted(
            candidates,
            key=lambda q: (
                float(q.quantity - q.reserved_quantity) < required_qty,
                -(q.quantity - q.reserved_quantity),
                q.id,
            ),
        )
        for quant in ordered:
            free_qty = max(quant.quantity - quant.reserved_quantity, 0.0)
            if float_compare(free_qty, required_qty, precision_rounding=rounding) >= 0:
                return quant

        # Return the best current candidate so the caller can show the exact
        # available quantity in the error message.
        return ordered[0]

    def _get_live_available_qty(self, stock_line, source_location):
        """Return current free quantity for exact product/lot/location/owner."""
        domain = [
            ('product_id', '=', stock_line.product_id.id),
            ('location_id', '=', source_location.id),
            ('lot_id', '=', stock_line.lot_id.id if stock_line.lot_id else False),
            ('owner_id', '=', stock_line.owner_id.id if stock_line.owner_id else False),
            ('quantity', '>', 0),
        ]
        quants = self.env['stock.quant'].search(domain)
        return sum(max(quant.quantity - quant.reserved_quantity, 0.0) for quant in quants)

    def action_issue_material(self):
        self.ensure_one()

        selected = self.line_ids.filtered('selected')

        if len(selected) != 1:
            raise UserError(
                _('Please select exactly one stock line.')
            )

        stock_line = selected[0]
        req = self.requisition_line_id

        if not req:
            raise UserError(
                _('Requisition line was not found.')
            )

        if req.issue:
            raise UserError(
                _('Material Issue has already been completed for this line.')
            )

        if req.issue_qty <= 0:
            raise UserError(
                _('Please enter Issue Quantity greater than zero.')
            )

        company = (
                req.requisition_id.company_id
                or self.env.company
        )

        # =========================================================
        # 1. FIND INTERNAL TRANSFER OPERATION TYPE
        # =========================================================

        picking_type = self.env['stock.picking.type'].search([
            ('code', '=', 'outgoing'),
            ('company_id', '=', company.id),
        ], limit=1)

        if not picking_type:
            picking_type = self.env['stock.picking.type'].search([
                ('code', '=', 'outgoing'),
                '|',
                ('company_id', '=', company.id),
                ('company_id', '=', False),
            ], limit=1)

        if not picking_type:
            raise UserError(
                _('Internal Transfer operation type was not found.')
            )

        source_root = picking_type.default_location_src_id

        if not source_root:
            raise UserError(
                _(
                    'Source location is not configured for '
                    'Internal Transfer operation type.'
                )
            )

        # =========================================================
        # 2. GET SELECTED STOCK QUANT
        # =========================================================

        selected_quant = self._get_selected_quant(
            stock_line,
            source_root=source_root,
            required_qty=req.issue_qty,
        )

        if not selected_quant:
            raise UserError(
                _('No stock was found for the selected stock line.')
            )

        source_location = selected_quant.location_id

        if not source_location:
            raise UserError(
                _('Source location was not found for the selected stock.')
            )

        # =========================================================
        # 3. CHECK LIVE AVAILABLE QUANTITY
        # =========================================================

        live_available_qty = self._get_live_available_qty(
            stock_line,
            source_location,
        )

        rounding = req.product_id.uom_id.rounding

        if float_compare(
                live_available_qty,
                req.issue_qty,
                precision_rounding=rounding,
        ) < 0:
            raise UserError(_(
                'Selected source/lot does not have enough stock.\n\n'
                'Product: %s\n'
                'Issue Quantity: %s\n'
                'Available Quantity: %s\n'
                'Source Location: %s'
            ) % (
                                req.product_id.display_name,
                                req.issue_qty,
                                live_available_qty,
                                source_location.display_name,
                            ))

        # =========================================================
        # 4. CUSTOMER / DESTINATION LOCATION
        # =========================================================

        partner = req.requisition_id.partner_id

        if not partner:
            raise UserError(
                _('Please select a customer on the Requisition Slip.')
            )

        destination_location = partner.property_stock_customer

        if not destination_location:
            raise UserError(_(
                'Customer stock location was not found for %s.'
            ) % partner.display_name)

        # =========================================================
        # 5. CREATE INTERNAL TRANSFER
        # =========================================================

        picking = self.env['stock.picking'].create({
            'picking_type_id': picking_type.id,

            # Source
            'location_id': source_location.id,

            # Destination
            'location_dest_id': destination_location.id,

            # Customer
            'partner_id': partner.id,

            # Source Document
            'origin': req.requisition_id.name,

            # Company
            'company_id': company.id,

            # Scheduled Date
            'scheduled_date': fields.Datetime.now(),
            'issue_date': fields.Datetime.now(),
            'work_order_id': req.requisition_id.work_order_id.id,
        })

        if not picking:
            raise UserError(
                _('Internal Transfer could not be created.')
            )

        # =========================================================
        # 6. CREATE STOCK MOVE
        # =========================================================

        move = self.env['stock.move'].create({
            'name': req.product_id.display_name,
            'product_id': req.product_id.id,
            'product_uom_qty': req.issue_qty,
            'product_uom': req.product_id.uom_id.id,
            'picking_id': picking.id,
            'location_id': source_location.id,
            'location_dest_id': destination_location.id,
            'company_id': company.id,
            'restrict_partner_id': (
                stock_line.owner_id.id
                if stock_line.owner_id
                else False
            ),
        })

        if not move:
            raise UserError(
                _('Stock move could not be created.')
            )

        # =========================================================
        # 7. CONFIRM PICKING
        # =========================================================

        picking.action_confirm()

        # =========================================================
        # 8. CREATE MOVE LINE
        # =========================================================

        move_line = self.env['stock.move.line'].create({
            'picking_id': picking.id,
            'move_id': move.id,
            'company_id': company.id,
            'product_id': req.product_id.id,
            'product_uom_id': req.product_id.uom_id.id,
            # Source
            'location_id': source_location.id,
            # Destination
            'location_dest_id': destination_location.id,
            # Odoo 18 Done Quantity
            'quantity': req.issue_qty,
            # Mark as picked
            'picked': True,
            # Lot / Serial
            'lot_id': (
                stock_line.lot_id.id
                if stock_line.lot_id
                else False
            ),
            # Owner
            'owner_id': (
                stock_line.owner_id.id
                if stock_line.owner_id
                else False
            ),
        })

        if not move_line:
            raise UserError(
                _('Stock move line could not be created.')
            )

        # =========================================================
        # 9. FLUSH DATABASE
        # =========================================================

        self.env.cr.flush()

        # =========================================================
        # 10. VALIDATE PICKING
        # =========================================================

        result = picking.button_validate()

        # =========================================================
        # 11. HANDLE VALIDATION RESULTS
        # =========================================================

        if isinstance(result, dict):

            res_model = result.get('res_model')

            # -----------------------------------------------------
            # EXPIRED LOT CONFIRMATION
            #
            # IMPORTANT:
            # expiry.picking.confirmation does NOT return res_id.
            #
            # So DON'T browse res_id.
            #
            # Directly validate again with skip_expired=True.
            # -----------------------------------------------------

            if res_model == 'expiry.picking.confirmation':

                result = picking.with_context(
                    skip_expired=True
                ).button_validate()

            # -----------------------------------------------------
            # IMMEDIATE TRANSFER
            # -----------------------------------------------------

            elif res_model == 'stock.immediate.transfer':

                res_id = result.get('res_id')

                if res_id:

                    wizard = (
                        self.env['stock.immediate.transfer']
                        .browse(res_id)
                        .exists()
                    )

                    if wizard:
                        result = wizard.process()

            # -----------------------------------------------------
            # BACKORDER
            # -----------------------------------------------------

            elif res_model == 'stock.backorder.confirmation':

                res_id = result.get('res_id')

                if res_id:

                    wizard = (
                        self.env['stock.backorder.confirmation']
                        .browse(res_id)
                        .exists()
                    )

                    if wizard:
                        result = wizard.process_cancel_backorder()

        # =========================================================
        # 12. HANDLE SECOND VALIDATION RESULT
        # =========================================================

        if isinstance(result, dict):

            res_model = result.get('res_model')

            # If another immediate transfer wizard is returned
            if res_model == 'stock.immediate.transfer':

                res_id = result.get('res_id')

                if res_id:

                    wizard = (
                        self.env['stock.immediate.transfer']
                        .browse(res_id)
                        .exists()
                    )

                    if wizard:
                        result = wizard.process()

            # If backorder wizard is returned
            elif res_model == 'stock.backorder.confirmation':

                res_id = result.get('res_id')

                if res_id:

                    wizard = (
                        self.env['stock.backorder.confirmation']
                        .browse(res_id)
                        .exists()
                    )

                    if wizard:
                        result = wizard.process_cancel_backorder()

        # =========================================================
        # 13. FLUSH DATABASE AGAIN
        # =========================================================

        self.env.cr.flush()

        # =========================================================
        # 14. RELOAD PICKING
        # =========================================================

        picking = self.env['stock.picking'].browse(
            picking.id
        ).exists()

        if not picking:
            raise UserError(
                _('Material Issue picking was not found.')
            )

        # =========================================================
        # 15. FINAL STATE CHECK
        # =========================================================

        if picking.state != 'done':

            move = self.env['stock.move'].browse(
                move.id
            ).exists()

            done_qty = 0.0

            if move:
                done_qty = sum(
                    move.move_line_ids.mapped('quantity')
                )

            raise UserError(_(
                'Material Issue could not be completed.\n\n'
                'Picking: %s\n'
                'Picking State: %s\n'
                'Move State: %s\n'
                'Issue Quantity: %s\n'
                'Done Quantity: %s\n'
                'Source Location: %s\n'
                'Destination Location: %s'
            ) % (
                                picking.name,
                                picking.state,
                                move.state if move else 'N/A',
                                req.issue_qty,
                                done_qty,
                                source_location.display_name,
                                destination_location.display_name,
                            ))

        # =========================================================
        # 16. UPDATE REQUISITION LINE
        # =========================================================

        req.write({
            'issue_date': fields.Date.context_today(self),

            'serial_lot_batch_no': (
                stock_line.lot_id.name
                if stock_line.lot_id
                else False
            ),

            'expiry_date': stock_line.lot_id.expiration_date
                if stock_line.lot_id
                else False,

            'source': (
                stock_line.source_id.id
                if stock_line.source_id
                else False
            ),

            'issue': (
                    float_compare(
                        req.issue_qty,
                        req.required_qty,
                        precision_rounding=rounding,
                    ) == 0
            ),
        })

        # =========================================================
        # 17. UPDATE REQUISITION STATUS
        # =========================================================

        requisition = req.requisition_id

        if requisition.line_ids and all(
                requisition.line_ids.mapped('issue')
        ):
            requisition.write({
                'status': 'issue',
                'edit': False,
                'issue_by': self.env.user.id,
            })
        else:
            requisition.write({
                'status': 'pending',
                'issue_by': self.env.user.id,
            })

        # =========================================================
        # 18. RELOAD SCREEN
        # =========================================================

        return {
            'type': 'ir.actions.client',
            'tag': 'reload',
        }

class MaterialIssueWizardLine(models.TransientModel):
    _name = 'material.issue.wizard.line'
    _description = 'Material Issue Wizard Stock Line'

    wizard_id = fields.Many2one(
        'material.issue.wizard', required=True, ondelete='cascade'
    )
    # Real stock.quant behind this wizard row. It is the authoritative source
    # for location and helps keep the displayed stock tied to the selected row.
    quant_id = fields.Many2one(
        'stock.quant', string='Stock Quant', readonly=True
    )
    selected = fields.Boolean(string='Select')
    product_id = fields.Many2one(
        'product.product', string='Part No.', readonly=True
    )
    part_no = fields.Char(string='Part No.', related='product_id.default_code')
    lot_id = fields.Many2one(
        'stock.lot', string='Lot No.', readonly=True
    )
    expiry_date = fields.Date(
        string='Expiry Date', readonly=True
    )
    source_id = fields.Many2one(
        'res.partner', string='Source', readonly=True
    )
    owner_id = fields.Many2one(
        'res.partner', string='Stock Owner', readonly=True
    )
    location_id = fields.Many2one(
        'stock.location', string='Location', readonly=True
    )
    available_qty = fields.Float(
        string='Available Qty', readonly=True
    )

    @api.onchange('selected')
    def _onchange_selected(self):
        """Allow only one stock line to be selected at a time."""
        if self.selected and self.wizard_id:
            for line in self.wizard_id.line_ids:
                if line != self:
                    line.selected = False
