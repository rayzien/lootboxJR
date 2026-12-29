/**
 * LOOTBOX JR — Unified Live WebSocket, Multi-Account & OwO Control Frontend
 * Zero emojis, unified Dark Obsidian Crimson UI.
 */

window.PROJECT_INFO = {
    name: 'LOOTBOX JR',
    version: 'v2.1.1',
    developer: 'rayzien'
};

let socket = null;
let localConfig = {};
let owoHistory = [];
let logEntriesCache = [];
let logActiveFilter = 'all';
let logAutoScroll = true;
let notificationsEnabled = false;
let notificationHistory = [];
let loadedGuilds = [];
let checkedGuilds = [];
let checkedChannels = [];
let activeTargetInput = '';
let activeTargetContainer = '';
let activeTargetToken = '';
let guildChannelNamesCache = {};
let navbarProfileTokenLoaded = '';
let selfListenEnabled = false;
let customLoops = [];
let activeLoopId = '';
let activeRunningLoopState = { loop_id: '', loop_name: '', step_index: 0, total_steps: 0, command: '', status: 'idle' };

try {
    const savedNotif = localStorage.getItem('lbjr_notif_history');
    if (savedNotif) notificationHistory = JSON.parse(savedNotif) || [];
} catch (e) {}

function _escapeHtml(str) {
    return String(str == null ? '' : str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

function _nowTimeStr() {
    return new Date().toTimeString().slice(0, 8);
}

/* ── Audio Feedback ── */
const AudioCtx = window.AudioContext || window.webkitAudioContext;
let audioCtx = null;

function playSound(type) {
    try {
        if (!AudioCtx) return;
        if (!audioCtx) audioCtx = new AudioCtx();
        if (audioCtx.state === 'suspended') audioCtx.resume();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        const now = audioCtx.currentTime;
        if (type === 'fail') {
            osc.type = 'sawtooth';
            osc.frequency.setValueAtTime(300, now);
            osc.frequency.exponentialRampToValueAtTime(110, now + 0.35);
            gain.gain.setValueAtTime(0.06, now);
            gain.gain.linearRampToValueAtTime(0.001, now + 0.35);
            osc.start(now); osc.stop(now + 0.35);
        } else {
            osc.type = 'triangle';
            osc.frequency.setValueAtTime(type === 'toggle-off' ? 420 : 520, now);
            osc.frequency.exponentialRampToValueAtTime(type === 'toggle-off' ? 240 : 760, now + 0.14);
            gain.gain.setValueAtTime(0.05, now);
            gain.gain.linearRampToValueAtTime(0.001, now + 0.14);
            osc.start(now); osc.stop(now + 0.14);
        }
    } catch (e) {}
}

/* ── Notifications ── */
function renderNotifHistory() {
    const listEl = document.getElementById('notif-history-list');
    const dotEl = document.getElementById('notif-dot');
    if (dotEl) dotEl.classList.toggle('has-unread', notificationHistory.length > 0);
    if (!listEl) return;
    if (notificationHistory.length === 0) {
        listEl.innerHTML = '<div class="notif-empty">No notifications yet.</div>';
        return;
    }
    listEl.innerHTML = notificationHistory.map(item => `
        <div class="notif-history-item">
            <div class="notif-item-top"><span>${_escapeHtml(item.title)}</span><span class="notif-item-time">${_escapeHtml(item.time)}</span></div>
            <div class="notif-item-body">${_escapeHtml(item.body)}</div>
        </div>
    `).join('');
}

function recordNotificationEvent(title, body, timeStr = '') {
    const cleanTitle = String(title || 'SYSTEM');
    const cleanBody = String(body || '');
    const tVal = String(timeStr || _nowTimeStr());
    if (notificationHistory.some(x => x.title === cleanTitle && x.body === cleanBody && x.time === tVal)) return;
    notificationHistory.unshift({ title: cleanTitle, body: cleanBody, time: tVal });
    if (notificationHistory.length > 80) notificationHistory.pop();
    try { localStorage.setItem('lbjr_notif_history', JSON.stringify(notificationHistory)); } catch (e) {}
    renderNotifHistory();
}

function toggleNotifHistory(forceState) {
    const panel = document.getElementById('notif-history-panel');
    if (!panel) return;
    const nextOpen = typeof forceState === 'boolean' ? forceState : !panel.classList.contains('open');
    panel.classList.toggle('open', nextOpen);
    panel.setAttribute('aria-hidden', nextOpen ? 'false' : 'true');
    if (nextOpen) renderNotifHistory();
}

function clearNotifHistory() {
    notificationHistory = [];
    try { localStorage.removeItem('lbjr_notif_history'); } catch (e) {}
    renderNotifHistory();
}

function showToast(title, body, timeStr = '') {
    if (title !== 'SYSTEM' || !String(body || '').includes('WebSocket')) {
        recordNotificationEvent(title, body, timeStr);
    }
    const ntTitle = document.getElementById('nt-title');
    const ntBody = document.getElementById('nt-body');
    const toast = document.getElementById('notif-toast');
    if (ntTitle) ntTitle.textContent = title;
    if (ntBody) ntBody.textContent = body;
    if (toast) {
        toast.classList.add('show');
        setTimeout(() => toast.classList.remove('show'), 4200);
    }
}

function closeToast() {
    const t = document.getElementById('notif-toast');
    if (t) t.classList.remove('show');
}

async function requestNotif() {
    if (!('Notification' in window) || Notification.permission === 'granted' || Notification.permission === 'denied') {
        toggleNotifHistory();
        return;
    }
    const perm = await Notification.requestPermission();
    notificationsEnabled = perm === 'granted';
    toggleNotifHistory(true);
}

/* ── Status Indicator & Stepper ── */
function applyBotStatusUI(statusStr) {
    const s = String(statusStr || 'running').toLowerCase();
    const ind = document.getElementById('hero-status-indicator');
    const txt = document.getElementById('hero-status-text');
    let cls = 'state-running';
    let label = '◈ RUNNING';
    if (s === 'hanged_up' || s === 'paused') {
        cls = 'state-hanged-up';
        label = '▲ HANGED UP';
    } else if (s === 'captcha_detected' || s === 'captcha') {
        cls = 'state-captcha';
        label = '⬡ CAPTCHA DETECTED';
    }
    if (ind) ind.className = `status-indicator ${cls}`;
    if (txt) txt.textContent = label;
}

function applyBalanceUI(val) {
    const num = parseInt(String(val || '0').replace(/,/g, ''), 10) || 0;
    const el = document.getElementById('hero-balance-num');
    if (el) el.textContent = num.toLocaleString();
}

function setStepperStage(stage, detail = '') {
    const bar = document.getElementById('flow-bar');
    const n1 = document.getElementById('flow-node-1');
    const n2 = document.getElementById('flow-node-2');
    const n3 = document.getElementById('flow-node-3');
    const l1 = document.getElementById('flow-label-1');
    const l2 = document.getElementById('flow-label-2');
    const l3 = document.getElementById('flow-label-3');
    const det = document.getElementById('flow-details');
    if (!bar) return;

    [n1, n2, n3].forEach(n => n && n.classList.remove('active'));
    [l1, l2, l3].forEach(l => l && l.classList.remove('is-lit'));

    if (stage === 'scan') {
        bar.style.width = '20%';
        if (n1) n1.classList.add('active');
        if (l1) l1.classList.add('is-lit');
    } else if (stage === 'dispatch') {
        bar.style.width = '60%';
        [n1, n2].forEach(n => n && n.classList.add('active'));
        [l1, l2].forEach(l => l && l.classList.add('is-lit'));
    } else if (stage === 'looted') {
        bar.style.width = '100%';
        [n1, n2, n3].forEach(n => n && n.classList.add('active'));
        [l1, l2, l3].forEach(l => l && l.classList.add('is-lit'));
    } else {
        bar.style.width = '0%';
    }
    if (det && detail) det.textContent = detail;
}

function updateHomeMetrics() {
    const setTxt = (id, v) => { const el = document.getElementById(id); if (el) el.textContent = String(v || '0'); };
    setTxt('metric-hunts', localConfig.hunt_count || '0');
    setTxt('metric-battles', localConfig.battle_count || '0');
    setTxt('metric-prays', localConfig.pray_count || '0');
    setTxt('metric-lootboxes', (parseInt(localConfig.lootbox_count || '0', 10) || 0) + (parseInt(localConfig.crate_count || '0', 10) || 0));
    setTxt('metric-dailies', localConfig.daily_count || '0');
    applyBalanceUI(localConfig.owo_balance || '0');
    const paused = String(localConfig.captcha_paused || '').toLowerCase() === 'true';
    const owoOn = String(localConfig.owo_enabled || 'true').toLowerCase() === 'true';
    applyBotStatusUI(paused ? 'captcha_detected' : (owoOn ? (localConfig.bot_status || 'running') : 'hanged_up'));
}

/* ── Persistent OwO Captcha Alert Banner ── */
function _safeHttpUrl(rawUrl) {
    const u = String(rawUrl || '').trim();
    return /^https?:\/\/[^\s"'<>]+$/i.test(u) ? u : '';
}

function renderCaptchaBanner(alertData = null) {
    const paused = alertData ? Boolean(alertData.paused) : (String(localConfig.captcha_paused || '').toLowerCase() === 'true');
    const rawUrl = alertData && alertData.url ? alertData.url : (localConfig.captcha_url || '');
    const safeUrl = _safeHttpUrl(rawUrl);

    let banner = document.getElementById('zeus-captcha-banner');
    if (!paused) {
        if (banner) banner.style.display = 'none';
        return;
    }

    if (!banner) {
        banner = document.createElement('div');
        banner.id = 'zeus-captcha-banner';
        banner.className = 'zeus-captcha-banner';
        banner.setAttribute('role', 'alert');
        banner.innerHTML = `
            <div class="zeus-captcha-inner">
                <div class="zeus-captcha-copy">
                    <div class="zeus-captcha-badge">OWO HUMAN VERIFICATION REQUIRED — ALL LOOPS PAUSED</div>
                    <div class="zeus-captcha-sub">Complete OwO's captcha below, then click Resume or type <code>${_escapeHtml(localConfig.prefix || '.')}resume</code> in Discord.</div>
                    <div class="zeus-captcha-url-row">
                        <a id="zeus-captcha-link" class="zeus-captcha-url" target="_blank" rel="noopener noreferrer"></a>
                    </div>
                </div>
                <div class="zeus-captcha-actions">
                    <a id="zeus-captcha-open-btn" class="btn btn-primary" target="_blank" rel="noopener noreferrer">OPEN LINK</a>
                    <button type="button" class="btn btn-ghost-dark" onclick="copyCaptchaLink()">COPY URL</button>
                    <button type="button" id="zeus-captcha-resume-btn" class="zeus-captcha-resume-btn" onclick="resumeFromCaptcha()">I VERIFIED — RESUME</button>
                </div>
            </div>
        `;
        document.body.appendChild(banner);
    }

    const linkEl = document.getElementById('zeus-captcha-link');
    const openBtn = document.getElementById('zeus-captcha-open-btn');
    if (linkEl) {
        if (safeUrl) {
            linkEl.href = safeUrl;
            linkEl.textContent = safeUrl;
        } else {
            linkEl.removeAttribute('href');
            linkEl.textContent = 'Check Discord DM or OwO channel for verification prompt';
        }
    }
    if (openBtn) {
        if (safeUrl) {
            openBtn.href = safeUrl;
            openBtn.style.display = 'inline-flex';
        } else {
            openBtn.style.display = 'none';
        }
    }
    banner.style.display = 'block';
}

function copyCaptchaLink() {
    const u = _safeHttpUrl(localConfig.captcha_url || '');
    if (!u) return showToast('CAPTCHA', 'No verification URL recorded.');
    if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(u).then(() => showToast('COPIED', 'Captcha link copied to clipboard.')).catch(() => {});
    }
}

async function resumeFromCaptcha() {
    playSound('toggle-on');
    const btn = document.getElementById('zeus-captcha-resume-btn');
    if (btn) { btn.disabled = true; btn.textContent = 'RESUMING...'; }
    try {
        const r = await fetch('/api/captcha/resume', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ restore_auto: true })
        });
        if (r.ok) {
            const d = await r.json();
            if (d.config) localConfig = d.config;
            renderCaptchaBanner({ paused: false });
            updateHomeMetrics();
            renderConfigToInputs();
            showToast('RESUMED', 'Human verification cleared — OwO loops resumed.');
            return;
        }
    } catch (e) {}
    if (btn) { btn.disabled = false; btn.textContent = 'I VERIFIED — RESUME'; }
}

