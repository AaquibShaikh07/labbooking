# Smart Lab Resource & Slot Booking System

A full-stack Flask web application for managing lab resources and slot bookings, with separate student and admin portals.

## Tech Stack
- **Backend:** Python Flask, Flask-SQLAlchemy, Flask-Login, SQLite
- **Frontend:** HTML5, CSS3 (glassmorphism/gradients), Bootstrap 5, JavaScript (ES6)
- **Libraries:** AOS (scroll animations), GSAP (counters), Chart.js (dashboards), SweetAlert2 (confirmations), Font Awesome (icons)

## Features
- Animated landing page (hero, stats counters, features, testimonials, contact form, dark mode)
- Student & Admin registration/login with hashed passwords, password strength checks, forgot password
- Student dashboard: stats cards, monthly booking line chart, resource usage pie chart, recent activity
- Slot booking system: book/cancel/reschedule, max 3 active bookings, no double-booking, booking receipt download
- Resource browsing: search, category filter, pagination, live availability status dots
- Admin dashboard: widgets, resource usage / daily / monthly charts, recent bookings
- Admin resource CRUD (add/edit/delete, image upload, categories, status)
- Admin booking management (approve / reject / mark completed) with student notifications
- Slot management calendar view by date and time slot
- Reports (daily/weekly/monthly) with CSV export
- Notifications system (per-student + broadcast announcements, unread badge)
- Global search API across resources/students/bookings
- Student/Admin block & delete, logs view, settings page

## Getting Started

```bash
pip install -r requirements.txt
python app.py
```

The app runs on `http://localhost:5000`. The SQLite database (`labbooking.db`) and demo data are created automatically on first run.

### Demo Admin Login
- Email: `admin@lab.com`
- Password: `Admin@123`

### Admin Registration Invite Code
When registering a new admin account, use invite code: `LAB-ADMIN-2024`

## Project Structure
```
labbooking/
├── app.py                 # Flask app: models, routes, business logic
├── requirements.txt
├── static/
│   ├── css/style.css      # Glassmorphism, gradients, dashboard styling
│   ├── js/main.js         # Theme toggle, toasts, charts helpers, search
│   └── uploads/           # User-uploaded profile/resource images
└── templates/             # Jinja2 templates (landing, auth, dashboards)
```

## Database Tables
- `students` — id, name, email, password, phone, department, roll_number, profile_image
- `admins` — id, name, email, password
- `resources` — id, resource_name, category, description, quantity, status, image
- `bookings` — id, student_id, resource_id, booking_date, slot, status, created_at
- `notifications` — id, student_id, message, status, created_at

## Deployment
This app is ready for **Render**, **Railway**, or **PythonAnywhere**:
1. Set `SECRET_KEY` as an environment variable in production instead of the hardcoded value in `app.py`.
2. Use a production WSGI server, e.g. `gunicorn app:app`.
3. Make sure the `static/uploads` directory is writable, or swap to S3/Cloudinary for persistent file storage on platforms with ephemeral filesystems (Render/Railway).

## Notes / Known Limitations (demo scope)
- Email notifications are simulated via in-app notifications only (no SMTP integration wired up).
- PDF/Excel report export buttons are present; only CSV export is fully implemented (extend `export_report()` in `app.py` using `openpyxl`/`reportlab` for the others).
- Forgot Password resets immediately after email match (no email verification token) — fine for demo purposes, but add email-based token verification for production use.
