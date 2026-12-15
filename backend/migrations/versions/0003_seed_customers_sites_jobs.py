"""Seed demo customers, sites, and jobs for the current business week."""

from datetime import date, datetime, timedelta

from alembic import op
from sqlalchemy import Date, bindparam, text
from sqlalchemy.engine import Connection

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

SEED_PREFIX = "FF50-"
JOB_STATUSES = ("Created", "Assigned", "Started", "Completed", "Failed")
FIELD_STAFF_EMAILS = (
    "usman@fieldforce.test",
    "hira@fieldforce.test",
    "ali@fieldforce.test",
)

CUSTOMERS = (
    {
        "name": f"{SEED_PREFIX}Nishat Textiles",
        "contact_name": "Ahmed Raza",
        "phone": "+92-300-0000001",
        "email": "nishat.demo@fieldforce.test",
    },
    {
        "name": f"{SEED_PREFIX}Packages Limited",
        "contact_name": "Sana Malik",
        "phone": "+92-300-0000002",
        "email": "packages.demo@fieldforce.test",
    },
    {
        "name": f"{SEED_PREFIX}Lahore Pharma",
        "contact_name": "Bilal Ahmed",
        "phone": "+92-300-0000003",
        "email": "pharma.demo@fieldforce.test",
    },
    {
        "name": f"{SEED_PREFIX}Punjab Foods",
        "contact_name": "Hira Khan",
        "phone": "+92-300-0000004",
        "email": "foods.demo@fieldforce.test",
    },
    {
        "name": f"{SEED_PREFIX}Metro Engineering",
        "contact_name": "Usman Ali",
        "phone": "+92-300-0000005",
        "email": "metro.demo@fieldforce.test",
    },
)

SITES = (
    {
        "customer_name": f"{SEED_PREFIX}Nishat Textiles",
        "name": f"{SEED_PREFIX}Nishat Mill 1",
        "address": "32 Industrial Area, Lahore",
        "latitude": 31.4656,
        "longitude": 74.3352,
    },
    {
        "customer_name": f"{SEED_PREFIX}Nishat Textiles",
        "name": f"{SEED_PREFIX}Nishat Mill 2",
        "address": "18 Sundar Industrial Estate, Lahore",
        "latitude": 31.3294,
        "longitude": 74.1851,
    },
    {
        "customer_name": f"{SEED_PREFIX}Packages Limited",
        "name": f"{SEED_PREFIX}Packages Plant",
        "address": "Shahrah-e-Roomi, Lahore",
        "latitude": 31.4531,
        "longitude": 74.3335,
    },
    {
        "customer_name": f"{SEED_PREFIX}Packages Limited",
        "name": f"{SEED_PREFIX}Packages Warehouse",
        "address": "12 Quaid-e-Azam Industrial Estate, Lahore",
        "latitude": 31.4398,
        "longitude": 74.2761,
    },
    {
        "customer_name": f"{SEED_PREFIX}Lahore Pharma",
        "name": f"{SEED_PREFIX}Pharma Lab",
        "address": "14 Ferozepur Road, Lahore",
        "latitude": 31.5122,
        "longitude": 74.3416,
    },
    {
        "customer_name": f"{SEED_PREFIX}Lahore Pharma",
        "name": f"{SEED_PREFIX}Pharma Depot",
        "address": "8 Multan Road, Lahore",
        "latitude": 31.5089,
        "longitude": 74.2847,
    },
    {
        "customer_name": f"{SEED_PREFIX}Punjab Foods",
        "name": f"{SEED_PREFIX}Foods Factory",
        "address": "20 Raiwind Road, Lahore",
        "latitude": 31.4301,
        "longitude": 74.2468,
    },
    {
        "customer_name": f"{SEED_PREFIX}Punjab Foods",
        "name": f"{SEED_PREFIX}Foods Distribution",
        "address": "6 Thokar Niaz Baig, Lahore",
        "latitude": 31.4776,
        "longitude": 74.2432,
    },
    {
        "customer_name": f"{SEED_PREFIX}Metro Engineering",
        "name": f"{SEED_PREFIX}Metro Workshop",
        "address": "25 Kot Lakhpat Industrial Estate, Lahore",
        "latitude": 31.4512,
        "longitude": 74.3492,
    },
    {
        "customer_name": f"{SEED_PREFIX}Metro Engineering",
        "name": f"{SEED_PREFIX}Metro Service Centre",
        "address": "9 Gulberg Main Boulevard, Lahore",
        "latitude": 31.5103,
        "longitude": 74.3436,
    },
)