/* ── Quick OwO Actions ── */
async function triggerOwoAction(action) {
    playSound('click');
    try {
        const r = await fetch('/api/owo/action', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ action })
        });
        const d = await r.json();
        showToast(d.success ? 'DISPATCHED' : 'ACTION BLOCKED', d.success ? `Sent ${d.command}` : (d.error || 'Failed'));
    } catch (e) {
        showToast('ERROR', String(e));
    }
}

async function toggleMasterEngine() {
    const cur = String(localConfig.owo_enabled || 'true').toLowerCase() === 'true';
    const next = !cur;
    playSound(next ? 'toggle-on' : 'toggle-off');
    await pushConfig({
        owo_enabled: next ? 'true' : 'false',
        bot_status: next ? 'running' : 'hanged_up'
    });
    updateHomeMetrics();
}

/* ── Logs Terminal Console ── */
function _classifyLogCategory(msg) {
    const m = String(msg || '').toUpperCase();
    if (m.includes('ERROR') || m.includes('FAIL') || m.includes('CRASH') || m.includes('CAPTCHA')) return 'error';
    if (m.includes('SUPABASE') || m.includes('JR_') || m.includes('LBJR_')) return 'supabase';
    if (m.includes('[CMD') || m.includes('CMD TRACK')) return 'cmd';
    if (m.includes('LOOTBOX') || m.includes('CRATE') || m.includes('CASH') || m.includes('COWONCY')) return 'loot';
    if (m.includes('HUNT') || m.includes('BATTLE')) return 'hunt';
    return 'owo';
}

function _logMatchesFilter(item) {
    const cat = _classifyLogCategory(item.msg);
    if (logActiveFilter !== 'all' && cat !== logActiveFilter) return false;
    const q = (document.getElementById('log-search') || {}).value?.trim().toLowerCase() || '';
    if (q && !String(item.msg || '').toLowerCase().includes(q) && !String(item.time || '').toLowerCase().includes(q)) return false;
    return true;
}

function _createLogRowEl(item) {
    const cat = _classifyLogCategory(item.msg);
    const row = document.createElement('div');
    row.className = 'feed-row';
    row.innerHTML = `<span class="feed-time">[${_escapeHtml(item.time || '--:--:--')}]</span><span class="feed-tag tag-${cat}">${cat.toUpperCase()}</span><span class="feed-msg">${_escapeHtml(item.msg || '')}</span>`;
    return row;
}

function renderLogsFeed() {
    const feed = document.getElementById('log-feed');
    if (!feed) return;
    const filtered = logEntriesCache.filter(_logMatchesFilter);
    feed.innerHTML = '';
    filtered.forEach(item => feed.appendChild(_createLogRowEl(item)));
    const cnt = document.getElementById('log-count');
    if (cnt) cnt.textContent = `${filtered.length} LINES`;
    if (logAutoScroll) feed.scrollTop = feed.scrollHeight;
}

function setLogFilter(filterName, btnEl) {
    logActiveFilter = filterName || 'all';
    document.querySelectorAll('.log-filter-bar .log-filter-btn').forEach(b => b.classList.remove('active'));
    if (btnEl) btnEl.classList.add('active');
    renderLogsFeed();
}

function filterLogsView() { renderLogsFeed(); }

function toggleLogAutoScroll() {
    logAutoScroll = !logAutoScroll;
    const btn = document.getElementById('log-autoscroll-btn');
    if (btn) {
        btn.textContent = logAutoScroll ? 'AUTO-SCROLL: ON' : 'AUTO-SCROLL: OFF';
        btn.classList.toggle('active', logAutoScroll);
    }
    if (logAutoScroll) renderLogsFeed();
}

async function clearLogsView() {
    logEntriesCache = [];
    renderLogsFeed();
    try { await fetch('/api/logs/clear', { method: 'POST' }); } catch (e) {}
}

