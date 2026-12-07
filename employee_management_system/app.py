import re
import random
import smtplib
from email.message import EmailMessage
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from flask import Flask, render_template, request, redirect, url_for, session, flash, make_response

app = Flask(__name__)
app.secret_key = "super_secret_employee_mgmt_key"
serializer = URLSafeTimedSerializer(app.secret_key)

DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "jaleel",
    "database": "employee_mgmt_db"
}

# --- Email Configuration (Gmail SMTP) ---
MAIL_SERVER = "smtp.gmail.com"
MAIL_PORT = 587
MAIL_USER = "jaleelbashag@apicalsoftsolution.com" # Replace with your Gmail address
MAIL_PASS = "dxonnhiitmgnlkrf" # Replace with your 16-char Gmail App Password
HELPDESK_ADMIN_EMAIL = "jaleelbashag@apicalsoftsolution.com" # Replace with the real Gmail address where Admin should receive alerts

def send_email_notification(to_email, subject, body):
    """Sends an email notification via SMTP without crashing the app if offline."""
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = f"EMS Portal <{MAIL_USER}>"
        msg["To"] = to_email
        msg.set_content(body)

        with smtplib.SMTP(MAIL_SERVER, MAIL_PORT) as server:
            server.starttls()
            server.login(MAIL_USER, MAIL_PASS)
            server.send_message(msg)
        return True
    except Exception as e:
        print(f"[Email Error] Could not send email to {to_email}: {e}")
        return False

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

def seed_default_admin():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id FROM employees WHERE role = 'admin' LIMIT 1")
    if not cursor.fetchone():
        hashed_pw = generate_password_hash("Admin@123")
        cursor.execute(
            """
            INSERT INTO employees (emp_code, full_name, email, password_hash, department, designation, phone, salary, role)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            ("EMP001", "System Admin", "admin@company.com", hashed_pw, "Administration", "HR Manager", "9876543210", 85000.00, "admin")
        )
        conn.commit()
    cursor.close()
    conn.close()

# --- Validation Helper ---
def validate_employee_data(emp_code, full_name, email, phone, salary, password=None):
    if not all([emp_code, full_name, email, phone, salary]):
        return "All fields are required."
    if not re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):
        return "Invalid email format."
    if not re.match(r"^\d{10}$", phone):
        return "Phone number must be exactly 10 digits."
    try:
        if float(salary) <= 0:
            return "Salary must be greater than zero."
    except ValueError:
        return "Salary must be a valid number."
    if password is not None:
        if len(password) < 8 or not re.search(r"[A-Z]", password) or not re.search(r"\d", password):
            return "Password must be at least 8 characters with 1 uppercase letter and 1 number."
    return None

# --- Decorators ---
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Access denied: Admins only.", "danger")
            return redirect(url_for("home"))
        return f(*args, **kwargs)
    return decorated

# --- Authentication Routes ---
@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("home"))
    return redirect(url_for("login"))

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        session['user_id'] = user['id']
        session['role'] = user['role']
        session['name'] = user['full_name']
        session['email'] = user['email']

        resp = make_response(redirect(url_for('home'))) # Mee home function peru pettandi
        resp.set_cookie('emp_user_name', user['full_name'])
        resp.set_cookie('emp_user_role', user['role'])
        return resp
    
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM employees WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["full_name"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['full_name']}!", "success")
            return redirect(url_for("home"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        emp_code = request.form.get("emp_code", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        department = request.form.get("department", "").strip()
        designation = request.form.get("designation", "").strip()
        phone = request.form.get("phone", "").strip()
        salary = request.form.get("salary", "").strip()

        error = validate_employee_data(emp_code, full_name, email, phone, salary, password)
        if error:
            flash(error, "danger")
            return render_template("register.html")

        hashed_pw = generate_password_hash(password)
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO employees (emp_code, full_name, email, password_hash, department, designation, phone, salary, role)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'employee')
                """,
                (emp_code, full_name, email, hashed_pw, department, designation, phone, float(salary))
            )
            conn.commit()
            cursor.close()
            conn.close()

            # Send Welcome Email Notification
            send_email_notification(
                email,
                "Welcome to EMS Portal - Registration Successful",
                f"Hello {full_name},\n\nYour employee account ({emp_code}) has been created.\n"
                f"Department: {department}\nDesignation: {designation}\n\nYou can now log in at http://127.0.0.1:5000/login."
            )

            flash("Registration successful! A confirmation email has been sent.", "success")
            return redirect(url_for("login"))
        except mysql.connector.IntegrityError:
            flash("Employee Code or Email already exists.", "danger")
    return render_template("register.html")

