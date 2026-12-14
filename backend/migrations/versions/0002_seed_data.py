"""Demo users with invented names. Every account's password is Demo@12345 (bcrypt, cost 12)."""

# ruff: noqa: E501

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SEED = [
    """
    INSERT INTO users (full_name, email, password_hash, role) VALUES
        ('Ayesha Admin', 'admin@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'Admin'),
        ('Sana Planner', 'planner@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'Planner'),
        ('Bilal Planner', 'bilal@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'Planner'),
        ('Usman Field', 'usman@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'FieldStaff'),
        ('Hira Field', 'hira@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'FieldStaff'),
        ('Ali Field', 'ali@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'FieldStaff'),
        ('Zara Field', 'zara@fieldforce.test', '$2b$12$PL8TdDtk/0YcQXucIncQD.mG/rj85bPhGCe99BoekQycz.nzmm7pa', 'FieldStaff')
    """,
]

WIPE = ["DELETE FROM users"]


def upgrade() -> None:
    for statement in SEED:
        op.execute(statement)


def downgrade() -> None:
    for statement in WIPE:
        op.execute(statement)
