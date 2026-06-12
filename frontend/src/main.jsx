import React, { useEffect, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import { BarChart3, Download, FileSpreadsheet, LogOut, Search, ShieldCheck, Upload, Users } from "lucide-react";
import "./styles.css";

const API = import.meta.env.VITE_API_URL || "http://localhost:8000/api/v1";

function apiClient(token) {
  async function request(path, options = {}) {
    const headers = options.body instanceof FormData ? {} : { "Content-Type": "application/json" };
    if (token) headers.Authorization = `Bearer ${token}`;
    const res = await fetch(`${API}${path}`, { ...options, headers: { ...headers, ...(options.headers || {}) } });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Ошибка запроса");
    return res;
  }
  return {
    json: async (path, options) => (await request(path, options)).json(),
    blob: async (path) => (await request(path)).blob(),
    upload: async (path, form) => (await request(path, { method: "POST", body: form })).json(),
    post: async (path, body) => (await request(path, { method: "POST", body: JSON.stringify(body) })).json(),
  };
}

function Login({ onLogin }) {
  const [email, setEmail] = useState("admin@telecom.local");
  const [password, setPassword] = useState("admin123");
  const [error, setError] = useState("");

  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      const data = await apiClient().post("/auth/login", { email, password });
      onLogin(data.access_token);
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <main className="login">
      <section className="loginPanel">
        <div className="brand">
          <ShieldCheck size={34} />
          <div>
            <h1>Реестр сертификатов</h1>
            <p>Телеком-компания</p>
          </div>
        </div>
        <form onSubmit={submit} className="form">
          <label>Email<input value={email} onChange={(e) => setEmail(e.target.value)} /></label>
          <label>Пароль<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} /></label>
          {error && <div className="error">{error}</div>}
          <button className="primary">Войти</button>
        </form>
        <div className="hint">Демо: admin@telecom.local / admin123</div>
      </section>
    </main>
  );
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

