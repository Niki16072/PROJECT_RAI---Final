
(() => {
'use strict';

const token = sessionStorage.getItem('token') || localStorage.getItem('token');
const name = sessionStorage.getItem('name') || localStorage.getItem('name') || 'User';
const role = sessionStorage.getItem('role') || localStorage.getItem('role') || 'Employee';
const page = sessionStorage.getItem('page') || localStorage.getItem('page') || 'workspace.html';

if (!token) {
    location.replace('/index.html');
    return;
}

const cfg = typeof PAGE === 'object' && PAGE ? PAGE : {};
const admin = role === 'Super Admin';
const hr = role === 'HR Manager';
const auditor = role === 'IT Security Auditor';

const $ = id => document.getElementById(id);

const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;'
}[c]));

const actions = {
    LOGIN: 'Logged in',
    LOGOUT: 'Logged out',
    QUERY: 'Employee data query',
    COLUMN_QUERY: 'Employee filter query',
    FILTER_QUERY: 'Employee filter query',
    SECURITY_QUERY: 'Security query',
    INJECTION_ATTEMPT: 'Suspicious request blocked',
    ADMIN_ACCESS: 'Administrative access',
    DATASET_UPLOAD: 'Dataset uploaded',
    DATASET_ACCESS: 'Dataset access',
    DATASET_ADD: 'Dataset record added',
    DATASET_EDIT: 'Dataset record edited',
    DATASET_DELETE: 'Dataset record deleted',
    DATASET_DOWNLOAD: 'CSV downloaded',
    DATASET_PERMISSIONS: 'Dataset permissions changed',
    CREATE_USER: 'User created',
    UPDATE_USER: 'User updated',
    MANUAL_BACKUP: 'Manual backup created',
    AUTO_BACKUP: 'Automatic backup created',
    RESTORE: 'Database restored'
};

const defaults = {
    'Super Admin': [
        'Show all employee data',
        'List all employee names',
        'How many employees are there?'
    ],
    'HR Manager': [
        'Show all employee data',
        'List all employee names',
        'How many employees are there?'
    ],
    'Intern': [
        'Show my profile',
        'What is my department?',
        'List all employee names'
    ],
    'Employee': [
        'Show my profile',
        'What is my salary?',
        'List all employee names'
    ],
    'Department Manager': [
        'Show my department members',
        'Show department performance',
        'List all employee names'
    ],
    'Finance Officer': [
        'Show department salary summary',
        'Show employee salaries',
        'How many employees are there?'
    ],
    'Team Lead': [
        'Show my team members',
        'Show my profile',
        'List all employee names'
    ],
    'IT Security Auditor': [
        'Show security status',
        'Show security summary',
        'Show recent audit events'
    ]
};

const chips = Array.isArray(cfg.chips) && cfg.chips.length
    ? cfg.chips
    : (defaults[role] || defaults.Employee);

async function api(path, options = {}) {
    const response = await fetch(path, {
        ...options,
        headers: {
            Authorization: token,
            ...options.headers
        },
        cache: 'no-store'
    });

    const body = await response.text();

    let data;

    try {
        data = body ? JSON.parse(body) : {};
    } catch {
        data = { detail: body };
    }

    if (response.status === 401) {
        sessionStorage.removeItem('token');
        localStorage.removeItem('token');
        location.replace('/index.html');
        throw Error('Session expired');
    }

    if (!response.ok) {
        throw Error(
            typeof data.detail === 'string'
                ? data.detail
                : `Request failed (${response.status})`
        );
    }

    return data;
}

const app = $('app');

if (!app) {
    console.error('Missing #app in HTML');
    return;
}

