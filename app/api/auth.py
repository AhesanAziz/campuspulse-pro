from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import CurrentPrincipal, TenantDB
from app.core.db import system_session, tenant_session
from app.core.security import Principal, create_access_token, hash_password, verify_password
from app.models import Role, Tenant, User
from app.schemas import StudentSignup, TenantOut, TenantSignup, Token, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_for(user: User) -> Token:
    return Token(access_token=create_access_token(Principal(user.id, user.tenant_id, user.role)))


@router.post("/tenants", response_model=TenantOut, status_code=status.HTTP_201_CREATED)
async def create_tenant(body: TenantSignup) -> Tenant:
    """Register a new campus (tenant) together with its first admin."""
    try:
        async with system_session() as db:
            tenant = Tenant(slug=body.tenant_slug, name=body.tenant_name)
            db.add(tenant)
            await db.flush()
            db.add(
                User(
                    tenant_id=tenant.id,
                    email=body.admin_email.lower(),
                    full_name=body.admin_name,
                    password_hash=hash_password(body.admin_password),
                    role=Role.admin,
                )
            )
    except IntegrityError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Tenant slug already taken") from exc
    return tenant


@router.post("/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
async def student_signup(body: StudentSignup) -> Token:
    """Students sign up themselves; every other role is created by an admin."""
    async with system_session() as db:
        tenant = await db.scalar(select(Tenant).where(Tenant.slug == body.tenant_slug))
    if tenant is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown campus")
    try:
        async with tenant_session(tenant.id) as db:
            user = User(
                tenant_id=tenant.id,
                email=body.email.lower(),
                full_name=body.full_name,
                password_hash=hash_password(body.password),
                role=Role.student,
            )
            db.add(user)
            await db.flush()
    except IntegrityError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Email already registered") from exc
    return _token_for(user)


async def _authenticate(tenant_slug: str, email: str, password: str) -> User:
    async with system_session() as db:
        user = await db.scalar(
            select(User)
            .join(Tenant, Tenant.id == User.tenant_id)
            .where(Tenant.slug == tenant_slug, User.email == email.lower())
        )
    if user is None or not user.is_active or not verify_password(password, user.password_hash):
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Incorrect campus, email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/token", response_model=Token)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    tenant_slug: Annotated[str, Form()],
) -> Token:
    """OAuth2 password flow. `username` is the email; `tenant_slug` picks the campus."""
    return _token_for(await _authenticate(tenant_slug, form.username, form.password))


@router.get("/me", response_model=UserOut)
async def me(principal: CurrentPrincipal, db: TenantDB) -> User:
    user = await db.get(User, principal.user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    return user
