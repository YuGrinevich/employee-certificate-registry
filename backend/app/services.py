from datetime import date, datetime, timezone
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pandas as pd
from fastapi import HTTPException, UploadFile
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import (
    AuditLog,
    CertificateStatus,
    CertificateType,
    Employee,
    EmployeeCertificate,
    TenderSelection,
    TenderSelectionItem,
    User,
    UserRole,
)

EXPIRING_SOON_DAYS = 90


def calculate_certificate_status(cert: EmployeeCertificate) -> CertificateStatus:
    if cert.status == CertificateStatus.rejected:
        return CertificateStatus.rejected
    if cert.status == CertificateStatus.pending_verification:
        return CertificateStatus.pending_verification
    if cert.is_lifetime:
        return CertificateStatus.lifetime
    if cert.expiry_date is None:
        return CertificateStatus.draft
    today = date.today()
    if cert.expiry_date < today:
        return CertificateStatus.expired
    if (cert.expiry_date - today).days <= EXPIRING_SOON_DAYS:
        return CertificateStatus.expiring_soon
    return CertificateStatus.active


def refresh_status(cert: EmployeeCertificate) -> EmployeeCertificate:
    cert.status = calculate_certificate_status(cert)
    return cert


def visible_employees_query(user: User) -> Select:
    stmt = select(Employee)
    if user.role == UserRole.branch_manager:
        stmt = stmt.where(Employee.branch_id == user.branch_id)
    if user.role == UserRole.employee:
        stmt = stmt.where(Employee.id == user.employee_id)
    return stmt


def visible_certificates_query(user: User) -> Select:
    stmt = select(EmployeeCertificate).join(Employee)
    if user.role == UserRole.branch_manager:
        stmt = stmt.where(Employee.branch_id == user.branch_id)
    if user.role == UserRole.employee:
        stmt = stmt.where(Employee.id == user.employee_id)
    return stmt


def audit(db: Session, user: User | None, action: str, entity_type: str, entity_id: int | None, new_value: dict | None = None) -> None:
    db.add(AuditLog(user_id=user.id if user else None, action=action, entity_type=entity_type, entity_id=entity_id, new_value=new_value))


def apply_certificate_filters(stmt: Select, params: dict) -> Select:
    needs_type_join = bool(params.get("q") or params.get("direction"))
    if needs_type_join:
        stmt = stmt.join(CertificateType, EmployeeCertificate.certificate_type_id == CertificateType.id, isouter=True)
    if params.get("q"):
        q = f"%{params['q']}%"
        stmt = stmt.where(
            or_(
                Employee.full_name.ilike(q),
                Employee.personnel_number.ilike(q),
                Employee.position.ilike(q),
                CertificateType.name.ilike(q),
                EmployeeCertificate.custom_certificate_name.ilike(q),
                EmployeeCertificate.certificate_number.ilike(q),
            )
        )
    if params.get("branch_id"):
        stmt = stmt.where(Employee.branch_id == params["branch_id"])
    if params.get("department_id"):
        stmt = stmt.where(Employee.department_id == params["department_id"])
    if params.get("status"):
        stmt = stmt.where(EmployeeCertificate.status == params["status"])
    if params.get("direction"):
        stmt = stmt.where(CertificateType.direction == params["direction"])
    if params.get("has_file") is not None:
        stmt = stmt.where(EmployeeCertificate.file_path.is_not(None) if params["has_file"] else EmployeeCertificate.file_path.is_(None))
    return stmt


async def save_certificate_file(upload: UploadFile, certificate_id: int) -> str:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in {".pdf", ".jpg", ".jpeg", ".png"}:
        raise HTTPException(status_code=400, detail="Разрешены только PDF/JPG/PNG")
    storage_dir = Path(settings.file_storage_path) / "certificates" / str(certificate_id)
    storage_dir.mkdir(parents=True, exist_ok=True)
    target = storage_dir / f"certificate{suffix}"
    content = await upload.read()
    target.write_bytes(content)
    return str(target)


