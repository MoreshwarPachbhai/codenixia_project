const loginCard = document.getElementById('login-card');
const dashboardContent = document.getElementById('dashboard-content');
const loginBtn = document.getElementById('login-btn');
const logoutBtn = document.getElementById('logout-btn');
const passwordInput = document.getElementById('admin-password-input');
const loginError = document.getElementById('login-error');
const refreshBtn = document.getElementById('refresh-btn');
const refreshEmailsBtn = document.getElementById('refresh-emails-btn');
const refreshChatsBtn = document.getElementById('refresh-chats-btn');
const searchInput = document.getElementById('search-input');
const filterCourse = document.getElementById('filter-course');
const chatSearchInput = document.getElementById('chat-search-input');
const exportBtn = document.getElementById('export-btn');

const emailStatusSummary = document.getElementById('email-status-summary');
const emailActionFeedback = document.getElementById('email-action-feedback');
const testEmailInput = document.getElementById('test-email-input');
const testEmailBtn = document.getElementById('test-email-btn');
const resendPendingBtn = document.getElementById('resend-pending-btn');
const toggleEmailConfigBtn = document.getElementById('toggle-email-config-btn');
const emailConfigForm = document.getElementById('email-config-form');
const copyGasBtn = document.getElementById('copy-gas-btn');

const detailModal = document.getElementById('detail-modal');
const modalTitle = document.getElementById('modal-title');
const modalBody = document.getElementById('modal-body');
const modalClose = document.getElementById('modal-close');

const themeToggle = document.getElementById('theme-toggle');

let adminPassword = sessionStorage.getItem('codenixia_admin_pw') || '';
let allLeads = [];
let allChats = [];
let allEmails = [];

