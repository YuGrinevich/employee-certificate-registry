from typing import Annotated

from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.db import get_db
from app.deps import can_manage_certificates, get_current_user, require_roles
from app.models import (
    Branch,
    CertificateStatus,
    CertificateType,
    Employee,
    EmployeeCertificate,
    TenderSelection,
    TenderSelectionItem,
    User,
    UserRole,
    utcnow,
)
from app.schemas import (
    BranchCreate,
    BranchRead,
    BranchUpdate,
    CertificateImportPreview,
    CertificateTypeCreate,
    CertificateTypeRead,
    CertificateTypeUpdate,
    CorporateSyncRequest,
    CorporateSyncResult,
    DashboardStats,
    EmployeeCertificateCreate,
    EmployeeCertificateRead,
    EmployeeCreate,
    EmployeeRead,
    ImportPreview,
    ImportResult,
    LoginRequest,
    TenderSelectionCreate,
    TenderSelectionRead,
    Token,
    UserRead,
    VerifyCertificateRequest,
)
from app.security import create_access_token, verify_password
from app.services import (
    apply_certificate_filters,
    audit,
    build_import_preview,
    calculate_certificate_status,
    commit_certificate_import,
    create_certificate_import_template,
    create_import_template,
    create_selection_zip,
    export_certificates_excel,
    import_excel,
    parse_certificate_import,
    save_certificate_file,
    visible_certificates_query,
    visible_employees_query,
)

app = FastAPI(title="Telecom Certificate Registry", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

API = "/api/v1"


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post(f"{API}/auth/login", response_model=Token)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> Token:
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Неверный email или пароль")
    return Token(access_token=create_access_token(str(user.id), user.role.value))


@app.get(f"{API}/auth/me", response_model=UserRead)
def me(user: Annotated[User, Depends(get_current_user)]) -> User:
    return user


@app.get(f"{API}/branches")
def branches(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    stmt = select(Branch).order_by(Branch.name)
    if user.role == UserRole.branch_manager:
        stmt = stmt.where(Branch.id == user.branch_id)
    return db.scalars(stmt).all()


@app.post(f"{API}/branches", response_model=BranchRead)
def create_branch(
    payload: BranchCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
):
    if db.scalar(select(Branch).where(Branch.name == payload.name)):
        raise HTTPException(status_code=409, detail="Филиал с таким названием уже существует")
    branch = Branch(**payload.model_dump())
    db.add(branch)
    db.flush()
    audit(db, user, "create", "Branch", branch.id, payload.model_dump(mode="json"))
    db.commit()
    db.refresh(branch)
    return branch


@app.patch(f"{API}/branches/{{branch_id}}", response_model=BranchRead)
def update_branch(
    branch_id: int,
    payload: BranchUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
):
    branch = db.get(Branch, branch_id)
    if not branch:
        raise HTTPException(status_code=404, detail="Филиал не найден")
    old_value = {field: getattr(branch, field) for field in payload.model_fields_set}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(branch, field, value)
    audit(db, user, "update", "Branch", branch.id, {"old": old_value, "new": payload.model_dump(exclude_unset=True)})
    db.commit()
    db.refresh(branch)
    return branch


@app.delete(f"{API}/branches/{{branch_id}}", status_code=204)
def delete_branch(
    branch_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin))],
):
    branch = db.get(Branch, branch_id)
    if not branch:
        raise HTTPException(status_code=404, detail="Филиал не найден")
    if db.scalar(select(func.count(Employee.id)).where(Employee.branch_id == branch_id)):
        raise HTTPException(status_code=409, detail="Нельзя удалить филиал, к нему привязаны сотрудники")
    audit(db, user, "delete", "Branch", branch.id, {"name": branch.name})
    db.delete(branch)
    db.commit()


@app.get(f"{API}/certificate-types", response_model=list[CertificateTypeRead])
def certificate_types(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(get_current_user)]):
    return db.scalars(select(CertificateType).order_by(CertificateType.direction, CertificateType.name)).all()


