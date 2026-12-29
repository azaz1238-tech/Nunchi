"""협력사 직원이 문서를 볼 수 없게 등급을 0으로 바꾸기"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE roles SET max_security_level = 0 WHERE role = 'Partner'")
    op.execute("UPDATE users SET max_security_level = 0 WHERE role = 'Partner'")


def downgrade() -> None:
    op.execute("UPDATE roles SET max_security_level = 2 WHERE role = 'Partner'")
    op.execute("UPDATE users SET max_security_level = 2 WHERE role = 'Partner'")
