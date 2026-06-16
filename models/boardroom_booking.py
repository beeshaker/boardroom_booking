from datetime import timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


OFFICE_TZ = "Africa/Nairobi"
MAX_BOOKING_HOURS = 3


class BoardroomBooking(models.Model):
    _name = "boardroom.booking"
    _description = "Boardroom Booking"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start_datetime desc, id desc"

    reference = fields.Char(
        string="Reference",
        default="New",
        copy=False,
        readonly=True,
        tracking=True,
    )
    name = fields.Char(
        string="Meeting Title",
        required=True,
        tracking=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Booked By",
        default=lambda self: self.env.user,
        required=True,
        readonly=True,
        tracking=True,
    )
    start_datetime = fields.Datetime(
        string="Start Date/Time",
        required=True,
        tracking=True,
    )
    end_datetime = fields.Datetime(
        string="End Date/Time",
        required=True,
        tracking=True,
    )
    attendees_count = fields.Integer(
        string="Number of Attendees",
        default=1,
        tracking=True,
    )
    notes = fields.Text(string="Notes")
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        default=lambda self: self.env.company,
        required=True,
        readonly=True,
    )
    state = fields.Selection(
        [("booked", "Booked"), ("cancelled", "Cancelled")],
        default="booked",
        required=True,
        tracking=True,
    )
    duration_hours = fields.Float(
        string="Duration (Hours)",
        compute="_compute_duration_hours",
        store=True,
    )
    recurrence_key = fields.Char(
        string="Recurring Series",
        copy=False,
        readonly=True,
    )
    repeat_until = fields.Date(
        string="Repeat Until",
        readonly=True,
    )
    reminder_sent = fields.Boolean(
        string="Reminder Sent",
        default=False,
        copy=False,
    )

    @api.depends("start_datetime", "end_datetime")
    def _compute_duration_hours(self):
        for booking in self:
            if booking.start_datetime and booking.end_datetime:
                delta = booking.end_datetime - booking.start_datetime
                booking.duration_hours = delta.total_seconds() / 3600.0
            else:
                booking.duration_hours = 0.0

    @api.depends("name", "user_id.name", "reference")
    def _compute_display_name(self):
        for booking in self:
            user_name = booking.user_id.name or _("Unknown")
            title = booking.name or booking.reference or _("Boardroom Booking")
            booking.display_name = f"{user_name} - {title}"

    def _is_boardroom_manager(self):
        return self.env.user.has_group("boardroom_booking.group_boardroom_manager")

    def _check_user_can_book(self):
        if self._is_boardroom_manager():
            return
        if not self.env.user.can_book_boardroom:
            raise AccessError(_("You are not authorized to book the boardroom. Please contact admin."))

    @api.model_create_multi
    def create(self, vals_list):
        self._check_user_can_book()
        for vals in vals_list:
            if vals.get("reference", "New") == "New":
                vals["reference"] = self.env["ir.sequence"].next_by_code("boardroom.booking") or "New"
            vals["user_id"] = self.env.user.id
        records = super().create(vals_list)
        return records

    def write(self, vals):
        self._check_user_can_book()
        now = fields.Datetime.now()
        for booking in self:
            if self._is_boardroom_manager():
                continue
            if booking.user_id != self.env.user:
                raise AccessError(_("You can only edit your own boardroom bookings."))
            if booking.start_datetime and booking.start_datetime <= now:
                raise AccessError(_("You cannot edit a booking that has already started or passed."))
            if booking.state == "cancelled":
                raise AccessError(_("Cancelled bookings cannot be edited."))
        if not self._is_boardroom_manager() and "user_id" in vals:
            vals.pop("user_id")
        return super().write(vals)

    def unlink(self):
        if not self._is_boardroom_manager():
            raise AccessError(_("Only Boardroom Managers can delete bookings. Use Cancel instead."))
        return super().unlink()

    @api.constrains("start_datetime", "end_datetime", "attendees_count", "state")
    def _check_booking_rules(self):
        for booking in self:
            if not booking.start_datetime or not booking.end_datetime:
                continue

            if booking.end_datetime <= booking.start_datetime:
                raise ValidationError(_("End time must be after start time."))

            duration = booking.end_datetime - booking.start_datetime
            if duration > timedelta(hours=MAX_BOOKING_HOURS):
                raise ValidationError(_("A boardroom booking cannot exceed 3 hours."))

            if booking.attendees_count < 1:
                raise ValidationError(_("Number of attendees must be at least 1."))

            booking._validate_office_hours()
            booking._validate_no_overlap()

    def _validate_office_hours(self):
        self.ensure_one()
        tz = ZoneInfo(OFFICE_TZ)
        start_local = fields.Datetime.context_timestamp(self.with_context(tz=OFFICE_TZ), self.start_datetime).astimezone(tz)
        end_local = fields.Datetime.context_timestamp(self.with_context(tz=OFFICE_TZ), self.end_datetime).astimezone(tz)

        if start_local.date() != end_local.date():
            raise ValidationError(_("Boardroom bookings cannot span multiple days."))

        weekday = start_local.weekday()  # Monday=0, Sunday=6
        start_hour = start_local.hour + start_local.minute / 60.0
        end_hour = end_local.hour + end_local.minute / 60.0

        if weekday <= 4:
            open_hour, close_hour = 8.0, 17.0
        elif weekday == 5:
            open_hour, close_hour = 9.0, 13.0
        else:
            raise ValidationError(_("The boardroom cannot be booked on Sundays."))

        if start_hour < open_hour or end_hour > close_hour:
            raise ValidationError(_(
                "Boardroom bookings must be within office hours: "
                "Monday-Friday 8:00 AM-5:00 PM, Saturday 9:00 AM-1:00 PM."
            ))

    def _validate_no_overlap(self):
        self.ensure_one()
        if self.state == "cancelled":
            return
        overlap = self.search_count([
            ("id", "!=", self.id),
            ("state", "!=", "cancelled"),
            ("start_datetime", "<", self.end_datetime),
            ("end_datetime", ">", self.start_datetime),
        ])
        if overlap:
            raise ValidationError(_("The boardroom is already booked during the selected time."))

    def action_cancel_booking(self):
        for booking in self:
            booking.write({"state": "cancelled"})
        return True

    def action_restore_booking(self):
        if not self._is_boardroom_manager():
            raise AccessError(_("Only Boardroom Managers can restore cancelled bookings."))
        for booking in self:
            booking.write({"state": "booked"})
        return True

    @api.model
    def _cron_send_booking_reminders(self):
        now = fields.Datetime.now()
        reminder_from = now + timedelta(minutes=14)
        reminder_to = now + timedelta(minutes=16)
        bookings = self.search([
            ("state", "=", "booked"),
            ("reminder_sent", "=", False),
            ("start_datetime", ">=", reminder_from),
            ("start_datetime", "<=", reminder_to),
        ])

        template = self.env.ref("boardroom_booking.email_template_boardroom_reminder", raise_if_not_found=False)
        activity_type = self.env.ref("mail.mail_activity_data_todo", raise_if_not_found=False)

        for booking in bookings:
            if template and booking.user_id.partner_id.email:
                template.send_mail(booking.id, force_send=True)

            if activity_type:
                booking.activity_schedule(
                    activity_type_id=activity_type.id,
                    summary=_("Boardroom booking reminder"),
                    note=_("Your boardroom booking starts in about 15 minutes."),
                    user_id=booking.user_id.id,
                    date_deadline=fields.Date.today(),
                )

            booking.reminder_sent = True

    @api.model
    def _prepare_recurring_values(self, wizard, start_dt, end_dt, recurrence_key=False):
        return {
            "name": wizard.name,
            "start_datetime": start_dt,
            "end_datetime": end_dt,
            "attendees_count": wizard.attendees_count,
            "notes": wizard.notes,
            "recurrence_key": recurrence_key or str(uuid4()),
            "repeat_until": wizard.repeat_until,
        }
