from datetime import datetime, timezone
from typing import Iterable
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jose import jwt, JWTError
from sqlmodel import Session, select
from ..db import get_session
from ..core.config import settings
from ..core.errors import http_error
from ..models import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

INTERNAL_READ_ROLES = {
    "ADMIN",
    "ANALYST",
    "CASE",
    "CASE_MANAGER",
    "EXEC",
    "EXECUTIVE",
    "OPS",
    "OPS_MANAGER",
    "REVIEW",
    "REVIEWER",
    "VIEWER",
}

DOCUMENT_VERIFY_ROLES = {"ADMIN", "OPS_MANAGER", "REVIEWER"}

def get_current_user(token: str = Depends(oauth2_scheme), session: Session = Depends(get_session)) -> User:
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_alg],
            options={"verify_exp": False},
        )
        sub = payload.get("sub")
        if not sub:
            raise http_error(401, "unauthorized", "Missing subject.")
        exp = payload.get("exp")
        now_ts = datetime.now(timezone.utc).timestamp()
        if exp is not None:
            try:
                if float(exp) < now_ts:
                    raise http_error(401, "unauthorized", "Token expired.")
            except (TypeError, ValueError):
                raise http_error(401, "unauthorized", "Invalid token expiry.")
    except JWTError:
        raise http_error(401, "unauthorized", "Invalid token.")

    user = session.exec(select(User).where(User.user_key == sub)).first()
    if not user or not user.active:
        raise http_error(401, "unauthorized", "User not found or inactive.")
    return user

def require_roles(allowed: Iterable[str]):
    allowed_set = set(allowed)
    def _dep(user: User = Depends(get_current_user)) -> User:
        role = (user.role or "").upper().strip()
        if role not in allowed_set:
            raise http_error(403, "forbidden", f"Requires role in {sorted(allowed_set)}")
        return user
    return _dep


def require_internal_user(user: User = Depends(get_current_user)) -> User:
    role = (user.role or "").upper().strip()
    if role not in INTERNAL_READ_ROLES:
        raise http_error(403, "forbidden", "Requires internal access role.")
    return user