function escapeHtml(value) {
    if (value === null || value === undefined) return '';
    return String(value)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function applyTheme(theme) {
    const isDark = theme === 'dark';
    document.body.classList.toggle('dark-theme', isDark);
    if (themeToggle) themeToggle.textContent = isDark ? 'Light' : 'Dark';
}

applyTheme(localStorage.getItem('theme') || 'light');
if (themeToggle) {
    themeToggle.addEventListener('click', () => {
        const next = document.body.classList.contains('dark-theme') ? 'light' : 'dark';
        localStorage.setItem('theme', next);
        applyTheme(next);
    });
}

function showModal(title, bodyText) {
    modalTitle.textContent = title;
    modalBody.textContent = bodyText || '(Empty)';
    detailModal.classList.add('open');
}

modalClose.addEventListener('click', () => detailModal.classList.remove('open'));
detailModal.addEventListener('click', (e) => {
    if (e.target === detailModal) detailModal.classList.remove('open');
});

function showAuthenticatedUI() {
    loginCard.style.display = 'none';
    dashboardContent.style.display = 'block';
    logoutBtn.style.display = 'inline-flex';
}

function logoutAdmin() {
    adminPassword = '';
    sessionStorage.removeItem('codenixia_admin_pw');
    dashboardContent.style.display = 'none';
    logoutBtn.style.display = 'none';
    loginCard.style.display = 'block';
    passwordInput.value = '';
    loginError.textContent = '';
}

async function verifyPassword(pw) {
    const response = await fetch('/api/admin/verify', {
        method: 'POST',
        headers: { 'X-Admin-Password': pw },
    });
    return response.ok;
}

async function verifyAndLoadAdmin() {
    const candidate = passwordInput.value.trim();
    if (!candidate) {
        loginError.textContent = 'Please enter the admin password.';
        return;
    }

    loginBtn.disabled = true;
    loginError.textContent = '';
    try {
        const ok = await verifyPassword(candidate);
        if (ok) {
            adminPassword = candidate;
            sessionStorage.setItem('codenixia_admin_pw', adminPassword);
            showAuthenticatedUI();
            loadAdminData();
        } else {
            loginError.textContent = 'Invalid admin password. Check ADMIN_PASSWORD in .env.';
        }
    } catch {
        loginError.textContent = 'Network error during authentication.';
    } finally {
        loginBtn.disabled = false;
    }
}

async function adminFetch(url, options = {}) {
    const headers = { ...(options.headers || {}), 'X-Admin-Password': adminPassword };
    const res = await fetch(url, { ...options, headers });
    if (res.status === 401) {
        logoutAdmin();
        throw new Error('Session expired');
    }
    return res;
}

async function loadAdminData() {
    if (!adminPassword) return;

    await Promise.all([
        loadEmailStatus(),
        loadLeads(),
        loadEmailLogs(),
        loadChats(),
    ]);
    updateStats();
}

async function loadEmailStatus() {
    try {
        const res = await adminFetch('/api/admin/email-status');
        const data = await res.json();
        if (res.ok && data.email) {
            renderEmailStatus(data.email);
        }
    } catch (err) {
        console.error('Failed to load email status', err);
    }
}

function renderEmailStatus(info) {
    const providerNames = {
        brevo: 'Brevo HTTPS API',
        resend: 'Resend HTTPS API',
        webhook: 'HTTPS Webhook / Apps Script',
        smtp: 'SMTP',
        outbox: 'Local Outbox (.eml)',
    };
    const activeLabel = providerNames[info.effective_provider] || info.effective_provider || 'SMTP';
    const modeLabel = info.email_mode === 'auto' ? `Auto (${activeLabel})` : activeLabel;
    const badgeClass = info.ready ? 'badge-sent' : 'badge-pending';
    const readyLabel = info.ready ? 'Ready' : 'Setup Needed';

    let html = `
        <div style="display: flex; flex-wrap: wrap; gap: 0.75rem 1.5rem; align-items: center;">
            <span><span class="badge ${badgeClass}">${escapeHtml(readyLabel)}</span></span>
            <span><strong>Mode:</strong> ${escapeHtml(modeLabel)}</span>
            <span><strong>Sender:</strong> ${escapeHtml(info.sender_email)}</span>
            <span><strong>Admin:</strong> ${escapeHtml(info.admin_email)}</span>
            <span><strong>Server:</strong> ${escapeHtml(info.smtp_server)}:${escapeHtml(info.smtp_port)}</span>
        </div>
    `;
    if (info.reason) {
        const noteColor = info.ready ? 'var(--text-muted)' : 'var(--warning)';
        const notePrefix = info.email_mode === 'auto' ? 'Fallback active: ' : '';
        html += `<div style="margin-top: 0.55rem; color: ${noteColor};">${escapeHtml(notePrefix + info.reason)}</div>`;
    }
    if (info.effective_provider === 'outbox' || info.email_mode === 'outbox') {
        html += `<div style="margin-top: 0.5rem;">Outbox folder: <code>${escapeHtml(info.outbox_dir)}</code></div>`;
    }

    emailStatusSummary.innerHTML = html;

    // Populate config form fields
    document.getElementById('cfg-email-mode').value = info.email_mode || 'auto';
    document.getElementById('cfg-admin-email').value = info.admin_email || '';
    document.getElementById('cfg-smtp-server').value = info.smtp_server || 'smtp.gmail.com';
    document.getElementById('cfg-smtp-port').value = info.smtp_port || 587;
    document.getElementById('cfg-smtp-user').value = info.smtp_user || '';
    document.getElementById('cfg-webhook-url').value = info.email_webhook_url || '';
}

async function loadLeads() {
    try {
        const res = await adminFetch('/api/admin/leads');
        const data = await res.json();
        if (res.ok) {
            allLeads = data.leads || [];
            renderLeads();
        }
    } catch (err) {
        console.error('Failed to load leads', err);
    }
}

async function loadEmailLogs() {
    try {
        const res = await adminFetch('/api/admin/emails');
        const data = await res.json();
        if (res.ok) {
            allEmails = data.emails || [];
            renderEmailLogs();
        }
    } catch (err) {
        console.error('Failed to load email logs', err);
    }
}

async function loadChats() {
    try {
        const res = await adminFetch('/api/admin/chats');
        const data = await res.json();
        if (res.ok) {
            allChats = data.chats || [];
            renderChats();
        }
    } catch (err) {
        console.error('Failed to load chats', err);
    }
}

function updateStats() {
    document.getElementById('stat-total-leads').textContent = allLeads.length;
    const deliveredStatuses = new Set(['sent', 'sent_outbox']);
    const sentCount = allLeads.filter((l) => deliveredStatuses.has(l.email_status)).length;
    const failedCount = allLeads.length - sentCount;
    document.getElementById('stat-emails-sent').textContent = sentCount;
    document.getElementById('stat-emails-failed').textContent = failedCount;
    document.getElementById('stat-total-chats').textContent = allChats.length;
}

function statusBadgeClass(status) {
    if (status === 'sent' || status === 'sent_outbox') return 'badge-sent';
    if (status === 'failed') return 'badge-failed';
    if (status === 'skipped_no_config' || status === 'pending') return 'badge-pending';
    return 'badge-muted';
}

function renderLeads() {
    const searchTerm = searchInput.value.trim().toLowerCase();
    const selectedCourse = filterCourse.value;

    const filtered = allLeads.filter((lead) => {
        const matchesSearch =
            !searchTerm ||
            (lead.name || '').toLowerCase().includes(searchTerm) ||
            (lead.email || '').toLowerCase().includes(searchTerm);
        const matchesCourse = !selectedCourse || lead.interest === selectedCourse;
        return matchesSearch && matchesCourse;
    });

    const tbody = document.querySelector('#leads-table tbody');
    tbody.innerHTML = '';

    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; color: var(--text-muted);">No leads found.</td></tr>';
        return;
    }

    filtered.forEach((lead) => {
        const tr = document.createElement('tr');
        const msgText = lead.message || '-';
        const shortMsg = msgText.length > 60 ? `${msgText.slice(0, 60)}...` : msgText;
        const confStatus = lead.confirmation_status ? ` · student: ${lead.confirmation_status}` : '';
        const errHint = lead.email_error
            ? `<span class="error-hint">${escapeHtml(lead.email_error)}</span>`
            : '';

        tr.innerHTML = `
            <td>#${escapeHtml(lead.id)}</td>
            <td><strong>${escapeHtml(lead.name)}</strong></td>
            <td>
                <div>${escapeHtml(lead.email)}</div>
                <div style="font-size: 0.78rem; color: var(--text-muted);">${escapeHtml(lead.phone || '-')}</div>
            </td>
            <td>${escapeHtml(lead.interest)}</td>
            <td></td>
            <td style="white-space: nowrap;">${escapeHtml(lead.created_at)}</td>
            <td>
                <span class="badge ${statusBadgeClass(lead.email_status)}">${escapeHtml(lead.email_status)}</span>
                <div style="font-size: 0.72rem; color: var(--text-muted); margin-top: 2px;">${escapeHtml(confStatus)}</div>
                ${errHint}
            </td>
            <td>
                <button type="button" class="btn btn-secondary btn-sm resend-lead-btn" data-lead-id="${escapeHtml(lead.id)}">Resend</button>
            </td>
        `;

        const msgCell = tr.children[4];
        if (msgText.length > 60) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'course-action';
            btn.textContent = shortMsg;
            btn.addEventListener('click', () => showModal(`Lead #${lead.id} Message (${lead.name})`, msgText));
            msgCell.appendChild(btn);
        } else {
            msgCell.textContent = msgText;
        }

        tbody.appendChild(tr);
    });

    tbody.querySelectorAll('.resend-lead-btn').forEach((btn) => {
        btn.addEventListener('click', async () => {
            const leadId = btn.getAttribute('data-lead-id');
            btn.disabled = true;
            btn.textContent = 'Sending...';
            try {
                const res = await adminFetch(`/api/admin/leads/${leadId}/resend-email`, { method: 'POST' });
                const data = await res.json();
                if (data.result && data.result.ok) {
                    setEmailFeedback(`Lead #${leadId} email delivered (${data.result.status}).`, 'var(--success)');
                } else {
                    const err = data.result?.error || data.detail || 'Delivery failed.';
                    setEmailFeedback(`Lead #${leadId}: ${err}`, 'var(--danger)');
                }
                await Promise.all([loadLeads(), loadEmailLogs()]);
                updateStats();
            } catch (err) {
                setEmailFeedback(`Failed to resend Lead #${leadId}.`, 'var(--danger)');
            } finally {
                btn.disabled = false;
                btn.textContent = 'Resend';
            }
        });
    });
}

