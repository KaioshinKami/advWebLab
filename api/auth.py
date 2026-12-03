import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from db import get_db
from models import LoginAttempt, User
from problem import ServiceError
from security import DUMMY_HASH, password_hash, read_access_token

SessionDep = Annotated[Session, Depends(get_db)]
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login", auto_error=False)
log = logging.getLogger("catalog")


def get_optional_user(request: Request, db: SessionDep, token: Annotated[str | None, Depends(oauth2)]) -> User | None:
    if token is None:
        return None
    try:
        user_id = read_access_token(token)
    except jwt.InvalidTokenError:
        raise ServiceError("UNAUTHENTICATED", "Invalid or expired token") from None
    user = db.get(User, user_id)
    if user is None:
        raise ServiceError("UNAUTHENTICATED", "Invalid or expired token")
    request.state.user_id = user.id
    return user


OptionalUser = Annotated[User | None, Depends(get_optional_user)]


def get_current_user(user: OptionalUser) -> User:
    if user is None:
        raise ServiceError("UNAUTHENTICATED")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise ServiceError("FORBIDDEN", "Admin role required")
    return user


AdminUser = Annotated[User, Depends(require_admin)]


def authenticate(db: Session, email: str, password: str) -> User:
    email = email.strip().lower()[:320]
    now = datetime.now(timezone.utc)
    # Lock per address across workers; all SQL values remain bound parameters.
    db.execute(select(func.pg_advisory_xact_lock(func.hashtext(email))))
    db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < now - timedelta(minutes=15)))
    attempts = db.scalars(
        select(LoginAttempt.created_at).where(LoginAttempt.email == email).order_by(LoginAttempt.created_at)
    ).all()
    if len(attempts) >= 5:
        retry = max(1, int((attempts[0] + timedelta(minutes=15) - now).total_seconds()))
        db.commit()
        raise ServiceError("RATE_LIMITED", "Попробуйте войти позднее", {"Retry-After": str(retry)})
    user = db.scalar(select(User).where(User.email == email))
    valid, upgraded = password_hash.verify_and_update(password, user.password_hash if user else DUMMY_HASH)
    if user is None or not valid:
        db.add(LoginAttempt(email=email))
        db.commit()
        log.warning("login_failed email=%r at=%s", email, now.isoformat())
        raise ServiceError("UNAUTHENTICATED", "Incorrect email or password")
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
    if upgraded:
        user.password_hash = upgraded
    db.commit()
    return user
