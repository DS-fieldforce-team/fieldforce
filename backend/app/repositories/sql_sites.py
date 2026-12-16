"""Hand-written SQL repository for sites."""

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.exceptions import InUseError
from app.repositories.base import Site

LIST_SITES = text("""
    SELECT id, customer_id, name, address, latitude, longitude
    FROM sites
    WHERE (:customer_id IS NULL OR customer_id = :customer_id)
      AND (:search IS NULL OR name LIKE :search OR address LIKE :search)
    ORDER BY name, id
    LIMIT :limit OFFSET :offset
""")

COUNT_SITES = text("""
    SELECT COUNT(*)
    FROM sites
    WHERE (:customer_id IS NULL OR customer_id = :customer_id)
      AND (:search IS NULL OR name LIKE :search OR address LIKE :search)
""")

GET_SITE = text("""
    SELECT id, customer_id, name, address, latitude, longitude
    FROM sites
    WHERE id = :site_id
""")

GET_SITE_FOR_FIELD_STAFF = text("""
    SELECT s.id, s.customer_id, s.name, s.address, s.latitude, s.longitude
    FROM sites s
    WHERE s.id = :site_id
      AND EXISTS (
          SELECT 1
          FROM jobs j
          WHERE j.site_id = s.id AND j.assigned_to = :field_staff_id
      )
""")

LOCK_CUSTOMER = text("""
    SELECT id
    FROM customers
    WHERE id = :customer_id
    FOR UPDATE
""")

LOCK_SITE = text("""
    SELECT id
    FROM sites
    WHERE id = :site_id
    FOR UPDATE
""")

CREATE_SITE = text("""
    INSERT INTO sites (customer_id, name, address, latitude, longitude)
    VALUES (:customer_id, :name, :address, :latitude, :longitude)
""")

UPDATE_SITE = text("""
    UPDATE sites
    SET customer_id = :customer_id,
        name = :name,
        address = :address,
        latitude = :latitude,
        longitude = :longitude
    WHERE id = :site_id
""")

SITE_HAS_JOBS = text("""
    SELECT EXISTS (
        SELECT 1
        FROM jobs
        WHERE site_id = :site_id
    )
""")

DELETE_SITE = text("""
    DELETE FROM sites
    WHERE id = :site_id
""")


class SqlSiteRepository:
    """SiteRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_sites(
        self, customer_id: int | None, search: str | None, limit: int, offset: int
    ) -> tuple[list[Site], int]:
        """Return a stable page of matching sites and the total matching count."""
        pattern = f"%{search.strip()}%" if search and search.strip() else None
        params = {"customer_id": customer_id, "search": pattern}
        count = await self.conn.execute(COUNT_SITES, params)
        total_count = int(count.scalar_one())
        result = await self.conn.execute(LIST_SITES, {**params, "limit": limit, "offset": offset})
        sites = [Site.model_validate(dict(row)) for row in result.mappings()]
        return sites, total_count

    async def get_site(self, site_id: int, field_staff_id: int | None) -> Site | None:
        """Return a site, optionally requiring one of the caller's jobs."""
        if field_staff_id is None:
            result = await self.conn.execute(GET_SITE, {"site_id": site_id})
        else:
            result = await self.conn.execute(
                GET_SITE_FOR_FIELD_STAFF,
                {"site_id": site_id, "field_staff_id": field_staff_id},
            )
        row = result.mappings().first()
        return Site.model_validate(dict(row)) if row is not None else None

    async def create_site(
        self, customer_id: int, name: str, address: str, latitude: float, longitude: float
    ) -> Site | None:
        """Create a site while preventing its customer from being concurrently deleted."""
        customer = await self.conn.execute(LOCK_CUSTOMER, {"customer_id": customer_id})
        if customer.first() is None:
            await self.conn.rollback()
            return None
        result = await self.conn.execute(
            CREATE_SITE,
            {
                "customer_id": customer_id,
                "name": name,
                "address": address,
                "latitude": latitude,
                "longitude": longitude,
            },
        )
        site_id = result.lastrowid
        if site_id is None:
            await self.conn.rollback()
            raise RuntimeError("The database did not return the new site ID.")
        await self.conn.commit()
        site = await self.get_site(site_id, None)
        if site is None:
            raise RuntimeError("The created site could not be loaded.")
        return site

    async def update_site(
        self,
        site_id: int,
        customer_id: int,
        name: str,
        address: str,
        latitude: float,
        longitude: float,
    ) -> Site | None:
        """Update a site after locking its customer and the site."""
        customer = await self.conn.execute(LOCK_CUSTOMER, {"customer_id": customer_id})
        if customer.first() is None:
            await self.conn.rollback()
            return None
        existing = await self.conn.execute(LOCK_SITE, {"site_id": site_id})
        if existing.first() is None:
            await self.conn.rollback()
            return None
        await self.conn.execute(
            UPDATE_SITE,
            {
                "site_id": site_id,
                "customer_id": customer_id,
                "name": name,
                "address": address,
                "latitude": latitude,
                "longitude": longitude,
            },
        )
        await self.conn.commit()
        site = await self.get_site(site_id, None)
        if site is None:
            raise RuntimeError("The updated site could not be loaded.")
        return site

    async def delete_site(self, site_id: int) -> bool:
        """Delete a site unless a job refers to it."""
        try:
            site = await self.conn.execute(LOCK_SITE, {"site_id": site_id})
            if site.first() is None:
                await self.conn.rollback()
                return False
            has_jobs = await self.conn.execute(SITE_HAS_JOBS, {"site_id": site_id})
            if has_jobs.scalar_one():
                await self.conn.rollback()
                raise InUseError("Site has jobs and cannot be deleted.")
            await self.conn.execute(DELETE_SITE, {"site_id": site_id})
            await self.conn.commit()
        except IntegrityError as error:
            await self.conn.rollback()
            if _is_site_in_use(error):
                raise InUseError("Site has jobs and cannot be deleted.") from error
            raise
        return True


def _is_site_in_use(error: IntegrityError) -> bool:
    """Recognize a concurrent job insert that prevents deleting this site."""
    code = getattr(error.orig, "args", (None,))[0]
    return code == 1451