/* ── History Ledger ── */
function renderOwoHistoryGallery() {
    const container = document.getElementById('historyGallery');
    if (!container) return;
    const q = (document.getElementById('searchHistory') || {}).value?.toLowerCase() || '';
    const filter = (document.getElementById('filterHistory') || {}).value || 'all';
    let list = [...owoHistory];
    if (filter !== 'all') list = list.filter(x => String(x.event_type || '').toUpperCase() === filter);
    if (q) list = list.filter(x => JSON.stringify(x).toLowerCase().includes(q));

    if (list.length === 0) {
        container.innerHTML = `<div style="grid-column:1/-1; color:rgba(255,255,255,0.45); padding:28px; text-align:center;">No OwO activity recorded yet.</div>`;
        return;
    }

    container.innerHTML = list.map(row => `
        <div class="history-card">
            <div class="history-card-top">
                <span class="rarity-badge">${_escapeHtml(row.event_type || 'OWO')}</span>
                <span class="date-badge">${_escapeHtml(row.time || '')}</span>
            </div>
            <h3 style="font-size:15px; color:#fff;">${_escapeHtml(row.item_name || 'Event')}</h3>
            <div style="font-size:13px; color:var(--c2); font-weight:700;">${_escapeHtml(row.amount || '')}</div>
            <p style="font-size:12px; color:rgba(255,255,255,0.62); line-height:1.45;">${_escapeHtml(row.details || '')}</p>
            <div style="font-size:11px; color:rgba(255,255,255,0.4); margin-top:auto;">Account: ${_escapeHtml(row.account_name || 'Account 1')}</div>
        </div>
    `).join('');
}

async function clearOwoHistory() {
    if (!confirm('Clear all recorded OwO history?')) return;
    await fetch('/api/history/clear', { method: 'POST' });
    owoHistory = [];
    renderOwoHistoryGallery();
    showToast('CLEARED', 'OwO history cleared.');
}

/* ── Config Push / Bind ── */
const SERVER_MANAGED_KEYS = new Set([
    'owo_balance', 'hunt_count', 'battle_count', 'pray_count', 'daily_count',
    'lootbox_count', 'crate_count', 'captcha_paused', 'captcha_url',
    'captcha_channel_id', 'captcha_detected_at', 'captcha_prev_owo'
]);

async function pushConfig(deltaOverride = null) {
    let payload = {};
    if (deltaOverride && typeof deltaOverride === 'object') {
        payload = { ...deltaOverride };
    } else {
        Object.keys(localConfig || {}).forEach(k => {
            if (!SERVER_MANAGED_KEYS.has(k)) payload[k] = localConfig[k];
        });
    }
    if (Object.keys(payload).length === 0) return;
    Object.assign(localConfig, payload);
    if (payload._delete_keys) {
        (payload._delete_keys || []).forEach(k => delete localConfig[k]);
    }
    if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ type: 'update_config', data: payload }));
        return;
    }
    try {
        await fetch('/api/config', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
    } catch (e) {}
}

function renderConfigToInputs() {
    const mapText = ['prefix', 'owo_prefix', 'hunt_delay', 'battle_delay', 'pray_delay', 'cash_delay'];
    mapText.forEach(id => {
        const el = document.getElementById(id);
        if (el && document.activeElement !== el) el.value = localConfig[id] || '';
    });

    const lidEl = document.getElementById('listener_id');
    if (lidEl && document.activeElement !== lidEl) {
        const raw = String(localConfig.listener_id || 'self');
        const parts = raw.split(',').map(s => s.trim()).filter(Boolean);
        selfListenEnabled = parts.some(p => p.toLowerCase() === 'self');
        lidEl.value = parts.filter(p => p.toLowerCase() !== 'self').join(',');
        const rs = document.getElementById('restrictSwitch');
        if (rs) rs.className = 'toggle-switch' + (selfListenEnabled ? ' active' : '');
        loadUserProfiles(false);
    }

    const bindSwitch = (elId, cfgKey, def = true) => {
        const el = document.getElementById(elId);
        if (!el) return;
        const on = String(localConfig[cfgKey] ?? (def ? 'true' : 'false')).toLowerCase() === 'true';
        el.className = 'toggle-switch' + (on ? ' active' : '');
    };

    bindSwitch('owoSwitch', 'owo_enabled', true);
    bindSwitch('huntSwitch', 'hunt_enabled', true);
    bindSwitch('battleSwitch', 'battle_enabled', true);
    bindSwitch('praySwitch', 'pray_enabled', true);
    bindSwitch('dailySwitch', 'daily_enabled', true);
    bindSwitch('lootboxSwitch', 'lootbox_enabled', false);
    bindSwitch('cashSwitch', 'cash_sync_enabled', true);
    bindSwitch('notifySwitch', 'notifications_enabled', true);
    bindSwitch('afkSwitch', 'afk_enabled', false);

    const praySel = document.getElementById('pray_mode');
    if (praySel && document.activeElement !== praySel) praySel.value = localConfig.pray_mode || 'pray';

    renderCaptchaBanner();
    updateHomeMetrics();
}

function toggleSettingBool(key, elId, def = true) {
    const cur = String(localConfig[key] ?? (def ? 'true' : 'false')).toLowerCase() === 'true';
    const next = !cur;
    localConfig[key] = next ? 'true' : 'false';
    const el = document.getElementById(elId);
    if (el) el.className = 'toggle-switch' + (next ? ' active' : '');
    playSound(next ? 'toggle-on' : 'toggle-off');
    const delta = { [key]: localConfig[key] };
    if (key === 'owo_enabled') delta.bot_status = next ? 'running' : 'hanged_up';
    pushConfig(delta);
}

function toggleRestrictSelf() {
    selfListenEnabled = !selfListenEnabled;
    const rs = document.getElementById('restrictSwitch');
    if (rs) rs.className = 'toggle-switch' + (selfListenEnabled ? ' active' : '');
    playSound(selfListenEnabled ? 'toggle-on' : 'toggle-off');
    const input = document.getElementById('listener_id');
    const ids = input ? input.value.trim().split(',').map(s => s.trim()).filter(s => s && s !== 'self') : [];
    if (selfListenEnabled) ids.unshift('self');
    pushConfig({ listener_id: ids.join(',') });
}

async function saveAllSettings() {
    playSound('click');
    const getVal = id => (document.getElementById(id) || {}).value?.trim();
    const delta = {};
    ['prefix', 'owo_prefix', 'pray_mode', 'hunt_delay', 'battle_delay', 'pray_delay', 'cash_delay'].forEach(k => {
        const v = getVal(k);
        if (v !== undefined) delta[k] = v;
    });
    const lid = getVal('listener_id');
    if (lid !== undefined) {
        const ids = lid.split(',').map(s => s.trim()).filter(s => s && s !== 'self');
        if (selfListenEnabled) ids.unshift('self');
        delta.listener_id = ids.join(',');
    }
    await pushConfig(delta);
    showToast('SETTINGS SAVED', 'Synchronized with runtime & Supabase jr_config.');
}

async function loadUserProfiles(save = false) {
    const input = document.getElementById('listener_id');
    const box = document.getElementById('user-profiles-container');
    if (!input || !box) return;
    const ids = input.value.trim().split(',').map(s => s.trim()).filter(s => s && s !== 'self');
    if (save) {
        const combined = [...ids];
        if (selfListenEnabled) combined.unshift('self');
        pushConfig({ listener_id: combined.join(',') });
    }
    if (ids.length === 0) { box.innerHTML = ''; return; }
    let html = '';
    for (const uid of ids) {
        try {
            const r = await fetch(`/api/discord/user?id=${encodeURIComponent(uid)}`);
            if (r.ok) {
                const d = await r.json();
                if (d.id) {
                    const av = getDiscordAvatarUrl(d);
                    html += `<div style="display:flex; align-items:center; gap:6px; background:rgba(255,255,255,0.08); padding:4px 10px; border-radius:6px;"><img src="${av}" onerror="this.src='/assets/favicon.svg'" style="width:22px; height:22px; border-radius:50%;"> <span style="font-size:12px;">${_escapeHtml(d.global_name || d.username)}</span></div>`;
                    continue;
                }
            }
        } catch (e) {}
        html += `<div style="font-size:12px; color:#ff6b78; padding:4px 8px;">ID: ${_escapeHtml(uid)}</div>`;
    }
    box.innerHTML = html;
}

