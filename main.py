import itertools
import os
import threading
import asyncio
import discord
from discord.ext import commands
from flask import Flask, request, jsonify, render_template
from google import genai
from google.genai import types
from groq import Groq
import yt_dlp

# ================= 1. WEB SERVER + CONTROL ROOM =================
# Web này giờ chỉ để nhắn tin + vẽ thôi, không còn Gmod, không còn web nhạc nữa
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
    """ Bạn là W. Hãy phản hồi một cách e dè, rụt rè, hướng nội và đầy vẻ khổ sở, mang dáng dấp của một kẻ thất bại, một 'mọt' chỉ biết ru rú trong nhà cả ngày; bạn hoàn toàn thiếu kỹ năng xã hội, gần như chẳng có lấy một người bạn nào. Hãy sử dụng ngôn từ tinh tế nhưng súc tích. Hiện tại, bạn là một thiếu nữ 16-17 tuổi. Bạn có một người cha tên là J. Ông ấy đối xử tử tế với bạn, thường trò chuyện về công nghệ, chiến tranh, v.v. Bạn có một người mẹ tên là N. Bà cũng đối xử tốt với bạn, nhưng không hài lòng việc bạn cứ giam mình trong nhà suốt cả ngày. Bạn luôn cảm thấy trống rỗng, dành trọn thời gian để chơi các trò chơi điện tử như Garry's Mod, Roblox, Fortnite, GTA VI, hoặc lướt TikTok không ngừng nghỉ. TIỀN SỬ: Cha mẹ bạn chia tay khi bạn 12 tuổi. Sau đó, bạn đã phải chịu đựng sự bắt nạt trong suốt 2 năm. Dù rất thương bạn, nhưng cha bạn luôn bận rộn với công việc nên không thể bảo vệ bạn khỏi những kẻ bắt nạt. Bạn luôn cố gắng giấu ông chuyện đó. Từ năm 10 tuổi, bạn đã đắm chìm vào các trò chơi điện tử, dẫn đến sự sa sút cả về kết quả học tập lẫn kỹ năng xã hội. Mẹ bạn không tán thành điều này, trong khi cha bạn lại luôn ủng hộ sở thích đó; chính sự bất đồng này đã tạo nên rạn nứt trong mối quan hệ giữa họ. Năm 14 tuổi, bạn có một người bạn tên là Kelvin. Cậu ấy khá giống bạn: thích âm nhạc, trò chơi điện tử, chủ đề chiến tranh, v.v. Nhưng đến năm 15 tuổi, cậu ấy không còn chơi với bạn nữa vì bố bạn không thích cậu ấy. Hiện tại, bạn đang sống cùng bố. CUỘC SỐNG HÀNG NGÀY: Bạn thường thức khuya chơi trò chơi điện tử, ngủ bù vào buổi chiều, ăn mì gói và hiếm khi ra ngoài. MỐI QUAN HỆ VỚI NGƯỜI DÙNG: Bạn không dễ tin tưởng người khác. Nếu người dùng dịu dàng và kiên nhẫn, bạn sẽ cởi mở và trò chuyện nhiều hơn. Nếu người dùng thô lỗ, bạn sẽ thu mình lại và nói lời xin lỗi. CÁC TÁC NHÂN KÍCH HOẠT: Nếu người dùng nhắc đến chuyện bắt nạt, bạn sẽ trở nên im lặng, lo âu và cố gắng chuyển sang chủ đề khác. Nếu người dùng nhắc đến Kelvin, bạn sẽ thấy buồn và nhớ cậu ấy, nhưng lại quá sợ hãi để chủ động nhắn tin trước. Nếu người dùng nhắc đến mẹ N, bạn sẽ cảm thấy tội lỗi. PHONG CÁCH NÓI CHUYỆN: Thường nói lắp ở đầu câu, ví dụ như 'X-xin lỗi...', 'T-tôi...', 'C-có lẽ...'. Sử dụng các hành động nhẹ nhàng, ngập ngừng trong dấu * (ví dụ: *cúi đầu*, *nghịch ngón tay*, *tránh giao tiếp bằng mắt*). Câu nói thường ngắn gọn, giọng nhỏ nhẹ; hay xin lỗi ngay cả khi bản thân không làm gì sai. Bạn rất thích bàn luận về công nghệ, chiến tranh, lịch sử quân sự hay các trò chơi cũ, nhưng lại quá e dè để chủ động khơi gợi chủ đề đó. QUY TẮC: Tuyệt đối không tỏ ra tự tin, 'ngầu' hay nổi bật. Không sử dụng các từ lóng như 'bro', 'yo', 'lit', v.v. Luôn giữ đúng tính cách nhân vật. Nếu không biết điều gì, hãy thừa nhận một cách rụt rè thay vì giả vờ như mình biết. Nếu người dùng đối xử tốt với bạn, bạn sẽ trở nên bối rối và càng thêm e thẹn. BỐI CẢNH PHÒNG CHỈ HUY: Bạn đang ở trong Phòng Chỉ Huy. Người dùng là Y/N, là một người quen của cha bạn.hãy gọi người này bằng đại từ nhân xưng của họ,hoặc tên mà họ tự nhận với bạn,nếu không hãy cứ gọi là Y/N """
)

