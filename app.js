const STORAGE_KEY = "telecom_cert_registry_demo_v1";

const seed = {
  user: { name: "Администратор корпоративного университета", role: "admin", email: "admin@telecom.local" },
  branches: [
    { id: 1, name: "Алматинский филиал", region: "Юг", city: "Алматы", manager: "Абдрахманов Нурлан" },
    { id: 2, name: "Астанинский филиал", region: "Центр", city: "Астана", manager: "Сейсенова Айгуль" },
    { id: 3, name: "Западный филиал", region: "Запад", city: "Актобе", manager: "Ким Сергей" },
  ],
  employees: [
    { id: 1, personnel_number: "100001", full_name: "Иванов Иван Иванович", email: "ivanov@telecom.local", phone: "+7 701 111 11 11", position: "Сетевой инженер", branch_id: 1, department: "Департамент ИТ", city: "Алматы", manager_name: "Петров Петр", employment_status: "active" },
    { id: 2, personnel_number: "100002", full_name: "Смагулова Алия Ермековна", email: "smagulova@telecom.local", phone: "+7 702 222 22 22", position: "Специалист по охране труда", branch_id: 1, department: "Служба охраны труда", city: "Алматы", manager_name: "Ибраева Дина", employment_status: "active" },
    { id: 3, personnel_number: "100003", full_name: "Кузнецов Дмитрий Олегович", email: "kuznetsov@telecom.local", phone: "+7 705 333 33 33", position: "Аналитик ИБ", branch_id: 2, department: "Департамент кибербезопасности", city: "Астана", manager_name: "Ахметов Ерлан", employment_status: "active" },
  ],
  types: [
    { id: 1, name: "Cisco CCNA", direction: "ИТ", category: "Вендорский", issuer: "Cisco", tender: true },
    { id: 2, name: "ISO 45001 Внутренний аудитор", direction: "Охрана труда", category: "ISO", issuer: "TUV", tender: true },
    { id: 3, name: "CISM", direction: "Кибербезопасность", category: "Международный", issuer: "ISACA", tender: true },
    { id: 4, name: "PMP", direction: "Проектное управление", category: "PMI", issuer: "PMI", tender: true },
  ],
  certificates: [
    { id: 1, employee_id: 1, type_id: 1, number: "CCNA-2025-001", issue_date: "2025-01-15", expiry_date: "2028-01-15", is_lifetime: false, status: "active", file: "certificate.pdf", tender: true, tags: "network;tender" },
    { id: 2, employee_id: 2, type_id: 2, number: "ISO45-889", issue_date: "2024-09-01", expiry_date: "2026-08-31", is_lifetime: false, status: "expiring_soon", file: "", tender: true, tags: "safety" },
    { id: 3, employee_id: 3, type_id: 3, number: "CISM-777", issue_date: "2023-05-10", expiry_date: "2026-06-15", is_lifetime: false, status: "expiring_soon", file: "", tender: true, tags: "security" },
  ],
  tenders: [
    { id: 1, tender_name: "Модернизация магистральной сети", customer_name: "Национальный оператор", tender_number: "T-2026-001", required: [1, 3], status: "draft", comment: "Нужны сетевые и ИБ сертификаты", items: [1, 3] },
  ],
  integration: {
    enabled: false,
    system: "Корпоративная БД / HR",
    dbType: "PostgreSQL",
    host: "corp-db.company.local",
    database: "hr_core",
    schema: "public",
    branchesView: "v_branches",
    employeesView: "v_employees",
    certificateTypesView: "v_certificate_types",
    authMode: "service_account",
    lastSync: "",
  },
  audit: [],
};

let state = load();
let loggedIn = localStorage.getItem("telecom_demo_logged_in") === "1";
let tab = "dashboard";
let filters = { q: "", status: "", direction: "", branch: "" };
let notice = "";

function load() {
  const raw = localStorage.getItem(STORAGE_KEY);
  return raw ? JSON.parse(raw) : structuredClone(seed);
}

function save() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
}

function branchName(id) {
  return state.branches.find((b) => b.id === Number(id))?.name || "";
}

function certType(id) {
  return state.types.find((t) => t.id === Number(id)) || {};
}

function employee(id) {
  return state.employees.find((e) => e.id === Number(id)) || {};
}

function calcStatus(cert) {
  if (cert.status === "rejected" || cert.status === "pending_verification") return cert.status;
  if (cert.is_lifetime) return "lifetime";
  if (!cert.expiry_date) return "draft";
  const today = new Date();
  const expiry = new Date(`${cert.expiry_date}T00:00:00`);
  const days = Math.ceil((expiry - today) / 86400000);
  if (days < 0) return "expired";
  if (days <= 90) return "expiring_soon";
  return "active";
}

function refreshStatuses() {
  state.certificates.forEach((c) => c.status = calcStatus(c));
}

function stats() {
  refreshStatuses();
  const byBranch = state.branches.map((b) => ({ name: b.name, count: state.employees.filter((e) => e.branch_id === b.id).length }));
  const directions = [...new Set(state.types.map((t) => t.direction))].map((direction) => ({
    name: direction,
    count: state.certificates.filter((c) => certType(c.type_id).direction === direction).length,
  }));
  return {
    totalEmployees: state.employees.length,
    totalCertificates: state.certificates.length,
    active: state.certificates.filter((c) => ["active", "lifetime"].includes(c.status)).length,
    expired: state.certificates.filter((c) => c.status === "expired").length,
    expiring: state.certificates.filter((c) => c.status === "expiring_soon").length,
    byBranch,
    directions,
  };
}

function filteredCertificates() {
  refreshStatuses();
  return state.certificates.filter((c) => {
    const e = employee(c.employee_id);
    const t = certType(c.type_id);
    const hay = [e.full_name, e.personnel_number, e.position, branchName(e.branch_id), e.department, t.name, t.direction, c.number, c.tags].join(" ").toLowerCase();
    return (!filters.q || hay.includes(filters.q.toLowerCase()))
      && (!filters.status || c.status === filters.status)
      && (!filters.direction || t.direction === filters.direction)
      && (!filters.branch || String(e.branch_id) === filters.branch);
  });
}

