from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from ..db import get_session
from ..models import User
from ..schemas import LoginRequest, TokenResponse, MeResponse
from ..core.security import verify_password, create_access_token
from ..core.errors import http_error
from ..services.authz import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.username == payload.username)).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise http_error(401, "invalid_credentials", "Username or password incorrect.")
    token = create_access_token(subject=user.user_key, role=user.role, org=user.org)
    return TokenResponse(access_token=token, role=user.role, org=user.org)

@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user)):
    return MeResponse(user_key=user.user_key, display_name=user.display_name, role=user.role, org=user.org)