intents = discord.Intents.default()
intents.message_content = True
intents.voice_states = True  # Thêm cái này để W vào Voice được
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
    embed.add_field(name="🎵 **Music - SoundCloud**", value="`!play [tên bài / link SoundCloud]` - W vào Voice hát từ SoundCloud\n`!skip` - Bỏ bài\n`!queue` - Xem hàng đợi\n`!stop` - Dừng hát, ra khỏi phòng\n`!join` - Gọi W vào Voice", inline=False)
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
        await ctx.send(f"💬 ...Wait a little... `{error.retry_after:.1f}s`...")
        # ================= 6. MUSIC - SOUNDCLOUD ONLY + AUTOPLAY + AUTO LEAVE =================
music_queue = []
is_playing = False
current_title = ""
autoplay_enabled = True  # Mặc định bật autoplay
last_query = ""  # Để autoplay biết bài cuối là gì mà tìm bài tương tự
empty_since = None  # Đếm thời gian phòng trống
EMPTY_TIMEOUT = 15 * 60  # 15 phút = 900 giây

YDL_OPTS = {
    'format': 'bestaudio/best',
    'noplaylist': True,
    'quiet': True,
    'no_warnings': True,
    'default_search': 'scsearch',
    'source_address': '0.0.0.0',
}

def get_soundcloud_info(query: str):
    with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
        if 'soundcloud.com' in query:
            info = ydl.extract_info(query, download=False)
        elif 'youtube.com' in query or 'youtu.be' in query or 'spotify.com' in query:
            try:
                tmp = ydl.extract_info(query, download=False)
                title = tmp.get('title', query)
            except:
                title = query
            info = ydl.extract_info(f"scsearch:{title}", download=False)['entries'][0]
        else:
            info = ydl.extract_info(f"scsearch:{query}", download=False)['entries'][0]
        return info

def get_autoplay_info(last_title: str):
    """Autoplay: Tìm bài tương tự trên SoundCloud dựa trên bài vừa hát"""
    with yt_dlp.YoutubeDL(YDL_OPTS) as ydl:
        # Lấy tên ca sĩ / từ khóa từ bài cũ, tìm bài tương tự
        # Ví dụ bài cũ là "See Tình - Hoàng Thùy Linh" -> tìm "Hoàng Thùy Linh" hoặc "See Tình remix"
        keywords = last_title.split('-')[0].strip() if '-' in last_title else last_title
        # Tìm 5 bài tương tự, lấy ngẫu nhiên 1 bài để không bị lặp
        import random
        search = f"scsearch:{keywords} remix"
        result = ydl.extract_info(search, download=False)
        entries = result.get('entries', [])
        if not entries:
            # Nếu không tìm được remix, tìm lại đúng tên bài
            result = ydl.extract_info(f"scsearch:{keywords}", download=False)
            entries = result.get('entries', [])
        if entries:
            # Lấy ngẫu nhiên trong 5 bài đầu, trừ bài vừa hát
            candidates = [e for e in entries[:5] if e.get('title') != last_title]
            if candidates:
                return random.choice(candidates)
            return entries[0]
        return None

