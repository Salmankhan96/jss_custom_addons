from odoo import fields, models


class JssWorkOrderReturnWizard(models.TransientModel):
    _name = 'jss.work.order.return'
    _description = 'Work Order Return Wizard'

    work_order_id = fields.Many2one(
        'jss.work.order',
        string='Work Order',
        required=True,
        readonly=True,
    )

    return_reason = fields.Text(
        string='Return Reason',
        required=True,
        placeholder='Enter the reason for return as it is this work order...',
    )

    def action_confirm_return(self):
        self.ensure_one()

        work_order = self.work_order_id

        work_order.write({
            'state': 'return',
            'edit': False,
            'return_reason': self.return_reason,
        })

        return {
            'type': 'ir.actions.act_window',
            'name': 'Work Order',
            'res_model': 'jss.work.order',
            'view_mode': 'form',
            'res_id': work_order.id,
            'target': 'current',
        }