@app.post(f"{API}/certificate-types", response_model=CertificateTypeRead)
def create_certificate_type(
    payload: CertificateTypeCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
):
    if db.scalar(select(CertificateType).where(CertificateType.name == payload.name)):
        raise HTTPException(status_code=409, detail="Тип сертификата с таким названием уже существует")
    certificate_type = CertificateType(**payload.model_dump())
    db.add(certificate_type)
    db.flush()
    audit(db, user, "create", "CertificateType", certificate_type.id, payload.model_dump(mode="json"))
    db.commit()
    db.refresh(certificate_type)
    return certificate_type


@app.patch(f"{API}/certificate-types/{{certificate_type_id}}", response_model=CertificateTypeRead)
def update_certificate_type(
    certificate_type_id: int,
    payload: CertificateTypeUpdate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
):
    certificate_type = db.get(CertificateType, certificate_type_id)
    if not certificate_type:
        raise HTTPException(status_code=404, detail="Тип сертификата не найден")
    old_value = {field: getattr(certificate_type, field) for field in payload.model_fields_set}
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(certificate_type, field, value)
    audit(db, user, "update", "CertificateType", certificate_type.id, {"old": old_value, "new": payload.model_dump(exclude_unset=True)})
    db.commit()
    db.refresh(certificate_type)
    return certificate_type


@app.delete(f"{API}/certificate-types/{{certificate_type_id}}", status_code=204)
def delete_certificate_type(
    certificate_type_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin))],
):
    certificate_type = db.get(CertificateType, certificate_type_id)
    if not certificate_type:
        raise HTTPException(status_code=404, detail="Тип сертификата не найден")
    if db.scalar(select(func.count(EmployeeCertificate.id)).where(EmployeeCertificate.certificate_type_id == certificate_type_id)):
        raise HTTPException(status_code=409, detail="Тип сертификата используется в реестре")
    audit(db, user, "delete", "CertificateType", certificate_type.id, {"name": certificate_type.name})
    db.delete(certificate_type)
    db.commit()


@app.get(f"{API}/employees", response_model=list[EmployeeRead])
def employees(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    q: str | None = None,
    branch_id: int | None = None,
    limit: int = Query(50, le=200),
):
    stmt = visible_employees_query(user).options(joinedload(Employee.branch)).order_by(Employee.full_name).limit(limit)
    if q:
        like = f"%{q}%"
        stmt = stmt.where((Employee.full_name.ilike(like)) | (Employee.personnel_number.ilike(like)) | (Employee.position.ilike(like)))
    if branch_id:
        stmt = stmt.where(Employee.branch_id == branch_id)
    return db.scalars(stmt).unique().all()


@app.post(f"{API}/employees", response_model=EmployeeRead)
def create_employee(
    payload: EmployeeCreate,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
):
    employee = Employee(**payload.model_dump())
    db.add(employee)
    db.flush()
    audit(db, user, "create", "Employee", employee.id, payload.model_dump(mode="json"))
    db.commit()
    db.refresh(employee)
    return employee


@app.get(f"{API}/employees/{{employee_id}}", response_model=EmployeeRead)
def employee_card(employee_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    employee = db.scalar(visible_employees_query(user).where(Employee.id == employee_id).options(joinedload(Employee.branch)))
    if not employee:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    return employee


@app.delete(f"{API}/employees/{{employee_id}}", status_code=204)
def delete_employee(
    employee_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin))],
):
    employee = db.get(Employee, employee_id)
    if not employee:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")
    if db.scalar(select(func.count(EmployeeCertificate.id)).where(EmployeeCertificate.employee_id == employee_id)):
        raise HTTPException(status_code=409, detail="Нельзя удалить сотрудника, у него есть сертификаты")
    audit(db, user, "delete", "Employee", employee.id, {"personnel_number": employee.personnel_number})
    db.delete(employee)
    db.commit()


