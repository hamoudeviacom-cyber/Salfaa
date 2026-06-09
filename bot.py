"""
بوت برا السالفة (The Imposter) — نسخة Discord
- 4 لاعبين، واحد منهم "برا السالفة" ما يعرف الكلمة
- البوت ينشئ قناة خاصة + رول مؤقت، يرسل الكلمات بـ flag 64
- عند انتهاء الجولة: يحذف القناة + الرول أوتوماتيك
"""

import os
import json
import random
import asyncio
from pathlib import Path

import discord
from discord.ext import commands
from discord import app_commands


# -------------------- الإعدادات --------------------
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.voice_states = True

bot = commands.Bot(command_prefix="!", intents=intents)


# -------------------- قائمة الكلمات --------------------
WORDS_FILE = Path(__file__).parent / "words.json"


def load_words() -> list[str]:
    """يحمّل قائمة الكلمات من words.json. لو ما وُجد، يرجّع قائمة افتراضية."""
    if WORDS_FILE.exists():
        try:
            return json.loads(WORDS_FILE.read_text(encoding="utf-8"))
        except Exception as e:
            print(f"[!] فشل قراءة words.json: {e}")

    # قائمة افتراضية (احتياطية)
    return [
        "أسد", "نمر", "فيل", "زرافة", "حصان", "جمل", "ذئب", "دب", "ثعلب", "أرنب",
        "شجرة نخيل", "زهرة عباد الشمس", "صبار", "سرو", "بلوط", "يقطين", "بصل", "ثوم",
        "قهوة", "شوكولاتة", "بيتزا", "برجر", "سوشي", "كبسة", "منسف", "كنافة",
        "قلم رصاص", "حقيبة ظهر", "ساعة يد", "نظارات شمس", "مفتاح", "قفل", "مرآة",
        "صحراء", "غابة", "جبل", "بحر", "نهر", "جزيرة", "كهف", "بركان",
    ]


WORDS: list[str] = load_words()


# -------------------- حالة الجولات --------------------
# بنخزن الجولات المفتوحة: guild_id -> GameState
class GameState:
    def __init__(self, guild: discord.Guild, host: discord.Member):
        self.guild = guild
        self.host = host
        self.players: list[discord.Member] = []      # اللاعبين اللي ضغطوا انضمام
        self.max_players = 4
        self.phase: str = "lobby"                    # lobby | playing | voting | finished
        self.role: discord.Role | None = None         # رول "لاعب برا السالفة"
        self.channel: discord.TextChannel | None = None  # القناة الخاصة
        self.word: str | None = None                 # كلمة الجولة
        self.imposter: discord.Member | None = None  # البرا السالفة
        self.message: discord.Message | None = None  # رسالة الانضمام (للحذف)
        self.embed_message: discord.Message | None = None  # رسالة كشف النتائج
        self.votes: dict[int, int] = {}               # voted_member_id -> target_member_id
        self.vote_message: discord.Message | None = None
        self.timer_task: asyncio.Task | None = None
        self.started_at: float | None = None


games: dict[int, GameState] = {}


def find_open_game(guild_id: int) -> GameState | None:
    g = games.get(guild_id)
    if g and g.phase != "finished":
        return g
    return None


# -------------------- Helpers --------------------
async def cleanup_game(guild_id: int, delete_role: bool = True, delay: int = 0):
    """تنظيف كامل: حذف القناة، الرول، رسالة الانضمام، وإزالة الحالة."""
    g = games.get(guild_id)
    if not g:
        return

    if delay > 0:
        await asyncio.sleep(delay)

    # حذف القناة
    if g.channel:
        try:
            await g.channel.delete(reason="انتهاء جولة برا السالفة")
        except (discord.Forbidden, discord.NotFound):
            pass

    # حذف الرول
    if delete_role and g.role:
        try:
            await g.role.delete(reason="انتهاء جولة برا السالفة")
        except (discord.Forbidden, discord.NotFound):
            pass

    # حذف رسالة الانضمام
    if g.message:
        try:
            await g.message.delete()
        except (discord.NotFound, discord.Forbidden):
            pass

    if guild_id in games:
        del games[guild_id]


