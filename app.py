import os
from datetime import datetime, date, timedelta
from functools import wraps

from flask import Flask, render_template, redirect, url_for, flash, request, jsonify, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user, login_required,
    logout_user, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXT = {"png", "jpg", "jpeg", "gif", "webp"}

app = Flask(__name__)
app.config["SECRET_KEY"] = "smart-lab-secret-key-change-in-production"
app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{os.path.join(BASE_DIR, 'labbooking.db')}"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"

CATEGORIES = ["Computers", "Robotics", "Electronics", "IoT Kits",
              "Projectors", "Printers", "Networking Devices", "Sensors"]
TIME_SLOTS = ["09:00 AM", "10:00 AM", "11:00 AM", "02:00 PM", "03:00 PM"]
BOOKING_STATUSES = ["Pending", "Approved", "Rejected", "Completed", "Cancelled"]

# ---------------------------------------------------------------------------
# MODELS
# ---------------------------------------------------------------------------

class Student(UserMixin, db.Model):
    __tablename__ = "students"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    phone = db.Column(db.String(20))
    department = db.Column(db.String(100))
    roll_number = db.Column(db.String(50))
    profile_image = db.Column(db.String(255), default="default_avatar.png")
    is_blocked = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="student", lazy=True,
                                cascade="all, delete-orphan")
    notifications = db.relationship("Notification", backref="student", lazy=True,
                                     cascade="all, delete-orphan")

    def get_id(self):
        return f"student-{self.id}"


class Admin(UserMixin, db.Model):
    __tablename__ = "admins"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def get_id(self):
        return f"admin-{self.id}"


class Resource(db.Model):
    __tablename__ = "resources"
    id = db.Column(db.Integer, primary_key=True)
    resource_name = db.Column(db.String(150), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.Text)
    quantity = db.Column(db.Integer, default=1)
    status = db.Column(db.String(20), default="Available")  # Available/Limited/Unavailable
    image = db.Column(db.String(255), default="default_resource.png")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    bookings = db.relationship("Booking", backref="resource", lazy=True,
                                cascade="all, delete-orphan")


class Booking(db.Model):
    __tablename__ = "bookings"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=False)
    resource_id = db.Column(db.Integer, db.ForeignKey("resources.id"), nullable=False)
    booking_date = db.Column(db.Date, nullable=False)
    slot = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default="Pending")
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("students.id"), nullable=True)
    message = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), default="Unread")  # Unread/Read
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


@login_manager.user_loader
def load_user(user_id):
    try:
        kind, raw_id = user_id.split("-")
        raw_id = int(raw_id)
    except (ValueError, AttributeError):
        return None
    if kind == "student":
        return Student.query.get(raw_id)
    if kind == "admin":
        return Admin.query.get(raw_id)
    return None


# ---------------------------------------------------------------------------
# HELPERS
# ---------------------------------------------------------------------------

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXT


def save_upload(file_storage):
    if file_storage and file_storage.filename and allowed_file(file_storage.filename):
        filename = secure_filename(file_storage.filename)
        unique = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S%f')}_{filename}"
        file_storage.save(os.path.join(app.config["UPLOAD_FOLDER"], unique))
        return unique
    return None


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not isinstance(current_user, Admin):
            flash("Admin access required.", "danger")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def student_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user.is_authenticated or not isinstance(current_user, Student):
            flash("Student access required.", "danger")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def notify_student(student_id, message):
    db.session.add(Notification(student_id=student_id, message=message))
    db.session.commit()


def password_strength_ok(pw):
    return (len(pw) >= 8 and any(c.isdigit() for c in pw)
            and any(c.isalpha() for c in pw))


# ---------------------------------------------------------------------------
# PUBLIC ROUTES
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    total_students = Student.query.count()
    total_resources = Resource.query.count()
    total_bookings = Booking.query.count()
    return render_template("index.html", total_students=total_students,
                            total_resources=total_resources,
                            total_bookings=total_bookings)


@app.route("/about")
def about():
    return redirect(url_for("index", _anchor="about"))


# ---------------------------------------------------------------------------
# AUTH ROUTES
# ---------------------------------------------------------------------------

