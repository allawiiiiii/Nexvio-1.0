"""
Koppling till Fortnox via OAuth 2.0 och Fortnox API v3.

Kräver en registrerad integration hos Fortnox och följande i .env:
FORTNOX_CLIENT_ID, FORTNOX_CLIENT_SECRET och FORTNOX_REDIRECT_URI
(adressen till Nexvios sida /import/fortnox). FORTNOX_SCOPES är valfri.
"""

import base64
import hashlib
import os
import time
from datetime import datetime, timedelta
from urllib.parse import urlencode

import httpx
from cryptography.fernet import Fernet, InvalidToken
from dotenv import load_dotenv
from jose import JWTError, jwt
from sqlalchemy.orm import Session

from app.core.security import ALGORITHM, SECRET_KEY
from app.models import FortnoxConnectionDB

load_dotenv()

AUTH_URL = "https://apps.fortnox.se/oauth-v1/auth"
TOKEN_URL = "https://apps.fortnox.se/oauth-v1/token"
API_URL = "https://api.fortnox.se/3/"

DEFAULT_SCOPES = "companyinformation bookkeeping customer invoice supplierinvoice archive"

# Fortnox tillåter ungefär 25 anrop per 5 sekunder
MIN_SECONDS_BETWEEN_CALLS = 0.22
MAX_RETRIES = 5


class FortnoxError(Exception):
    """Fel som ska visas för användaren."""


def settings() -> dict:
    return {
        "client_id": os.getenv("FORTNOX_CLIENT_ID", ""),
        "client_secret": os.getenv("FORTNOX_CLIENT_SECRET", ""),
        "redirect_uri": os.getenv("FORTNOX_REDIRECT_URI", ""),
        "scopes": os.getenv("FORTNOX_SCOPES", DEFAULT_SCOPES),
    }


def is_configured() -> bool:
    config = settings()
    return bool(config["client_id"] and config["client_secret"] and config["redirect_uri"])


# --------- Kryptering av nycklar ---------


def _fernet() -> Fernet:
    key = base64.urlsafe_b64encode(hashlib.sha256(SECRET_KEY.encode()).digest())
    return Fernet(key)


def encrypt(value: str) -> str:
    return _fernet().encrypt(value.encode()).decode()


def decrypt(value: str) -> str:
    try:
        return _fernet().decrypt(value.encode()).decode()
    except InvalidToken as error:
        raise FortnoxError("Fortnox-kopplingen behöver göras om.") from error


# --------- OAuth ---------


def create_state(user_id: int) -> str:
    """Signerat state som binder inloggningen hos Fortnox till rätt användare."""
    return jwt.encode(
        {
            "sub": str(user_id),
            "purpose": "fortnox",
            "exp": datetime.utcnow() + timedelta(minutes=15),
        },
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def verify_state(state: str, user_id: int) -> None:
    try:
        payload = jwt.decode(state, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError as error:
        raise FortnoxError("Inloggningen hos Fortnox tog för lång tid. Försök igen.") from error

    if payload.get("purpose") != "fortnox" or payload.get("sub") != str(user_id):
        raise FortnoxError("Inloggningen hos Fortnox hör inte till ditt konto.")


def authorize_url(user_id: int) -> str:
    config = settings()

    return AUTH_URL + "?" + urlencode(
        {
            "client_id": config["client_id"],
            "redirect_uri": config["redirect_uri"],
            "scope": config["scopes"],
            "state": create_state(user_id),
            "access_type": "offline",
            "response_type": "code",
        }
    )


def _token_request(data: dict, transport: httpx.BaseTransport | None = None) -> dict:
    config = settings()
    credentials = base64.b64encode(
        f"{config['client_id']}:{config['client_secret']}".encode()
    ).decode()

    with httpx.Client(transport=transport, timeout=30) as http:
        response = http.post(
            TOKEN_URL,
            data=data,
            headers={"Authorization": f"Basic {credentials}"},
        )

    if response.status_code != 200:
        raise FortnoxError("Fortnox godkände inte inloggningen. Försök koppla igen.")

    return response.json()


def save_tokens(db: Session, user_id: int, tokens: dict) -> FortnoxConnectionDB:
    connection = (
        db.query(FortnoxConnectionDB).filter(FortnoxConnectionDB.user_id == user_id).first()
    )

    if connection is None:
        connection = FortnoxConnectionDB(user_id=user_id)
        db.add(connection)

    connection.access_token = encrypt(tokens["access_token"])
    connection.refresh_token = encrypt(tokens["refresh_token"])
    connection.expires_at = datetime.utcnow() + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    connection.scope = tokens.get("scope")

    db.commit()
    db.refresh(connection)

    return connection


def connect(db: Session, user_id: int, code: str, state: str, transport=None) -> FortnoxConnectionDB:
    verify_state(state, user_id)

    tokens = _token_request(
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": settings()["redirect_uri"],
        },
        transport,
    )

    return save_tokens(db, user_id, tokens)


# --------- API-klient ---------


class FortnoxClient:
    def __init__(self, db: Session, connection: FortnoxConnectionDB, transport=None):
        self.db = db
        self.connection = connection
        self.transport = transport
        self.http = httpx.Client(base_url=API_URL, transport=transport, timeout=60)
        self.last_call = 0.0

    def close(self):
        self.http.close()

    def _access_token(self) -> str:
        # Förnya en minut innan nyckeln går ut; Fortnox ger då en ny refresh token
        if self.connection.expires_at - timedelta(seconds=60) <= datetime.utcnow():
            tokens = _token_request(
                {
                    "grant_type": "refresh_token",
                    "refresh_token": decrypt(self.connection.refresh_token),
                },
                self.transport,
            )
            self.connection = save_tokens(self.db, self.connection.user_id, tokens)

        return decrypt(self.connection.access_token)

    def _request(self, path: str, params: dict | None = None) -> httpx.Response:
        for attempt in range(MAX_RETRIES):
            wait = MIN_SECONDS_BETWEEN_CALLS - (time.monotonic() - self.last_call)

            if wait > 0:
                time.sleep(wait)

            response = self.http.get(
                path,
                params=params,
                headers={
                    "Authorization": f"Bearer {self._access_token()}",
                    "Accept": "application/json",
                },
            )
            self.last_call = time.monotonic()

            if response.status_code == 429:
                time.sleep(1 + attempt)
                continue

            if response.status_code == 401:
                raise FortnoxError("Fortnox nekade åtkomst. Koppla kontot igen.")

            if response.status_code >= 400:
                raise FortnoxError(f"Fortnox svarade med fel {response.status_code} för {path}.")

            return response

        raise FortnoxError("Fortnox begränsar antalet anrop just nu. Försök igen om en stund.")

    def get(self, path: str, params: dict | None = None) -> dict:
        return self._request(path, params).json()

    def get_bytes(self, path: str, params: dict | None = None) -> tuple[bytes, str]:
        response = self._request(path, params)
        return response.content, response.headers.get("content-type", "")

    def paginate(self, path: str, key: str, params: dict | None = None):
        page = 1

        while True:
            data = self.get(path, {**(params or {}), "page": page, "limit": 500})

            yield from data.get(key, [])

            meta = data.get("MetaInformation", {})

            if page >= int(meta.get("@TotalPages", 1)):
                break

            page += 1
