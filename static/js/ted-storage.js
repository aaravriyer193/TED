// TED Storage — all localStorage ops
const TStore = {
    get(k, def=null) { try { const v = localStorage.getItem('ted_'+k); return v ? JSON.parse(v) : def; } catch { return def; } },
    set(k, v) { try { localStorage.setItem('ted_'+k, JSON.stringify(v)); } catch(e) { console.warn('Storage full:', e); } },
    del(k) { localStorage.removeItem('ted_'+k); },
    getKeys() { return { openrouter: this.get('key_openrouter',''), e2b: this.get('key_e2b','') }; },
    setKeys(or, e2b) { this.set('key_openrouter', or); this.set('key_e2b', e2b); },
    getIntegrations() { return this.get('integrations', []); },
    setIntegrations(list) { this.set('integrations', list); },
    getPrefs() { return this.get('prefs', { model: '', turns: 30, danger: false, theme: 'blue' }); },
    setPrefs(p) { this.set('prefs', p); },
    exportAll() {
        const data = {};
        for (let i = 0; i < localStorage.length; i++) {
            const k = localStorage.key(i);
            if (k.startsWith('ted_')) data[k] = localStorage.getItem(k);
        }
        return data;
    },
    importAll(data) {
        Object.entries(data).forEach(([k, v]) => { if (k.startsWith('ted_')) localStorage.setItem(k, v); });
    },
    clearAll() {
        const keys = [];
        for (let i = 0; i < localStorage.length; i++) {
            const k = localStorage.key(i);
            if (k.startsWith('ted_')) keys.push(k);
        }
        keys.forEach(k => localStorage.removeItem(k));
    }
};