# -------------------- View: زر الانضمام --------------------
class JoinView(discord.ui.View):
    def __init__(self, game: GameState):
        super().__init__(timeout=None)
        self.game = game

    @discord.ui.button(label="🎮 انضمام للعبة", style=discord.ButtonStyle.success, custom_id="join_bara")
    async def join_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        g = self.game

        if g.phase != "lobby":
            return await interaction.response.send_message("اللعبة بدأت خلاص، انتظر الجولة الجاية.", ephemeral=True)

        if interaction.user in g.players:
            return await interaction.response.send_message("أنت مسجّل من قبل ✅", ephemeral=True)

        if len(g.players) >= g.max_players:
            return await interaction.response.send_message("اللعبة كاملة (٤/٤) ❌", ephemeral=True)

        g.players.append(interaction.user)

        # تحديث رسالة اللوبي
        try:
            embed = interaction.message.embeds[0]
            embed.clear_fields()
            embed.add_field(
                name="👥 اللاعبين",
                value="\n".join([f"{i+1}. {p.mention}" for i, p in enumerate(g.players)]) or "— ما أحد بعد —",
                inline=False,
            )
            embed.add_field(
                name="📊 المقاعد",
                value=f"{len(g.players)}/{g.max_players}",
                inline=True,
            )
            await interaction.message.edit(embed=embed, view=self)
        except Exception:
            pass

        await interaction.response.send_message(
            f"انضممت! أنت رقم {len(g.players)}/{g.max_players} 🎮",
            ephemeral=True,
        )

        # لو اكتمل العدد -> نبدأ الجولة
        if len(g.players) == g.max_players:
            # نعطي ثانية وحدة عشان آخر لاعب يشوف الرسالة
            await asyncio.sleep(1)
            await start_round(interaction.client, g)


# -------------------- View: زر بدء اللعبة (للـ host) --------------------
class StartView(discord.ui.View):
    """زر يظهر للـ host لو حاب يبدأ اللعبة قبل ما تكتمل 4 (لكن نمنعه — يلزم 4)."""

    def __init__(self, game: GameState):
        super().__init__(timeout=None)
        self.game = game


# -------------------- View: أزرار التصفية على البوت --------------------
class FilteredView(discord.ui.View):
    """Buttons تُرسل داخل القناة الخاصة. flag 64 = ephemeral=True (بس صاحب الأمر يشوفها)."""

    def __init__(self, owner_id: int):
        super().__init__(timeout=180)
        self.owner_id = owner_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id != self.owner_id:
            await interaction.response.send_message("مو دورك.", ephemeral=True)
            return False
        return True

    @discord.ui.button(label="🔍 شوف كلمتي", style=discord.ButtonStyle.primary)
    async def see_word(self, interaction: discord.Interaction, button: discord.ui.Button):
        g = find_open_game(interaction.guild_id)
        if not g or not g.word or not g.imposter:
            return await interaction.response.send_message("ما في جولة شغّالة.", ephemeral=True)

        is_imposter = (interaction.user.id == g.imposter.id)
        if is_imposter:
            msg = "🕵️ **أنت برا السالفة!**\nما عندك كلمة. اسمع وصفهم وحاول تخمّن وش الكلمة."
        else:
            msg = f"🔐 **كلمتك السرية:** ||{g.word}||\nأوصفها بدون ما تقولها مباشرة."

        await interaction.response.send_message(msg, ephemeral=True)


