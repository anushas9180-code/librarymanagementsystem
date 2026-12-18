import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import wraps
from urllib.parse import urlsplit

import click
import mysql.connector
from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "replace-this-with-a-long-random-secret"),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
)
CSRFProtect(app)

DB_CONFIG = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "root"),
    "password": os.getenv("DB_PASSWORD", "anu202007"),
    "database": "library_management",
}
FINE_PER_DAY = Decimal(os.getenv("FINE_PER_DAY", "5.00"))
if not FINE_PER_DAY.is_finite() or FINE_PER_DAY < 0:
    raise ValueError("FINE_PER_DAY must be a non-negative decimal amount.")


def get_db():
    return mysql.connector.connect(**DB_CONFIG)


def query(sql, params=(), one=False):
    connection = get_db()
    cursor = connection.cursor(dictionary=True)
    try:
        cursor.execute(sql, params)
        if cursor.with_rows:
            result = cursor.fetchone() if one else cursor.fetchall()
        else:
            result = cursor.rowcount
        connection.commit()
        return result
    finally:
        cursor.close()
        connection.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "admin_id" not in session:
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def form_int(name, label, minimum=0, maximum=None):
    try:
        value = int(request.form.get(name, ""))
    except (TypeError, ValueError):
        raise ValueError(f"{label} must be a whole number.")
    if value < minimum:
        raise ValueError(f"{label} must be at least {minimum}.")
    if maximum is not None and value > maximum:
        raise ValueError(f"{label} must be no greater than {maximum}.")
    return value


def form_date(name, label):
    try:
        return date.fromisoformat(request.form.get(name, ""))
    except (TypeError, ValueError):
        raise ValueError(f"Enter a valid {label.lower()}.")


def db_error_message(exc):
    if isinstance(exc, mysql.connector.IntegrityError):
        return "That record cannot be saved because it conflicts with existing data or is still in use."
    return "The database operation failed. Check the database connection and try again."


@app.route("/")
def home():
    return redirect(url_for("dashboard") if "admin_id" in session else url_for("login"))


@app.context_processor
def inject_template_context():
    current_time = datetime.now()
    return {
        "today": date.today().isoformat(),
        "today_display": current_time.strftime("%A, %b %d"),
        "now_hour": current_time.hour,
        "default_due": (date.today() + timedelta(days=14)).isoformat(),
        "fine_per_day": FINE_PER_DAY,
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    if "admin_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        try:
            admin = query(
                "SELECT admin_id, username, password_hash FROM Admin WHERE username = %s",
                (username,),
                one=True,
            )
        except mysql.connector.Error:
            flash("Unable to connect to the database. Verify your configuration.", "danger")
            return render_template("login.html")
        if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]
            session.permanent = True
            next_url = request.args.get("next", "")
            if (
                next_url.startswith("/")
                and not next_url.startswith("//")
                and "\\" not in next_url
                and not urlsplit(next_url).netloc
            ):
                return redirect(next_url)
            return redirect(url_for("dashboard"))
        flash("Incorrect username or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been securely logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    stats = query(
        """
        SELECT
          (SELECT COALESCE(SUM(total_quantity), 0) FROM Books) AS total_books,
          (SELECT COUNT(*) FROM Students) AS total_students,
          (SELECT COUNT(*) FROM Issued_Books WHERE status = 'issued') AS books_issued,
          (SELECT COUNT(*) FROM Returns) AS books_returned,
          (SELECT COUNT(*) FROM Issued_Books
             WHERE status = 'issued' AND due_date < CURRENT_DATE) AS overdue_books
        """,
        one=True,
    )
    recent = query(
        """
        SELECT i.issue_id, b.title, s.full_name, i.issue_date, i.due_date, i.status
        FROM Issued_Books i
        JOIN Books b ON b.book_id = i.book_id
        JOIN Students s ON s.student_id = i.student_id
        ORDER BY i.issue_id DESC LIMIT 6
        """
    )
    pending = query(
        "SELECT COALESCE(SUM(amount), 0) AS total FROM Fines WHERE status = 'pending'",
        one=True,
    )
    return render_template("dashboard.html", stats=stats, recent=recent, pending_fines=pending["total"])


