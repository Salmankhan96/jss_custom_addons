import base64
import io

from datetime import datetime, time

import xlsxwriter

from odoo import models, fields, _
from odoo.exceptions import UserError


class BinCardWizard(models.TransientModel):
    _name = 'bin.card.wizard'
    _description = 'Bin Card Report Wizard'

    # ---------------------------------------------------------
    # FIELDS
    # ---------------------------------------------------------

    product_id = fields.Many2one('product.product',string='Part No.',required=True,)

    location_id = fields.Many2one('product.location',string='Location',)

    item_desc = fields.Char(related='product_id.name',string='Description',readonly=True,)

    product_uom = fields.Many2one(related='product_id.uom_id',string='Unit',readonly=True,)

    file_data = fields.Binary(string='Excel File',readonly=True,)

    file_name = fields.Char(string='File Name',readonly=True,)

    company_id = fields.Many2one('res.company',default=lambda self: self.env.user.company_id)

    # ---------------------------------------------------------
    # LOCATION HELPERS
    # ---------------------------------------------------------

    def _picking_matches_location(self, picking):
        """Check the custom location on the picking."""

        self.ensure_one()

        if not self.location_id:
            return True

        if 'product_location_id' not in picking._fields:
            return False

        return (picking.product_location_id.id == self.location_id.id)

    # ---------------------------------------------------------
    # RELEASE NOTE HELPER
    # ---------------------------------------------------------

    def _get_release_note(self, picking):
        """Return release note details if available."""

        release_note_no = ''
        release_note_date = False

        if not picking:
            return release_note_no, release_note_date

        if 'release_note_no' in picking._fields:
            release_note_no = picking.release_note_no or ''

        if 'release_note_date' in picking._fields:
            release_note_date = picking.release_note_date or False

        return release_note_no, release_note_date

    # ---------------------------------------------------------
    # REPORT DATA
    # ---------------------------------------------------------
    def _get_report_data(self):
        """
        Prepare Bin Card data.

        Includes:
        1. GRN Receipts.
        2. Material Issues linked with Work Orders.
        3. Material Returns linked with original Material Issue Delivery.

        Excludes:
        1. Other Deliveries.
        2. Inventory Adjustments.
        3. Unrelated Internal Transfers.
        4. From Date / To Date filtering.
        """

        self.ensure_one()

        MoveLine = self.env['stock.move.line']

        move_lines = MoveLine.search([
            ('product_id', '=', self.product_id.id),
            ('state', '=', 'done'),
        ])

        transactions = []

        for move_line in move_lines:

            picking = move_line.picking_id

            if not picking:
                continue

            receipt_qty = 0.0
            issue_qty = 0.0
            return_qty = 0.0

            transaction_date = False
            remarks = ''
            transaction_name = ''
            work_order_no = ''

            # ---------------------------------------------
            # CONVERT QUANTITY TO PRODUCT UOM
            # ---------------------------------------------

            qty = move_line.product_uom_id._compute_quantity(
                move_line.quantity,
                self.product_id.uom_id,
                round=False,
            )

            # ---------------------------------------------
            # IDENTIFY ORIGINAL RETURNED MOVE
            # ---------------------------------------------

            original_move = (
                move_line.move_id.origin_returned_move_id
            )

            # =============================================
            # 1. MATERIAL RETURN
            # =============================================

            if original_move:

                original_picking = original_move.picking_id

                if not original_picking:
                    continue

                if 'work_order_id' not in original_picking._fields:
                    continue

                if not original_picking.work_order_id:
                    continue

                # Return destination must be internal.
                if move_line.location_dest_id.usage != 'internal':
                    continue

                if not self._picking_matches_location(picking):
                    continue

                transaction_date = (
                        picking.date_done
                        or move_line.date
                )

                if not transaction_date:
                    continue

                return_qty = qty

                work_order_no = (
                        original_picking.work_order_id.sudo().display_name or ''
                )

                remarks = 'Material Return'

                transaction_name = picking.name or ''

            # =============================================
            # 2. GRN RECEIPT
            # =============================================

            elif picking.picking_type_id.code == 'incoming':

                if not self._picking_matches_location(picking):
                    continue

                transaction_date = (
                    picking.received_date
                    if 'received_date' in picking._fields
                    else False
                )

                if not transaction_date:
                    continue

                receipt_qty = qty

                remarks = 'GRN Receipt'

                transaction_name = picking.name or ''

            # =============================================
            # 3. MATERIAL ISSUE
            # =============================================

            elif (
                    move_line.location_id.usage == 'internal'
                    and move_line.location_dest_id.usage == 'customer'
            ):

                if 'work_order_id' not in picking._fields:
                    continue

                if not picking.work_order_id:
                    continue

                if not self._picking_matches_location(picking):
                    continue

                transaction_date = (
                    picking.issue_date
                    if 'issue_date' in picking._fields
                    else False
                )

                if not transaction_date:
                    transaction_date = move_line.date

                if not transaction_date:
                    continue

                issue_qty = qty

                work_order_no = (
                        picking.work_order_id.sudo().display_name or ''
                )

                remarks = 'Material Issue'

                transaction_name = picking.name or ''

            else:
                continue

            # ---------------------------------------------
            # RELEASE NOTE DETAILS
            # ---------------------------------------------

            release_note_no = ''
            release_note_date = False

            if issue_qty:
                (
                    release_note_no,
                    release_note_date,
                ) = self._get_release_note(picking)

            # ---------------------------------------------
            # NORMALIZE TRANSACTION DATE
            # ---------------------------------------------

            if isinstance(transaction_date, datetime):
                transaction_date = transaction_date.date()

            transaction_datetime = datetime.combine(
                transaction_date,
                time.min,
            )

            # ---------------------------------------------
            # TRANSACTION DATA
            # ---------------------------------------------

            transactions.append({

                'sort_date': transaction_datetime,

                # GRN RECEIPT
                'receipt_date': (
                    transaction_date if receipt_qty else False
                ),

                'receipt_qty': receipt_qty,

                # RELEASE NOTE
                'release_note_no': release_note_no,
                'release_note_date': release_note_date,

                # MATERIAL ISSUE
                'issue_date': (
                    transaction_date if issue_qty else False
                ),

                'issue_qty': issue_qty,

                # MATERIAL RETURN
                'return_date': (
                    transaction_date if return_qty else False
                ),

                'return_qty': return_qty,

                # INVENTORY ADJUSTMENT
                'adjustment_in_qty': 0.0,
                'adjustment_out_qty': 0.0,

                # WORK ORDER
                'work_order_no': work_order_no,

                # OTHER DETAILS
                'remarks': remarks,
                'picking_name': transaction_name,

            })

        # =============================================
        # SORT TRANSACTIONS
        # =============================================

        transaction_priority = {
            'GRN Receipt': 1,
            'Material Issue': 2,
            'Material Return': 3,
        }

        transactions.sort(
            key=lambda row: (
                row['sort_date'],
                transaction_priority.get(row['remarks'], 99),
                row['picking_name'],
            )
        )

        # =============================================
        # RUNNING BALANCE
        # =============================================

        balance = 0.0

        for row in transactions:
            # Add GRN Receipt
            balance += row['receipt_qty']

            # Deduct Material Issue
            balance -= row['issue_qty']

            # Add Material Return
            balance += row['return_qty']

            row['balance'] = balance

        # =============================================
        # REPORT RESULT
        # =============================================

        return {

            'product': self.product_id,

            'location': self.location_id,

            'uom': self.product_id.uom_id,

            'opening_balance': 0.0,

            'transactions': transactions,

        }
    # ---------------------------------------------------------
    # PDF REPORT
    # ---------------------------------------------------------

    def action_print_pdf(self):
        # pass
        self.ensure_one()
        return self.env.ref('jss_store.action_bin_card_pdf').report_action(self)

    # ---------------------------------------------------------
    # EXCEL EXPORT
    # ---------------------------------------------------------

    def action_export_excel(self):
        self.ensure_one()
        report_data = self._get_report_data()
        output = io.BytesIO()

        workbook = xlsxwriter.Workbook(output, {'in_memory': True}, )

        worksheet = workbook.add_worksheet('Bin Card')

        # -----------------------------------------------------
        # FORMATS
        # -----------------------------------------------------

        title_format = workbook.add_format({
            'bold': True,
            'font_size': 16,
            'align': 'center',
            'valign': 'vcenter',
            'border': 1,
        })

        header_format = workbook.add_format({
            'bold': True,
            'align': 'center',
            'valign': 'vcenter',
            'text_wrap': True,
            'border': 1,
        })

        text_format = workbook.add_format({
            'border': 1,
            'valign': 'vcenter',
        })

        date_format = workbook.add_format({
            'border': 1,
            'num_format': 'dd/mm/yyyy',
            'align': 'center',
        })

        qty_format = workbook.add_format({
            'border': 1,
            'num_format': '#,##0.00',
            'align': 'right',
        })

        company_name_format = workbook.add_format({
            'bold': True,
            'font_size': 18,
            'font_color': '#FFFFFF',
            'bg_color': '#17365D',
            'align': 'center',
            'valign': 'vcenter',
        })

        company_address_format = workbook.add_format({
            'font_size': 10,
            'font_color': '#404040',
            'bg_color': '#DCE6F1',
            'align': 'center',
            'valign': 'vcenter',
            'text_wrap': True,
        })

        # -----------------------------------------------------
        # COMPANY DETAILS
        # -----------------------------------------------------

        company = self.env.company

        company_address_parts = [
            company.street,
            company.street2,
            company.city,
            company.state_id.name if company.state_id else False,
            company.zip,
            company.country_id.name if company.country_id else False,
        ]

        company_address = ', '.join(part.strip() for part in company_address_parts if part and part.strip())

        # Ten columns: A to J
        worksheet.merge_range(
            'A1:J1',
            company.name or '',
            company_name_format,
        )

        worksheet.set_row(0, 35)

        worksheet.merge_range(
            'A2:J2',
            company_address or '',
            company_address_format,
        )

        worksheet.set_row(1, 28)
        worksheet.set_row(2, 8)

        # -----------------------------------------------------
        # REPORT TITLE
        # -----------------------------------------------------

        worksheet.merge_range(
            'A4:H4',
            'BIN CARD REPORT',
            title_format,
        )

        # -----------------------------------------------------
        # PRODUCT DETAILS
        # -----------------------------------------------------

        worksheet.write(
            4, 0,
            'Part No.',
            header_format,
        )

        worksheet.write(
            4, 1,
            report_data['product'].default_code or '',
            text_format,
        )

        worksheet.write(
            4, 2,
            'Description',
            header_format,
        )

        worksheet.merge_range(
            4, 3, 4, 9,
            report_data['product'].name or '',
            text_format,
        )

        worksheet.write(
            5, 0,
            'Location',
            header_format,
        )

        worksheet.write(
            5, 1,
            report_data['location'].display_name
            if report_data['location']
            else 'All Locations',
            text_format,
        )

        worksheet.write(
            5, 2,
            'Unit',
            header_format,
        )

        worksheet.merge_range(
            5, 3, 5, 9,
            report_data['uom'].name or '',
            text_format,
        )

        # -----------------------------------------------------
        # TRANSACTION HEADERS
        # -----------------------------------------------------

        headers = [
            'Receipt Date',
            'Receipt Qty',
            'Release Note No. & Date',
            'Issue Date',
            'Issue Qty',
            'Return Date',
            'Return Qty',
            'Balance',
            'Work Order No.',
            'Remarks',
        ]

        header_row = 7

        for col, header in enumerate(headers):
            worksheet.write(
                header_row,
                col,
                header,
                header_format,
            )

        worksheet.set_row(header_row, 35)

        # -----------------------------------------------------
        # TRANSACTION ROWS
        # -----------------------------------------------------

        row_number = header_row + 1

        for transaction in report_data['transactions']:

            # ---------------------------------------------
            # Receipt Date - Column A
            # ---------------------------------------------

            receipt_date = transaction.get('receipt_date')

            if receipt_date:
                if isinstance(receipt_date, datetime):
                    receipt_date = receipt_date.date()

                worksheet.write_datetime(
                    row_number,
                    0,
                    datetime.combine(receipt_date, time.min),
                    date_format,
                )
            else:
                worksheet.write(
                    row_number,
                    0,
                    '—',
                    text_format,
                )

            # ---------------------------------------------
            # Receipt Quantity - Column B
            # ---------------------------------------------

            receipt_qty = transaction.get('receipt_qty', 0.0)

            if receipt_qty:
                worksheet.write_number(
                    row_number,
                    1,
                    receipt_qty,
                    qty_format,
                )
            else:
                worksheet.write(
                    row_number,
                    1,
                    '—',
                    text_format,
                )

            # ---------------------------------------------
            # Release Note Number and Date - Column C
            # ---------------------------------------------

            release_text = (transaction.get('release_note_no') or '')

            release_date = transaction.get('release_note_date')

            if release_date:
                if isinstance(release_date, datetime):
                    release_date = release_date.date()

                release_text += (' - ' + release_date.strftime('%d/%m/%Y'))

            worksheet.write(
                row_number,
                2,
                release_text or '—',
                text_format,
            )

            # ---------------------------------------------
            # Issue Date - Column D
            # ---------------------------------------------

            issue_date = transaction.get('issue_date')

            if issue_date:
                if isinstance(issue_date, datetime):
                    issue_date = issue_date.date()

                worksheet.write_datetime(
                    row_number,
                    3,
                    datetime.combine(issue_date, time.min),
                    date_format,
                )
            else:
                worksheet.write(
                    row_number,
                    3,
                    '—',
                    text_format,
                )

            # ---------------------------------------------
            # Issue Quantity - Column E
            # ---------------------------------------------

            issue_qty = transaction.get('issue_qty', 0.0)

            if issue_qty:
                worksheet.write_number(
                    row_number,
                    4,
                    issue_qty,
                    qty_format,
                )
            else:
                worksheet.write(
                    row_number,
                    4,
                    '—',
                    text_format,
                )

            # ---------------------------------------------
            # Return Date - Column F
            # ---------------------------------------------

            return_date = transaction.get('return_date')

            if return_date:
                if isinstance(return_date, datetime):
                    return_date = return_date.date()

                worksheet.write_datetime(
                    row_number,
                    5,
                    datetime.combine(return_date, time.min),
                    date_format,
                )
            else:
                worksheet.write(
                    row_number,
                    5,
                    '—',
                    text_format,
                )

            # ---------------------------------------------
            # Return Quantity - Column G
            # ---------------------------------------------

            return_qty = transaction.get('return_qty', 0.0)

            if return_qty:
                worksheet.write_number(
                    row_number,
                    6,
                    return_qty,
                    qty_format,
                )
            else:
                worksheet.write(
                    row_number,
                    6,
                    '—',
                    text_format,
                )

            # ---------------------------------------------
            # Running Balance - Column H
            # ---------------------------------------------

            worksheet.write_number(
                row_number,
                7,
                transaction.get('balance', 0.0),
                qty_format,
            )

            # ---------------------------------------------
            # Work Order Number - Column I
            # ---------------------------------------------

            worksheet.write(
                row_number,
                8,
                transaction.get('work_order_no') or '—',
                text_format,
            )

            # ---------------------------------------------
            # Remarks - Column J
            # ---------------------------------------------

            worksheet.write(
                row_number,
                9,
                transaction.get('remarks') or '—',
                text_format,
            )

            row_number += 1

        # -----------------------------------------------------
        # COLUMN WIDTHS
        # -----------------------------------------------------

        worksheet.set_column('A:A', 15)
        worksheet.set_column('B:B', 13)
        worksheet.set_column('C:C', 28)
        worksheet.set_column('D:D', 15)
        worksheet.set_column('E:E', 15)
        worksheet.set_column('F:F', 15)
        worksheet.set_column('G:G', 13)
        worksheet.set_column('H:H', 15)
        worksheet.set_column('I:I', 22)
        worksheet.set_column('J:J', 30)

        worksheet.freeze_panes(header_row + 1, 0)

        # -----------------------------------------------------
        # AUTOFILTER
        # -----------------------------------------------------

        if row_number > header_row + 1:
            worksheet.autofilter(
                header_row,
                0,
                row_number - 1,
                len(headers) - 1,
            )

        # -----------------------------------------------------
        # SAVE FILE
        # -----------------------------------------------------

        workbook.close()
        output.seek(0)

        filename = (
            f"Bin_Card_Of_"
            f"{self.product_id.default_code or self.product_id.name}.xlsx"
        )

        self.write({
            'file_data': base64.b64encode(output.read()),
            'file_name': filename,
        })

        output.close()

        return {
            'type': 'ir.actions.act_url',
            'url': (
                '/web/content/'
                f'?model=bin.card.wizard'
                f'&id={self.id}'
                f'&field=file_data'
                f'&filename_field=file_name'
                f'&download=true'
            ),
            'target': 'self',
        }


