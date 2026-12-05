import os
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_BOT_TOKEN")
DATABASE_PATH = Path(os.getenv("SNOWBALL_DATABASE_PATH", "snowballs.db"))
EVENT_LOG_CHANNEL_ID = 1484246732438114355
IST = ZoneInfo("Asia/Kolkata")

# Christmas Advent Calendar: 10–25 December 2026.
ADVENT_START = date(2026, 12, 10)
ADVENT_END = date(2026, 12, 25)
ADVENT_REWARDS = {
    10: 10, 11: 10, 12: 15, 13: 15,
    14: 20, 15: 20, 16: 25, 17: 25,
    18: 30, 19: 30, 20: 35, 21: 40,
    22: 45, 23: 50, 24: 75, 25: 100,
}

# Chat economy defaults. A qualifying message must be at least 5 characters.
# One accepted message every 15 seconds; 1 Snowball per 5 accepted messages;
# maximum 20 chat-earned Snowballs per member per day.
MESSAGE_COOLDOWN_SECONDS = 15
MESSAGES_PER_CHAT_REWARD = 5
CHAT_REWARD_AMOUNT = 1
DAILY_CHAT_REWARD_LIMIT = 20
ADVENT_MESSAGE_REQUIREMENT = 10

intents = discord.Intents.default()
intents.message_content = True

class BotsyBot(commands.Bot):
    async def setup_hook(self):
        await self.load_extension("shop")


