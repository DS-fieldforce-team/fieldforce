"""Customer endpoints for administrators and planners."""

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import get_customer_service, require_role, verify_csrf
from app.domain.enums import Role
from app.repositories.base import CurrentUser
from app.schemas.customer import (
    CustomerDetailOut,
    CustomerIn,
    CustomerListOut,
    CustomerOut,
    customer_detail,
)
from app.services.customer_service import CustomerService

router = APIRouter(prefix="/customers", tags=["customers"], dependencies=[Depends(verify_csrf)])
customer_reader = require_role(Role.ADMIN, Role.PLANNER)
ERRORS: dict[int | str, dict[str, str]] = {
    400: {"description": "A field is missing or invalid"},
    401: {"description": "Not logged in"},
    403: {"description": "Administrator or Planner role required"},
    404: {"description": "Customer not found"},
    409: {"description": "Customer has sites with jobs"},
}


@router.get("", summary="List customers", responses=ERRORS)
async def list_customers(
    search: str | None = Query(None, max_length=200),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, alias="pageSize", ge=1, le=100),
    _: CurrentUser = Depends(customer_reader),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerListOut:
    """Return a stable, paginated list of matching customers."""
    customers, total_count = await service.list_customers(search, page, page_size)
    return CustomerListOut(
        items=[CustomerOut.model_validate(customer) for customer in customers],
        page=page,
        page_size=page_size,
        total_count=total_count,
    )


@router.get("/{customer_id}", summary="Get a customer", responses=ERRORS)
async def get_customer(
    customer_id: int,
    _: CurrentUser = Depends(customer_reader),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerDetailOut:
    """Return a customer and its sites."""
    return customer_detail(await service.get_customer(customer_id))


@router.post("", summary="Create a customer", status_code=201, responses=ERRORS)
async def create_customer(
    body: CustomerIn,
    _: CurrentUser = Depends(customer_reader),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerDetailOut:
    """Create a customer."""
    customer = await service.create_customer(body.name, body.contact_name, body.phone, body.email)
    return customer_detail(customer)


@router.put("/{customer_id}", summary="Update a customer", responses=ERRORS)
async def update_customer(
    customer_id: int,
    body: CustomerIn,
    _: CurrentUser = Depends(customer_reader),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerDetailOut:
    """Update a customer's contact details."""
    customer = await service.update_customer(
        customer_id, body.name, body.contact_name, body.phone, body.email
    )
    return customer_detail(customer)


@router.delete(
    "/{customer_id}",
    summary="Delete an unused customer",
    status_code=204,
    responses=ERRORS,
)
async def delete_customer(
    customer_id: int,
    _: CurrentUser = Depends(customer_reader),
    service: CustomerService = Depends(get_customer_service),
) -> Response:
    """Delete the customer unless a site belonging to it has jobs."""
    await service.delete_customer(customer_id)
    return Response(status_code=204)
