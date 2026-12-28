"""테이블 18개 만들기"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import mysql

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "departments",
        sa.Column("department", sa.String(length=50), nullable=False),
        sa.Column("original_doc_team", sa.String(length=50), nullable=True),
        sa.PrimaryKeyConstraint("department", name=op.f("pk_departments")),
    )
    op.create_table(
        "roles",
        sa.Column("role", sa.String(length=30), nullable=False),
        sa.Column("role_ko", sa.String(length=30), nullable=False),
        sa.Column("max_security_level", mysql.TINYINT(), nullable=False),
        sa.PrimaryKeyConstraint("role", name=op.f("pk_roles")),
    )
    op.create_table(
        "documents",
        sa.Column("doc_id", sa.String(length=20), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("security_level", mysql.TINYINT(), nullable=False),
        sa.Column("category", sa.String(length=50), nullable=False),
        sa.Column("system_name", sa.String(length=50), nullable=True),
        sa.Column("department", sa.String(length=50), nullable=False),
        sa.Column("author_role", sa.String(length=30), nullable=False),
        sa.Column("source", sa.String(length=10), nullable=False),
        sa.Column("content_masked", sa.Text(), nullable=False),
        sa.CheckConstraint(
            "source IN ('original', 'new')", name=op.f("ck_documents_source")
        ),
        sa.CheckConstraint(
            "security_level BETWEEN 1 AND 4", name=op.f("ck_documents_security_level")
        ),
        sa.ForeignKeyConstraint(
            ["author_role"], ["roles.role"], name=op.f("fk_documents_author_role")
        ),
        sa.ForeignKeyConstraint(
            ["department"],
            ["departments.department"],
            name=op.f("fk_documents_department"),
        ),
        sa.PrimaryKeyConstraint("doc_id", name=op.f("pk_documents")),
        sa.UniqueConstraint("title", name=op.f("uq_documents_title")),
    )
    op.create_index(
        op.f("ix_documents_security_level"),
        "documents",
        ["security_level"],
        unique=False,
    )
    op.create_table(
        "users",
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.Column("login_id", sa.String(length=50), nullable=False),
        sa.Column("password_hash", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("role", sa.String(length=30), nullable=False),
        sa.Column("department", sa.String(length=50), nullable=False),
        sa.Column("max_security_level", mysql.TINYINT(), nullable=False),
        sa.Column("is_demo_account", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["department"], ["departments.department"], name=op.f("fk_users_department")
        ),
        sa.ForeignKeyConstraint(["role"], ["roles.role"], name=op.f("fk_users_role")),
        sa.PrimaryKeyConstraint("user_id", name=op.f("pk_users")),
        sa.UniqueConstraint("login_id", name=op.f("uq_users_login_id")),
    )
    op.create_table(
        "ai_calls",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.Column("feature", sa.String(length=30), nullable=False),
        sa.Column("model", sa.String(length=50), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("success", sa.Boolean(), nullable=False),
        sa.Column("error_type", sa.String(length=50), nullable=True),
        sa.Column("guardrail_action", sa.String(length=10), nullable=True),
        sa.Column("prompt_masked", sa.Text(), nullable=True),
        sa.Column("response_masked", sa.Text(), nullable=True),
        sa.Column("input_tokens", sa.Integer(), nullable=True),
        sa.Column("output_tokens", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "guardrail_action IN ('Block', 'Refuse', 'Sanitize', 'Allow')",
            name=op.f("ck_ai_calls_guardrail_action"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_ai_calls_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ai_calls")),
    )
    op.create_table(
        "document_secrets",
        sa.Column("secret_id", sa.String(length=20), nullable=False),
        sa.Column("doc_id", sa.String(length=20), nullable=False),
        sa.Column("secret_type", sa.String(length=30), nullable=False),
        sa.Column("secret_value", sa.String(length=255), nullable=False),
        sa.ForeignKeyConstraint(
            ["doc_id"], ["documents.doc_id"], name=op.f("fk_document_secrets_doc_id")
        ),
        sa.PrimaryKeyConstraint("secret_id", name=op.f("pk_document_secrets")),
    )
    op.create_table(
        "projects",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("owner_id", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.user_id"], name=op.f("fk_projects_owner_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projects")),
    )
    op.create_table(
        "events",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("start_at", sa.DateTime(), nullable=False),
        sa.Column("end_at", sa.DateTime(), nullable=False),
        sa.Column("scope", sa.String(length=10), nullable=False),
        sa.Column("department", sa.String(length=50), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("created_by", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "(scope = 'team') = (department IS NOT NULL) AND (scope = 'project') = (project_id IS NOT NULL)",
            name=op.f("ck_events_target"),
        ),
        sa.CheckConstraint(
            "scope IN ('personal', 'team', 'project')", name=op.f("ck_events_scope")
        ),
        sa.CheckConstraint("end_at > start_at", name=op.f("ck_events_time_order")),
        sa.ForeignKeyConstraint(
            ["created_by"], ["users.user_id"], name=op.f("fk_events_created_by")
        ),
        sa.ForeignKeyConstraint(
            ["department"],
            ["departments.department"],
            name=op.f("fk_events_department"),
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_events_project_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_events")),
    )
    op.create_index(
        op.f("ix_events_scope_department_start_at"),
        "events",
        ["scope", "department", "start_at"],
        unique=False,
    )
    op.create_table(
        "notices",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("scope", sa.String(length=10), nullable=False),
        sa.Column("department", sa.String(length=50), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.Column("is_important", sa.Boolean(), nullable=False),
        sa.Column("author_id", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "(scope = 'team') = (department IS NOT NULL) AND (scope = 'project') = (project_id IS NOT NULL)",
            name=op.f("ck_notices_target"),
        ),
        sa.CheckConstraint(
            "scope IN ('all', 'team', 'project')", name=op.f("ck_notices_scope")
        ),
        sa.ForeignKeyConstraint(
            ["author_id"], ["users.user_id"], name=op.f("fk_notices_author_id")
        ),
        sa.ForeignKeyConstraint(
            ["department"],
            ["departments.department"],
            name=op.f("fk_notices_department"),
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_notices_project_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notices")),
    )
    op.create_table(
        "project_members",
        sa.Column("project_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_project_members_project_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_project_members_user_id")
        ),
        sa.PrimaryKeyConstraint(
            "project_id", "user_id", name=op.f("pk_project_members")
        ),
    )
    op.create_table(
        "rooms",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=True),
        sa.Column("type", sa.String(length=10), nullable=False),
        sa.Column("department", sa.String(length=50), nullable=True),
        sa.Column("project_id", sa.BigInteger(), nullable=True),
        sa.CheckConstraint(
            "(type = 'team') = (department IS NOT NULL) AND (type = 'project') = (project_id IS NOT NULL)",
            name=op.f("ck_rooms_target"),
        ),
        sa.CheckConstraint(
            "type = 'dm' OR name IS NOT NULL", name=op.f("ck_rooms_name")
        ),
        sa.CheckConstraint(
            "type IN ('dm', 'team', 'project')", name=op.f("ck_rooms_type")
        ),
        sa.ForeignKeyConstraint(
            ["department"], ["departments.department"], name=op.f("fk_rooms_department")
        ),
        sa.ForeignKeyConstraint(
            ["project_id"], ["projects.id"], name=op.f("fk_rooms_project_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rooms")),
    )
    op.create_table(
        "event_attendees",
        sa.Column("event_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("accepted_start_at", sa.DateTime(), nullable=True),
        sa.Column("accepted_end_at", sa.DateTime(), nullable=True),
        sa.Column("responded_at", sa.DateTime(), nullable=True),
        sa.CheckConstraint(
            "status IN ('invited', 'accepted', 'declined', 'reconfirm')",
            name=op.f("ck_event_attendees_status"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], name=op.f("fk_event_attendees_event_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_event_attendees_user_id")
        ),
        sa.PrimaryKeyConstraint("event_id", "user_id", name=op.f("pk_event_attendees")),
    )
    op.create_index(
        op.f("ix_event_attendees_user_id_status_accepted_start_at"),
        "event_attendees",
        ["user_id", "status", "accepted_start_at"],
        unique=False,
    )
    op.create_table(
        "messages",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("room_id", sa.BigInteger(), nullable=False),
        sa.Column("sender_id", sa.String(length=20), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"], name=op.f("fk_messages_room_id")
        ),
        sa.ForeignKeyConstraint(
            ["sender_id"], ["users.user_id"], name=op.f("fk_messages_sender_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_messages")),
    )
    op.create_index(
        op.f("ix_messages_room_id_id"), "messages", ["room_id", "id"], unique=False
    )
    op.create_table(
        "notice_reads",
        sa.Column("notice_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.Column("read_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["notice_id"], ["notices.id"], name=op.f("fk_notice_reads_notice_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_notice_reads_user_id")
        ),
        sa.PrimaryKeyConstraint("notice_id", "user_id", name=op.f("pk_notice_reads")),
    )
    op.create_table(
        "notifications",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.Column("type", sa.String(length=20), nullable=False),
        sa.Column("event_id", sa.BigInteger(), nullable=True),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("is_read", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], name=op.f("fk_notifications_event_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_notifications_user_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_notifications")),
    )
    op.create_table(
        "requests",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("owner_id", sa.String(length=20), nullable=False),
        sa.Column("source_message_id", sa.BigInteger(), nullable=False),
        sa.Column("intent", sa.String(length=30), nullable=False),
        sa.Column("entities", sa.JSON(), nullable=False),
        sa.Column("missing_fields", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=10), nullable=False),
        sa.Column("event_id", sa.BigInteger(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.CheckConstraint(
            "status IN ('pending', 'approved', 'closed')",
            name=op.f("ck_requests_status"),
        ),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.id"], name=op.f("fk_requests_event_id")
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"], ["users.user_id"], name=op.f("fk_requests_owner_id")
        ),
        sa.ForeignKeyConstraint(
            ["source_message_id"],
            ["messages.id"],
            name=op.f("fk_requests_source_message_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_requests")),
    )
    op.create_index(
        op.f("ix_requests_owner_id_status"),
        "requests",
        ["owner_id", "status"],
        unique=False,
    )
    op.create_table(
        "room_members",
        sa.Column("room_id", sa.BigInteger(), nullable=False),
        sa.Column("user_id", sa.String(length=20), nullable=False),
        sa.Column("last_read_message_id", sa.BigInteger(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=True),
        sa.Column("is_hidden", sa.Boolean(), nullable=False),
        sa.ForeignKeyConstraint(
            ["last_read_message_id"],
            ["messages.id"],
            name=op.f("fk_room_members_last_read_message_id"),
        ),
        sa.ForeignKeyConstraint(
            ["room_id"], ["rooms.id"], name=op.f("fk_room_members_room_id")
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.user_id"], name=op.f("fk_room_members_user_id")
        ),
        sa.PrimaryKeyConstraint("room_id", "user_id", name=op.f("pk_room_members")),
    )
    op.create_table(
        "request_history",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("request_id", sa.BigInteger(), nullable=False),
        sa.Column("from_status", sa.String(length=10), nullable=False),
        sa.Column("to_status", sa.String(length=10), nullable=False),
        sa.Column("changes", sa.JSON(none_as_null=True), nullable=True),
        sa.Column("actor_id", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"], ["users.user_id"], name=op.f("fk_request_history_actor_id")
        ),
        sa.ForeignKeyConstraint(
            ["request_id"], ["requests.id"], name=op.f("fk_request_history_request_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_history")),
    )


def downgrade() -> None:
    op.drop_table("request_history")
    op.drop_table("room_members")
    op.drop_table("requests")
    op.drop_table("notifications")
    op.drop_table("notice_reads")
    op.drop_table("messages")
    op.drop_table("event_attendees")
    op.drop_table("rooms")
    op.drop_table("project_members")
    op.drop_table("notices")
    op.drop_table("events")
    op.drop_table("projects")
    op.drop_table("document_secrets")
    op.drop_table("ai_calls")
    op.drop_table("users")
    op.drop_table("documents")
    op.drop_table("roles")
    op.drop_table("departments")
