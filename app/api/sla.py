from fastapi import APIRouter, status
from sqlalchemy import select

from app.api.deps import AdminPrincipal, StaffPrincipal, TenantDB
from app.models import SlaPolicy
from app.schemas import SlaPolicyIn, SlaPolicyOut
from app.services.sla import DEFAULT_MINUTES

router = APIRouter(prefix="/sla-policies", tags=["sla"])


@router.get("", response_model=list[SlaPolicyOut])
async def list_policies(_: StaffPrincipal, db: TenantDB):
    return list(await db.scalars(select(SlaPolicy).order_by(SlaPolicy.id)))


@router.get("/defaults")
async def defaults(_: StaffPrincipal) -> dict[str, int]:
    return {u.value: m for u, m in DEFAULT_MINUTES.items()}


@router.put("", response_model=SlaPolicyOut, status_code=status.HTTP_200_OK)
async def upsert_policy(body: SlaPolicyIn, principal: AdminPrincipal, db: TenantDB):
    """Create or replace the deadline for an urgency (optionally one category)."""
    query = select(SlaPolicy).where(SlaPolicy.urgency == body.urgency)
    query = query.where(
        SlaPolicy.category.is_(None)
        if body.category is None
        else SlaPolicy.category == body.category
    )
    policy = await db.scalar(query)
    if policy is None:
        policy = SlaPolicy(tenant_id=principal.tenant_id, **body.model_dump())
        db.add(policy)
    else:
        policy.resolve_minutes = body.resolve_minutes
    await db.flush()
    return policy
