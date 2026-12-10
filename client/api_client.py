import os
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

API_BASE_URL = os.getenv(
    "EMPLOYEE_TIMESHEET_API_URL", "http://127.0.0.1:8000/api/v1"
).rstrip("/")


class ApiError(Exception):
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def save_refresh_token(token: str) -> None:
    st.session_state["refresh_token"] = token
    st.query_params["rt"] = token


def clear_auth_session() -> None:
    for key in ("access_token", "refresh_token", "user", "active_page"):
        st.session_state.pop(key, None)
    st.query_params.clear()


def _extract_error(response: requests.Response) -> str:
    try:
        data = response.json()
        detail = data.get("detail", response.text)
        if isinstance(detail, list):
            return "; ".join(err.get("msg", str(err)) for err in detail)
        return str(detail)
    except Exception:
        return response.text or f"HTTP {response.status_code}"


def _try_refresh_token(explicit_token: str | None = None) -> bool:
    refresh_token = explicit_token or st.session_state.get("refresh_token")
    if not refresh_token:
        return False
    try:
        res = requests.post(
            f"{API_BASE_URL}/auth/refresh",
            json={"refresh_token": refresh_token},
            timeout=15,
        )
        if res.status_code != 200:
            return False
        data = res.json()
        st.session_state["access_token"] = data["access_token"]
        st.session_state["user"] = data["user"]
        save_refresh_token(data["refresh_token"])
        return True
    except requests.RequestException:
        return False


def restore_session_from_storage() -> None:
    """Restores session instantly from URL query params on browser reload."""
    if st.session_state.get("user"):
        return

    stored_token = st.query_params.get("rt")
    if not stored_token:
        return

    if not _try_refresh_token(explicit_token=stored_token):
        clear_auth_session()


def api_request(
    method: str,
    endpoint: str,
    payload: dict | None = None,
    params: dict | None = None,
    authenticated: bool = True,
) -> dict | list | None:
    url = f"{API_BASE_URL}/{endpoint.lstrip('/')}"
    headers = {"Content-Type": "application/json"}

    if authenticated:
        token = st.session_state.get("access_token")
        if token:
            headers["Authorization"] = f"Bearer {token}"

    try:
        res = requests.request(
            method=method.upper(),
            url=url,
            json=payload,
            params=params,
            headers=headers,
            timeout=15,
        )
    except requests.RequestException as exc:
        raise ApiError(0, f"Cannot reach server: {exc}")

    if res.status_code == 401 and authenticated and _try_refresh_token():
        headers["Authorization"] = f"Bearer {st.session_state['access_token']}"
        res = requests.request(
            method=method.upper(),
            url=url,
            json=payload,
            params=params,
            headers=headers,
            timeout=15,
        )

    if res.status_code == 204:
        return None

    if not res.ok:
        if res.status_code == 401 and authenticated:
            clear_auth_session()
        raise ApiError(res.status_code, _extract_error(res))

    return res.json()
