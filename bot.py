import discord
from discord.ext import commands
from discord.ui import View, Select, Button, Modal, TextInput
import datetime
import io
import os
from flask import Flask
from threading import Thread
from dotenv import load_dotenv

# .env болон Render Environment-аас токенийг унших
load_dotenv()
TOKEN = os.getenv("TOKEN")

# ================= ТОХИРГОО =================
CATEGORY_ID = 1571213412032188626      
LOG_CHANNEL_ID = 1571216472095727716   

ADMIN_1_ID = 1576093865046184016       
ADMIN_2_ID = 1571435945813614612       
# ============================================

# --- FLASK СЕРВЕР (Render 24/7 ажиллах зориулалттай) ---
app = Flask('')

@app.route('/')
def home():
    return "Ариун алба Ticket Bot 24/7 ажиллаж байна!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()
# --------------------------------------------------------

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)


# ---------------- 1. ТИКЕТ ХААХ БАТАЛГААЖУУЛАЛТ ----------------
class ConfirmCloseView(View):
    def __init__(self):
        super().__init__(timeout=30)

    @discord.ui.button(label="✅ Тийм, бүрмөсөн хаах", style=discord.ButtonStyle.danger)
    async def confirm_close(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("⏳ Тикетийг хааж, чат болон зургийн түүхийг лог руу хадгалж байна...")
        
        channel = interaction.channel
        log_channel = bot.get_channel(LOG_CHANNEL_ID)
        
        messages = []
        async for msg in channel.history(limit=None, oldest_first=True):
            ub_time = msg.created_at + datetime.timedelta(hours=8)
            time_str = ub_time.strftime("%Y-%m-%d %H:%M:%S")
            content = msg.content if msg.content else ""
            
            attachments = ""
            if msg.attachments:
                att_links = [att.url for att in msg.attachments]
                attachments = f" [Зураг/Файл: {', '.join(att_links)}]"
                
            messages.append(f"[{time_str}] {msg.author} ({msg.author.id}): {content}{attachments}")

        log_text = "\n".join(messages)
        file_bytes = io.BytesIO(log_text.encode('utf-8'))
        log_file = discord.File(fp=file_bytes, filename=f"{channel.name}-log.txt")

        if log_channel:
            now_ub = datetime.datetime.utcnow() + datetime.timedelta(hours=8)
            embed = discord.Embed(
                title="📑 Тикет Хаагдлаа",
                color=discord.Color.red(),
                timestamp=datetime.datetime.utcnow()
            )
            embed.add_field(name="📁 Тикетийн нэр", value=f"`{channel.name}`", inline=True)
            embed.add_field(name="🔒 Хаасан хүн", value=interaction.user.mention, inline=True)
            embed.add_field(name="🕒 Хаагдсан цаг (UB)", value=now_ub.strftime("%Y-%m-%d %H:%M:%S"), inline=False)
            
            await log_channel.send(embed=embed, file=log_file)

        await discord.utils.sleep_until(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=3))
        await channel.delete()

    @discord.ui.button(label="❌ Болих", style=discord.ButtonStyle.secondary)
    async def cancel_close(self, interaction: discord.Interaction, button: Button):
        await interaction.message.delete()


