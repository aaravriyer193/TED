// ════════════════════════════════════════════════════════════
// Terminal Page JS
// ════════════════════════════════════════════════════════════

let termAutoScroll = true;
let termWrap = true;
let pendingCmd = null;

TED.onNewLogs = function (logs) {
    const body = document.getElementById('termBody');
    const welcome = body.querySelector('.term-welcome');
    if (welcome) welcome.style.display = 'none';

    logs.forEach(entry => {
        if (entry.type === 'action') {
            const block = document.createElement('div');
            block.className = 'term-block';

            const lang = entry.meta?.language || 'bash';
            block.innerHTML =
                `<div class="term-block-prompt">root@ted-sandbox:~# <span class="t-dim">[${lang}]</span> <span class="t-amber">cycle ${entry.turn}</span></div>` +
                `<div class="term-block-cmd">${TED.escapeHtml(entry.content)}</div>`;

            pendingCmd = block;
            body.appendChild(block);
        }
        else if (entry.type === 'result' && pendingCmd) {
            const out = document.createElement('div');
            out.className = 'term-block-out';
            out.textContent = entry.content;
            pendingCmd.appendChild(out);
            pendingCmd = null;
        }
        else if (entry.type === 'error') {
            const block = document.createElement('div');
            block.className = 'term-block';
            block.innerHTML = `<div class="t-red">${TED.escapeHtml(entry.content)}</div>`;
            body.appendChild(block);
        }
        else if (entry.type === 'system') {
            const line = document.createElement('div');
            line.className = 't-cyan';
            line.style.fontSize = '10px';
            line.style.opacity = '0.5';
            line.style.margin = '2px 0';
            line.textContent = entry.content;
            body.appendChild(line);
        }
        else if (entry.type === 'thought') {
            const line = document.createElement('div');
            line.style.color = '#8b80c0';
            line.style.fontSize = '10px';
            line.style.margin = '4px 0';
            line.style.paddingLeft = '8px';
            line.style.borderLeft = '2px solid #3a3560';
            const text = entry.content.length > 200 ? entry.content.slice(0, 200) + '...' : entry.content;
            line.textContent = '💭 ' + text;
            body.appendChild(line);
        }
    });

    if (termAutoScroll) {
        body.scrollTop = body.scrollHeight;
    }
};

TED.onSessionResume = function () {
    const welcome = document.querySelector('.term-welcome');
    if (welcome) welcome.style.display = 'none';
};

function termClear() {
    const body = document.getElementById('termBody');
    body.innerHTML = '<div class="t-dim" style="font-size:10px">— cleared —</div>';
}

function termToggleWrap() {
    termWrap = !termWrap;
    const body = document.getElementById('termBody');
    body.style.whiteSpace = termWrap ? 'pre-wrap' : 'pre';
}

function termToggleAuto() {
    termAutoScroll = !termAutoScroll;
    const btn = document.getElementById('termAutoBtn');
    if (btn) btn.style.color = termAutoScroll ? 'var(--cyan)' : 'var(--text3)';
}