bot = BotsyBot(command_prefix="!", intents=intents)


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialise_database():
    with get_connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS member_economy (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                snowballs INTEGER NOT NULL DEFAULT 0,
                activity_date TEXT,
                daily_messages INTEGER NOT NULL DEFAULT 0,
                last_accepted_message REAL NOT NULL DEFAULT 0,
                reward_progress INTEGER NOT NULL DEFAULT 0,
                chat_earned_today INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS advent_claims (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                claim_date TEXT NOT NULL,
                reward INTEGER NOT NULL,
                PRIMARY KEY (guild_id, user_id, claim_date)
            )
        """)
        db.commit()


def ensure_member(db, guild_id, user_id):
    db.execute(
        "INSERT OR IGNORE INTO member_economy (guild_id, user_id) VALUES (?, ?)",
        (guild_id, user_id),
    )


def get_member(guild_id, user_id):
    with get_connection() as db:
        ensure_member(db, guild_id, user_id)
        db.commit()
        return db.execute(
            "SELECT * FROM member_economy WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()


def record_qualifying_message(guild_id, user_id, now_timestamp, today):
    """Count a non-spam message and award chat Snowballs when eligible."""
    with get_connection() as db:
        ensure_member(db, guild_id, user_id)
        row = db.execute(
            "SELECT * FROM member_economy WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()

        if row["activity_date"] != today.isoformat():
            daily_messages = 0
            reward_progress = 0
            chat_earned_today = 0
            last_accepted_message = 0
        else:
            daily_messages = row["daily_messages"]
            reward_progress = row["reward_progress"]
            chat_earned_today = row["chat_earned_today"]
            last_accepted_message = row["last_accepted_message"]

        if now_timestamp - last_accepted_message < MESSAGE_COOLDOWN_SECONDS:
            return daily_messages, 0

        daily_messages += 1
        reward_progress += 1
        awarded = 0

        if reward_progress >= MESSAGES_PER_CHAT_REWARD:
            reward_progress = 0
            if chat_earned_today < DAILY_CHAT_REWARD_LIMIT:
                awarded = CHAT_REWARD_AMOUNT
                chat_earned_today += awarded

        db.execute("""
            UPDATE member_economy
            SET activity_date = ?, daily_messages = ?, last_accepted_message = ?,
                reward_progress = ?, chat_earned_today = ?,
                snowballs = snowballs + ?
            WHERE guild_id = ? AND user_id = ?
        """, (
            today.isoformat(), daily_messages, now_timestamp, reward_progress,
            chat_earned_today, awarded, guild_id, user_id,
        ))
        db.commit()
        return daily_messages, awarded


def claim_advent_reward(guild_id, user_id, today):
    if today < ADVENT_START or today > ADVENT_END:
        return False, 0, "The Advent Calendar is not open today."

    reward = ADVENT_REWARDS[today.day]
    with get_connection() as db:
        ensure_member(db, guild_id, user_id)
        row = db.execute(
            "SELECT daily_messages, activity_date FROM member_economy "
            "WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()

        if row["activity_date"] != today.isoformat() or row["daily_messages"] < ADVENT_MESSAGE_REQUIREMENT:
            progress = row["daily_messages"] if row["activity_date"] == today.isoformat() else 0
            return False, 0, (
                f"You need {ADVENT_MESSAGE_REQUIREMENT} qualifying messages today. "
                f"Progress: **{progress}/{ADVENT_MESSAGE_REQUIREMENT}**."
            )

        try:
            db.execute(
                "INSERT INTO advent_claims (guild_id, user_id, claim_date, reward) "
                "VALUES (?, ?, ?, ?)",
                (guild_id, user_id, today.isoformat(), reward),
            )
        except sqlite3.IntegrityError:
            return False, 0, "You have already claimed today's Advent reward."

        db.execute(
            "UPDATE member_economy SET snowballs = snowballs + ? "
            "WHERE guild_id = ? AND user_id = ?",
            (reward, guild_id, user_id),
        )
        db.commit()
        return True, reward, "Reward claimed successfully!"


def build_website_view():
    """Build the Botsy Studios website announcement using Discord Components V2."""
    view = discord.ui.LayoutView(timeout=None)
    container = discord.ui.Container(
        accent_colour=discord.Colour.from_rgb(35, 92, 190)
    )
    container.add_item(discord.ui.TextDisplay("## 🌐 Botsy Studios — Official Website"))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay(
        "Explore Botsy Studios and discover our Discord bot development, "
        "server setup, and custom systems.\n\n"
        "**Your vision. Our creation.**\n\n"
        "[Visit the official website](https://botsystudios.github.io/)"
    ))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
    view.add_item(container)
    return view


def build_status_view(title, body):
    view = discord.ui.LayoutView(timeout=180)
    container = discord.ui.Container(accent_colour=discord.Colour.from_rgb(35, 92, 190))
    container.add_item(discord.ui.TextDisplay(f"## {title}"))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay(body))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
    view.add_item(container)
    return view


async def send_status(interaction, title, body, ephemeral=True):
    await interaction.response.send_message(
        view=build_status_view(title, body),
        ephemeral=ephemeral,
        allowed_mentions=discord.AllowedMentions.none(),
    )


async def log_snowball_management(interaction, action, member, amount, balance):
    channel = bot.get_channel(EVENT_LOG_CHANNEL_ID)
    if channel is None:
        try:
            channel = await bot.fetch_channel(EVENT_LOG_CHANNEL_ID)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            return

    details = (
        f"**Action:** {action}\n"
        f"**Member:** {member.mention} ({member.id})\n"
        f"**Amount:** {amount} Snowballs\n"
        f"**New balance:** {balance} Snowballs\n"
        f"**Admin:** {interaction.user.mention} ({interaction.user.id})"
    )
    try:
        await channel.send(
            view=build_status_view(f"Snowball {action} Log", details),
            allowed_mentions=discord.AllowedMentions.none(),
        )
    except (discord.Forbidden, discord.HTTPException):
        pass


class AdventClaimView(discord.ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=180)
        container = discord.ui.Container(
            accent_colour=discord.Colour.from_rgb(35, 92, 190)
        )
        container.add_item(discord.ui.TextDisplay("## 🎄 Christmas Advent Calendar"))
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay(
            "Send at least **10 qualifying messages today** to unlock your daily "
            "Snowball reward. Chat rewards are earned separately.\n\n"
            "**Starts:** 10 December 2026\n"
            "**Calendar:** 10–25 December 2026\n"
            "**Daily requirement:** 10 messages"
        ))
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.ActionRow(AdventClaimButton()))
        container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
        self.add_item(container)


class AdventClaimButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Claim Today's Reward",
            style=discord.ButtonStyle.primary,
            emoji="🎁",
            custom_id="christmas_advent_claim",
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message(
                "Use the Advent Calendar inside the server.", ephemeral=True
            )
            return

        today = datetime.now(IST).date()
        success, reward, message = claim_advent_reward(
            interaction.guild.id, interaction.user.id, today
        )
        if success:
            await interaction.response.send_message(
                f"🎁 {interaction.user.mention}, you received **{reward} Snowballs**!\n"
                f"Your Advent reward has been added to your balance.",
                ephemeral=True,
                allowed_mentions=discord.AllowedMentions.none(),
            )
        else:
            await interaction.response.send_message(message, ephemeral=True)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user.name} ({bot.user.id})")
    print("Bot is ready!")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} command(s)")
    except Exception as error:
        print(f"Failed to sync commands: {error}")


@bot.command()
async def ping(ctx):
    await ctx.send(view=build_status_view("Botsy Studios — Ping", "Pong! The bot is responding."))


@bot.command()
async def hello(ctx):
    await ctx.send(
        view=build_status_view("Botsy Studios", f"Hello, {ctx.author.display_name}!"),
        allowed_mentions=discord.AllowedMentions.none(),
    )


@bot.tree.command(name="snowballadd", description="Add Snowballs to a member's balance.")
@discord.app_commands.checks.has_permissions(administrator=True)
async def snowballadd(interaction: discord.Interaction, member: discord.Member, amount: discord.app_commands.Range[int, 1, 1000000]):
    if interaction.guild is None:
        await send_status(interaction, "Snowball Management", "Use this command inside the server.")
        return
    with get_connection() as db:
        ensure_member(db, interaction.guild.id, member.id)
        db.execute(
            "UPDATE member_economy SET snowballs = snowballs + ? WHERE guild_id = ? AND user_id = ?",
            (amount, interaction.guild.id, member.id),
        )
        balance = db.execute(
            "SELECT snowballs FROM member_economy WHERE guild_id = ? AND user_id = ?",
            (interaction.guild.id, member.id),
        ).fetchone()["snowballs"]
        db.commit()
    await log_snowball_management(interaction, "Added", member, amount, balance)
    await send_status(interaction, "❄️ Snowballs Added",
        f"Added **{amount} Snowballs** to **{member.display_name}**.\nNew balance: **{balance} Snowballs**.")


@bot.tree.command(name="snowballremove", description="Remove Snowballs from a member's balance.")
@discord.app_commands.checks.has_permissions(administrator=True)
async def snowballremove(interaction: discord.Interaction, member: discord.Member, amount: discord.app_commands.Range[int, 1, 1000000]):
    if interaction.guild is None:
        await send_status(interaction, "Snowball Management", "Use this command inside the server.")
        return
    with get_connection() as db:
        row = db.execute(
            "SELECT snowballs FROM member_economy WHERE guild_id = ? AND user_id = ?",
            (interaction.guild.id, member.id),
        ).fetchone()
        current = row["snowballs"] if row else 0
        if current < amount:
            await send_status(interaction, "Snowball Management",
                f"**{member.display_name}** has only **{current} Snowballs**. No balance change was made.")
            return
        db.execute(
            "UPDATE member_economy SET snowballs = snowballs - ? WHERE guild_id = ? AND user_id = ?",
            (amount, interaction.guild.id, member.id),
        )
        balance = current - amount
        db.commit()
    await log_snowball_management(interaction, "Removed", member, amount, balance)
    await send_status(interaction, "❄️ Snowballs Removed",
        f"Removed **{amount} Snowballs** from **{member.display_name}**.\nNew balance: **{balance} Snowballs**.")


@bot.tree.command(name="snowballs", description="Check your Snowball balance.")
async def snowballs(interaction: discord.Interaction):
    if interaction.guild is None:
        await send_status(interaction, "❄️ Snowball Balance", "Use this command inside the server.")
        return
    row = get_member(interaction.guild.id, interaction.user.id)
    await send_status(interaction, "❄️ Snowball Balance",
        f"You currently have **{row['snowballs']} Snowballs**.")


@bot.tree.command(name="advent", description="Open the Christmas Advent Calendar.")
async def advent(interaction: discord.Interaction):
    if interaction.guild is None:
        await send_status(interaction, "Christmas Advent Calendar", "Use this command inside the server.")
        return

    today = datetime.now(IST).date()
    if today < ADVENT_START:
        message = (
            "🎄 The Christmas Advent Calendar starts on **10 December 2026**. "
            "You can already earn Snowballs by chatting!"
        )
        await send_status(interaction, "Christmas Advent Calendar", message)
        return
    if today > ADVENT_END:
        await send_status(interaction, "Christmas Advent Calendar",
            "The 2026 Christmas Advent Calendar ended on 25 December.")
        return

    row = get_member(interaction.guild.id, interaction.user.id)
    progress = row["daily_messages"] if row["activity_date"] == today.isoformat() else 0
    claimed = False
    with get_connection() as db:
        claimed = db.execute(
            "SELECT 1 FROM advent_claims WHERE guild_id = ? AND user_id = ? AND claim_date = ?",
            (interaction.guild.id, interaction.user.id, today.isoformat()),
        ).fetchone() is not None

    reward = ADVENT_REWARDS[today.day]
    status = (
        "✅ Today's reward has already been claimed."
        if claimed else
        f"📨 Your progress: **{progress}/{ADVENT_MESSAGE_REQUIREMENT} messages**\n"
        f"🎁 Today's reward: **{reward} Snowballs**"
    )
    view = AdventClaimView()
    calendar_view = discord.ui.LayoutView(timeout=180)
    container = discord.ui.Container(accent_colour=discord.Colour.from_rgb(35, 92, 190))
    container.add_item(discord.ui.TextDisplay("## 🎄 Christmas Advent Calendar"))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay(
        f"**Starts:** 10 December 2026\n**Your status:** {status}"
    ))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.ActionRow(AdventClaimButton()))
    container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
    calendar_view.add_item(container)
    await interaction.response.send_message(
        view=calendar_view, ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )


@bot.event
async def on_message(message):
    if message.author.bot or message.guild is None:
        return

    # Keep the existing website keyword response.
    if re.search(r"\bwebsite\b", message.content, re.IGNORECASE):
        await message.channel.send(
            view=build_website_view(),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    # Ignore commands, empty messages, and very short messages for the economy.
    is_command = message.content.startswith("!")
    content = message.content.strip()
    if not is_command and len(content) >= 5:
        now = datetime.now(IST)
        daily_count, awarded = record_qualifying_message(
            message.guild.id,
            message.author.id,
            now.timestamp(),
            now.date(),
        )
        if awarded:
            try:
                await message.author.send(
                    f"❄️ You earned **{awarded} Snowball** from chatting! "
                    f"Your accepted messages today: **{daily_count}**."
                )
            except discord.Forbidden:
                pass

    await bot.process_commands(message)


if __name__ == "__main__":
    initialise_database()
    if not TOKEN:
        raise ValueError(
            "DISCORD_BOT_TOKEN is missing. Add it to your environment variables."
        )
    bot.run(TOKEN)
