"""API-06: index the is_elective catalog filter

Revision ID: 0002
Revises: 0001
"""

from alembic import op


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(op.f("courses_is_elective_idx"), "courses", ["is_elective"], unique=False)


def downgrade():
    op.drop_index(op.f("courses_is_elective_idx"), table_name="courses")