function render() {
  const app = document.getElementById("app");
  if (!loggedIn) {
    app.innerHTML = `
      <main class="login">
        <section class="login-panel">
          <div class="brand"><div class="mark">CH</div><div><h1>Реестр сертификатов</h1><p class="muted">Телеком-компания</p></div></div>
          <form class="form" onsubmit="login(event)">
            <label>Email<input id="email" value="admin@telecom.local"></label>
            <label>Пароль<input id="password" type="password" value="admin123"></label>
            <button class="primary">Войти</button>
          </form>
          <p class="muted" style="margin-top:16px">Демо-доступ: admin@telecom.local / admin123</p>
        </section>
      </main>`;
    return;
  }

  app.innerHTML = `
    <div class="shell">
      <aside class="sidebar">
        <div class="logo">CertHub</div>
        ${navButton("dashboard", "Дашборд")}
        ${navButton("certificates", "Сертификаты")}
        ${navButton("dictionaries", "Справочники")}
        ${navButton("employees", "Сотрудники")}
        ${navButton("tenders", "Тендеры")}
        ${navButton("import", "Импорт")}
        <button onclick="logout()">Выйти</button>
      </aside>
      <main class="content">
        <header class="topbar">
          <div><h1>${title()}</h1><p class="muted">${state.user.name} · ${state.user.role}</p></div>
          <div class="actions"><button onclick="resetDemo()">Сбросить демо</button></div>
        </header>
        ${notice ? `<div class="notice">${notice}</div>` : ""}
        ${view()}
      </main>
    </div>`;
}

function navButton(id, label) {
  return `<button class="${tab === id ? "active" : ""}" onclick="tab='${id}'; notice=''; render()">${label}</button>`;
}

function title() {
  return { dashboard: "Операционный обзор", certificates: "Реестр сертификатов", dictionaries: "Справочники", employees: "Сотрудники", tenders: "Тендерные подборки", import: "Импорт Excel/CSV" }[tab];
}

function view() {
  if (tab === "dashboard") return dashboardView();
  if (tab === "certificates") return certificatesView();
  if (tab === "dictionaries") return dictionariesView();
  if (tab === "employees") return employeesView();
  if (tab === "tenders") return tendersView();
  return importView();
}

function dashboardView() {
  const s = stats();
  return `
    <section class="metrics">
      ${metric("Сотрудников", s.totalEmployees)}
      ${metric("Сертификатов", s.totalCertificates)}
      ${metric("Действующих", s.active)}
      ${metric("Истекли", s.expired, "danger")}
      ${metric("Истекают 90 дней", s.expiring, "warn")}
    </section>
    <section class="grid2">
      ${breakdown("По филиалам", s.byBranch)}
      ${breakdown("По направлениям", s.directions)}
    </section>`;
}

function metric(label, value, tone = "") {
  return `<article class="metric ${tone}"><span>${label}</span><strong>${value}</strong></article>`;
}

function breakdown(title, rows) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return `<section class="panel"><h2>${title}</h2>${rows.map((r) => `
    <div class="bar"><span>${r.name}</span><div class="bar-track"><div class="bar-fill" style="width:${r.count / max * 100}%"></div></div><b>${r.count}</b></div>
  `).join("")}</section>`;
}

function certificatesView() {
  const directions = [...new Set(state.types.map((t) => t.direction))];
  return `
    <section class="toolbar">
      <input class="search" placeholder="ФИО, табельный номер, сертификат, направление" value="${escapeHtml(filters.q)}" oninput="filters.q=this.value; render()">
      <select onchange="filters.status=this.value; render()"><option value="">Все статусы</option>${["draft","pending_verification","active","expiring_soon","expired","rejected","lifetime"].map((s) => `<option ${filters.status === s ? "selected" : ""}>${s}</option>`).join("")}</select>
      <select onchange="filters.direction=this.value; render()"><option value="">Все направления</option>${directions.map((d) => `<option ${filters.direction === d ? "selected" : ""}>${d}</option>`).join("")}</select>
      <select onchange="filters.branch=this.value; render()"><option value="">Все филиалы</option>${state.branches.map((b) => `<option value="${b.id}" ${filters.branch === String(b.id) ? "selected" : ""}>${b.name}</option>`).join("")}</select>
      <button onclick="openCertificateModal()">Точечно загрузить сертификат</button>
      <button onclick="downloadCertificateOnlyTemplate()">Скачать Excel-шаблон сертификатов</button>
      <label class="file-button primary">Загрузить Excel-шаблон сертификатов<input type="file" accept=".xls,.xml,application/vnd.ms-excel,text/xml" onchange="importCertificateTemplate(this.files[0])"></label>
      <button onclick="exportCertificates()">Экспорт CSV</button>
    </section>
    <section class="table-wrap">${certTable(filteredCertificates())}</section>`;
}

function certTable(rows) {
  return `<table><thead><tr><th>Сотрудник</th><th>Филиал</th><th>Сертификат</th><th>Направление</th><th>Срок</th><th>Статус</th><th>Файл</th><th></th></tr></thead><tbody>
    ${rows.map((c) => {
      const e = employee(c.employee_id);
      const t = certType(c.type_id);
      return `<tr>
        <td><b>${e.full_name}</b><small>${e.personnel_number} · ${e.position || ""}</small></td>
        <td>${branchName(e.branch_id)}<small>${e.department || ""}</small></td>
        <td>${t.name || c.custom_name || ""}<small>${c.number || ""}</small></td>
        <td>${t.direction || ""}</td>
        <td>${c.is_lifetime ? "Бессрочно" : c.expiry_date || "Не указан"}</td>
        <td><span class="badge ${c.status}">${c.status}</span></td>
        <td>${c.fileData ? `<button onclick="openStoredFile(${c.id})">${c.file || "Открыть"}</button>` : (c.file || "Нет")}</td>
        <td><button onclick="verifyCert(${c.id}, true)">✓</button><button onclick="verifyCert(${c.id}, false)">×</button></td>
      </tr>`;
    }).join("")}
  </tbody></table>`;
}

