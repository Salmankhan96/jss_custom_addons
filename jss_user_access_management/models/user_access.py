from odoo import models, fields,api
from odoo.exceptions import ValidationError, AccessError


class UserModelAccess(models.Model):
    _name = 'user.model.access'
    _description = 'User Model Access'

    model_ids = fields.Many2many(
        'ir.model',
        string='Model Names',
        required=True
    )

    user_id = fields.Many2one(
        'res.users',
        string='User Name',
        required=True
    )

    can_print = fields.Boolean(string='Print Access')

    _sql_constraints = [
        (
            'unique_user_model',
            'unique(model_id, user_id)',
            'A user can have only one entry per model!'
        )
    ]


    @api.model
    def check_user_permission(self, model_name, permission):

        if self.env.user.has_group('base.group_system'):
            return True

        access = self.sudo().search([
            ('model_ids.model', '=', model_name),
            ('user_id', '=', self.env.user.id)
        ], limit=1)

        if not access or not getattr(access, permission):
            raise AccessError(
                "ACCESS DENIED!\n\n"
                "You are not authorized to perform this operation.\n"
                "Please contact your administrator to request the required permission."
            )

        return True

    def check_print_permission(self, model_name):
        return self.check_user_permission(model_name, 'can_print')