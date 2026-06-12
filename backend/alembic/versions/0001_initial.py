"""initial schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-05-28
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


role_enum = postgresql.ENUM(
    "admin",
    "corporate_university",
    "branch_manager",
    "tender_department",
    "employee",
    name="userrole",
)
cert_status_enum = postgresql.ENUM(
    "draft",
    "pending_verification",
    "active",
    "expiring_soon",
    "expired",
    "rejected",
    "lifetime",
    name="certificatestatus",
)


def upgrade() -> None:
    role_enum.create(op.get_bind(), checkfirst=True)
    cert_status_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "branches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True),
        sa.Column("region", sa.String(255)),
        sa.Column("city", sa.String(255)),
        sa.Column("manager_name", sa.String(255)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_table(
        "departments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("parent_department_id", sa.Integer(), sa.ForeignKey("departments.id")),
        sa.Column("manager_name", sa.String(255)),
    )
    op.create_index("ix_departments_branch_id", "departments", ["branch_id"])
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True, index=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", role_enum, nullable=False),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id")),
        sa.Column("employee_id", sa.Integer()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "employees",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("personnel_number", sa.String(64), nullable=False, unique=True, index=True),
        sa.Column("full_name", sa.String(255), nullable=False, index=True),
        sa.Column("email", sa.String(255), index=True),
        sa.Column("phone", sa.String(64)),
        sa.Column("position", sa.String(255)),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("department_id", sa.Integer(), sa.ForeignKey("departments.id")),
        sa.Column("city", sa.String(255)),
        sa.Column("manager_name", sa.String(255)),
        sa.Column("employment_status", sa.String(64), nullable=False, server_default="active"),
        sa.Column("hire_date", sa.Date()),
        sa.Column("termination_date", sa.Date()),
        sa.Column("source", sa.String(64), nullable=False, server_default="manual"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_employees_branch_id", "employees", ["branch_id"])
    op.create_table(
        "certificate_types",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, unique=True, index=True),
        sa.Column("alternative_names", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("direction", sa.String(255), nullable=False, index=True),
        sa.Column("category", sa.String(255)),
        sa.Column("issuer", sa.String(255)),
        sa.Column("default_validity_months", sa.Integer()),
        sa.Column("is_required_for_tenders", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("description", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "employee_certificates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("employee_id", sa.Integer(), sa.ForeignKey("employees.id"), nullable=False),
        sa.Column("certificate_type_id", sa.Integer(), sa.ForeignKey("certificate_types.id")),
        sa.Column("custom_certificate_name", sa.String(255)),
        sa.Column("issuer", sa.String(255)),
        sa.Column("certificate_number", sa.String(255)),
        sa.Column("issue_date", sa.Date()),
        sa.Column("expiry_date", sa.Date()),
        sa.Column("is_lifetime", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", cert_status_enum, nullable=False, server_default="draft"),
        sa.Column("file_path", sa.String(500)),
        sa.Column("uploaded_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("verified_by", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("admin_comment", sa.Text()),
        sa.Column("is_tender_relevant", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("tags", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_employee_certificates_employee_id", "employee_certificates", ["employee_id"])
    op.create_index("ix_employee_certificates_status", "employee_certificates", ["status"])
    op.create_index(
        "uq_employee_certificate_unique_number",
        "employee_certificates",
        ["employee_id", "certificate_type_id", "certificate_number"],
        unique=True,
    )
    op.create_table(
        "tender_selections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tender_name", sa.String(255), nullable=False),
        sa.Column("customer_name", sa.String(255)),
        sa.Column("tender_number", sa.String(255)),
        sa.Column("responsible_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("required_certificates", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("status", sa.String(64), nullable=False, server_default="draft"),
        sa.Column("comment", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_table(
        "tender_selection_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tender_selection_id", sa.Integer(), sa.ForeignKey("tender_selections.id"), nullable=False),
        sa.Column("employee_certificate_id", sa.Integer(), sa.ForeignKey("employee_certificates.id"), nullable=False),
    )
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id")),
        sa.Column("action", sa.String(128), nullable=False),
        sa.Column("entity_type", sa.String(128), nullable=False),
        sa.Column("entity_id", sa.Integer()),
        sa.Column("old_value", postgresql.JSONB()),
        sa.Column("new_value", postgresql.JSONB()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("tender_selection_items")
    op.drop_table("tender_selections")
    op.drop_index("uq_employee_certificate_unique_number", table_name="employee_certificates")
    op.drop_table("employee_certificates")
    op.drop_table("certificate_types")
    op.drop_table("employees")
    op.drop_table("users")
    op.drop_table("departments")
    op.drop_table("branches")
    cert_status_enum.drop(op.get_bind(), checkfirst=True)
    role_enum.drop(op.get_bind(), checkfirst=True)
