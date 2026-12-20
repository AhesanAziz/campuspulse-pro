from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.core.config import get_settings
from app.models import Role

_hasher = PasswordHash.recommended()  # argon2id


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _hasher.verify(password, password_hash)


@dataclass(frozen=True)
class Principal:
    user_id: int
    tenant_id: int
    role: Role


def create_access_token(principal: Principal) -> str:
    settings = get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": str(principal.user_id),
        "tid": principal.tenant_id,
        "role": principal.role.value,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expire_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> Principal:
    """Raises jwt.PyJWTError (or ValueError/KeyError) if the token is invalid."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "tid", "role", "exp"]},
    )
    return Principal(
        user_id=int(payload["sub"]), tenant_id=int(payload["tid"]), role=Role(payload["role"])
    )
