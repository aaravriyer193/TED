// TED Settings — Phase 2
const $ = id => document.getElementById(id);

// ── Load saved keys ──
const keys = TStore.getKeys();
if (keys.openrouter) $('setORKey').value = keys.openrouter;
if (keys.e2b) $('setE2BKey').value = keys.e2b;

function saveKeys() {
    TStore.setKeys($('setORKey').value.trim(), $('setE2BKey').value.trim());
    $('keySaved').style.display = 'block';
    setTimeout(() => $('keySaved').style.display = 'none', 3000);
}

function toggleVis(id) {
    const inp = $(id);
    inp.type = inp.type === 'password' ? 'text' : 'password';
}

// ── Theme ──
function setTheme(theme) {
    document.body.className = theme ? 'theme-' + theme : '';
    TStore.set('theme', theme);
    document.querySelectorAll('.theme-btn').forEach(b => b.classList.toggle('active', b.dataset.theme === theme));
}

// Load saved theme
const savedTheme = TStore.get('theme', '');
if (savedTheme) setTheme(savedTheme);
else document.querySelector('.theme-btn[data-theme=""]')?.classList.add('active');

// ── Memory ──
function loadMemory() {
    const mem = TStore.get('ted_memory', '');
    const el = $('memoryContent');
    if (mem) {
        el.textContent = mem;
        el.classList.remove('memory-empty');
    } else {
        el.innerHTML = '<span class="memory-empty">No memory yet. TED writes memory at end of each session.</span>';
    }
    const enabled = TStore.get('memory_enabled', true);
    $('memToggle').textContent = enabled ? '⏸ Disable' : '▶ Enable';
}

function clearMemory() {
    if (confirm('Clear TED memory? Next TED will start fresh.')) {
        TStore.del('ted_memory');
        loadMemory();
    }
}

function toggleMemory() {
    const current = TStore.get('memory_enabled', true);
    TStore.set('memory_enabled', !current);
    $('memToggle').textContent = !current ? '⏸ Disable' : '▶ Enable';
}

loadMemory();

// ── Integrations ──
const INTEG_NAMES = {
    'GITHUB_TOKEN': 'GitHub PAT', 'GITLAB_TOKEN': 'GitLab Token',
    'VERCEL_TOKEN': 'Vercel', 'NETLIFY_AUTH_TOKEN': 'Netlify',
    'HF_TOKEN': 'HuggingFace', 'NPM_TOKEN': 'NPM', 'PYPI_TOKEN': 'PyPI',
    'SLACK_WEBHOOK_URL': 'Slack Webhook', 'DISCORD_WEBHOOK_URL': 'Discord Webhook',
    'TELEGRAM_BOT_TOKEN': 'Telegram Bot', 'SENDGRID_API_KEY': 'SendGrid',
    'TWILIO_AUTH_TOKEN': 'Twilio',
    'SUPABASE_URL': 'Supabase URL', 'SUPABASE_KEY': 'Supabase Key',
    'NOTION_API_KEY': 'Notion', 'AIRTABLE_API_KEY': 'Airtable',
    'PINECONE_API_KEY': 'Pinecone', 'REDIS_URL': 'Redis',
    'ALCHEMY_API_KEY': 'Alchemy RPC', 'INFURA_PROJECT_ID': 'Infura',
    'ETHERSCAN_API_KEY': 'Etherscan',
    'AWS_ACCESS_KEY_ID': 'AWS Key ID', 'AWS_SECRET_ACCESS_KEY': 'AWS Secret',
    'GCP_SERVICE_KEY': 'GCP Service Key',
    'ANTHROPIC_API_KEY': 'Anthropic', 'OPENAI_API_KEY': 'OpenAI',
    'REPLICATE_API_TOKEN': 'Replicate', 'SERPAPI_KEY': 'SerpAPI',
};

function renderIntegrations() {
    const list = TStore.getIntegrations();
    const el = $('integrationsList');
    el.innerHTML = '';
    list.forEach((item, i) => {
        const div = document.createElement('div');
        div.className = 'integ-item';
        const masked = item.value ? item.value.slice(0, 8) + '••••' : '(empty)';
        div.innerHTML = `<span class="integ-name">${TED.esc(item.name || item.key)}</span><span class="integ-val">${TED.esc(item.key)} = ${masked}</span><button class="integ-del" onclick="delInteg(${i})">✕</button>`;
        el.appendChild(div);
    });
}

function delInteg(i) {
    const list = TStore.getIntegrations();
    list.splice(i, 1);
    TStore.setIntegrations(list);
    renderIntegrations();
}

$('integTemplate').addEventListener('change', e => {
    const key = e.target.value;
    if (!key) return;
    e.target.value = '';

    if (key === 'CUSTOM') {
        const k = prompt('Environment variable name (e.g. MY_API_KEY):');
        if (!k) return;
        const v = prompt('Value:');
        if (v === null) return;
        const list = TStore.getIntegrations();
        list.push({ name: k, key: k, value: v });
        TStore.setIntegrations(list);
    } else {
        const name = INTEG_NAMES[key] || key;
        const v = prompt(`Enter your ${name} value:`);
        if (!v) return;
        const list = TStore.getIntegrations();
        list.push({ name: name, key: key, value: v });
        TStore.setIntegrations(list);
    }
    renderIntegrations();
});

renderIntegrations();

// ── Import/Export ──
function exportAllData() {
    const data = TStore.exportAll();
    const blob = new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'});
    const a = document.createElement('a'); a.href = URL.createObjectURL(blob);
    a.download = 'ted-settings.json'; a.click();
}

function importAllData(event) {
    const file = event.target.files[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = e => {
        try {
            TStore.importAll(JSON.parse(e.target.result));
            alert('Imported! Refreshing...'); location.reload();
        } catch { alert('Invalid file'); }
    };
    reader.readAsText(file);
}

function clearAllData() {
    if (confirm('Delete ALL TED data from this device?')) {
        TStore.clearAll(); alert('Cleared.'); location.reload();
    }
}
