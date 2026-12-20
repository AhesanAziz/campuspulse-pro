from collections.abc import AsyncIterator, Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import tenant_session
from app.core.security import Principal, decode_access_token
from app.models import Role

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/token")

# Higher number = more privileges. Each role inherits everything below it.
ROLE_RANK = {Role.student: 0, Role.staff: 1, Role.supervisor: 2, Role.admin: 3}


async def get_principal(token: Annotated[str, Depends(oauth2_scheme)]) -> Principal:
    try:
        return decode_access_token(token)
    except (jwt.PyJWTError, ValueError, KeyError) as exc:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


CurrentPrincipal = Annotated[Principal, Depends(get_principal)]


async def get_db(principal: CurrentPrincipal) -> AsyncIterator[AsyncSession]:
    """A session locked to the caller's tenant by Postgres row-level security."""
    async with tenant_session(principal.tenant_id) as session:
        yield session


TenantDB = Annotated[AsyncSession, Depends(get_db)]


def require_role(minimum: Role) -> Callable[[Principal], Principal]:
    def checker(principal: CurrentPrincipal) -> Principal:
        if ROLE_RANK[principal.role] < ROLE_RANK[minimum]:
            raise HTTPException(status.HTTP_403_FORBIDDEN, f"Requires role {minimum.value}")
        return principal

    return checker


StaffPrincipal = Annotated[Principal, Depends(require_role(Role.staff))]
SupervisorPrincipal = Annotated[Principal, Depends(require_role(Role.supervisor))]
AdminPrincipal = Annotated[Principal, Depends(require_role(Role.admin))]