@app.get(f"{API}/certificates", response_model=list[EmployeeCertificateRead])
def certificates(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    q: str | None = None,
    branch_id: int | None = None,
    department_id: int | None = None,
    direction: str | None = None,
    status: CertificateStatus | None = None,
    has_file: bool | None = None,
    limit: int = Query(100, le=500),
):
    stmt = visible_certificates_query(user).options(
        joinedload(EmployeeCertificate.employee).joinedload(Employee.branch),
        joinedload(EmployeeCertificate.certificate_type),
    )
    stmt = apply_certificate_filters(stmt, {"q": q, "branch_id": branch_id, "department_id": department_id, "direction": direction, "status": status, "has_file": has_file})
    items = db.scalars(stmt.order_by(EmployeeCertificate.updated_at.desc()).limit(limit)).unique().all()
    changed = False
    for cert in items:
        new_status = calculate_certificate_status(cert)
        if cert.status not in {CertificateStatus.pending_verification, CertificateStatus.rejected} and cert.status != new_status:
            cert.status = new_status
            changed = True
    if changed:
        db.commit()
    return items


@app.post(f"{API}/certificates", response_model=EmployeeCertificateRead)
def create_certificate(payload: EmployeeCertificateCreate, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    if not can_manage_certificates(user) and user.role != UserRole.employee:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    cert = EmployeeCertificate(**payload.model_dump(), uploaded_by=user.id)
    cert.status = calculate_certificate_status(cert)
    db.add(cert)
    db.flush()
    audit(db, user, "create", "EmployeeCertificate", cert.id, payload.model_dump(mode="json"))
    db.commit()
    db.refresh(cert)
    return cert


@app.post(f"{API}/certificates/{{certificate_id}}/file", response_model=EmployeeCertificateRead)
async def upload_certificate_file(
    certificate_id: int,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    file: UploadFile = File(...),
):
    cert = db.get(EmployeeCertificate, certificate_id)
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")
    if not can_manage_certificates(user) and user.employee_id != cert.employee_id:
        raise HTTPException(status_code=403, detail="Недостаточно прав")
    cert.file_path = await save_certificate_file(file, certificate_id)
    cert.status = CertificateStatus.pending_verification
    audit(db, user, "upload_file", "EmployeeCertificate", certificate_id, {"file_path": cert.file_path})
    db.commit()
    db.refresh(cert)
    return cert


@app.post(f"{API}/certificates/{{certificate_id}}/verify", response_model=EmployeeCertificateRead)
def verify_certificate(
    certificate_id: int,
    payload: VerifyCertificateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
):
    cert = db.get(EmployeeCertificate, certificate_id)
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")
    cert.verified_by = user.id
    cert.verified_at = utcnow()
    cert.admin_comment = payload.comment
    if payload.approved:
        cert.status = CertificateStatus.draft
        cert.status = calculate_certificate_status(cert)
    else:
        cert.status = CertificateStatus.rejected
    audit(db, user, "verify", "EmployeeCertificate", certificate_id, {"approved": payload.approved})
    db.commit()
    db.refresh(cert)
    return cert


@app.get(f"{API}/certificates/export")
def export_certificates(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    stmt = visible_certificates_query(user).options(joinedload(EmployeeCertificate.employee).joinedload(Employee.branch), joinedload(EmployeeCertificate.certificate_type))
    stream = export_certificates_excel(db.scalars(stmt).unique().all())
    return StreamingResponse(stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=certificates.xlsx"})


@app.post(f"{API}/import/preview", response_model=ImportPreview)
def import_preview(
    _: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
    file: UploadFile = File(...),
):
    return build_import_preview(file)


@app.post(f"{API}/import/commit", response_model=ImportResult)
def import_commit(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
    mapping_json: str = Form(...),
    file: UploadFile = File(...),
):
    import json

    return import_excel(db, file, json.loads(mapping_json), user)


@app.get(f"{API}/import/template")
def import_template(_: Annotated[User, Depends(get_current_user)]):
    stream = create_import_template()
    return StreamingResponse(stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": "attachment; filename=certificate_import_template.xlsx"})


@app.get(f"{API}/import/certificates/template")
def certificate_import_template(_: Annotated[User, Depends(get_current_user)]):
    stream = create_certificate_import_template()
    return StreamingResponse(
        stream,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=certificates_import_template.xlsx"},
    )


@app.post(f"{API}/import/certificates/preview", response_model=CertificateImportPreview)
def certificate_import_preview(
    db: Annotated[Session, Depends(get_db)],
    _: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
    file: UploadFile = File(...),
):
    return parse_certificate_import(db, file)


@app.post(f"{API}/import/certificates/commit")
def certificate_import_commit(
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university))],
    file: UploadFile = File(...),
):
    return commit_certificate_import(db, file, user)


@app.post(f"{API}/integrations/corporate/sync", response_model=CorporateSyncResult)
def corporate_sync(
    payload: CorporateSyncRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_roles(UserRole.admin))],
):
    result = {
        "branches_created": 0,
        "branches_updated": 0,
        "employees_created": 0,
        "employees_updated": 0,
        "certificate_types_created": 0,
        "certificate_types_updated": 0,
    }
    branch_ids: set[int] = set()
    for branch_data in payload.branches:
        branch = None
        if branch_data.external_id:
            branch = db.scalar(select(Branch).where(Branch.external_id == branch_data.external_id))
        if not branch:
            branch = db.scalar(select(Branch).where(Branch.name == branch_data.name))
        if branch:
            for field, value in branch_data.model_dump().items():
                setattr(branch, field, value)
            branch.last_synced_at = utcnow()
            result["branches_updated"] += 1
        else:
            branch = Branch(**branch_data.model_dump(), last_synced_at=utcnow())
            db.add(branch)
            result["branches_created"] += 1
        db.flush()
        branch_ids.add(branch.id)
    for employee_data in payload.employees:
        employee = db.scalar(select(Employee).where(Employee.personnel_number == employee_data.personnel_number))
        if employee:
            for field, value in employee_data.model_dump().items():
                setattr(employee, field, value)
            result["employees_updated"] += 1
        else:
            db.add(Employee(**employee_data.model_dump()))
            result["employees_created"] += 1
    for type_data in payload.certificate_types:
        certificate_type = None
        if type_data.external_id:
            certificate_type = db.scalar(select(CertificateType).where(CertificateType.external_id == type_data.external_id))
        if not certificate_type:
            certificate_type = db.scalar(select(CertificateType).where(CertificateType.name == type_data.name))
        if certificate_type:
            for field, value in type_data.model_dump().items():
                setattr(certificate_type, field, value)
            certificate_type.last_synced_at = utcnow()
            result["certificate_types_updated"] += 1
        else:
            db.add(CertificateType(**type_data.model_dump(), last_synced_at=utcnow()))
            result["certificate_types_created"] += 1
    audit(db, user, "corporate_sync", "Dictionary", None, result)
    db.commit()
    return result


