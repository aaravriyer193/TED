// TED Terminal
let termAutoScroll = true, pendingCmd = null;

TED.onLogs = function(logs) {
    const out = document.getElementById('termOut');
    const w = out.querySelector('.term-welcome');
    if (w) w.style.display = 'none';

    logs.forEach(e => {
        if (e.type === 'action') {
            const b = document.createElement('div'); b.className = 'term-block';
            const lang = e.meta?.language || 'bash';
            b.innerHTML = `<div class="tb-prompt">root@ted:~# <span style="color:var(--text3)">[${lang}]</span> <span style="color:var(--amber)">cycle ${e.turn}</span></div><div class="tb-cmd">${TED.esc(e.content)}</div>`;
            pendingCmd = b; out.appendChild(b);
        } else if (e.type === 'result' && pendingCmd) {
            const o = document.createElement('div'); o.className = 'tb-out'; o.textContent = e.content;
            pendingCmd.appendChild(o); pendingCmd = null;
        } else if (e.type === 'error') {
            const b = document.createElement('div'); b.className = 'term-block';
            b.innerHTML = `<div style="color:var(--red)">${TED.esc(e.content)}</div>`; out.appendChild(b);
        } else if (e.type === 'system') {
            const l = document.createElement('div'); l.style.cssText = 'color:var(--blue);font-size:10px;opacity:.4;margin:1px 0';
            l.textContent = e.content; out.appendChild(l);
        } else if (e.type === 'thought') {
            const l = document.createElement('div'); l.style.cssText = 'color:#8b80c0;font-size:10px;margin:3px 0;padding-left:8px;border-left:2px solid #2a2550';
            l.textContent = '💭 ' + (e.content.length > 150 ? e.content.slice(0,150)+'...' : e.content); out.appendChild(l);
        }
    });
    if (termAutoScroll) out.scrollTop = out.scrollHeight;
};

TED.onResume = function() { const w = document.querySelector('.term-welcome'); if(w) w.style.display='none'; };

function termClear() { document.getElementById('termOut').innerHTML = '<div style="color:var(--text3);font-size:10px">— cleared —</div>'; }
function termWrap() { const o = document.getElementById('termOut'); o.style.whiteSpace = o.style.whiteSpace === 'pre' ? 'pre-wrap' : 'pre'; }
function termAuto() { termAutoScroll = !termAutoScroll; document.getElementById('termAutoBtn').style.color = termAutoScroll ? 'var(--blue)' : 'var(--text3)'; }
