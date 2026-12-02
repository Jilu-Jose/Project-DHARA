from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import audit
from ..db import get_db
from ..deps import current_user
from ..models import User
from ..security import create_token, limiter, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "full_name": u.full_name, "role": u.role}


@router.post("/login")
def login(request: Request, form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    key = f"{request.client.host if request.client else '?'}:{form.username.lower()}"
    if limiter.blocked(key):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many failed attempts; try again later")
    u = db.execute(select(User).where(User.email == form.username.lower())).scalar_one_or_none()
    if not u or not u.active or not verify_password(form.password, u.password_hash):
        limiter.fail(key)
        audit.log(db, form.username.lower(), "auth.login_failed", "user", form.username.lower(), {})
        db.commit()
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    limiter.reset(key)
    audit.log(db, u.email, "auth.login", "user", u.id, {})
    db.commit()
    return {"access_token": create_token(u.id, u.role), "token_type": "bearer", "user": user_out(u)}


@router.get("/me")
def me(u: User = Depends(current_user)):
    return user_out(u)