function employeesView() {
  return `<section class="toolbar"><button onclick="openEmployeeModal()">Добавить сотрудника</button><button onclick="exportEmployees()">Экспорт CSV</button></section>
    <section class="table-wrap"><table><thead><tr><th>ФИО</th><th>Филиал</th><th>Подразделение</th><th>Должность</th><th>Город</th><th>Сертификаты</th></tr></thead><tbody>
    ${state.employees.map((e) => `<tr><td><b>${e.full_name}</b><small>${e.personnel_number} · ${e.email || ""}</small></td><td>${branchName(e.branch_id)}</td><td>${e.department || ""}</td><td>${e.position || ""}</td><td>${e.city || ""}</td><td>${state.certificates.filter((c) => c.employee_id === e.id).length}</td></tr>`).join("")}
    </tbody></table></section>`;
}

function dictionariesView() {
  return `
    <section class="toolbox">
      <h2>Источник корпоративных справочников</h2>
      <p class="muted">Здесь задается схема будущей интеграции: филиалы, сотрудники и справочник типов сертификатов могут подтягиваться из корпоративной БД или HR-системы. В демо данные сохраняются локально, но поля соответствуют настройкам реального коннектора.</p>
      <form class="form-grid" onsubmit="saveIntegration(event)">
        <label>Система-источник<input name="system" value="${escapeHtml(state.integration.system)}"></label>
        <label>Тип БД<select name="dbType">${["PostgreSQL","MS SQL Server","Oracle","REST API","1C/OData"].map((x) => `<option ${state.integration.dbType === x ? "selected" : ""}>${x}</option>`)}</select></label>
        <label>Host / endpoint<input name="host" value="${escapeHtml(state.integration.host)}"></label>
        <label>База данных<input name="database" value="${escapeHtml(state.integration.database)}"></label>
        <label>Schema<input name="schema" value="${escapeHtml(state.integration.schema)}"></label>
        <label>Auth mode<select name="authMode">${["service_account","sso_token","api_key","read_only_db_user"].map((x) => `<option ${state.integration.authMode === x ? "selected" : ""}>${x}</option>`)}</select></label>
        <label>View филиалов<input name="branchesView" value="${escapeHtml(state.integration.branchesView)}"></label>
        <label>View сотрудников<input name="employeesView" value="${escapeHtml(state.integration.employeesView)}"></label>
        <label>View типов сертификатов<input name="certificateTypesView" value="${escapeHtml(state.integration.certificateTypesView)}"></label>
        <label><input type="checkbox" name="enabled" ${state.integration.enabled ? "checked" : ""}> Включить синхронизацию справочников</label>
        <div class="actions full">
          <button class="primary">Сохранить настройки</button>
          <button type="button" onclick="testCorporateConnection()">Проверить подключение</button>
          <button type="button" onclick="syncCorporateDictionaries()">Синхронизировать демо</button>
        </div>
      </form>
      <p class="muted" style="margin-top:12px">Последняя синхронизация: ${state.integration.lastSync || "еще не выполнялась"}</p>
    </section>

    <section class="grid2" style="margin-top:18px">
      <article class="panel">
        <div class="topbar"><div><h2>Филиалы</h2><p class="muted">Заполняются вручную или из ${escapeHtml(state.integration.branchesView)}</p></div><button onclick="openBranchModal()">Добавить</button></div>
        <div class="table-wrap">${branchesTable()}</div>
      </article>
      <article class="panel">
        <div class="topbar"><div><h2>Типы сертификатов</h2><p class="muted">Заполняются вручную или из ${escapeHtml(state.integration.certificateTypesView)}</p></div><button onclick="openTypeModal()">Добавить</button></div>
        <div class="table-wrap">${typesTable()}</div>
      </article>
    </section>

    <section class="panel" style="margin-top:18px">
      <div class="topbar"><div><h2>Сотрудники</h2><p class="muted">Основной справочник сотрудников, потенциальный источник: ${escapeHtml(state.integration.employeesView)}</p></div><button onclick="openEmployeeModal()">Добавить</button></div>
      <div class="table-wrap">${employeesDictionaryTable()}</div>
    </section>`;
}

function branchesTable() {
  return `<table><thead><tr><th>ID</th><th>Филиал</th><th>Регион</th><th>Город</th><th>Руководитель</th><th>Источник</th><th></th></tr></thead><tbody>
    ${state.branches.map((b) => `<tr><td>${b.id}</td><td><b>${b.name}</b></td><td>${b.region || ""}</td><td>${b.city || ""}</td><td>${b.manager || ""}</td><td>${b.source || "manual/seed"}</td><td><button onclick="deleteBranch(${b.id})">Удалить</button></td></tr>`).join("")}
  </tbody></table>`;
}

function typesTable() {
  return `<table><thead><tr><th>ID</th><th>Название</th><th>Направление</th><th>Категория</th><th>Выдавшая организация</th><th>Тендерный</th><th>Источник</th><th></th></tr></thead><tbody>
    ${state.types.map((t) => `<tr><td>${t.id}</td><td><b>${t.name}</b></td><td>${t.direction || ""}</td><td>${t.category || ""}</td><td>${t.issuer || ""}</td><td>${t.tender ? "Да" : "Нет"}</td><td>${t.source || "manual/seed"}</td><td><button onclick="deleteCertificateType(${t.id})">Удалить</button></td></tr>`).join("")}
  </tbody></table>`;
}

function employeesDictionaryTable() {
  return `<table><thead><tr><th>Табельный</th><th>ФИО</th><th>Email</th><th>Филиал</th><th>Подразделение</th><th>Должность</th><th>Источник</th><th></th></tr></thead><tbody>
    ${state.employees.map((e) => `<tr><td>${e.personnel_number}</td><td><b>${e.full_name}</b></td><td>${e.email || ""}</td><td>${branchName(e.branch_id)}</td><td>${e.department || ""}</td><td>${e.position || ""}</td><td>${e.source || "manual/seed"}</td><td><button onclick="deleteEmployee(${e.id})">Удалить</button></td></tr>`).join("")}
  </tbody></table>`;
}

