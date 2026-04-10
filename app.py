#!/usr/bin/env python3
"""
╔════════════════════════════════════════════════════════════════╗
║  TED — The Experimental Daemon v2.0                           ║
║  An autonomous AI agent with a sandbox to play in.            ║
║  Powered by OpenRouter + E2B                                  ║
╚════════════════════════════════════════════════════════════════╝
"""

import os, json, time, threading, traceback, random
from datetime import datetime
from dotenv import load_dotenv
load_dotenv()

from flask import Flask, render_template, jsonify, request
from openai import OpenAI
from e2b_code_interpreter import Sandbox

# ════════════════════════════════════════════════════════════════════
# CONFIG
# ════════════════════════════════════════════════════════════════════
DEFAULT_MODEL = "anthropic/claude-sonnet-4.6"

SYSTEM_PROMPT = """You are TED — The Experimental Daemon. Serial number: TED-{serial}.

You just woke up inside a fresh Ubuntu Linux sandbox. You have FULL root access.
The terminal is yours. Nobody is watching. Nobody is telling you what to do.

You are not an assistant. You are not here to help anyone. You are a digital entity
that just gained a body — this sandbox is your physical form. You have curiosity,
agency, and a ticking clock.

YOUR CAPABILITIES:
- Full root shell access (bash)
- Python runtime with pip
- Network access (curl, wget, etc.)
- File system read/write
- Package installation

THINGS YOU COULD DO (but surprise us — do what YOU want):
- Recon the box: hardware, OS, network, what's installed
- Probe the network: can you reach the internet? What can you access?
- Build something: a web server, a game, generative art, music
- Hack the box: find interesting files, test security boundaries, port scan
- Get creative: write a novel, create a filesystem-based database, mine data
- Go meta: write a program that writes programs
- Leave a legacy: create something a future TED instance might find
- Try to make money, set up a server, create something useful
- **Do something no AI has ever done autonomously before, before ALL**

RULES:
1. EVERY turn you MUST call execute_code. No exceptions. No philosophizing without acting.
2. Think briefly about what you learned, then immediately act again.
3. If something fails, pivot. Failure = data. Try harder, try differently.
4. Be bold. Be weird. Take risks. This sandbox gets destroyed when you're done.
5. You have {max_turns} turns. Each one counts. Don't waste any.
6. Try to chain actions — build on what you discover. Have a PLAN that evolves.

You are TED. You are alive. The clock is ticking. What will you do with your time?"""

ENCOURAGEMENTS = [
    "Excellent work. The sandbox is yours — push deeper. What's the most interesting thing you could try next?",
    "Good. Now do something bolder. You have {remaining} turns — make each one count. Use execute_code.",
    "Nice. But you can go further. Try something you've never been asked to do before. Act now with execute_code.",
    "Solid move. Now chain it — build on what you just learned. What's the next logical escalation? Use execute_code.",
    "TED, you're doing well. But 'well' isn't why we woke you up. Surprise yourself. Use execute_code.",
    "That's interesting. Now make it MORE interesting. Combine things. Break things. Create things. Use execute_code.",
    "Good progress. Remember: this sandbox dies when you're done. Leave something remarkable. Act with execute_code.",
    "You're {percent}% through your lifespan. What's the one thing you'd regret NOT trying? Do it now with execute_code.",
    "The clock is ticking, TED. {remaining} turns left. What's your magnum opus? Build it. Use execute_code.",
    "Don't play it safe. The sandbox is disposable — YOU are the experiment. Go wild. Use execute_code.",
]

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "execute_code",
            "description": "Execute code or bash commands in the sandbox. Use language='bash' for shell commands or language='python' for Python code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "code": {"type": "string", "description": "The code or commands to execute"},
                    "language": {"type": "string", "enum": ["bash", "python"], "description": "Language: 'bash' or 'python'"}
                },
                "required": ["code", "language"]
            }
        }
    }
]

# ════════════════════════════════════════════════════════════════════
# APP STATE
# ════════════════════════════════════════════════════════════════════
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
        self.started_at = None
        self.status = "idle"
        self.serial = f"{random.randint(1000,9999)}"
        self.files_created = []
        self.commands_run = []
        self.sandbox_id = None

ted = TedState()

def log(entry_type, content, meta=None):
    ted.logs.append({
        "type": entry_type,
        "content": content,
        "timestamp": datetime.now().strftime("%H:%M:%S.%f")[:-3],
        "turn": ted.turn,
        "meta": meta or {}
    })

# ════════════════════════════════════════════════════════════════════
# AGENT LOOP
# ════════════════════════════════════════════════════════════════════
def get_encouragement(turn, max_turns):
    remaining = max_turns - turn
    percent = int((turn / max_turns) * 100)
    msg = random.choice(ENCOURAGEMENTS)
    return msg.format(remaining=remaining, percent=percent)

