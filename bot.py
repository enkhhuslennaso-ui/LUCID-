import discord
from discord.ext import commands
from discord.ui import View, Select, Button
import datetime
import io
from flask import Flask
from threading import Thread

# ================= ТОХИРГОО =================
# Доорх "ТАНЫ_БОТНЫ_ТОКЕН" гэсэн хэсэгт Discord Developer Portal-аас авсан токеноо хашилтанд (") хийж бичнэ үү
TOKEN = "ТАНЫ_БОТНЫ_ТОКЕН"

CATEGORY_ID = 1571213412032188626      
LOG_CHANNEL_ID = 1571216472095727716   

ADMIN_1_ID = 1576093865046184016       
ADMIN_2_ID = 1571435945813614612       
# ============================================

# --- FLASK СЕРВЕР (Render 24/7 ажиллах зориулалттай) ---
app = Flask('')

@app.route('/')
def home():
    return "Bot is running 24/7!"

def run_flask():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()
# --------------------------------------------------------

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# ---------------- 1. ТИКЕТ ДОТОРХ ТОВЧНУУД (CLAIM & CLOSE) ----------------
class TicketControls(View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="🙋‍♂️ Claim (Хариуцах)", style=discord.ButtonStyle.success, custom_id="claim_ticket")
    async def claim_button(self, interaction: discord.Interaction, button: Button):
        if not interaction.user.guild_permissions.manage_channels and interaction.user.id not in [ADMIN_1_ID, ADMIN_2_ID]:
            return await interaction.response.send_message("❌ Зөвхөн админ энэ тикетийг хариуцаж авна!", ephemeral=True)

        button.disabled = True
        button.label = f"Хариуцсан: {interaction.user.display_name}"
        await interaction.message.edit(view=self)
        await interaction.response.send_message(f"✅ Энэ тикетийг {interaction.user.mention} хариуцаж авлаа!")

    @discord.ui.button(label="🔒 Close (Хаах)", style=discord.ButtonStyle.danger, custom_id="close_ticket")
    async def close_button(self, interaction: discord.Interaction, button: Button):
        await interaction.response.send_message("⏳ Тикетийг хааж, лог бэлтгэж байна... (Түр хүлээнэ үү)")
        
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
            embed.add_field(name="Тикетийн нэр", value=channel.name, inline=True)
            embed.add_field(name="Хаасан хүн", value=interaction.user.mention, inline=True)
            embed.add_field(name="Хаагдсан цаг (UB)", value=now_ub.strftime("%Y-%m-%d %H:%M:%S"), inline=False)
            
            await log_channel.send(embed=embed, file=log_file)

        await discord.utils.sleep_until(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=3))
        await channel.delete()


# ---------------- 2. СОНГОЛТ ХИЙХ МЕНЮ (DROPDOWN) ----------------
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
                description="Кланд элсэх хүсэлт илгээх (14+ нас)",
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
        
        if not category:
            return await interaction.response.send_message("❌ Category ID буруу байна! Админд хандана уу.", ephemeral=True)

        choice = self.values[0]
        
        if choice == "support":
            channel_name = f"support-{user.name}"
            title = "🛠️ Тусламж / Support Тикет"
            desc = f"Сайн байна уу {user.mention}?\n\nТанд ямар тусламж хэрэгтэй байгаа талаар дэлгэрэнгүй бичиж үлдээнэ үү. **Ариун албаны баг** танд удахгүй хариу өгөх болно."
            color = discord.Color.blue()
            
        elif choice == "clan":
            channel_name = f"clan-{user.name}"
            title = "🛡️ Кланд орох хүсэлт"
            desc = (
                f"Сайн байна уу {user.mention}! Кланд орох хүсэлт илгээсэнд баярлалаа.\n\n"
                "**📋 Кланд орох шаардлага ба журам:**\n"
                "• **Насны хязгаар:** 14 наснаас дээш байх.\n"
                "• **Элсэлтийн хураамж:** `8,000₮`\n"
                "• **Тусгай нөхцөл:** Хэрэв **14-өөс доош настай** бол таны тоглолтын чадвар (skill)-аас хамаарч үнэ хэмжигдэнэ.\n\n"
                "👉 Өөрийн нас, тоглодог тоглоом/ID болон мэдээллээ бичнэ үү. **Ариун албаны баг** танд удахгүй хариу өгөх болно."
            )
            color = discord.Color.gold()
            
        elif choice == "partner":
            channel_name = f"partner-{user.name}"
            title = "🤝 Хамтран ажиллах хүсэлт"
            desc = f"Сайн байна уу {user.mention}?\n\nХамтран ажиллах саналаа дэлгэрэнгүй бичиж үлдээнэ үү. **Ариун албаны баг** тун удахгүй тантай холбогдох болно."
            color = discord.Color.purple()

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

        ticket_channel = await guild.create_text_channel(
            name=channel_name,
            category=category,
            overwrites=overwrites
        )

        embed = discord.Embed(title=title, description=desc, color=color)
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


class TicketPanelView(View):
    def __init__(self):
        super().__init__(timeout=None)
        self.add_item(TicketSelect())


@bot.command()
@commands.has_permissions(administrator=True)
async def panel(ctx):
    embed = discord.Embed(
        title="✨ АРИУН АЛБА — ТИКЕТ СИСТЕМ",
        description=(
            "Та манай серверээс ямар нэгэн тусламж авах, кланд орох эсвэл хамтран ажиллахыг хүсвэл доорх цэснээс сонгоод тикет нээнэ үү.\n\n"
            "🛠️ **Support / Тусламж** — Техникийн болон бусад тусламж\n"
            "🛡️ **Кланд орох** — Кланд элсэх хүсэлт (14+ нас, хураамжтай)\n"
            "🤝 **Хамтран ажиллах** — Хамтын ажиллагааны санал\n\n"
            "⚠️ *Тикет нээсний дараа **Ариун албаны баг** танд удахгүй хариу өгөх тул түр хүлээнэ үү.*"
        ),
        color=discord.Color.dark_embed()
    )
    embed.set_footer(text="Ариун албаны удирдлага")
    await ctx.send(embed=embed, view=TicketPanelView())
    await ctx.message.delete()


@bot.event
async def on_ready():
    bot.add_view(TicketPanelView())
    bot.add_view(TicketControls())
    print(f"✅ {bot.user} амжилттай аслаа!")

keep_alive()
bot.run(TOKEN)
