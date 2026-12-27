from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import extract_raw_token, get_current_user
from app.core.config import get_settings
from app.core.rate_limit import auth_rate_limiter
from app.core.security import create_access_token, decode_access_token, verify_password
from app.db.models import TokenBlocklist, User
from app.db.postgres import get_db
from app.schemas.auth import LoginRequest, LoginResponse, UserOut

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=LoginResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    auth_rate_limiter.check(request)
    settings = get_settings()

    user = db.query(User).filter(User.email == payload.email.lower().strip()).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user.active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is deactivated.",
        )

    token, _jti, expires_at = create_access_token(
        subject=str(user.id),
        email=user.email,
        role=user.role,
    )

    response.set_cookie(
        key=settings.COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
        max_age=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )

    return LoginResponse(
        user=UserOut.model_validate(user),
        expires_in_minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    )


@router.post("/logout")
def logout(
    response: Response,
    token: str = Depends(extract_raw_token),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    try:
        payload = decode_access_token(token)
        jti = payload.get("jti")
        exp = payload.get("exp")
        if jti:
            existing = db.query(TokenBlocklist).filter(TokenBlocklist.jti == jti).first()
            if existing is None:
                exp_dt = (
                    datetime.fromtimestamp(exp, tz=timezone.utc)
                    if exp
                    else datetime.now(timezone.utc)
                )
                db.add(TokenBlocklist(jti=jti, expires_at=exp_dt))
                db.commit()
    except Exception:
        pass

    response.delete_cookie(
        key=settings.COOKIE_NAME,
        path="/",
        secure=settings.effective_cookie_secure,
        samesite=settings.effective_cookie_samesite,
    )
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return UserOut.model_validate(current_user)

