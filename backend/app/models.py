import enum
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    corporate_university = "corporate_university"
    branch_manager = "branch_manager"
    tender_department = "tender_department"
    employee = "employee"


class CertificateStatus(str, enum.Enum):
    draft = "draft"
    pending_verification = "pending_verification"
    active = "active"
    expiring_soon = "expiring_soon"
    expired = "expired"
    rejected = "rejected"
    lifetime = "lifetime"


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True)
    region: Mapped[str | None] = mapped_column(String(255))
    city: Mapped[str | None] = mapped_column(String(255))
    manager_name: Mapped[str | None] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    external_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    source: Mapped[str] = mapped_column(String(64), default="manual")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    departments: Mapped[list["Department"]] = relationship(back_populates="branch")
    employees: Mapped[list["Employee"]] = relationship(back_populates="branch")


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    parent_department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    manager_name: Mapped[str | None] = mapped_column(String(255))

    branch: Mapped[Branch] = relationship(back_populates="departments")


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(Enum(UserRole))
    branch_id: Mapped[int | None] = mapped_column(ForeignKey("branches.id"))
    employee_id: Mapped[int | None] = mapped_column()
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Employee(Base, TimestampMixin):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(primary_key=True)
    personnel_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(255), index=True)
    email: Mapped[str | None] = mapped_column(String(255), index=True)
    phone: Mapped[str | None] = mapped_column(String(64))
    position: Mapped[str | None] = mapped_column(String(255))
    branch_id: Mapped[int] = mapped_column(ForeignKey("branches.id"))
    department_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"))
    city: Mapped[str | None] = mapped_column(String(255))
    manager_name: Mapped[str | None] = mapped_column(String(255))
    employment_status: Mapped[str] = mapped_column(String(64), default="active")
    hire_date: Mapped[date | None] = mapped_column(Date)
    termination_date: Mapped[date | None] = mapped_column(Date)
    source: Mapped[str] = mapped_column(String(64), default="manual")

    branch: Mapped[Branch] = relationship(back_populates="employees")
    certificates: Mapped[list["EmployeeCertificate"]] = relationship(back_populates="employee")


class CertificateType(Base, TimestampMixin):
    __tablename__ = "certificate_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    alternative_names: Mapped[list[str]] = mapped_column(JSONB, default=list)
    direction: Mapped[str] = mapped_column(String(255), index=True)
    category: Mapped[str | None] = mapped_column(String(255))
    issuer: Mapped[str | None] = mapped_column(String(255))
    default_validity_months: Mapped[int | None] = mapped_column(Integer)
    is_required_for_tenders: Mapped[bool] = mapped_column(Boolean, default=False)
    description: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    external_id: Mapped[str | None] = mapped_column(String(255), unique=True)
    source: Mapped[str] = mapped_column(String(64), default="manual")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class EmployeeCertificate(Base, TimestampMixin):
    __tablename__ = "employee_certificates"
    __table_args__ = (
        UniqueConstraint("employee_id", "certificate_type_id", "certificate_number", name="uq_employee_certificate_unique_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employees.id"), index=True)
    certificate_type_id: Mapped[int | None] = mapped_column(ForeignKey("certificate_types.id"))
    custom_certificate_name: Mapped[str | None] = mapped_column(String(255))
    issuer: Mapped[str | None] = mapped_column(String(255))
    certificate_number: Mapped[str | None] = mapped_column(String(255))
    issue_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    is_lifetime: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[CertificateStatus] = mapped_column(Enum(CertificateStatus), default=CertificateStatus.draft, index=True)
    file_path: Mapped[str | None] = mapped_column(String(500))
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    verified_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    admin_comment: Mapped[str | None] = mapped_column(Text)
    is_tender_relevant: Mapped[bool] = mapped_column(Boolean, default=False)
    tags: Mapped[list[str]] = mapped_column(JSONB, default=list)

    employee: Mapped[Employee] = relationship(back_populates="certificates")
    certificate_type: Mapped[CertificateType | None] = relationship()


class TenderSelection(Base, TimestampMixin):
    __tablename__ = "tender_selections"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_name: Mapped[str] = mapped_column(String(255))
    customer_name: Mapped[str | None] = mapped_column(String(255))
    tender_number: Mapped[str | None] = mapped_column(String(255))
    responsible_user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    required_certificates: Mapped[list[int]] = mapped_column(JSONB, default=list)
    status: Mapped[str] = mapped_column(String(64), default="draft")
    comment: Mapped[str | None] = mapped_column(Text)

    items: Mapped[list["TenderSelectionItem"]] = relationship(back_populates="selection", cascade="all, delete-orphan")


class TenderSelectionItem(Base):
    __tablename__ = "tender_selection_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    tender_selection_id: Mapped[int] = mapped_column(ForeignKey("tender_selections.id"))
    employee_certificate_id: Mapped[int] = mapped_column(ForeignKey("employee_certificates.id"))

    selection: Mapped[TenderSelection] = relationship(back_populates="items")
    certificate: Mapped[EmployeeCertificate] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(128))
    entity_type: Mapped[str] = mapped_column(String(128))
    entity_id: Mapped[int | None] = mapped_column(Integer)
    old_value: Mapped[dict | None] = mapped_column(JSONB)
    new_value: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
