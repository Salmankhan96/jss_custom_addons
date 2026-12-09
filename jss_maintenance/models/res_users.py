from odoo import models, api
from odoo.exceptions import ValidationError


class ResUsers(models.Model):
    _inherit = 'res.users'

    @api.constrains('groups_id')
    def _check_only_one_jss_role(self):
        maintenance_group = self.env.ref('jss_maintenance.maintenance_user')
        quality_group = self.env.ref('jss_maintenance.quality_user')
        planning_group = self.env.ref('jss_maintenance.planning_user')
        store_group = self.env.ref('jss_maintenance.store_user')
        jss_groups = {
            maintenance_group,
            quality_group,
            planning_group,
            store_group,
        }

        for user in self:
            selected_roles = [
                group for group in user.groups_id
                if group in jss_groups
            ]

            if len(selected_roles) > 1:
                raise ValidationError(
                    "A user can have only one User Role.\n\n"
                    "Please select only one of: "
                    "Maintenance, Quality, Planning, or Store."
                )