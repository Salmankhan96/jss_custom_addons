from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'


    nomenclatures = fields.Char(string="Nomenclature")
    approx_rate = fields.Float(string="Approx. Rate")
    model = fields.Char(string="Model")
    manufacturer_id = fields.Many2one('product.manufacturer',string="Manufacturer")
    mro_category = fields.Selection([('cylinder', 'Cylinder'),('non_cylinder', 'Non Cylinder')], string="MRO Category", default="non_cylinder")
    type_of_cylinder = fields.Char(string="Type of Cylinder")
    product_part_id = fields.Many2one('product.part.type',string="Part Type")
    release_note = fields.Char(string="Release Note C/ Of C")

    @api.onchange('name')
    def update_nomenclatures(self):
        for rec in self:
            rec.nomenclatures = rec.name



class ProductManufacturer(models.Model):
    _name = 'product.manufacturer'
    _description = 'Product Manufacturer'
    _rec_name = 'name'


    name = fields.Char(string="Manufacturer")





class ProductPartType(models.Model):
    _name = 'product.part.type'
    _description = 'Product Part Type'
    _rec_name = 'name'


    name = fields.Char(string="Part Type")

