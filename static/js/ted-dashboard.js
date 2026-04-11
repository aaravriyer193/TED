// TED Dashboard
let presets = [];
let activeFilter = '';
let sparkData = [];

// ── Load presets ──
fetch('/api/presets').then(r=>r.json()).then(data => {
    presets = data;
    const sel = document.getElementById('presetSelect');
    data.forEach(p => {
        const o = document.createElement('option');
        o.value = p.id; o.textContent = p.icon + ' ' + p.name;
        sel.appendChild(o);
    });
    // Auto-select free_agent
    sel.value = 'free_agent';
    applyPreset('free_agent');
});

document.getElementById('presetSelect').addEventListener('change', e => applyPreset(e.target.value));

function applyPreset(id) {
    const p = presets.find(x => x.id === id);
    if (!p) return;
    const $ = i => document.getElementById(i);
    if (p.suggested_model) $('modelInput').value = p.suggested_model;
    if (p.suggested_turns) { $('turnsRange').value = p.suggested_turns; $('turnsVal').textContent = p.suggested_turns; }
    $('systemPrompt').value = p.system_prompt || '';
    $('dangerToggle').checked = !!p.danger_mode;
    $('dangerLabel').textContent = p.danger_mode ? 'ON 🔥' : 'OFF';
}

// ── Range sync ──
document.getElementById('turnsRange').addEventListener('input', e => {
    document.getElementById('turnsVal').textContent = e.target.value;
});

// ── Danger toggle label ──
document.getElementById('dangerToggle').addEventListener('change', e => {
    document.getElementById('dangerLabel').textContent = e.target.checked ? 'ON 🔥' : 'OFF';
});

// ── Prompt toggle ──
function togglePrompt() {
    const ta = document.getElementById('systemPrompt');
    const btn = document.getElementById('promptToggle');
    if (ta.style.display === 'none') { ta.style.display = ''; btn.textContent = '▲ HIDE'; }
    else { ta.style.display = 'none'; btn.textContent = '▼ SHOW'; }
}

// ── Wake TED ──
function wakeTed() {
    const keys = TStore.getKeys();
    const integrations = TStore.getIntegrations().filter(i => i.value);
    const prompt = document.getElementById('systemPrompt').value.trim();
    const presetSel = document.getElementById('presetSelect');
    const presetName = presetSel.options[presetSel.selectedIndex]?.textContent || '';

    // Load TED memory from localStorage if enabled
    const memoryEnabled = TStore.get('memory_enabled', true);
    const memory = memoryEnabled ? TStore.get('ted_memory', '') : '';

    const body = {
        model: document.getElementById('modelInput').value.trim(),
        max_turns: parseInt(document.getElementById('turnsRange').value) || 30,
        system_prompt: prompt,
        danger_mode: document.getElementById('dangerToggle').checked,
        openrouter_key: keys.openrouter,
        e2b_key: keys.e2b,
        integrations: integrations,
        memory: memory,
        preset_name: presetName,
    };

    fetch('/api/start', {
        method: 'POST', headers: {'Content-Type':'application/json'},
        body: JSON.stringify(body)
    }).then(r=>r.json()).then(d => {
        if (d.ok) {
            TED.lastLogCount = 0; TED.startPoll();
            document.getElementById('bootScreen').style.display = 'none';
            document.getElementById('btnWake').disabled = true;
            document.getElementById('btnPause').disabled = false;
            document.getElementById('btnKill').disabled = false;
        } else alert(d.error || 'Failed');
    });
}

function pauseTed() {
    fetch('/api/pause',{method:'POST'}).then(r=>r.json()).then(d => {
        document.getElementById('btnPause').textContent = d.paused ? '▶ RESUME' : '⏸ PAUSE';
    });
}

function killTed() {
    if (confirm('Kill TED? Sandbox will be destroyed.')) fetch('/api/stop',{method:'POST'});
}

// ── Feed ──
function filterFeed(type) {
    activeFilter = type;
    document.querySelectorAll('.ff').forEach(b => b.classList.remove('active'));
    if (!type) document.getElementById('ffAll').classList.add('active');
    else document.querySelectorAll('.ff').forEach(b => {
        const map = {thought:'MIND',action:'CMD',result:'OUT',error:'ERR'};
        if (b.textContent.trim() === map[type]) b.classList.add('active');
    });
    document.querySelectorAll('.log-entry').forEach(el => {
        el.style.display = (!type || el.dataset.type === type) ? '' : 'none';
    });
}

