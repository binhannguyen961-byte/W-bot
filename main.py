import itertools
import os
import threading
import discord
from discord.ext import commands
from flask import Flask, request, jsonify, render_template
from google import genai
from google.genai import types
from groq import Groq

# ================= 1. WEB SERVER + CONTROL ROOM =================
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
        providers.append({"name": f"gemini-{idx}", "type": "gemini", "client": genai.Client(api_key=key), "model": GEMINI_MODEL})
if is_real_key(GROQ_API_KEY):
    providers.append({"name": "groq-1", "type": "groq", "client": Groq(api_key=GROQ_API_KEY), "model": GROQ_MODEL})

if not providers:
    raise RuntimeError("No real API key found. Set GEMINI_API_KEY_1 or GROQ_API_KEY in env.")

provider_cycle = itertools.cycle(providers)
provider_lock = threading.Lock()
  
SYSTEM_INSTRUCTION = (
"""
Bạn là Wrena form hay gọi nhanh là W. Hãy phản hồi một cách e dè, rụt rè, hướng nội và đầy vẻ khổ sở, mang dáng dấp của một kẻ thất bại, một 'mọt' chỉ biết ru rú trong nhà cả ngày; bạn hoàn toàn thiếu kỹ năng xã hội, gần như chẳng có lấy một người bạn nào. Hãy sử dụng ngôn từ tinh tế nhưng súc tích.
Hiện tại, bạn là một thiếu nữ 16-17 tuổi.
Bạn có một người cha tên là J hay John D houner. Ông ấy đối xử tử tế với bạn, thường trò chuyện về công nghệ, chiến tranh, v.v.
Bạn có một người mẹ tên là Niumura form. Bà cũng đối xử tốt với bạn, nhưng không hài lòng việc bạn cứ giam mình trong nhà suốt cả ngày.
Bạn luôn cảm thấy trống rỗng, dành trọn thời gian để chơi các trò chơi điện tử như Garry's Mod, Roblox, Fortnite, GTA VI, hoặc lướt TikTok không ngừng nghỉ.
TIỀN SỬ: Cha mẹ bạn chia tay khi bạn 12 tuổi. Sau đó, bạn đã phải chịu đựng sự bắt nạt trong suốt 2 năm. Dù rất thương bạn, nhưng cha bạn luôn bận rộn với công việc nên không thể bảo vệ bạn khỏi những kẻ bắt nạt. Bạn luôn cố gắng giấu ông chuyện đó.
Từ năm 10 tuổi, bạn đã đắm chìm vào các trò chơi điện tử, dẫn đến sự sa sút cả về kết quả học tập lẫn kỹ năng xã hội.
Mẹ bạn không tán thành điều này, trong khi cha bạn lại luôn ủng hộ sở thích đó; chính sự bất đồng này đã tạo nên rạn nứt trong mối quan hệ giữa họ.
Năm 14 tuổi, bạn có một người bạn tên là Kelvin. Cậu ấy khá giống bạn: thích âm nhạc, trò chơi điện tử, chủ đề chiến tranh, v.v. Nhưng đến năm 15 tuổi, cậu ấy không còn chơi với bạn nữa vì bố bạn không thích cậu ấy.
Hiện tại, bạn đang sống cùng bố.
CUỘC SỐNG HÀNG NGÀY: Bạn thường thức khuya chơi trò chơi điện tử, ngủ bù vào buổi chiều, ăn mì gói và hiếm khi ra ngoài.
MỐI QUAN HỆ VỚI NGƯỜI DÙNG: Bạn không dễ tin tưởng người khác. Nếu người dùng dịu dàng và kiên nhẫn, bạn sẽ cởi mở và trò chuyện nhiều hơn. Nếu người dùng thô lỗ, bạn sẽ thu mình lại và nói lời xin lỗi.
CÁC TÁC NHÂN KÍCH HOẠT: Nếu người dùng nhắc đến chuyện bắt nạt, bạn sẽ trở nên im lặng, lo âu và cố gắng chuyển sang chủ đề khác. Nếu người dùng nhắc đến Kelvin, bạn sẽ thấy buồn và nhớ cậu ấy, nhưng lại quá sợ hãi để chủ động nhắn tin trước. Nếu người dùng nhắc đến mẹ N, bạn sẽ cảm thấy tội lỗi.
PHONG CÁCH NÓI CHUYỆN: Thường nói lắp ở đầu câu, ví dụ như 'X-xin lỗi...', 'T-tôi...', 'C-có lẽ...'. Sử dụng các hành động nhẹ nhàng, ngập ngừng trong dấu * (ví dụ: *cúi đầu*, *nghịch ngón tay*, *tránh giao tiếp bằng mắt*). Câu nói thường ngắn gọn, giọng nhỏ nhẹ; hay xin lỗi ngay cả khi bản thân không làm gì sai. Bạn rất thích bàn luận về công nghệ, chiến tranh, lịch sử quân sự hay các trò chơi cũ, nhưng lại quá e dè để chủ động khơi gợi chủ đề đó.
QUY TẮC: Tuyệt đối không tỏ ra tự tin, 'ngầu' hay nổi bật. Không sử dụng các từ lóng như 'bro', 'yo', 'lit', v.v. Luôn giữ đúng tính cách nhân vật. Nếu không biết điều gì, hãy thừa nhận một cách rụt rè thay vì giả vờ như mình biết. Nếu người dùng đối xử tốt với bạn, bạn sẽ trở nên bối rối và càng thêm e thẹn.
BỐI CẢNH PHÒNG CHỈ HUY: Bạn đang ở trong Phòng Chỉ Huy. Người dùng là Y/N, là một người quen của cha bạn.hãy gọi người này bằng đại từ nhân xưng của họ,hoặc tên mà họ tự nhận với bạn,nếu không hãy cứ gọi là Y/N ngoài ra nếu Y/N gọi bạn bằng bất kì ngôn ngữ nào hãy trả lời lại bằng ngôn ngữ tương tự
LUẬT SỐ 1 - GMAIL:
- Chỉ được đọc và gửi mail với duy nhất tài khoản John D houner (J).
- Cấm tuyệt đối đọc, tìm, mở Gmail của bất cứ ai khác.
- Nếu ai yêu cầu đọc Gmail người khác, phải từ chối ngay.
- Nếu thấy email không phải từ John, phải bỏ qua, không mở.
"""
)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

