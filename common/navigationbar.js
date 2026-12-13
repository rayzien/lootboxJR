/**
 * LOOTBOX JR — Shared Top Navigation Bar Component (Zero Emojis)
 */
function renderNavigationBar() {
    const placeholder = document.getElementById('header-placeholder');
    if (!placeholder) return;

    placeholder.innerHTML = `
        <nav id="navbar">
            <a href="/" class="logo">
                <img src="/assets/favicon.svg" alt="LB" class="logo-mark">
                <span>LOOTBOX JR</span>
            </a>
            <ul class="nav-links">
                <li><a href="/" data-symbol="◈">Home</a></li>
                <li><a href="/history" data-symbol="◉">History</a></li>
                <li><a href="/profiles" data-symbol="◇">Profiles</a></li>
                <li><a href="/settings" data-symbol="◫">Settings</a></li>
                <li><a href="/logs" data-symbol="⬡">Logs</a></li>
                <li><a href="/interact" data-symbol="◎">Interact</a></li>
                <li><a href="/about" data-symbol="◈">About</a></li>
            </ul>
            <div class="nav-right">
                <a href="/profiles" id="nav-user-pill" class="nav-user-pill" title="Active Discord Account">
                    <img id="nav-user-avatar" src="/assets/favicon.svg" alt="Avatar" onerror="this.src='/assets/favicon.svg'">
                    <span id="nav-user-name">CONNECTING</span>
                </a>
                <div class="notif-wrap">
                    <button class="notif-btn" id="notif-bell-btn" onclick="requestNotif()" title="Notifications">
                        <span style="font-size:15px;">◈</span>
                        <div class="notif-dot" id="notif-dot"></div>
                    </button>
                    <div id="notif-history-panel" class="notif-history-panel" aria-hidden="true">
                        <div class="notif-history-header">
                            <span>LIVE NOTIFICATIONS</span>
                            <div class="notif-history-actions">
                                <button type="button" class="notif-clear-btn" onclick="clearNotifHistory()">CLEAR</button>
                                <button type="button" class="notif-panel-close" onclick="toggleNotifHistory(false)">&times;</button>
                            </div>
                        </div>
                        <div id="notif-history-list" class="notif-history-list">
                            <div class="notif-empty">No notifications yet.</div>
                        </div>
                    </div>
                </div>
                <button class="ham" id="ham" onclick="toggleMenu()">
                    <span></span><span></span><span></span>
                </button>
            </div>
        </nav>
    `;

    if (typeof loadNavbarUserProfile === 'function') {
        loadNavbarUserProfile(true);
    }
}

document.addEventListener('DOMContentLoaded', renderNavigationBar);
