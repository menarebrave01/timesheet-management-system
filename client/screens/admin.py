import streamlit as st
from api_client import ApiError, api_request


def render_admin_users() -> None:
    st.header("Admin — User Management")

    tab_create, tab_list = st.tabs(["Create User", "All Users"])

    with tab_create:
        with st.form("create_user_form"):
            name = st.text_input("Full Name")
            email = st.text_input("Email")
            temp_password = st.text_input("Temporary Password", type="password")
            role = st.selectbox("Role", ["PROJECT_MANAGER", "ADMIN"])
            submitted = st.form_submit_button("Create Account")

        if submitted:
            if not name.strip() or not email.strip() or not temp_password:
                st.error("All fields are required.")
            else:
                try:
                    created = api_request(
                        "POST",
                        "users/",
                        payload={
                            "name": name.strip(),
                            "email": email.strip(),
                            "password": temp_password,
                            "role": role,
                        },
                    )
                    st.success(
                        f"Created {created['role']} account for {created['email']} (ID: {created['id']})."
                    )
                except ApiError as err:
                    st.error(err.detail)

    with tab_list:
        if st.button("Refresh Users"):
            st.rerun()
        try:
            users = api_request("GET", "users/")
            if not users:
                st.info("No users found.")
            else:
                st.dataframe(users, use_container_width=True)
        except ApiError as err:
            st.error(err.detail)