# ---------------- 2. ТИКЕТ ДОТОРХ ТОВЧНУУД (CLAIM & CLOSE) ----------------
class TicketControls(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🙋‍♂️ Claim (Хариуцах)", style=discord.ButtonStyle.success, custom_id="claim_ticket")
    async def claim_button(self, interaction: discord.Interaction, button: Button):
        if not interaction.user.guild_permissions.manage_channels and interaction.user.id not in [ADMIN_1_ID, ADMIN_2_ID]:
            return await interaction.response.send_message("❌ Зөвхөн ариун албаны админ энэ тикетийг хариуцаж авна!", ephemeral=True)

        button.disabled = True
        button.label = f"Хариуцсан: {interaction.user.display_name}"
        
        # Embed-ийн статусыг шинэчлэх
        embed = interaction.message.embeds[0]
        for i, field in enumerate(embed.fields):
            if "Статус" in field.name:
                embed.set_field_at(i, name="📌 Статус", value=f"🟢 {interaction.user.mention} хариуцаж авсан", inline=True)
                break

        await interaction.message.edit(embed=embed, view=self)
        await interaction.response.send_message(f"✅ Энэ тикетийг {interaction.user.mention} хариуцаж авлаа!")

    @discord.ui.button(label="🔒 Close (Хаах)", style=discord.ButtonStyle.danger, custom_id="close_ticket")
    async def close_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message(
            "⚠️ Та энэ тикетийг хаахдаа итгэлтэй байна уу? Хаасны дараа суваг устах болно.",
            view=ConfirmCloseView(),
            ephemeral=True
        )


# ---------------- 3. МАЯГТ БӨГЛӨХ ЦОНХ (MODAL) ----------------
class TicketModal(Modal):
    def __init__(self, ticket_type: str):
        self.ticket_type = ticket_type
        
        titles = {
            "support": "🛠️ Тусламж / Support Маягт",
            "clan": "🛡️ Кланд Орох Анкет",
            "partner": "🤝 Хамтран Ажиллах Санал"
        }
        super().__init__(title=titles[ticket_type])

        if ticket_type == "clan":
            self.age_input = TextInput(
                label="Та хэдэн настай вэ? (14+ эсвэл 14-өөс доош)",
                placeholder="Жишээ нь: 16 настай",
                required=True,
                max_length=30
            )
            self.game_id = TextInput(
                label="Тоглоомын нэр болон ID",
                placeholder="Жишээ нь: Anclo#1234",
                required=True,
                max_length=50
            )
            self.details = TextInput(
                label="Тоглолтын туршлага / Нэмэлт мэдээлэл",
                style=discord.TextStyle.paragraph,
                placeholder="Rank, хэр сайн тоглодог эсэх, 8,000₮ хураамж төлөх боломжтой эсэх...",
                required=True,
                max_length=500
            )
            self.add_item(self.age_input)
            self.add_item(self.game_id)
            self.add_item(self.details)
        else:
            self.subject = TextInput(
                label="Гарчиг / Товч утга",
                placeholder="Юуны тухай холбогдож байна вэ?",
                required=True,
                max_length=100
            )
            self.details = TextInput(
                label="Дэлгэрэнгүй тайлбар",
                style=discord.TextStyle.paragraph,
                placeholder="Асуудал эсвэл саналаа энд дэлгэрэнгүй бичнэ үү...",
                required=True,
                max_length=1000
            )
            self.add_item(self.subject)
            self.add_item(self.details)

    async def on_submit(self, interaction: discord.Interaction):
        guild = interaction.guild
        user = interaction.user
        category = guild.get_channel(CATEGORY_ID)

        if not category:
            return await interaction.response.send_message("❌ Category ID буруу байна! Админд хандана уу.", ephemeral=True)

        # Эрхийн тохиргоо
        admin1 = guild.get_member(ADMIN_1_ID)
        admin2 = guild.get_member(ADMIN_2_ID)

        overwrites = {
            guild.default_role: discord.PermissionOverwrite(read_messages=False),
            user: discord.PermissionOverwrite(read_messages=True, send_messages=True, attach_files=True),
            guild.me: discord.PermissionOverwrite(read_messages=True, send_messages=True)
        }
        if admin1:
            overwrites[admin1] = discord.PermissionOverwrite(read_messages=True, send_messages=True)
        if admin2:
            overwrites[admin2] = discord.PermissionOverwrite(read_messages=True, send_messages=True)

        channel_name = f"{self.ticket_type}-{user.name}"
        ticket_channel = await guild.create_text_channel(
            name=channel_name,
            category=category,
            overwrites=overwrites,
            topic=f"Owner ID: {user.id}" # Давхар тикет шалгахад ашиглана
        )

        # Embed бэлдэх
        if self.ticket_type == "clan":
            title = "🛡️ Кланд орох хүсэлт"
            color = discord.Color.gold()
            desc = (
                f"Сайн байна уу {user.mention}! Кланд орох хүсэлт илгээсэнд баярлалаа.\n"
                "**Ариун албаны баг** таны анкеттай танилцаад удахгүй хариу өгөх болно.\n\n"
                "**📋 Санамж:**\n"
                "• **Насны хязгаар:** 14+ нас (`8,000₮` хураамжтай)\n"
                "• **14-өөс доош нас:** Тоглолтын чадвараас хамаарч үнэ хэмжигдэнэ."
            )
            embed = discord.Embed(title=title, description=desc, color=color)
            embed.add_field(name="🎂 Нас", value=f"```{self.age_input.value}```", inline=True)
            embed.add_field(name="🎮 Тоглоомын ID", value=f"```{self.game_id.value}```", inline=True)
            embed.add_field(name="📝 Нэмэлт мэдээлэл", value=f"```{self.details.value}```", inline=False)
        else:
            title = "🛠️ Тусламж / Support Тикет" if self.ticket_type == "support" else "🤝 Хамтран ажиллах хүсэлт"
            color = discord.Color.blue() if self.ticket_type == "support" else discord.Color.purple()
            desc = (
                f"Сайн байна уу {user.mention}?\n"
                "Таны хүсэлтийг хүлээн авлаа. **Ариун албаны баг** танд удахгүй хариу өгөх болно."
            )
            embed = discord.Embed(title=title, description=desc, color=color)
            embed.add_field(name="📌 Гарчиг", value=f"```{self.subject.value}```", inline=False)
            embed.add_field(name="📝 Дэлгэрэнгүй", value=f"```{self.details.value}```", inline=False)

        embed.set_thumbnail(url=user.display_avatar.url)
        embed.add_field(name="📌 Статус", value="⏳ Админ хүлээгдэж байна", inline=True)
        embed.add_field(name="👤 Нээсэн хүн", value=user.mention, inline=True)
        embed.set_footer(text="Ариун алба • Ticket System", icon_url=guild.icon.url if guild.icon else None)

        mentions = f"{user.mention} | <@{ADMIN_1_ID}> <@{ADMIN_2_ID}>"
        await ticket_channel.send(content=mentions, embed=embed, view=TicketControls())

        await interaction.response.send_message(
            f"✅ Таны тикет амжилттай нээгдлээ: {ticket_channel.mention}",
            ephemeral=True
        )


# ---------------- 4. СОНГОЛТ ХИЙХ МЕНЮ (DROPDOWN) ----------------
class TicketSelect(Select):
    def __init__(self):
        options = [
            discord.SelectOption(
                label="Support / Тусламж",
                description="Асуух зүйл болон техникийн тусламж авах",
                emoji="🛠️",
                value="support"
            ),
            discord.SelectOption(
                label="Кланд орох",
                description="Кланд элсэх хүсэлт илгээх (14+ нас, 8000₮)",
                emoji="🛡️",
                value="clan"
            ),
            discord.SelectOption(
                label="Хамтран ажиллах",
                description="Түншлэл болон хамтын ажиллагааны санал",
                emoji="🤝",
                value="partner"
            )
        ]
        super().__init__(
            placeholder="🔽 Доорх сонголтуудаас төрлөө сонгоно уу...",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="ticket_select_menu"
        )

    async def callback(self, interaction: discord.Interaction):
        guild = interaction.guild
        user = interaction.user
        category = guild.get_channel(CATEGORY_ID)

        # Давхар тикет нээсэн эсэхийг шалгах
        if category:
            for ch in category.text_channels:
                if ch.topic and f"Owner ID: {user.id}" in ch.topic:
                    return await interaction.response.send_message(
                        f"⚠️ Танд аль хэдийн нээлттэй тикет байна: {ch.mention}\nЭхлээд тэр тикетээ хаасны дараа шинээр нээнэ үү!",
                        ephemeral=True
                    )

        # Маягт бөглөх цонхыг гаргах
        await interaction.response.send_modal(TicketModal(self.values[0]))


class TicketPanelView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())


