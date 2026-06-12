from datetime import date

from sqlalchemy import select

from app.db import SessionLocal
from app.models import Branch, CertificateStatus, CertificateType, Department, Employee, EmployeeCertificate, User
from app.security import hash_password


def seed() -> None:
    db = SessionLocal()
    try:
        if db.scalar(select(User).where(User.email == "admin@telecom.local")):
            return

        branches = [
            Branch(name="Алматинский филиал", region="Юг", city="Алматы", manager_name="Абдрахманов Нурлан"),
            Branch(name="Астанинский филиал", region="Центр", city="Астана", manager_name="Сейсенова Айгуль"),
            Branch(name="Западный филиал", region="Запад", city="Актобе", manager_name="Ким Сергей"),
        ]
        db.add_all(branches)
        db.flush()

        departments = [
            Department(name="Департамент ИТ", branch_id=branches[0].id, manager_name="Петров Петр"),
            Department(name="Служба охраны труда", branch_id=branches[0].id, manager_name="Ибраева Дина"),
            Department(name="Департамент кибербезопасности", branch_id=branches[1].id, manager_name="Ахметов Ерлан"),
        ]
        db.add_all(departments)
        db.flush()

        users = [
            User(email="admin@telecom.local", full_name="Администратор КУ", role="admin", hashed_password=hash_password("admin123")),
            User(email="university@telecom.local", full_name="Специалист корпоративного университета", role="corporate_university", hashed_password=hash_password("admin123")),
            User(email="branch@telecom.local", full_name="Руководитель филиала", role="branch_manager", branch_id=branches[0].id, hashed_password=hash_password("admin123")),
            User(email="tender@telecom.local", full_name="Тендерный отдел", role="tender_department", hashed_password=hash_password("admin123")),
        ]
        db.add_all(users)

        employees = [
            Employee(personnel_number="100001", full_name="Иванов Иван Иванович", email="ivanov@telecom.local", phone="+7 701 111 11 11", position="Сетевой инженер", branch_id=branches[0].id, department_id=departments[0].id, city="Алматы", manager_name="Петров Петр", source="seed"),
            Employee(personnel_number="100002", full_name="Смагулова Алия Ермековна", email="smagulova@telecom.local", phone="+7 702 222 22 22", position="Специалист по охране труда", branch_id=branches[0].id, department_id=departments[1].id, city="Алматы", manager_name="Ибраева Дина", source="seed"),
            Employee(personnel_number="100003", full_name="Кузнецов Дмитрий Олегович", email="kuznetsov@telecom.local", phone="+7 705 333 33 33", position="Аналитик ИБ", branch_id=branches[1].id, department_id=departments[2].id, city="Астана", manager_name="Ахметов Ерлан", source="seed"),
        ]
        db.add_all(employees)
        db.flush()

        types = [
            CertificateType(name="Cisco CCNA", alternative_names=["CCNA Routing and Switching"], direction="ИТ", category="Вендорский", issuer="Cisco", default_validity_months=36, is_required_for_tenders=True),
            CertificateType(name="ISO 45001 Внутренний аудитор", alternative_names=[], direction="Охрана труда", category="ISO", issuer="TUV", default_validity_months=36, is_required_for_tenders=True),
            CertificateType(name="CISM", alternative_names=["Certified Information Security Manager"], direction="Кибербезопасность", category="Международный", issuer="ISACA", default_validity_months=36, is_required_for_tenders=True),
            CertificateType(name="PMP", alternative_names=["Project Management Professional"], direction="Проектное управление", category="PMI", issuer="PMI", default_validity_months=36, is_required_for_tenders=True),
        ]
        db.add_all(types)
        db.flush()

        certs = [
            EmployeeCertificate(employee_id=employees[0].id, certificate_type_id=types[0].id, issuer="Cisco", certificate_number="CCNA-2025-001", issue_date=date(2025, 1, 15), expiry_date=date(2028, 1, 15), status=CertificateStatus.active, is_tender_relevant=True, uploaded_by=users[0].id),
            EmployeeCertificate(employee_id=employees[1].id, certificate_type_id=types[1].id, issuer="TUV", certificate_number="ISO45-889", issue_date=date(2024, 9, 1), expiry_date=date(2026, 8, 31), status=CertificateStatus.active, is_tender_relevant=True, uploaded_by=users[1].id),
            EmployeeCertificate(employee_id=employees[2].id, certificate_type_id=types[2].id, issuer="ISACA", certificate_number="CISM-777", issue_date=date(2023, 5, 10), expiry_date=date(2026, 6, 15), status=CertificateStatus.expiring_soon, is_tender_relevant=True, uploaded_by=users[1].id),
        ]
        db.add_all(certs)
        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
