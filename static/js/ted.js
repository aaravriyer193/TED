// ════════════════════════════════════════════════════════════
// TED Core JS — shared across all pages
// ════════════════════════════════════════════════════════════

const TED = {
    autoScroll: true,
    lastLogCount: 0,
    pollInterval: null,
    status: 'idle',
    currentFilter: '',

    formatNum(n) {
        if (n >= 1e6) return (n / 1e6).toFixed(1) + 'M';
        if (n >= 1e3) return (n / 1e3).toFixed(1) + 'K';
        return String(n);
    },

    escapeHtml(s) {
        const d = document.createElement('div');
        d.textContent = s;
        return d.innerHTML;
    },

    updateHeader(data) {
        const el = (id) => document.getElementById(id);
        if (el('hdrSerial')) el('hdrSerial').textContent = data.serial || '----';
        if (el('hdrTurn')) el('hdrTurn').textContent = data.turn || 0;
        if (el('hdrTokens')) el('hdrTokens').textContent = this.formatNum(data.total_tokens || 0);

        // Status badge
        const badge = el('statusBadge');
        const txt = el('statusText');
        if (badge && txt) {
            badge.className = 'status-indicator status-' + (data.status || 'idle');
            const labels = {
                idle: 'OFFLINE', running: 'ACTIVE', paused: 'PAUSED',
                stopped: 'KILLED', error: 'ERROR', finished: 'COMPLETE'
            };
            txt.textContent = labels[data.status] || data.status.toUpperCase();
        }
        this.status = data.status;
    },

    startPolling(interval = 700) {
        if (this.pollInterval) clearInterval(this.pollInterval);
        this.pollInterval = setInterval(() => this.poll(), interval);
    },

    stopPolling() {
        if (this.pollInterval) clearInterval(this.pollInterval);
        this.pollInterval = null;
    },

    async poll() {
        try {
            const r = await fetch('/api/logs?since=' + this.lastLogCount);
            const data = await r.json();
            this.updateHeader(data);

            if (data.logs.length > 0) {
                this.lastLogCount += data.logs.length;
                if (typeof this.onNewLogs === 'function') {
                    this.onNewLogs(data.logs, data);
                }
            }

            if (typeof this.onPollData === 'function') {
                this.onPollData(data);
            }

            if (['stopped', 'error', 'finished'].includes(data.status)) {
                this.stopPolling();
                if (typeof this.onSessionEnd === 'function') {
                    this.onSessionEnd(data);
                }
            }
        } catch (e) {
            console.error('Poll error:', e);
        }
    },

    async checkStatus() {
        try {
            const r = await fetch('/api/status');
            const data = await r.json();
            this.updateHeader(data);
            if (['running', 'paused'].includes(data.status)) {
                this.lastLogCount = 0;
                this.startPolling();
                if (typeof this.onSessionResume === 'function') {
                    this.onSessionResume(data);
                }
            }
        } catch (e) {}
    }
};

// ── Global actions ──
function startTed() {
    const model = document.getElementById('modelInput')?.value.trim() || '';
    const turns = parseInt(document.getElementById('turnsRange')?.value || document.getElementById('turnsInput')?.value) || 30;
    fetch('/api/start', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ model, max_turns: turns })
    }).then(r => r.json()).then(data => {
        if (data.ok) {
            TED.lastLogCount = 0;
            TED.startPolling();
            const bs = document.getElementById('bootScreen');
            if (bs) bs.style.display = 'none';
            const btnS = document.getElementById('btnStart');
            if (btnS) btnS.disabled = true;
            const btnP = document.getElementById('btnPause');
            if (btnP) btnP.disabled = false;
            const btnK = document.getElementById('btnStop');
            if (btnK) btnK.disabled = false;
        } else {
            alert(data.error || 'Failed to start');
        }
    });
}

function pauseTed() {
    fetch('/api/pause', { method: 'POST' }).then(r => r.json()).then(data => {
        const btn = document.getElementById('btnPause');
        if (btn) btn.textContent = data.paused ? '▶ RESUME' : '⏸ PAUSE';
    });
}

function stopTed() {
    if (confirm('Kill TED? The sandbox will be destroyed.')) {
        fetch('/api/stop', { method: 'POST' });
    }
}

function toggleAutoScroll() {
    TED.autoScroll = !TED.autoScroll;
    const btn = document.getElementById('btnAutoScroll');
    if (btn) btn.classList.toggle('active', TED.autoScroll);
}

// Init
TED.checkStatus();