function App() {
  const [token, setToken] = useState(localStorage.getItem("token"));
  const [user, setUser] = useState(null);
  const [tab, setTab] = useState("dashboard");
  const [stats, setStats] = useState(null);
  const [certificates, setCertificates] = useState([]);
  const [employees, setEmployees] = useState([]);
  const [branches, setBranches] = useState([]);
  const [types, setTypes] = useState([]);
  const [q, setQ] = useState("");
  const [status, setStatus] = useState("");
  const [direction, setDirection] = useState("");
  const [message, setMessage] = useState("");
  const api = useMemo(() => apiClient(token), [token]);

  useEffect(() => {
    if (!token) return;
    localStorage.setItem("token", token);
    Promise.all([
      api.json("/auth/me"),
      api.json("/dashboard"),
      api.json("/certificates"),
      api.json("/employees"),
      api.json("/branches"),
      api.json("/certificate-types"),
    ]).then(([me, dashboard, certs, emps, brs, certTypes]) => {
      setUser(me);
      setStats(dashboard);
      setCertificates(certs);
      setEmployees(emps);
      setBranches(brs);
      setTypes(certTypes);
    }).catch((err) => setMessage(err.message));
  }, [token]);

  async function refreshCertificates() {
    const params = new URLSearchParams();
    if (q) params.set("q", q);
    if (status) params.set("status", status);
    if (direction) params.set("direction", direction);
    setCertificates(await api.json(`/certificates?${params}`));
  }

  async function uploadImport(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    const form = new FormData();
    form.append("file", file);
    form.append("mapping_json", JSON.stringify({
      personnel_number: "personnel_number",
      full_name: "full_name",
      email: "email",
      phone: "phone",
      position: "position",
      branch_name: "branch_name",
      certificate_name: "certificate_name",
      direction: "direction",
      department_name: "department_name",
      manager_name: "manager_name",
      issuer: "issuer",
      certificate_number: "certificate_number",
      issue_date: "issue_date",
      expiry_date: "expiry_date",
      city: "city"
    }));
    const result = await api.upload("/import/commit", form);
    setMessage(`Импортировано сотрудников: ${result.imported_employees}, сертификатов: ${result.imported_certificates}, ошибок: ${result.errors.length}`);
    refreshCertificates();
  }

  if (!token) return <Login onLogin={setToken} />;
  const directions = [...new Set(types.map((t) => t.direction))];

  return (
    <div className="shell">
      <aside className="sidebar">
        <div className="logo"><ShieldCheck /> CertHub</div>
        <button className={tab === "dashboard" ? "active" : ""} onClick={() => setTab("dashboard")}><BarChart3 /> Дашборд</button>
        <button className={tab === "certificates" ? "active" : ""} onClick={() => setTab("certificates")}><FileSpreadsheet /> Сертификаты</button>
        <button className={tab === "employees" ? "active" : ""} onClick={() => setTab("employees")}><Users /> Сотрудники</button>
        <button className={tab === "import" ? "active" : ""} onClick={() => setTab("import")}><Upload /> Импорт</button>
      </aside>
      <main className="content">
        <header className="topbar">
          <div>
            <h1>{tab === "dashboard" ? "Операционный обзор" : tab === "certificates" ? "Реестр сертификатов" : tab === "employees" ? "Сотрудники" : "Импорт Excel"}</h1>
            <p>{user?.full_name} · {user?.role}</p>
          </div>
          <button className="iconBtn" onClick={() => { localStorage.removeItem("token"); setToken(null); }} title="Выйти"><LogOut /></button>
        </header>
        {message && <div className="notice">{message}</div>}

        {tab === "dashboard" && stats && (
          <>
            <section className="metrics">
              <Metric label="Сотрудников" value={stats.total_employees} />
              <Metric label="Сертификатов" value={stats.total_certificates} />
              <Metric label="Действующих" value={stats.active_certificates} />
              <Metric label="Истекли" value={stats.expired_certificates} tone="danger" />
              <Metric label="Истекают 90 дней" value={stats.expiring_soon} tone="warn" />
            </section>
            <section className="grid2">
              <Breakdown title="По филиалам" rows={stats.by_branch} />
              <Breakdown title="По направлениям" rows={stats.by_direction} />
            </section>
          </>
        )}

        {tab === "certificates" && (
          <>
            <section className="toolbar">
              <div className="search"><Search size={18} /><input value={q} onChange={(e) => setQ(e.target.value)} placeholder="ФИО, табельный номер, сертификат" /></div>
              <select value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">Все статусы</option>
                {["draft","pending_verification","active","expiring_soon","expired","rejected","lifetime"].map((s) => <option key={s}>{s}</option>)}
              </select>
              <select value={direction} onChange={(e) => setDirection(e.target.value)}>
                <option value="">Все направления</option>
                {directions.map((d) => <option key={d}>{d}</option>)}
              </select>
              <button onClick={refreshCertificates}>Найти</button>
              <button onClick={async () => downloadBlob(await api.blob("/certificates/export"), "certificates.xlsx")}><Download size={16} /> Excel</button>
            </section>
            <CertificateTable rows={certificates} />
          </>
        )}

        {tab === "employees" && <EmployeeTable rows={employees} branches={branches} certificates={certificates} />}

        {tab === "import" && (
          <section className="importBox">
            <h2>Загрузка Excel</h2>
            <p>Используйте шаблон с техническими названиями колонок. После загрузки система создаст новых сотрудников, типы сертификатов и записи реестра, а дубли по сотруднику, типу и номеру пропустит.</p>
            <div className="actions">
              <button onClick={async () => downloadBlob(await api.blob("/import/template"), "certificate_import_template.xlsx")}><Download size={16} /> Скачать шаблон</button>
              <label className="uploadButton"><Upload size={16} /> Загрузить файл<input type="file" accept=".xlsx,.xls" onChange={uploadImport} /></label>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}

function Metric({ label, value, tone = "" }) {
  return <article className={`metric ${tone}`}><span>{label}</span><strong>{value}</strong></article>;
}

function Breakdown({ title, rows }) {
  const max = Math.max(...rows.map((r) => r.count), 1);
  return <section className="panel"><h2>{title}</h2>{rows.map((row) => <div className="bar" key={row.name}><span>{row.name || "Не указано"}</span><div><i style={{ width: `${(row.count / max) * 100}%` }} /></div><b>{row.count}</b></div>)}</section>;
}

function CertificateTable({ rows }) {
  return (
    <section className="tableWrap">
      <table>
        <thead><tr><th>Сотрудник</th><th>Филиал</th><th>Сертификат</th><th>Направление</th><th>Срок</th><th>Статус</th><th>Файл</th></tr></thead>
        <tbody>{rows.map((c) => <tr key={c.id}>
          <td><b>{c.employee?.full_name}</b><small>{c.employee?.personnel_number} · {c.employee?.position}</small></td>
          <td>{c.employee?.branch?.name}</td>
          <td>{c.certificate_type?.name || c.custom_certificate_name}<small>{c.certificate_number || ""}</small></td>
          <td>{c.certificate_type?.direction}</td>
          <td>{c.is_lifetime ? "Бессрочно" : c.expiry_date || "Не указан"}</td>
          <td><span className={`badge ${c.status}`}>{c.status}</span></td>
          <td>{c.file_path ? "Да" : "Нет"}</td>
        </tr>)}</tbody>
      </table>
    </section>
  );
}

function EmployeeTable({ rows, certificates }) {
  return (
    <section className="tableWrap">
      <table>
        <thead><tr><th>ФИО</th><th>Должность</th><th>Город</th><th>Руководитель</th><th>Сертификаты</th></tr></thead>
        <tbody>{rows.map((e) => {
          const certs = certificates.filter((c) => c.employee_id === e.id);
          return <tr key={e.id}><td><b>{e.full_name}</b><small>{e.personnel_number} · {e.email}</small></td><td>{e.position}</td><td>{e.city}</td><td>{e.manager_name}</td><td>{certs.length}</td></tr>;
        })}</tbody>
      </table>
    </section>
  );
}

createRoot(document.getElementById("root")).render(<App />);