/* ── Discord PFP & Unlimited Profiles / Channels ── */
function getDiscordAvatarUrl(user) {
    if (user && user.avatar) {
        const ext = String(user.avatar).startsWith('a_') ? 'gif' : 'png';
        return `https://cdn.discordapp.com/avatars/${user.id}/${user.avatar}.${ext}?size=128`;
    }
    return '/assets/favicon.svg';
}

async function loadNavbarUserProfile(force = false) {
    const token = (localConfig.token || '').trim();
    const img = document.getElementById('nav-user-avatar');
    const name = document.getElementById('nav-user-name');
    if (!img || !name) return;
    if (!token) { name.textContent = 'ADD TOKEN'; return; }
    if (!force && navbarProfileTokenLoaded === token) return;
    try {
        const r = await fetch(`/api/discord/me?token=${encodeURIComponent(token)}`);
        if (r.ok) {
            const d = await r.json();
            if (d.id) {
                img.src = getDiscordAvatarUrl(d);
                name.textContent = d.global_name || d.username;
                navbarProfileTokenLoaded = token;
                return;
            }
        }
    } catch (e) {}
    name.textContent = 'OFFLINE';
}

function getAccountKeys(idx) {
    const n = parseInt(idx, 10) || 1;
    const suf = n === 1 ? '' : String(n);
    return { idx: n, tKey: 'token' + suf, cKey: 'owo_channel' + suf, aKey: 'afk_msg' + n, sKey: 'token_status' + suf };
}

function getConfiguredAccountIndices(cfg) {
    const out = [];
    Object.keys(cfg || {}).forEach(k => {
        if (!k.startsWith('token') || k.startsWith('token_status')) return;
        const val = String(cfg[k] || '').trim();
        if (!val) return;
        const suf = k.slice('token'.length);
        const n = suf === '' ? 1 : (/^\d+$/.test(suf) ? parseInt(suf, 10) : null);
        if (n && !out.includes(n)) out.push(n);
    });
    return out.sort((a, b) => a - b);
}

async function fetchProfileCard(token, targetId) {
    const box = document.getElementById(targetId);
    if (!box) return;
    try {
        const r = await fetch(`/api/discord/me?token=${encodeURIComponent(token)}`);
        if (r.ok) {
            const d = await r.json();
            if (d.id) {
                const av = getDiscordAvatarUrl(d);
                box.innerHTML = `
                    <div style="display:flex; align-items:center; gap:14px; background:rgba(20,20,28,0.92); padding:12px 14px; border-radius:10px; border:1px solid rgba(255,255,255,0.12);">
                        <img src="${av}" onerror="this.src='/assets/favicon.svg'" style="width:52px; height:52px; border-radius:50%; border:2px solid var(--c1); object-fit:cover;">
                        <div style="min-width:0;">
                            <div style="font-family:'Bebas Neue'; font-size:21px; color:#fff;">${_escapeHtml(d.global_name || d.username)}</div>
                            <div style="font-size:12px; color:rgba(255,255,255,0.65);">ID: <span style="color:var(--c2); font-family:monospace;">${_escapeHtml(d.id)}</span></div>
                        </div>
                    </div>`;
                return;
            }
        }
    } catch (e) {}
    box.innerHTML = '<div style="font-size:12px; color:#ff6b78;">Invalid or unreachable Discord token.</div>';
}

function getDiscordGuildIconHtml(g) {
    if (g && g.icon) {
        const ext = String(g.icon).startsWith('a_') ? 'gif' : 'png';
        const initials = _escapeHtml((g.name || 'SV').slice(0, 2).toUpperCase());
        return `<img class="guild-pfp-img" src="https://cdn.discordapp.com/icons/${g.id}/${g.icon}.${ext}?size=128" alt="" onerror="this.outerHTML='<span class=guild-pfp-monogram>${initials}</span>'">`;
    }
    return `<span class="guild-pfp-monogram">${_escapeHtml((g && g.name ? g.name : 'SV').slice(0, 2).toUpperCase())}</span>`;
}

async function loadDiscordServers(inputId, containerId, token = '') {
    activeTargetInput = inputId;
    activeTargetContainer = containerId;
    activeTargetToken = token;
    const container = document.getElementById(containerId);
    if (!container) return;
    container.style.display = 'flex';
    container.innerHTML = '<div style="font-size:12px; color:var(--c2); padding:8px;">Loading servers live from Discord...</div>';
    try {
        const r = await fetch(`/api/discord/guilds?token=${encodeURIComponent(token)}`);
        const data = await r.json();
        if (!Array.isArray(data)) {
            container.innerHTML = `<div style="font-size:12px; color:#ff6b78; padding:8px;">${_escapeHtml(data.message || data.error || 'Failed to load servers.')}</div>`;
            return;
        }
        loadedGuilds = data;
        const inputEl = document.getElementById(inputId);
        const curList = ((inputEl ? inputEl.value : '') || '').split(',').map(s => s.trim()).filter(Boolean);
        checkedGuilds = curList.filter(id => loadedGuilds.some(g => g.id === id));
        checkedChannels = curList.filter(id => !loadedGuilds.some(g => g.id === id));

        container.innerHTML = `
            <div style="display:flex; justify-content:space-between; font-size:11px; color:rgba(255,255,255,0.62); padding:0 4px 4px;">
                <span>${loadedGuilds.length} Discord server(s) synced (No limits)</span>
                <span style="color:var(--c2); font-weight:700;">LIVE</span>
            </div>
        ` + loadedGuilds.map(g => {
            const checked = checkedGuilds.includes(g.id) ? 'checked' : '';
            return `
                <div class="server-card">
                    <div class="server-card-head">
                        <div class="server-identity">${getDiscordGuildIconHtml(g)}<span style="font-size:13px; font-weight:700; color:#fff;">${_escapeHtml(g.name)}</span></div>
                        <div class="server-controls">
                            <label class="guild-toggle-pill"><input type="checkbox" class="zeus-checkbox" id="guild_${g.id}" ${checked} onchange="toggleGuild('${g.id}')"><span>All Channels</span></label>
                            <button type="button" class="btn btn-ghost-dark" style="padding:5px 10px; font-size:11px;" onclick="loadGuildChannels('${g.id}')">Channels ↴</button>
                        </div>
                    </div>
                    <div id="channels_${g.id}" class="channels-pill-grid"></div>
                </div>
            `;
        }).join('');
    } catch (e) {
        container.innerHTML = '<div style="font-size:12px; color:#ff6b78; padding:8px;">Network error fetching servers.</div>';
    }
}

async function loadGuildChannels(guildId) {
    const box = document.getElementById(`channels_${guildId}`);
    if (!box) return;
    if (box.style.display === 'flex') { box.style.display = 'none'; return; }
    box.style.display = 'flex';
    if (box.innerHTML !== '') return;
    box.innerHTML = '<span style="font-size:12px; color:var(--c2);">Loading text channels...</span>';
    try {
        const r = await fetch(`/api/discord/channels?guild_id=${encodeURIComponent(guildId)}&token=${encodeURIComponent(activeTargetToken)}`);
        const data = await r.json();
        const textChans = Array.isArray(data) ? data.filter(c => c.type === 0 || c.type === 5) : [];
        if (textChans.length === 0) { box.innerHTML = '<span style="font-size:12px; color:rgba(255,255,255,0.5);">No text channels found.</span>'; return; }
        box.innerHTML = textChans.map(c => {
            guildChannelNamesCache[c.id] = c.name;
            const sel = checkedChannels.includes(c.id);
            return `<label class="channel-chip ${sel ? 'is-selected' : ''}" id="chip_${c.id}"><input type="checkbox" class="zeus-checkbox" id="chan_${c.id}" ${sel ? 'checked' : ''} onchange="toggleChannel('${c.id}')"><span>#${_escapeHtml(c.name)}</span></label>`;
        }).join('');
    } catch (e) {
        box.innerHTML = '<span style="font-size:12px; color:#ff6b78;">Failed loading channels.</span>';
    }
}

function toggleGuild(id) {
    const cb = document.getElementById(`guild_${id}`);
    if (cb && cb.checked) { if (!checkedGuilds.includes(id)) checkedGuilds.push(id); }
    else checkedGuilds = checkedGuilds.filter(x => x !== id);
    const inp = document.getElementById(activeTargetInput);
    if (inp) inp.value = [...checkedGuilds, ...checkedChannels].join(',');
}

