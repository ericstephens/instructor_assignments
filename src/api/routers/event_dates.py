"""
EventDates router — CRUD + staffing status.
"""
from __future__ import annotations

import threading
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.db.config import get_db
from src.db.models import Allocation, Event, EventDate, Instructor, RoleEnum, User
from ..auth import get_current_user, require_admin
from ..notifications import notify_event_date_cancelled
from ..schemas import (
    EventDateCreate,
    EventDateResponse,
    EventDateUpdate,
    EventDateWithAllocationsResponse,
    StaffingStatusResponse,
    StudentCountUpdate,
)

router = APIRouter(prefix="/event-dates", tags=["event-dates"])


def _check_student_count(db: Session, event_id: int, registered_students: int) -> None:
    """Reject counts below zero or above the parent Event's max_students."""
    if registered_students < 0:
        raise HTTPException(status_code=422, detail="registered_students cannot be negative")
    event = db.query(Event).filter(Event.id == event_id).first()
    if registered_students > event.max_students:
        raise HTTPException(
            status_code=409,
            detail=(
                f"registered_students ({registered_students}) exceeds "
                f"max_students ({event.max_students}) for this event."
            ),
        )


@router.get("", response_model=List[EventDateResponse])
def list_event_dates(
    event_id: Optional[int] = None,
    date: Optional[datetime] = None,
    instructor_id: Optional[int] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(EventDate)
    if event_id is not None:
        q = q.filter(EventDate.event_id == event_id)
    if date is not None:
        q = q.filter(EventDate.date == date)
    if instructor_id is not None:
        q = q.join(Allocation).filter(Allocation.instructor_id == instructor_id)
    return q.all()


@router.get("/{event_date_id}", response_model=EventDateWithAllocationsResponse)
def get_event_date(
    event_date_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    ed = db.query(EventDate).filter(EventDate.id == event_date_id).first()
    if not ed:
        raise HTTPException(status_code=404, detail="EventDate not found")
    return ed


@router.post("", response_model=EventDateResponse, status_code=status.HTTP_201_CREATED)
def create_event_date(
    payload: EventDateCreate, db: Session = Depends(get_db), _: User = Depends(require_admin)
):
    # Verify event exists
    event = db.query(Event).filter(Event.id == payload.event_id).first()
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    _check_student_count(db, payload.event_id, payload.registered_students)

    ed = EventDate(**payload.model_dump())
    db.add(ed)
    db.commit()
    db.refresh(ed)
    return ed


@router.put("/{event_date_id}", response_model=EventDateResponse)
def update_event_date(
    event_date_id: int,
    payload: EventDateUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    ed = db.query(EventDate).filter(EventDate.id == event_date_id).first()
    if not ed:
        raise HTTPException(status_code=404, detail="EventDate not found")
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("registered_students") is not None:
        _check_student_count(db, ed.event_id, changes["registered_students"])
    for field, value in changes.items():
        setattr(ed, field, value)
    db.commit()
    db.refresh(ed)
    return ed


@router.post("/{event_date_id}/cancel", response_model=EventDateResponse)
def cancel_event_date(event_date_id: int, db: Session = Depends(get_db), _: User = Depends(require_admin)):
    """
    Cancel an EventDate. Sets is_cancelled=True and frees all allocations
    (deletes them so instructors' time is unblocked).
    """
    ed = db.query(EventDate).filter(EventDate.id == event_date_id).first()
    if not ed:
        raise HTTPException(status_code=404, detail="EventDate not found")
    if ed.is_cancelled:
        raise HTTPException(status_code=409, detail="EventDate is already cancelled")

    # Capture allocated instructors before deletion for notifications
    allocations = db.query(Allocation).filter(Allocation.event_date_id == event_date_id).all()
    event = db.query(Event).filter(Event.id == ed.event_id).first()
    notif_targets = []
    for a in allocations:
        instr = db.query(Instructor).filter(Instructor.id == a.instructor_id).first()
        if instr and event:
            notif_targets.append((instr.email, instr.name, event.title, str(ed.date)))

    # Free all allocations so instructors are unblocked
    db.query(Allocation).filter(Allocation.event_date_id == event_date_id).delete()
    ed.is_cancelled = True
    db.commit()
    db.refresh(ed)

    for email, name, title, date_str in notif_targets:
        threading.Thread(
            target=notify_event_date_cancelled,
            args=(email, name, title, date_str),
            daemon=True,
        ).start()

    return ed


@router.get("/{event_date_id}/staffing-status", response_model=StaffingStatusResponse)
def staffing_status(
    event_date_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)
):
    ed = db.query(EventDate).filter(EventDate.id == event_date_id).first()
    if not ed:
        raise HTTPException(status_code=404, detail="EventDate not found")

    event = db.query(Event).filter(Event.id == ed.event_id).first()

    allocations = db.query(Allocation).filter(Allocation.event_date_id == event_date_id).all()

    lead_alloc = next((a for a in allocations if a.role == RoleEnum.LEAD), None)
    primary_count = sum(1 for a in allocations if a.role == RoleEnum.PRIMARY)
    secondary_count = sum(1 for a in allocations if a.role == RoleEnum.SECONDARY)

    return StaffingStatusResponse(
        event_date_id=event_date_id,
        lead_assigned=lead_alloc is not None,
        lead_instructor_id=lead_alloc.instructor_id if lead_alloc else None,
        primary_count=primary_count,
        min_primary_instructors=event.min_primary_instructors,
        primary_met=primary_count >= event.min_primary_instructors,
        secondary_count=secondary_count,
        min_secondary_instructors=event.min_secondary_instructors,
        secondary_met=secondary_count >= event.min_secondary_instructors,
    )


@router.patch("/{event_date_id}/students", response_model=EventDateResponse)
def update_student_count(
    event_date_id: int,
    payload: StudentCountUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """
    Update the number of registered students for an EventDate.
    Enforces max_students capacity from the parent Event.
    """
    ed = db.query(EventDate).filter(EventDate.id == event_date_id).first()
    if not ed:
        raise HTTPException(status_code=404, detail="EventDate not found")
    if ed.is_cancelled:
        raise HTTPException(status_code=409, detail="Cannot update students on a cancelled EventDate")

    _check_student_count(db, ed.event_id, payload.registered_students)

    ed.registered_students = payload.registered_students
    db.commit()
    db.refresh(ed)
    return ed