def build_import_preview(upload: UploadFile) -> dict:
    df = pd.read_excel(upload.file, nrows=20)
    columns = list(df.columns.astype(str))
    required = ["personnel_number", "full_name", "branch_name", "certificate_name"]
    aliases = {
        "personnel_number": ["табельный номер", "personnel_number", "tn"],
        "full_name": ["фио", "full_name", "employee"],
        "branch_name": ["филиал", "branch", "branch_name"],
        "certificate_name": ["сертификат", "certificate", "certificate_name"],
    }
    suggested = {}
    for field, names in aliases.items():
        for column in columns:
            if column.strip().lower() in names:
                suggested[field] = column
                break
    return {"columns": columns, "rows": df.fillna("").to_dict(orient="records"), "required_fields": required, "suggested_mapping": suggested}


def import_excel(db: Session, upload: UploadFile, mapping: dict[str, str], user: User) -> dict:
    df = pd.read_excel(upload.file)
    errors: list[dict] = []
    imported_employees = 0
    imported_certificates = 0

    required = ["personnel_number", "full_name", "branch_name", "certificate_name"]
    for field in required:
        if field not in mapping or mapping[field] not in df.columns:
            raise HTTPException(status_code=400, detail=f"Не задано сопоставление для {field}")

    from app.models import Branch, Department

    for idx, row in df.iterrows():
        try:
            personnel_number = str(row[mapping["personnel_number"]]).strip()
            full_name = str(row[mapping["full_name"]]).strip()
            branch_name = str(row[mapping["branch_name"]]).strip()
            cert_name = str(row[mapping["certificate_name"]]).strip()
            if not all([personnel_number, full_name, branch_name, cert_name]):
                raise ValueError("Заполнены не все обязательные поля")

            branch = db.scalar(select(Branch).where(Branch.name == branch_name))
            if not branch:
                branch = Branch(name=branch_name, city=str(row.get(mapping.get("city", ""), "") or ""))
                db.add(branch)
                db.flush()

            department = None
            department_name = str(row.get(mapping.get("department_name", ""), "") or "").strip()
            if department_name:
                department = db.scalar(select(Department).where(Department.name == department_name, Department.branch_id == branch.id))
                if not department:
                    department = Department(name=department_name, branch_id=branch.id, manager_name=str(row.get(mapping.get("manager_name", ""), "") or None))
                    db.add(department)
                    db.flush()

            employee = db.scalar(select(Employee).where(Employee.personnel_number == personnel_number))
            if not employee:
                employee = Employee(
                    personnel_number=personnel_number,
                    full_name=full_name,
                    email=str(row.get(mapping.get("email", ""), "") or None),
                    position=str(row.get(mapping.get("position", ""), "") or None),
                    branch_id=branch.id,
                    department_id=department.id if department else None,
                    city=str(row.get(mapping.get("city", ""), "") or None),
                    manager_name=str(row.get(mapping.get("manager_name", ""), "") or None),
                    source="excel",
                )
                db.add(employee)
                db.flush()
                imported_employees += 1

            cert_type = db.scalar(select(CertificateType).where(CertificateType.name == cert_name))
            if not cert_type:
                cert_type = CertificateType(name=cert_name, direction=str(row.get(mapping.get("direction", ""), "") or "Не указано"))
                db.add(cert_type)
                db.flush()

            cert_number = str(row.get(mapping.get("certificate_number", ""), "") or "").strip() or None
            duplicate = None
            if cert_number:
                duplicate = db.scalar(
                    select(EmployeeCertificate).where(
                        EmployeeCertificate.employee_id == employee.id,
                        EmployeeCertificate.certificate_type_id == cert_type.id,
                        EmployeeCertificate.certificate_number == cert_number,
                    )
                )
            if duplicate:
                continue

            cert = EmployeeCertificate(
                employee_id=employee.id,
                certificate_type_id=cert_type.id,
                issuer=str(row.get(mapping.get("issuer", ""), "") or cert_type.issuer or ""),
                certificate_number=cert_number,
                issue_date=pd.to_datetime(row.get(mapping.get("issue_date", ""), None)).date() if mapping.get("issue_date") and pd.notna(row.get(mapping["issue_date"])) else None,
                expiry_date=pd.to_datetime(row.get(mapping.get("expiry_date", ""), None)).date() if mapping.get("expiry_date") and pd.notna(row.get(mapping["expiry_date"])) else None,
                is_tender_relevant=True,
                uploaded_by=user.id,
            )
            cert.status = calculate_certificate_status(cert)
            db.add(cert)
            imported_certificates += 1
        except Exception as exc:
            errors.append({"row": int(idx) + 2, "error": str(exc)})

    audit(db, user, "import_excel", "EmployeeCertificate", None, {"certificates": imported_certificates, "errors": len(errors)})
    db.commit()
    return {"imported_employees": imported_employees, "imported_certificates": imported_certificates, "skipped_rows": len(errors), "errors": errors}


