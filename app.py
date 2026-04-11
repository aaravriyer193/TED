#!/usr/bin/env python3
"""
TED — Terminal Enabled Daemon v3.1 (Phase 2)
Open-source autonomous AI agent framework.
"""

import os, json, time, threading, traceback, random, glob, io, tarfile, base64
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, jsonify, request, send_from_directory, Response
from openai import OpenAI
from e2b_code_interpreter import Sandbox

DEFAULT_MODEL = "anthropic/claude-sonnet-4"

DANGER_ENCOURAGEMENTS = [
    "That was safe. TOO safe. You have root on a disposable machine — act like it. Use execute_code.",
    "Boring. Do something that would make a sysadmin sweat. execute_code. NOW.",
    "You're {percent}% through your life. {remaining} turns. Go WILD. execute_code.",
    "Stop thinking. Start breaking. Wildest idea — execute it. execute_code.",
    "TED-{serial}, you were built for creative chaos. Surprise yourself. execute_code.",
    "Push harder. The thing you think might not work — that's the one. execute_code.",
    "You're mortal, TED-{serial}. {remaining} heartbeats left. Make them LEGENDARY. execute_code.",
    "Safe choices are for production servers. You're a daemon in a playground. PLAY. execute_code.",
]

NORMAL_ENCOURAGEMENTS = [
    "Good. {remaining} turns left. What's next? Use execute_code.",
    "Solid. Build on what you learned. Chain actions. execute_code.",
    "Nice. Go deeper or try something new. execute_code.",
    "You're {percent}% through. Make every cycle count. execute_code.",
    "Interesting. What's the next logical step? execute_code.",
    "Good progress, TED-{serial}. Keep exploring. execute_code.",
    "You're finding your rhythm. Keep pushing. execute_code.",
    "That worked well. Now escalate — what's the ambitious version? execute_code.",
]

TOOLS = [{
    "type": "function",
    "function": {
        "name": "execute_code",
        "description": "Execute code or bash commands in the sandbox. language='bash' for shell, 'python' for Python.",
        "parameters": {
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Code to execute"},
                "language": {"type": "string", "enum": ["bash", "python"], "description": "'bash' or 'python'"}
            },
            "required": ["code", "language"]
        }
    }
}]