function renderEmailLogs() {
    const tbody = document.querySelector('#emails-table tbody');
    tbody.innerHTML = '';

    if (allEmails.length === 0) {
        tbody.innerHTML = '<tr><td colspan="8" style="text-align: center; color: var(--text-muted);">No email attempts recorded yet.</td></tr>';
        return;
    }

    allEmails.forEach((item) => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td>#${escapeHtml(item.id)}</td>
            <td><span class="badge badge-muted">${escapeHtml(item.email_type)}</span></td>
            <td>${escapeHtml(item.recipient)}</td>
            <td>${escapeHtml(item.subject)}</td>
            <td>${escapeHtml(item.provider)}</td>
            <td>
                <span class="badge ${statusBadgeClass(item.status)}">${escapeHtml(item.status)}</span>
                ${item.error_message ? `<span class="error-hint">${escapeHtml(item.error_message)}</span>` : ''}
            </td>
            <td style="white-space: nowrap;">${escapeHtml(item.created_at)}</td>
            <td><button type="button" class="btn btn-secondary btn-sm view-email-btn">View</button></td>
        `;
        tr.querySelector('.view-email-btn').addEventListener('click', () => {
            const details = [
                `To: ${item.recipient}`,
                `Subject: ${item.subject}`,
                `Provider: ${item.provider}`,
                `Status: ${item.status}`,
                item.eml_path ? `Outbox File: ${item.eml_path}` : null,
                item.error_message ? `Error: ${item.error_message}` : null,
                '',
                item.body_preview || '',
            ]
                .filter((line) => line !== null)
                .join('\n');
            showModal(`Email Log #${item.id}`, details);
        });
        tbody.appendChild(tr);
    });
}