def export_certificates_excel(certificates: list[EmployeeCertificate]) -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Certificates"
    ws.append(["Табельный номер", "ФИО", "Филиал", "Должность", "Сертификат", "Направление", "Номер", "Дата выдачи", "Дата окончания", "Статус", "Файл"])
    for cert in certificates:
        ws.append([
            cert.employee.personnel_number,
            cert.employee.full_name,
            cert.employee.branch.name if cert.employee.branch else "",
            cert.employee.position,
            cert.certificate_type.name if cert.certificate_type else cert.custom_certificate_name,
            cert.certificate_type.direction if cert.certificate_type else "",
            cert.certificate_number,
            cert.issue_date,
            cert.expiry_date,
            cert.status.value,
            "Да" if cert.file_path else "Нет",
        ])
    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def create_import_template() -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "Import"
    ws.append([
        "personnel_number",
        "full_name",
        "email",
        "phone",
        "position",
        "branch_name",
        "department_name",
        "city",
        "manager_name",
        "certificate_name",
        "direction",
        "issuer",
        "certificate_number",
        "issue_date",
        "expiry_date",
        "is_lifetime",
        "tags",
    ])
    ws.append(["100102", "Иванов Иван Иванович", "ivanov@example.kz", "+7 700 000 00 00", "Инженер ИБ", "Алматинский филиал", "Департамент ИТ", "Алматы", "Петров П.П.", "Cisco CCNA", "ИТ", "Cisco", "CCNA-123", "2025-01-15", "2028-01-15", "false", "network;tender"])
    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


CERTIFICATE_IMPORT_COLUMNS = [
    "personnel_number",
    "employee_full_name",
    "certificate_type_name",
    "custom_certificate_name",
    "direction",
    "category",
    "issuer",
    "certificate_number",
    "issue_date",
    "expiry_date",
    "is_lifetime",
    "status",
    "is_tender_relevant",
    "tags",
    "admin_comment",
]


