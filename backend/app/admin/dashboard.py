from __future__ import annotations

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex, nofollow">
<title>AI Researcher — Admin</title>
<style nonce="__NONCE__">
:root {
  --bg: #f6f5f2;
  --surface: #ffffff;
  --surface-muted: #f0efeb;
  --border: #e2e0da;
  --text: #1f2328;
  --text-muted: #6b7280;
  --accent: #4f46e5;
  --accent-soft: #eef2ff;
  --danger: #b42318;
  --success: #067647;
  --radius: 12px;
  --shadow: 0 1px 2px rgba(16, 24, 40, 0.06), 0 1px 3px rgba(16, 24, 40, 0.1);
  font-family: Inter, ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--bg); color: var(--text); }
button, input, select { font: inherit; }
button { cursor: pointer; }
.hidden { display: none !important; }
.login-shell { min-height: 100vh; display: grid; place-items: center; padding: 24px; }
.login-card { width: min(420px, 100%); background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 32px; box-shadow: var(--shadow); }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 650; letter-spacing: -0.02em; }
.brand-mark { width: 32px; height: 32px; border-radius: 9px; background: var(--accent); color: white; display: grid; place-items: center; font-size: 16px; font-weight: 700; }
h1 { font-size: 24px; letter-spacing: -0.03em; margin: 22px 0 6px; }
.subtle { color: var(--text-muted); font-size: 14px; line-height: 1.5; }
label { display: block; font-size: 13px; font-weight: 600; margin: 18px 0 7px; }
input[type=email], input[type=password], input[type=search], select {
  width: 100%; border: 1px solid var(--border); background: var(--surface); border-radius: 9px; padding: 10px 12px; color: var(--text); outline: none;
}
input:focus, select:focus { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
.primary { width: 100%; margin-top: 22px; border: 0; border-radius: 9px; background: var(--accent); color: white; padding: 11px 16px; font-weight: 600; }
.primary:hover { filter: brightness(0.95); }
.error { margin-top: 14px; color: var(--danger); font-size: 13px; }
.topbar { position: sticky; top: 0; z-index: 10; background: rgba(246,245,242,.92); backdrop-filter: blur(8px); border-bottom: 1px solid var(--border); }
.topbar-inner { max-width: 1180px; margin: 0 auto; padding: 14px 24px; display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.badge { display: inline-flex; align-items: center; gap: 6px; background: var(--accent-soft); color: var(--accent); border-radius: 999px; padding: 4px 9px; font-size: 12px; font-weight: 600; }
.ghost { background: transparent; border: 1px solid var(--border); border-radius: 8px; padding: 7px 12px; color: var(--text); }
.ghost:hover { background: var(--surface); }
main { max-width: 1180px; margin: 0 auto; padding: 28px 24px 64px; }
.privacy { display: flex; gap: 12px; align-items: flex-start; background: #fffbeb; border: 1px solid #fde68a; border-radius: var(--radius); padding: 14px 16px; font-size: 13px; line-height: 1.5; color: #713f12; margin-bottom: 24px; }
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(130px, 1fr)); gap: 12px; margin-bottom: 26px; }
.stat { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 16px; box-shadow: var(--shadow); }
.stat-value { font-size: 26px; font-weight: 650; letter-spacing: -0.03em; }
.stat-label { color: var(--text-muted); font-size: 12px; margin-top: 2px; text-transform: uppercase; letter-spacing: .06em; }
.tabs { display: flex; gap: 4px; border-bottom: 1px solid var(--border); margin-bottom: 16px; overflow-x: auto; }
.tab { border: 0; background: transparent; padding: 10px 14px; color: var(--text-muted); font-weight: 550; border-bottom: 2px solid transparent; white-space: nowrap; }
.tab.active { color: var(--text); border-bottom-color: var(--accent); }
.panel { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); box-shadow: var(--shadow); overflow: hidden; }
.panel-head { display: flex; gap: 12px; align-items: center; justify-content: space-between; padding: 14px 16px; border-bottom: 1px solid var(--border); }
.panel-head input { max-width: 300px; }
.table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th { text-align: left; color: var(--text-muted); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: .06em; padding: 10px 16px; background: var(--surface-muted); }
td { padding: 11px 16px; border-top: 1px solid var(--border); vertical-align: middle; }
tr:hover td { background: #fbfbf9; }
.title-cell { font-weight: 550; max-width: 420px; }
.mono { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 12px; color: var(--text-muted); }
.status { display: inline-block; padding: 3px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; text-transform: capitalize; }
.status-active, .status-completed { background: #ecfdf3; color: var(--success); }
.status-suspended, .status-failed { background: #fef3f2; color: var(--danger); }
.status-queued, .status-running { background: #eff8ff; color: #175cd3; }
.row-actions { display: flex; gap: 6px; align-items: center; }
.row-actions select { width: auto; padding: 5px 8px; font-size: 12px; }
.row-actions button { border: 1px solid var(--border); background: var(--surface); border-radius: 7px; padding: 5px 9px; font-size: 12px; }
.empty { padding: 32px 16px; text-align: center; color: var(--text-muted); font-size: 13px; }
.footer-note { color: var(--text-muted); font-size: 12px; margin-top: 14px; }
@media (max-width: 640px) { .panel-head { flex-direction: column; align-items: stretch; } .panel-head input { max-width: none; } }
</style>
</head>
<body>
<section id="loginView" class="login-shell hidden">
  <div class="login-card">
    <div class="brand"><span class="brand-mark">A</span> AI Researcher</div>
    <h1>Admin sign in</h1>
    <p class="subtle">Operational oversight only. Research content is never exposed here.</p>
    <form id="loginForm">
      <label for="email">Email</label>
      <input id="email" type="email" autocomplete="username" required>
      <label for="password">Password</label>
      <input id="password" type="password" autocomplete="current-password" required>
      <button class="primary" type="submit" id="loginButton">Sign in</button>
      <div id="loginError" class="error hidden" role="alert"></div>
    </form>
  </div>
</section>

<section id="appView" class="hidden">
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand"><span class="brand-mark">A</span> AI Researcher <span class="badge">Admin</span></div>
      <button class="ghost" id="logoutButton">Sign out</button>
    </div>
  </header>
  <main>
    <div class="privacy">
      <span aria-hidden="true">&#128274;</span>
      <div><strong>Privacy by design.</strong> This dashboard lists titles and operational metadata only. It never loads research questions, abstracts, full text, debate transcripts, verdicts or exports.</div>
    </div>
    <div id="stats" class="stats"></div>
    <div class="tabs" role="tablist">
      <button class="tab active" data-tab="users">Users</button>
      <button class="tab" data-tab="projects">Projects</button>
      <button class="tab" data-tab="sources">Sources</button>
      <button class="tab" data-tab="jobs">Jobs</button>
      <button class="tab" data-tab="audit">Audit log</button>
    </div>
    <div class="panel">
      <div class="panel-head">
        <input id="searchInput" type="search" placeholder="Search titles or people…">
        <span id="resultCount" class="subtle"></span>
      </div>
      <div class="table-wrap">
        <table>
          <thead id="tableHead"></thead>
          <tbody id="tableBody"></tbody>
        </table>
      </div>
    </div>
    <p class="footer-note" id="footerNote"></p>
  </main>
</section>

<script nonce="__NONCE__">
(() => {
  'use strict';
  const state = {
    accessToken: sessionStorage.getItem('ar_admin_access') || '',
    refreshToken: sessionStorage.getItem('ar_admin_refresh') || '',
    user: null,
    tab: 'users',
    query: '',
    timer: null
  };

  const $ = (id) => document.getElementById(id);
  const loginView = $('loginView');
  const appView = $('appView');
  const errorBox = $('loginError');

  function storeTokens(tokens) {
    state.accessToken = tokens.accessToken || '';
    state.refreshToken = tokens.refreshToken || '';
    sessionStorage.setItem('ar_admin_access', state.accessToken);
    sessionStorage.setItem('ar_admin_refresh', state.refreshToken);
  }
  function clearTokens() {
    state.accessToken = '';
    state.refreshToken = '';
    state.user = null;
    sessionStorage.removeItem('ar_admin_access');
    sessionStorage.removeItem('ar_admin_refresh');
  }
  function showLogin(message) {
    clearTokens();
    appView.classList.add('hidden');
    loginView.classList.remove('hidden');
    if (message) {
      errorBox.textContent = message;
      errorBox.classList.remove('hidden');
    } else {
      errorBox.classList.add('hidden');
    }
  }
  function showDashboard() {
    loginView.classList.add('hidden');
    appView.classList.remove('hidden');
    errorBox.classList.add('hidden');
  }

  async function api(path, options = {}, retry = true) {
    const headers = Object.assign({}, options.headers || {});
    if (state.accessToken) headers.authorization = 'Bearer ' + state.accessToken;
    if (options.body) headers['content-type'] = 'application/json';
    const response = await fetch(path, Object.assign({}, options, { headers }));
    if (response.status === 401 && retry && state.refreshToken) {
      const refreshed = await fetch('/api/auth/refresh', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ refreshToken: state.refreshToken })
      });
      if (refreshed.ok) {
        storeTokens(await refreshed.json());
        return api(path, options, false);
      }
      showLogin('Your session expired. Please sign in again.');
      throw new Error('Session expired');
    }
    if (!response.ok) {
      let message = 'Request failed';
      try {
        const data = await response.json();
        message = (data.error && data.error.message) || data.message || message;
      } catch (_) {}
      throw new Error(message);
    }
    const type = response.headers.get('content-type') || '';
    return type.includes('application/json') ? response.json() : response.text();
  }

  async function login(email, password) {
    errorBox.classList.add('hidden');
    $('loginButton').disabled = true;
    try {
      const response = await fetch('/api/auth/login', {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({ email, password })
      });
      const data = await response.json();
      if (!response.ok) throw new Error((data.error && data.error.message) || 'Sign in failed');
      if (!data.user || data.user.role !== 'admin') {
        throw new Error('This account does not have administrator access.');
      }
      storeTokens(data);
      state.user = data.user;
      showDashboard();
      await refreshAll();
    } catch (error) {
      showLogin(error.message || 'Sign in failed');
    } finally {
      $('loginButton').disabled = false;
    }
  }

  function el(tag, text, className) {
    const node = document.createElement(tag);
    if (text !== undefined && text !== null) node.textContent = String(text);
    if (className) node.className = className;
    return node;
  }
  function fmtDate(value) {
    if (!value) return '—';
    return new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' });
  }
  function statusClass(status) { return 'status status-' + String(status || '').toLowerCase(); }

  async function loadStats() {
    const data = await api('/api/admin/stats');
    const cards = [
      ['Users', data.users], ['Projects', data.projects], ['Sources', data.sources],
      ['Debates', data.debates], ['Jobs queued', data.jobsQueued],
      ['Jobs running', data.jobsRunning], ['Jobs failed', data.jobsFailed]
    ];
    const container = $('stats');
    container.replaceChildren();
    for (const [label, value] of cards) {
      const card = el('div', null, 'stat');
      card.append(el('div', value, 'stat-value'), el('div', label, 'stat-label'));
      container.append(card);
    }
  }

  const columns = {
    users: ['Name', 'Email', 'Plan', 'Projects', 'Status', 'Created', ''],
    projects: ['Title', 'Owner', 'Sources', 'Debates', 'Created'],
    sources: ['Title', 'Project', 'Year', 'Added'],
    jobs: ['Job', 'Type', 'Status', 'Created', 'Completed'],
    audit: ['Actor', 'Action', 'Entity', 'When']
  };

  function setHead() {
    const head = $('tableHead');
    head.replaceChildren();
    const row = document.createElement('tr');
    for (const label of columns[state.tab]) row.append(el('th', label));
    head.append(row);
  }

  function emptyRow(colspan, message) {
    const row = document.createElement('tr');
    const cell = el('td', message, 'empty');
    cell.colSpan = colspan;
    row.append(cell);
    return row;
  }

  async function loadUsers() {
    const data = await api('/api/admin/users?limit=50' + (state.query ? '&q=' + encodeURIComponent(state.query) : ''));
    $('resultCount').textContent = data.total + ' users';
    $('footerNote').textContent = 'Plans and suspension only. No research content is available to administrators.';
    const body = $('tableBody');
    body.replaceChildren();
    if (!data.items.length) { body.append(emptyRow(7, 'No users found.')); return; }
    for (const user of data.items) {
      const row = document.createElement('tr');
      row.append(el('td', user.name, 'title-cell'), el('td', user.email), el('td', user.plan));
      row.append(el('td', user.projectCount));
      const statusCell = document.createElement('td');
      statusCell.append(el('span', user.status, statusClass(user.status)));
      row.append(statusCell, el('td', fmtDate(user.createdAt)));
      const actions = document.createElement('td');
      const wrap = el('div', null, 'row-actions');
      const plan = document.createElement('select');
      for (const value of ['free', 'pro', 'team']) {
        const option = document.createElement('option');
        option.value = value; option.textContent = value;
        option.selected = value === user.plan;
        plan.append(option);
      }
      plan.addEventListener('change', async () => {
        try { await api('/api/admin/users/' + user.id, { method: 'PATCH', body: JSON.stringify({ plan: plan.value }) }); await refreshAll(); }
        catch (error) { alert(error.message); }
      });
      const toggle = el('button', user.status === 'active' ? 'Suspend' : 'Activate');
      toggle.addEventListener('click', async () => {
        try {
          await api('/api/admin/users/' + user.id, { method: 'PATCH', body: JSON.stringify({ status: user.status === 'active' ? 'suspended' : 'active' }) });
          await refreshAll();
        } catch (error) { alert(error.message); }
      });
      wrap.append(plan, toggle);
      actions.append(wrap);
      row.append(actions);
      body.append(row);
    }
  }

  async function loadProjects() {
    const data = await api('/api/admin/projects?limit=50' + (state.query ? '&q=' + encodeURIComponent(state.query) : ''));
    $('resultCount').textContent = data.total + ' projects';
    $('footerNote').textContent = 'Titles only. Research questions, subjects, abstracts and project settings are withheld.';
    const body = $('tableBody');
    body.replaceChildren();
    if (!data.items.length) { body.append(emptyRow(5, 'No projects found.')); return; }
    for (const project of data.items) {
      const row = document.createElement('tr');
      row.append(el('td', project.title, 'title-cell'), el('td', project.ownerEmail));
      row.append(el('td', project.sourceCount), el('td', project.debateCount), el('td', fmtDate(project.createdAt)));
      body.append(row);
    }
  }

  async function loadSources() {
    const data = await api('/api/admin/sources?limit=50' + (state.query ? '&q=' + encodeURIComponent(state.query) : ''));
    $('resultCount').textContent = data.total + ' sources';
    $('footerNote').textContent = 'Titles only. Abstracts, URLs, DOIs, full text and extracted passages are withheld.';
    const body = $('tableBody');
    body.replaceChildren();
    if (!data.items.length) { body.append(emptyRow(4, 'No sources found.')); return; }
    for (const source of data.items) {
      const row = document.createElement('tr');
      row.append(el('td', source.title, 'title-cell'), el('td', source.projectTitle));
      row.append(el('td', source.year || '—'), el('td', fmtDate(source.createdAt)));
      body.append(row);
    }
  }

  async function loadJobs() {
    const data = await api('/api/admin/jobs');
    $('resultCount').textContent = data.items.length + ' jobs';
    $('footerNote').textContent = 'Job status only. Payloads, prompts, outputs and error details are withheld.';
    const body = $('tableBody');
    body.replaceChildren();
    if (!data.items.length) { body.append(emptyRow(5, 'No jobs found.')); return; }
    for (const job of data.items) {
      const row = document.createElement('tr');
      row.append(el('td', job.id.slice(0, 8), 'mono'), el('td', job.type));
      const status = document.createElement('td');
      status.append(el('span', job.status, statusClass(job.status)));
      row.append(status, el('td', fmtDate(job.createdAt)), el('td', fmtDate(job.completedAt)));
      body.append(row);
    }
  }

  async function loadAudit() {
    const data = await api('/api/admin/audit');
    $('resultCount').textContent = data.items.length + ' events';
    $('footerNote').textContent = 'Administrative events. Event metadata is withheld.';
    const body = $('tableBody');
    body.replaceChildren();
    if (!data.items.length) { body.append(emptyRow(4, 'No audit events.')); return; }
    for (const item of data.items) {
      const row = document.createElement('tr');
      row.append(el('td', item.actorEmail || 'system'), el('td', item.action), el('td', item.entityType), el('td', fmtDate(item.createdAt)));
      body.append(row);
    }
  }

  async function loadTab() {
    setHead();
    $('tableBody').replaceChildren(emptyRow(columns[state.tab].length, 'Loading…'));
    try {
      if (state.tab === 'users') await loadUsers();
      else if (state.tab === 'projects') await loadProjects();
      else if (state.tab === 'sources') await loadSources();
      else if (state.tab === 'jobs') await loadJobs();
      else await loadAudit();
    } catch (error) {
      $('tableBody').replaceChildren(emptyRow(columns[state.tab].length, error.message));
    }
  }

  async function refreshAll() {
    await Promise.all([loadStats(), loadTab()]);
  }

  $('loginForm').addEventListener('submit', (event) => {
    event.preventDefault();
    login($('email').value.trim(), $('password').value);
  });
  $('logoutButton').addEventListener('click', async () => {
    try {
      if (state.refreshToken) {
        await fetch('/api/auth/logout', {
          method: 'POST', headers: { 'content-type': 'application/json' },
          body: JSON.stringify({ refreshToken: state.refreshToken })
        });
      }
    } catch (_) {}
    showLogin();
  });
  document.querySelectorAll('.tab').forEach((tab) => {
    tab.addEventListener('click', () => {
      document.querySelectorAll('.tab').forEach((item) => item.classList.toggle('active', item === tab));
      state.tab = tab.dataset.tab;
      state.query = '';
      $('searchInput').value = '';
      loadTab();
    });
  });
  $('searchInput').addEventListener('input', (event) => {
    state.query = event.target.value.trim();
    if (state.tab === 'jobs' || state.tab === 'audit') return;
    clearTimeout(state.timer);
    state.timer = setTimeout(loadTab, 300);
  });

  (async function boot() {
    try {
      const me = await api('/api/auth/me', {}, false);
      if (!me.user || me.user.role !== 'admin') { showLogin('This account is not an administrator.'); return; }
      state.user = me.user;
      showDashboard();
      await refreshAll();
    } catch (error) {
      showLogin();
    }
  })();
})();
</script>
</body>
</html>"""


def render_admin_dashboard(nonce: str) -> str:
    return TEMPLATE.replace("__NONCE__", nonce)
