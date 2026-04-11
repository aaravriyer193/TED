// TED Gallery — IndexedDB session storage

const DB_NAME = 'ted_gallery';
const DB_VER = 1;
const STORE = 'sessions';

function openDB() {
    return new Promise((resolve, reject) => {
        const req = indexedDB.open(DB_NAME, DB_VER);
        req.onupgradeneeded = e => {
            const db = e.target.result;
            if (!db.objectStoreNames.contains(STORE)) {
                db.createObjectStore(STORE, { keyPath: 'serial' });
            }
        };
        req.onsuccess = e => resolve(e.target.result);
        req.onerror = e => reject(e.target.error);
    });
}

async function getAllSessions() {
    const db = await openDB();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, 'readonly');
        const store = tx.objectStore(STORE);
        const req = store.getAll();
        req.onsuccess = () => resolve(req.result || []);
        req.onerror = e => reject(e.target.error);
    });
}

async function saveSession(session) {
    const db = await openDB();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite');
        const store = tx.objectStore(STORE);
        store.put(session);
        tx.oncomplete = () => resolve();
        tx.onerror = e => reject(e.target.error);
    });
}

async function deleteSession(serial) {
    const db = await openDB();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite');
        tx.objectStore(STORE).delete(serial);
        tx.oncomplete = () => resolve();
        tx.onerror = e => reject(e.target.error);
    });
}

async function clearAllSessions() {
    const db = await openDB();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, 'readwrite');
        tx.objectStore(STORE).clear();
        tx.oncomplete = () => resolve();
        tx.onerror = e => reject(e.target.error);
    });
}

// ── Render gallery ──
async function renderGallery() {
    const sessions = await getAllSessions();
    const grid = document.getElementById('galleryGrid');
    const empty = document.getElementById('galleryEmpty');

    if (!sessions.length) { empty.style.display = ''; return; }
    empty.style.display = 'none';
    grid.innerHTML = '';

    // Sort newest first
    sessions.sort((a, b) => (b.started_at || '').localeCompare(a.started_at || ''));

    sessions.forEach(s => {
        const card = document.createElement('div');
        card.className = 'gallery-card';
        const logCount = (s.logs || []).length;
        card.innerHTML = `
            <div class="gc-head">
                <span class="gc-serial">TED-${TED.esc(s.serial)}</span>
                <span class="gc-preset">${TED.esc(s.preset_name || 'Free Agent')}</span>
            </div>
            <div class="gc-meta">
                <div>${TED.esc(s.started_at || '?')}</div>
                <div>${s.turn || 0}/${s.max_turns || 30} cycles • ${s.commands_run || 0} cmds</div>
                <div>${TED.esc(s.model || '?')} • $${(s.cost_estimate || 0).toFixed(4)}</div>
                <div>${logCount} log entries${s.danger_mode ? ' • 🔥 DANGER' : ''}</div>
            </div>
            ${s.diary ? `<div class="gc-diary">"${TED.esc(s.diary.slice(0, 120))}..."</div>` : ''}
            <div class="gc-actions">
                <button class="gc-btn" onclick="viewSession('${s.serial}')">VIEW</button>
                <button class="gc-btn gc-btn-del" onclick="delSession('${s.serial}')">DEL</button>
            </div>
        `;
        grid.appendChild(card);
    });
}

async function saveCurrentSession() {
    try {
        const r = await fetch('/api/session');
        const session = await r.json();
        if (!session.serial || session.serial === '----') {
            alert('No active or completed session to save.'); return;
        }
        session.saved_at = new Date().toISOString();
        await saveSession(session);

        // Also save memory for next TED instance
        if (session.memory) {
            TStore.set('ted_memory', session.memory);
        }

        alert(`Session TED-${session.serial} saved to gallery!`);
        renderGallery();
    } catch (e) {
        alert('Error saving session: ' + e);
    }
}

async function viewSession(serial) {
    const sessions = await getAllSessions();
    const s = sessions.find(x => x.serial === serial);
    if (!s) return;

    const modal = document.getElementById('sessionModal');
    document.getElementById('modalTitle').textContent = `TED-${s.serial} — ${s.preset_name || 'Session'}`;
    document.getElementById('modalMeta').innerHTML = `
        <div class="mm-row">Model: ${TED.esc(s.model || '?')} | ${s.turn}/${s.max_turns} cycles | $${(s.cost_estimate||0).toFixed(4)} | ${s.started_at || '?'}</div>
    `;

    const diaryEl = document.getElementById('modalDiary');
    diaryEl.innerHTML = s.diary ? `<h3 class="mm-h">📓 Diary</h3><div class="mm-diary-text">${TED.esc(s.diary)}</div>` : '';

    const logsEl = document.getElementById('modalLogs');
    logsEl.innerHTML = '<h3 class="mm-h">📋 Full Log</h3>';
    (s.logs || []).forEach(e => {
        const div = document.createElement('div');
        div.className = 'log-entry t-' + e.type;
        div.innerHTML = `<div class="le-head"><span class="le-tag">${e.type}</span><span class="le-meta"><span>C${e.turn}</span><span>${e.timestamp}</span></span></div><div class="le-body">${TED.esc(e.content)}</div>`;
        logsEl.appendChild(div);
    });

    modal.style.display = 'flex';
}

function closeModal() { document.getElementById('sessionModal').style.display = 'none'; }
document.getElementById('sessionModal').addEventListener('click', e => { if (e.target.id === 'sessionModal') closeModal(); });

async function delSession(serial) {
    if (!confirm(`Delete TED-${serial} from gallery?`)) return;
    await deleteSession(serial);
    renderGallery();
}

async function clearGallery() {
    if (!confirm('Delete ALL saved sessions? Cannot be undone.')) return;
    await clearAllSessions();
    renderGallery();
}

renderGallery();
