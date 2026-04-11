// TED Core
const TED = {
    autoScroll: true, lastLogCount: 0, pollInterval: null, status: 'idle',
    fmtNum(n) { return n >= 1e6 ? (n/1e6).toFixed(1)+'M' : n >= 1e3 ? (n/1e3).toFixed(1)+'K' : String(n); },
    esc(s) { const d = document.createElement('div'); d.textContent = s; return d.innerHTML; },

    updateHeader(d) {
        const $ = id => document.getElementById(id);
        if ($('hdrSerial')) $('hdrSerial').textContent = d.serial || '----';
        if ($('hdrTurn')) $('hdrTurn').textContent = d.turn || 0;
        if ($('hdrCost')) $('hdrCost').textContent = (d.cost_estimate || 0).toFixed(4);
        const b = $('statusBadge'), t = $('statusText');
        if (b && t) {
            b.className = 'status-pill ' + (d.status || 'idle');
            t.textContent = ({idle:'OFFLINE',running:'ACTIVE',paused:'PAUSED',stopped:'KILLED',error:'ERROR',finished:'COMPLETE'})[d.status] || d.status;
        }
        this.status = d.status;
    },

    startPoll(ms=700) { if (this.pollInterval) clearInterval(this.pollInterval); this.pollInterval = setInterval(() => this.poll(), ms); },
    stopPoll() { if (this.pollInterval) clearInterval(this.pollInterval); this.pollInterval = null; },

    async poll() {
        try {
            const r = await fetch('/api/logs?since=' + this.lastLogCount);
            const d = await r.json();
            this.updateHeader(d);
            if (d.logs.length > 0) { this.lastLogCount += d.logs.length; if (this.onLogs) this.onLogs(d.logs, d); }
            if (this.onData) this.onData(d);
            if (['stopped','error','finished'].includes(d.status)) { this.stopPoll(); if (this.onEnd) this.onEnd(d); }
        } catch(e) { console.error('Poll:', e); }
    },

    async init() {
        try {
            const r = await fetch('/api/status');
            const d = await r.json();
            this.updateHeader(d);
            if (['running','paused'].includes(d.status)) { this.lastLogCount = 0; this.startPoll(); if (this.onResume) this.onResume(d); }
        } catch(e) {}
    }
};

// Highlight active nav tab
document.querySelectorAll('.nav-tab').forEach(tab => {
    if (tab.getAttribute('href') === window.location.pathname) tab.classList.add('active');
});

// Apply saved theme
(function() {
    const theme = TStore.get('theme', '');
    if (theme) document.body.className = 'theme-' + theme;
})();

TED.init();
