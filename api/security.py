from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from config import settings

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("not-a-real-account-password")
ISSUER = "course-catalog-team"


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {"sub": str(user_id), "iss": ISSUER, "iat": now, "exp": now + timedelta(minutes=settings.access_token_minutes)},
        settings.secret_key,
        algorithm="HS256",
    )


def read_access_token(token: str) -> int:
    claims = jwt.decode(
        token,
        settings.secret_key,
        algorithms=["HS256"],
        issuer=ISSUER,
        options={"require": ["sub", "iss", "iat", "exp"]},
    )
    try:
        return int(claims["sub"])
    except (ValueError, TypeError):
        raise jwt.InvalidTokenError("Invalid subject") from None
