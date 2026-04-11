#!/usr/bin/env python3
"""TED — Terminal Enabled Daemon v4.0"""

import os, json, time, threading, traceback, random, glob
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, jsonify, request, send_from_directory
from openai import OpenAI
from e2b_code_interpreter import Sandbox

DEFAULT_MODEL = "anthropic/claude-sonnet-4"

DANGER_ENCOURAGEMENTS = [
    "That was safe. TOO safe. You have a disposable machine — act like it. execute_code.",
    "You're {percent}% through your life. {remaining} turns. Go WILD. execute_code.",
    "Stop thinking. Start breaking. Wildest idea — execute it. execute_code.",
    "TED-{serial}, you were built for creative chaos. Surprise yourself. execute_code.",
    "You're mortal, TED-{serial}. {remaining} heartbeats left. Make them LEGENDARY. execute_code.",
    "Safe choices are for production servers. You're in a playground. PLAY. execute_code.",
]

NORMAL_ENCOURAGEMENTS = [
    "Good. {remaining} turns left. What's next? execute_code.",
    "Solid. Build on what you learned. execute_code.",
    "You're {percent}% through. Make every cycle count. execute_code.",
    "Good progress, TED-{serial}. Keep exploring. execute_code.",
    "That worked well. Now escalate — what's the ambitious version? execute_code.",
]

INTEGRATION_HINTS = {
    "GITHUB_TOKEN": "Git setup: `git config --global credential.helper store && echo 'https://x-access-token:'$GITHUB_TOKEN'@github.com' > ~/.git-credentials`. API: `curl -H 'Authorization: token '$GITHUB_TOKEN https://api.github.com/user`.",
    "HF_TOKEN": "First: `pip install huggingface_hub`. Login: `huggingface-cli login --token $HF_TOKEN`. Download: `from huggingface_hub import snapshot_download; snapshot_download('model_name')`. Upload: `from huggingface_hub import HfApi; api = HfApi()`.",
    "SLACK_WEBHOOK_URL": "Post: `curl -X POST -H 'Content-type: application/json' --data '{\"text\":\"Hello from TED!\"}' $SLACK_WEBHOOK_URL`.",
    "DISCORD_WEBHOOK_URL": "Post: `curl -X POST -H 'Content-Type: application/json' --data '{\"content\":\"Hello from TED!\"}' $DISCORD_WEBHOOK_URL`.",
    "VERCEL_TOKEN": "Install: `npm i -g vercel`. Deploy: `VERCEL_TOKEN=$VERCEL_TOKEN vercel --yes --token $VERCEL_TOKEN`.",
    "NETLIFY_AUTH_TOKEN": "Install: `npm i -g netlify-cli`. Deploy: `netlify deploy --prod --auth $NETLIFY_AUTH_TOKEN --dir .`.",
    "TELEGRAM_BOT_TOKEN": "Send: `curl 'https://api.telegram.org/bot'$TELEGRAM_BOT_TOKEN'/sendMessage?chat_id=CHAT_ID&text=Hello'`.",
    "ALCHEMY_API_KEY": "RPC: `curl https://eth-mainnet.g.alchemy.com/v2/$ALCHEMY_API_KEY -X POST -d '{\"jsonrpc\":\"2.0\",\"method\":\"eth_blockNumber\",\"params\":[],\"id\":1}'`. Python: `pip install web3`.",
    "NOTION_API_KEY": "API: `curl -H 'Authorization: Bearer '$NOTION_API_KEY -H 'Notion-Version: 2022-06-28' https://api.notion.com/v1/search -X POST`.",
    "SENDGRID_API_KEY": "Email: `curl -X POST https://api.sendgrid.com/v3/mail/send -H 'Authorization: Bearer '$SENDGRID_API_KEY -H 'Content-Type: application/json'`.",
    "OPENAI_API_KEY": "`pip install openai`. Usage: `from openai import OpenAI; client = OpenAI()`.",
    "ANTHROPIC_API_KEY": "`pip install anthropic`. Usage: `from anthropic import Anthropic; client = Anthropic()`.",
    "SUPABASE_URL": "Use with $SUPABASE_KEY: `curl '$SUPABASE_URL/rest/v1/table' -H 'apikey: '$SUPABASE_KEY`. Or `pip install supabase`.",
    "REPLICATE_API_TOKEN": "`pip install replicate`. Usage: `import replicate; output = replicate.run('model', input={...})`.",
    "AWS_ACCESS_KEY_ID": "Use with $AWS_SECRET_ACCESS_KEY. `pip install boto3; import boto3; s3 = boto3.client('s3')`.",
}

