from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException, status
from database.db import get_db
from helpers.security import hash_secret
from models.schemas import UserCreateRequest, UserResponse, UserRole, UserUpdateRequest
from services.auth_service import build_user_response


def _validate_assignable_project(cursor, project_id: int) -> None:
    cursor.execute("SELECT * FROM projects WHERE id = ?", (project_id,))
    project = cursor.fetchone()
    if not project or project["is_active"] == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned project does not exist or is inactive.",
        )

    cursor.execute("SELECT * FROM users WHERE id = ?", (project["project_manager_id"],))
    pm = cursor.fetchone()
    if not pm or pm["is_active"] == 0 or pm["role"] != UserRole.PROJECT_MANAGER.value:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Assigned project does not have an active Project Manager.",
        )


def create_user_by_admin(data: UserCreateRequest) -> UserResponse:
    with get_db() as conn:
        cursor = conn.cursor()

        # Check email uniqueness
        cursor.execute("SELECT id FROM users WHERE email = ?", (data.email,))
        if cursor.fetchone():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="A user with this email already exists.",
            )

        if data.role == UserRole.EMPLOYEE:
            if data.project_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="EMPLOYEE accounts must be assigned to an active project.",
                )
            _validate_assignable_project(cursor, data.project_id)
        else:
            if data.project_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Only EMPLOYEE accounts can have a project assignment at creation.",
                )

        must_change_password = 1
        password_hash = hash_secret(data.password)
        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash, must_change_password, role, is_active)
            VALUES (?, ?, ?, ?, ?, 1)
            """,
            (
                data.name.strip(),
                data.email,
                password_hash,
                must_change_password,
                data.role.value,
            ),
        )
        new_user_id = cursor.lastrowid

        if data.role == UserRole.EMPLOYEE and data.project_id is not None:
            cursor.execute(
                """
                INSERT INTO employee_project_assignments (employee_id, project_id)
                VALUES (?, ?)
                """,
                (new_user_id, data.project_id),
            )

        cursor.execute("SELECT * FROM users WHERE id = ?", (new_user_id,))
        user_row = cursor.fetchone()
        return build_user_response(cursor, user_row)


def list_users(
    role: Optional[UserRole] = None,
    is_active: Optional[bool] = None,
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
) -> list[UserResponse]:
    with get_db() as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM users WHERE 1=1"
        params: list = []

        if role is not None:
            query += " AND role = ?"
            params.append(role.value)

        if is_active is not None:
            query += " AND is_active = ?"
            params.append(1 if is_active else 0)

        if search and search.strip():
            term = f"%{search.strip().lower()}%"
            query += " AND (LOWER(name) LIKE ? OR LOWER(email) LIKE ?)"
            params.extend([term, term])

        query += " ORDER BY id ASC LIMIT ? OFFSET ?"
        params.extend([limit, skip])

        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [build_user_response(cursor, row) for row in rows]


def get_user_by_id(user_id: int) -> UserResponse:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )
        return build_user_response(cursor, user_row)


def update_user_by_admin(
    user_id: int, data: UserUpdateRequest, current_admin_id: int
) -> UserResponse:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        existing_user = cursor.fetchone()
        if not existing_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )

        # Block Admin self-deactivation
        if user_id == current_admin_id and data.is_active is False:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Admin cannot deactivate their own account.",
            )

        new_name = data.name.strip() if data.name is not None else existing_user["name"]
        new_email = data.email if data.email is not None else existing_user["email"]
        new_role = data.role.value if data.role is not None else existing_user["role"]
        new_is_active = (
            (1 if data.is_active else 0)
            if data.is_active is not None
            else existing_user["is_active"]
        )

        # Check email uniqueness if changed
        if new_email != existing_user["email"]:
            cursor.execute(
                "SELECT id FROM users WHERE email = ? AND id != ?", (new_email, user_id)
            )
            if cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Another user with this email already exists.",
                )

        # Block role demotion/change if user still manages active projects
        if (
            existing_user["role"] == UserRole.PROJECT_MANAGER.value
            and new_role != UserRole.PROJECT_MANAGER.value
        ):
            cursor.execute(
                "SELECT id FROM projects WHERE project_manager_id = ? AND is_active = 1 LIMIT 1",
                (user_id,),
            )
            if cursor.fetchone():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Cannot change role while this manager still owns active projects. Reassign them first.",
                )

        # Handle password reset by Admin
        if data.password is not None:
            new_password_hash = hash_secret(data.password)
            new_must_change = 1
            new_reset_code_hash = (
                None  # Force fresh recovery code enrollment on next password change
            )
        else:
            new_password_hash = existing_user["password_hash"]
            new_must_change = existing_user["must_change_password"]
            new_reset_code_hash = existing_user["reset_code_hash"]

        now_str = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """
            UPDATE users
            SET name = ?,
                email = ?,
                password_hash = ?,
                reset_code_hash = ?,
                must_change_password = ?,
                role = ?,
                is_active = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                new_name,
                new_email,
                new_password_hash,
                new_reset_code_hash,
                new_must_change,
                new_role,
                new_is_active,
                now_str,
                user_id,
            ),
        )

        # Revoke active tokens if password was reset or account deactivated
        if data.password is not None or new_is_active == 0:
            cursor.execute(
                "UPDATE tokens SET is_revoked = 1 WHERE user_id = ?", (user_id,)
            )

        # Handle employee project assignment updates
        if new_role == UserRole.EMPLOYEE.value:
            if data.project_id is not None:
                _validate_assignable_project(cursor, data.project_id)
                cursor.execute(
                    """
                    INSERT INTO employee_project_assignments (employee_id, project_id, assigned_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(employee_id) DO UPDATE SET
                        project_id = excluded.project_id,
                        assigned_at = excluded.assigned_at
                    """,
                    (user_id, data.project_id, now_str),
                )
        else:
            # Non-employees (PM/Admin) do not hold employee project assignments
            if data.project_id is not None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Project assignments apply only to EMPLOYEE accounts.",
                )
            cursor.execute(
                "DELETE FROM employee_project_assignments WHERE employee_id = ?",
                (user_id,),
            )

        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        updated_row = cursor.fetchone()
        return build_user_response(cursor, updated_row)


def set_user_active_status(
    user_id: int, is_active: bool, current_admin_id: int
) -> UserResponse:
    if user_id == current_admin_id and not is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Admin cannot deactivate their own account.",
        )

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )

        now_str = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            "UPDATE users SET is_active = ?, updated_at = ? WHERE id = ?",
            (1 if is_active else 0, now_str, user_id),
        )

        if not is_active:
            cursor.execute(
                "UPDATE tokens SET is_revoked = 1 WHERE user_id = ?", (user_id,)
            )

        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        return build_user_response(cursor, cursor.fetchone())