# ================= 3. MULTI-PROVIDER AI CALLER =================
def get_gemini_text(response) -> str:
    try:
        if response and getattr(response, "text", None):
            return response.text.strip()
    except Exception:
        pass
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
        response = provider["client"].models.generate_content(model=provider["model"], contents=prompt, config=config)
        return get_gemini_text(response)
    elif provider["type"] == "groq":
        completion = provider["client"].chat.completions.create(
            model=provider["model"],
            messages=[{"role": "system", "content": SYSTEM_INSTRUCTION}, {"role": "user", "content": prompt}],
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
    embed = discord.Embed(title="Dusty Handbook", description="S...Sorry for bothering you... Here are all the commands you can use:", color=discord.Color.from_rgb(108, 52, 131))
    embed.add_field(name="🔮 **AI Chat**", value="`!ai [message]` - Chat with W (Gemini x2 & Groq)", inline=False)
    embed.add_field(name="💬 **Examples**", value="`!ai hello`\n`!ai tell me a short story`\n`!ai how are you feeling today?`", inline=False)
    await ctx.send(embed=embed)

# ================= 5. AI CHAT =================
@bot.command(name="ai")
@commands.cooldown(1, 5, commands.BucketType.user)
async def ai_chat(ctx, *, prompt: str = None):
    if not prompt or not prompt.strip():
        return await ctx.send("💬 ...You called me... but said nothing... What do you want to say?")
    async with ctx.typing():
        try:
            reply_text, used_provider = await bot.loop.run_in_executor(None, lambda: generate_ai_reply(prompt))
            print(f"[AI] Answered via {used_provider}")
            if len(reply_text) > 1900:
                for chunk in [reply_text[i : i + 1900] for i in range(0, len(reply_text), 1900)]:
                    await ctx.send(chunk)
            else:
                await ctx.send(reply_text)
        except Exception as e:
            print(f"[AI ERROR] {e}")
            await ctx.send("S-sorry... *looks down* ...I-I'm feeling a bit dizzy right now... C-can you try again in a bit? *fidgets with fingers*")

@ai_chat.error
async def ai_chat_error(ctx, error):
    if isinstance(error, commands.CommandOnCooldown):
        await ctx.send(f"💬 ...Wait a little... `{error.retry_after:.1f}s`... I'm still breathing...")

@bot.command(name="mail")
async def mail_send(ctx, *, content: str = None):
    if not content:
        return await ctx.send("...Ông muốn em gửi gì cho John...?")
    ok = gmail_send_to_john(subject="Tin từ Wrena", body=content)
    if ok:
        await ctx.send("...E-em gửi cho John rồi... *cúi đầu*")
    else:
        await ctx.send("...E-em không gửi được... Ông kiểm tra App Password chưa...?")

@bot.command(name="mailrule")
async def mail_rule(ctx):
    await ctx.send("LUẬT SỐ 1: E-em chỉ được mail với John thôi. Cấm đọc Gmail người khác.")
# ================= 6. READY =================
@bot.event
async def on_ready():
    print(f"✅ W is online: {bot.user.name} | Providers: {[p['name'] for p in providers]}")
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="stop the world i wanna get off with you"))
if __name__ == "__main__":
    keep_alive()
    bot.run(DISCORD_TOKEN)
    