# --- Forgot & Reset Password Routes ---
@app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email", "").strip()

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT id, full_name, email FROM employees WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user:
            token = serializer.dumps(user["email"], salt="password-reset-salt")
            reset_link = url_for("reset_password", token=token, _external=True)

            sent = send_email_notification(
                user["email"],
                "EMS Portal - Password Reset Request",
                f"Hello {user['full_name']},\n\nWe received a request to reset your EMS Portal password.\n"
                f"Click the link below to set a new password (valid for 15 minutes):\n\n"
                f"{reset_link}\n\nIf you did not request this, please ignore this email."
            )
            if sent:
                flash("Password reset link sent to your email address.", "success")
            else:
                flash("Could not send email. Check SMTP settings in app.py.", "danger")
        else:
            flash("No employee account found with that email address.", "danger")
        return redirect(url_for("login"))

    return render_template("forgot_password.html")

@app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    try:
        email = serializer.loads(token, salt="password-reset-salt", max_age=900) # 15 mins expiry
    except SignatureExpired:
        flash("The password reset link has expired. Please request a new one.", "danger")
        return redirect(url_for("forgot_password"))
    except BadSignature:
        flash("Invalid password reset link.", "danger")
        return redirect(url_for("login"))

    if request.method == "POST":
        new_password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("reset_password.html", token=token)

        if len(new_password) < 8 or not re.search(r"[A-Z]", new_password) or not re.search(r"\d", new_password):
            flash("Password must be at least 8 characters with 1 uppercase letter and 1 number.", "danger")
            return render_template("reset_password.html", token=token)

        hashed_pw = generate_password_hash(new_password)
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE employees SET password_hash = %s WHERE email = %s", (hashed_pw, email))
        conn.commit()
        cursor.close()
        conn.close()

        send_email_notification(
            email,
            "EMS Portal - Password Changed",
            "Hello,\n\nYour EMS Portal password has been updated successfully. If this wasn't you, contact Admin immediately."
        )

        flash("Password reset successful! Please sign in with your new password.", "success")
        return redirect(url_for("login"))

    return render_template("reset_password.html", token=token)

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    resp = make_response(redirect(url_for("login")))
    resp.delete_cookie("emp_user_name")
    resp.delete_cookie("emp_user_role")
    return resp

# --- Home & Search ---
@app.route("/home")
@login_required
def home():
    search_query = request.args.get("q", "").strip()
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if search_query:
        like_term = f"%{search_query}%"
        cursor.execute(
            "SELECT * FROM employees WHERE full_name LIKE %s OR department LIKE %s ORDER BY id ASC",
            (like_term, like_term)
        )
    else:
        cursor.execute("SELECT * FROM employees ORDER BY id ASC")

    employees = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("home.html", employees=employees, search_query=search_query)

# --- Admin Dashboard & CRUD ---
@app.route("/admin")
@login_required
@admin_required
def admin_panel():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM employees ORDER BY id ASC")
    employees = cursor.fetchall()

    cursor.execute("SELECT COUNT(*) AS total, COALESCE(SUM(salary), 0) AS payroll FROM employees")
    stats = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template("admin_panel.html", employees=employees, stats=stats)