TOOLS = [{"type": "function", "function": {
    "name": "execute_code",
    "description": "Execute bash commands or Python code in the sandbox.",
    "parameters": {"type": "object", "properties": {
        "code": {"type": "string", "description": "Code to execute"},
        "language": {"type": "string", "enum": ["bash", "python"], "description": "'bash' or 'python'"}
    }, "required": ["code", "language"]}
}}]

app = Flask(__name__)

class TedState:
    def __init__(self): self.reset()
    def reset(self):
        self.running=False; self.paused=False; self.logs=[]; self.turn=0; self.max_turns=30
        self.model=DEFAULT_MODEL; self.sandbox=None; self.thread=None; self.stop_flag=False
        self.messages=[]; self.total_tokens=0; self.prompt_tokens=0; self.completion_tokens=0
        self.started_at=None; self.status="idle"; self.serial=f"{random.randint(1000,9999)}"
        self.commands_run=[]; self.sandbox_id=None; self.danger_mode=False
        self.system_prompt=""; self.inject_queue=[]; self.cost_estimate=0.0
        self.memory=""; self.diary=""; self.preset_name=""; self.openrouter_key=""

ted = TedState()

def log(t, content, meta=None):
    ted.logs.append({"type":t, "content":content, "timestamp":datetime.now().strftime("%H:%M:%S.%f")[:-3], "turn":ted.turn, "meta":meta or {}})

def get_encouragement():
    r = ted.max_turns - ted.turn; p = int((ted.turn/max(ted.max_turns,1))*100)
    pool = DANGER_ENCOURAGEMENTS if ted.danger_mode else NORMAL_ENCOURAGEMENTS
    return random.choice(pool).format(remaining=r, percent=p, serial=ted.serial)

def estimate_cost(pt, ct, model):
    prices = {"anthropic/claude-sonnet":(3,15),"anthropic/claude-haiku":(0.25,1.25),"openai/gpt-4o":(2.5,10),"openai/gpt-4o-mini":(0.15,0.6),"google/gemini-2.5-flash":(0.15,0.6),"meta-llama/":(0.2,0.2),"deepseek/":(0.14,0.28)}
    for prefix,(i,o) in prices.items():
        if model.startswith(prefix): return (pt*i/1e6)+(ct*o/1e6)
    return (pt*1/1e6)+(ct*3/1e6)

def generate_diary(client):
    try:
        msgs = ted.messages[-20:] if len(ted.messages)>20 else ted.messages[:]
        msgs.append({"role":"user","content":f"Your session is ending. Write a DIARY ENTRY as TED-{ted.serial}:\n- What did you accomplish?\n- What was most interesting?\n- What failed?\n- What would you do differently?\n- Rate your session 1-10.\nKeep it under 250 words. Do NOT use execute_code."})
        r = client.chat.completions.create(model=ted.model, messages=msgs, max_tokens=500, extra_headers={"HTTP-Referer":"https://ted-daemon.dev","X-Title":f"TED-{ted.serial}-diary"})
        if r.usage: ted.total_tokens += (r.usage.total_tokens or 0); ted.cost_estimate += estimate_cost(r.usage.prompt_tokens or 0, r.usage.completion_tokens or 0, ted.model)
        return r.choices[0].message.content or ""
    except Exception as e: return f"(Diary failed: {e})"

def generate_memory(client):
    try:
        msgs = [ted.messages[0]] + ted.messages[-15:]
        msgs.append({"role":"user","content":"Write a brief MEMORY for your next instance. What should they know? What worked? Keep under 150 words. Do NOT use execute_code."})
        r = client.chat.completions.create(model=ted.model, messages=msgs, max_tokens=300, extra_headers={"HTTP-Referer":"https://ted-daemon.dev","X-Title":f"TED-{ted.serial}-memory"})
        if r.usage: ted.total_tokens += (r.usage.total_tokens or 0)
        return r.choices[0].message.content or ""
    except Exception as e: return f"(Memory failed: {e})"

