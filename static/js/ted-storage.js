const TStore={
    get(k,d=null){try{const v=localStorage.getItem('ted_'+k);return v?JSON.parse(v):d}catch{return d}},
    set(k,v){try{localStorage.setItem('ted_'+k,JSON.stringify(v))}catch(e){console.warn('Storage:',e)}},
    del(k){localStorage.removeItem('ted_'+k)},
    getKeys(){return{openrouter:this.get('key_openrouter',''),e2b:this.get('key_e2b','')}},
    setKeys(or,e2b){this.set('key_openrouter',or);this.set('key_e2b',e2b)},
    getIntegrations(){return this.get('integrations',[])},
    setIntegrations(l){this.set('integrations',l)},
    exportAll(){const d={};for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k.startsWith('ted_'))d[k]=localStorage.getItem(k)}return d},
    importAll(d){Object.entries(d).forEach(([k,v])=>{if(k.startsWith('ted_'))localStorage.setItem(k,v)})},
    clearAll(){const keys=[];for(let i=0;i<localStorage.length;i++){const k=localStorage.key(i);if(k.startsWith('ted_'))keys.push(k)}keys.forEach(k=>localStorage.removeItem(k))}
};
