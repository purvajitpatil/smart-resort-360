"""Admin / system endpoints (ADMIN-only). Useful for RBAC demos and resetting."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.database import get_db
from app.models import POI, Department, Room, ServiceRequest, Staff, Stay, User
from app.models.auth import User as AuthUser
from app.schemas.auth import CreateUserIn, UserOut
from app.services import auth_service
from app.utils.responses import ApiError, ok

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", summary="List users (admin only)")
def list_users(db: Session = Depends(get_db), _: AuthUser = Depends(require_admin)) -> dict:
    users = [
        {"id": u.id, "email": u.email, "role": u.role, "active": u.is_active} for u in db.query(User).all()
    ]
    return ok(users, {"count": len(users)})


@router.post("/users", summary="Create an account with any role (admin only)")
def create_user(
    payload: CreateUserIn, db: Session = Depends(get_db), _: AuthUser = Depends(require_admin)
) -> dict:
    department = db.get(Department, payload.department_id) if payload.department_id else None
    if payload.department_id and department is None:
        raise ApiError(404, "DEPARTMENT_NOT_FOUND", "No such department.")
    user = auth_service.create_user(db, payload.email, payload.password, payload.full_name, payload.role)
    if department:  # the duty profile that lets staff take requests
        db.add(Staff(user_id=user.id, hotel_id=department.hotel_id, department_id=department.id))
        db.commit()
    return ok(UserOut.model_validate(user))


@router.get("/stats", summary="Demo statistics (admin only)")
def stats(db: Session = Depends(get_db), _: AuthUser = Depends(require_admin)) -> dict:
    return ok(
        {
            "users": db.query(User).count(),
            "rooms": db.query(Room).count(),
            "active_stays": db.query(Stay).filter(Stay.status == "ACTIVE").count(),
            "service_requests": db.query(ServiceRequest).count(),
            "pois": db.query(POI).count(),
        }
    )
