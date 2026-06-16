# Boardroom Booking - Odoo Community 19

A custom Odoo module for booking one company boardroom.

## Main Features

- One boardroom booking calendar
- Booked by is automatically the logged-in Odoo user
- Meeting title, start/end date-time, optional notes, and attendee count
- Calendar title displays: `Booked By - Meeting Title`
- Color coding by booked user
- No overlapping bookings
- Office hours validation:
  - Monday-Friday: 8:00 AM-5:00 PM
  - Saturday: 9:00 AM-1:00 PM
  - Sunday: blocked
- Maximum booking duration: 3 hours
- Back-to-back bookings allowed
- Normal users can edit/cancel their own future bookings only
- Boardroom Managers can edit/cancel/restore/delete all bookings
- Cancelled bookings disappear from the main calendar but remain in All Bookings history
- Weekly recurring booking wizard with conflict preview
- Odoo email and activity reminder about 15 minutes before start
- Booking reference sequence, e.g. BRB/2026/00001
- Chatter/audit trail
- User checkbox: Can Book Boardroom

## Installation

Copy the folder to your custom addons directory, for example:

```bash
sudo cp -r boardroom_booking /opt/odoo/custom-addons/
sudo chown -R odoo:odoo /opt/odoo/custom-addons/boardroom_booking
```

Restart Odoo:

```bash
sudo systemctl restart odoo
```

Update the app list, search for `Boardroom Booking`, and install.

Or install from command line:

```bash
sudo -u odoo /opt/odoo/venv/bin/python3 /opt/odoo/odoo-server/odoo-bin \
  -c /etc/odoo.conf \
  -d YOUR_DB_NAME \
  -i boardroom_booking \
  --stop-after-init
sudo systemctl restart odoo
```

## Setup

1. Go to Settings > Users.
2. Open a user.
3. Tick `Can Book Boardroom` for users who are allowed to create bookings.
4. Add admin users to the `Boardroom Manager` group.

## Usage

- Go to Boardroom > Calendar.
- Click a slot to create a booking.
- Use Boardroom > New Weekly Recurring Booking for weekly repeat bookings.
- Use Boardroom > All Bookings to see active and cancelled history.

