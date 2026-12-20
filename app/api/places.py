from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.deps import AdminPrincipal, CurrentPrincipal, TenantDB
from app.models import Building, Location
from app.schemas import BuildingCreate, BuildingOut, LocationCreate, LocationOut
from app.services import qr

router = APIRouter(tags=["places"])


@router.post("/buildings", response_model=BuildingOut, status_code=status.HTTP_201_CREATED)
async def create_building(body: BuildingCreate, principal: AdminPrincipal, db: TenantDB):
    building = Building(tenant_id=principal.tenant_id, code=body.code, name=body.name)
    db.add(building)
    try:
        await db.flush()
    except IntegrityError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, "Building code already used") from exc
    return building


@router.get("/buildings", response_model=list[BuildingOut])
async def list_buildings(_: CurrentPrincipal, db: TenantDB):
    return list(await db.scalars(select(Building).order_by(Building.code)))


@router.post(
    "/buildings/{building_id}/locations",
    response_model=LocationOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_location(
    building_id: int, body: LocationCreate, principal: AdminPrincipal, db: TenantDB
):
    if await db.get(Building, building_id) is None:  # RLS hides other tenants' buildings
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Building not found")
    location = Location(
        tenant_id=principal.tenant_id, building_id=building_id, name=body.name, floor=body.floor
    )
    db.add(location)
    await db.flush()
    return location


@router.get("/buildings/{building_id}/locations", response_model=list[LocationOut])
async def list_locations(building_id: int, _: CurrentPrincipal, db: TenantDB):
    query = select(Location).where(Location.building_id == building_id).order_by(Location.id)
    return list(await db.scalars(query))


@router.get("/locations/{location_id}/qr", responses={200: {"content": {"image/png": {}}}})
async def location_qr(location_id: int, _: AdminPrincipal, db: TenantDB, fmt: str = "png"):
    """Printable QR code that opens the report form for this exact spot."""
    location = await db.get(Location, location_id)
    if location is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Location not found")
    if fmt == "svg":
        return Response(qr.qr_svg(location.qr_token), media_type="image/svg+xml")
    return Response(qr.qr_png(location.qr_token), media_type="image/png")
