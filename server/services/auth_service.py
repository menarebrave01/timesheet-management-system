from datetime import datetime, timezone

import jwt
from database.db import get_db
from fastapi import HTTPException, status
from helpers.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_recovery_code,
    hash_secret,
    verify_secret,
)
from models.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    ProjectAssignmentSummary,
    RefreshRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
)


def build_user_response(cursor, user_row) -> UserResponse:
    user = dict(user_row)
    cursor.execute(
        """
        SELECT
            a.project_id,
            a.assigned_at,
            p.project_name,
            p.project_code,
            p.swon_won_number,
            p.project_type,
            p.project_manager_id
        FROM employee_project_assignments a
        JOIN projects p ON p.id = a.project_id
        WHERE a.employee_id = ?
        """,
        (user["id"],),
    )
    assign_row = cursor.fetchone()
    assignment = ProjectAssignmentSummary(**dict(assign_row)) if assign_row else None

    return UserResponse(
        id=user["id"],
        name=user["name"],
        email=user["email"],
        role=user["role"],
        is_active=bool(user["is_active"]),
        must_change_password=bool(user["must_change_password"]),
        has_recovery_code=bool(user["reset_code_hash"]),
        created_at=user["created_at"],
        updated_at=user["updated_at"],
        assignment=assignment,
    )


def _issue_token_pair(cursor, user_row) -> TokenResponse:
    user_id = user_row["id"]
    role = user_row["role"]

    access_token, _ = create_access_token(user_id, role)
    refresh_token, refresh_expires_at = create_refresh_token(user_id, role)

    cursor.execute(
        """
        INSERT INTO tokens (user_id, access_token, refresh_token, is_revoked, expires_at)
        VALUES (?, ?, ?, 0, ?)
        """,
        (user_id, access_token, refresh_token, refresh_expires_at.isoformat()),
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in_minutes=ACCESS_TOKEN_EXPIRE_MINUTES,
        user=build_user_response(cursor, user_row),
    )


def login_user(data: LoginRequest) -> TokenResponse:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (data.email,))
        user_row = cursor.fetchone()

        if not user_row or not verify_secret(data.password, user_row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
            )

        if user_row["is_active"] == 0:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is deactivated.",
            )

        return _issue_token_pair(cursor, user_row)


def refresh_tokens(data: RefreshRequest) -> TokenResponse:
    try:
        payload = decode_refresh_token(data.refresh_token)
        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token type."
            )
        user_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        )

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM tokens WHERE refresh_token = ? AND user_id = ?",
            (data.refresh_token, user_id),
        )
        token_row = cursor.fetchone()

        if not token_row or token_row["is_revoked"] == 1:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked.",
            )

        expires_at = datetime.fromisoformat(token_row["expires_at"])
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= datetime.now(timezone.utc):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token expired.",
            )

        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row or user_row["is_active"] == 0:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User inactive or missing.",
            )

        # Revoke old token pair before issuing new rotated pair
        cursor.execute(
            "UPDATE tokens SET is_revoked = 1 WHERE id = ?", (token_row["id"],)
        )
        return _issue_token_pair(cursor, user_row)


def logout_user(access_token: str) -> dict:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE tokens SET is_revoked = 1 WHERE access_token = ?",
            (access_token,),
        )
    return {"message": "Logged out successfully."}


def get_user_profile(user_id: int) -> UserResponse:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )
        return build_user_response(cursor, user_row)


def reset_authenticated_password(user_id: int, data: ResetPasswordRequest) -> dict:
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?", (user_id,))
        user_row = cursor.fetchone()
        if not user_row:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
            )

        if not verify_secret(data.current_password, user_row["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Current password is incorrect.",
            )

        existing_code_hash = user_row["reset_code_hash"]
        one_time_recovery_code = None

        if existing_code_hash:
            # Account already enrolled a recovery code: verify it before allowing password change
            if not data.recovery_code or not verify_secret(
                data.recovery_code, existing_code_hash
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Valid recovery code is required to change password.",
                )
            new_code_hash = existing_code_hash
        else:
            # First-time enrollment: generate a new random recovery code and return it once
            one_time_recovery_code = generate_recovery_code()
            new_code_hash = hash_secret(one_time_recovery_code)

        new_password_hash = hash_secret(data.new_password)
        now_str = datetime.now(timezone.utc).isoformat()

        cursor.execute(
            """
            UPDATE users
            SET password_hash = ?, reset_code_hash = ?, must_change_password = 0, updated_at = ?
            WHERE id = ?
            """,
            (new_password_hash, new_code_hash, now_str, user_id),
        )

        # Revoke all active tokens for this user
        cursor.execute("UPDATE tokens SET is_revoked = 1 WHERE user_id = ?", (user_id,))

    response = {
        "message": "Password updated successfully. Please log in again.",
    }
    if one_time_recovery_code:
        response["recovery_code"] = one_time_recovery_code
        response["notice"] = (
            "Save this recovery code securely; it will not be shown again."
        )
    return response


def forgot_password(data: ForgotPasswordRequest) -> dict:
    generic_msg = {
        "message": "If the email and recovery code are valid, the password has been reset."
    }

    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM users WHERE email = ?", (data.email,))
        user_row = cursor.fetchone()

        if (
            not user_row
            or user_row["is_active"] == 0
            or not user_row["reset_code_hash"]
            or not verify_secret(data.recovery_code, user_row["reset_code_hash"])
        ):
            return generic_msg

        now_str = datetime.now(timezone.utc).isoformat()
        cursor.execute(
            """
            UPDATE users
            SET password_hash = ?, must_change_password = 0, updated_at = ?
            WHERE id = ?
            """,
            (hash_secret(data.new_password), now_str, user_row["id"]),
        )
        cursor.execute(
            "UPDATE tokens SET is_revoked = 1 WHERE user_id = ?", (user_row["id"],)
        )

    return generic_msg