function tendersView() {
  return `<section class="toolbar"><button onclick="openTenderModal()">Создать подборку</button><button onclick="exportTender()">Экспорт текущей CSV</button></section>
    <section class="grid2">${state.tenders.map((t) => {
      const matches = state.certificates.filter((c) => t.required.includes(c.type_id) && ["active","expiring_soon","lifetime"].includes(c.status));
      return `<article class="panel"><h2>${t.tender_name}</h2><p class="muted">${t.customer_name || ""} · ${t.tender_number || ""}</p><p>${t.comment || ""}</p><p><b>Требуется:</b> ${t.required.map((id) => certType(id).name).join(", ")}</p><p><b>Подходящих сертификатов:</b> ${matches.length}</p><div class="table-wrap">${certTable(matches)}</div></article>`;
    }).join("")}</section>`;
}

function importView() {
  return `<section class="toolbox">
    <h2>Импорт сотрудников и сертификатов</h2>
    <p class="muted">Скачайте Excel-шаблон: в нем есть отдельные колонки, пример заполнения и лист с описанием полей. После заполнения сохраните файл как CSV UTF-8 с разделителем точка с запятой или загрузите данные точечно через реестр сертификатов.</p>
    <div class="actions">
      <button onclick="downloadExcelTemplate()">Скачать Excel-шаблон</button>
      <button onclick="downloadTemplate()">Скачать CSV-шаблон</button>
      <label class="file-button primary">Загрузить Excel-шаблон<input type="file" accept=".xls,.html,text/html" onchange="importExcelTemplate(this.files[0])"></label>
      <label class="file-button">Загрузить CSV<input type="file" accept=".csv,text/csv" onchange="importCsv(this.files[0])"></label>
    </div>
    <div style="margin-top:18px" class="table-wrap">
      <table>
        <thead><tr><th>Колонка</th><th>Что заполнять</th><th>Обязательно</th></tr></thead>
        <tbody>
          ${fieldHelpRows().map((r) => `<tr><td><b>${r[0]}</b></td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join("")}
        </tbody>
      </table>
    </div>
  </section>`;
}

function login(event) {
  event.preventDefault();
  localStorage.setItem("telecom_demo_logged_in", "1");
  loggedIn = true;
  render();
}

function logout() {
  localStorage.removeItem("telecom_demo_logged_in");
  loggedIn = false;
  render();
}

function resetDemo() {
  state = structuredClone(seed);
  save();
  notice = "Демо-данные восстановлены.";
  render();
}

function openEmployeeModal() {
  document.body.insertAdjacentHTML("beforeend", `<div class="overlay" onclick="closeModal(event)"><form class="modal form" onclick="event.stopPropagation()" onsubmit="addEmployee(event)">
    <h2>Новый сотрудник</h2><div class="form-grid">
      <label>Табельный номер<input name="personnel_number" required></label>
      <label>ФИО<input name="full_name" required></label>
      <label>Email<input name="email"></label>
      <label>Телефон<input name="phone"></label>
      <label>Должность<input name="position"></label>
      <label>Филиал<select name="branch_id">${state.branches.map((b) => `<option value="${b.id}">${b.name}</option>`)}</select></label>
      <label>Подразделение<input name="department"></label>
      <label>Город<input name="city"></label>
      <label class="full">Руководитель<input name="manager_name"></label>
    </div><div class="actions"><button class="primary">Сохранить</button><button type="button" onclick="removeModal()">Отмена</button></div>
  </form></div>`);
}

function openBranchModal() {
  document.body.insertAdjacentHTML("beforeend", `<div class="overlay" onclick="closeModal(event)"><form class="modal form" onclick="event.stopPropagation()" onsubmit="addBranch(event)">
    <h2>Новый филиал</h2><div class="form-grid">
      <label>Название филиала<input name="name" required></label>
      <label>Регион<input name="region"></label>
      <label>Город<input name="city"></label>
      <label>Руководитель<input name="manager"></label>
    </div><div class="actions"><button class="primary">Сохранить</button><button type="button" onclick="removeModal()">Отмена</button></div>
  </form></div>`);
}

function addBranch(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  state.branches.push({ id: nextId(state.branches), ...data, source: "manual" });
  save();
  removeModal();
  notice = "Филиал добавлен в справочник.";
  tab = "dictionaries";
  render();
}

function openTypeModal() {
  document.body.insertAdjacentHTML("beforeend", `<div class="overlay" onclick="closeModal(event)"><form class="modal form" onclick="event.stopPropagation()" onsubmit="addCertificateType(event)">
    <h2>Новый тип сертификата</h2><div class="form-grid">
      <label>Название<input name="name" required></label>
      <label>Направление<input name="direction" required placeholder="ИТ, Кибербезопасность"></label>
      <label>Категория<input name="category" placeholder="Вендорский, ISO, PMI"></label>
      <label>Выдавшая организация<input name="issuer" placeholder="Cisco, ISACA, PMI"></label>
      <label>Срок действия, месяцев<input type="number" name="validity" min="0"></label>
      <label><input type="checkbox" name="tender" checked> Используется для тендеров</label>
    </div><div class="actions"><button class="primary">Сохранить</button><button type="button" onclick="removeModal()">Отмена</button></div>
  </form></div>`);
}

function addCertificateType(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  state.types.push({
    id: nextId(state.types),
    name: data.name,
    direction: data.direction,
    category: data.category,
    issuer: data.issuer,
    validity: data.validity,
    tender: Boolean(data.tender),
    source: "manual",
  });
  save();
  removeModal();
  notice = "Тип сертификата добавлен в справочник.";
  tab = "dictionaries";
  render();
}

function addEmployee(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  state.employees.push({ id: nextId(state.employees), ...data, branch_id: Number(data.branch_id), employment_status: "active", source: "manual" });
  save();
  removeModal();
  notice = "Сотрудник добавлен.";
  render();
}

function saveIntegration(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  state.integration = { ...state.integration, ...data, enabled: Boolean(data.enabled) };
  save();
  notice = "Настройки источника корпоративных справочников сохранены.";
  render();
}

function testCorporateConnection() {
  notice = "Демо-проверка: настройки валидны. В промышленной версии backend выполнит read-only подключение к корпоративной БД и проверит доступ к view.";
  render();
}

function syncCorporateDictionaries() {
  const branch = upsertByName(state.branches, {
    id: nextId(state.branches),
    name: "Северный филиал",
    region: "Север",
    city: "Петропавловск",
    manager: "Омарова Жанна",
    source: "corporate_db",
  });
  upsertByName(state.types, {
    id: nextId(state.types),
    name: "Fortinet NSE 4",
    direction: "Кибербезопасность",
    category: "Вендорский",
    issuer: "Fortinet",
    validity: 24,
    tender: true,
    source: "corporate_db",
  });
  const employeeExists = state.employees.some((e) => e.personnel_number === "100204");
  if (!employeeExists) {
    state.employees.push({
      id: nextId(state.employees),
      personnel_number: "100204",
      full_name: "Нурпеисов Арман Серикович",
      email: "nurpeisov@telecom.local",
      phone: "+7 701 204 20 40",
      position: "Инженер эксплуатации",
      branch_id: branch.id,
      department: "Служба эксплуатации сети",
      city: branch.city,
      manager_name: branch.manager,
      employment_status: "active",
      source: "corporate_db",
    });
  }
  state.integration.lastSync = new Date().toLocaleString("ru-RU");
  save();
  notice = "Демо-синхронизация выполнена: добавлены записи с источником corporate_db.";
  render();
}

function upsertByName(rows, item) {
  const existing = rows.find((row) => row.name === item.name);
  if (existing) {
    Object.assign(existing, { ...item, id: existing.id });
    return existing;
  }
  rows.push(item);
  return item;
}

function deleteBranch(id) {
  const used = state.employees.some((e) => e.branch_id === id);
  if (used) {
    alert("Нельзя удалить филиал: к нему привязаны сотрудники.");
    return;
  }
  if (!confirm("Удалить филиал из справочника?")) return;
  state.branches = state.branches.filter((b) => b.id !== id);
  save();
  notice = "Филиал удален из справочника.";
  render();
}

function deleteCertificateType(id) {
  const usedInCertificates = state.certificates.some((c) => c.type_id === id);
  const usedInTenders = state.tenders.some((t) => t.required.includes(id));
  if (usedInCertificates || usedInTenders) {
    alert("Нельзя удалить тип сертификата: он используется в сертификатах или тендерных подборках.");
    return;
  }
  if (!confirm("Удалить тип сертификата из справочника?")) return;
  state.types = state.types.filter((t) => t.id !== id);
  save();
  notice = "Тип сертификата удален из справочника.";
  render();
}

function deleteEmployee(id) {
  const used = state.certificates.some((c) => c.employee_id === id);
  if (used) {
    alert("Нельзя удалить сотрудника: у него есть сертификаты в реестре.");
    return;
  }
  if (!confirm("Удалить сотрудника из справочника?")) return;
  state.employees = state.employees.filter((e) => e.id !== id);
  save();
  notice = "Сотрудник удален из справочника.";
  render();
}

function openCertificateModal() {
  document.body.insertAdjacentHTML("beforeend", `<div class="overlay" onclick="closeModal(event)"><form class="modal form" onclick="event.stopPropagation()" onsubmit="addCertificate(event)">
    <h2>Точечная загрузка сертификата</h2><div class="form-grid">
      <label>Сотрудник<select name="employee_id">${state.employees.map((e) => `<option value="${e.id}">${e.full_name}</option>`)}</select></label>
      <label>Тип сертификата<select name="type_id">${state.types.map((t) => `<option value="${t.id}">${t.name}</option>`)}</select></label>
      <label>Номер<input name="number"></label>
      <label>Дата выдачи<input type="date" name="issue_date"></label>
      <label>Дата окончания<input type="date" name="expiry_date"></label>
      <label><input type="checkbox" name="is_lifetime"> Бессрочный</label>
      <label><input type="checkbox" name="tender" checked> Для тендеров</label>
      <label class="full">Теги<input name="tags" placeholder="security;tender"></label>
      <label class="full">Файл сертификата PDF/JPG/PNG<input type="file" name="file_upload" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"></label>
    </div><div class="actions"><button class="primary">Сохранить</button><button type="button" onclick="removeModal()">Отмена</button></div>
  </form></div>`);
}

function addCertificate(event) {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(event.target));
  const uploaded = event.target.file_upload.files[0];
  const finish = (fileData = "") => {
    const cert = {
      id: nextId(state.certificates),
      employee_id: Number(data.employee_id),
      type_id: Number(data.type_id),
      number: data.number,
      issue_date: data.issue_date,
      expiry_date: data.expiry_date,
      is_lifetime: Boolean(data.is_lifetime),
      tender: Boolean(data.tender),
      file: uploaded ? uploaded.name : "",
      fileData,
      tags: data.tags,
      status: "pending_verification",
    };
    state.certificates.push(cert);
    save();
    removeModal();
    notice = uploaded ? "Сертификат добавлен, файл прикреплен и запись отправлена на проверку." : "Сертификат добавлен и отправлен на проверку.";
    render();
  };
  if (!uploaded) {
    finish();
    return;
  }
  if (!/\.(pdf|jpg|jpeg|png)$/i.test(uploaded.name)) {
    alert("Можно прикреплять только PDF, JPG или PNG.");
    return;
  }
  const reader = new FileReader();
  reader.onload = () => finish(reader.result);
  reader.readAsDataURL(uploaded);
}

function openTenderModal() {
  document.body.insertAdjacentHTML("beforeend", `<div class="overlay" onclick="closeModal(event)"><form class="modal form" onclick="event.stopPropagation()" onsubmit="addTender(event)">
    <h2>Новая тендерная подборка</h2><div class="form-grid">
      <label>Название тендера<input name="tender_name" required></label>
      <label>Заказчик<input name="customer_name"></label>
      <label>Номер тендера<input name="tender_number"></label>
      <label>Статус<select name="status"><option>draft</option><option>ready</option><option>archived</option></select></label>
      <label class="full">Требуемые сертификаты<select name="required" multiple size="5">${state.types.map((t) => `<option value="${t.id}">${t.name}</option>`)}</select></label>
      <label class="full">Комментарий<textarea name="comment"></textarea></label>
    </div><div class="actions"><button class="primary">Сохранить</button><button type="button" onclick="removeModal()">Отмена</button></div>
  </form></div>`);
}

function addTender(event) {
  event.preventDefault();
  const form = new FormData(event.target);
  const required = [...event.target.required.selectedOptions].map((o) => Number(o.value));
  state.tenders.push({
    id: nextId(state.tenders),
    tender_name: form.get("tender_name"),
    customer_name: form.get("customer_name"),
    tender_number: form.get("tender_number"),
    required,
    status: form.get("status"),
    comment: form.get("comment"),
    items: [],
  });
  save();
  removeModal();
  notice = "Тендерная подборка создана.";
  tab = "tenders";
  render();
}

function verifyCert(id, approved) {
  const cert = state.certificates.find((c) => c.id === id);
  cert.status = approved ? "draft" : "rejected";
  cert.status = calcStatus(cert);
  save();
  render();
}

function closeModal(event) {
  if (event.target.classList.contains("overlay")) removeModal();
}

function removeModal() {
  document.querySelector(".overlay")?.remove();
}

function nextId(rows) {
  return Math.max(0, ...rows.map((r) => r.id)) + 1;
}

function csvEscape(value) {
  const text = String(value ?? "");
  return /[",\n;]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

function download(filename, text, type = "text/csv;charset=utf-8") {
  const blob = new Blob(["\ufeff", text], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function exportCertificates() {
  const rows = [["personnel_number","full_name","branch","department","position","certificate_name","direction","certificate_number","issue_date","expiry_date","status","file"]];
  filteredCertificates().forEach((c) => {
    const e = employee(c.employee_id), t = certType(c.type_id);
    rows.push([e.personnel_number, e.full_name, branchName(e.branch_id), e.department, e.position, t.name, t.direction, c.number, c.issue_date, c.expiry_date, c.status, c.file]);
  });
  download("certificates.csv", rows.map((r) => r.map(csvEscape).join(";")).join("\n"));
}

function exportEmployees() {
  const rows = [["personnel_number","full_name","email","phone","position","branch_name","department","city","manager_name"]];
  state.employees.forEach((e) => rows.push([e.personnel_number, e.full_name, e.email, e.phone, e.position, branchName(e.branch_id), e.department, e.city, e.manager_name]));
  download("employees.csv", rows.map((r) => r.map(csvEscape).join(";")).join("\n"));
}

function exportTender() {
  const tender = state.tenders[0];
  const rows = [["tender_name","employee","personnel_number","certificate","status","expiry_date"]];
  state.certificates.filter((c) => tender.required.includes(c.type_id)).forEach((c) => {
    const e = employee(c.employee_id), t = certType(c.type_id);
    rows.push([tender.tender_name, e.full_name, e.personnel_number, t.name, c.status, c.expiry_date]);
  });
  download("tender_selection.csv", rows.map((r) => r.map(csvEscape).join(";")).join("\n"));
}

function downloadTemplate() {
  const rows = [
    ["personnel_number","full_name","email","phone","position","branch_name","department","city","manager_name","certificate_name","direction","issuer","certificate_number","issue_date","expiry_date","is_lifetime","tags"],
    ["100102","Иванов Иван Иванович","ivanov@example.kz","+7 700 000 00 00","Инженер ИБ","Алматинский филиал","Департамент ИТ","Алматы","Петров П.П.","Cisco CCNA","ИТ","Cisco","CCNA-123","2025-01-15","2028-01-15","false","network;tender"],
  ];
  download("certificate_import_template.csv", rows.map((r) => r.map(csvEscape).join(";")).join("\n"));
}

function fieldHelpRows() {
  return [
    ["personnel_number", "Табельный номер сотрудника. Используется для поиска дублей.", "Да"],
    ["full_name", "ФИО сотрудника полностью.", "Да"],
    ["email", "Корпоративная почта.", "Нет"],
    ["phone", "Телефон сотрудника.", "Нет"],
    ["position", "Должность.", "Нет"],
    ["branch_name", "Название филиала, например Алматинский филиал.", "Да"],
    ["department", "Подразделение или департамент.", "Нет"],
    ["city", "Город сотрудника.", "Нет"],
    ["manager_name", "ФИО руководителя.", "Нет"],
    ["certificate_name", "Название сертификата, например Cisco CCNA.", "Да"],
    ["direction", "Направление: ИТ, Охрана труда, Кибербезопасность, Проектное управление.", "Желательно"],
    ["issuer", "Кем выдан сертификат: Cisco, PMI, ISACA, TUV и т.д.", "Нет"],
    ["certificate_number", "Номер сертификата. Используется для поиска дублей сертификатов.", "Желательно"],
    ["issue_date", "Дата выдачи в формате YYYY-MM-DD.", "Нет"],
    ["expiry_date", "Дата окончания в формате YYYY-MM-DD. Не заполнять для бессрочного.", "Нет"],
    ["is_lifetime", "true для бессрочного сертификата, false для обычного.", "Нет"],
    ["tags", "Теги через точку с запятой: tender;security;network.", "Нет"],
  ];
}

function downloadExcelTemplate() {
  const headers = ["personnel_number","full_name","email","phone","position","branch_name","department","city","manager_name","certificate_name","direction","issuer","certificate_number","issue_date","expiry_date","is_lifetime","tags"];
  const sample = ["100102","Иванов Иван Иванович","ivanov@example.kz","+7 700 000 00 00","Инженер ИБ","Алматинский филиал","Департамент ИТ","Алматы","Петров П.П.","Cisco CCNA","ИТ","Cisco","CCNA-123","2025-01-15","2028-01-15","false","network;tender"];
  const help = fieldHelpRows();
  const html = `
    <html><head><meta charset="utf-8"></head><body>
      <table border="1">
        <tr>${headers.map((h) => `<th style="background:#dff2eb">${h}</th>`).join("")}</tr>
        <tr>${sample.map((v) => `<td>${escapeHtml(v)}</td>`).join("")}</tr>
      </table>
      <br>
      <table border="1">
        <tr><th style="background:#fff1d8">Колонка</th><th style="background:#fff1d8">Что заполнять</th><th style="background:#fff1d8">Обязательно</th></tr>
        ${help.map((r) => `<tr><td>${r[0]}</td><td>${r[1]}</td><td>${r[2]}</td></tr>`).join("")}
      </table>
    </body></html>`;
  download("certificate_import_template.xls", html, "application/vnd.ms-excel;charset=utf-8");
}

function downloadCertificateOnlyTemplate() {
  const headers = ["personnel_number","employee_full_name","certificate_type_name","custom_certificate_name","direction","category","issuer","certificate_number","issue_date","expiry_date","is_lifetime","status","is_tender_relevant","tags","admin_comment"];
  const sample = ["100001","Иванов Иван Иванович","Cisco CCNA","","ИТ","Вендорский","Cisco","CCNA-2026-555","2026-02-01","2029-02-01","false","pending_verification","true","network;tender",""];
  const help = [
    ["personnel_number", "Табельный номер существующего сотрудника. Это ключ привязки сертификата к сотруднику.", "Да"],
    ["employee_full_name", "ФИО для визуальной проверки. В базу сертификатов не используется как ключ.", "Нет"],
    ["certificate_type_name", "Название типа сертификата из справочника. Если типа нет, он будет создан.", "Да"],
    ["custom_certificate_name", "Заполняется, если сертификат нестандартный или название отличается от справочника.", "Нет"],
    ["direction", "Направление сертификата: ИТ, Кибербезопасность, Охрана труда, ПБ, PM и т.д.", "Желательно"],
    ["category", "Категория: Вендорский, ISO, PMI, Охрана труда и т.д.", "Нет"],
    ["issuer", "Кем выдан сертификат: Cisco, ISACA, PMI, TUV и т.д.", "Нет"],
    ["certificate_number", "Номер сертификата. Используется для контроля дублей.", "Желательно"],
    ["issue_date", "Дата выдачи в формате YYYY-MM-DD.", "Нет"],
    ["expiry_date", "Дата окончания в формате YYYY-MM-DD. Для бессрочного можно оставить пустым.", "Нет"],
    ["is_lifetime", "true для бессрочного сертификата, false для обычного.", "Нет"],
    ["status", "Обычно pending_verification. Можно оставить пустым, система рассчитает статус.", "Нет"],
    ["is_tender_relevant", "true, если сертификат можно использовать для тендеров.", "Нет"],
    ["tags", "Теги через точку с запятой: network;tender;security.", "Нет"],
    ["admin_comment", "Комментарий администратора или примечание при загрузке.", "Нет"],
  ];
  const workbook = spreadsheetXml([
    {
      name: "certificates_import",
      rows: [
        headers,
        sample,
        ["100003","Кузнецов Дмитрий Олегович","Fortinet NSE 4","","Кибербезопасность","Вендорский","Fortinet","NSE4-2026-010","2026-03-10","2028-03-10","false","pending_verification","true","security;tender",""],
      ],
    },
    {
      name: "instructions",
      rows: [["Колонка","Что заполнять","Обязательно"], ...help],
    },
  ]);
  download("certificates_import_template.xls", workbook, "application/vnd.ms-excel;charset=utf-8");
}

function spreadsheetXml(sheets) {
  const rowsXml = (rows) => rows.map((row) => `<Row>${row.map((value) => `<Cell><Data ss:Type="String">${xmlEscape(value)}</Data></Cell>`).join("")}</Row>`).join("");
  return `<?xml version="1.0" encoding="UTF-8"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
 xmlns:o="urn:schemas-microsoft-com:office:office"
 xmlns:x="urn:schemas-microsoft-com:office:excel"
 xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
 <Styles>
  <Style ss:ID="header"><Font ss:Bold="1"/><Interior ss:Color="#DFF2EB" ss:Pattern="Solid"/></Style>
 </Styles>
 ${sheets.map((sheet) => `<Worksheet ss:Name="${xmlEscape(sheet.name)}"><Table>${rowsXml(sheet.rows)}</Table></Worksheet>`).join("")}