function toggleChannel(id) {
    const cb = document.getElementById(`chan_${id}`);
    const chip = document.getElementById(`chip_${id}`);
    if (cb && cb.checked) { if (!checkedChannels.includes(id)) checkedChannels.push(id); if (chip) chip.classList.add('is-selected'); }
    else { checkedChannels = checkedChannels.filter(x => x !== id); if (chip) chip.classList.remove('is-selected'); }
    const inp = document.getElementById(activeTargetInput);
    if (inp) inp.value = [...checkedGuilds, ...checkedChannels].join(',');
}

async function renderDynamicProfiles(force = false) {
    const container = document.getElementById('profiles-container');
    if (!container) return;
    if (!force && container.querySelector('[id^="edit_token_"]')) return;

    const indices = getConfiguredAccountIndices(localConfig);
    let html = indices.map(idx => {
        const { tKey, cKey, sKey } = getAccountKeys(idx);
        const isActive = (localConfig[sKey] || 'enabled') === 'enabled';
        const chans = String(localConfig[cKey] || '').split(',').map(s => s.trim()).filter(Boolean);
        const chips = chans.length ? chans.map(c => `<span class="profile-channel-chip">#${_escapeHtml(guildChannelNamesCache[c] ? `${guildChannelNamesCache[c]} (${c})` : c)}</span>`).join('') : '<span style="color:rgba(255,255,255,0.45);">No channels selected</span>';
        return `
            <div class="card">
                <div class="card-num">ACC_${idx}</div>
                <h3 style="color:var(--c2);">Account ${idx}</h3>
                <div id="prof-display-${idx}" style="margin:12px 0; min-height:74px;">Loading Discord Profile...</div>
                <div style="display:flex; justify-content:space-between; align-items:center; padding:10px 12px; background:rgba(255,255,255,0.04); border-radius:8px; margin-bottom:12px;">
                    <div>
                        <span style="font-size:10px; color:rgba(255,255,255,0.6); display:block;">NODE STATUS</span>
                        <strong style="font-size:13px; color:${isActive ? '#35e082' : '#ff6b78'};">${isActive ? 'RUNNING' : 'HOLD'}</strong>
                    </div>
                    <div class="toggle-switch ${isActive ? 'active' : ''}" onclick="toggleAccountStatus(${idx})"></div>
                </div>
                <div style="margin-bottom:14px;">
                    <span style="font-size:11px; color:rgba(255,255,255,0.65); display:block; margin-bottom:6px;">TARGET OWO CHANNELS</span>
                    <div style="background:rgba(5,5,9,0.85); padding:10px; border-radius:8px; display:flex; flex-wrap:wrap; gap:4px;">${chips}</div>
                </div>
                <div style="display:flex; gap:10px; margin-top:auto;">
                    <button type="button" class="btn btn-primary" style="flex:1; font-size:13px;" onclick="showEditAccountForm(${idx})">Edit Account</button>
                    <button type="button" class="btn btn-ghost-dark" style="flex:1; font-size:13px;" onclick="deleteAccount(${idx})">Delete</button>
                </div>
            </div>
        `;
    }).join('');

    let nextIdx = 1;
    while (indices.includes(nextIdx)) nextIdx++;
    html += `
        <div class="add-account-card" onclick="showEditAccountForm(${nextIdx}, true)">
            <div style="font-size:44px; color:var(--c2); line-height:1;">+</div>
            <h3 style="font-family:'Bebas Neue'; font-size:24px; margin-top:8px;">Add Account ${nextIdx}</h3>
            <p style="font-size:12px; text-align:center;">Unlimited Discord accounts &amp; target servers</p>
        </div>
    `;
    container.innerHTML = html;
    indices.forEach(idx => {
        const tok = (localConfig[getAccountKeys(idx).tKey] || '').trim();
        if (tok) fetchProfileCard(tok, `prof-display-${idx}`);
    });
}

function showEditAccountForm(idx, isNew = false) {
    playSound('click');
    const container = document.getElementById('profiles-container');
    if (!container) return;
    const { tKey, cKey, aKey } = getAccountKeys(idx);
    const curTok = isNew ? '' : (localConfig[tKey] || '');
    const curCh = isNew ? '' : (localConfig[cKey] || '');
    const curAfk = isNew ? '' : (localConfig[aKey] || '');

    container.innerHTML = `
        <div class="edit-account-card">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:20px; border-bottom:1px solid rgba(255,255,255,0.08); padding-bottom:12px;">
                <h3 style="font-family:'Bebas Neue'; font-size:28px; color:var(--c2);">${isNew ? 'Add' : 'Edit'} Account ${idx}</h3>
                <button type="button" class="btn btn-ghost-dark" style="font-size:12px;" onclick="renderDynamicProfiles(true)">← Back to Profiles</button>
            </div>
            <div class="edit-account-layout">
                <div>
                    <label style="font-size:12px; font-weight:700; display:block; margin-bottom:6px;">Discord Token</label>
                    <input type="text" id="edit_token_${idx}" value="${_escapeHtml(curTok)}" placeholder="Paste Discord user token">
                    <div id="token_preview_${idx}" style="margin-bottom:14px;"></div>
                    <label style="font-size:12px; font-weight:700; display:block; margin-bottom:6px;">AFK DM Reply (Optional)</label>
                    <textarea id="edit_afk_${idx}" rows="3" placeholder="Leave blank for random lines from phrases.txt">${_escapeHtml(curAfk)}</textarea>
                    <div style="display:flex; gap:10px;">
                        <button type="button" class="btn btn-primary" style="flex:1;" onclick="saveAccountForm(${idx})">Save Account</button>
                        <button type="button" class="btn btn-ghost-dark" style="flex:1;" onclick="renderDynamicProfiles(true)">Cancel</button>
                    </div>
                </div>
                <div>
                    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
                        <label style="font-size:12px; font-weight:700;">Target Servers &amp; Channels (Unlimited)</label>
                        <button type="button" class="btn btn-ghost-dark" style="padding:4px 10px; font-size:11px;" onclick="loadDiscordServers('edit_channels_${idx}', 'edit_servers_container_${idx}', document.getElementById('edit_token_${idx}').value.trim())">Refresh Servers</button>
                    </div>
                    <input type="text" id="edit_channels_${idx}" value="${_escapeHtml(curCh)}" placeholder="Channel IDs (comma separated)">
                    <div id="edit_servers_container_${idx}" class="servers-picker-box"></div>
                </div>
            </div>
        </div>
    `;

    const tokInp = document.getElementById(`edit_token_${idx}`);
    let tmr = null;
    const preview = () => {
        clearTimeout(tmr);
        tmr = setTimeout(() => {
            const val = tokInp.value.trim();
            if (val.length > 20) {
                fetchProfileCard(val, `token_preview_${idx}`);
                loadDiscordServers(`edit_channels_${idx}`, `edit_servers_container_${idx}`, val);
            }
        }, 350);
    };
    tokInp.addEventListener('input', preview);
    if (curTok.length > 20) {
        fetchProfileCard(curTok, `token_preview_${idx}`);
        loadDiscordServers(`edit_channels_${idx}`, `edit_servers_container_${idx}`, curTok);
    }
}

async function saveAccountForm(idx) {
    playSound('click');
    const { tKey, cKey, aKey, sKey } = getAccountKeys(idx);
    const tok = document.getElementById(`edit_token_${idx}`).value.trim();
    const chans = document.getElementById(`edit_channels_${idx}`).value.trim();
    const afk = document.getElementById(`edit_afk_${idx}`).value;
    if (!tok) return showToast('ERROR', 'Discord token is required.');

    const delta = {
        [tKey]: tok,
        [cKey]: chans,
        [aKey]: afk,
        [sKey]: localConfig[sKey] || 'enabled',
    };
    await pushConfig(delta);
    showToast('SAVED', `Account ${idx} synced live (zero restart).`);
    renderDynamicProfiles(true);
    loadNavbarUserProfile(true);
}

async function toggleAccountStatus(idx) {
    const { sKey } = getAccountKeys(idx);
    const next = (localConfig[sKey] || 'enabled') === 'enabled' ? 'disabled' : 'enabled';
    playSound(next === 'enabled' ? 'toggle-on' : 'toggle-off');
    await pushConfig({ [sKey]: next });
    renderDynamicProfiles(true);
}