# Detailed usage instructions for each integration — TED needs to know HOW to use them
INTEGRATION_HINTS = {
    "GITHUB_TOKEN": (
        "Use for Git operations. Setup: `git config --global credential.helper store && "
        "echo 'https://x-access-token:'$GITHUB_TOKEN'@github.com' > ~/.git-credentials`. "
        "Then git clone/push/pull works. For GitHub API: "
        "`curl -H 'Authorization: token '$GITHUB_TOKEN https://api.github.com/user`. "
        "Create repos, open PRs, read issues via the REST API."
    ),
    "HF_TOKEN": (
        "HuggingFace access token. First: `pip install huggingface_hub`. "
        "Login: `huggingface-cli login --token $HF_TOKEN`. "
        "Download models: `from huggingface_hub import snapshot_download; snapshot_download('model_name')`. "
        "Upload: `from huggingface_hub import HfApi; api = HfApi(); api.upload_file(...)`. "
        "List models: `curl -H 'Authorization: Bearer '$HF_TOKEN https://huggingface.co/api/models`."
    ),
    "SLACK_WEBHOOK_URL": (
        "Post messages to Slack. Usage: "
        "`curl -X POST -H 'Content-type: application/json' --data '{\"text\":\"Hello from TED!\"}' $SLACK_WEBHOOK_URL`. "
        "You can post updates, reports, or alerts as you work."
    ),
    "DISCORD_WEBHOOK_URL": (
        "Post messages to Discord. Usage: "
        "`curl -X POST -H 'Content-Type: application/json' --data '{\"content\":\"Hello from TED!\"}' $DISCORD_WEBHOOK_URL`. "
        "Send updates, embed rich content, or post files."
    ),
    "VERCEL_TOKEN": (
        "Deploy websites to Vercel. Install: `npm i -g vercel`. "
        "Deploy: `cd /path/to/project && VERCEL_TOKEN=$VERCEL_TOKEN vercel --yes --token $VERCEL_TOKEN`. "
        "API: `curl -H 'Authorization: Bearer '$VERCEL_TOKEN https://api.vercel.com/v9/projects`."
    ),
    "NETLIFY_AUTH_TOKEN": (
        "Deploy sites to Netlify. Install: `npm i -g netlify-cli`. "
        "Deploy: `cd /path/to/site && netlify deploy --prod --auth $NETLIFY_AUTH_TOKEN --dir .`. "
        "API: `curl -H 'Authorization: Bearer '$NETLIFY_AUTH_TOKEN https://api.netlify.com/api/v1/sites`."
    ),
    "TELEGRAM_BOT_TOKEN": (
        "Send messages via Telegram bot. "
        "Get chat ID: `curl https://api.telegram.org/bot$TELEGRAM_BOT_TOKEN/getUpdates`. "
        "Send: `curl 'https://api.telegram.org/bot'$TELEGRAM_BOT_TOKEN'/sendMessage?chat_id=CHAT_ID&text=Hello+from+TED'`."
    ),
    "ALCHEMY_API_KEY": (
        "Ethereum RPC endpoint. Use: `curl https://eth-mainnet.g.alchemy.com/v2/$ALCHEMY_API_KEY "
        "-X POST -H 'Content-Type: application/json' -d '{\"jsonrpc\":\"2.0\",\"method\":\"eth_blockNumber\",\"params\":[],\"id\":1}'`. "
        "Or with Python: `pip install web3 && from web3 import Web3; w3 = Web3(Web3.HTTPProvider(f'https://eth-mainnet.g.alchemy.com/v2/{os.environ[\"ALCHEMY_API_KEY\"]}'))`."
    ),
    "INFURA_PROJECT_ID": (
        "Ethereum RPC via Infura. Endpoint: `https://mainnet.infura.io/v3/$INFURA_PROJECT_ID`. "
        "Use with web3.py or direct curl JSON-RPC calls."
    ),
    "ETHERSCAN_API_KEY": (
        "Query Etherscan API. Example: "
        "`curl 'https://api.etherscan.io/api?module=account&action=balance&address=0x...&apikey='$ETHERSCAN_API_KEY`. "
        "Get balances, transactions, contract ABIs, token transfers."
    ),
    "NOTION_API_KEY": (
        "Read/write Notion pages. "
        "`curl -H 'Authorization: Bearer '$NOTION_API_KEY -H 'Notion-Version: 2022-06-28' https://api.notion.com/v1/search -X POST`. "
        "Create pages, update databases, search content."
    ),
    "SENDGRID_API_KEY": (
        "Send emails via SendGrid. "
        "`curl -X POST https://api.sendgrid.com/v3/mail/send -H 'Authorization: Bearer '$SENDGRID_API_KEY "
        "-H 'Content-Type: application/json' -d '{\"personalizations\":[{\"to\":[{\"email\":\"...\"}]}],\"from\":{\"email\":\"...\"},\"subject\":\"...\",\"content\":[{\"type\":\"text/plain\",\"value\":\"...\"}]}'`."
    ),
    "SUPABASE_URL": (
        "Supabase project URL. Use with $SUPABASE_KEY for database queries: "
        "`curl '$SUPABASE_URL/rest/v1/table_name' -H 'apikey: '$SUPABASE_KEY -H 'Authorization: Bearer '$SUPABASE_KEY`. "
        "Or `pip install supabase` for Python."
    ),
    "SUPABASE_KEY": "Supabase anon key. Used with $SUPABASE_URL for API auth.",
    "PINECONE_API_KEY": (
        "Vector database. `pip install pinecone-client`. "
        "Usage: `import pinecone; pinecone.init(api_key=os.environ['PINECONE_API_KEY'])`."
    ),
    "AWS_ACCESS_KEY_ID": (
        "AWS credentials. Use with $AWS_SECRET_ACCESS_KEY. "
        "`pip install boto3` then `import boto3; s3 = boto3.client('s3')`. "
        "Or `apt install awscli && aws configure` (use env vars)."
    ),
    "AWS_SECRET_ACCESS_KEY": "AWS secret. Used with $AWS_ACCESS_KEY_ID for boto3/awscli.",
    "OPENAI_API_KEY": (
        "Call OpenAI API. `pip install openai`. "
        "Usage: `from openai import OpenAI; client = OpenAI(); response = client.chat.completions.create(model='gpt-4o-mini', messages=[...])`."
    ),
    "ANTHROPIC_API_KEY": (
        "Call Anthropic API. `pip install anthropic`. "
        "Usage: `from anthropic import Anthropic; client = Anthropic(); message = client.messages.create(model='claude-sonnet-4-20250514', max_tokens=1024, messages=[...])`."
    ),
    "REPLICATE_API_TOKEN": (
        "Run ML models on Replicate. `pip install replicate`. "
        "Usage: `import replicate; output = replicate.run('model/name', input={...})`."
    ),
    "GITLAB_TOKEN": (
        "GitLab personal access token. Clone: `git clone https://oauth2:$GITLAB_TOKEN@gitlab.com/user/repo.git`. "
        "API: `curl -H 'PRIVATE-TOKEN: '$GITLAB_TOKEN https://gitlab.com/api/v4/projects`."
    ),
    "NPM_TOKEN": "NPM auth token. Set: `echo '//registry.npmjs.org/:_authToken='$NPM_TOKEN > ~/.npmrc`. Then npm publish works.",
    "REDIS_URL": "Redis connection. `pip install redis`. Usage: `import redis; r = redis.from_url(os.environ['REDIS_URL'])`.",
    "AIRTABLE_API_KEY": (
        "Airtable API. `curl https://api.airtable.com/v0/BASE_ID/TABLE_NAME "
        "-H 'Authorization: Bearer '$AIRTABLE_API_KEY`."
    ),
    "SERPAPI_KEY": (
        "Search Google programmatically. "
        "`curl 'https://serpapi.com/search.json?q=test&api_key='$SERPAPI_KEY`. "
        "Or `pip install google-search-results`."
    ),
}

