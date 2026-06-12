from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import CertificateStatus, UserRole


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    full_name: str
    role: UserRole
    branch_id: int | None = None


class BranchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    region: str | None = None
    city: str | None = None
    manager_name: str | None = None
    is_active: bool
    external_id: str | None = None
    source: str = "manual"
    last_synced_at: datetime | None = None


class BranchCreate(BaseModel):
    name: str
    region: str | None = None
    city: str | None = None
    manager_name: str | None = None
    is_active: bool = True
    external_id: str | None = None
    source: str = "manual"


class BranchUpdate(BaseModel):
    name: str | None = None
    region: str | None = None
    city: str | None = None
    manager_name: str | None = None
    is_active: bool | None = None
    external_id: str | None = None
    source: str | None = None


class DepartmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    branch_id: int
    parent_department_id: int | None = None
    manager_name: str | None = None


class EmployeeBase(BaseModel):
    personnel_number: str
    full_name: str
    email: EmailStr | None = None
    phone: str | None = None
    position: str | None = None
    branch_id: int
    department_id: int | None = None
    city: str | None = None
    manager_name: str | None = None
    employment_status: str = "active"
    hire_date: date | None = None
    termination_date: date | None = None
    source: str = "manual"


class EmployeeCreate(EmployeeBase):
    pass


class EmployeeRead(EmployeeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime
    branch: BranchRead | None = None


class CertificateTypeBase(BaseModel):
    name: str
    alternative_names: list[str] = Field(default_factory=list)
    direction: str
    category: str | None = None
    issuer: str | None = None
    default_validity_months: int | None = None
    is_required_for_tenders: bool = False
    description: str | None = None
    is_active: bool = True
    external_id: str | None = None
    source: str = "manual"


class CertificateTypeCreate(CertificateTypeBase):
    pass


class CertificateTypeUpdate(BaseModel):
    name: str | None = None
    alternative_names: list[str] | None = None
    direction: str | None = None
    category: str | None = None
    issuer: str | None = None
    default_validity_months: int | None = None
    is_required_for_tenders: bool | None = None
    description: str | None = None
    is_active: bool | None = None
    external_id: str | None = None
    source: str | None = None


class CertificateTypeRead(CertificateTypeBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime
    updated_at: datetime
    last_synced_at: datetime | None = None


class EmployeeCertificateCreate(BaseModel):
    employee_id: int
    certificate_type_id: int | None = None
    custom_certificate_name: str | None = None
    issuer: str | None = None
    certificate_number: str | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    is_lifetime: bool = False
    status: CertificateStatus = CertificateStatus.pending_verification
    is_tender_relevant: bool = False
    tags: list[str] = Field(default_factory=list)


class EmployeeCertificateRead(EmployeeCertificateCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    file_path: str | None = None
    uploaded_by: int | None = None
    verified_by: int | None = None
    verified_at: datetime | None = None
    admin_comment: str | None = None
    created_at: datetime
    updated_at: datetime
    employee: EmployeeRead | None = None
    certificate_type: CertificateTypeRead | None = None


class VerifyCertificateRequest(BaseModel):
    approved: bool
    comment: str | None = None


class TenderSelectionCreate(BaseModel):
    tender_name: str
    customer_name: str | None = None
    tender_number: str | None = None
    required_certificates: list[int] = Field(default_factory=list)
    comment: str | None = None


class TenderSelectionRead(TenderSelectionCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    responsible_user_id: int
    status: str
    created_at: datetime
    updated_at: datetime


class DashboardStats(BaseModel):
    total_employees: int
    total_certificates: int
    active_certificates: int
    expired_certificates: int
    expiring_soon: int
    by_branch: list[dict]
    by_direction: list[dict]


class ImportPreview(BaseModel):
    columns: list[str]
    rows: list[dict]
    required_fields: list[str]
    suggested_mapping: dict[str, str]


class ImportResult(BaseModel):
    imported_employees: int
    imported_certificates: int
    skipped_rows: int
    errors: list[dict]


class CertificateImportPreview(BaseModel):
    valid_rows: list[dict]
    errors: list[dict]
    duplicates: list[dict]


class CorporateSyncRequest(BaseModel):
    branches: list[BranchCreate] = Field(default_factory=list)
    employees: list[EmployeeCreate] = Field(default_factory=list)
    certificate_types: list[CertificateTypeCreate] = Field(default_factory=list)


class CorporateSyncResult(BaseModel):
    branches_created: int
    branches_updated: int
    employees_created: int
    employees_updated: int
    certificate_types_created: int
    certificate_types_updated: int