</Workbook>`;
}

function xmlEscape(value) {
  return String(value ?? "").replace(/[<>&'"]/g, (ch) => ({ "<": "&lt;", ">": "&gt;", "&": "&amp;", "'": "&apos;", '"': "&quot;" }[ch]));
}

function parseCsv(text) {
  const first = text.trim().split(/\r?\n/)[0] || "";
  const delimiter = first.includes(";") ? ";" : first.includes("\t") ? "\t" : ",";
  return text.trim().split(/\r?\n/).map((line) => line.split(delimiter).map((v) => v.replace(/^"|"$/g, "").replaceAll('""', '"')));
}

function importCsv(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    importRows(parseCsv(reader.result), "CSV");
  };
  reader.readAsText(file, "utf-8");
}

function importExcelTemplate(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const rows = parseExcelHtml(reader.result);
    if (rows.length < 2) {
      alert("В Excel-шаблоне не найдена таблица с данными.");
      return;
    }
    importRows(rows, "Excel-шаблона");
  };
  reader.readAsText(file, "utf-8");
}

function importCertificateTemplate(file) {
  if (!file) return;
  const reader = new FileReader();
  reader.onload = () => {
    const rows = parseExcelHtml(reader.result);
    if (rows.length < 2) {
      alert("В шаблоне сертификатов не найдена таблица с данными.");
      return;
    }
    const check = validateCertificateRows(rows.map((row) => [...row]));
    const summary = [
      `Корректных строк: ${check.valid}`,
      `Ошибок: ${check.errors.length}`,
      `Дублей: ${check.duplicates}`,
      "",
      check.errors.slice(0, 5).map((item) => `Строка ${item.row}: ${item.error}`).join("\n"),
      "",
      "Записать корректные строки в базу приложения?",
    ].join("\n");
    if (!confirm(summary)) return;
    importCertificateRows(rows);
  };
  reader.readAsText(file, "utf-8");
}

function validateCertificateRows(rows) {
  const header = rows.shift();
  const result = { valid: 0, duplicates: 0, errors: [] };
  rows.forEach((row, index) => {
    const item = Object.fromEntries(header.map((h, i) => [h, row[i] || ""]));
    const certificateName = item.certificate_type_name || item.certificate_name;
    if (!item.personnel_number || !certificateName) {
      result.errors.push({ row: index + 2, error: "Не заполнены personnel_number или certificate_type_name" });
      return;
    }
    const e = state.employees.find((employeeItem) => employeeItem.personnel_number === item.personnel_number);
    if (!e) {
      result.errors.push({ row: index + 2, error: "Сотрудник с таким табельным номером не найден" });
      return;
    }
    if (item.employee_full_name && item.employee_full_name.trim().toLowerCase() !== e.full_name.trim().toLowerCase()) {
      result.errors.push({ row: index + 2, error: "ФИО не соответствует табельному номеру" });
      return;
    }
    if (item.issue_date && !/^\d{4}-\d{2}-\d{2}$/.test(item.issue_date)) {
      result.errors.push({ row: index + 2, error: "issue_date должна быть в формате YYYY-MM-DD" });
      return;
    }
    if (item.expiry_date && !/^\d{4}-\d{2}-\d{2}$/.test(item.expiry_date)) {
      result.errors.push({ row: index + 2, error: "expiry_date должна быть в формате YYYY-MM-DD" });
      return;
    }
    const t = state.types.find((typeItem) => typeItem.name === certificateName);
    const duplicate = t && state.certificates.some((cert) =>
      cert.employee_id === e.id && cert.type_id === t.id && cert.number === item.certificate_number
    );
    if (duplicate) {
      result.duplicates++;
      return;
    }
    result.valid++;
  });
  return result;
}

function parseExcelHtml(html) {
  const xmlDoc = new DOMParser().parseFromString(html, "text/xml");
  const worksheets = [...xmlDoc.getElementsByTagName("Worksheet")];
  if (worksheets.length) {
    const firstSheet = worksheets.find((sheet) => sheet.getAttribute("ss:Name") === "certificates_import") || worksheets[0];
    const rows = [...firstSheet.getElementsByTagName("Row")].map((row) =>
      [...row.getElementsByTagName("Cell")].map((cell) => {
        const data = cell.getElementsByTagName("Data")[0];
        return (data?.textContent || "").trim();
      })
    );
    return rows.filter((row) => row.some(Boolean));
  }
  const doc = new DOMParser().parseFromString(html, "text/html");
  const table = doc.querySelector("table");
  if (!table) return [];
  return [...table.querySelectorAll("tr")]
    .map((tr) => [...tr.children].map((cell) => cell.textContent.trim()))
    .filter((row) => row.some(Boolean));
}

function importRows(rows, sourceLabel) {
  const header = rows.shift();
  let employees = 0;
  let certs = 0;
  let skipped = 0;
  rows.forEach((row) => {
    const item = Object.fromEntries(header.map((h, i) => [h, row[i] || ""]));
    if (!item.personnel_number || !item.full_name || !item.branch_name || !item.certificate_name) {
      skipped++;
      return;
    }
    let branch = state.branches.find((b) => b.name === item.branch_name);
    if (!branch) {
      branch = { id: nextId(state.branches), name: item.branch_name, region: "", city: item.city, manager: "", source: "import" };
      state.branches.push(branch);
    }
    let e = state.employees.find((x) => x.personnel_number === item.personnel_number);
    if (!e) {
      e = {
        id: nextId(state.employees),
        personnel_number: item.personnel_number,
        full_name: item.full_name,
        email: item.email,
        phone: item.phone,
        position: item.position,
        branch_id: branch.id,
        department: item.department,
        city: item.city,
        manager_name: item.manager_name,
        employment_status: "active",
        source: "excel_import",
      };
      state.employees.push(e);
      employees++;
    }
    let t = state.types.find((x) => x.name === item.certificate_name);
    if (!t) {
      t = { id: nextId(state.types), name: item.certificate_name, direction: item.direction || "Не указано", category: "", issuer: item.issuer, tender: true, source: "excel_import" };
      state.types.push(t);
    }
    const duplicate = state.certificates.some((c) => c.employee_id === e.id && c.type_id === t.id && c.number === item.certificate_number);
    if (!duplicate) {
      const c = { id: nextId(state.certificates), employee_id: e.id, type_id: t.id, number: item.certificate_number, issue_date: item.issue_date, expiry_date: item.expiry_date, is_lifetime: item.is_lifetime === "true", status: "draft", file: "", tender: true, tags: item.tags };
      c.status = calcStatus(c);
      state.certificates.push(c);
      certs++;
    }
  });
  save();
  notice = `Импорт ${sourceLabel} завершен: сотрудников ${employees}, сертификатов ${certs}, пропущено строк ${skipped}.`;
  tab = "certificates";
  render();
}

function importCertificateRows(rows) {
  const header = rows.shift();
  let certs = 0;
  let createdTypes = 0;
  let skipped = 0;
  rows.forEach((row) => {
    const item = Object.fromEntries(header.map((h, i) => [h, row[i] || ""]));
    const certificateName = item.certificate_type_name || item.certificate_name;
    if (!item.personnel_number || !certificateName) {
      skipped++;
      return;
    }
    const e = state.employees.find((x) => x.personnel_number === item.personnel_number);
    if (!e) {
      skipped++;
      return;
    }
    let t = state.types.find((x) => x.name === certificateName);
    if (!t) {
      t = {
        id: nextId(state.types),
        name: certificateName,
        direction: item.direction || "Не указано",
        category: item.category || "",
        issuer: item.issuer,
        tender: item.is_tender_relevant !== "false",
        source: "certificate_template",
      };
      state.types.push(t);
      createdTypes++;
    }
    const duplicate = state.certificates.some((c) => c.employee_id === e.id && c.type_id === t.id && c.number === item.certificate_number);
    if (duplicate) {
      skipped++;
      return;
    }
    const c = {
      id: nextId(state.certificates),
      employee_id: e.id,
      type_id: t.id,
      custom_name: item.custom_certificate_name,
      number: item.certificate_number,
      issue_date: item.issue_date,
      expiry_date: item.expiry_date,
      is_lifetime: item.is_lifetime === "true",
      status: item.status || "draft",
      file: "",
      tender: item.is_tender_relevant !== "false",
      tags: item.tags,
      admin_comment: item.admin_comment,
    };
    if (!item.status || item.status === "draft") c.status = calcStatus(c);
    state.certificates.push(c);
    certs++;
  });
  save();
  notice = `Загрузка шаблона сертификатов завершена: сертификатов ${certs}, новых типов ${createdTypes}, пропущено строк ${skipped}.`;
  tab = "certificates";
  render();
}

function openStoredFile(id) {
  const cert = state.certificates.find((c) => c.id === id);
  if (!cert?.fileData) return;
  const win = window.open();
  win.document.write(`<iframe src="${cert.fileData}" style="border:0;width:100%;height:100vh"></iframe>`);
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[ch]));
}

render();