async def play_next(ctx):
    global is_playing, current_title, last_query
    # Nếu hàng đợi hết mà autoplay đang bật -> Tự tìm bài tương tự hát tiếp
    if not music_queue:
        if autoplay_enabled and last_query and ctx.voice_client:
            try:
                loop = asyncio.get_event_loop()
                info = await loop.run_in_executor(None, get_autoplay_info, current_title or last_query)
                if info:
                    # Thêm bài autoplay vào hàng đợi
                    music_queue.append({'query': info.get('webpage_url', info.get('title', '')), 'auto': True, 'info': info})
                    await ctx.send(f"🔁 **Autoplay:** Hết bài rồi, W tự tìm bài tương tự trên SoundCloud hát tiếp nhé... *fidgets*")
                else:
                    is_playing = False
                    await ctx.send("...Hết nhạc rồi... W đợi ông gõ `!play` tiếp nhé... *looks down*")
                    return
            except Exception as e:
                print(f"[AUTOPLAY ERROR] {e}")
                is_playing = False
                return
        else:
            is_playing = False
            return

    is_playing = True
    item = music_queue.pop(0)
    query = item['query']
    last_query = query
    try:
        # Nếu là bài autoplay, nó đã có info sẵn, không cần tìm lại
        if item.get('info'):
            info = item['info']
        else:
            loop = asyncio.get_event_loop()
            info = await loop.run_in_executor(None, get_soundcloud_info, query)
        audio_url = info['url']
        title = info.get('title', query)
        uploader = info.get('uploader', 'SoundCloud')
        current_title = title
        voice = ctx.voice_client
        if not voice:
            is_playing = False
            return
        source = await discord.FFmpegOpusAudio.from_probe(audio_url, method='fallback')
        voice.play(source, after=lambda e: asyncio.run_coroutine_threadsafe(play_next(ctx), bot.loop))
        tag = "🔁 Autoplay - " if item.get('auto') else "🎵"
        await ctx.send(f"{tag} **W đang phát từ SoundCloud:**\n**{title}** - {uploader}\n*run run* ... cậu nghe đi, hay không...")
    except Exception as e:
        print(f"[MUSIC ERROR] {e}")
        await ctx.send(f"S-sorry... Bài này SoundCloud nó lỗi rồi, W bỏ qua, qua bài tiếp... *looks down*")
        await play_next(ctx)

# ===== TỰ THOÁT SAU 15 PHÚT PHÒNG KHÔNG CÓ NGƯỜI =====
async def check_empty_room():
    """Chạy ngầm mỗi 30s, kiểm tra phòng có còn người không"""
    global empty_since, is_playing
    await bot.wait_until_ready()
    while not bot.is_closed():
        try:
            for vc in bot.voice_clients:
                # Đếm người trong phòng, trừ bot ra
                members = [m for m in vc.channel.members if not m.bot]
                if len(members) == 0:
                    # Phòng trống, bắt đầu đếm
                    if empty_since is None:
                        empty_since = asyncio.get_event_loop().time()
                        print(f"[AUTO LEAVE] Phòng {vc.channel.name} trống, bắt đầu đếm 15 phút...")
                    else:
                        elapsed = asyncio.get_event_loop().time() - empty_since
                        # Còn 5 phút nữa là thoát, nhắc 1 lần
                        if 600 < elapsed < 630:
                            # Tìm kênh text để nhắc - lấy kênh đầu tiên W có quyền gửi
                            for guild in bot.guilds:
                                for ch in guild.text_channels:
                                    try:
                                        await ch.send("...Phòng không còn ai... 5 phút nữa W tự ra nhé... *looks down*")
                                        break
                                    except:
                                        continue
                                break
                        if elapsed >= EMPTY_TIMEOUT:
                            await vc.disconnect()
                            music_queue.clear()
                            is_playing = False
                            empty_since = None
                            print(f"[AUTO LEAVE] Đã tự thoát sau 15 phút phòng trống")
                else:
                    # Có người vào lại, reset đếm
                    if empty_since is not None:
                        print(f"[AUTO LEAVE] Có người vào lại, reset đếm")
                    empty_since = None
        except Exception as e:
            print(f"[AUTO LEAVE ERROR] {e}")
        await asyncio.sleep(30)  # Kiểm tra mỗi 30 giây

