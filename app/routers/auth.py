from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from app.config import REGISTRATION_OPEN
from app.database import get_db
from app.services.limits import (
    LOGIN_FAILURES_BY_EMAIL,
    LOGIN_FAILURES_BY_IP,
    SIGNUPS_BY_IP,
    client_ip,
    too_many_attempts,
)
from app.models import UserDB
from app.schemas import PasswordChange, UserCreate, UserResponse
from app.services.usage import usage_for
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
    get_current_user,
)

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.get("/config")
def auth_config():
    return {"registration_open": REGISTRATION_OPEN}


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=201,
)
def register_user(
    user: UserCreate,
    request: Request,
    db: Session = Depends(get_db),
):
    if not REGISTRATION_OPEN:
        raise HTTPException(status_code=403, detail="Registreringen är stängd.")

    ip = client_ip(request)

    if SIGNUPS_BY_IP.is_blocked(ip):
        raise too_many_attempts()

    SIGNUPS_BY_IP.add(ip)

    email = user.email.lower()

    existing = db.query(UserDB).filter(UserDB.email == email).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Det finns redan ett konto med den e-postadressen.",
        )

    new_user = UserDB(
        name=user.name.strip(),
        email=email,
        password_hash=hash_password(user.password),
    )

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return new_user


@router.post("/login")
def login_user(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    email = form_data.username.strip().lower()
    ip = client_ip(request)

    if LOGIN_FAILURES_BY_EMAIL.is_blocked(email) or LOGIN_FAILURES_BY_IP.is_blocked(ip):
        raise too_many_attempts()

    user = db.query(UserDB).filter(UserDB.email == email).first()

    # Samma svar oavsett om kontot finns, så att e-postadresser inte kan testas fram
    if not user or not verify_password(form_data.password, user.password_hash):
        LOGIN_FAILURES_BY_EMAIL.add(email)
        LOGIN_FAILURES_BY_IP.add(ip)

        raise HTTPException(
            status_code=401,
            detail="Fel e-post eller lösenord.",
        )

    LOGIN_FAILURES_BY_EMAIL.clear(email)

    access_token = create_access_token(data={"sub": str(user.id)})

    return {
        "access_token": access_token,
        "token_type": "bearer",
    }


@router.get("/me", response_model=UserResponse)
def get_me(current_user: UserDB = Depends(get_current_user)):
    return current_user


@router.post("/change-password")
def change_password(
    request: PasswordChange,
    http_request: Request,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
):
    key = client_ip(http_request)

    if LOGIN_FAILURES_BY_IP.is_blocked(key):
        raise too_many_attempts()

    if not verify_password(request.current_password, current_user.password_hash):
        LOGIN_FAILURES_BY_IP.add(key)
        raise HTTPException(status_code=400, detail="Det nuvarande lösenordet stämmer inte.")

    current_user.password_hash = hash_password(request.new_password)
    db.commit()

    return {"message": "Lösenordet är bytt."}


@router.get("/usage")
def get_usage(current_user: UserDB = Depends(get_current_user)):
    return usage_for(current_user.id)
