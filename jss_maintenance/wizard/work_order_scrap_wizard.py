from odoo import fields, models


class JssWorkOrderScrapWizard(models.TransientModel):
    _name = 'jss.work.order.scrap'
    _description = 'Work Order Scrap Wizard'

    work_order_id = fields.Many2one(
        'jss.work.order',
        string='Work Order',
        required=True,
        readonly=True,
    )

    scrap_reason = fields.Text(
        string='Scrap Reason',
        required=True,
        placeholder='Enter the reason for scrapping this work order...',
    )

    def action_confirm_scrap(self):
        self.ensure_one()

        work_order = self.work_order_id

        work_order.write({
            'state': 'scrap',
            'edit': False,
            'scrap_reason': self.scrap_reason,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Work Order',
            'res_model': 'jss.work.order',
            'view_mode': 'form',
            'res_id': work_order.id,
            'target': 'current',
        }