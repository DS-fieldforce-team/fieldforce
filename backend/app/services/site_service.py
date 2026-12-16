"""Site use cases."""

from app.domain.enums import Role
from app.domain.exceptions import NotFoundError
from app.repositories.base import CurrentUser, Site, SiteRepository


class SiteService:
    def __init__(self, sites: SiteRepository) -> None:
        self.sites = sites

    async def list_sites(
        self, customer_id: int | None, search: str | None, page: int, page_size: int
    ) -> tuple[list[Site], int]:
        """Return one page of sites matching the optional filters."""
        return await self.sites.list_sites(customer_id, search, page_size, (page - 1) * page_size)

    async def get_site(self, site_id: int, user: CurrentUser) -> Site:
        """Return a site, allowing FieldStaff to see only sites on their jobs."""
        field_staff_id = user.id if user.role == Role.FIELD_STAFF else None
        site = await self.sites.get_site(site_id, field_staff_id)
        if site is None:
            raise NotFoundError("Site not found.")
        return site

    async def create_site(
        self, customer_id: int, name: str, address: str, latitude: float, longitude: float
    ) -> Site:
        """Create a site under an existing customer."""
        site = await self.sites.create_site(customer_id, name, address, latitude, longitude)
        if site is None:
            raise NotFoundError("Customer not found.")
        return site

    async def update_site(
        self,
        site_id: int,
        customer_id: int,
        name: str,
        address: str,
        latitude: float,
        longitude: float,
    ) -> Site:
        """Update a site or raise when it or its customer is missing."""
        site = await self.sites.update_site(
            site_id, customer_id, name, address, latitude, longitude
        )
        if site is None:
            raise NotFoundError("Site or customer not found.")
        return site

    async def delete_site(self, site_id: int) -> None:
        """Delete a site unless it has jobs."""
        deleted = await self.sites.delete_site(site_id)
        if not deleted:
            raise NotFoundError("Site not found.")