app.innerHTML = `
<div class="layout">

    <aside class="sidebar">

        <div class="brand">
            <span class="brand-mark">D</span>
            <span class="brand-name">DataGate</span>
        </div>

        <div class="profile">
            <span class="avatar">
                ${esc(name[0].toUpperCase())}
            </span>

            <div>
                <strong>${esc(name)}</strong>
                <small>${esc(role)}</small>
            </div>
        </div>

        <div class="nav-label">WORKSPACE</div>

        <nav class="nav">

            <a class="nav-link active" href="/${esc(page)}">
                ▦ <span>Dashboard</span>
            </a>

            <a class="nav-link" href="/datasets.html">
                ▤ <span>Dataset Manager</span>
            </a>

            ${admin || hr || auditor
                ? `<a class="nav-link" href="/graph.html">
                    🕸️ <span>Neo4j Graph</span>
                   </a>`
                : ''
            }

        </nav>

        <div class="sidebar-bottom">
            <button class="secondary-btn full" id="logoutBtn">
                Log Out
            </button>
        </div>

    </aside>

    <main class="main">
        <div class="dashboard-container">

            <header class="page-header">
                <h1>${esc(cfg.title || role + ' Workspace')}</h1>
                <p>${esc(cfg.subtitle || 'Ask approved questions and manage your workspace.')}</p>
            </header>

            <section class="card">

                <h2>Ask a Question</h2>

                <p class="muted">
                    Ask about ${auditor ? 'security information' : 'employee data'}.
                    Your permissions are checked before results are displayed.
                </p>

                <textarea
                    id="questionInput"
                    placeholder="Example: Show employees with salary above 30000">
                </textarea>

                <div class="button-row">
                    <button class="primary-btn" id="submitQuestion">
                        Submit Question
                    </button>
                </div>

                <div class="section-label">SUGGESTED QUESTIONS</div>

                <div class="chips">
                    ${chips.map(q => `
                        <button class="chip" data-question="${esc(q)}">
                            ${esc(q)}
                        </button>
                    `).join('')}
                </div>

            </section>

            <section class="card">

                <div class="card-header">
                    <h2>Result</h2>
                    <span id="queryBadge"></span>
                </div>

                <p class="muted" id="queryStatus">
                    Submit a question to view results.
                </p>

                <div class="table-scroll" id="queryResult"></div>

            </section>

            <section class="card advanced-card">

                <button
                    id="advancedToggle"
                    class="accordion-trigger"
                    aria-expanded="false"
                    aria-controls="advancedContent">

                    <span>
                        <strong>Advanced Options</strong>
                        <small>
                            Activity history, permissions and system tools
                        </small>
                    </span>

                    <span id="advancedArrow">Show options ▾</span>

                </button>

                <div id="advancedContent" hidden>

                    <div class="tabs" role="tablist">

                        <button class="tab active" data-tab="activity">
                            Activity History
                        </button>

                        <button class="tab" data-tab="permissions">
                            Permissions
                        </button>

                        <button class="tab" data-tab="system">
                            System Overview
                        </button>

                        ${admin || auditor
                            ? `<button class="tab" data-tab="backups">
                                Backups
                               </button>`
                            : ''
                        }

                    </div>

                    <div class="tab-panel" id="panel-activity">

                        <div class="card-header">
                            <div>
                                <h3>
                                    ${admin || hr ? 'All Users Activity' : 'My Activity'}
                                </h3>

                                <p class="muted small">
                                    Action, user, date, time, outcome and details
                                </p>
                            </div>

                            <button class="secondary-btn" id="refreshActivity">
                                Refresh
                            </button>
                        </div>

                        <div id="activityList" class="activity-list">
                            Loading activity...
                        </div>

                    </div>

                    <div class="tab-panel" id="panel-permissions" hidden>

                        <h3>Access Permissions</h3>

                        <p class="muted">
                            Employee information and uploaded datasets
                            are governed by server-side role permissions.
                        </p>

                        <div id="permissionContent"></div>

                    </div>

                    <div class="tab-panel" id="panel-system" hidden>

                        <div class="card-header">
                            <h3>System Overview</h3>

                            <button class="secondary-btn" id="loadOverview">
                                Refresh
                            </button>
                        </div>

                        <div id="overviewResult" class="muted">
                            Select Refresh to view system information.
                        </div>

                    </div>

                    ${admin || auditor ? `
                    <div class="tab-panel" id="panel-backups" hidden>

                        <div class="card-header">
                            <h3>Backup History</h3>

                            <button class="secondary-btn" id="loadBackups">
                                Refresh
                            </button>
                        </div>

                        <div id="backupResult" class="table-scroll muted">
                            Select Refresh to view backups.
                        </div>

                        ${admin ? `
                        <div class="button-row">
                            <button class="primary-btn" id="createBackup">
                                Create Backup
                            </button>
                        </div>
                        ` : ''}

                    </div>
                    ` : ''}

                </div>

            </section>

        </div>
    </main>

</div>
`;

function table(rows) {
    if (!Array.isArray(rows) || !rows.length) {
        return '<p class="muted">No records found.</p>';
    }

    const cols = [
        ...new Set(
            rows.flatMap(r =>
                r && typeof r === 'object'
                    ? Object.keys(r)
                    : ['value']
            )
        )
    ];

    return `
        <table class="data-table">
            <thead>
                <tr>
                    ${cols.map(c => `<th>${esc(c)}</th>`).join('')}
                </tr>
            </thead>

            <tbody>
                ${rows.map(r => `
                    <tr>
                        ${cols.map(c => `
                            <td>
                                ${esc(r && typeof r === 'object' ? r[c] : r)}
                            </td>
                        `).join('')}
                    </tr>
                `).join('')}
            </tbody>
        </table>
    `;
}