# ---------------- 5. АДМИН КОМАНДУУД ----------------
@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx):
    embed = discord.Embed(
        title="✨ АРИУН АЛБА — ТИКЕТ СИСТЕМ",
        description=(
            "Та манай серверээс ямар нэгэн тусламж авах, кланд орох эсвэл хамтран ажиллахыг хүсвэл доорх цэснээс сонгоод тикет нээнэ үү.\n\n"
            "🛠️ **Support / Тусламж** — Техникийн болон бусад тусламж\n"
            "🛡️ **Кланд орох** — Кланд элсэх хүсэлт (14+ нас, `8,000₮` хураамжтай)\n"
            "🤝 **Хамтран ажиллах** — Хамтын ажиллагааны санал\n\n"
            "⚠️ *Тикет нээсний дараа **Ариун албаны баг** танд удахгүй хариу өгөх тул түр хүлээнэ үү.*"
        ),
        color=discord.Color.dark_embed()
    )
    embed.set_footer(text="Ариун албаны удирдлага • Хуурамч тикет нээхийг хориглоно")
    await ctx.send(embed=embed, view=TicketPanelView())
    await ctx.message.delete()


@bot.command()
async def add(ctx, member: discord.Member):
    """Тикет сувагт өөр хүн нэмэх (!add @хэрэглэгч)"""
    if ctx.channel.category_id != CATEGORY_ID:
        return await ctx.send("❌ Энэ командыг зөвхөн тикет суваг дотор ашиглана!")
    await ctx.channel.set_permissions(member, read_messages=True, send_messages=True, attach_files=True)
    await ctx.send(f"✅ {member.mention}-ийг энэ тикет сувагт нэмлээ.")


@bot.command()
async def remove(ctx, member: discord.Member):
    """Тикет сувгаас хүн хасах (!remove @хэрэглэгч)"""
    if ctx.channel.category_id != CATEGORY_ID:
        return await ctx.send("❌ Энэ командыг зөвхөн тикет суваг дотор ашиглана!")
    await ctx.channel.set_permissions(member, overwrite=None)
    await ctx.send(f"🚫 {member.mention}-ийг энэ тикет сувгаас хаслаа.")


@bot.event
async def on_ready():
    bot.add_view(TicketPanelView())
    bot.add_view(TicketControls())
    await bot.change_presence(
        activity=discord.Activity(type=discord.ActivityType.watching, name="Ариун албаны тикетүүд")
    )
    print(f"✅ {bot.user} амжилттай аслаа!")

keep_alive()
bot.run(TOKEN)