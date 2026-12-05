from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, get_current_admin, verify_password
from app.models.models import AdminUser
from app.schemas.schemas import LoginRequest, TokenResponse
from app.services.audit import log_audit

router = APIRouter(prefix="/api/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    admin = db.query(AdminUser).filter(AdminUser.username == payload.username).first()
    if not admin or not verify_password(payload.password, admin.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password")
    if not admin.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin account is inactive")

    token = create_access_token({"sub": admin.username, "role": admin.role})
    log_audit(db, "LOGIN", "AdminUser", admin.id, {"username": admin.username}, admin.id, admin.username)
    db.commit()
    return TokenResponse(
        access_token=token,
        admin={"id": admin.id, "username": admin.username, "full_name": admin.full_name, "role": admin.role},
    )


@router.get("/me")
def me(admin: AdminUser = Depends(get_current_admin)):
    return {
        "id": admin.id,
        "username": admin.username,
        "full_name": admin.full_name,
        "email": admin.email,
        "role": admin.role,
    }
