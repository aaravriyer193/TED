// TED Files Browser
let filesAutoRefresh = null;

function refreshFiles() {
    fetch('/api/files').then(r => r.json()).then(data => {
        const tree = document.getElementById('filesTree');
        if (data.error || !data.files.length) {
            tree.innerHTML = '<div class="files-empty">No files found or sandbox inactive.</div>';
            return;
        }
        tree.innerHTML = '';
        data.files.forEach(f => {
            const item = document.createElement('div');
            item.className = 'file-item';
            const ext = f.split('.').pop().toLowerCase();
            const icons = {py:'🐍',js:'📜',html:'🌐',css:'🎨',md:'📝',json:'📋',sh:'⚡',txt:'📄',png:'🖼️',jpg:'🖼️',csv:'📊'};
            const icon = icons[ext] || '📄';
            item.innerHTML = `<span class="file-icon">${icon}</span><span class="file-path">${TED.esc(f)}</span>`;
            item.onclick = () => previewFile(f);
            tree.appendChild(item);
        });
    });
}

function previewFile(path) {
    document.getElementById('previewPath').textContent = path;
    document.getElementById('previewContent').textContent = 'Loading...';
    fetch('/api/files/read?path=' + encodeURIComponent(path)).then(r => r.json()).then(data => {
        document.getElementById('previewContent').textContent = data.content || data.error || '(empty)';
    });
}

function downloadSnapshot() {
    fetch('/api/files/snapshot').then(r => r.json()).then(data => {
        if (data.error) { alert('Error: ' + data.error); return; }
        if (!data.data) { alert('No data to download'); return; }
        const bytes = atob(data.data);
        const arr = new Uint8Array(bytes.length);
        for (let i = 0; i < bytes.length; i++) arr[i] = bytes.charCodeAt(i);
        const blob = new Blob([arr], {type: 'application/gzip'});
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = data.filename || 'ted-snapshot.tar.gz';
        a.click();
    });
}

// Auto-refresh while running
TED.onData = function(d) {
    if (d.status === 'running' && !filesAutoRefresh) {
        filesAutoRefresh = setInterval(refreshFiles, 8000);
        refreshFiles();
    }
    if (['stopped','error','finished'].includes(d.status) && filesAutoRefresh) {
        clearInterval(filesAutoRefresh);
        filesAutoRefresh = null;
        refreshFiles(); // one final refresh
    }
};

TED.onResume = function() { refreshFiles(); };

// Initial load
refreshFiles();
