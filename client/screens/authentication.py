import streamlit as st
from api_client import ApiError, api_request, clear_auth_session, save_refresh_token


def render_auth_landing() -> None:
    st.title("Employee Timesheet System")
    mode = st.radio("Select Action", ["Login", "Forgot Password"], horizontal=True)

    if mode == "Login":
        with st.form("login_form"):
            email = st.text_input("Email")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Login", use_container_width=True)

        if submitted:
            if not email.strip() or not password:
                st.error("Enter both email and password.")
                return
            try:
                data = api_request(
                    "POST",
                    "auth/login",
                    payload={"email": email.strip(), "password": password},
                    authenticated=False,
                )
                st.session_state["access_token"] = data["access_token"]
                st.session_state["user"] = data["user"]
                save_refresh_token(data["refresh_token"])
                st.rerun()
            except ApiError as err:
                st.error(err.detail)

    else:
        with st.form("forgot_password_form"):
            email = st.text_input("Registered Email")
            recovery_code = st.text_input("Recovery Code")
            new_password = st.text_input("New Password", type="password")
            confirm_password = st.text_input("Confirm New Password", type="password")
            submitted = st.form_submit_button(
                "Reset Password", use_container_width=True
            )

        if submitted:
            if new_password != confirm_password:
                st.error("New password and confirmation do not match.")
                return
            try:
                res = api_request(
                    "POST",
                    "auth/forgot-password",
                    payload={
                        "email": email.strip(),
                        "recovery_code": recovery_code.strip(),
                        "new_password": new_password,
                    },
                    authenticated=False,
                )
                st.success(res.get("message", "Password reset processed."))
            except ApiError as err:
                st.error(err.detail)


def render_set_new_password(user: dict) -> None:
    st.header("Set New Password")

    if user.get("must_change_password"):
        st.warning(
            "You must update your temporary password before accessing the rest of the system."
        )

    # If the user just rotated their password, show the one-time recovery code before forcing re-login
    if "enrolled_recovery_code" in st.session_state:
        st.success("Password updated successfully!")
        st.info(
            f"**Save this recovery code right now — it will NOT be shown again:**\n\n"
            f"`{st.session_state['enrolled_recovery_code']}`"
        )
        if st.button("I have saved my recovery code -> Go to Login"):
            st.session_state.pop("enrolled_recovery_code", None)
            clear_auth_session()
            st.rerun()
        return

    has_code = user.get("has_recovery_code", False)

    with st.form("reset_password_form"):
        st.text_input("Account Email", value=user["email"], disabled=True)
        current_password = st.text_input("Current Password", type="password")
        recovery_code = None
        if has_code:
            recovery_code = st.text_input("Existing Recovery Code")
        new_password = st.text_input("New Password", type="password")
        confirm_password = st.text_input("Confirm New Password", type="password")
        submitted = st.form_submit_button("Update Password")

    if submitted:
        if new_password != confirm_password:
            st.error("New password and confirmation do not match.")
            return
        payload = {
            "current_password": current_password,
            "new_password": new_password,
        }
        if has_code:
            payload["recovery_code"] = (recovery_code or "").strip()

        try:
            res = api_request(
                "POST", "auth/reset-password", payload=payload, authenticated=True
            )
            if "recovery_code" in res:
                st.session_state["enrolled_recovery_code"] = res["recovery_code"]
                st.rerun()
            else:
                st.success("Password changed. Please log in again.")
                clear_auth_session()
                st.rerun()
        except ApiError as err:
            st.error(err.detail)