@app.route("/admin/add", methods=["GET", "POST"])
@login_required
@admin_required
def add_employee():
    if request.method == "POST":
        emp_code = request.form.get("emp_code", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        department = request.form.get("department", "").strip()
        designation = request.form.get("designation", "").strip()
        phone = request.form.get("phone", "").strip()
        salary = request.form.get("salary", "").strip()
        role = request.form.get("role", "employee")

        error = validate_employee_data(emp_code, full_name, email, phone, salary, password)
        if error:
            flash(error, "danger")
            return render_template("add_employee.html")

        hashed_pw = generate_password_hash(password)
        try:
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO employees (emp_code, full_name, email, password_hash, department, designation, phone, salary, role)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (emp_code, full_name, email, hashed_pw, department, designation, phone, float(salary), role)
            )
            conn.commit()
            cursor.close()
            conn.close()

            # Notify newly added employee via email
            send_email_notification(
                email,
                "EMS Portal - Your Employee Account is Ready",
                f"Hello {full_name},\n\nAdmin has added you to the EMS Portal.\n"
                f"Employee Code: {emp_code}\nDepartment: {department}\nDesignation: {designation}\n"
                f"Login Email: {email}\nTemporary Password: {password}\n\n"
                f"Please sign in and change your password."
            )

            flash("Employee added and email notification sent!", "success")
            return redirect(url_for("home"))
        except mysql.connector.IntegrityError:
            flash("Employee Code or Email already exists.", "danger")
    return render_template("add_employee.html")

