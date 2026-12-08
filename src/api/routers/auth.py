"""
Auth router — register, login (token), current user.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from src.db.config import get_db
from src.db.models import Instructor, User, UserRole
from ..auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


# ── Schemas (local — auth-specific, no need to pollute schemas.py) ────────────

class RegisterRequest(BaseModel):
    """Self-registration always creates an instructor. Admins are created
    with `python -m src.api.create_admin`."""
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    is_active: bool
    instructor_id: Optional[int] = None

    model_config = {"from_attributes": True}


class UserLinkRequest(BaseModel):
    instructor_id: Optional[int]


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered")
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=UserRole.INSTRUCTOR,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/token", response_model=TokenResponse)
def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is inactive")
    token = create_access_token({"sub": user.email, "role": user.role.value})
    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/users/{user_id}/instructor", response_model=UserResponse)
def link_user_instructor(
    user_id: int,
    payload: UserLinkRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Admin only: set (or clear, with null) the instructor a login acts as.
    Registration never links automatically because emails are not verified."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.instructor_id is not None:
        if db.get(Instructor, payload.instructor_id) is None:
            raise HTTPException(status_code=404, detail="Instructor not found")
        taken = db.query(User).filter(
            User.instructor_id == payload.instructor_id, User.id != user_id
        ).first()
        if taken:
            raise HTTPException(status_code=409, detail="Instructor already linked to another user")
    user.instructor_id = payload.instructor_id
    db.commit()
    db.refresh(user)
    return user
