import streamlit as st
from api_client import (
    ApiError,
    api_request,
    clear_auth_session,
    restore_session_from_storage,
)
from screens.admin import render_admin_users
from screens.authentication import render_auth_landing, render_set_new_password

st.set_page_config(page_title="Employee Timesheet", layout="wide")


def _logout() -> None:
    try:
        api_request("POST", "auth/logout", authenticated=True)
    except ApiError:
        pass
    clear_auth_session()
    st.rerun()


def _render_profile() -> None:
    st.header("My Profile")
    try:
        profile = api_request("GET", "auth/profile", authenticated=True)
        st.session_state["user"] = profile
        st.json(profile)
    except ApiError as err:
        st.error(err.detail)


def main() -> None:
    restore_session_from_storage()
    user = st.session_state.get("user")

    if not user:
        render_auth_landing()
        return

    # Top bar with user badge and Logout
    col1, col2 = st.columns([5, 1])
    with col1:
        st.caption(
            f"Signed in as **{user['name']}** ({user['email']}) — Role: `{user['role']}`"
        )
    with col2:
        if st.button("Logout", use_container_width=True):
            _logout()

    # Enforce mandatory first-login password reset gate
    if user.get("must_change_password") or "enrolled_recovery_code" in st.session_state:
        render_set_new_password(user)
        return

    # Role-based navigation
    if user["role"] == "ADMIN":
        pages = ["Users", "Profile", "Set New Password"]
    else:
        pages = ["Dashboard", "Profile", "Set New Password"]

    selected_page = st.radio("Navigation", pages, horizontal=True)
    st.divider()

    if selected_page == "Users":
        render_admin_users()
    elif selected_page == "Dashboard":
        st.info(
            f"Welcome {user['name']}! Your {user['role']} authentication and password enrollment are verified."
        )
    elif selected_page == "Profile":
        _render_profile()
    elif selected_page == "Set New Password":
        render_set_new_password(user)


if __name__ == "__main__":
    main()