@app.get(f"{API}/dashboard", response_model=DashboardStats)
def dashboard(db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    employee_stmt = visible_employees_query(user).subquery()
    cert_stmt = visible_certificates_query(user).subquery()
    total_employees = db.scalar(select(func.count()).select_from(employee_stmt)) or 0
    total_certificates = db.scalar(select(func.count()).select_from(cert_stmt)) or 0
    active = db.scalar(select(func.count()).select_from(cert_stmt).where(cert_stmt.c.status.in_([CertificateStatus.active, CertificateStatus.lifetime]))) or 0
    expired = db.scalar(select(func.count()).select_from(cert_stmt).where(cert_stmt.c.status == CertificateStatus.expired)) or 0
    expiring = db.scalar(select(func.count()).select_from(cert_stmt).where(cert_stmt.c.status == CertificateStatus.expiring_soon)) or 0
    branch_breakdown_stmt = select(Branch.name, func.count(Employee.id)).join(Employee).group_by(Branch.name).order_by(Branch.name)
    if user.role == UserRole.branch_manager:
        branch_breakdown_stmt = branch_breakdown_stmt.where(Branch.id == user.branch_id)
    if user.role == UserRole.employee:
        branch_breakdown_stmt = branch_breakdown_stmt.where(Employee.id == user.employee_id)
    direction_breakdown_stmt = (
        select(CertificateType.direction, func.count(EmployeeCertificate.id))
        .select_from(EmployeeCertificate)
        .join(CertificateType)
        .join(Employee)
        .group_by(CertificateType.direction)
        .order_by(CertificateType.direction)
    )
    if user.role == UserRole.branch_manager:
        direction_breakdown_stmt = direction_breakdown_stmt.where(Employee.branch_id == user.branch_id)
    if user.role == UserRole.employee:
        direction_breakdown_stmt = direction_breakdown_stmt.where(Employee.id == user.employee_id)
    by_branch = [
        {"name": row[0], "count": row[1]}
        for row in db.execute(branch_breakdown_stmt).all()
    ]
    by_direction = [
        {"name": row[0], "count": row[1]}
        for row in db.execute(direction_breakdown_stmt).all()
    ]
    return DashboardStats(total_employees=total_employees, total_certificates=total_certificates, active_certificates=active, expired_certificates=expired, expiring_soon=expiring, by_branch=by_branch, by_direction=by_direction)


@app.post(f"{API}/tenders", response_model=TenderSelectionRead)
def create_tender(payload: TenderSelectionCreate, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university, UserRole.tender_department))]):
    selection = TenderSelection(**payload.model_dump(), responsible_user_id=user.id)
    db.add(selection)
    db.flush()
    audit(db, user, "create", "TenderSelection", selection.id, payload.model_dump(mode="json"))
    db.commit()
    db.refresh(selection)
    return selection