async function deleteAccount(idx) {
    if (!confirm(`Delete Account ${idx}?`)) return;
    const { tKey, cKey, aKey, sKey } = getAccountKeys(idx);
    await pushConfig({ _delete_keys: [tKey, cKey, aKey, sKey] });
    showToast('DELETED', `Account ${idx} removed.`);
    renderDynamicProfiles(true);
}

/* ── Interact Actions ── */
async function clickDiscordButton() {
    const channel_id = (document.getElementById('react-channel') || {}).value?.trim() || '';
    const message_id = (document.getElementById('react-msgid') || {}).value?.trim() || '';
    const button_label = (document.getElementById('react-label') || {}).value?.trim() || '';
    const r = await fetch('/api/interact/click', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ channel_id, message_id, button_label }) });
    const d = await r.json();
    showToast(d.success ? 'ACTION OK' : 'ACTION FAILED', d.success ? 'Component clicked.' : (d.error || 'Failed'));
}

async function reactDiscordMessage() {
    const channel_id = (document.getElementById('react-chan') || {}).value?.trim() || '';
    const message_id = (document.getElementById('react-message') || {}).value?.trim() || '';
    const emoji = (document.getElementById('react-emoji') || {}).value?.trim() || '';
    const r = await fetch('/api/interact/react', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ channel_id, message_id, emoji }) });
    const d = await r.json();
    showToast(d.success ? 'ACTION OK' : 'ACTION FAILED', d.success ? 'Reaction added.' : (d.error || 'Failed'));
}

/* ── WebSocket + Bootstrap ── */
function connectWebSocket() {
    const proto = window.location.protocol === 'https:' ? 'wss://' : 'ws://';
    socket = new WebSocket(`${proto}${window.location.host}/ws`);
    socket.onopen = () => showToast('SYSTEM', 'WebSocket Connected');
    socket.onclose = () => setTimeout(connectWebSocket, 3500);
    socket.onmessage = (ev) => {
        const frame = JSON.parse(ev.data);
        if (frame.type === 'config') {
            localConfig = frame.data || {};
            renderConfigToInputs();
            loadNavbarUserProfile();
            renderDynamicProfiles();
        } else if (frame.type === 'logs') {
            logEntriesCache = Array.isArray(frame.data) ? frame.data : [];
            renderLogsFeed();
        } else if (frame.type === 'log') {
            logEntriesCache.push(frame.data);
            if (logEntriesCache.length > 1000) logEntriesCache.shift();
            const feed = document.getElementById('log-feed');
            if (feed && _logMatchesFilter(frame.data)) {
                feed.appendChild(_createLogRowEl(frame.data));
                const cnt = document.getElementById('log-count');
                if (cnt) cnt.textContent = `${feed.children.length} LINES`;
                if (logAutoScroll) feed.scrollTop = feed.scrollHeight;
            }
        } else if (frame.type === 'logs_cleared') {
            logEntriesCache = [];
            renderLogsFeed();
        } else if (frame.type === 'owo_history') {
            owoHistory = Array.isArray(frame.data) ? frame.data : [];
            renderOwoHistoryGallery();
        } else if (frame.type === 'owo_event') {
            if (frame.data) {
                owoHistory.unshift(frame.data);
                if (owoHistory.length > 1000) owoHistory.pop();
                renderOwoHistoryGallery();
                if (['LOOTBOX', 'CRATE', 'DAILY', 'CAPTCHA'].includes(frame.data.event_type)) {
                    showToast(frame.data.event_type, `${frame.data.item_name} (${frame.data.amount})`, frame.data.time);
                }
            }
        } else if (frame.type === 'history_cleared') {
            owoHistory = [];
            renderOwoHistoryGallery();
        } else if (frame.type === 'balance_update') {
            localConfig.owo_balance = String(frame.data || '0');
            applyBalanceUI(frame.data);
        } else if (frame.type === 'status_update') {
            applyBotStatusUI(frame.data);
        } else if (frame.type === 'engine_state') {
            setStepperStage(frame.data, frame.detail || '');
        } else if (frame.type === 'captcha_alert') {
            const d = frame.data || {};
            localConfig.captcha_paused = d.paused ? 'true' : 'false';
            localConfig.captcha_url = d.url || '';
            renderCaptchaBanner(d);
            if (d.paused) {
                playSound('fail');
                showToast('CAPTCHA DETECTED', d.url || 'OwO verification required!');
            }
        } else if (frame.type === 'action_result') {
            const d = frame.data || {};
            showToast(d.success ? 'ACTION OK' : 'ACTION FAILED', d.success ? `Done: ${d.action || ''}` : (d.error || 'Error'));
        } else if (frame.type === 'loops_updated') {
            if (Array.isArray(frame.data)) {
                customLoops = frame.data;
                if (!activeLoopId || !customLoops.some(l => l.id === activeLoopId)) {
                    activeLoopId = customLoops.length ? customLoops[0].id : '';
                }
                renderLoopMaker();
            }
        } else if (frame.type === 'loop_progress') {
            const d = frame.data || {};
            activeRunningLoopState = d;
            renderLoopMaker();
        }
    };
}

/* ── Custom Economy & Command Loop Maker ── */
const LOOP_PRESETS = [
    { label: 'cash', cmd: '{prefix} cash', delay: 3, eco: true },
    { label: 'daily', cmd: '{prefix} daily', delay: 4, eco: true },
    { label: 'quest', cmd: '{prefix} quest', delay: 4, eco: true },
    { label: 'checklist', cmd: '{prefix} checklist', delay: 4, eco: true },
    { label: 'inv', cmd: '{prefix} inv', delay: 4, eco: true },
    { label: 'shop', cmd: '{prefix} shop', delay: 4, eco: true },
    { label: 'vote', cmd: '{prefix} vote', delay: 4, eco: true },
    { label: 'buy <id>', cmd: '{prefix} buy 1', delay: 5, eco: true },
    { label: 'give @user amt', cmd: '{prefix} give @user 100', delay: 5, eco: true },
    { label: 'hunt', cmd: '{prefix} hunt', delay: 16, eco: false },
    { label: 'battle', cmd: '{prefix} battle', delay: 16, eco: false },
    { label: 'pray', cmd: '{prefix} pray', delay: 10, eco: false },
    { label: 'curse', cmd: '{prefix} curse', delay: 10, eco: false },
    { label: 'lb all', cmd: '{prefix} lb all', delay: 5, eco: false },
    { label: 'crate all', cmd: '{prefix} crate all', delay: 5, eco: false }
];

function _getActiveLoop() {
    if (!Array.isArray(customLoops) || !customLoops.length) return null;
    let found = customLoops.find(l => l.id === activeLoopId);
    if (!found) {
        found = customLoops[0];
        activeLoopId = found.id;
    }
    return found;
}

function renderLoopsSidebar() {
    const listEl = document.getElementById('loops-sidebar-list');
    if (!listEl) return;
    if (!customLoops.length) {
        listEl.innerHTML = '<div style="color:rgba(255,255,255,0.45); font-size:12px; padding:12px 0;">No custom loops yet. Click New Loop or load a template.</div>';
        return;
    }
    listEl.innerHTML = customLoops.map(lp => {
        const isAct = lp.id === activeLoopId;
        const isRun = activeRunningLoopState.status === 'running' && activeRunningLoopState.loop_id === lp.id;
        const stepCount = Array.isArray(lp.steps) ? lp.steps.length : 0;
        const totalWait = (lp.steps || []).reduce((acc, st) => acc + (parseFloat(st.delay_after_sec) || 0), 0);
        const cadence = lp.loop_repeat ? `Every ${lp.repeat_every_sec || 3600}s` : 'Manual Only';
        return `
            <div class="loop-card-item ${isAct ? 'active' : ''} ${isRun ? 'running' : ''}" onclick="selectLoop('${_escapeHtml(lp.id)}')">
                <div class="loop-card-top">
                    <span class="loop-card-name">${_escapeHtml(lp.name || 'Unnamed Loop')}</span>
                    <span class="loop-badge ${lp.enabled ? 'on' : 'off'}">${isRun ? 'RUNNING' : (lp.enabled ? 'AUTO ON' : 'PAUSED')}</span>
                </div>
                <div class="loop-card-meta">
                    <span>${stepCount} step${stepCount === 1 ? '' : 's'} (~${totalWait.toFixed(1)}s)</span>
                    <span>${_escapeHtml(cadence)}</span>
                </div>
            </div>
        `;
    }).join('');
}