@app.route("/register/student", methods=["GET", "POST"])
def register_student():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        department = request.form.get("department", "").strip()
        roll_number = request.form.get("roll_number", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not all([name, email, password, confirm]):
            flash("Please fill all required fields.", "danger")
        elif "@" not in email or "." not in email.split("@")[-1]:
            flash("Please enter a valid email address.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif not password_strength_ok(password):
            flash("Password must be at least 8 characters and include letters & numbers.", "danger")
        elif Student.query.filter_by(email=email).first():
            flash("An account with this email already exists.", "danger")
        else:
            student = Student(
                name=name, email=email, phone=phone, department=department,
                roll_number=roll_number,
                password=generate_password_hash(password)
            )
            db.session.add(student)
            db.session.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register_student.html")


@app.route("/register/admin", methods=["GET", "POST"])
def register_admin():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        invite_code = request.form.get("invite_code", "")

        if invite_code != "LAB-ADMIN-2024":
            flash("Invalid admin invite code.", "danger")
        elif not all([name, email, password, confirm]):
            flash("Please fill all required fields.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif not password_strength_ok(password):
            flash("Password must be at least 8 characters and include letters & numbers.", "danger")
        elif Admin.query.filter_by(email=email).first():
            flash("An admin account with this email already exists.", "danger")
        else:
            admin = Admin(name=name, email=email, password=generate_password_hash(password))
            db.session.add(admin)
            db.session.commit()
            flash("Admin registration successful! Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("register_admin.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        role = request.form.get("role", "student")
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        model = Student if role == "student" else Admin
        user = model.query.filter_by(email=email).first()

        if not user or not check_password_hash(user.password, password):
            flash("Invalid email or password.", "danger")
        elif role == "student" and user.is_blocked:
            flash("Your account has been blocked. Contact admin.", "danger")
        else:
            login_user(user)
            flash(f"Welcome back, {user.name}!", "success")
            return redirect(url_for("admin_dashboard" if role == "admin" else "student_dashboard"))
    return render_template("login.html")


@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        new_password = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        user = Student.query.filter_by(email=email).first() or Admin.query.filter_by(email=email).first()

        if not user:
            flash("No account found with that email.", "danger")
        elif new_password != confirm:
            flash("Passwords do not match.", "danger")
        elif not password_strength_ok(new_password):
            flash("Password must be at least 8 characters and include letters & numbers.", "danger")
        else:
            user.password = generate_password_hash(new_password)
            db.session.commit()
            flash("Password reset successful. Please log in.", "success")
            return redirect(url_for("login"))
    return render_template("forgot_password.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# STUDENT DASHBOARD
# ---------------------------------------------------------------------------

@app.route("/student/dashboard")
@student_required
def student_dashboard():
    sid = current_user.id
    total_bookings = Booking.query.filter_by(student_id=sid).count()
    upcoming = Booking.query.filter(
        Booking.student_id == sid, Booking.booking_date >= date.today(),
        Booking.status.in_(["Pending", "Approved"])
    ).count()
    completed = Booking.query.filter_by(student_id=sid, status="Completed").count()
    available_resources = Resource.query.filter_by(status="Available").count()

    recent = (Booking.query.filter_by(student_id=sid)
              .order_by(Booking.created_at.desc()).limit(8).all())

    # monthly chart data (last 6 months)
    monthly_labels, monthly_counts = _monthly_booking_series(student_id=sid)

    # resource usage pie (by category, this student's bookings)
    cat_counts = {}
    for b in Booking.query.filter_by(student_id=sid).all():
        cat = b.resource.category if b.resource else "Other"
        cat_counts[cat] = cat_counts.get(cat, 0) + 1

    return render_template(
        "student_dashboard.html",
        total_bookings=total_bookings, upcoming=upcoming, completed=completed,
        available_resources=available_resources, recent=recent,
        monthly_labels=monthly_labels, monthly_counts=monthly_counts,
        cat_labels=list(cat_counts.keys()), cat_counts=list(cat_counts.values()),
    )


def _monthly_booking_series(student_id=None):
    today = date.today()
    year, month = today.year, today.month
    labels, counts = [], []
    months = []
    for i in range(5, -1, -1):
        m = month - i
        y = year
        while m <= 0:
            m += 12
            y -= 1
        months.append((y, m))
    for (y, m) in months:
        q = Booking.query.filter(db.extract("year", Booking.booking_date) == y,
                                  db.extract("month", Booking.booking_date) == m)
        if student_id:
            q = q.filter_by(student_id=student_id)
        counts.append(q.count())
        labels.append(date(y, m, 1).strftime("%b %Y"))
    return labels, counts


@app.route("/student/profile", methods=["GET", "POST"])
@student_required
def student_profile():
    if request.method == "POST":
        current_user.name = request.form.get("name", current_user.name)
        current_user.department = request.form.get("department", current_user.department)
        current_user.roll_number = request.form.get("roll_number", current_user.roll_number)
        current_user.phone = request.form.get("phone", current_user.phone)

        new_password = request.form.get("password")
        if new_password:
            if password_strength_ok(new_password):
                current_user.password = generate_password_hash(new_password)
            else:
                flash("Password too weak — not updated.", "warning")

        file = request.files.get("profile_image")
        saved = save_upload(file)
        if saved:
            current_user.profile_image = saved

        db.session.commit()
        flash("Profile updated successfully.", "success")
        return redirect(url_for("student_profile"))
    return render_template("student_profile.html")


@app.route("/student/resources")
@student_required
def student_resources():
    category = request.args.get("category", "")
    search = request.args.get("q", "")
    page = request.args.get("page", 1, type=int)

    query = Resource.query
    if category:
        query = query.filter_by(category=category)
    if search:
        query = query.filter(Resource.resource_name.ilike(f"%{search}%"))

    pagination = query.order_by(Resource.id.desc()).paginate(page=page, per_page=8, error_out=False)
    return render_template("student_resources.html", resources=pagination.items,
                            pagination=pagination, categories=CATEGORIES,
                            category=category, search=search)


@app.route("/student/book", methods=["GET", "POST"])
@student_required
def book_slot():
    resources = Resource.query.filter(Resource.status != "Unavailable").all()

    if request.method == "POST":
        resource_id = request.form.get("resource_id", type=int)
        booking_date_str = request.form.get("booking_date")
        slot = request.form.get("slot")

        active_count = Booking.query.filter(
            Booking.student_id == current_user.id,
            Booking.status.in_(["Pending", "Approved"])
        ).count()

        try:
            booking_date = datetime.strptime(booking_date_str, "%Y-%m-%d").date()
        except (TypeError, ValueError):
            flash("Please select a valid date.", "danger")
            return redirect(url_for("book_slot"))

        resource = Resource.query.get(resource_id)
        existing = Booking.query.filter_by(
            resource_id=resource_id, booking_date=booking_date, slot=slot
        ).filter(Booking.status.in_(["Pending", "Approved"])).first()

        if not resource or resource.status == "Unavailable":
            flash("Selected resource is not available.", "danger")
        elif booking_date < date.today():
            flash("Cannot book a slot in the past.", "danger")
        elif active_count >= 3:
            flash("You already have the maximum of 3 active bookings.", "warning")
        elif existing:
            flash("This slot is already booked for that resource. Try another.", "warning")
        else:
            booking = Booking(student_id=current_user.id, resource_id=resource_id,
                               booking_date=booking_date, slot=slot, status="Pending")
            db.session.add(booking)
            db.session.commit()
            notify_student(current_user.id,
                            f"Your booking for {resource.resource_name} on {booking_date} ({slot}) is pending approval.")
            flash("Booking request submitted! Awaiting admin approval.", "success")
            return redirect(url_for("my_bookings"))

    return render_template("book_slot.html", resources=resources, time_slots=TIME_SLOTS,
                            today=date.today().isoformat())


@app.route("/student/bookings")
@student_required
def my_bookings():
    bookings = (Booking.query.filter_by(student_id=current_user.id)
                .order_by(Booking.booking_date.desc()).all())
    return render_template("my_bookings.html", bookings=bookings)


@app.route("/student/bookings/<int:booking_id>/cancel", methods=["POST"])
@student_required
def cancel_booking(booking_id):
    booking = Booking.query.filter_by(id=booking_id, student_id=current_user.id).first_or_404()
    if booking.status in ["Completed", "Cancelled", "Rejected"]:
        flash("This booking cannot be cancelled.", "warning")
    else:
        booking.status = "Cancelled"
        db.session.commit()
        flash("Booking cancelled.", "info")
    return redirect(url_for("my_bookings"))


@app.route("/student/bookings/<int:booking_id>/reschedule", methods=["POST"])
@student_required
def reschedule_booking(booking_id):
    booking = Booking.query.filter_by(id=booking_id, student_id=current_user.id).first_or_404()
    new_date_str = request.form.get("booking_date")
    new_slot = request.form.get("slot")
    try:
        new_date = datetime.strptime(new_date_str, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        flash("Invalid date.", "danger")
        return redirect(url_for("my_bookings"))

    clash = Booking.query.filter_by(resource_id=booking.resource_id, booking_date=new_date,
                                     slot=new_slot).filter(Booking.id != booking.id,
                                     Booking.status.in_(["Pending", "Approved"])).first()
    if clash:
        flash("That slot is already taken.", "warning")
    elif booking.status in ["Completed", "Cancelled", "Rejected"]:
        flash("This booking can no longer be rescheduled.", "warning")
    else:
        booking.booking_date = new_date
        booking.slot = new_slot
        booking.status = "Pending"
        db.session.commit()
        flash("Booking rescheduled and is pending re-approval.", "success")
    return redirect(url_for("my_bookings"))


@app.route("/student/notifications")
@student_required
def student_notifications():
    notes = (Notification.query.filter_by(student_id=current_user.id)
             .order_by(Notification.created_at.desc()).all())
    Notification.query.filter_by(student_id=current_user.id, status="Unread").update({"status": "Read"})
    db.session.commit()
    return render_template("notifications.html", notifications=notes)


@app.route("/student/settings")
@student_required
def student_settings():
    return render_template("settings.html")


# ---------------------------------------------------------------------------
# ADMIN DASHBOARD
# ---------------------------------------------------------------------------

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    total_students = Student.query.count()
    total_resources = Resource.query.count()
    total_bookings = Booking.query.count()
    today_slots = Booking.query.filter_by(booking_date=date.today()).count()

    cat_counts = {}
    for r in Resource.query.all():
        cat_counts[r.category] = cat_counts.get(r.category, 0) + 1

    monthly_labels, monthly_counts = _monthly_booking_series()

    daily_labels, daily_counts = [], []
    for i in range(6, -1, -1):
        d = date.today() - timedelta(days=i)
        daily_labels.append(d.strftime("%a"))
        daily_counts.append(Booking.query.filter_by(booking_date=d).count())

    recent_bookings = Booking.query.order_by(Booking.created_at.desc()).limit(8).all()

    return render_template(
        "admin_dashboard.html",
        total_students=total_students, total_resources=total_resources,
        total_bookings=total_bookings, today_slots=today_slots,
        cat_labels=list(cat_counts.keys()), cat_counts=list(cat_counts.values()),
        monthly_labels=monthly_labels, monthly_counts=monthly_counts,
        daily_labels=daily_labels, daily_counts=daily_counts,
        recent_bookings=recent_bookings,
    )


@app.route("/admin/students")
@admin_required
def admin_students():
    search = request.args.get("q", "")
    query = Student.query
    if search:
        query = query.filter(Student.name.ilike(f"%{search}%") | Student.email.ilike(f"%{search}%"))
    students = query.order_by(Student.id.desc()).all()
    return render_template("admin_students.html", students=students, search=search)


@app.route("/admin/students/<int:student_id>/block", methods=["POST"])
@admin_required
def block_student(student_id):
    student = Student.query.get_or_404(student_id)
    student.is_blocked = not student.is_blocked
    db.session.commit()
    flash(f"Student {'blocked' if student.is_blocked else 'unblocked'}.", "info")
    return redirect(url_for("admin_students"))


@app.route("/admin/students/<int:student_id>/delete", methods=["POST"])
@admin_required
def delete_student(student_id):
    student = Student.query.get_or_404(student_id)
    db.session.delete(student)
    db.session.commit()
    flash("Student deleted.", "info")
    return redirect(url_for("admin_students"))


@app.route("/admin/resources")
@admin_required
def admin_resources():
    search = request.args.get("q", "")
    category = request.args.get("category", "")
    page = request.args.get("page", 1, type=int)

    query = Resource.query
    if search:
        query = query.filter(Resource.resource_name.ilike(f"%{search}%"))
    if category:
        query = query.filter_by(category=category)

    pagination = query.order_by(Resource.id.desc()).paginate(page=page, per_page=8, error_out=False)
    return render_template("admin_resources.html", resources=pagination.items,
                            pagination=pagination, categories=CATEGORIES,
                            search=search, category=category)


@app.route("/admin/resources/add", methods=["GET", "POST"])
@admin_required
def add_resource():
    if request.method == "POST":
        name = request.form.get("resource_name", "").strip()
        category = request.form.get("category")
        description = request.form.get("description", "").strip()
        quantity = request.form.get("quantity", type=int) or 1
        status = request.form.get("status", "Available")
        image = save_upload(request.files.get("image")) or "default_resource.png"

        if not name or not category:
            flash("Resource name and category are required.", "danger")
        else:
            db.session.add(Resource(resource_name=name, category=category, description=description,
                                     quantity=quantity, status=status, image=image))
            db.session.commit()
            flash("Resource added successfully.", "success")
            return redirect(url_for("admin_resources"))
    return render_template("resource_form.html", categories=CATEGORIES, resource=None)


@app.route("/admin/resources/<int:resource_id>/edit", methods=["GET", "POST"])
@admin_required
def edit_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    if request.method == "POST":
        resource.resource_name = request.form.get("resource_name", resource.resource_name)
        resource.category = request.form.get("category", resource.category)
        resource.description = request.form.get("description", resource.description)
        resource.quantity = request.form.get("quantity", type=int) or resource.quantity
        resource.status = request.form.get("status", resource.status)
        saved = save_upload(request.files.get("image"))
        if saved:
            resource.image = saved
        db.session.commit()
        flash("Resource updated.", "success")
        return redirect(url_for("admin_resources"))
    return render_template("resource_form.html", categories=CATEGORIES, resource=resource)


@app.route("/admin/resources/<int:resource_id>/delete", methods=["POST"])
@admin_required
def delete_resource(resource_id):
    resource = Resource.query.get_or_404(resource_id)
    db.session.delete(resource)
    db.session.commit()
    flash("Resource deleted.", "info")
    return redirect(url_for("admin_resources"))


@app.route("/admin/bookings")
@admin_required
def admin_bookings():
    status = request.args.get("status", "")
    query = Booking.query
    if status:
        query = query.filter_by(status=status)
    bookings = query.order_by(Booking.created_at.desc()).all()
    return render_template("admin_bookings.html", bookings=bookings, statuses=BOOKING_STATUSES,
                            status=status)


@app.route("/admin/bookings/<int:booking_id>/<action>", methods=["POST"])
@admin_required
def update_booking_status(booking_id, action):
    booking = Booking.query.get_or_404(booking_id)
    mapping = {"approve": "Approved", "reject": "Rejected", "complete": "Completed"}
    if action not in mapping:
        abort(400)
    booking.status = mapping[action]
    db.session.commit()
    notify_student(booking.student_id,
                    f"Your booking for {booking.resource.resource_name} on {booking.booking_date} "
                    f"has been {booking.status.lower()}.")
    flash(f"Booking {booking.status.lower()}.", "success")
    return redirect(url_for("admin_bookings"))


@app.route("/admin/slots")
@admin_required
def slot_management():
    selected_date = request.args.get("date", date.today().isoformat())
    bookings_today = Booking.query.filter_by(booking_date=selected_date).all() if False else \
        Booking.query.filter(Booking.booking_date == datetime.strptime(selected_date, "%Y-%m-%d").date()).all()
    grid = {slot: [] for slot in TIME_SLOTS}
    for b in bookings_today:
        grid.setdefault(b.slot, []).append(b)
    return render_template("slot_management.html", time_slots=TIME_SLOTS, grid=grid,
                            selected_date=selected_date)


@app.route("/admin/reports")
@admin_required
def admin_reports():
    period = request.args.get("period", "weekly")
    today = date.today()
    if period == "daily":
        start = today
    elif period == "monthly":
        start = today - timedelta(days=30)
    else:
        start = today - timedelta(days=7)

    bookings = Booking.query.filter(Booking.booking_date >= start, Booking.booking_date <= today).all()
    status_counts = {}
    for b in bookings:
        status_counts[b.status] = status_counts.get(b.status, 0) + 1

    return render_template("admin_reports.html", period=period, bookings=bookings,
                            status_counts=status_counts, start=start, today=today)


@app.route("/admin/reports/export/<fmt>")
@admin_required
def export_report(fmt):
    period = request.args.get("period", "weekly")
    today = date.today()
    start = today - timedelta(days={"daily": 1, "monthly": 30}.get(period, 7))
    bookings = Booking.query.filter(Booking.booking_date >= start, Booking.booking_date <= today).all()

    if fmt == "csv":
        import csv, io
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["ID", "Student", "Resource", "Date", "Slot", "Status"])
        for b in bookings:
            writer.writerow([b.id, b.student.name, b.resource.resource_name, b.booking_date, b.slot, b.status])
        from flask import Response
        return Response(buf.getvalue(), mimetype="text/csv",
                         headers={"Content-Disposition": f"attachment;filename=report_{period}.csv"})
    flash(f"{fmt.upper()} export is not implemented in this demo — CSV is available.", "info")
    return redirect(url_for("admin_reports", period=period))


@app.route("/admin/notifications", methods=["GET", "POST"])
@admin_required
def admin_notifications():
    if request.method == "POST":
        message = request.form.get("message", "").strip()
        target = request.form.get("target", "all")
        if message:
            if target == "all":
                for s in Student.query.all():
                    notify_student(s.id, f"📢 Announcement: {message}")
            else:
                notify_student(int(target), f"📢 Announcement: {message}")
            flash("Notification sent.", "success")
        return redirect(url_for("admin_notifications"))
    notifications = Notification.query.order_by(Notification.created_at.desc()).limit(50).all()
    students = Student.query.all()
    return render_template("admin_notifications.html", notifications=notifications, students=students)


@app.route("/admin/settings")
@admin_required
def admin_settings():
    return render_template("settings.html")


@app.route("/admin/logs")
@admin_required
def admin_logs():
    logs = Booking.query.order_by(Booking.created_at.desc()).limit(100).all()
    return render_template("admin_logs.html", logs=logs)


# ---------------------------------------------------------------------------
# GLOBAL SEARCH (REST-style API)
# ---------------------------------------------------------------------------

@app.route("/api/search")
@login_required
def api_search():
    q = request.args.get("q", "").strip()
    if not q:
        return jsonify({"students": [], "resources": [], "bookings": []})

    results = {"resources": [
        {"id": r.id, "name": r.resource_name, "category": r.category}
        for r in Resource.query.filter(Resource.resource_name.ilike(f"%{q}%")).limit(5)
    ]}

    if isinstance(current_user, Admin):
        results["students"] = [
            {"id": s.id, "name": s.name, "email": s.email}
            for s in Student.query.filter(Student.name.ilike(f"%{q}%")).limit(5)
        ]
        results["bookings"] = [
            {"id": b.id, "student": b.student.name, "status": b.status}
            for b in Booking.query.join(Student).filter(Student.name.ilike(f"%{q}%")).limit(5)
        ]
    return jsonify(results)


@app.route("/api/notifications/unread-count")
@login_required
def unread_count():
    if isinstance(current_user, Student):
        count = Notification.query.filter_by(student_id=current_user.id, status="Unread").count()
        return jsonify({"count": count})
    return jsonify({"count": 0})


# ---------------------------------------------------------------------------
# CONTACT FORM
# ---------------------------------------------------------------------------

@app.route("/contact", methods=["POST"])
def contact():
    flash("Thank you for reaching out! We'll get back to you soon.", "success")
    return redirect(url_for("index", _anchor="contact"))


# ---------------------------------------------------------------------------
# DB INIT / SEED
# ---------------------------------------------------------------------------

def seed_data():
    if Admin.query.count() == 0:
        db.session.add(Admin(name="Lab Administrator", email="admin@lab.com",
                              password=generate_password_hash("Admin@123")))
    if Resource.query.count() == 0:
        sample = [
            ("3D Printer - Ultimaker S5", "Printers", "High precision FDM 3D printer.", 2, "Available"),
            ("Raspberry Pi 4 Kit", "IoT Kits", "Complete IoT starter kit with sensors.", 15, "Available"),
            ("Arduino Uno R3", "Electronics", "Microcontroller board for prototyping.", 25, "Available"),
            ("NAO Robot", "Robotics", "Humanoid programmable robot.", 1, "Limited"),
            ("Dell Precision Workstation", "Computers", "High-performance lab workstation.", 10, "Available"),
            ("Epson Projector EB-X06", "Projectors", "XGA 3LCD Projector.", 3, "Available"),
            ("Cisco Catalyst Switch", "Networking Devices", "24-port managed switch.", 4, "Limited"),
            ("DHT22 Temp/Humidity Sensor", "Sensors", "Digital temperature & humidity sensor.", 50, "Available"),
            ("HP LaserJet Pro Printer", "Printers", "Monochrome laser printer.", 3, "Unavailable"),
            ("Lego Mindstorms EV3", "Robotics", "Robotics building & programming kit.", 6, "Available"),
        ]
        for name, cat, desc, qty, status in sample:
            db.session.add(Resource(resource_name=name, category=cat, description=desc,
                                     quantity=qty, status=status))
    db.session.commit()


with app.app_context():
    db.create_all()
    seed_data()


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
