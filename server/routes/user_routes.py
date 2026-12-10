from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from helpers.auth_deps import get_current_user, require_admin
from models.schemas import UserCreateRequest, UserResponse, UserRole, UserUpdateRequest
from services.user_service import (
    create_user_by_admin,
    get_user_by_id,
    list_users,
    set_user_active_status,
    update_user_by_admin,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.post("/", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreateRequest, _: dict = Depends(require_admin)):
    return create_user_by_admin(payload)


@router.get("/", response_model=list[UserResponse])
def get_users(
    role: Optional[UserRole] = Query(None),
    is_active: Optional[bool] = Query(None),
    search: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _: dict = Depends(require_admin),
):
    return list_users(
        role=role, is_active=is_active, search=search, skip=skip, limit=limit
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != UserRole.ADMIN.value and current_user["id"] != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to view this user.",
        )
    return get_user_by_id(user_id)


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    current_admin: dict = Depends(require_admin),
):
    return update_user_by_admin(user_id, payload, current_admin["id"])


@router.patch("/{user_id}/activate", response_model=UserResponse)
def activate_user(user_id: int, current_admin: dict = Depends(require_admin)):
    return set_user_active_status(user_id, True, current_admin["id"])


@router.patch("/{user_id}/deactivate", response_model=UserResponse)
def deactivate_user(user_id: int, current_admin: dict = Depends(require_admin)):
    return set_user_active_status(user_id, False, current_admin["id"])
