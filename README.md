# Реестр сертификатов сотрудников

MVP веб-приложения для учета сертификатов сотрудников крупной телеком-компании: загрузка Excel, единый реестр, контроль сроков действия, базовая ролевая модель, тендерные подборки и экспорт.

## Стек

- Backend: FastAPI, SQLAlchemy 2, Alembic
- Frontend: React + Vite
- Database: PostgreSQL
- Auth: JWT + роли
- File storage: локальная папка `backend/storage`
- Import/export: Excel через `pandas` и `openpyxl`

## Быстрый запуск

```bash
docker compose up --build
```

После запуска:

- Frontend: http://localhost:5173
- Backend API: http://localhost:8000/docs
- Healthcheck: http://localhost:8000/health

Демо-пользователи, пароль у всех `admin123`:

- `admin@telecom.local` - администратор корпоративного университета
- `university@telecom.local` - сотрудник корпоративного университета
- `branch@telecom.local` - руководитель филиала
- `tender@telecom.local` - тендерный отдел

## Структура

```text
backend/
  alembic/                 # миграции БД
  app/
    main.py                # FastAPI endpoints
    models.py              # SQLAlchemy модели
    schemas.py             # Pydantic схемы
    services.py            # импорт, экспорт, файлы, статусы
    deps.py                # JWT и роли
    seed.py                # демо-данные
frontend/
  src/
    main.jsx               # React MVP интерфейс
    styles.css             # стили
docker-compose.yml
```

## Реализовано в MVP

- Авторизация JWT.
- Роли: администратор, корпоративный университет, руководитель филиала, тендерный отдел, сотрудник.
- Сущности: филиалы, подразделения, пользователи, сотрудники, типы сертификатов, сертификаты сотрудников, тендерные подборки, аудит.
- Реестр сертификатов с поиском, фильтрами и экспортом Excel.
- Карточки сотрудников через API и список сотрудников в интерфейсе.
- Загрузка файлов сертификатов PDF/JPG/PNG в локальное хранилище.
- Проверка сертификатов администратором через API.
- Автоматический расчет статусов `active`, `expiring_soon`, `expired`, `lifetime`, `pending_verification`, `rejected`.
- Импорт Excel с сопоставлением колонок на backend и упрощенной загрузкой из UI.
- Шаблон Excel: кнопка "Скачать шаблон" в интерфейсе или `GET /api/v1/import/template`.
- Тендерные подборки: создание, поиск подходящих сертификатов, добавление, экспорт Excel и ZIP файлов через API.
- Дашборд: totals, статусы, разбивка по филиалам и направлениям.
- AuditLog для ключевых действий.

## Основные API

- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `GET /api/v1/dashboard`
- `GET /api/v1/employees`
- `POST /api/v1/employees`
- `GET /api/v1/certificates`
- `POST /api/v1/certificates`
- `POST /api/v1/certificates/{id}/file`
- `POST /api/v1/certificates/{id}/verify`
- `GET /api/v1/certificates/export`
- `POST /api/v1/import/preview`
- `POST /api/v1/import/commit`
- `GET /api/v1/import/template`
- `GET /api/v1/import/certificates/template`
- `POST /api/v1/import/certificates/preview`
- `POST /api/v1/import/certificates/commit`
- `POST /api/v1/branches`
- `PATCH /api/v1/branches/{id}`
- `DELETE /api/v1/branches/{id}`
- `POST /api/v1/certificate-types`
- `PATCH /api/v1/certificate-types/{id}`
- `DELETE /api/v1/certificate-types/{id}`
- `POST /api/v1/integrations/corporate/sync`
- `POST /api/v1/tenders`
- `GET /api/v1/tenders/{id}/matches`
- `POST /api/v1/tenders/{id}/items/{certificate_id}`
- `GET /api/v1/tenders/{id}/export`
- `GET /api/v1/tenders/{id}/files.zip`

## Excel-импорт

Минимальные обязательные колонки:

- `personnel_number`
- `full_name`
- `branch_name`
- `certificate_name`

Рекомендуемые колонки:

- `email`
- `phone`
- `position`
- `department_name`
- `city`
- `manager_name`
- `direction`
- `issuer`
- `certificate_number`
- `issue_date`
- `expiry_date`
- `is_lifetime`
- `tags`

Даты указываются в формате `YYYY-MM-DD`.

### Отдельный шаблон сертификатов

`GET /api/v1/import/certificates/template` формирует настоящий `.xlsx` с листами:

- `certificates_import` - строки для загрузки;
- `instructions` - описание колонок.

Перед записью используйте `POST /api/v1/import/certificates/preview`. Он возвращает корректные строки, ошибки и дубли. После проверки тот же файл передается в `POST /api/v1/import/certificates/commit`.

Сотрудник определяется по `personnel_number`. Неизвестные сотрудники не создаются автоматически и попадают в ошибки импорта. Новый тип сертификата может быть создан из данных шаблона.

## Локальный запуск без Docker

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
set DATABASE_URL=postgresql+psycopg://cert_user:cert_password@localhost:5432/cert_registry
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Что стоит добавить после MVP

- Полноценный UI для создания и проверки сертификатов.
- Расширенный мастер сопоставления колонок Excel.
- Таблицы тендерных подборок в интерфейсе.
- S3/MinIO вместо локального хранилища.
- LDAP/SSO.
- Фоновые задачи для ежедневного пересчета статусов и уведомлений.
- Постраничная навигация и полнотекстовый поиск для 18 000+ сотрудников.