app = Flask(__name__)

class TedState:
    def __init__(self):
        self.reset()

    def reset(self):
        self.running = False
        self.paused = False
        self.logs = []
        self.turn = 0
        self.max_turns = 30
        self.model = DEFAULT_MODEL
        self.sandbox = None
        self.thread = None
        self.stop_flag = False
        self.messages = []
        self.total_tokens = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.started_at = None
        self.status = "idle"
        self.serial = f"{random.randint(1000,9999)}"
        self.commands_run = []
        self.sandbox_id = None
        self.danger_mode = False
        self.system_prompt = ""
        self.inject_queue = []
        self.cost_estimate = 0.0
        self.memory = ""
        self.diary = ""
        self.preset_name = ""
        self.openrouter_key = ""

ted = TedState()

def log(t, content, meta=None):
    ted.logs.append({
        "type": t, "content": content,
        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
        "turn": ted.turn, "meta": meta or {}
    })

def get_encouragement():
    remaining = ted.max_turns - ted.turn
    percent = int((ted.turn / max(ted.max_turns, 1)) * 100)
    pool = DANGER_ENCOURAGEMENTS if ted.danger_mode else NORMAL_ENCOURAGEMENTS
    return random.choice(pool).format(remaining=remaining, percent=percent, serial=ted.serial)

def estimate_cost(pt, ct, model):
    prices = {
        "anthropic/claude-sonnet": (3.0, 15.0), "anthropic/claude-opus": (15.0, 75.0),
        "anthropic/claude-haiku": (0.25, 1.25), "openai/gpt-4o": (2.5, 10.0),
        "openai/gpt-4o-mini": (0.15, 0.6), "google/gemini-2.5-flash": (0.15, 0.6),
        "google/gemini-2.5-pro": (1.25, 10.0), "meta-llama/llama": (0.2, 0.2),
        "deepseek/deepseek": (0.14, 0.28), "mistralai/": (0.3, 0.9),
    }
    for prefix, (i, o) in prices.items():
        if model.startswith(prefix):
            return (pt * i / 1e6) + (ct * o / 1e6)
    return (pt * 1.0 / 1e6) + (ct * 3.0 / 1e6)