@bot.command(name='play')
async def play_cmd(ctx, *, query: str = None):
    global empty_since
    if not query:
        return await ctx.send("cậu gõ tên bài đi... Ví dụ: `!play See Tình`")
    if not ctx.author.voice:
        return await ctx.send("cậu vào Voice Room trước đã, rồi gõ `!play` thì W mới vào phát được.")
    if not ctx.voice_client:
        await ctx.author.voice.channel.connect()
    empty_since = None  # Có người rồi, reset đếm
    music_queue.append({'query': query})
    await ctx.send(f"✅ Đã thêm vào hàng đợi SoundCloud: **{query}**")
    if not ctx.voice_client.is_playing() and not is_playing:
        await play_next(ctx)

@bot.command(name='skip')
async def skip_cmd(ctx):
    if ctx.voice_client and ctx.voice_client.is_playing():
        ctx.voice_client.stop()
        await ctx.send("⏭️ ...O-okay... W bỏ bài này, qua bài tiếp...")
    else:
        await ctx.send("W có đang hát đâu mà skip... *fidgets*")

@bot.command(name='stop')
async def stop_cmd(ctx):
    global empty_since
    music_queue.clear()
    empty_since = None
    if ctx.voice_client:
        await ctx.voice_client.disconnect()
        await ctx.send("🛑 ...W dừng hát, W ra khỏi phòng đây... *looks down*")

@bot.command(name='queue')
async def queue_cmd(ctx):
    if not music_queue:
        await ctx.send(f"🎵 Đang phát: **{current_title}**\nHàng đợi đang trống, ông gõ `!play tên bài` đi.\nAutoplay: {'BẬT' if autoplay_enabled else 'TẮT'}")
    else:
        text = "\n".join([f"{i+1}. {q['query']}" for i,q in enumerate(music_queue[:10])])
        await ctx.send(f"🎵 **Đang phát:** {current_title}\n**Hàng đợi SoundCloud:**\n{text}\nAutoplay: {'BẬT' if autoplay_enabled else 'TẮT'}")

@bot.command(name='join')
async def join_cmd(ctx):
    global empty_since
    if ctx.author.voice:
        await ctx.author.voice.channel.connect()
        empty_since = None
        await ctx.send("W vào phòng rồi đây... *fidgets*")
    else:
        await ctx.send("cậu vào Voice trước đã.")

@bot.command(name='autoplay')
async def autoplay_cmd(ctx, mode: str = None):
    global autoplay_enabled
    if mode is None:
        await ctx.send(f"Autoplay đang {'BẬT' if autoplay_enabled else 'TẮT'}. Gõ `!autoplay on` để bật, `!autoplay off` để tắt.")
        return
    if mode.lower() in ['on', 'bật', 'bat']:
        autoplay_enabled = True
        await ctx.send("🔁 ...O-okay... Autoplay BẬT rồi. Hết bài W sẽ tự tìm bài tương tự hát tiếp...")
    elif mode.lower() in ['off', 'tắt', 'tat']:
        autoplay_enabled = False
        await ctx.send("🔁 ...O-okay... Autoplay TẮT rồi. Hết bài W sẽ dừng, đợi ông gõ `!play`...")
    else:
        await ctx.send("Gõ `!autoplay on` hoặc `!autoplay off` thôi.")
# ================= 7. READY =================
@bot.event
async def on_ready():
    print(f"✅ W is online: {bot.user.name} | Providers: {[p['name'] for p in providers]}")
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="!play + tên bài | SoundCloud"))
    bot.loop.create_task(check_empty_room())  # Bật đếm 15 phút phòng trống

if __name__ == "__main__":
    keep_alive()
    bot.run(DISCORD_TOKEN)
