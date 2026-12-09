from odoo import models, fields, api


class SMSCertificate(models.Model):
    _name = 'jss.sms.certificate'
    _description = 'SMS Certificate'
    _order = 'id desc'

    name = fields.Char(
        string='Certificate No.',
        required=True,
        copy=False,
        readonly=True,
        default='New'
    )

    employee_id = fields.Many2one(
        'hr.employee',
        string='Employee',
        required=True
    )

    designation = fields.Char(
        string='Designation',
        related='employee_id.job_title',
        store=True,
        readonly=False
    )


    completion_date = fields.Date(
        string='Training Completion Date',
        required=True
    )


    sms_issue_date = fields.Date(
        string='Certificate Issue Date',
        required=True
    )

    safety_manager = fields.Char(
        string='Safety Manager')

    company_id = fields.Many2one(
        'res.company',
        string='Company',
        default=lambda self: self.env.company,
        required=True
    )

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code(
                    'jss.sms.certificate'
                ) or 'New'
        return super().create(vals_list)

    def action_print_certificate(self):
        return self.env.ref('jss_quality.action_report_sms_certificate').report_action(self)

