CREATE DATABASE IF NOT EXISTS library_management
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE library_management;

CREATE TABLE IF NOT EXISTS Admin (
  admin_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  username VARCHAR(80) NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (admin_id),
  UNIQUE KEY uq_admin_username (username)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Books (
  book_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  isbn VARCHAR(20) NULL,
  title VARCHAR(200) NOT NULL,
  author VARCHAR(160) NOT NULL,
  publisher VARCHAR(160) NULL,
  category VARCHAR(100) NULL,
  publication_year SMALLINT UNSIGNED NULL,
  total_quantity INT UNSIGNED NOT NULL DEFAULT 1,
  available_quantity INT UNSIGNED NOT NULL DEFAULT 1,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (book_id),
  UNIQUE KEY uq_books_isbn (isbn),
  KEY idx_books_title (title),
  CONSTRAINT chk_books_quantities CHECK (available_quantity <= total_quantity)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Students (
  student_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  full_name VARCHAR(160) NOT NULL,
  email VARCHAR(254) NULL,
  phone VARCHAR(40) NULL,
  address VARCHAR(500) NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (student_id),
  UNIQUE KEY uq_students_email (email),
  KEY idx_students_name (full_name)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Issued_Books (
  issue_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  student_id INT UNSIGNED NOT NULL,
  book_id INT UNSIGNED NOT NULL,
  issue_date DATE NOT NULL,
  due_date DATE NOT NULL,
  status ENUM('issued', 'returned') NOT NULL DEFAULT 'issued',
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (issue_id),
  KEY idx_issued_status_due_date (status, due_date),
  KEY idx_issued_student (student_id),
  KEY idx_issued_book (book_id),
  CONSTRAINT fk_issued_student FOREIGN KEY (student_id)
    REFERENCES Students (student_id) ON UPDATE CASCADE ON DELETE RESTRICT,
  CONSTRAINT fk_issued_book FOREIGN KEY (book_id)
    REFERENCES Books (book_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Returns (
  return_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  issue_id INT UNSIGNED NOT NULL,
  return_date DATE NOT NULL,
  overdue_days INT UNSIGNED NOT NULL DEFAULT 0,
  fine_amount DECIMAL(10,2) NOT NULL DEFAULT 0.00,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (return_id),
  UNIQUE KEY uq_returns_issue (issue_id),
  CONSTRAINT fk_returns_issue FOREIGN KEY (issue_id)
    REFERENCES Issued_Books (issue_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS Fines (
  fine_id INT UNSIGNED NOT NULL AUTO_INCREMENT,
  return_id INT UNSIGNED NOT NULL,
  amount DECIMAL(10,2) NOT NULL,
  status ENUM('pending', 'paid') NOT NULL DEFAULT 'pending',
  paid_at DATETIME NULL,
  created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (fine_id),
  UNIQUE KEY uq_fines_return (return_id),
  CONSTRAINT chk_fines_amount CHECK (amount >= 0),
  CONSTRAINT fk_fines_return FOREIGN KEY (return_id)
    REFERENCES Returns (return_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE=InnoDB;