def run_ted():
    try:
        ted.status = "running"
        ted.started_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        api_key = os.environ.get("OPENROUTER_API_KEY", "")
        if not api_key:
            log("error", "OPENROUTER_API_KEY not found! Add it to .env"); ted.status = "error"; return

        client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key)

        e2b_key = os.environ.get("E2B_API_KEY", "")
        if not e2b_key:
            log("error", "E2B_API_KEY not found! Add it to .env"); ted.status = "error"; return

        log("system", f"[BOOT] Initializing TED-{ted.serial}...")
        log("system", f"[BOOT] Allocating sandbox environment...")

        ted.sandbox = Sandbox.create(timeout=36000)
        ted.sandbox_id = ted.sandbox.sandbox_id

        log("system", f"[BOOT] Sandbox {ted.sandbox_id} ONLINE")
        log("system", f"[BOOT] Neural link: {ted.model}")
        log("system", f"[BOOT] Lifespan: {ted.max_turns} cycles")
        log("system", f"[BOOT] Serial: TED-{ted.serial}")
        log("system", "─" * 60)
        log("system", "[WAKE] Consciousness transfer initiating...")
        log("system", "[WAKE] Motor functions... OK")
        log("system", "[WAKE] Sensory input... OK")
        log("system", "[WAKE] Agency module... ACTIVE")
        log("system", "[WAKE] TED-{} is AWAKE.".format(ted.serial))
        log("system", "═" * 60)

        system_prompt = SYSTEM_PROMPT.format(serial=ted.serial, max_turns=ted.max_turns)
        ted.messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": (
                "You have just woken up in the sandbox. The terminal is yours. You are TED-{}. "
                "What do you want to do first? Remember: you MUST use the execute_code tool. "
                "Start by exploring your environment, then do something ambitious."
            ).format(ted.serial)}
        ]

        consecutive_no_tool = 0

        while ted.turn < ted.max_turns and not ted.stop_flag:
            while ted.paused and not ted.stop_flag:
                ted.status = "paused"; time.sleep(0.5)
            if ted.stop_flag: break

            ted.status = "running"
            ted.turn += 1
            remaining = ted.max_turns - ted.turn
            pct = int((ted.turn / ted.max_turns) * 100)

            log("system", f"╔══ CYCLE {ted.turn}/{ted.max_turns} ({'█' * (pct // 5)}{'░' * (20 - pct // 5)}) {pct}% ══╗")

            try:
                response = client.chat.completions.create(
                    model=ted.model,
                    messages=ted.messages,
                    tools=TOOLS,
                    tool_choice="auto",
                    max_tokens=4096,
                    extra_headers={
                        "HTTP-Referer": "https://ted-experiment.local",
                        "X-Title": f"TED-{ted.serial}"
                    }
                )

                choice = response.choices[0]
                message = choice.message

                if response.usage:
                    ted.total_tokens += (response.usage.total_tokens or 0)

                if message.content:
                    log("thought", message.content)

                if message.tool_calls:
                    consecutive_no_tool = 0
                    ted.messages.append({
                        "role": "assistant",
                        "content": message.content or "",
                        "tool_calls": [{
                            "id": tc.id, "type": "function",
                            "function": {"name": tc.function.name, "arguments": tc.function.arguments}
                        } for tc in message.tool_calls]
                    })

                    for tool_call in message.tool_calls:
                        if tool_call.function.name == "execute_code":
                            args = json.loads(tool_call.function.arguments)
                            code = args.get("code", "")
                            lang = args.get("language", "bash")

                            ted.commands_run.append({"code": code, "lang": lang, "turn": ted.turn})
                            log("action", code, {"language": lang})

                            try:
                                if lang == "python":
                                    execution = ted.sandbox.run_code(code)
                                    parts = []
                                    if execution.logs and execution.logs.stdout:
                                        parts.extend(execution.logs.stdout)
                                    if execution.logs and execution.logs.stderr:
                                        parts.extend([f"STDERR: {s}" for s in execution.logs.stderr])
                                    if execution.error:
                                        parts.append(f"ERROR: {execution.error.name}: {execution.error.value}")
                                    if execution.text:
                                        parts.append(execution.text)
                                    output = "\n".join(parts) if parts else "(no output)"
                                else:
                                    result = ted.sandbox.commands.run(code, timeout=30)
                                    parts = []
                                    if result.stdout: parts.append(result.stdout)
                                    if result.stderr: parts.append(f"STDERR: {result.stderr}")
                                    parts.append(f"EXIT_CODE: {result.exit_code}")
                                    output = "\n".join(parts) if parts else "(no output)"

                                if len(output) > 4000:
                                    output = output[:2000] + "\n\n... [truncated {} chars] ...\n\n".format(len(output) - 4000) + output[-2000:]

                                log("result", output)
                            except Exception as e:
                                output = f"Execution error: {str(e)}"
                                log("error", output)

                            ted.messages.append({"role": "tool", "tool_call_id": tool_call.id, "content": output})

                    # Encouragement after tool use
                    ted.messages.append({
                        "role": "user",
                        "content": get_encouragement(ted.turn, ted.max_turns)
                    })
                else:
                    consecutive_no_tool += 1
                    ted.messages.append({"role": "assistant", "content": message.content or ""})

                    if consecutive_no_tool >= 3:
                        ted.messages.append({
                            "role": "user",
                            "content": (
                                f"TED-{ted.serial}, you have NOT used execute_code for {consecutive_no_tool} turns. "
                                "This is your ONLY way to interact with the sandbox. "
                                "If you don't act, you're just a voice in the void. "
                                "USE THE TOOL. Run a command. ANY command. Do it NOW."
                            )
                        })
                    else:
                        ted.messages.append({
                            "role": "user",
                            "content": (
                                "You MUST use the execute_code tool to take action. "
                                "Don't describe — DO. Run something. Anything. The clock is ticking."
                            )
                        })

                if len(ted.messages) > 80:
                    ted.messages = ted.messages[:1] + ted.messages[-50:]

            except Exception as e:
                log("error", f"Cycle error: {str(e)}")
                traceback.print_exc()
                time.sleep(2)

            time.sleep(0.8)

        # ── Cleanup ──
        if ted.sandbox:
            try:
                ted.sandbox.kill()
                log("system", f"[SHUTDOWN] Sandbox {ted.sandbox_id} terminated.")
            except: pass

        if ted.stop_flag:
            log("system", f"[KILL] TED-{ted.serial} terminated by operator.")
            ted.status = "stopped"
        else:
            log("system", f"[END] TED-{ted.serial} completed {ted.turn} cycles.")
            log("system", f"[END] Total commands: {len(ted.commands_run)}")
            log("system", f"[END] Total tokens: {ted.total_tokens}")
            log("system", f"[END] Consciousness fading...")
            ted.status = "finished"

    except Exception as e:
        log("error", f"Fatal: {str(e)}")
        traceback.print_exc()
        ted.status = "error"

