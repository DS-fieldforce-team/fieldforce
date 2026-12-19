"""Index pings by time alone, so the retention job finds old pings without scanning the table."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE INDEX ix_pings_recorded_at ON location_pings (recorded_at)")


def downgrade() -> None:
    op.execute("DROP INDEX ix_pings_recorded_at ON location_pings")