def create_certificate_import_template() -> BytesIO:
    wb = Workbook()
    ws = wb.active
    ws.title = "certificates_import"
    ws.append(CERTIFICATE_IMPORT_COLUMNS)
    ws.append([
        "100001",
        "Иванов Иван Иванович",
        "Cisco CCNA",
        "",
        "ИТ",
        "Вендорский",
        "Cisco",
        "CCNA-2026-555",
        "2026-02-01",
        "2029-02-01",
        False,
        "pending_verification",
        True,
        "network;tender",
        "",
    ])
    header_fill = PatternFill("solid", fgColor="DFF2EB")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = f"A1:O2"
    for column in ws.columns:
        ws.column_dimensions[column[0].column_letter].width = min(max(len(str(cell.value or "")) for cell in column) + 3, 34)

    instructions = wb.create_sheet("instructions")
    instructions.append(["Колонка", "Что заполнять", "Обязательно"])
    help_rows = [
        ("personnel_number", "Табельный номер существующего сотрудника", "Да"),
        ("employee_full_name", "ФИО для контрольной проверки", "Нет"),
        ("certificate_type_name", "Название типа сертификата", "Да"),
        ("custom_certificate_name", "Нестандартное название сертификата", "Нет"),
        ("direction", "ИТ, Кибербезопасность, Охрана труда и т.д.", "Желательно"),
        ("category", "Вендорский, ISO, PMI и т.д.", "Нет"),
        ("issuer", "Выдавшая организация", "Нет"),
        ("certificate_number", "Номер сертификата", "Желательно"),
        ("issue_date", "Дата выдачи YYYY-MM-DD", "Нет"),
        ("expiry_date", "Дата окончания YYYY-MM-DD", "Нет"),
        ("is_lifetime", "true/false", "Нет"),
        ("status", "Обычно pending_verification", "Нет"),
        ("is_tender_relevant", "true/false", "Нет"),
        ("tags", "Теги через точку с запятой", "Нет"),
        ("admin_comment", "Комментарий администратора", "Нет"),
    ]
    for row in help_rows:
        instructions.append(row)
    for cell in instructions[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="FFF1D8")
    instructions.column_dimensions["A"].width = 28
    instructions.column_dimensions["B"].width = 64
    instructions.column_dimensions["C"].width = 16

    stream = BytesIO()
    wb.save(stream)
    stream.seek(0)
    return stream


def _as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in {"1", "true", "да", "yes"}


