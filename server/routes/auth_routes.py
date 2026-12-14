from fastapi import APIRouter, Cookie, Depends, HTTPException, Response, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from helpers.auth_deps import get_current_user
from models.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
)
from services.auth_service import (
    forgot_password,
    get_user_profile,
    login_user,
    logout_user,
    refresh_tokens,
    reset_authenticated_password,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])
bearer_scheme = HTTPBearer()

REFRESH_COOKIE_NAME = "refresh_token"
REFRESH_COOKIE_MAX_AGE = 7 * 24 * 60 * 60  # 7 days


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=REFRESH_COOKIE_MAX_AGE,
        path="/",
    )


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, response: Response):
    token_data = login_user(data)
    _set_refresh_cookie(response, token_data.refresh_token)
    return token_data


@router.post("/refresh", response_model=TokenResponse)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None),
):
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing refresh token cookie.",
        )
    token_data = refresh_tokens(refresh_token)
    _set_refresh_cookie(response, token_data.refresh_token)
    return token_data


@router.post("/logout")
def logout(
    response: Response,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: dict = Depends(get_current_user),
):
    logout_user(credentials.credentials)
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/")
    return {"message": "Logged out successfully."}


@router.get("/profile", response_model=UserResponse)
def profile(current_user: dict = Depends(get_current_user)):
    return get_user_profile(current_user["id"])


@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest,
    response: Response,
    current_user: dict = Depends(get_current_user),
):
    result = reset_authenticated_password(current_user["id"], data)
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/")
    return result


@router.post("/forgot-password")
def forgot_pw(data: ForgotPasswordRequest):
    return forgot_password(data)
