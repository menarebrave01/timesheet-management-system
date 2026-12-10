import os
import sqlite3
from contextlib import contextmanager

from dotenv import load_dotenv
from helpers.security import hash_secret

load_dotenv()

DATABASE_PATH = os.getenv("DATABASE_PATH", "./employee_timesheet.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # Lets you access columns by name: row["email"]
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_db():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        cursor = conn.cursor()

        # 1. Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name VARCHAR(120) NOT NULL,
                email VARCHAR(255) NOT NULL UNIQUE,
                password_hash VARCHAR(255) NOT NULL,
                reset_code_hash VARCHAR(255) NULL,
                must_change_password INTEGER NOT NULL DEFAULT 0,
                role VARCHAR(30) NOT NULL DEFAULT 'EMPLOYEE',
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
        """)

        # 2. Tokens table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                access_token VARCHAR(512) NOT NULL UNIQUE,
                refresh_token VARCHAR(512) NOT NULL UNIQUE,
                is_revoked INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
        """)

        # 3. Projects table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_name VARCHAR(150) NOT NULL,
                project_code VARCHAR(50) NOT NULL UNIQUE,
                swon_won_number VARCHAR(50) NOT NULL,
                project_type VARCHAR(30) NOT NULL DEFAULT 'Development',
                description TEXT NULL,
                project_manager_id INTEGER NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (project_manager_id) REFERENCES users(id) ON DELETE RESTRICT
            );
        """)

        # 4. employee-to-project assignment table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS employee_project_assignments (
                employee_id INTEGER PRIMARY KEY,
                project_id INTEGER NOT NULL,
                assigned_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (employee_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE RESTRICT
            );
        """)

    # admin seed
    def seed_default_admin() -> None:
        with get_db() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id FROM users WHERE role = 'ADMIN' LIMIT 1")
            if cursor.fetchone() is None:
                cursor.execute(
                    """
                    INSERT INTO users (name, email, password_hash, must_change_password, role, is_active)
                    VALUES (?, ?, ?, 0, 'ADMIN', 1)
                    """,
                    ("System Admin", "admin@example.com", hash_secret("Admin@1234")),
                )

    seed_default_admin()  # <--- Call it here!