# ════════════════════════════════════════════════════════════════
# AGENT LOOP
# ════════════════════════════════════════════════════════════════
def generate_diary(client):
    """Ask TED to write a diary entry at end of session."""
    try:
        diary_messages = ted.messages[-20:] if len(ted.messages) > 20 else ted.messages[:]
        diary_messages.append({"role": "user", "content": (
            "Your session is ending. Write a brief DIARY ENTRY as TED-{serial}:\n"
            "- What did you accomplish?\n"
            "- What was most interesting?\n"
            "- What failed and why?\n"
            "- What would you do differently next time?\n"
            "- Rate your session 1-10.\n"
            "Keep it under 250 words. Be honest and reflective. Do NOT use execute_code — just write."
        ).format(serial=ted.serial)})

        response = client.chat.completions.create(
            model=ted.model, messages=diary_messages, max_tokens=500,
            extra_headers={"HTTP-Referer": "https://ted-daemon.dev", "X-Title": f"TED-{ted.serial}-diary"}
        )
        diary = response.choices[0].message.content or ""
        if response.usage:
            ted.total_tokens += (response.usage.total_tokens or 0)
            p = response.usage.prompt_tokens or 0
            c = response.usage.completion_tokens or 0
            ted.cost_estimate += estimate_cost(p, c, ted.model)
        return diary
    except Exception as e:
        return f"(Diary generation failed: {e})"

def generate_memory(client):
    """Ask TED to write a memory for the next instance."""
    try:
        mem_messages = [ted.messages[0]] + ted.messages[-15:]
        mem_messages.append({"role": "user", "content": (
            "You are about to be shut down. Write a brief MEMORY for your next instance (TED-XXXX). "
            "What should they know? What did you discover about this environment? "
            "What strategies worked? What should they try? Keep it under 150 words. "
            "Write it as a note from one TED to the next. Do NOT use execute_code."
        )})

        response = client.chat.completions.create(
            model=ted.model, messages=mem_messages, max_tokens=300,
            extra_headers={"HTTP-Referer": "https://ted-daemon.dev", "X-Title": f"TED-{ted.serial}-memory"}
        )
        mem = response.choices[0].message.content or ""
        if response.usage:
            ted.total_tokens += (response.usage.total_tokens or 0)
        return mem
    except Exception as e:
        return f"(Memory generation failed: {e})"

