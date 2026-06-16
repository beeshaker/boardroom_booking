from datetime import timedelta
from uuid import uuid4

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class BoardroomRecurrenceWizard(models.TransientModel):
    _name = "boardroom.recurrence.wizard"
    _description = "Recurring Boardroom Booking Wizard"

    name = fields.Char(string="Meeting Title", required=True)
    start_datetime = fields.Datetime(string="First Start Date/Time", required=True)
    end_datetime = fields.Datetime(string="First End Date/Time", required=True)
    repeat_until = fields.Date(string="Repeat Until", required=True)
    attendees_count = fields.Integer(string="Number of Attendees", default=1)
    notes = fields.Text(string="Notes")
    line_ids = fields.One2many(
        "boardroom.recurrence.wizard.line",
        "wizard_id",
        string="Availability Preview",
    )
    checked = fields.Boolean(string="Availability Checked", default=False)

    def _get_occurrences(self):
        self.ensure_one()
        if not self.start_datetime or not self.end_datetime or not self.repeat_until:
            return []
        if self.end_datetime <= self.start_datetime:
            raise ValidationError(_("End time must be after start time."))
        if self.attendees_count < 1:
            raise ValidationError(_("Number of attendees must be at least 1."))
        if self.repeat_until < self.start_datetime.date():
            raise ValidationError(_("Repeat Until date must be on or after the first booking date."))
        if self.end_datetime - self.start_datetime > timedelta(hours=3):
            raise ValidationError(_("A boardroom booking cannot exceed 3 hours."))

        # Validate the first occurrence against office hours. Because this is a weekly
        # repeat, later occurrences use the same weekday and time.
        booking_preview = self.env["boardroom.booking"].new({
            "name": self.name,
            "start_datetime": self.start_datetime,
            "end_datetime": self.end_datetime,
            "attendees_count": self.attendees_count,
        })
        booking_preview._validate_office_hours()

        occurrences = []
        start_dt = self.start_datetime
        end_dt = self.end_datetime
        while start_dt.date() <= self.repeat_until:
            occurrences.append((start_dt, end_dt))
            start_dt += timedelta(days=7)
            end_dt += timedelta(days=7)
        return occurrences

    def action_check_availability(self):
        self.ensure_one()
        self.line_ids.unlink()
        booking_model = self.env["boardroom.booking"]
        booking_model._check_user_can_book()
        lines = []

        for start_dt, end_dt in self._get_occurrences():
            conflict = booking_model.search([
                ("state", "!=", "cancelled"),
                ("start_datetime", "<", end_dt),
                ("end_datetime", ">", start_dt),
            ], limit=1)

            status = "conflict" if conflict else "available"
            conflict_text = conflict.display_name if conflict else False
            lines.append((0, 0, {
                "start_datetime": start_dt,
                "end_datetime": end_dt,
                "status": status,
                "conflict_booking": conflict_text,
            }))

        self.write({"line_ids": lines, "checked": True})
        return {
            "type": "ir.actions.act_window",
            "res_model": self._name,
            "res_id": self.id,
            "view_mode": "form",
            "target": "new",
        }

    def action_create_available_bookings(self):
        self.ensure_one()
        self.env["boardroom.booking"]._check_user_can_book()
        if not self.checked:
            raise ValidationError(_("Please check availability before creating recurring bookings."))

        available_lines = self.line_ids.filtered(lambda line: line.status == "available")
        if not available_lines:
            raise ValidationError(_("There are no available slots to create."))

        recurrence_key = str(uuid4())
        booking_model = self.env["boardroom.booking"]
        for line in available_lines:
            vals = booking_model._prepare_recurring_values(
                self,
                line.start_datetime,
                line.end_datetime,
                recurrence_key=recurrence_key,
            )
            booking_model.create(vals)

        return {
            "type": "ir.actions.act_window",
            "name": _("Boardroom Calendar"),
            "res_model": "boardroom.booking",
            "view_mode": "calendar,list,form",
            "domain": [("state", "!=", "cancelled")],
            "target": "current",
        }


class BoardroomRecurrenceWizardLine(models.TransientModel):
    _name = "boardroom.recurrence.wizard.line"
    _description = "Recurring Boardroom Booking Availability Line"
    _order = "start_datetime asc"

    wizard_id = fields.Many2one(
        "boardroom.recurrence.wizard",
        required=True,
        ondelete="cascade",
    )
    start_datetime = fields.Datetime(string="Start")
    end_datetime = fields.Datetime(string="End")
    status = fields.Selection(
        [("available", "Available"), ("conflict", "Conflict")],
        string="Status",
    )
    conflict_booking = fields.Char(string="Conflicting Booking")