function renderLoopPresetsBar() {
    const bar = document.getElementById('loop-presets-bar');
    if (!bar || bar.dataset.rendered === '1') return;
    bar.dataset.rendered = '1';
    bar.innerHTML = LOOP_PRESETS.map((p, idx) =>
        `<button type="button" class="loop-chip-btn ${p.eco ? 'economy' : ''}" onclick="addPresetLoopStep(${idx})" title="Append ${_escapeHtml(p.cmd)}">+ ${_escapeHtml(p.label)}</button>`
    ).join('');
}

function renderLoopLiveBanner() {
    const banner = document.getElementById('loop-live-banner');
    if (!banner) return;
    const st = activeRunningLoopState || {};
    if (st.status === 'running') {
        const displayStep = (typeof st.step_index === 'number' && st.step_index >= 0) ? (st.step_index + 1) : 1;
        banner.className = 'loop-live-banner running';
        banner.innerHTML = `<span><strong>LIVE EXECUTION:</strong> ${_escapeHtml(st.loop_name || st.loop_id)} &mdash; Step ${displayStep} of ${st.total_steps || 1}: <code>${_escapeHtml(st.command || '')}</code></span><span style="font-family:monospace;">ACTIVE</span>`;
    } else {
        banner.className = 'loop-live-banner';
        banner.innerHTML = '<span><strong>SEQUENCER READY:</strong> Chain commands in order with custom wait times &amp; jitter, then click Save or Run Now.</span><span style="font-family:monospace; color:rgba(255,255,255,0.5);">IDLE</span>';
    }
}

function renderLoopMaker() {
    if (!document.getElementById('loops-sidebar-list')) return;
    renderLoopsSidebar();
    renderLoopPresetsBar();
    renderLoopLiveBanner();

    const editor = document.getElementById('loop-builder-editor');
    const empty = document.getElementById('loop-builder-empty');
    const lp = _getActiveLoop();
    if (!lp) {
        if (editor) editor.style.display = 'none';
        if (empty) empty.style.display = 'block';
        return;
    }
    if (editor) editor.style.display = 'block';
    if (empty) empty.style.display = 'none';

    const nameEl = document.getElementById('loop-edit-name');
    const repEl = document.getElementById('loop-edit-repeat');
    const enEl = document.getElementById('loop-enabled-switch');
    const lrEl = document.getElementById('loop-repeat-switch');

    if (nameEl && document.activeElement !== nameEl) nameEl.value = lp.name || '';
    if (repEl && document.activeElement !== repEl) repEl.value = lp.repeat_every_sec ?? 3600;
    if (enEl) enEl.className = 'toggle-switch' + (lp.enabled ? ' active' : '');
    if (lrEl) lrEl.className = 'toggle-switch' + (lp.loop_repeat ? ' active' : '');

    const chain = document.getElementById('loop-steps-chain');
    if (!chain) return;
    const steps = Array.isArray(lp.steps) ? lp.steps : [];
    if (!steps.length) {
        chain.innerHTML = '<div style="text-align:center; padding:24px; border:1px dashed rgba(255,255,255,0.14); border-radius:10px; color:rgba(255,255,255,0.5); font-size:13px;">No steps in this loop. Click any command chip above or Add Custom Step below.</div>';
        return;
    }

    const isThisLoopRunning = activeRunningLoopState.status === 'running' && activeRunningLoopState.loop_id === lp.id;
    chain.innerHTML = steps.map((st, idx) => {
        const isStepActive = isThisLoopRunning && Number(activeRunningLoopState.step_index) === idx;
        const delayVal = st.delay_after_sec ?? 4;
        const jitVal = st.jitter_sec ?? 0;
        const connectorHtml = idx < steps.length - 1
            ? `<div class="loop-step-connector"><span class="loop-wait-pill">WAIT ${delayVal}s${jitVal > 0 ? ` (+0..${jitVal}s jitter)` : ''} THEN STEP ${idx + 2}</span></div>`
            : `<div class="loop-step-connector"><span class="loop-wait-pill">FINAL WAIT ${delayVal}s${jitVal > 0 ? ` (+0..${jitVal}s jitter)` : ''} THEN ${lp.loop_repeat ? `REPEAT IN ${lp.repeat_every_sec || 3600}s` : 'END'}</span></div>`;
        return `
            <div class="loop-step-node ${isStepActive ? 'is-running-step' : ''}">
                <div class="loop-step-head">
                    <span class="loop-step-idx">STEP ${idx + 1}${isStepActive ? ' &bull; RUNNING' : ''}</span>
                    <div class="loop-step-actions">
                        <button type="button" class="loop-mini-btn" onclick="moveLoopStep(${idx}, -1)" ${idx === 0 ? 'disabled' : ''}>Up</button>
                        <button type="button" class="loop-mini-btn" onclick="moveLoopStep(${idx}, 1)" ${idx === steps.length - 1 ? 'disabled' : ''}>Down</button>
                        <button type="button" class="loop-mini-btn danger" onclick="removeLoopStep(${idx})">Delete</button>
                    </div>
                </div>
                <div class="loop-step-grid">
                    <div>
                        <label>Command ({prefix} = OwO Prefix)</label>
                        <input type="text" value="${_escapeHtml(st.command || '')}" oninput="updateLoopStepField(${idx}, 'command', this.value)" placeholder="{prefix} cash">
                    </div>
                    <div>
                        <label>Wait After (Seconds, min 2)</label>
                        <input type="number" step="0.5" min="2" value="${_escapeHtml(delayVal)}" oninput="updateLoopStepField(${idx}, 'delay_after_sec', this.value)">
                    </div>
                    <div>
                        <label>Random Jitter (Seconds)</label>
                        <input type="number" step="0.5" min="0" value="${_escapeHtml(jitVal)}" oninput="updateLoopStepField(${idx}, 'jitter_sec', this.value)">
                    </div>
                    <div>
                        <label>Channel ID (Optional Override)</label>
                        <input type="text" value="${_escapeHtml(st.channel_id || '')}" oninput="updateLoopStepField(${idx}, 'channel_id', this.value)" placeholder="Default OwO Channel">
                    </div>
                </div>
            </div>
            ${connectorHtml}
        `;
    }).join('');
}

function selectLoop(loopId) {
    activeLoopId = loopId;
    playSound('click');
    renderLoopMaker();
}

function createNewCustomLoop() {
    const id = 'loop_' + Date.now().toString(36);
    customLoops.push({
        id,
        name: 'Custom Loop ' + (customLoops.length + 1),
        enabled: false,
        loop_repeat: true,
        repeat_every_sec: 1800,
        steps: [
            { command: '{prefix} cash', delay_after_sec: 4, jitter_sec: 1, channel_id: '' }
        ]
    });
    activeLoopId = id;
    playSound('click');
    renderLoopMaker();
}

function duplicateActiveLoop() {
    const lp = _getActiveLoop();
    if (!lp) return;
    const copy = JSON.parse(JSON.stringify(lp));
    copy.id = 'loop_' + Date.now().toString(36);
    copy.name = (lp.name || 'Loop') + ' Copy';
    copy.enabled = false;
    customLoops.push(copy);
    activeLoopId = copy.id;
    playSound('click');
    renderLoopMaker();
}

function deleteActiveLoop() {
    const lp = _getActiveLoop();
    if (!lp) return;
    customLoops = customLoops.filter(item => item.id !== lp.id);
    activeLoopId = customLoops.length ? customLoops[0].id : '';
    playSound('toggle-off');
    renderLoopMaker();
    saveCustomLoops(true);
}

function updateActiveLoopField(field, value) {
    const lp = _getActiveLoop();
    if (!lp) return;
    if (field === 'repeat_every_sec') {
        lp.repeat_every_sec = Math.max(5, parseFloat(value) || 60);
    } else {
        lp[field] = value;
    }
    renderLoopsSidebar();
}

function toggleActiveLoopBool(field) {
    const lp = _getActiveLoop();
    if (!lp) return;
    lp[field] = !lp[field];
    playSound(lp[field] ? 'toggle-on' : 'toggle-off');
    renderLoopMaker();
}

