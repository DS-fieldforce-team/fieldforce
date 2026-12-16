"""Hand-written SQL repository for customers."""

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.domain.exceptions import InUseError
from app.repositories.base import Customer, CustomerSite

LIST_CUSTOMERS = text("""
    SELECT id, name, contact_name, phone, email
    FROM customers
    WHERE :search IS NULL
       OR name LIKE :search
       OR contact_name LIKE :search
       OR email LIKE :search
       OR phone LIKE :search
    ORDER BY name, id
    LIMIT :limit OFFSET :offset
""")

COUNT_CUSTOMERS = text("""
    SELECT COUNT(*)
    FROM customers
    WHERE :search IS NULL
       OR name LIKE :search
       OR contact_name LIKE :search
       OR email LIKE :search
       OR phone LIKE :search
""")

GET_CUSTOMER = text("""
    SELECT id, name, contact_name, phone, email
    FROM customers
    WHERE id = :customer_id
""")

GET_CUSTOMER_SITES = text("""
    SELECT id, name, address, latitude, longitude
    FROM sites
    WHERE customer_id = :customer_id
    ORDER BY name, id
""")

CREATE_CUSTOMER = text("""
    INSERT INTO customers (name, contact_name, phone, email)
    VALUES (:name, :contact_name, :phone, :email)
""")

UPDATE_CUSTOMER = text("""
    UPDATE customers
    SET name = :name, contact_name = :contact_name, phone = :phone, email = :email
    WHERE id = :customer_id
""")

LOCK_CUSTOMER = text("""
    SELECT id
    FROM customers
    WHERE id = :customer_id
    FOR UPDATE
""")

CUSTOMER_HAS_JOBS = text("""
    SELECT EXISTS (
        SELECT 1
        FROM sites s
        JOIN jobs j ON j.site_id = s.id
        WHERE s.customer_id = :customer_id
    )
""")

DELETE_CUSTOMER_SITES = text("""
    DELETE FROM sites
    WHERE customer_id = :customer_id
""")

DELETE_CUSTOMER = text("""
    DELETE FROM customers
    WHERE id = :customer_id
""")


class SqlCustomerRepository:
    """CustomerRepository backed by MySQL."""

    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_customers(
        self, search: str | None, limit: int, offset: int
    ) -> tuple[list[Customer], int]:
        """Return a stable page of customers and the total matching count."""
        pattern = f"%{search.strip()}%" if search and search.strip() else None
        params = {"search": pattern}
        count = await self.conn.execute(COUNT_CUSTOMERS, params)
        total_count = int(count.scalar_one())
        result = await self.conn.execute(
            LIST_CUSTOMERS, {**params, "limit": limit, "offset": offset}
        )
        customers = [Customer.model_validate(dict(row)) for row in result.mappings()]
        return customers, total_count

    async def get_customer(self, customer_id: int) -> Customer | None:
        """Return a customer and its sites, or None."""
        result = await self.conn.execute(GET_CUSTOMER, {"customer_id": customer_id})
        row = result.mappings().first()
        if row is None:
            return None
        customer = dict(row)
        sites = await self.conn.execute(GET_CUSTOMER_SITES, {"customer_id": customer_id})
        customer["sites"] = [CustomerSite.model_validate(dict(site)) for site in sites.mappings()]
        return Customer.model_validate(customer)

    async def create_customer(
        self, name: str, contact_name: str, phone: str, email: str
    ) -> Customer:
        """Create a customer and return its detail."""
        result = await self.conn.execute(
            CREATE_CUSTOMER,
            {
                "name": name,
                "contact_name": contact_name,
                "phone": phone,
                "email": email,
            },
        )
        customer_id = result.lastrowid
        if customer_id is None:
            await self.conn.rollback()
            raise RuntimeError("The database did not return the new customer ID.")
        await self.conn.commit()
        customer = await self.get_customer(customer_id)
        if customer is None:
            raise RuntimeError("The created customer could not be loaded.")
        return customer

    async def update_customer(
        self, customer_id: int, name: str, contact_name: str, phone: str, email: str
    ) -> Customer | None:
        """Update a customer and return its detail."""
        await self.conn.execute(
            UPDATE_CUSTOMER,
            {
                "customer_id": customer_id,
                "name": name,
                "contact_name": contact_name,
                "phone": phone,
                "email": email,
            },
        )
        customer = await self.get_customer(customer_id)
        if customer is None:
            await self.conn.rollback()
            return None
        await self.conn.commit()
        return customer

    async def delete_customer(self, customer_id: int) -> bool:
        """Delete a customer unless a site belonging to it has jobs."""
        try:
            customer = await self.conn.execute(LOCK_CUSTOMER, {"customer_id": customer_id})
            if customer.first() is None:
                await self.conn.rollback()
                return False
            has_jobs = await self.conn.execute(CUSTOMER_HAS_JOBS, {"customer_id": customer_id})
            if has_jobs.scalar_one():
                await self.conn.rollback()
                raise InUseError("Customer has sites with jobs and cannot be deleted.")
            await self.conn.execute(DELETE_CUSTOMER_SITES, {"customer_id": customer_id})
            await self.conn.execute(DELETE_CUSTOMER, {"customer_id": customer_id})
            await self.conn.commit()
        except IntegrityError as error:
            await self.conn.rollback()
            if _is_site_in_use(error):
                raise InUseError("Customer has sites with jobs and cannot be deleted.") from error
            raise
        return True


def _is_site_in_use(error: IntegrityError) -> bool:
    """Recognize a concurrent job insert that prevents deleting one of the customer's sites."""
    code = getattr(error.orig, "args", (None,))[0]
    return code == 1451
