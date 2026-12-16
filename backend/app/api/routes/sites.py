"""Site endpoints for administrators, planners, and assigned field staff."""

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_site_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.site import SiteIn, SiteListOut, SiteOut, site_out
from app.services.site_service import SiteService

router = APIRouter(prefix="/sites", tags=["sites"], dependencies=[Depends(verify_csrf)])
site_reader = require_role(Role.ADMIN, Role.PLANNER, Role.FIELD_STAFF)
site_planner = require_role(Role.ADMIN, Role.PLANNER)
ERRORS: dict[int | str, dict[str, str]] = {
    400: {"description": "A field is missing or invalid"},
    401: {"description": "Not logged in"},
    403: {"description": "The caller is not allowed to perform this operation"},
    404: {"description": "Site or customer not found"},
    409: {"description": "Site has jobs"},
}


@router.get("", summary="List sites", responses=ERRORS)
async def list_sites(
    customer_id: int | None = Query(None, alias="customerId", gt=0),
    search: str | None = Query(None, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    _: CurrentUser = Depends(site_planner),
    service: SiteService = Depends(get_site_service),
) -> SiteListOut:
    """Return a stable, paginated list of sites."""
    sites, total_count = await service.list_sites(customer_id, search, page, page_size)
    return SiteListOut(
        items=[site_out(site) for site in sites],
        page=page,
        page_size=page_size,
        total_count=total_count,
    )


@router.get("/{site_id}", summary="Get a site", responses=ERRORS)
async def get_site(
    site_id: int,
    user: CurrentUser = Depends(site_reader),
    service: SiteService = Depends(get_site_service),
) -> SiteOut:
    """Return a site; FieldStaff can only read a site on one of their jobs."""
    return site_out(await service.get_site(site_id, user))


@router.post("", summary="Create a site", status_code=201, responses=ERRORS)
async def create_site(
    body: SiteIn,
    _: CurrentUser = Depends(site_planner),
    service: SiteService = Depends(get_site_service),
) -> SiteOut:
    """Create a site for a customer."""
    site = await service.create_site(
        body.customer_id, body.name, body.address, body.latitude, body.longitude
    )
    return site_out(site)


@router.put("/{site_id}", summary="Update a site", responses=ERRORS)
async def update_site(
    site_id: int,
    body: SiteIn,
    _: CurrentUser = Depends(site_planner),
    service: SiteService = Depends(get_site_service),
) -> SiteOut:
    """Update a site's details."""
    site = await service.update_site(
        site_id, body.customer_id, body.name, body.address, body.latitude, body.longitude
    )
    return site_out(site)


@router.delete(
    "/{site_id}",
    summary="Delete an unused site",
    status_code=204,
    responses=ERRORS,
)
async def delete_site(
    site_id: int,
    _: CurrentUser = Depends(site_planner),
    service: SiteService = Depends(get_site_service),
) -> Response:
    """Delete the site unless it has jobs."""
    await service.delete_site(site_id)
    return Response(status_code=204)