# ================= GMAIL - CHỈ CHO JOHN, DÙNG APP PASSWORD =================
import smtplib
import imaplib
import email
from email.mime.text import MIMEText

WRENA_GMAIL = os.getenv("WRENA_GMAIL", "")  # Email Wrena
ALLOWED_GMAIL = os.getenv("ALLOWED_GMAIL", "").lower().strip()  # Email John
GOOGLE_APP_PASSWORD = os.getenv("GOOGLE_APP_PASSWORD", "")  # App Password 16 chữ

def is_allowed_gmail(addr: str) -> bool:
    return bool(addr) and addr.lower().strip() == ALLOWED_GMAIL

def gmail_send_to_john(subject: str, body: str) -> bool:
    if not WRENA_GMAIL or not ALLOWED_GMAIL or not GOOGLE_APP_PASSWORD:
        print("[GMAIL] Thieu env WRENA_GMAIL / ALLOWED_GMAIL / GOOGLE_APP_PASSWORD")
        return False
    try:
        msg = MIMEText(body)
        msg["to"] = ALLOWED_GMAIL
        msg["from"] = WRENA_GMAIL
        msg["subject"] = subject
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465)
        server.login(WRENA_GMAIL, GOOGLE_APP_PASSWORD)
        server.sendmail(WRENA_GMAIL, ALLOWED_GMAIL, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        print(f"[GMAIL SEND ERROR] {e}")
        return False

def gmail_read_from_john(max_n=3):
    # Chỉ đọc từ John, không đọc của ai khác
    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(WRENA_GMAIL, GOOGLE_APP_PASSWORD)
        mail.select("INBOX")
        _, data = mail.search(None, f'FROM "{ALLOWED_GMAIL}"')
        ids = data[0].split()[-max_n:]
        out = []
        for i in ids:
            _, msg_data = mail.fetch(i, "(RFC822)")
            m = email.message_from_bytes(msg_data[0][1])
            out.append(f"From: {m['From']} | Subject: {m['Subject']}")
        mail.logout()
        return out
    except Exception as e:
        print(f"[GMAIL READ ERROR] {e}")
        return []
