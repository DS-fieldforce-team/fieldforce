"""Customer use cases."""

from app.domain.exceptions import NotFoundError
from app.repositories.base import Customer, CustomerRepository


class CustomerService:
    def __init__(self, customers: CustomerRepository) -> None:
        self.customers = customers

    async def list_customers(
        self, search: str | None, page: int, page_size: int
    ) -> tuple[list[Customer], int]:
        """Return one page of customers matching the optional search."""
        return await self.customers.list_customers(search, page_size, (page - 1) * page_size)

    async def get_customer(self, customer_id: int) -> Customer:
        """Return a customer and its sites or raise when missing."""
        customer = await self.customers.get_customer(customer_id)
        if customer is None:
            raise NotFoundError("Customer not found.")
        return customer

    async def create_customer(
        self, name: str, contact_name: str, phone: str, email: str
    ) -> Customer:
        """Create a customer."""
        return await self.customers.create_customer(name, contact_name, phone, email)

    async def update_customer(
        self, customer_id: int, name: str, contact_name: str, phone: str, email: str
    ) -> Customer:
        """Update a customer or raise when missing."""
        customer = await self.customers.update_customer(
            customer_id, name, contact_name, phone, email
        )
        if customer is None:
            raise NotFoundError("Customer not found.")
        return customer

    async def delete_customer(self, customer_id: int) -> None:
        """Delete a customer unless any of its sites has a job."""
        if not await self.customers.delete_customer(customer_id):
            raise NotFoundError("Customer not found.")
