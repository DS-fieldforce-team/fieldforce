"""Remember each status action's clientRequestId so an offline retry gets the first answer."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE TABLE job_action_requests (
            client_request_id CHAR(36) PRIMARY KEY,
            user_id           INT NOT NULL,
            job_id            INT NOT NULL,
            action            ENUM('start','complete','fail') NOT NULL,
            result_status     ENUM('Created','Assigned','Started','Completed','Failed') NOT NULL,
            failure_reason    VARCHAR(500) NULL,
            created_at        DATETIME NOT NULL DEFAULT (UTC_TIMESTAMP()),
            FOREIGN KEY (user_id) REFERENCES users (id),
            FOREIGN KEY (job_id) REFERENCES jobs (id) ON DELETE CASCADE,
            INDEX ix_job_action_requests_created (created_at)
        )
        """
    )


def downgrade() -> None:
    op.execute("DROP TABLE job_action_requests")
