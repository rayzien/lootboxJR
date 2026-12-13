/**
 * LOOTBOX JR — Popup / Fullscreen Sidebar Menu Component (Zero Emojis)
 */
function renderSidebarMenu() {
    let placeholder = document.getElementById('sidebar-placeholder');
    if (!placeholder) {
        placeholder = document.createElement('div');
        placeholder.id = 'sidebar-placeholder';
        document.body.appendChild(placeholder);
    }

    placeholder.innerHTML = `
        <div id="menu-overlay" onclick="if (event.target === this) closeMenu()">
            <div class="menu-inner">
                <button onclick="toggleMenu()" aria-label="Close menu" style="position:absolute; top:10px; right:10px; background:rgba(229,9,20,0.14); border:1px solid rgba(229,9,20,0.45); color:#fff; font-size:15px; width:34px; height:34px; border-radius:50%; cursor:pointer;">&times;</button>
                <p class="menu-tag">◈ LOOTBOX JR ◈</p>
                <ul class="menu-nav">
                    <li><a href="/" onclick="closeMenu()"><span class="sym">◈</span>Home</a></li>
                    <li><a href="/history" onclick="closeMenu()"><span class="sym">◉</span>History</a></li>
                    <li><a href="/profiles" onclick="closeMenu()"><span class="sym">◇</span>Profiles</a></li>
                    <li><a href="/settings" onclick="closeMenu()"><span class="sym">◫</span>Settings</a></li>
                    <li><a href="/interact" onclick="closeMenu()"><span class="sym">◎</span>Interact</a></li>
                    <li><a href="/logs" onclick="closeMenu()"><span class="sym">⬡</span>Logs</a></li>
                    <li><a href="/about" onclick="closeMenu()"><span class="sym">◈</span>About</a></li>
                </ul>
                <div class="menu-social">
                    dev by rayzien • 100% Open Source
                </div>
            </div>
        </div>
    `;
}

document.addEventListener('DOMContentLoaded', renderSidebarMenu);