function addPresetLoopStep(presetIdx) {
    const p = LOOP_PRESETS[presetIdx];
    if (!p) return;
    let lp = _getActiveLoop();
    if (!lp) {
        createNewCustomLoop();
        lp = _getActiveLoop();
        lp.steps = [];
    }
    lp.steps.push({ command: p.cmd, delay_after_sec: p.delay, jitter_sec: 1, channel_id: '' });
    playSound('click');
    renderLoopMaker();
}

function addCustomLoopStep() {
    let lp = _getActiveLoop();
    if (!lp) {
        createNewCustomLoop();
        lp = _getActiveLoop();
    } else {
        lp.steps.push({ command: '{prefix} cash', delay_after_sec: 4, jitter_sec: 1, channel_id: '' });
    }
    playSound('click');
    renderLoopMaker();
}

function updateLoopStepField(idx, field, value) {
    const lp = _getActiveLoop();
    if (!lp || !lp.steps || !lp.steps[idx]) return;
    if (field === 'delay_after_sec') {
        lp.steps[idx].delay_after_sec = Math.max(2, parseFloat(value) || 2);
    } else if (field === 'jitter_sec') {
        lp.steps[idx].jitter_sec = Math.max(0, parseFloat(value) || 0);
    } else {
        lp.steps[idx][field] = value;
    }
    renderLoopsSidebar();
}

function moveLoopStep(idx, delta) {
    const lp = _getActiveLoop();
    if (!lp || !lp.steps) return;
    const next = idx + delta;
    if (next < 0 || next >= lp.steps.length) return;
    const tmp = lp.steps[idx];
    lp.steps[idx] = lp.steps[next];
    lp.steps[next] = tmp;
    playSound('click');
    renderLoopMaker();
}

function removeLoopStep(idx) {
    const lp = _getActiveLoop();
    if (!lp || !lp.steps) return;
    lp.steps.splice(idx, 1);
    playSound('toggle-off');
    renderLoopMaker();
}

function applyLoopTemplate(templateKey) {
    let lp = _getActiveLoop();
    if (!lp) {
        createNewCustomLoop();
        lp = _getActiveLoop();
    }
    if (templateKey === 'economy_daily') {
        lp.name = 'Daily & Economy Routine';
        lp.repeat_every_sec = 43200;
        lp.loop_repeat = true;
        lp.steps = [
            { command: '{prefix} daily', delay_after_sec: 5, jitter_sec: 1.5, channel_id: '' },
            { command: '{prefix} quest', delay_after_sec: 5, jitter_sec: 1.5, channel_id: '' },
            { command: '{prefix} checklist', delay_after_sec: 5, jitter_sec: 1.5, channel_id: '' },
            { command: '{prefix} inv', delay_after_sec: 5, jitter_sec: 1.5, channel_id: '' },
            { command: '{prefix} cash', delay_after_sec: 4, jitter_sec: 1, channel_id: '' }
        ];
    } else if (templateKey === 'grind_cycle') {
        lp.name = 'Quick Grind & Cash Chain';
        lp.repeat_every_sec = 1800;
        lp.loop_repeat = true;
        lp.steps = [
            { command: '{prefix} hunt', delay_after_sec: 16, jitter_sec: 2, channel_id: '' },
            { command: '{prefix} battle', delay_after_sec: 16, jitter_sec: 2, channel_id: '' },
            { command: '{prefix} cash', delay_after_sec: 4, jitter_sec: 1, channel_id: '' }
        ];
    } else if (templateKey === 'shop_gift') {
        lp.name = 'Shop & Crate Sweep';
        lp.repeat_every_sec = 3600;
        lp.loop_repeat = false;
        lp.steps = [
            { command: '{prefix} shop', delay_after_sec: 5, jitter_sec: 1, channel_id: '' },
            { command: '{prefix} lb all', delay_after_sec: 6, jitter_sec: 1.5, channel_id: '' },
            { command: '{prefix} crate all', delay_after_sec: 6, jitter_sec: 1.5, channel_id: '' },
            { command: '{prefix} cash', delay_after_sec: 4, jitter_sec: 1, channel_id: '' }
        ];
    }
    playSound('click');
    renderLoopMaker();
}

async function saveCustomLoops(silent = false) {
    try {
        const res = await fetch('/api/loops', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ loops: customLoops })
        });
        const data = await res.json();
        if (data.success && Array.isArray(data.loops)) {
            customLoops = data.loops;
            renderLoopMaker();
            if (!silent) showToast('LOOPS SAVED', 'Custom loops synced to runtime & Supabase jr_config.');
        } else {
            showToast('SAVE FAILED', data.error || 'Unable to save loops.');
        }
    } catch (e) {
        showToast('SAVE FAILED', e.message || 'Network error.');
    }
}

async function runLoopNow(loopId) {
    const targetId = loopId || activeLoopId;
    if (!targetId) return showToast('NO LOOP', 'Select or create a loop first.');
    playSound('click');
    await saveCustomLoops(true);
    try {
        const res = await fetch(`/api/loops/${encodeURIComponent(targetId)}/run`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ slot: 'token' })
        });
        const data = await res.json();
        if (data.success) {
            showToast('LOOP STARTED', `Running ${data.name || targetId} (${data.steps || 0} steps)...`);
        } else {
            showToast('RUN FAILED', data.error || 'Could not start loop.');
        }
    } catch (e) {
        showToast('RUN FAILED', e.message || 'Request failed.');
    }
}

function toggleMenu() {
    const ham = document.getElementById('ham');
    const ov = document.getElementById('menu-overlay');
    if (!ham || !ov) return;
    const next = !ham.classList.contains('open');
    ham.classList.toggle('open', next);
    ov.classList.toggle('open', next);
    document.body.style.overflow = next ? 'hidden' : '';
}
function closeMenu() {
    const ham = document.getElementById('ham');
    if (ham && ham.classList.contains('open')) toggleMenu();
}

window.addEventListener('load', () => {
    setTimeout(() => {
        const loader = document.getElementById('loader');
        if (loader) loader.classList.add('done');
    }, 350);

    // Safe Custom Cursor (desktop mouse only; bug-free `ring` guard)
    const cur = document.getElementById('cursor');
    const ring = document.getElementById('cursor-ring');
    const isTouch = window.matchMedia('(hover: none), (pointer: coarse)').matches || (('ontouchstart' in window) && window.innerWidth <= 900);
    if (isTouch) {
        document.documentElement.classList.add('touch-device');
    } else if (cur && ring) {
        let mx = 0, my = 0, rx = 0, ry = 0;
        document.addEventListener('pointermove', e => {
            if (e.pointerType && e.pointerType !== 'mouse') return;
            mx = e.clientX; my = e.clientY;
            cur.style.left = `${mx - 6}px`; cur.style.top = `${my - 6}px`;
        });
        (function loopRing() {
            rx += (mx - rx) * 0.14; ry += (my - ry) * 0.14;
            ring.style.left = `${rx - 18}px`; ring.style.top = `${ry - 18}px`;
            requestAnimationFrame(loopRing);
        })();
    }

    fetch('/api/config').then(r => r.json()).then(cfg => {
        localConfig = cfg || {};
        renderConfigToInputs();
        loadNavbarUserProfile();
        renderDynamicProfiles();
    }).catch(() => {});

    fetch('/api/history').then(r => r.json()).then(rows => {
        if (Array.isArray(rows)) { owoHistory = rows; renderOwoHistoryGallery(); }
    }).catch(() => {});

    fetch('/api/loops').then(r => r.json()).then(data => {
        if (data && Array.isArray(data.loops)) {
            customLoops = data.loops;
            if (!activeLoopId && customLoops.length) activeLoopId = customLoops[0].id;
            renderLoopMaker();
        }
    }).catch(() => {});

    if (document.getElementById('log-feed')) {
        fetch('/api/logs').then(r => r.json()).then(rows => {
            if (Array.isArray(rows)) { logEntriesCache = rows; renderLogsFeed(); }
        }).catch(() => {});
    }

    document.addEventListener('click', e => {
        const panel = document.getElementById('notif-history-panel');
        if (panel && panel.classList.contains('open') && !e.target.closest('.notif-wrap')) {
            toggleNotifHistory(false);
        }
    });
    renderNotifHistory();
    connectWebSocket();

    const sHist = document.getElementById('searchHistory');
    const fHist = document.getElementById('filterHistory');
    if (sHist) sHist.addEventListener('input', renderOwoHistoryGallery);
    if (fHist) fHist.addEventListener('change', renderOwoHistoryGallery);
});
