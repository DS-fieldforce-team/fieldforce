"""Indexes for the dashboard queries (docs/specification.md section 8).

- jobs (status, job_date): the counters and the attention list read only open jobs
  (Created/Assigned/Started) and compare job_date. It replaces ix_jobs_status, which is its
  leftmost prefix, so every query that used the old index still can.
- job_status_history (new_status, changed_at): "completed today" is a range over the time a job
  became Completed.
"""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE jobs ADD INDEX ix_jobs_status_date (status, job_date)")
    op.execute("ALTER TABLE jobs DROP INDEX ix_jobs_status")
    op.execute(
        "ALTER TABLE job_status_history "
        "ADD INDEX ix_history_status_changed (new_status, changed_at)"
    )


def downgrade() -> None:
    op.execute("ALTER TABLE job_status_history DROP INDEX ix_history_status_changed")
    op.execute("ALTER TABLE jobs ADD INDEX ix_jobs_status (status)")
    op.execute("ALTER TABLE jobs DROP INDEX ix_jobs_status_date")