@app.route("/books", methods=["GET", "POST"])
@login_required
def books():
    if request.method == "POST":
        try:
            title = request.form.get("title", "").strip()
            author = request.form.get("author", "").strip()
            if not title or not author:
                raise ValueError("Title and author are required.")
            quantity = form_int("total_quantity", "Quantity", 1)
            query(
                """INSERT INTO Books
                   (isbn, title, author, publisher, category, publication_year, total_quantity, available_quantity)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    request.form.get("isbn", "").strip() or None,
                    title,
                    author,
                    request.form.get("publisher", "").strip() or None,
                    request.form.get("category", "").strip() or None,
                    form_int("publication_year", "Publication year", 0, 9999)
                    if request.form.get("publication_year", "").strip()
                    else None,
                    quantity,
                    quantity,
                ),
            )
            flash("Book added successfully.", "success")
        except ValueError as exc:
            flash(str(exc), "danger")
        except mysql.connector.Error as exc:
            flash(db_error_message(exc), "danger")
        return redirect(url_for("books"))

    search = request.args.get("q", "").strip()
    books_list = query(
        """SELECT * FROM Books WHERE
           (%s = '' OR title LIKE %s OR author LIKE %s OR CAST(book_id AS CHAR) = %s OR isbn LIKE %s)
           ORDER BY title""",
        (search, f"%{search}%", f"%{search}%", search, f"%{search}%"),
    )
    return render_template("books.html", books=books_list, search=search, book=None)


@app.route("/books/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def edit_book(book_id):
    book = query("SELECT * FROM Books WHERE book_id = %s", (book_id,), one=True)
    if not book:
        flash("Book not found.", "danger")
        return redirect(url_for("books"))
    if request.method == "POST":
        connection = None
        cursor = None
        try:
            title = request.form.get("title", "").strip()
            author = request.form.get("author", "").strip()
            if not title or not author:
                raise ValueError("Title and author are required.")
            total = form_int("total_quantity", "Quantity", 1)
            year = form_int("publication_year", "Publication year", 0, 9999) if request.form.get("publication_year", "").strip() else None
            connection = get_db()
            cursor = connection.cursor(dictionary=True)
            connection.start_transaction()
            cursor.execute(
                "SELECT total_quantity, available_quantity FROM Books WHERE book_id=%s FOR UPDATE",
                (book_id,),
            )
            current_book = cursor.fetchone()
            if not current_book:
                connection.rollback()
                flash("Book not found.", "danger")
                return redirect(url_for("books"))
            borrowed = current_book["total_quantity"] - current_book["available_quantity"]
            if total < borrowed:
                raise ValueError(f"Quantity cannot be less than the {borrowed} copies currently on loan.")
            cursor.execute(
                """UPDATE Books SET isbn=%s, title=%s, author=%s, publisher=%s, category=%s,
                   publication_year=%s, total_quantity=%s, available_quantity=%s WHERE book_id=%s""",
                (
                    request.form.get("isbn", "").strip() or None,
                    title,
                    author,
                    request.form.get("publisher", "").strip() or None,
                    request.form.get("category", "").strip() or None,
                    year,
                    total,
                    total - borrowed,
                    book_id,
                ),
            )
            connection.commit()
            flash("Book details updated.", "success")
            return redirect(url_for("books"))
        except ValueError as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(str(exc), "danger")
        except mysql.connector.Error as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(db_error_message(exc), "danger")
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
        book.update(request.form)
    return render_template("books.html", books=[], search="", book=book)


@app.route("/books/<int:book_id>/delete", methods=["POST"])
@login_required
def delete_book(book_id):
    try:
        query("DELETE FROM Books WHERE book_id = %s", (book_id,))
        flash("Book deleted.", "success")
    except mysql.connector.Error as exc:
        flash(db_error_message(exc), "danger")
    return redirect(url_for("books"))


@app.route("/students", methods=["GET", "POST"])
@login_required
def students():
    if request.method == "POST":
        try:
            name = request.form.get("full_name", "").strip()
            if not name:
                raise ValueError("Student name is required.")
            query(
                "INSERT INTO Students (full_name, email, phone, address) VALUES (%s, %s, %s, %s)",
                (
                    name,
                    request.form.get("email", "").strip() or None,
                    request.form.get("phone", "").strip() or None,
                    request.form.get("address", "").strip() or None,
                ),
            )
            flash("Student added successfully.", "success")
        except ValueError as exc:
            flash(str(exc), "danger")
        except mysql.connector.Error as exc:
            flash(db_error_message(exc), "danger")
        return redirect(url_for("students"))
    search = request.args.get("q", "").strip()
    records = query(
        """SELECT * FROM Students WHERE
           (%s = '' OR full_name LIKE %s OR CAST(student_id AS CHAR) = %s OR email LIKE %s)
           ORDER BY full_name""",
        (search, f"%{search}%", search, f"%{search}%"),
    )
    return render_template("students.html", students=records, search=search, student=None)


@app.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@login_required
def edit_student(student_id):
    student = query("SELECT * FROM Students WHERE student_id = %s", (student_id,), one=True)
    if not student:
        flash("Student not found.", "danger")
        return redirect(url_for("students"))
    if request.method == "POST":
        name = request.form.get("full_name", "").strip()
        if not name:
            flash("Student name is required.", "danger")
        else:
            try:
                query(
                    "UPDATE Students SET full_name=%s, email=%s, phone=%s, address=%s WHERE student_id=%s",
                    (
                        name,
                        request.form.get("email", "").strip() or None,
                        request.form.get("phone", "").strip() or None,
                        request.form.get("address", "").strip() or None,
                        student_id,
                    ),
                )
                flash("Student details updated.", "success")
                return redirect(url_for("students"))
            except mysql.connector.Error as exc:
                flash(db_error_message(exc), "danger")
        student.update(request.form)
    return render_template("students.html", students=[], search="", student=student)


@app.route("/students/<int:student_id>/delete", methods=["POST"])
@login_required
def delete_student(student_id):
    try:
        query("DELETE FROM Students WHERE student_id = %s", (student_id,))
        flash("Student deleted.", "success")
    except mysql.connector.Error as exc:
        flash(db_error_message(exc), "danger")
    return redirect(url_for("students"))


@app.route("/issues", methods=["GET", "POST"])
@login_required
def issues():
    if request.method == "POST":
        connection = None
        cursor = None
        try:
            student_id = form_int("student_id", "Student", 1)
            book_id = form_int("book_id", "Book", 1)
            issue_date = form_date("issue_date", "Issue date")
            due_date = form_date("due_date", "Due date")
            if issue_date > date.today():
                raise ValueError("Issue date cannot be in the future.")
            if due_date < issue_date:
                raise ValueError("The due date cannot be before the issue date.")
            connection = get_db()
            cursor = connection.cursor(dictionary=True)
            connection.start_transaction()
            cursor.execute(
                "SELECT available_quantity FROM Books WHERE book_id=%s FOR UPDATE",
                (book_id,),
            )
            book = cursor.fetchone()
            if not book:
                raise ValueError("Select a valid book.")
            if book["available_quantity"] < 1:
                raise ValueError("This book has no available copies.")
            cursor.execute("SELECT student_id FROM Students WHERE student_id=%s", (student_id,))
            if not cursor.fetchone():
                raise ValueError("Select a valid student.")
            cursor.execute(
                "INSERT INTO Issued_Books (student_id, book_id, issue_date, due_date) VALUES (%s, %s, %s, %s)",
                (student_id, book_id, issue_date, due_date),
            )
            cursor.execute(
                "UPDATE Books SET available_quantity=available_quantity-1 WHERE book_id=%s",
                (book_id,),
            )
            connection.commit()
            flash("Book issued successfully.", "success")
        except ValueError as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(str(exc), "danger")
        except mysql.connector.Error as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(db_error_message(exc), "danger")
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
        return redirect(url_for("issues"))

    search = request.args.get("q", "").strip()
    records = query(
        """SELECT i.*, s.full_name, b.title,
           CASE WHEN i.status='issued' AND i.due_date < CURRENT_DATE THEN 1 ELSE 0 END AS overdue
           FROM Issued_Books i
           JOIN Students s ON s.student_id=i.student_id JOIN Books b ON b.book_id=i.book_id
           WHERE (%s='' OR s.full_name LIKE %s OR b.title LIKE %s OR CAST(i.issue_id AS CHAR)=%s)
           ORDER BY (i.status='issued') DESC, i.due_date""",
        (search, f"%{search}%", f"%{search}%", search),
    )
    student_options = query("SELECT student_id, full_name FROM Students ORDER BY full_name")
    book_options = query(
        "SELECT book_id, title, available_quantity FROM Books WHERE available_quantity > 0 ORDER BY title"
    )
    return render_template(
        "issues.html",
        issues=records,
        students=student_options,
        books=book_options,
        search=search,
    )


@app.route("/returns", methods=["GET", "POST"])
@login_required
def returns():
    if request.method == "POST":
        connection = None
        cursor = None
        try:
            issue_id = form_int("issue_id", "Issue ID", 1)
            returned_on = form_date("return_date", "Return date")
            connection = get_db()
            cursor = connection.cursor(dictionary=True)
            connection.start_transaction()
            cursor.execute(
                "SELECT issue_id, book_id, issue_date, due_date, status FROM Issued_Books WHERE issue_id=%s FOR UPDATE",
                (issue_id,),
            )
            issue = cursor.fetchone()
            if not issue or issue["status"] != "issued":
                raise ValueError("This issue was not found or has already been returned.")
            if returned_on < issue["issue_date"]:
                raise ValueError("Return date cannot be before the issue date.")
            if returned_on > date.today():
                raise ValueError("Return date cannot be in the future.")
            overdue_days = max((returned_on - issue["due_date"]).days, 0)
            fine_amount = (FINE_PER_DAY * overdue_days).quantize(Decimal("0.01"))
            cursor.execute(
                "INSERT INTO Returns (issue_id, return_date, overdue_days, fine_amount) VALUES (%s, %s, %s, %s)",
                (issue_id, returned_on, overdue_days, fine_amount),
            )
            return_id = cursor.lastrowid
            if fine_amount > 0:
                cursor.execute(
                    "INSERT INTO Fines (return_id, amount, status) VALUES (%s, %s, 'pending')",
                    (return_id, fine_amount),
                )
            cursor.execute(
                "UPDATE Issued_Books SET status='returned' WHERE issue_id=%s",
                (issue_id,),
            )
            cursor.execute(
                "UPDATE Books SET available_quantity=available_quantity+1 WHERE book_id=%s",
                (issue["book_id"],),
            )
            connection.commit()
            message = f"Book returned. Fine: {fine_amount:.2f}." if fine_amount else "Book returned. No fine is due."
            flash(message, "success")
        except ValueError as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(str(exc), "danger")
        except mysql.connector.Error as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(db_error_message(exc), "danger")
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
        return redirect(url_for("returns"))
    return render_template(
        "returns.html",
        returns=query(
            """SELECT r.*, i.issue_id, s.full_name, b.title
               FROM Returns r JOIN Issued_Books i ON i.issue_id=r.issue_id
               JOIN Students s ON s.student_id=i.student_id JOIN Books b ON b.book_id=i.book_id
               ORDER BY r.return_date DESC, r.return_id DESC"""
        ),
        outstanding=query(
            """SELECT i.issue_id, i.due_date, s.full_name, b.title
               FROM Issued_Books i JOIN Students s ON s.student_id=i.student_id
               JOIN Books b ON b.book_id=i.book_id WHERE i.status='issued' ORDER BY i.due_date"""
        ),
        today=date.today().isoformat(),
    )


@app.route("/fines", methods=["GET", "POST"])
@login_required
def fines():
    if request.method == "POST":
        connection = None
        cursor = None
        try:
            fine_id = form_int("fine_id", "Fine ID", 1)
            connection = get_db()
            cursor = connection.cursor(dictionary=True)
            cursor.execute(
                "UPDATE Fines SET status='paid', paid_at=CURRENT_TIMESTAMP WHERE fine_id=%s AND status='pending'",
                (fine_id,),
            )
            if cursor.rowcount:
                connection.commit()
                flash("Fine marked as paid.", "success")
            else:
                connection.rollback()
                cursor.execute("SELECT status FROM Fines WHERE fine_id=%s", (fine_id,))
                fine = cursor.fetchone()
                flash("Fine is already paid." if fine else "Fine not found.", "warning" if fine else "danger")
        except ValueError as exc:
            flash(str(exc), "danger")
        except mysql.connector.Error as exc:
            if connection and connection.in_transaction:
                connection.rollback()
            flash(db_error_message(exc), "danger")
        finally:
            if cursor:
                cursor.close()
            if connection:
                connection.close()
        return redirect(url_for("fines"))
    return render_template(
        "fines.html",
        fines=query(
            """SELECT f.*, r.return_date, r.overdue_days, i.issue_id, s.full_name, b.title
               FROM Fines f JOIN Returns r ON r.return_id=f.return_id
               JOIN Issued_Books i ON i.issue_id=r.issue_id
               JOIN Students s ON s.student_id=i.student_id JOIN Books b ON b.book_id=i.book_id
               ORDER BY (f.status='pending') DESC, f.created_at DESC"""
        ),
    )


@app.route("/reports")
@login_required
def reports():
    report_type = request.args.get("type", "issued")
    report_queries = {
        "issued": """SELECT i.issue_id, s.full_name, b.title, i.issue_date, i.due_date,
                     i.status, CASE WHEN i.status='issued' AND i.due_date < CURRENT_DATE THEN 'Overdue'
                     ELSE i.status END AS report_status
                     FROM Issued_Books i JOIN Students s ON s.student_id=i.student_id
                     JOIN Books b ON b.book_id=i.book_id ORDER BY i.issue_date DESC""",
        "returned": """SELECT i.issue_id, s.full_name, b.title, i.issue_date, i.due_date,
                       r.return_date, r.overdue_days, r.fine_amount
                       FROM Returns r JOIN Issued_Books i ON i.issue_id=r.issue_id
                       JOIN Students s ON s.student_id=i.student_id
                       JOIN Books b ON b.book_id=i.book_id ORDER BY r.return_date DESC""",
        "overdue": """SELECT i.issue_id, s.full_name, b.title, i.issue_date, i.due_date,
                      DATEDIFF(CURRENT_DATE, i.due_date) AS overdue_days
                      FROM Issued_Books i JOIN Students s ON s.student_id=i.student_id
                      JOIN Books b ON b.book_id=i.book_id
                      WHERE i.status='issued' AND i.due_date < CURRENT_DATE ORDER BY i.due_date""",
        "available": """SELECT book_id, title, author, category, total_quantity, available_quantity
                        FROM Books WHERE available_quantity > 0 ORDER BY title""",
    }
    if report_type not in report_queries:
        report_type = "issued"
    return render_template(
        "reports.html",
        report_type=report_type,
        records=query(report_queries[report_type]),
        fine_per_day=FINE_PER_DAY,
    )


@app.cli.command("init-db")
def init_db():
    """Create the database tables and an initial administrator account."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    server_config = {key: value for key, value in DB_CONFIG.items() if key != "database"}
    connection = mysql.connector.connect(**server_config)
    cursor = connection.cursor()
    try:
        with open(schema_path, encoding="utf-8") as schema_file:
            statements = [part.strip() for part in schema_file.read().split(";") if part.strip()]
        for statement in statements:
            cursor.execute(statement)
        connection.commit()
    finally:
        cursor.close()
        connection.close()

    username = (os.getenv("ADMIN_USERNAME") or click.prompt("Initial admin username", default="admin")).strip()
    password = os.getenv("ADMIN_PASSWORD") or click.prompt("Initial admin password", hide_input=True, confirmation_prompt=True)
    if not username or len(username) > 80:
        raise click.ClickException("Admin username must contain between 1 and 80 characters.")
    if len(password) < 12:
        raise click.ClickException("Admin password must contain at least 12 characters.")
    connection = get_db()
    cursor = connection.cursor()
    try:
        cursor.execute(
            "INSERT INTO Admin (username, password_hash) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE password_hash=VALUES(password_hash)",
            (username, generate_password_hash(password)),
        )
        connection.commit()
    finally:
        cursor.close()
        connection.close()
    click.echo(f"Database initialized. Admin account '{username}' is ready.")


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page you requested could not be found."), 404


@app.errorhandler(500)
def server_error(_error):
    return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