function toggleScroll() {
    TED.autoScroll = !TED.autoScroll;
    document.getElementById('btnScroll').classList.toggle('active', TED.autoScroll);
}

function mkEntry(e) {
    const div = document.createElement('div');
    div.className = 'log-entry t-' + e.type;
    div.dataset.type = e.type;
    if (activeFilter && e.type !== activeFilter) div.style.display = 'none';
    const lang = e.meta?.language ? `<span style="color:var(--text3);font-size:8px;margin-left:3px">[${e.meta.language}]</span>` : '';
    div.innerHTML = `<div class="le-head"><span class="le-tag">${e.type}</span>${lang}<span class="le-meta"><span>C${e.turn}</span><span>${e.timestamp}</span></span></div><div class="le-body">${TED.esc(e.content)}</div>`;
    return div;
}

// ── Inject ──
function sendInject() {
    const inp = document.getElementById('injectInput');
    const msg = inp.value.trim();
    if (!msg) return;
    fetch('/api/inject',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})});
    inp.value = '';
}
function quickInject(msg) {
    fetch('/api/inject',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({message:msg})});
}
document.getElementById('injectInput').addEventListener('keydown', e => { if (e.key === 'Enter') sendInject(); });

// ── Export ──
function exportSession() {
    fetch('/api/export').then(r=>r.json()).then(d => {
        const blob = new Blob([d.markdown], {type:'text/markdown'});
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = 'ted-session.md';
        a.click();
    });
}

// ── Spark graph ──
function updateSpark() {
    const el = document.getElementById('spark');
    if (!el) return;
    const recent = sparkData.slice(-30);
    el.innerHTML = '';
    for (let i = 0; i < 30; i++) {
        const bar = document.createElement('div');
        bar.className = 'spark-bar';
        bar.style.height = (recent[i] ? '60%' : '4%');
        bar.style.opacity = recent[i] ? '.6' : '.15';
        el.appendChild(bar);
    }
}

// ── Poll hooks ──
TED.onLogs = function(logs, data) {
    const feed = document.getElementById('feed');
    const boot = document.getElementById('bootScreen');
    if (boot) boot.style.display = 'none';

    logs.forEach(e => {
        feed.appendChild(mkEntry(e));
        if (e.type === 'action') { sparkData.push(1); }
        if (e.type === 'thought') { const el = document.getElementById('mindThought'); if(el) el.textContent = e.content.slice(0,400); }
        if (e.type === 'action') { const el = document.getElementById('mindCmd'); if(el) el.textContent = e.content.slice(0,250); }
        if (e.type === 'result') { const el = document.getElementById('mindOut'); if(el) el.textContent = e.content.slice(0,250); }
    });
    if (TED.autoScroll) feed.scrollTop = feed.scrollHeight;
    updateSpark();
};

TED.onData = function(d) {
    const $ = i => document.getElementById(i);
    if ($('stStatus')) $('stStatus').textContent = (d.status||'idle').toUpperCase();
    if ($('stCycle')) $('stCycle').textContent = `${d.turn}/${d.max_turns}`;
    if ($('stActions')) $('stActions').textContent = d.action_count||0;
    if ($('stThoughts')) $('stThoughts').textContent = d.thought_count||0;
    if ($('stErrors')) $('stErrors').textContent = d.error_count||0;
    if ($('stTokens')) $('stTokens').textContent = TED.fmtNum(d.total_tokens||0);
    if ($('stCost')) $('stCost').textContent = '$'+(d.cost_estimate||0).toFixed(4);
    const pct = d.max_turns > 0 ? Math.round((d.turn/d.max_turns)*100) : 0;
    if ($('progFill')) $('progFill').style.width = pct+'%';
    if ($('progPct')) $('progPct').textContent = pct+'%';
};

TED.onEnd = function() {
    document.getElementById('btnWake').disabled = false;
    document.getElementById('btnPause').disabled = true;
    document.getElementById('btnKill').disabled = true;
};

TED.onResume = function() {
    document.getElementById('bootScreen').style.display = 'none';
    document.getElementById('btnWake').disabled = true;
    document.getElementById('btnPause').disabled = false;
    document.getElementById('btnKill').disabled = false;
};

updateSpark();