@app.get(f"{API}/tenders")
def tenders(db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(get_current_user)]):
    return db.scalars(select(TenderSelection).order_by(TenderSelection.updated_at.desc())).all()


@app.get(f"{API}/tenders/{{selection_id}}/matches", response_model=list[EmployeeCertificateRead])
def tender_matches(selection_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(get_current_user)]):
    selection = db.get(TenderSelection, selection_id)
    if not selection:
        raise HTTPException(status_code=404, detail="Подборка не найдена")
    stmt = visible_certificates_query(user).options(joinedload(EmployeeCertificate.employee).joinedload(Employee.branch), joinedload(EmployeeCertificate.certificate_type)).where(
        EmployeeCertificate.status.in_([CertificateStatus.active, CertificateStatus.expiring_soon, CertificateStatus.lifetime]),
        EmployeeCertificate.certificate_type_id.in_(selection.required_certificates or [-1]),
    )
    return db.scalars(stmt).unique().all()


@app.post(f"{API}/tenders/{{selection_id}}/items/{{certificate_id}}")
def add_tender_item(selection_id: int, certificate_id: int, db: Annotated[Session, Depends(get_db)], user: Annotated[User, Depends(require_roles(UserRole.admin, UserRole.corporate_university, UserRole.tender_department))]):
    if not db.get(TenderSelection, selection_id) or not db.get(EmployeeCertificate, certificate_id):
        raise HTTPException(status_code=404, detail="Объект не найден")
    item = TenderSelectionItem(tender_selection_id=selection_id, employee_certificate_id=certificate_id)
    db.add(item)
    audit(db, user, "add_item", "TenderSelection", selection_id, {"certificate_id": certificate_id})
    db.commit()
    return {"ok": True}


@app.get(f"{API}/tenders/{{selection_id}}/export")
def export_tender(selection_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(get_current_user)]):
    selection = db.get(TenderSelection, selection_id)
    if not selection:
        raise HTTPException(status_code=404, detail="Подборка не найдена")
    certificates = [item.certificate for item in selection.items]
    stream = export_certificates_excel(certificates)
    return StreamingResponse(stream, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", headers={"Content-Disposition": f"attachment; filename=tender_{selection_id}.xlsx"})


@app.get(f"{API}/tenders/{{selection_id}}/files.zip")
def export_tender_files(selection_id: int, db: Annotated[Session, Depends(get_db)], _: Annotated[User, Depends(get_current_user)]):
    selection = db.get(TenderSelection, selection_id)
    if not selection:
        raise HTTPException(status_code=404, detail="Подборка не найдена")
    stream = create_selection_zip(db, selection)
    return StreamingResponse(stream, media_type="application/zip", headers={"Content-Disposition": f"attachment; filename=tender_{selection_id}_files.zip"})
    commit_certificate_import,
    create_certificate_import_template,