def _as_date(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return pd.to_datetime(value, errors="raise").date()


def parse_certificate_import(db: Session, upload: UploadFile) -> dict:
    workbook = load_workbook(upload.file, read_only=True, data_only=True)
    if "certificates_import" not in workbook.sheetnames:
        raise HTTPException(status_code=400, detail="В файле отсутствует лист certificates_import")
    ws = workbook["certificates_import"]
    values = list(ws.iter_rows(values_only=True))
    if not values:
        raise HTTPException(status_code=400, detail="Лист certificates_import пуст")
    headers = [str(value or "").strip() for value in values[0]]
    missing = {"personnel_number", "certificate_type_name"} - set(headers)
    if missing:
        raise HTTPException(status_code=400, detail=f"Отсутствуют обязательные колонки: {', '.join(sorted(missing))}")

    valid_rows: list[dict] = []
    errors: list[dict] = []
    duplicates: list[dict] = []
    for row_number, values_row in enumerate(values[1:], start=2):
        row = {headers[index]: values_row[index] if index < len(values_row) else None for index in range(len(headers))}
        if not any(value not in (None, "") for value in row.values()):
            continue
        try:
            personnel_number = str(row.get("personnel_number") or "").strip()
            type_name = str(row.get("certificate_type_name") or "").strip()
            if not personnel_number or not type_name:
                raise ValueError("Не заполнены personnel_number или certificate_type_name")
            employee = db.scalar(select(Employee).where(Employee.personnel_number == personnel_number))
            if not employee:
                raise ValueError(f"Сотрудник с табельным номером {personnel_number} не найден")
            if row.get("employee_full_name") and str(row["employee_full_name"]).strip().lower() != employee.full_name.strip().lower():
                raise ValueError("ФИО не соответствует табельному номеру")
            cert_type = db.scalar(select(CertificateType).where(
                or_(CertificateType.name == type_name, CertificateType.alternative_names.contains([type_name]))
            ))
            certificate_number = str(row.get("certificate_number") or "").strip() or None
            if cert_type and certificate_number:
                duplicate = db.scalar(select(EmployeeCertificate).where(
                    EmployeeCertificate.employee_id == employee.id,
                    EmployeeCertificate.certificate_type_id == cert_type.id,
                    EmployeeCertificate.certificate_number == certificate_number,
                ))
                if duplicate:
                    duplicates.append({"row": row_number, "certificate_id": duplicate.id, "reason": "Дубликат сертификата"})
                    continue
            status_raw = str(row.get("status") or "pending_verification").strip()
            if status_raw not in {status.value for status in CertificateStatus}:
                raise ValueError(f"Недопустимый статус: {status_raw}")
            normalized = {
                "row": row_number,
                "employee_id": employee.id,
                "personnel_number": personnel_number,
                "certificate_type_id": cert_type.id if cert_type else None,
                "certificate_type_name": type_name,
                "custom_certificate_name": str(row.get("custom_certificate_name") or "").strip() or None,
                "direction": str(row.get("direction") or "Не указано").strip(),
                "category": str(row.get("category") or "").strip() or None,
                "issuer": str(row.get("issuer") or "").strip() or None,
                "certificate_number": certificate_number,
                "issue_date": _as_date(row.get("issue_date")),
                "expiry_date": _as_date(row.get("expiry_date")),
                "is_lifetime": _as_bool(row.get("is_lifetime")),
                "status": status_raw,
                "is_tender_relevant": _as_bool(row.get("is_tender_relevant")),
                "tags": [tag.strip() for tag in str(row.get("tags") or "").split(";") if tag.strip()],
                "admin_comment": str(row.get("admin_comment") or "").strip() or None,
            }
            if normalized["is_lifetime"]:
                normalized["expiry_date"] = None
            valid_rows.append(normalized)
        except Exception as exc:
            errors.append({"row": row_number, "error": str(exc)})
    return {"valid_rows": valid_rows, "errors": errors, "duplicates": duplicates}


def commit_certificate_import(db: Session, upload: UploadFile, user: User) -> dict:
    preview = parse_certificate_import(db, upload)
    imported = 0
    created_types = 0
    for row in preview["valid_rows"]:
        cert_type = db.get(CertificateType, row["certificate_type_id"]) if row["certificate_type_id"] else None
        if not cert_type:
            cert_type = CertificateType(
                name=row["certificate_type_name"],
                direction=row["direction"],
                category=row["category"],
                issuer=row["issuer"],
                source="excel_import",
            )
            db.add(cert_type)
            db.flush()
            created_types += 1
        cert = EmployeeCertificate(
            employee_id=row["employee_id"],
            certificate_type_id=cert_type.id,
            custom_certificate_name=row["custom_certificate_name"],
            issuer=row["issuer"] or cert_type.issuer,
            certificate_number=row["certificate_number"],
            issue_date=row["issue_date"],
            expiry_date=row["expiry_date"],
            is_lifetime=row["is_lifetime"],
            status=CertificateStatus(row["status"]),
            uploaded_by=user.id,
            admin_comment=row["admin_comment"],
            is_tender_relevant=row["is_tender_relevant"],
            tags=row["tags"],
        )
        if cert.status == CertificateStatus.draft:
            cert.status = calculate_certificate_status(cert)
        db.add(cert)
        imported += 1
    audit(db, user, "import_certificate_template", "EmployeeCertificate", None, {
        "imported": imported,
        "created_types": created_types,
        "errors": len(preview["errors"]),
        "duplicates": len(preview["duplicates"]),
    })
    db.commit()
    return {
        "imported_certificates": imported,
        "created_certificate_types": created_types,
        "skipped_rows": len(preview["errors"]) + len(preview["duplicates"]),
        "errors": preview["errors"],
        "duplicates": preview["duplicates"],
    }


def create_selection_zip(db: Session, selection: TenderSelection) -> BytesIO:
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as zip_file:
        for item in selection.items:
            cert = db.get(EmployeeCertificate, item.employee_certificate_id)
            if cert and cert.file_path and Path(cert.file_path).exists():
                zip_file.write(cert.file_path, arcname=f"{cert.employee.personnel_number}_{Path(cert.file_path).name}")
    stream.seek(0)
    return stream
