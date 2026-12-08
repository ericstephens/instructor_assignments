"""
Allocations router — create with conflict checking, delete.

Business rules enforced here:
  1. No double-booking: instructor cannot be allocated to two EventDates whose
     time windows overlap.
  2. Lead uniqueness: each EventDate may have at most one lead allocation.
  3. ShiftDuration must be 4 or 8 (enforced by Pydantic enum in schemas.py).

Authorization: admins may create/delete any allocation; an instructor only
their own (via the login's linked instructor_id).
"""
from __future__ import annotations

import threading
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.db.config import get_db
from src.db.models import Allocation, EventDate, Instructor, RoleEnum, User
from ..auth import ensure_admin_or_self, get_current_user
from ..notifications import notify_allocation_created, notify_allocation_removed
from ..schemas import AllocationCreate, AllocationResponse

router = APIRouter(prefix="/allocations", tags=["allocations"])


@router.get("", response_model=List[AllocationResponse])
def list_allocations(
    event_date_id: Optional[int] = None,
    instructor_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Allocation)
    if event_date_id is not None:
        q = q.filter(Allocation.event_date_id == event_date_id)
    if instructor_id is not None:
        q = q.filter(Allocation.instructor_id == instructor_id)
    return q.all()


@router.post("", response_model=AllocationResponse, status_code=status.HTTP_201_CREATED)
def create_allocation(
    payload: AllocationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ensure_admin_or_self(current_user, payload.instructor_id)

    # Fetch the target EventDate
    target_ed = db.query(EventDate).filter(EventDate.id == payload.event_date_id).first()
    if not target_ed:
        raise HTTPException(status_code=404, detail="EventDate not found")
    if target_ed.is_cancelled:
        raise HTTPException(status_code=409, detail="Cannot allocate to a cancelled EventDate")

    # Rule 1: No double-booking — check if instructor has any allocation on an
    # EventDate whose time window overlaps target_ed's window.
    # Overlap: existing.start_time < target.end_time AND existing.end_time > target.start_time
    overlapping_event_dates = (
        db.query(EventDate)
        .join(Allocation, Allocation.event_date_id == EventDate.id)
        .filter(
            Allocation.instructor_id == payload.instructor_id,
            EventDate.start_time < target_ed.end_time,
            EventDate.end_time > target_ed.start_time,
            EventDate.id != target_ed.id,  # exclude the same event date (handled by unique constraint)
        )
        .first()
    )
    if overlapping_event_dates:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Instructor {payload.instructor_id} is already allocated to an overlapping "
                f"event date (id={overlapping_event_dates.id})."
            ),
        )

    # Also check if there's already an allocation for this exact event_date + instructor combo
    existing_same = (
        db.query(Allocation)
        .filter(
            Allocation.event_date_id == payload.event_date_id,
            Allocation.instructor_id == payload.instructor_id,
        )
        .first()
    )
    if existing_same:
        raise HTTPException(
            status_code=409,
            detail="Instructor is already allocated to this event date.",
        )

    # Rule 2: Lead uniqueness — only one lead per EventDate
    if payload.role == RoleEnum.LEAD:
        existing_lead = (
            db.query(Allocation)
            .filter(
                Allocation.event_date_id == payload.event_date_id,
                Allocation.role == RoleEnum.LEAD,
            )
            .first()
        )
        if existing_lead:
            raise HTTPException(
                status_code=409,
                detail=f"EventDate {payload.event_date_id} already has a lead instructor assigned.",
            )

    alloc = Allocation(**payload.model_dump())
    db.add(alloc)
    db.commit()
    db.refresh(alloc)

    # Fire-and-forget notification (non-blocking)
    instructor = db.query(Instructor).filter(Instructor.id == alloc.instructor_id).first()
    event_date = db.query(EventDate).filter(EventDate.id == alloc.event_date_id).first()
    if instructor and event_date and event_date.event:
        threading.Thread(
            target=notify_allocation_created,
            args=(
                instructor.email,
                instructor.name,
                event_date.event.title,
                str(event_date.date),
                alloc.role.value,
            ),
            daemon=True,
        ).start()

    return alloc


@router.delete("/{allocation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_allocation(
    allocation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    alloc = db.query(Allocation).filter(Allocation.id == allocation_id).first()
    if not alloc:
        raise HTTPException(status_code=404, detail="Allocation not found")
    ensure_admin_or_self(current_user, alloc.instructor_id)

    # Capture before delete for notification
    instructor = db.query(Instructor).filter(Instructor.id == alloc.instructor_id).first()
    event_date = db.query(EventDate).filter(EventDate.id == alloc.event_date_id).first()

    db.delete(alloc)
    db.commit()

    if instructor and event_date and event_date.event:
        threading.Thread(
            target=notify_allocation_removed,
            args=(
                instructor.email,
                instructor.name,
                event_date.event.title,
                str(event_date.date),
            ),
            daemon=True,
        ).start()