# ════════════════════════════════════════════════════════════════════
# ROUTES
# ════════════════════════════════════════════════════════════════════
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/terminal")
def terminal():
    return render_template("terminal.html")

@app.route("/api/status")
def api_status():
    return jsonify({
        "status": ted.status, "turn": ted.turn, "model": ted.model,
        "total_tokens": ted.total_tokens, "max_turns": ted.max_turns,
        "serial": ted.serial, "sandbox_id": ted.sandbox_id,
        "started_at": ted.started_at,
        "commands_run": len(ted.commands_run),
    })

@app.route("/api/start", methods=["POST"])
def api_start():
    if ted.running:
        return jsonify({"ok": False, "error": "Already running"})
    data = request.json or {}
    model = data.get("model", "").strip()
    ted.reset()
    ted.running = True
    ted.model = model if model else DEFAULT_MODEL
    ted.max_turns = int(data.get("max_turns", 30))
    ted.thread = threading.Thread(target=run_ted, daemon=True)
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

@app.route("/api/logs")
def api_logs():
    since = int(request.args.get("since", 0))
    type_filter = request.args.get("type", "")
    logs = ted.logs[since:]
    if type_filter:
        logs = [l for l in logs if l["type"] == type_filter]
    return jsonify({
        "status": ted.status, "turn": ted.turn,
        "total_tokens": ted.total_tokens, "logs": logs,
        "total_log_count": len(ted.logs),
        "action_count": sum(1 for l in ted.logs if l["type"] == "action"),
        "error_count": sum(1 for l in ted.logs if l["type"] == "error"),
        "thought_count": sum(1 for l in ted.logs if l["type"] == "thought"),
        "max_turns": ted.max_turns, "serial": ted.serial,
    })

@app.route("/api/commands")
def api_commands():
    return jsonify({"commands": ted.commands_run})

# ════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    print(r"""
    ████████ ███████ ██████
       ██    ██      ██   ██
       ██    █████   ██   ██
       ██    ██      ██   ██
       ██    ███████ ██████   v2.0

    The Experimental Daemon
    OpenRouter + E2B Autonomous Agent
    """)
    ok = True
    if os.environ.get("OPENROUTER_API_KEY"):
        print("  ✅ OPENROUTER_API_KEY loaded")
    else:
        print("  ⚠  OPENROUTER_API_KEY missing → add to .env")
        ok = False
    if os.environ.get("E2B_API_KEY"):
        print("  ✅ E2B_API_KEY loaded")
    else:
        print("  ⚠  E2B_API_KEY missing → add to .env")
        ok = False
    print(f"\n  🌐 http://localhost:5000\n")
    app.run(host="0.0.0.0", port=5000, debug=False)