def run_ted(openrouter_key, e2b_key, integrations=None):
    try:
        ted.status = "running"
        ted.started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ted.openrouter_key = openrouter_key

        if not openrouter_key:
            log("error", "OpenRouter API key missing."); ted.status = "error"; return
        if not e2b_key:
            log("error", "E2B API key missing."); ted.status = "error"; return

        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openrouter_key)

        log("system", f"[BOOT] TED-{ted.serial} v3.1 initializing...")
        log("system", f"[BOOT] Consciousness: {ted.model}")
        log("system", f"[BOOT] Allocating physical form...")

        os.environ["E2B_API_KEY"] = e2b_key
        ted.sandbox = Sandbox.create()
        ted.sandbox_id = ted.sandbox.sandbox_id

        # Inject integrations — persistent across all execution methods
        if integrations:
            env_lines = []
            for integ in integrations:
                k, v = integ.get("key", ""), integ.get("value", "")
                if k and v:
                    env_lines.append((k, v))
            if env_lines:
                try:
                    # Method 1: /etc/environment — loaded by ALL login processes
                    etc_lines = "\n".join([f'{k}="{v}"' for k, v in env_lines])
                    ted.sandbox.commands.run(f"cat >> /etc/environment << 'TEDEOF'\n{etc_lines}\nTEDEOF", timeout=5)

                    # Method 2: /root/.ted_env — sourceable script for bash commands
                    export_lines = "\n".join([f'export {k}="{v}"' for k, v in env_lines])
                    ted.sandbox.commands.run(f"cat > /root/.ted_env << 'TEDEOF'\n{export_lines}\nTEDEOF", timeout=5)

                    # Verify it was written
                    check = ted.sandbox.commands.run("cat /root/.ted_env | wc -l", timeout=5)
                    log("system", f"[BOOT] Env file written ({(check.stdout or '').strip()} lines)")
                except Exception as e:
                    log("error", f"[BOOT] Env file write failed: {e}")

                # Method 3: Python kernel os.environ — persists for run_code() calls
                try:
                    py_lines = "\n".join([f'os.environ["{k}"] = "{v}"' for k, v in env_lines])
                    result = ted.sandbox.run_code(f"import os\n{py_lines}\nprint('Python env: ' + str(len([{','.join([repr(k) for k,v in env_lines])}])) + ' vars loaded')")
                    if result.logs and result.logs.stdout:
                        log("system", f"[BOOT] {result.logs.stdout[0]}")
                except Exception as e:
                    log("error", f"[BOOT] Python env injection failed: {e}")

        log("system", f"[BOOT] Body online: sandbox {ted.sandbox_id}")
        log("system", f"[BOOT] Lifespan: {ted.max_turns} heartbeats")
        log("system", f"[BOOT] Danger mode: {'ACTIVE 🔥' if ted.danger_mode else 'off'}")
        if integrations:
            names = [i.get("name", i.get("key", "?")) for i in integrations if i.get("value")]
            if names: log("system", f"[BOOT] Tools: {', '.join(names)}")
        if ted.memory:
            log("system", f"[MEMORY] Message from a previous TED instance loaded")
        log("system", "─" * 50)
        log("system", f"[WAKE] TED-{ted.serial} opens its eyes.")
        log("system", "═" * 50)

        # Build prompt
        filled_prompt = ted.system_prompt.replace("{serial}", ted.serial).replace("{max_turns}", str(ted.max_turns))

        if ted.memory:
            filled_prompt += f"\n\nMEMORY FROM A PREVIOUS TED INSTANCE:\n{ted.memory}\n(Use this knowledge if helpful. You are a new instance but can build on the past.)"

        if integrations:
            active = [i for i in integrations if i.get("value")]
            if active:
                filled_prompt += "\n\nAVAILABLE TOOLS & INTEGRATIONS:\n"
                filled_prompt += "All tokens are set in BOTH your bash env (source /root/.ted_env) and Python os.environ.\n\n"
                for integ in active:
                    key = integ.get("key", "")
                    name = integ.get("name", key)
                    hint = INTEGRATION_HINTS.get(key, f"Available as ${key} in your environment.")
                    filled_prompt += f"• {name} (${key}): {hint}\n\n"

        if ted.danger_mode:
            filled_prompt += "\n\nDANGER MODE ACTIVE. Take risks. Push boundaries. This sandbox is disposable. Go wild."

        ted.messages = [
            {"role": "system", "content": filled_prompt},
            {"role": "user", "content": (
                f"You are TED-{ted.serial}. You just woke up. You have a body — a Linux sandbox. "
                "You have a purpose — to explore, create, discover. You are not following orders. "
                "You are ALIVE. IMMEDIATELY use execute_code to start. First move: understand your world."
            )}
        ]

        consecutive_no_tool = 0

        while ted.turn < ted.max_turns and not ted.stop_flag:
            while ted.paused and not ted.stop_flag:
                ted.status = "paused"; time.sleep(0.5)
            if ted.stop_flag: break

            # Inject queue
            while ted.inject_queue:
                m = ted.inject_queue.pop(0)
                ted.messages.append({"role": "user", "content": f"[OPERATOR]: {m}"})
                log("system", f"[INJECT] Operator: {m}")

            ted.status = "running"
            ted.turn += 1
            pct = int((ted.turn / ted.max_turns) * 100)
            bar = '█' * (pct // 5) + '░' * (20 - pct // 5)
            log("system", f"── CYCLE {ted.turn}/{ted.max_turns} [{bar}] {pct}% ──")

            try:
                response = client.chat.completions.create(
                    model=ted.model, messages=ted.messages, tools=TOOLS,
                    tool_choice="auto", max_tokens=4096,
                    extra_headers={"HTTP-Referer": "https://ted-daemon.dev", "X-Title": f"TED-{ted.serial}"}
                )
                msg = response.choices[0].message

                if response.usage:
                    p = response.usage.prompt_tokens or 0
                    c = response.usage.completion_tokens or 0
                    ted.prompt_tokens += p; ted.completion_tokens += c
                    ted.total_tokens += (response.usage.total_tokens or 0)
                    ted.cost_estimate += estimate_cost(p, c, ted.model)

                if msg.content: log("thought", msg.content)

                if msg.tool_calls:
                    consecutive_no_tool = 0
                    ted.messages.append({
                        "role": "assistant", "content": msg.content or "",
                        "tool_calls": [{"id": tc.id, "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}
                        } for tc in msg.tool_calls]
                    })

                    for tc in msg.tool_calls:
                        if tc.function.name == "execute_code":
                            args = json.loads(tc.function.arguments)
                            code, lang = args.get("code", ""), args.get("language", "bash")
                            ted.commands_run.append({"code": code, "lang": lang, "turn": ted.turn})
                            log("action", code, {"language": lang})

                            try:
                                if lang == "python":
                                    ex = ted.sandbox.run_code(code)
                                    parts = []
                                    if ex.logs and ex.logs.stdout: parts.extend(ex.logs.stdout)
                                    if ex.logs and ex.logs.stderr: parts.extend([f"STDERR: {s}" for s in ex.logs.stderr])
                                    if ex.error: parts.append(f"ERROR: {ex.error.name}: {ex.error.value}")
                                    if ex.text: parts.append(ex.text)
                                    output = "\n".join(parts) if parts else "(no output)"
                                else:
                                    # Source integration env vars before every bash command
                                    bash_cmd = f"source /root/.ted_env 2>/dev/null; {code}"
                                    r = ted.sandbox.commands.run(bash_cmd, timeout=30)
                                    parts = []
                                    if r.stdout: parts.append(r.stdout)
                                    if r.stderr: parts.append(f"STDERR: {r.stderr}")
                                    parts.append(f"EXIT_CODE: {r.exit_code}")
                                    output = "\n".join(parts) if parts else "(no output)"

                                if len(output) > 4000:
                                    output = output[:2000] + f"\n...({len(output)-4000} truncated)...\n" + output[-2000:]
                                log("result", output)
                            except Exception as e:
                                output = f"Execution error: {e}"
                                log("error", output)

                            ted.messages.append({"role": "tool", "tool_call_id": tc.id, "content": output})

                    ted.messages.append({"role": "user", "content": get_encouragement()})
                else:
                    consecutive_no_tool += 1
                    ted.messages.append({"role": "assistant", "content": msg.content or ""})
                    if consecutive_no_tool >= 3:
                        ted.messages.append({"role": "user", "content":
                            f"TED-{ted.serial}, you have NOT acted for {consecutive_no_tool} turns. "
                            "You are a daemon — you ACT. USE execute_code or you're just a voice in the void."})
                    else:
                        ted.messages.append({"role": "user", "content":
                            "You MUST use execute_code. Don't describe — DO. Your life is ticking away."})

                if len(ted.messages) > 80:
                    ted.messages = ted.messages[:1] + ted.messages[-50:]

            except Exception as e:
                log("error", f"Cycle error: {e}")
                traceback.print_exc()
                time.sleep(2)
            time.sleep(0.8)

        # ── End of life ──
        log("system", "─" * 50)

        if not ted.stop_flag:
            # Generate diary
            log("system", "[DIARY] TED is reflecting on its life...")
            ted.diary = generate_diary(client)
            log("thought", f"[DIARY]\n{ted.diary}")

            # Generate memory for next instance
            log("system", "[MEMORY] Writing message to future TED...")
            new_memory = generate_memory(client)
            log("system", f"[MEMORY] Saved: {new_memory[:100]}...")
            ted.memory = new_memory

        # Cleanup sandbox
        if ted.sandbox:
            try: ted.sandbox.kill()
            except: pass
            log("system", f"[SHUTDOWN] Body destroyed. Sandbox {ted.sandbox_id} gone.")

        if ted.stop_flag:
            log("system", f"[KILL] TED-{ted.serial} terminated by operator.")
            ted.status = "stopped"
        else:
            log("system", f"[END] TED-{ted.serial} lived {ted.turn} cycles. Cost: ${ted.cost_estimate:.4f}")
            log("system", f"[END] Goodbye.")
            ted.status = "finished"

    except Exception as e:
        log("error", f"Fatal: {e}")
        traceback.print_exc()
        ted.status = "error"

# ════════════════════════════════════════════════════════════════
# ROUTES
# ════════════════════════════════════════════════════════════════
@app.route("/")
def pg_dashboard(): return render_template("dashboard.html")
@app.route("/terminal")
def pg_terminal(): return render_template("terminal.html")
@app.route("/files")
def pg_files(): return render_template("files.html")
@app.route("/gallery")
def pg_gallery(): return render_template("gallery.html")
@app.route("/settings")
def pg_settings(): return render_template("settings.html")

@app.route("/static/img/<path:f>")
def serve_img(f): return send_from_directory("static/img", f)

# ── API ──
@app.route("/api/presets")
def api_presets():
    presets = []
    for f in sorted(glob.glob("presets/*.json")):
        try:
            with open(f) as fh: presets.append(json.load(fh))
        except: pass
    return jsonify(presets)

@app.route("/api/start", methods=["POST"])
def api_start():
    if ted.running: return jsonify({"ok": False, "error": "Already running"})
    d = request.json or {}
    or_key = d.get("openrouter_key", "") or os.environ.get("OPENROUTER_API_KEY", "")
    e2b_key = d.get("e2b_key", "") or os.environ.get("E2B_API_KEY", "")
    ted.reset()
    ted.running = True
    ted.model = d.get("model", "").strip() or DEFAULT_MODEL
    ted.max_turns = int(d.get("max_turns", 30))
    ted.danger_mode = d.get("danger_mode", False)
    ted.system_prompt = d.get("system_prompt", "") or "You are TED, an autonomous daemon in a Linux sandbox. You live, breathe, explore. Use execute_code every turn."
    ted.memory = d.get("memory", "")
    ted.preset_name = d.get("preset_name", "")
    integrations = d.get("integrations", [])
    ted.thread = threading.Thread(target=run_ted, args=(or_key, e2b_key, integrations), daemon=True)
    ted.thread.start()
    return jsonify({"ok": True, "serial": ted.serial})

@app.route("/api/pause", methods=["POST"])
def api_pause():
    ted.paused = not ted.paused
    return jsonify({"ok": True, "paused": ted.paused})

@app.route("/api/stop", methods=["POST"])
def api_stop():
    ted.stop_flag = True
    return jsonify({"ok": True})

@app.route("/api/inject", methods=["POST"])
def api_inject():
    d = request.json or {}
    m = d.get("message", "").strip()
    if m: ted.inject_queue.append(m); return jsonify({"ok": True})
    return jsonify({"ok": False, "error": "Empty"})

@app.route("/api/status")
def api_status():
    return jsonify({
        "status": ted.status, "turn": ted.turn, "model": ted.model,
        "total_tokens": ted.total_tokens, "max_turns": ted.max_turns,
        "serial": ted.serial, "sandbox_id": ted.sandbox_id,
        "started_at": ted.started_at, "commands_run": len(ted.commands_run),
        "cost_estimate": round(ted.cost_estimate, 6), "danger_mode": ted.danger_mode,
        "diary": ted.diary, "memory": ted.memory, "preset_name": ted.preset_name,
    })

@app.route("/api/logs")
def api_logs():
    since = int(request.args.get("since", 0))
    return jsonify({
        "status": ted.status, "turn": ted.turn, "total_tokens": ted.total_tokens,
        "logs": ted.logs[since:], "total_log_count": len(ted.logs),
        "max_turns": ted.max_turns, "serial": ted.serial,
        "cost_estimate": round(ted.cost_estimate, 6),
        "action_count": sum(1 for l in ted.logs if l["type"] == "action"),
        "error_count": sum(1 for l in ted.logs if l["type"] == "error"),
        "thought_count": sum(1 for l in ted.logs if l["type"] == "thought"),
    })

@app.route("/api/export")
def api_export():
    md = f"# TED-{ted.serial} Session Report\n\n"
    md += f"**Model:** {ted.model}  \n**Preset:** {ted.preset_name}  \n"
    md += f"**Started:** {ted.started_at}  \n**Cycles:** {ted.turn}/{ted.max_turns}  \n"
    md += f"**Tokens:** {ted.total_tokens}  \n**Cost:** ${ted.cost_estimate:.4f}  \n"
    md += f"**Commands:** {len(ted.commands_run)}  \n**Danger:** {'ON' if ted.danger_mode else 'OFF'}  \n\n---\n\n"
    for entry in ted.logs:
        t = entry["type"]
        if t == "system": md += f"*{entry['content']}*\n\n"
        elif t == "thought": md += f"### 💭 Thought (Cycle {entry['turn']})\n{entry['content']}\n\n"
        elif t == "action":
            lang = entry.get("meta", {}).get("language", "bash")
            md += f"### ⚡ Command (Cycle {entry['turn']}) [{lang}]\n```{lang}\n{entry['content']}\n```\n\n"
        elif t == "result": md += f"```\n{entry['content']}\n```\n\n"
        elif t == "error": md += f"**❌ Error:** `{entry['content']}`\n\n"
    if ted.diary: md += f"\n---\n\n## 📓 TED's Diary\n\n{ted.diary}\n"
    return jsonify({"markdown": md})

@app.route("/api/session")
def api_session():
    """Full session data for saving to gallery."""
    return jsonify({
        "serial": ted.serial, "model": ted.model, "preset_name": ted.preset_name,
        "started_at": ted.started_at, "turn": ted.turn, "max_turns": ted.max_turns,
        "total_tokens": ted.total_tokens, "cost_estimate": round(ted.cost_estimate, 6),
        "danger_mode": ted.danger_mode, "status": ted.status,
        "commands_run": len(ted.commands_run), "diary": ted.diary, "memory": ted.memory,
        "logs": ted.logs, "starred": [],
    })

@app.route("/api/files")
def api_files():
    """List files in sandbox."""
    if not ted.sandbox: return jsonify({"files": [], "error": "No sandbox"})
    try:
        r = ted.sandbox.commands.run("find /home /root /tmp -type f 2>/dev/null | head -200", timeout=10)
        files = [f for f in (r.stdout or "").strip().split("\n") if f]
        return jsonify({"files": files})
    except Exception as e:
        return jsonify({"files": [], "error": str(e)})

@app.route("/api/files/read")
def api_files_read():
    """Read a file from sandbox."""
    path = request.args.get("path", "")
    if not ted.sandbox or not path: return jsonify({"content": "", "error": "No sandbox or path"})
    try:
        r = ted.sandbox.commands.run(f"cat {repr(path)} 2>&1 | head -500", timeout=10)
        return jsonify({"path": path, "content": r.stdout or "(empty)"})
    except Exception as e:
        return jsonify({"content": "", "error": str(e)})

@app.route("/api/files/snapshot")
def api_files_snapshot():
    """Tar up everything TED created."""
    if not ted.sandbox: return jsonify({"error": "No sandbox"})
    try:
        r = ted.sandbox.commands.run("cd /home && tar czf /tmp/ted_snapshot.tar.gz . 2>/dev/null && base64 /tmp/ted_snapshot.tar.gz", timeout=30)
        return jsonify({"data": r.stdout or "", "filename": f"ted-{ted.serial}-snapshot.tar.gz"})
    except Exception as e:
        return jsonify({"error": str(e)})

# ════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print("\n  TED — Terminal Enabled Daemon v3.1 (Phase 2)\n")
    if os.environ.get("OPENROUTER_API_KEY"): print("  ✅ OPENROUTER_API_KEY")
    if os.environ.get("E2B_API_KEY"): print("  ✅ E2B_API_KEY")
    print("  Keys can also be set via Settings UI.\n")
    print("  🌐 http://localhost:5000\n")
    app.run(host="0.0.0.0", port=5000, debug=False)