JOB_TITLES = (
    "Pump pressure inspection",
    "Generator safety check",
    "Cooling system service",
    "Fire alarm test",
    "Electrical panel inspection",
    "Boiler temperature check",
    "Conveyor belt maintenance",
    "Water filter replacement",
    "Emergency lighting test",
    "Compressor oil service",
    "Backup power inspection",
    "Storage tank measurement",
    "Ventilation system check",
    "Production line calibration",
    "Leak detection visit",
    "Safety equipment audit",
    "Network cabinet inspection",
    "Cold room temperature check",
    "Loading bay door repair",
    "Water pump maintenance",
    "Pressure valve inspection",
    "Fire extinguisher service",
    "Packaging machine check",
    "Lighting circuit repair",
    "Air conditioning service",
    "Wastewater system review",
    "Warehouse sensor test",
    "Motor bearing inspection",
    "Emergency generator service",
    "Final site safety review",
)


def _database_today(connection: Connection) -> date:
    value = connection.execute(text("SELECT CURRENT_DATE")).scalar_one()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value)
    raise TypeError(f"Unexpected database date value: {value!r}")


def _insert_customers(connection: Connection) -> None:
    connection.execute(
        text(
            """
            INSERT INTO customers (name, contact_name, phone, email)
            VALUES (:name, :contact_name, :phone, :email)
            """
        ),
        CUSTOMERS,
    )


def _insert_sites(connection: Connection) -> dict[str, int]:
    customers = {
        row["name"]: row["id"]
        for row in connection.execute(
            text("SELECT id, name FROM customers WHERE name LIKE :prefix"),
            {"prefix": f"{SEED_PREFIX}%"},
        ).mappings()
    }
    site_rows = [
        {
            "customer_id": customers[site["customer_name"]],
            "name": site["name"],
            "address": site["address"],
            "latitude": site["latitude"],
            "longitude": site["longitude"],
        }
        for site in SITES
    ]
    connection.execute(
        text(
            """
            INSERT INTO sites (customer_id, name, address, latitude, longitude)
            VALUES (:customer_id, :name, :address, :latitude, :longitude)
            """
        ),
        site_rows,
    )
    return {
        row["name"]: row["id"]
        for row in connection.execute(
            text("SELECT id, name FROM sites WHERE name LIKE :prefix"),
            {"prefix": f"{SEED_PREFIX}%"},
        ).mappings()
    }


def _insert_jobs(connection: Connection, site_ids: dict[str, int], today: date) -> None:
    user_ids = {
        row["email"]: row["id"]
        for row in connection.execute(text("SELECT id, email FROM users")).mappings()
    }
    missing_users = set(FIELD_STAFF_EMAILS) - user_ids.keys()
    if missing_users:
        raise RuntimeError(f"Seed migration requires users from 0002: {sorted(missing_users)}")

    week_start = today - timedelta(days=today.weekday())
    job_rows = []
    for index, job_title in enumerate(JOB_TITLES):
        status = JOB_STATUSES[index % len(JOB_STATUSES)]
        job_date = (
            today
            if index < len(JOB_STATUSES)
            else week_start + timedelta(days=(index - len(JOB_STATUSES)) % 7)
        )
        assigned_email = (
            None if status == "Created" else FIELD_STAFF_EMAILS[index % len(FIELD_STAFF_EMAILS)]
        )
        start_hour = 8 + index % 8
        job_rows.append(
            {
                "title": f"{SEED_PREFIX}{index + 1:02d}: {job_title}",
                "description": f"Demo work order {index + 1:02d} for FieldForce.",
                "site_id": site_ids[SITES[index % len(SITES)]["name"]],
                "job_date": job_date,
                "window_start": f"{start_hour:02d}:00",
                "window_end": f"{start_hour + 1:02d}:00",
                "priority": ("Low", "Normal", "High", "Urgent")[index % 4],
                "assigned_to": user_ids[assigned_email] if assigned_email else None,
                "status": status,
                "failure_reason": "Power supply fault" if status == "Failed" else None,
            }
        )
    job_insert = text(
        """
            INSERT INTO jobs (
                title, description, site_id, job_date, window_start, window_end,
                priority, assigned_to, status, failure_reason
            )
            VALUES (
                :title, :description, :site_id, :job_date, :window_start, :window_end,
                :priority, :assigned_to, :status, :failure_reason
            )
            """
    ).bindparams(bindparam("job_date", type_=Date()))
    connection.execute(job_insert, job_rows)


def upgrade() -> None:
    connection = op.get_bind()
    _insert_customers(connection)
    site_ids = _insert_sites(connection)
    _insert_jobs(connection, site_ids, _database_today(connection))


def downgrade() -> None:
    connection = op.get_bind()
    pattern = f"{SEED_PREFIX}%"
    connection.execute(text("DELETE FROM jobs WHERE title LIKE :pattern"), {"pattern": pattern})
    connection.execute(text("DELETE FROM sites WHERE name LIKE :pattern"), {"pattern": pattern})
    connection.execute(text("DELETE FROM customers WHERE name LIKE :pattern"), {"pattern": pattern})