# -------------------- بداية الجولة --------------------
async def start_round(client: discord.Client, game: GameState):
    g = game
    g.phase = "playing"

    guild = g.guild

    # 1) إنشاء رول مؤقت
    role_name = "🎭 لاعب برا السالفة"
    try:
        g.role = await guild.create_role(
            name=role_name,
            reason="جولة برا السالفة جديدة",
            color=discord.Color.purple(),
        )
    except discord.Forbidden:
        return await guild.text_channels[0].send("❌ ما عندي صلاحية أنشئ رول. رتّب صلاحيات البوت.")

    # 2) إنشاء قناة خاصة + ضبط الصلاحيات
    overwrites = {
        guild.default_role: discord.PermissionOverwrite(view_channel=False),
        g.role: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            read_message_history=True,
            connect=True,
        ),
        guild.me: discord.PermissionOverwrite(
            view_channel=True,
            send_messages=True,
            manage_channels=True,
            manage_messages=True,
            manage_roles=True,
        ),
    }

    # محاولة نخلي اسم القناة فريد
    base_name = "برا-السالفة"
    channel_name = base_name
    suffix = 0
    while discord.utils.get(guild.text_channels, name=channel_name):
        suffix += 1
        channel_name = f"{base_name}-{suffix}"

    try:
        g.channel = await guild.create_text_channel(
            name=channel_name,
            overwrites=overwrites,
            reason="قناة جولة برا السالفة",
        )
    except discord.Forbidden:
        return await guild.text_channels[0].send("❌ ما عندي صلاحية أنشئ قناة. رتّب صلاحيات البوت.")

    # 3) إعطاء الرول للاعبين
    for p in g.players:
        try:
            await p.add_roles(g.role, reason="دخول جولة برا السالفة")
        except discord.Forbidden:
            pass

    # 4) اختيار الكلمة والبرا السالفة
    g.word = random.choice(WORDS)
    g.imposter = random.choice(g.players)

    # 5) رسالة دخول للقناة الخاصة
    welcome = (
        f"🎭 **أهلاً بيكم في برا السالفة!**\n\n"
        f"اللعبة: واحد منكم **برا السالفة** وما يعرف الكلمة.\n"
        f"الباقي يعرفون كلمة وحدة. حاولوا توصفونها بدون ما تنطقها، "
        f"وخلّوا البرا السالفة ما يكتشفها! 🕵️\n\n"
        f"اضغط الزر تحت عشان تشوف **كلمتك (flag 64 — ما يشوفها أحد غيرك)**:"
    )
    await g.channel.send(welcome, view=FilteredView(owner_id=0))  # placeholder

    # نرسل لكل لاعب رسالة خاصة بالقناة فيها زر شوف كلمتك (نخصص owner_id)
    for p in g.players:
        view = FilteredView(owner_id=p.id)
        await g.channel.send(
            f"👋 {p.mention} — اضغط الزر عشان تكشف **كلمتك (سرّية):**",
            view=view,
        )

    # 6) منشن اللاعبين في القناة العامة عشان يدخلون
    mentions = " ".join([p.mention for p in g.players])
    general = guild.text_channels[0]
    public_msg = (
        f"🎮 **بدأت جولة برا السالفة!**\n"
        f"اللاعبون: {mentions}\n"
        f"👉 ادخلوا القناة: {g.channel.mention}\n"
        f"⏱️ عندكم دقيقتين للنقاش، بعدها يبدأ التصويت."
    )
    public_msg_obj = await general.send(public_msg)

    # 7) تايمر النقاش (دقيقتين) ثم التصويت
    g.timer_task = asyncio.create_task(vote_phase(g, public_msg_obj))


async def vote_phase(g: GameState, public_msg: discord.Message):
    await asyncio.sleep(120)  # دقيقتين نقاش

    if g.phase != "playing":
        return

    g.phase = "voting"

    # ابعت خيارات التصويت في القناة الخاصة
    options_text = "**صوّتوا — مين تتوقعون برا السالفة؟**\n"
    for i, p in enumerate(g.players, 1):
        options_text += f"`{i}` — {p.mention}\n"
    options_text += "\nرد برقم اللاعب (1-4)."

    if g.channel:
        vote_view = VoteView(g)
        g.vote_message = await g.channel.send(options_text, view=vote_view)

    # أعطي 30 ثانية للتصويت
    await asyncio.sleep(30)

    # احسب الأصوات
    if g.phase != "voting":
        return

    tally: dict[int, int] = {}
    for target in g.votes.values():
        tally[target] = tally.get(target, 0) + 1

    if not tally:
        # ما صوّت أحد
        result_text = "⏰ ما صوّت أحد! اللعبة تنتهي."
    else:
        # الأعلى أصوات
        top_id = max(tally, key=tally.get)
        top_member = g.guild.get_member(top_id)
        was_imposter = (top_id == g.imposter.id)
        result_text = (
            f"🏁 **انتهت الجولة!**\n"
            f"🕵️ **البرا السالفة كان:** {g.imposter.mention}\n"
            f"🗳️ **الأكثر تصويت:** {top_member.mention if top_member else '؟'} "
            f"({tally.get(top_id, 0)} أصوات)\n"
            f"{'✅ كشفتموه صح!' if was_imposter else '❌ خدعكم وطلع!'}\n"
            f"🔐 **الكلمة كانت:** ||{g.word}||"
        )

    # أرسل النتيجة في القناة الخاصة + العامة
    if g.channel:
        await g.channel.send(result_text)

    public_result = await g.guild.text_channels[0].send(
        f"🏁 **انتهت جولة برا السالفة!**\n"
        f"🕵️ البرا السالفة: {g.imposter.mention}\n"
        f"🔐 الكلمة: ||{g.word}||"
    )

    # تنظيف بعد 30 ثانية
    g.phase = "finished"
    await asyncio.sleep(30)
    try:
        await public_msg.delete()
        await public_result.delete()
    except (discord.NotFound, discord.Forbidden):
        pass
    await cleanup_game(g.guild.id)