@app.route("/admin/edit/<int:emp_id>", methods=["GET", "POST"])
@login_required
@admin_required
def edit_employee(emp_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        emp_code = request.form.get("emp_code", "").strip()
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        department = request.form.get("department", "").strip()
        designation = request.form.get("designation", "").strip()
        phone = request.form.get("phone", "").strip()
        salary = request.form.get("salary", "").strip()
        role = request.form.get("role", "employee")

        error = validate_employee_data(emp_code, full_name, email, phone, salary)
        if error:
            flash(error, "danger")
        else:
            try:
                cursor.execute(
                    """
                    UPDATE employees
                    SET emp_code=%s, full_name=%s, email=%s, department=%s, designation=%s, phone=%s, salary=%s, role=%s
                    WHERE id=%s
                    """,
                    (emp_code, full_name, email, department, designation, phone, float(salary), role, emp_id)
                )
                conn.commit()
                cursor.close()
                conn.close()

                # Notify employee of profile update
                send_email_notification(
                    email,
                    "EMS Portal - Your Profile Details Were Updated",
                    f"Hello {full_name},\n\nYour employee record has been updated by Admin:\n"
                    f"Department: {department}\nDesignation: {designation}\nSalary: ₹{float(salary):.2f}\nRole: {role}"
                )

                flash("Employee updated and notified via email!", "success")
                return redirect(url_for("home"))
            except mysql.connector.IntegrityError:
                flash("Employee Code or Email already exists.", "danger")

    cursor.execute("SELECT * FROM employees WHERE id = %s", (emp_id,))
    employee = cursor.fetchone()
    cursor.close()
    conn.close()
    if not employee:
        flash("Employee not found.", "danger")
        return redirect(url_for("home"))
    return render_template("edit_employee.html", employee=employee)

@app.route("/admin/delete/<int:emp_id>", methods=["POST"])
@login_required
@admin_required
def delete_employee(emp_id):
    if emp_id == session.get("user_id"):
        flash("You cannot delete your own active admin account.", "warning")
        return redirect(url_for("home"))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT full_name, email FROM employees WHERE id = %s", (emp_id,))
    emp = cursor.fetchone()

    cursor.execute("DELETE FROM employees WHERE id = %s", (emp_id,))
    conn.commit()
    cursor.close()
    conn.close()

    if emp:
        send_email_notification(
            emp["email"],
            "EMS Portal - Account Removed",
            f"Hello {emp['full_name']},\n\nYour employee account has been removed from the EMS Portal by Admin."
        )

    flash("Employee deleted and notified via email.", "info")
    return redirect(url_for("home"))

# --- Helpdesk Route ---
@app.route("/helpdesk", methods=["GET", "POST"])
@login_required
def helpdesk():
    # Generate a random 6-digit Helpdesk reference number when opened
    ticket_number = f"HD-{random.randint(100000, 999999)}"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT emp_code, full_name, email, department, phone FROM employees WHERE id = %s", (session["user_id"],))
    emp = cursor.fetchone()
    cursor.close()
    conn.close()

    # Notify Helpdesk Admin immediately when an employee opens Helpdesk
    if request.method == "GET" and session.get("role") == "employee" and emp:
        send_email_notification(
            HELPDESK_ADMIN_EMAIL,
            f"Helpdesk Opened - Ticket #{ticket_number}",
            f"Hello Helpdesk Admin,\n\n"
            f"An employee has opened the Helpdesk portal.\n\n"
            f"Random Ticket Number: {ticket_number}\n"
            f"Employee Name: {emp['full_name']} ({emp['emp_code']})\n"
            f"Department: {emp['department']}\n"
            f"Email: {emp['email']}\n"
            f"Phone: {emp['phone']}"
        )

    # Optional: if the employee also submits a query form on the Helpdesk page
    if request.method == "POST":
        submitted_ticket = request.form.get("ticket_number", ticket_number)
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

    if subject and message and emp:
            conn_t = get_db_connection()
            cursor_t = conn_t.cursor()
            cursor_t.execute("""
                INSERT INTO tickets (ticket_number, employee_email, employee_name, issue_description, status)
                VALUES (%s, %s, %s, %s, 'Pending')
            """, (submitted_ticket, emp['email'], emp['full_name'], f"{subject}: {message}"))
            conn_t.commit()
            cursor_t.close()
            conn_t.close()

            send_email_notification(
                HELPDESK_ADMIN_EMAIL,
                f"Helpdesk Query [{submitted_ticket}] - {subject}",
                f"Ticket Number: {submitted_ticket}\n"
                f"From: {emp['full_name']} ({emp['emp_code']}) - {emp['department']}\n"
                f"Email: {emp['email']} | Phone: {emp['phone']}\n\n"
                f"Issue Details:\n{message}"
            )
            flash(f"Your query has been sent to the Helpdesk Admin (Ref: {submitted_ticket}).", "success")
            return redirect(url_for("helpdesk"))

    return render_template("helpdesk.html", ticket_number=ticket_number, employee=emp)


# --- Employee Profile Page ---
@app.route("/profile/<int:emp_id>")
@login_required
def profile(emp_id):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM employees WHERE id = %s", (emp_id,))
    employee = cursor.fetchone()
    cursor.close()
    conn.close()
    if not employee:
        flash("Employee not found.", "danger")
        return redirect(url_for("home"))
    return render_template("profile.html", employee=employee)

@app.route('/view_tickets')
def view_tickets():
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM tickets ORDER BY created_at DESC")
    tickets = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template('view_tickets.html', tickets=tickets)

@app.route('/resolve_ticket/<int:ticket_id>', methods=['POST'])
def resolve_ticket(ticket_id):
    if session.get('role') != 'admin':
        return redirect(url_for('login'))
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE tickets SET status = 'Resolved' WHERE id = %s", (ticket_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('view_tickets'))


if __name__ == "__main__":
    seed_default_admin()
    app.run(debug=True)

@app.route('/edit_my_profile', methods=['GET', 'POST'])
def edit_my_profile():
    if 'user_id' not in session or session.get('role') != 'employee':
        return redirect(url_for('login'))

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == 'POST':
        name = request.form['name']
        mobile = request.form['mobile']
        department = request.form['department']

        cursor.execute("""
            UPDATE employees 
            SET name = %s, mobile = %s, department = %s 
            WHERE id = %s
        """, (name, mobile, department, session['user_id']))
        conn.commit()
        session['name'] = name
        cursor.close()
        conn.close()
        flash('Profile updated in database!', 'success')
        return redirect(url_for('profile'))

    cursor.execute("SELECT * FROM employees WHERE id = %s", (session['user_id'],))
    employee = cursor.fetchone()
    cursor.close()
    conn.close()
    return render_template('edit_my_profile.html', employee=employee)    