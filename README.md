# Library Desk

A responsive library administration application built with Flask, MySQL, Bootstrap, and vanilla JavaScript. It includes secure admin sign-in, a dashboard, book and student CRUD, transactional checkouts and returns, overdue fines, and reports.

## Requirements

- Python 3.10 or later
- MySQL 8.0 or later
- A modern browser and an internet connection for Bootstrap, Bootstrap Icons, and Google Fonts from their CDNs

## Installation (Windows PowerShell)

Run these commands from the project folder:

```powershell
    py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set your MySQL connection values. Set `SECRET_KEY` to a long, random value. To generate one:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

The configured MySQL account must be allowed to create the `library_management` database and its tables. Initialize the schema and create an administrator:

```powershell
flask --app app init-db
```

When `ADMIN_USERNAME` and `ADMIN_PASSWORD` are not set in `.env`, the command prompts for both and hides the password input. Admin passwords must be at least 12 characters. **Do not use a default or weak password.** If the configured username already exists, initialization replaces its password hash with the newly supplied password.

Start the development server:

```powershell
flask --app app run
```

Open <http://127.0.0.1:5000> and sign in with the administrator credentials created above. Stop the local server with `Ctrl+C`.

## Configuration

| Variable | Purpose | Default |
| --- | --- | --- |
| `SECRET_KEY` | Flask session and CSRF signing key; replace before use | Development placeholder |
| `DB_HOST`, `DB_PORT` | MySQL server address and port | `localhost`, `3306` |
| `DB_USER`, `DB_PASSWORD` | MySQL account credentials | `root`, empty |
| `FINE_PER_DAY` | Fine assessed for each overdue day | `5.00` |
| `SESSION_COOKIE_SECURE` | Set to `true` when served over HTTPS | `false` |
| `FLASK_DEBUG` | Enable Flask debug mode for local development only | `false` |

Use `SESSION_COOKIE_SECURE=true` behind HTTPS in production. Do not expose Flask's development server directly to the public internet; use a production WSGI server and HTTPS reverse proxy.

## Features

- **Admin access:** Werkzeug password hashes, eight-hour sessions, `HttpOnly`/`SameSite` cookies, CSRF-protected POST forms, and POST-only logout.
- **Dashboard:** Book-copy and member counts, active loans, returned books, overdue loans, pending fines, and recent activity.
- **Books:** Add, search, edit, and delete catalogue entries. Inventory counts stay consistent with current loans; database foreign keys prevent deleting books with circulation history.
- **Students:** Add, search, edit, and delete student records. Database foreign keys prevent deleting members with circulation history.
- **Issue books:** Select a registered student and an in-stock book, set issue and due dates, and decrement inventory atomically. Concurrent requests cannot check out the last copy twice.
- **Returns and fines:** Check in a current loan, restore inventory atomically, calculate the overdue days and fine using `FINE_PER_DAY`, and track pending or paid fines.
- **Reports:** Issued, returned, overdue, and available-book views, with a print-friendly layout.
- **Responsive interface:** Bootstrap 5, responsive navigation, accessible labels, inline validation, confirmation prompts, and success/error notifications.

## Database

`schema.sql` creates the `library_management` database and the `Admin`, `Books`, `Students`, `Issued_Books`, `Returns`, and `Fines` tables. It can also be loaded directly with a MySQL client:

```powershell
Get-Content -Raw .\schema.sql | mysql -u root -p
```

The Flask `init-db` command runs the schema and safely creates the initial admin using a Werkzeug password hash. Do not insert a plaintext admin password into the database.

## Project structure

```text
library-management/
├── app.py
├── schema.sql
├── requirements.txt
├── .env.example
├── README.md
├── templates/
│   ├── layout.html
│   ├── login.html
│   ├── dashboard.html
│   ├── books.html
│   ├── students.html
│   ├── issues.html
│   ├── returns.html
│   ├── fines.html
│   ├── reports.html
│   ├── error.html
│   └── partials/
│       ├── book_form.html
│       └── student_form.html
└── static/
    ├── css/
    │   └── style.css
    └── js/
        └── app.js
```