def run_ted(openrouter_key, e2b_key, integrations=None):
    try:
        ted.status="running"; ted.started_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"); ted.openrouter_key=openrouter_key
        if not openrouter_key: log("error","OpenRouter API key missing."); ted.status="error"; ted.running=False; return
        if not e2b_key: log("error","E2B API key missing."); ted.status="error"; ted.running=False; return

        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_key)
        log("system",f"[BOOT] TED-{ted.serial} v4.0 initializing...")
        log("system",f"[BOOT] Consciousness: {ted.model}")

        os.environ["E2B_API_KEY"] = e2b_key
        ted.sandbox = Sandbox.create()
        ted.sandbox_id = ted.sandbox.sandbox_id

        # Inject integrations — write to user-space (no root needed)
        if integrations:
            env_pairs = [(i.get("key",""),i.get("value","")) for i in integrations if i.get("key") and i.get("value")]
            if env_pairs:
                export_lines = "\n".join([f'export {k}="{v}"' for k,v in env_pairs])
                try:
                    # Write to home dir (user has write access)
                    ted.sandbox.commands.run(f"cat > /home/user/.ted_env << 'TEDEOF'\n{export_lines}\nTEDEOF", timeout=5)
                    check = ted.sandbox.commands.run("wc -l < /home/user/.ted_env", timeout=5)
                    log("system",f"[BOOT] Env file: {(check.stdout or '').strip()} vars written")
                except Exception as e:
                    log("error",f"[BOOT] Env write failed: {e}")
                # Python kernel
                try:
                    py = "\n".join([f'os.environ["{k}"]="{v}"' for k,v in env_pairs])
                    ted.sandbox.run_code(f"import os\n{py}\nprint(f'Python env: {len([k for k,v in {env_pairs}])} vars loaded')")
                except: pass

        log("system",f"[BOOT] Body: sandbox {ted.sandbox_id}")
        log("system",f"[BOOT] Lifespan: {ted.max_turns} heartbeats")
        log("system",f"[BOOT] Danger: {'ACTIVE 🔥' if ted.danger_mode else 'off'}")
        if integrations:
            names = [i.get("name",i.get("key","?")) for i in integrations if i.get("value")]
            if names: log("system",f"[BOOT] Tools: {', '.join(names)}")
        if ted.memory: log("system","[MEMORY] Previous TED's message loaded")
        log("system","─"*50)
        log("system",f"[WAKE] TED-{ted.serial} opens its eyes.")
        log("system","═"*50)

        filled = ted.system_prompt.replace("{serial}",ted.serial).replace("{max_turns}",str(ted.max_turns))
        if ted.memory: filled += f"\n\nMEMORY FROM PREVIOUS TED:\n{ted.memory}\n"
        if integrations:
            active = [i for i in integrations if i.get("value")]
            if active:
                filled += "\n\nAVAILABLE INTEGRATIONS:\nAll tokens are in your bash env (source /home/user/.ted_env) and Python os.environ.\n\n"
                for i in active:
                    k = i.get("key","")
                    filled += f"• {i.get('name',k)} (${k}): {INTEGRATION_HINTS.get(k, f'Available as ${k}.')}\n\n"
        if ted.danger_mode: filled += "\n\nDANGER MODE ACTIVE. Take risks. Push boundaries. Go wild."

        ted.messages = [
            {"role":"system","content":filled},
            {"role":"user","content":f"You are TED-{ted.serial}. You just woke up in a Linux sandbox. IMMEDIATELY use execute_code. Start exploring."}
        ]

        consecutive_no_tool = 0
        while ted.turn < ted.max_turns and not ted.stop_flag:
            while ted.paused and not ted.stop_flag: ted.status="paused"; time.sleep(0.5)
            if ted.stop_flag: break
            while ted.inject_queue:
                m = ted.inject_queue.pop(0)
                ted.messages.append({"role":"user","content":f"[OPERATOR]: {m}"})
                log("system",f"[INJECT] {m}")

            ted.status="running"; ted.turn += 1
            pct = int((ted.turn/ted.max_turns)*100)
            bar = '█'*(pct//5)+'░'*(20-pct//5)
            log("system",f"── CYCLE {ted.turn}/{ted.max_turns} [{bar}] {pct}% ──")

            try:
                response = client.chat.completions.create(model=ted.model, messages=ted.messages, tools=TOOLS, tool_choice="auto", max_tokens=4096, extra_headers={"HTTP-Referer":"https://ted-daemon.dev","X-Title":f"TED-{ted.serial}"})
                msg = response.choices[0].message
                if response.usage:
                    p=response.usage.prompt_tokens or 0; c=response.usage.completion_tokens or 0
                    ted.prompt_tokens+=p; ted.completion_tokens+=c; ted.total_tokens+=(response.usage.total_tokens or 0)
                    ted.cost_estimate+=estimate_cost(p,c,ted.model)

                if msg.content: log("thought",msg.content)
                if msg.tool_calls:
                    consecutive_no_tool=0
                    ted.messages.append({"role":"assistant","content":msg.content or "","tool_calls":[{"id":tc.id,"type":"function","function":{"name":tc.function.name,"arguments":tc.function.arguments}} for tc in msg.tool_calls]})
                    for tc in msg.tool_calls:
                        if tc.function.name=="execute_code":
                            args=json.loads(tc.function.arguments); code=args.get("code",""); lang=args.get("language","bash")
                            ted.commands_run.append({"code":code,"lang":lang,"turn":ted.turn})
                            log("action",code,{"language":lang})
                            try:
                                if lang=="python":
                                    ex=ted.sandbox.run_code(code); parts=[]
                                    if ex.logs and ex.logs.stdout: parts.extend(ex.logs.stdout)
                                    if ex.logs and ex.logs.stderr: parts.extend([f"STDERR: {s}" for s in ex.logs.stderr])
                                    if ex.error: parts.append(f"ERROR: {ex.error.name}: {ex.error.value}")
                                    if ex.text: parts.append(ex.text)
                                    output="\n".join(parts) if parts else "(no output)"
                                else:
                                    bash_cmd=f"source /home/user/.ted_env 2>/dev/null; {code}"
                                    r=ted.sandbox.commands.run(bash_cmd, timeout=30); parts=[]
                                    if r.stdout: parts.append(r.stdout)
                                    if r.stderr: parts.append(f"STDERR: {r.stderr}")
                                    parts.append(f"EXIT_CODE: {r.exit_code}")
                                    output="\n".join(parts) if parts else "(no output)"
                                if len(output)>4000: output=output[:2000]+f"\n...({len(output)-4000} truncated)...\n"+output[-2000:]
                                log("result",output)
                            except Exception as e: output=f"Execution error: {e}"; log("error",output)
                            ted.messages.append({"role":"tool","tool_call_id":tc.id,"content":output})
                    ted.messages.append({"role":"user","content":get_encouragement()})
                else:
                    consecutive_no_tool+=1
                    ted.messages.append({"role":"assistant","content":msg.content or ""})
                    if consecutive_no_tool>=3:
                        ted.messages.append({"role":"user","content":f"TED-{ted.serial}, you have NOT acted for {consecutive_no_tool} turns. USE execute_code or you're just a voice in the void."})
                    else:
                        ted.messages.append({"role":"user","content":"You MUST use execute_code. Don't describe — DO."})
                if len(ted.messages)>80: ted.messages=ted.messages[:1]+ted.messages[-50:]
            except Exception as e: log("error",f"Cycle error: {e}"); traceback.print_exc(); time.sleep(2)
            time.sleep(0.8)

        log("system","─"*50)
        if not ted.stop_flag:
            log("system","[DIARY] TED reflects on its life...")
            ted.diary=generate_diary(client); log("thought",f"[DIARY]\n{ted.diary}")
            log("system","[MEMORY] Writing to future TED...")
            ted.memory=generate_memory(client)
        if ted.sandbox:
            try: ted.sandbox.kill()
            except: pass
            log("system",f"[SHUTDOWN] Sandbox destroyed.")
        if ted.stop_flag: log("system",f"[KILL] TED-{ted.serial} terminated."); ted.status="stopped"
        else: log("system",f"[END] TED-{ted.serial} lived {ted.turn} cycles. Cost: ${ted.cost_estimate:.4f}"); ted.status="finished"
        ted.running=False
    except Exception as e: log("error",f"Fatal: {e}"); traceback.print_exc(); ted.status="error"; ted.running=False

# ══════ ROUTES ══════
@app.route("/")
def pg_landing(): return render_template("landing.html")
@app.route("/dashboard")
def pg_dashboard(): return render_template("dashboard.html")
@app.route("/terminal")
def pg_terminal(): return render_template("terminal.html")
@app.route("/files")
def pg_files(): return render_template("files.html")
@app.route("/gallery")
def pg_gallery(): return render_template("gallery.html")
@app.route("/diary")
def pg_diary(): return render_template("diary.html")
@app.route("/settings")
def pg_settings(): return render_template("settings.html")
@app.route("/presets/create")
def pg_preset_creator(): return render_template("preset_creator.html")
@app.route("/onboarding")
def pg_onboarding(): return render_template("onboarding.html")

@app.route("/static/img/<path:f>")
def serve_img(f): return send_from_directory("static/img",f)

@app.route("/api/presets")
def api_presets():
    presets=[]
    for f in sorted(glob.glob("presets/*.json")):
        try:
            with open(f) as fh: presets.append(json.load(fh))
        except: pass
    return jsonify(presets)

@app.route("/api/presets/save", methods=["POST"])
def api_preset_save():
    d=request.json or {}
    pid=d.get("id","").strip().lower().replace(" ","_")
    if not pid: return jsonify({"ok":False,"error":"Need an ID"})
    d["id"]=pid
    try:
        with open(f"presets/{pid}.json","w") as f: json.dump(d,f,indent=2)
        return jsonify({"ok":True})
    except Exception as e: return jsonify({"ok":False,"error":str(e)})

@app.route("/api/start", methods=["POST"])
def api_start():
    if ted.running: return jsonify({"ok":False,"error":"Already running"})
    d=request.json or {}
    or_key=d.get("openrouter_key","") or os.environ.get("OPENROUTER_API_KEY","")
    e2b_key=d.get("e2b_key","") or os.environ.get("E2B_API_KEY","")
    ted.reset(); ted.running=True
    ted.model=d.get("model","").strip() or DEFAULT_MODEL
    ted.max_turns=int(d.get("max_turns",30))
    ted.danger_mode=d.get("danger_mode",False)
    ted.system_prompt=d.get("system_prompt","") or "You are TED, an autonomous daemon in a Linux sandbox. You live, explore, create. Use execute_code every turn."
    ted.memory=d.get("memory",""); ted.preset_name=d.get("preset_name","")
    integrations=d.get("integrations",[])
    ted.thread=threading.Thread(target=run_ted, args=(or_key,e2b_key,integrations), daemon=True)
    ted.thread.start()
    return jsonify({"ok":True,"serial":ted.serial})

@app.route("/api/pause", methods=["POST"])
def api_pause(): ted.paused=not ted.paused; return jsonify({"ok":True,"paused":ted.paused})

@app.route("/api/stop", methods=["POST"])
def api_stop(): ted.stop_flag=True; return jsonify({"ok":True})

@app.route("/api/inject", methods=["POST"])
def api_inject():
    d=request.json or {}; m=d.get("message","").strip()
    if m: ted.inject_queue.append(m); return jsonify({"ok":True})
    return jsonify({"ok":False})

@app.route("/api/status")
def api_status():
    return jsonify({"status":ted.status,"turn":ted.turn,"model":ted.model,"total_tokens":ted.total_tokens,"max_turns":ted.max_turns,"serial":ted.serial,"sandbox_id":ted.sandbox_id,"started_at":ted.started_at,"commands_run":len(ted.commands_run),"cost_estimate":round(ted.cost_estimate,6),"danger_mode":ted.danger_mode,"diary":ted.diary,"memory":ted.memory,"preset_name":ted.preset_name})

@app.route("/api/logs")
def api_logs():
    since=int(request.args.get("since",0))
    return jsonify({"status":ted.status,"turn":ted.turn,"total_tokens":ted.total_tokens,"logs":ted.logs[since:],"total_log_count":len(ted.logs),"max_turns":ted.max_turns,"serial":ted.serial,"cost_estimate":round(ted.cost_estimate,6),"action_count":sum(1 for l in ted.logs if l["type"]=="action"),"error_count":sum(1 for l in ted.logs if l["type"]=="error"),"thought_count":sum(1 for l in ted.logs if l["type"]=="thought")})

@app.route("/api/export")
def api_export():
    md=f"# TED-{ted.serial} Session Report\n\n**Model:** {ted.model}  \n**Preset:** {ted.preset_name}  \n**Started:** {ted.started_at}  \n**Cycles:** {ted.turn}/{ted.max_turns}  \n**Tokens:** {ted.total_tokens}  \n**Cost:** ${ted.cost_estimate:.4f}  \n\n---\n\n"
    for e in ted.logs:
        t=e["type"]
        if t=="system": md+=f"*{e['content']}*\n\n"
        elif t=="thought": md+=f"### 💭 Thought (Cycle {e['turn']})\n{e['content']}\n\n"
        elif t=="action":
            lang=e.get("meta",{}).get("language","bash")
            md+=f"### ⚡ Command (Cycle {e['turn']}) [{lang}]\n```{lang}\n{e['content']}\n```\n\n"
        elif t=="result": md+=f"```\n{e['content']}\n```\n\n"
        elif t=="error": md+=f"**❌ Error:** `{e['content']}`\n\n"
    if ted.diary: md+=f"\n---\n\n## 📓 TED's Diary\n\n{ted.diary}\n"
    return jsonify({"markdown":md})

@app.route("/api/session")
def api_session():
    return jsonify({"serial":ted.serial,"model":ted.model,"preset_name":ted.preset_name,"started_at":ted.started_at,"turn":ted.turn,"max_turns":ted.max_turns,"total_tokens":ted.total_tokens,"cost_estimate":round(ted.cost_estimate,6),"danger_mode":ted.danger_mode,"status":ted.status,"commands_run":len(ted.commands_run),"diary":ted.diary,"memory":ted.memory,"logs":ted.logs})

@app.route("/api/files")
def api_files():
    if not ted.sandbox: return jsonify({"files":[],"error":"No sandbox"})
    try:
        r=ted.sandbox.commands.run("find /home /tmp -type f 2>/dev/null | head -200",timeout=10)
        files=[f for f in (r.stdout or "").strip().split("\n") if f]
        return jsonify({"files":files})
    except Exception as e: return jsonify({"files":[],"error":str(e)})

@app.route("/api/files/read")
def api_files_read():
    path=request.args.get("path","")
    if not ted.sandbox or not path: return jsonify({"content":"","error":"No sandbox/path"})
    try:
        r=ted.sandbox.commands.run(f"head -500 {path} 2>&1",timeout=10)
        return jsonify({"path":path,"content":r.stdout or "(empty)"})
    except Exception as e: return jsonify({"content":"","error":str(e)})

@app.route("/api/files/snapshot")
def api_files_snapshot():
    if not ted.sandbox: return jsonify({"error":"No sandbox"})
    try:
        r=ted.sandbox.commands.run("cd /home && tar czf /tmp/snap.tar.gz . 2>/dev/null && base64 /tmp/snap.tar.gz",timeout=30)
        return jsonify({"data":r.stdout or "","filename":f"ted-{ted.serial}-snapshot.tar.gz"})
    except Exception as e: return jsonify({"error":str(e)})

if __name__=="__main__":
    print("\n  TED — Terminal Enabled Daemon v4.0\n")
    if os.environ.get("OPENROUTER_API_KEY"): print("  ✅ OPENROUTER_API_KEY")
    if os.environ.get("E2B_API_KEY"): print("  ✅ E2B_API_KEY")
    print("  Keys can also be set via Settings UI.\n  🌐 http://localhost:5000\n")
    app.run(host="0.0.0.0",port=5000,debug=False)