function renderChats() {
    const query = (chatSearchInput?.value || '').trim().toLowerCase();
    const filtered = allChats.filter((chat) => {
        if (!query) return true;
        return (
            (chat.session_id || '').toLowerCase().includes(query) ||
            (chat.user_message || '').toLowerCase().includes(query) ||
            (chat.bot_reply || '').toLowerCase().includes(query)
        );
    });

    const tbody = document.querySelector('#chats-table tbody');
    tbody.innerHTML = '';

    if (filtered.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="text-align: center; color: var(--text-muted);">No chat logs recorded yet.</td></tr>';
        return;
    }

    filtered.forEach((chat) => {
        const tr = document.createElement('tr');
        const reply = chat.bot_reply || '';
        const shortReply = reply.length > 90 ? `${reply.slice(0, 90)}...` : reply;

        tr.innerHTML = `
            <td>#${escapeHtml(chat.id)}</td>
            <td><code>${escapeHtml((chat.session_id || '').slice(0, 14))}</code></td>
            <td>${escapeHtml(chat.user_message)}</td>
            <td></td>
            <td style="white-space: nowrap;">${escapeHtml(chat.created_at)}</td>
        `;

        const replyCell = tr.children[3];
        if (reply.length > 90) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'course-action';
            btn.style.textAlign = 'left';
            btn.textContent = shortReply;
            btn.addEventListener('click', () => {
                showModal(
                    `Chat #${chat.id} (${chat.session_id})`,
                    `User:\n${chat.user_message}\n\nAssistant:\n${reply}`
                );
            });
            replyCell.appendChild(btn);
        } else {
            replyCell.textContent = reply;
        }

        tbody.appendChild(tr);
    });
}

function setEmailFeedback(msg, color) {
    emailActionFeedback.style.color = color;
    emailActionFeedback.textContent = msg;
}

function csvSafeCell(value) {
    let text = String(value ?? '');
    if (/^[=+\-@]/.test(text)) {
        text = "'" + text;
    }
    return `"${text.replace(/"/g, '""')}"`;
}

function exportLeadsCSV() {
    if (allLeads.length === 0) {
        alert('No leads to export.');
        return;
    }
    const headers = ['ID', 'Name', 'Email', 'Phone', 'Interest', 'Message', 'CreatedAt', 'EmailStatus', 'ConfirmationStatus'];
    const rows = allLeads.map((l) =>
        [
            l.id,
            csvSafeCell(l.name),
            csvSafeCell(l.email),
            csvSafeCell(l.phone || ''),
            csvSafeCell(l.interest),
            csvSafeCell(l.message || ''),
            csvSafeCell(l.created_at),
            csvSafeCell(l.email_status),
            csvSafeCell(l.confirmation_status || ''),
        ].join(',')
    );

    const csvText = [headers.join(','), ...rows].join('\n');
    const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'codenixia_leads_export.csv';
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
}

// Tabs
document.querySelectorAll('.tab-btn').forEach((tabBtn) => {
    tabBtn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach((b) => b.classList.remove('active'));
        document.querySelectorAll('.tab-panel').forEach((p) => (p.style.display = 'none'));
        tabBtn.classList.add('active');
        const targetId = tabBtn.getAttribute('data-tab');
        document.getElementById(targetId).style.display = 'block';
    });
});

// Email Control Actions
toggleEmailConfigBtn.addEventListener('click', () => {
    const isHidden = emailConfigForm.style.display === 'none';
    emailConfigForm.style.display = isHidden ? 'block' : 'none';
});

if (copyGasBtn) {
    copyGasBtn.addEventListener('click', async () => {
        const script = [
            'function doPost(e) {',
            '  var data = JSON.parse(e.postData.contents);',
            '  MailApp.sendEmail({',
            '    to: data.to,',
            '    subject: data.subject,',
            '    body: data.text,',
            '    htmlBody: data.html,',
            '    replyTo: data.reply_to',
            '  });',
            '  return ContentService.createTextOutput(JSON.stringify({ ok: true }))',
            '    .setMimeType(ContentService.MimeType.JSON);',
            '}',
        ].join('\n');
        try {
            await navigator.clipboard.writeText(script);
            setEmailFeedback('Google Apps Script copied! Deploy it as a Web App at script.google.com and paste the /exec URL above.', 'var(--success)');
        } catch {
            showModal('Google Apps Script (Webhook Relay)', script);
        }
    });
}

emailConfigForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    const payload = {
        email_mode: document.getElementById('cfg-email-mode').value,
        admin_email: document.getElementById('cfg-admin-email').value.trim() || null,
        smtp_server: document.getElementById('cfg-smtp-server').value.trim() || null,
        smtp_port: parseInt(document.getElementById('cfg-smtp-port').value, 10) || null,
        smtp_user: document.getElementById('cfg-smtp-user').value.trim() || null,
        smtp_password: document.getElementById('cfg-smtp-password').value || null,
        brevo_api_key: document.getElementById('cfg-brevo-key').value.trim() || null,
        resend_api_key: document.getElementById('cfg-resend-key').value.trim() || null,
        email_webhook_url: document.getElementById('cfg-webhook-url').value.trim() || null,
        email_webhook_secret: document.getElementById('cfg-webhook-secret').value.trim() || null,
        persist_to_env: document.getElementById('cfg-persist-env').checked,
    };

    try {
        const res = await adminFetch('/api/admin/email-config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (res.ok) {
            renderEmailStatus(data.email);
            document.getElementById('cfg-smtp-password').value = '';
            document.getElementById('cfg-brevo-key').value = '';
            document.getElementById('cfg-resend-key').value = '';
            document.getElementById('cfg-webhook-secret').value = '';
            setEmailFeedback('Email configuration updated.', 'var(--success)');
        } else {
            setEmailFeedback(data.detail || 'Failed to update configuration.', 'var(--danger)');
        }
    } catch {
        setEmailFeedback('Error updating email configuration.', 'var(--danger)');
    }
});

testEmailBtn.addEventListener('click', async () => {
    const recipient = testEmailInput.value.trim() || null;
    testEmailBtn.disabled = true;
    testEmailBtn.textContent = 'Sending...';
    try {
        const res = await adminFetch('/api/admin/test-email', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ recipient }),
        });
        const data = await res.json();
        if (data.result?.ok) {
            setEmailFeedback(`Test email delivered to ${data.result.recipient} (${data.result.status}).`, 'var(--success)');
        } else {
            setEmailFeedback(data.result?.error || 'Test email failed.', 'var(--danger)');
        }
        await loadEmailLogs();
    } catch {
        setEmailFeedback('Network error sending test email.', 'var(--danger)');
    } finally {
        testEmailBtn.disabled = false;
        testEmailBtn.textContent = 'Send Test Email';
    }
});

resendPendingBtn.addEventListener('click', async () => {
    resendPendingBtn.disabled = true;
    resendPendingBtn.textContent = 'Retrying...';
    try {
        const res = await adminFetch('/api/admin/leads/resend-pending', { method: 'POST' });
        const data = await res.json();
        const okCount = (data.results || []).filter((r) => r.ok).length;
        setEmailFeedback(`Processed ${data.processed_count} unsent lead(s); ${okCount} delivered.`, okCount > 0 ? 'var(--success)' : 'var(--warning)');
        await Promise.all([loadLeads(), loadEmailLogs()]);
        updateStats();
    } catch {
        setEmailFeedback('Error retrying pending emails.', 'var(--danger)');
    } finally {
        resendPendingBtn.disabled = false;
        resendPendingBtn.textContent = 'Retry Unsent';
    }
});

loginBtn.addEventListener('click', verifyAndLoadAdmin);
logoutBtn.addEventListener('click', logoutAdmin);
passwordInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') verifyAndLoadAdmin();
});
refreshBtn.addEventListener('click', loadAdminData);
refreshEmailsBtn.addEventListener('click', loadAdminData);
refreshChatsBtn.addEventListener('click', loadAdminData);
searchInput.addEventListener('input', renderLeads);
filterCourse.addEventListener('change', renderLeads);
if (chatSearchInput) chatSearchInput.addEventListener('input', renderChats);
exportBtn.addEventListener('click', exportLeadsCSV);

// Auto-restore session if password is still valid
if (adminPassword) {
    verifyPassword(adminPassword)
        .then((ok) => {
            if (ok) {
                showAuthenticatedUI();
                loadAdminData();
            } else {
                logoutAdmin();
            }
        })
        .catch(() => logoutAdmin());
}
