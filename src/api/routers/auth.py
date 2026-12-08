"""
Auth router — register, login (token), current user.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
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
    """Self-registration always creates an unverified instructor. Admins are
    created with `python -m src.api.create_admin`."""
    email: EmailStr
    password: str = Field(min_length=8)


class MessageResponse(BaseModel):
    detail: str


# Same answer whether or not the email matched, so /register cannot be used
# to discover which addresses exist.
REGISTER_ACK = (
    "If this email belongs to an instructor, an account request has been "
    "sent to an administrator for approval."
)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    id: int
    email: str
    role: UserRole
    is_active: bool
    is_verified: bool
    instructor_id: Optional[int] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class UserLinkRequest(BaseModel):
    instructor_id: Optional[int]


# ── Endpoints ─────────────────────────────────────────────────────────────────

def _find_by_email(db: Session, model, email: str):
    return db.query(model).filter(func.lower(model.email) == email.lower()).first()


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_202_ACCEPTED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    """Request an account. Only emails of existing instructors get one, and it
    stays unverified until an admin approves it."""
    hashed = hash_password(payload.password)  # always hash: keeps timing uniform
    instructor = _find_by_email(db, Instructor, payload.email)
    if instructor is not None and _find_by_email(db, User, payload.email) is None:
        db.add(User(email=instructor.email, hashed_password=hashed, role=UserRole.INSTRUCTOR))
        db.commit()
    return MessageResponse(detail=REGISTER_ACK)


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
    if not user.is_verified:
        raise HTTPException(status_code=403, detail="Account is pending administrator approval")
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


@router.get("/users", response_model=List[UserResponse])
def list_users(
    pending: Optional[bool] = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    """Admin only. pending=true lists accounts awaiting approval."""
    q = db.query(User)
    if pending is not None:
        q = q.filter(User.is_verified.is_(not pending))
    return q.order_by(User.created_at).all()


@router.post("/users/{user_id}/verify", response_model=UserResponse)
def verify_user(user_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """Admin only: approve an account and link it to the instructor with the
    same email, if it is not linked already."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_verified = True
    if user.instructor_id is None:
        instructor = _find_by_email(db, Instructor, user.email)
        if instructor is not None and not db.query(User).filter(
            User.instructor_id == instructor.id
        ).first():
            user.instructor_id = instructor.id
    db.commit()
    db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def reject_user(user_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """Admin only: reject (delete) an account request. Verified accounts are
    not deleted here; deactivate them instead."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    if user.is_verified:
        raise HTTPException(status_code=409, detail="Only pending accounts can be rejected")
    db.delete(user)
    db.commit()