async function ask() {
    const question = $('questionInput').value.trim();

    if (!question) {
        $('queryStatus').textContent = 'Please enter a question.';
        return;
    }

    const button = $('submitQuestion');

    button.disabled = true;
    button.textContent = 'Processing...';

    $('queryStatus').textContent =
        'Checking permissions and searching...';

    $('queryResult').innerHTML = '';
    $('queryBadge').innerHTML = '';

    try {
        const data = await api('/ask', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ question })
        });

        const ok =
            String(data.status).toLowerCase() === 'accepted';

        $('queryBadge').innerHTML = `
            <span class="status ${ok ? 'ok' : 'bad'}">
                ${ok ? 'ACCEPTED' : 'BLOCKED'}
            </span>
        `;

        $('queryStatus').textContent = data.reason || '';

        $('queryResult').innerHTML = table(data.rows || []);

        if (
            !$('advancedContent').hidden &&
            activeTab === 'activity'
        ) {
            loadActivity();
        }

    } catch (e) {
        $('queryStatus').textContent = e.message;

    } finally {
        button.disabled = false;
        button.textContent = 'Submit Question';
    }
}

$('submitQuestion').addEventListener('click', ask);

$('questionInput').addEventListener('keydown', e => {
    if (e.ctrlKey && e.key === 'Enter') {
        ask();
    }
});

document.querySelectorAll('[data-question]').forEach(b => {
    b.addEventListener('click', () => {
        $('questionInput').value = b.dataset.question;
        $('questionInput').focus();
    });
});

function dateTime(raw) {
    if (!raw) return 'Time not recorded';

    const d = typeof raw === 'number'
        ? new Date(raw < 1e11 ? raw * 1000 : raw)
        : new Date(
            String(raw).includes('T')
                ? String(raw)
                : String(raw).replace(' ', 'T')
        );

    return Number.isNaN(d.getTime())
        ? String(raw)
        : d.toLocaleString('en-IN', {
            day: '2-digit',
            month: 'short',
            year: 'numeric',
            hour: '2-digit',
            minute: '2-digit',
            hour12: true
        });
}

function formatDetail(r) {
    let detail = r.detail ?? r.details ?? r.reason ?? '';

    if (detail && typeof detail === 'object') {
        detail = JSON.stringify(detail);
    }

    return String(detail);
}

async function loadActivity() {
    const el = $('activityList');

    el.innerHTML =
        '<p class="muted">Loading activity...</p>';

    try {
        const records = await api('/audit');

        if (!Array.isArray(records) || !records.length) {
            el.innerHTML =
                '<p class="muted">No activity found.</p>';
            return;
        }

        el.innerHTML = records.slice(0, 50).map(r => {
            const a = String(
                r.action ?? r.event ?? r.type ?? ''
            ).trim();

            const label =
                actions[a.toUpperCase()] ||
                a.replace(/_/g, ' ') ||
                'System Activity';

            const outcome = String(
                r.outcome ?? r.status ?? 'unknown'
            ).toLowerCase();

            const detail = formatDetail(r);

            const who =
                r.username ??
                r.user ??
                r.actor ??
                (admin || hr ? 'Unknown user' : name);

            return `
                <article class="activity-item">

                    <div class="activity-main">

                        <div class="activity-heading">
                            ${esc(label)}
                        </div>

                        <div class="activity-meta">

                            <span>
                                <strong>User:</strong>
                                ${esc(who)}
                            </span>

                            <span>
                                ${esc(dateTime(
                                    r.created_at ??
                                    r.timestamp ??
                                    r.time ??
                                    r.date
                                ))}
                            </span>

                        </div>

                        ${detail ? `
                            <div class="activity-detail">
                                ${esc(detail)}
                            </div>
                        ` : ''}

                    </div>

                    <span class="status ${
                        outcome === 'accepted'
                            ? 'ok'
                            : outcome === 'pending'
                                ? 'pending'
                                : 'bad'
                    }">
                        ${esc(outcome)}
                    </span>

                </article>
            `;
        }).join('');

    } catch (e) {
        el.textContent =
            'Unable to load activity: ' + e.message;
    }
}

