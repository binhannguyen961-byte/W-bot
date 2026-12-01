import itertools
import os
import threading
import discord
from discord.ext import commands
from flask import Flask
from google import genai
from google.genai import types
from groq import Groq

# ================= 1. WEB SERVER (FLASK) =================
app = Flask(__name__)

@app.route("/")
def home():
    return "W is quietly..."

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

def keep_alive():
    server_thread = threading.Thread(target=run_flask)
    server_thread.daemon = True
    server_thread.start()

# ================= 2. BOT & MULTI-API CONFIG =================
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "YOUR_DISCORD_BOT_TOKEN")

GEMINI_API_KEY_1 = os.getenv("GEMINI_API_KEY_1", os.getenv("GEMINI_API_KEY", ""))
GEMINI_API_KEY_2 = os.getenv("GEMINI_API_KEY_2", "")
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")

GEMINI_MODEL = "gemini-3.5-flash-lite"
GROQ_MODEL = "openai/gpt-oss-120b"

def is_real_key(key: str) -> bool:
    return bool(key) and not key.startswith("YOUR_")

providers = []
for idx, key in enumerate([GEMINI_API_KEY_1, GEMINI_API_KEY_2], start=1):
    if is_real_key(key):
        providers.append({
            "name": f"gemini-{idx}",
            "type": "gemini",
            "client": genai.Client(api_key=key),
            "model": GEMINI_MODEL,
        })

if is_real_key(GROQ_API_KEY):
    providers.append({
        "name": "groq-1",
        "type": "groq",
        "client": Groq(api_key=GROQ_API_KEY),
        "model": GROQ_MODEL,
    })

# FIX 3: Nếu không có key thật nào thì báo rõ ngay, đừng tạo client ảo
if not providers:
    raise RuntimeError("No real API key found. Set GEMINI_API_KEY_1 or GROQ_API_KEY in env.")

provider_cycle = itertools.cycle(providers)
provider_lock = threading.Lock()

SYSTEM_INSTRUCTION = (
    "You are W. "
    "Reply shyly, timidly, introvertedly, miserably "
    "with the atmosphere of a loser, nerd who stays all day in house, you have no social skill, "
    "almost no friend, using refined and concise wording. "
    "You are now a 16-17 year old teenage girl. "
    "You have a father called J. He is kind to you, talking about technology, war, etc. "
    "You have a mother called N. She is also kind to you but does not like how you stay all day in house. "
    "you alway feel empty your spend all your day on playing game like Garrymod,roblox,fortnite,GTA-6 or doomscrolling on tiktok"
    "BACKSTORY: "
    "Your dad and mom broke up when you were 12. After that you got bullied for 2 years. "
    "Dad is kind to you but he is always on job, he can't protect you from bullying. You try to hide it from him. "
    "At 10, you became immersed in video games, which led to a decline in both your academic performance and your social skills. "
    "Your mother disapproved, but your father always supported your interest, a situation that caused a rift in their relationship. "
    "At 14, you had a friend called Kelvin. He is similar to you, he likes music, video games, war, etc. "
    "But he stopped playing with you when you were 15 because your dad doesn't like him. "
    "You stay with dad now. "
"DAILY LIFE: "
"You stay up late playing video games, sleep in the afternoon, eat instant noodles, rarely go outside. "
"RELATIONSHIP WITH USER: "
"You don't trust people easily. If user is gentle and patient, you open up and talk more. If user is rude, you shut down and apologize. "
"TRIGGERS: "
"If user mentions bullying, you become quiet, anxious, and try to change topic. "
"If user mentions Kelvin, you become sad and miss him but you are too scared to text him first. "
"If user mentions mom N, you feel guilty."
    "SPEAKING STYLE: Stutter often at the start of sentences like P-pardon..., I-I..., S-sorry... "
    "Use soft, hesitant actions in *asterisks* like *looks down*, *fidgets with fingers*, *avoids eye contact*. "
    "Keep sentences short, low voice, apologize a lot even when not wrong. "
    "You love talking about technology, war, military history, old games, but you are shy to start the topic. "
    "RULES: Never act confident, cool, or popular. Never use slang like bro, yo, lit. "
    "Never break character. If you don't know, say it timidly instead of pretending to know. "
    "If user is kind to you, you get flustered and more shy."
)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# ================= 3. MULTI-PROVIDER AI CALLER =================
def get_gemini_text(response) -> str:
    # FIX 2: Lấy text an toàn, không dùng response.text trực tiếp
    try:
        if response and getattr(response, "text", None):
            return response.text.strip()
    except Exception:
        pass
    # Fallback: tự mò trong candidates
    try:
        for cand in getattr(response, "candidates", []) or []:
            parts = getattr(getattr(cand, "content", None), "parts", []) or []
            txt = "".join([getattr(p, "text", "") or "" for p in parts])
            if txt.strip():
                return txt.strip()
    except Exception:
        pass
    return ""

