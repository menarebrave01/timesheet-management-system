from fastapi import APIRouter, Depends
from helpers.auth_deps import get_current_user
from models.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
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


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest):
    return login_user(payload)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest):
    return refresh_tokens(payload)


@router.post("/forgot-password")
def forgot_pw(payload: ForgotPasswordRequest):
    return forgot_password(payload)


@router.post("/logout")
def logout(current_user: dict = Depends(get_current_user)):
    return logout_user(current_user["current_access_token"])


@router.get("/profile", response_model=UserResponse)
def profile(current_user: dict = Depends(get_current_user)):
    return get_user_profile(current_user["id"])


@router.post("/reset-password")
def reset_pw(
    payload: ResetPasswordRequest, current_user: dict = Depends(get_current_user)
):
    return reset_authenticated_password(current_user["id"], payload)
