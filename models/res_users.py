from odoo import fields, models


class ResUsers(models.Model):
    _inherit = "res.users"

    can_book_boardroom = fields.Boolean(
        string="Can Book Boardroom",
        help="Allow this user to create, edit, and cancel their own future boardroom bookings.",
    )
