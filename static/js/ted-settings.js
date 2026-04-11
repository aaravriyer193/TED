const $=id=>document.getElementById(id);
const keys=TStore.getKeys();if(keys.openrouter)$('setORKey').value=keys.openrouter;if(keys.e2b)$('setE2BKey').value=keys.e2b;
function saveKeys(){TStore.setKeys($('setORKey').value.trim(),$('setE2BKey').value.trim());$('keySaved').style.display='flex';setTimeout(()=>$('keySaved').style.display='none',3000)}
function toggleVis(id){const inp=$(id);inp.type=inp.type==='password'?'text':'password'}

function setTheme(t){document.body.className=t?'theme-'+t:'';TStore.set('theme',t);document.querySelectorAll('.theme-btn').forEach(b=>b.classList.toggle('active',b.dataset.theme===t))}
const savedTheme=TStore.get('theme','');if(savedTheme){setTheme(savedTheme)}

const NAMES={'GITHUB_TOKEN':'GitHub PAT','GITLAB_TOKEN':'GitLab','VERCEL_TOKEN':'Vercel','NETLIFY_AUTH_TOKEN':'Netlify','HF_TOKEN':'HuggingFace','NPM_TOKEN':'NPM','SLACK_WEBHOOK_URL':'Slack','DISCORD_WEBHOOK_URL':'Discord','TELEGRAM_BOT_TOKEN':'Telegram','SENDGRID_API_KEY':'SendGrid','SUPABASE_URL':'Supabase URL','SUPABASE_KEY':'Supabase Key','NOTION_API_KEY':'Notion','PINECONE_API_KEY':'Pinecone','REDIS_URL':'Redis','ALCHEMY_API_KEY':'Alchemy','ETHERSCAN_API_KEY':'Etherscan','OPENAI_API_KEY':'OpenAI','ANTHROPIC_API_KEY':'Anthropic','REPLICATE_API_TOKEN':'Replicate','AWS_ACCESS_KEY_ID':'AWS Key','AWS_SECRET_ACCESS_KEY':'AWS Secret'};
function renderInteg(){const list=TStore.getIntegrations(),el=$('integList');el.innerHTML='';list.forEach((item,i)=>{const div=document.createElement('div');div.className='integ-item';const masked=item.value?item.value.slice(0,8)+'••••':'(empty)';div.innerHTML=`<span class="integ-name">${TED.esc(item.name||item.key)}</span><span class="integ-val">${TED.esc(item.key)} = ${masked}</span><button class="integ-del" onclick="delInteg(${i})"><i class="ph ph-x"></i></button>`;el.appendChild(div)})}
function delInteg(i){const l=TStore.getIntegrations();l.splice(i,1);TStore.setIntegrations(l);renderInteg()}
$('integTemplate').addEventListener('change',e=>{const key=e.target.value;if(!key)return;e.target.value='';if(key==='CUSTOM'){const k=prompt('Env var name:');if(!k)return;const v=prompt('Value:');if(v===null)return;const l=TStore.getIntegrations();l.push({name:k,key:k,value:v});TStore.setIntegrations(l)}else{const name=NAMES[key]||key;const v=prompt(`Enter ${name}:`);if(!v)return;const l=TStore.getIntegrations();l.push({name,key,value:v});TStore.setIntegrations(l)}renderInteg()});
renderInteg();

function exportAllData(){const d=TStore.exportAll();const blob=new Blob([JSON.stringify(d,null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='ted-settings.json';a.click()}
function importAllData(e){const file=e.target.files[0];if(!file)return;const r=new FileReader();r.onload=ev=>{try{TStore.importAll(JSON.parse(ev.target.result));alert('Imported!');location.reload()}catch{alert('Invalid file')}};r.readAsText(file)}
function clearAllData(){if(confirm('Delete ALL TED data?')){TStore.clearAll();alert('Cleared.');location.reload()}}
