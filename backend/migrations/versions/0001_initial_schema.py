"""Initial schema: every table in specification §5.1."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

TABLES = [
    """
    CREATE TABLE users (
        id            INT AUTO_INCREMENT PRIMARY KEY,
        full_name     VARCHAR(120) NOT NULL,
        email         VARCHAR(254) NOT NULL UNIQUE,
        password_hash VARCHAR(100) NOT NULL,
        role          ENUM('Admin','Planner','FieldStaff') NOT NULL,
        is_active     BOOLEAN NOT NULL DEFAULT TRUE,
        token_version INT NOT NULL DEFAULT 0,
        created_at    DATETIME NOT NULL DEFAULT (UTC_TIMESTAMP())
    )
    """,
    """
    CREATE TABLE customers (
        id           INT AUTO_INCREMENT PRIMARY KEY,
        name         VARCHAR(160) NOT NULL,
        contact_name VARCHAR(120) NOT NULL,
        phone        VARCHAR(30) NOT NULL,
        email        VARCHAR(254) NOT NULL
    )
    """,
    """
    CREATE TABLE sites (
        id          INT AUTO_INCREMENT PRIMARY KEY,
        customer_id INT NOT NULL,
        name        VARCHAR(160) NOT NULL,
        address     VARCHAR(255) NOT NULL,
        latitude    DECIMAL(9,6) NOT NULL,
        longitude   DECIMAL(9,6) NOT NULL,
        FOREIGN KEY (customer_id) REFERENCES customers (id)
    )
    """,
    """
    CREATE TABLE jobs (
        id             INT AUTO_INCREMENT PRIMARY KEY,
        title          VARCHAR(160) NOT NULL,
        description    TEXT NOT NULL,
        site_id        INT NOT NULL,
        job_date       DATE NOT NULL,
        window_start   TIME NOT NULL,
        window_end     TIME NOT NULL,
        priority       ENUM('Low','Normal','High','Urgent') NOT NULL DEFAULT 'Normal',
        assigned_to    INT NULL,
        status         ENUM('Created','Assigned','Started','Completed','Failed')
                       NOT NULL DEFAULT 'Created',
        failure_reason VARCHAR(500) NULL,
        version        INT NOT NULL DEFAULT 1,
        FOREIGN KEY (site_id) REFERENCES sites (id),
        FOREIGN KEY (assigned_to) REFERENCES users (id),
        CHECK (window_end > window_start),
        INDEX ix_jobs_date_assignee (job_date, assigned_to),
        INDEX ix_jobs_status (status)
    )
    """,
    """
    CREATE TABLE job_status_history (
        id         BIGINT AUTO_INCREMENT PRIMARY KEY,
        job_id     INT NOT NULL,
        old_status ENUM('Created','Assigned','Started','Completed','Failed') NULL,
        new_status ENUM('Created','Assigned','Started','Completed','Failed') NOT NULL,
        changed_by INT NOT NULL,
        changed_at DATETIME NOT NULL DEFAULT (UTC_TIMESTAMP()),
        note       VARCHAR(500) NULL,
        FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE CASCADE,
        FOREIGN KEY (changed_by) REFERENCES users (id),
        INDEX ix_history_job (job_id)
    )
    """,
    """
    CREATE TABLE job_reports (
        id                INT AUTO_INCREMENT PRIMARY KEY,
        job_id            INT NOT NULL UNIQUE,
        notes             TEXT NOT NULL,
        signature_path    VARCHAR(255) NOT NULL,
        client_request_id VARCHAR(36) NOT NULL UNIQUE,
        submitted_at      DATETIME NOT NULL DEFAULT (UTC_TIMESTAMP()),
        FOREIGN KEY (job_id) REFERENCES jobs (id)
    )
    """,
    """
    CREATE TABLE job_report_photos (
        id        INT AUTO_INCREMENT PRIMARY KEY,
        report_id INT NOT NULL,
        file_path VARCHAR(255) NOT NULL,
        FOREIGN KEY (report_id) REFERENCES job_reports (id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE location_pings (
        id          BIGINT AUTO_INCREMENT PRIMARY KEY,
        user_id     INT NOT NULL,
        latitude    DECIMAL(9,6) NOT NULL,
        longitude   DECIMAL(9,6) NOT NULL,
        accuracy_m  DECIMAL(8,2) NULL,
        recorded_at DATETIME NOT NULL,
        FOREIGN KEY (user_id) REFERENCES users (id),
        INDEX ix_pings_user_time (user_id, recorded_at)
    )
    """,
    """
    CREATE TABLE duty_sessions (
        id         INT AUTO_INCREMENT PRIMARY KEY,
        user_id    INT NOT NULL,
        started_at DATETIME NOT NULL,
        ended_at   DATETIME NULL,
        FOREIGN KEY (user_id) REFERENCES users (id),
        INDEX ix_duty_user (user_id, ended_at)
    )
    """,
]

DROP_ORDER = [
    "DROP TABLE duty_sessions",
    "DROP TABLE location_pings",
    "DROP TABLE job_report_photos",
    "DROP TABLE job_reports",
    "DROP TABLE job_status_history",
    "DROP TABLE jobs",
    "DROP TABLE sites",
    "DROP TABLE customers",
    "DROP TABLE users",
]


def upgrade() -> None:
    for statement in TABLES:
        op.execute(statement)


def downgrade() -> None:
    for statement in DROP_ORDER:
        op.execute(statement)