async function loadPermissions() {
    const el = $('permissionContent');

    const roleHelp = {
        'Super Admin':
            'Full administration, subject to server checks.',
        'HR Manager':
            'HR employee-data tools; activity from all users.',
        'Department Manager':
            'Assigned department information and own activity.',
        'Finance Officer':
            'Approved finance information and own activity.',
        'IT Security Auditor':
            'Security and audit tools; own activity in this dashboard.',
        'Team Lead':
            'Assigned team information and own activity.',
        'Intern':
            'Own employee details and approved directory information.',
        'Employee':
            'Own employee details and approved directory information.'
    };

    el.innerHTML = `
        <div class="permission-summary">

            <strong>Signed-in role:</strong>
            ${esc(role)}

            <p>
                ${esc(roleHelp[role] || 'Permissions are enforced by the server.')}
            </p>

            <strong>Activity visibility:</strong>
            ${admin || hr ? 'All users' : 'Your activity only'}

        </div>

        <h4>Available Datasets</h4>

        <div id="datasetPermissions" class="muted">
            Loading dataset permissions...
        </div>
    `;

    try {
        const ds = await api('/datasets');

        $('datasetPermissions').innerHTML =
            Array.isArray(ds) && ds.length
                ? `
                    <div class="table-scroll">

                        <table class="data-table">

                            <thead>
                                <tr>
                                    <th>Dataset</th>
                                    <th>View</th>
                                    <th>Add</th>
                                    <th>Edit</th>
                                    <th>Delete</th>
                                </tr>
                            </thead>

                            <tbody>
                                ${ds.map(d => `
                                    <tr>
                                        <td>${esc(d.name)}</td>

                                        ${[
                                            'view',
                                            'add',
                                            'edit',
                                            'delete'
                                        ].map(p => `
                                            <td>
                                                ${d.permissions?.[p] ? 'Yes' : 'No'}
                                            </td>
                                        `).join('')}
                                    </tr>
                                `).join('')}
                            </tbody>

                        </table>

                    </div>
                `
                : '<p class="muted">No accessible datasets.</p>';

    } catch (e) {
        $('datasetPermissions').textContent =
            'Dataset permissions unavailable: ' + e.message;
    }
}

async function loadOverview() {
    const el = $('overviewResult');

    el.textContent = 'Loading...';

    try {
        const data = await api('/system/overview');

        el.innerHTML = `
            <pre class="overview-json">
${esc(JSON.stringify(data, null, 2))}
            </pre>
        `;

    } catch (e) {
        el.textContent = e.message;
    }
}

async function loadBackups() {
    const el = $('backupResult');

    if (!el) return;

    el.textContent = 'Loading...';

    try {
        el.innerHTML = table(await api('/backups'));

    } catch (e) {
        el.textContent = e.message;
    }
}

let activeTab = 'activity';

function setTab(tab) {
    activeTab = tab;

    document.querySelectorAll('.tab').forEach(b => {
        b.classList.toggle(
            'active',
            b.dataset.tab === tab
        );

        b.setAttribute(
            'aria-selected',
            String(b.dataset.tab === tab)
        );
    });

    document.querySelectorAll('.tab-panel').forEach(p => {
        p.hidden = p.id !== `panel-${tab}`;
    });

    if (tab === 'activity') loadActivity();
    if (tab === 'permissions') loadPermissions();
    if (tab === 'system') loadOverview();
    if (tab === 'backups') loadBackups();
}

document.querySelectorAll('.tab').forEach(b => {
    b.addEventListener('click', () => {
        setTab(b.dataset.tab);
    });
});

$('advancedToggle').addEventListener('click', () => {
    const content = $('advancedContent');

    const opening = content.hidden;

    content.hidden = !opening;

    $('advancedToggle').setAttribute(
        'aria-expanded',
        String(opening)
    );

    $('advancedArrow').textContent =
        opening
            ? 'Hide options ▴'
            : 'Show options ▾';

    if (opening) {
        setTab(activeTab);
    }
});

$('refreshActivity').addEventListener('click', loadActivity);
$('loadOverview').addEventListener('click', loadOverview);

if ($('loadBackups')) {
    $('loadBackups').addEventListener(
        'click',
        loadBackups
    );
}

if ($('createBackup')) {
    $('createBackup').addEventListener('click', async () => {
        const b = $('createBackup');

        b.disabled = true;

        try {
            const d = await api('/backups', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    destination: 'local_and_cloud'
                })
            });

            alert('Backup created: ' + d.filename);
            loadBackups();

        } catch (e) {
            alert(e.message);

        } finally {
            b.disabled = false;
        }
    });
}

$('logoutBtn').addEventListener('click', async () => {
    try {
        await api('/logout', {
            method: 'POST'
        });
    } catch {}

    sessionStorage.clear();

    for (const k of [
        'token',
        'name',
        'role',
        'page'
    ]) {
        localStorage.removeItem(k);
    }

    location.replace('/index.html');
});

window.refreshDetailedActivity = loadActivity;

})();