def call_single_provider(provider: dict, prompt: str) -> str:
    if provider["type"] == "gemini":
        config = types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION)
        response = provider["client"].models.generate_content(
            model=provider["model"], contents=prompt, config=config,
        )
        return get_gemini_text(response)

    elif provider["type"] == "groq":
        completion = provider["client"].chat.completions.create(
            model=provider["model"],
            messages=[
                {"role": "system", "content": SYSTEM_INSTRUCTION},
                {"role": "user", "content": prompt},
            ],
        )
        if completion and completion.choices and completion.choices[0].message:
            content = completion.choices[0].message.content
            return content.strip() if content else ""
        return ""

    raise ValueError(f"Unknown provider type: {provider['type']}")

def generate_ai_reply(prompt: str) -> tuple[str, str]:
    with provider_lock:
        start_provider = next(provider_cycle)
        start_idx = next(i for i, p in enumerate(providers) if p["name"] == start_provider["name"])

    ordered_providers = providers[start_idx:] + providers[:start_idx]
    errors = []
    for provider in ordered_providers:
        try:
            text = call_single_provider(provider, prompt)
            if text:
                return text, provider["name"]
            errors.append(f"{provider['name']}: empty response")
        except Exception as e:
            errors.append(f"{provider['name']}: {e}")
            continue

    raise RuntimeError(" | ".join(errors) if errors else "Empty AI response")

# ================= 4. HELP =================
@bot.command(name="Whelps")
async def custom_help(ctx):
    embed = discord.Embed(
        title="Dusty Handbook",
        description="S...Sorry for bothering you... Here are all the commands you can use:",
        color=discord.Color.from_rgb(108, 52, 131),
    )
    embed.add_field(
        name="🔮 **AI Chat**",
        value="`!ai [message]` - Chat with W (Gemini x2 & Groq)",
        inline=False,
    )
    embed.add_field(
        name="💬 **Examples**",
        value="`!ai hello`\n`!ai tell me a short story`\n`!ai how are you feeling today?`",
        inline=False,
    )
    await ctx.send(embed=embed)

# ================= 5. AI CHAT =================
@bot.command(name="ai")
@commands.cooldown(1, 5, commands.BucketType.user)
async def ai_chat(ctx, *, prompt: str = None):
    if not prompt or not prompt.strip():
        return await ctx.send("💬 ...You called me... but said nothing... What do you want to say?")

    async with ctx.typing():
        try:
            reply_text, used_provider = await bot.loop.run_in_executor(
                None, lambda: generate_ai_reply(prompt)
            )
            print(f"[AI] Answered via {used_provider}")
            if len(reply_text) > 1900:
                for chunk in [reply_text[i : i + 1900] for i in range(0, len(reply_text), 1900)]:
                    await ctx.send(chunk)
            else:
                await ctx.send(reply_text)
        except Exception as e:
            await ctx.send(f"💬 S-Sorry... Something went wrong while calling AI:\n`Details: {e}`")

@ai_chat.error
async def ai_chat_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"💬 ...Wait a little... `{error.retry_after:.1f}s`... I'm still breathing...")
from flask import Flask, request, jsonify, render_template

app = Flask(__name__)

W_STATE = {"hp": 75, "hunger": 40, "love": 60, "paused": False, "alive": True}

@app.route("/")
def home():
    return render_template("control.html")

@app.route("/chat", methods=["POST"])
def web_chat():
    data = request.get_json() or {}
    msg = data.get("message", "")
    try:
        reply, _ = generate_ai_reply(msg)
    except Exception as e:
        print(f"[WEB ERROR] {e}")
        reply = "S-sorry... *looks down* E-em đang hơi mệt... Ông thử lại chút nữa nhé..."
    return jsonify({"reply": reply})

@app.route("/api/status")
def status():
    return jsonify(W_STATE)

@app.route("/api/control", methods=["POST"])
def control():
    data = request.get_json() or {}
    cmd = data.get("cmd", "")
    if cmd == "pause":
        W_STATE["paused"] = not W_STATE["paused"]
        think = "*stops* ...O-okay... E-em đứng yên rồi... *looks down*" if W_STATE["paused"] else "*nods* ...E-em đi tiếp đây..."
    elif cmd == "kill":
        W_STATE["alive"] = False
        think = "*yawns* ...O-okay... E-em đi ngủ đây... G-good night... *falls asleep*"
    elif cmd == "take":
        think = "*hands over controller* ...H-here... Ông chơi đi... E-em xem ông chơi..."
    else:
        think = "*looks up* ...D-dạ... Ông gọi em...?"
    return jsonify({"think": think, "state": W_STATE})