# -------------------- View: أزرار التصويت --------------------
class VoteView(discord.ui.View):
    def __init__(self, game: GameState):
        super().__init__(timeout=45)
        self.game = game
        # نضيف button لكل لاعب
        for i, p in enumerate(game.players, 1):
            self.add_item(VoteButton(p, i, game))


class VoteButton(discord.ui.Button):
    def __init__(self, target: discord.Member, idx: int, game: GameState):
        super().__init__(
            label=f"{idx}",
            style=discord.ButtonStyle.secondary,
            custom_id=f"vote_{game.guild.id}_{target.id}",
        )
        self.target = target
        self.game_ref = game

    async def callback(self, interaction: discord.Interaction):
        g = self.game_ref
        if g.phase != "voting":
            return await interaction.response.send_message("انتهى التصويت.", ephemeral=True)

        if interaction.user.id not in [p.id for p in g.players]:
            return await interaction.response.send_message("أنت مو من اللاعبين.", ephemeral=True)

        g.votes[interaction.user.id] = self.target.id
        await interaction.response.send_message(
            f"صوّت لـ {self.target.mention} ✅",
            ephemeral=True,
        )


# -------------------- Slash Commands --------------------
@bot.event
async def on_ready():
    print(f"✅ البوت شغّال: {bot.user} (ID: {bot.user.id})")
    try:
        synced = await bot.tree.sync()
        print(f"✅ تم مزامنة {len(synced)} أمر سلاش")
    except Exception as e:
        print(f"❌ فشل مزامنة الأوامر: {e}")


@bot.tree.command(name="play", description="ابدأ لعبة برا السالفة (4 لاعبين)")
@app_commands.checks.cooldown(1, 30, key=lambda i: i.guild_id)  # كولداون 30 ث
async def play(interaction: discord.Interaction):
    guild_id = interaction.guild_id

    # لو في لعبة شغّالة
    existing = find_open_game(guild_id)
    if existing:
        if existing.phase == "lobby":
            return await interaction.response.send_message(
                f"في لعبة مفتوحة من قبل. ادخل {existing.message.jump_url if existing.message else 'الشات'} وشارك.",
                ephemeral=True,
            )
        else:
            return await interaction.response.send_message(
                "في جولة شغّالة الحين. انتظرها تخلص.",
                ephemeral=True,
            )

    # أنشئ حالة جديدة
    g = GameState(guild=interaction.guild, host=interaction.user)
    games[guild_id] = g

    embed = discord.Embed(
        title="🎭 برا السالفة — The Imposter",
        description=(
            "**القواعد:**\n"
            "• ٤ لاعبين يضغطون **🎮 انضمام**\n"
            "• ٣ منهم يشوفون **كلمة سرّ** موحّدة\n"
            "• واحد منهم **برا السالفة** ما يعرف شي\n"
            "• يناقشون ويصفون، والبرا يحاول يخمن!\n\n"
            "⏳ يبدأ أوتوماتيك لما يكتمل العدد."
        ),
        color=discord.Color.purple(),
    )
    embed.add_field(name="👥 اللاعبين", value="— ما أحد بعد —", inline=False)
    embed.add_field(name="📊 المقاعد", value=f"0/{g.max_players}", inline=True)
    embed.add_field(name="🎙️ المنظم", value=interaction.user.mention, inline=True)

    view = JoinView(g)
    await interaction.response.send_message(embed=embed, view=view)

    g.message = await interaction.original_response()


@bot.tree.command(name="cancel", description="إلغاء الجولة الحالية (للمنظم أو أدمن)")
async def cancel(interaction: discord.Interaction):
    g = find_open_game(interaction.guild_id)
    if not g:
        return await interaction.response.send_message("ما في جولة شغّالة.", ephemeral=True)

    is_host = (interaction.user.id == g.host.id)
    is_admin = interaction.user.guild_permissions.administrator
    if not (is_host or is_admin):
        return await interaction.response.send_message("بس المنظم أو أدمن يقدر يلغي.", ephemeral=True)

    await interaction.response.send_message("🗑️ تم إلغاء الجولة وتنظيفها.")
    if g.timer_task and not g.timer_task.done():
        g.timer_task.cancel()
    await cleanup_game(interaction.guild_id, delete_role=True)


@bot.tree.command(name="ping", description="فحص حالة البوت")
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    await interaction.response.send_message(f"🏓 Pong! {latency}ms")


# -------------------- تشغيل البوت --------------------
if __name__ == "__main__":
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise SystemExit(
            "❌ لازم تحدد DISCORD_TOKEN كمتغير بيئة.\n"
            "Railway: Variables → New Variable → DISCORD_TOKEN = <token>"
        )
    bot.run(token)
