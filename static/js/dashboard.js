// ════════════════════════════════════════════════════════════
// Dashboard JS
// ════════════════════════════════════════════════════════════

const activityData = [];

// Range slider sync
const turnsRange = document.getElementById('turnsRange');
const turnsDisp = document.getElementById('turnsDisplay');
if (turnsRange && turnsDisp) {
    turnsRange.addEventListener('input', () => {
        turnsDisp.textContent = turnsRange.value;
    });
}

// Filter buttons
let activeFilter = '';
function filterLogs(type) {
    activeFilter = type;
    document.querySelectorAll('.feed-btn').forEach(b => b.classList.remove('active'));
    if (!type) {
        document.getElementById('filterAll')?.classList.add('active');
    } else {
        document.querySelectorAll('.feed-btn').forEach(b => {
            if (b.textContent.trim().toLowerCase().includes(
                type === 'thought' ? 'mind' : type === 'action' ? 'cmd' : type === 'result' ? 'out' : type
            )) b.classList.add('active');
        });
    }

    // Re-filter visible entries
    document.querySelectorAll('.log-entry').forEach(el => {
        if (!type) {
            el.style.display = '';
        } else {
            el.style.display = el.classList.contains('type-' + type) ? '' : 'none';
        }
    });
}
filterLogs(''); // init

function createLogEntry(entry) {
    const div = document.createElement('div');
    div.className = 'log-entry type-' + entry.type;

    if (activeFilter && entry.type !== activeFilter) {
        div.style.display = 'none';
    }

    const langBadge = entry.meta?.language ? `<span style="color:var(--text3);font-size:8px;margin-left:4px">[${entry.meta.language}]</span>` : '';

    div.innerHTML =
        `<div class="entry-head">
            <span class="entry-tag">${entry.type}</span>${langBadge}
            <span class="entry-meta">
                <span>C${entry.turn}</span>
                <span>${entry.timestamp}</span>
            </span>
        </div>
        <div class="entry-body">${TED.escapeHtml(entry.content)}</div>`;
    return div;
}

// ── Hook into TED polling ──
TED.onNewLogs = function (logs, data) {
    const container = document.getElementById('logContainer');
    const bootScreen = document.getElementById('bootScreen');
    if (bootScreen) bootScreen.style.display = 'none';

    logs.forEach(entry => {
        container.appendChild(createLogEntry(entry));

        // Track activity
        if (entry.type === 'action') {
            activityData.push(1);
        } else if (activityData.length > 0 || entry.type === 'system') {
            // only push 0s after first action
        }

        // Update mind panel
        if (entry.type === 'thought') {
            const el = document.getElementById('mindThought');
            if (el) {
                const text = entry.content.length > 500 ? entry.content.slice(0, 500) + '...' : entry.content;
                el.textContent = text;
            }
        }
        if (entry.type === 'action') {
            const el = document.getElementById('mindCommand');
            if (el) {
                const text = entry.content.length > 300 ? entry.content.slice(0, 300) + '...' : entry.content;
                el.textContent = text;
            }
        }
        if (entry.type === 'result') {
            const el = document.getElementById('mindOutput');
            if (el) {
                const text = entry.content.length > 300 ? entry.content.slice(0, 300) + '...' : entry.content;
                el.textContent = text;
            }
        }
    });

    if (TED.autoScroll) {
        container.scrollTop = container.scrollHeight;
    }

    updateActivityGraph();
};

TED.onPollData = function (data) {
    const el = (id) => document.getElementById(id);

    // Stats
    if (el('panelStatus')) el('panelStatus').textContent = (data.status || 'idle').toUpperCase();
    if (el('panelTurn')) el('panelTurn').textContent = `${data.turn} / ${data.max_turns}`;
    if (el('panelActions')) el('panelActions').textContent = data.action_count || 0;
    if (el('panelThoughts')) el('panelThoughts').textContent = data.thought_count || 0;
    if (el('panelErrors')) el('panelErrors').textContent = data.error_count || 0;
    if (el('panelTokens')) el('panelTokens').textContent = TED.formatNum(data.total_tokens || 0);

    // Progress
    const pct = data.max_turns > 0 ? Math.round((data.turn / data.max_turns) * 100) : 0;
    if (el('progressFill')) el('progressFill').style.width = pct + '%';
    if (el('progressPct')) el('progressPct').textContent = pct + '%';
};

TED.onSessionEnd = function (data) {
    const btnS = document.getElementById('btnStart');
    if (btnS) btnS.disabled = false;
    const btnP = document.getElementById('btnPause');
    if (btnP) btnP.disabled = true;
    const btnK = document.getElementById('btnStop');
    if (btnK) btnK.disabled = true;
};

TED.onSessionResume = function () {
    const bs = document.getElementById('bootScreen');
    if (bs) bs.style.display = 'none';
    const btnS = document.getElementById('btnStart');
    if (btnS) btnS.disabled = true;
    const btnP = document.getElementById('btnPause');
    if (btnP) btnP.disabled = false;
    const btnK = document.getElementById('btnStop');
    if (btnK) btnK.disabled = false;
};

function updateActivityGraph() {
    const graph = document.getElementById('activityGraph');
    if (!graph) return;

    // Show last 30 turns worth of activity
    const recent = activityData.slice(-30);
    graph.innerHTML = '';
    const max = Math.max(...recent, 1);

    for (let i = 0; i < 30; i++) {
        const val = recent[i] || 0;
        const bar = document.createElement('div');
        bar.className = 'activity-bar';
        const h = val > 0 ? Math.max(8, (val / max) * 100) : 3;
        bar.style.height = h + '%';
        bar.style.opacity = val > 0 ? '0.7' : '0.15';
        graph.appendChild(bar);
    }
}

// Init activity graph
updateActivityGraph();
