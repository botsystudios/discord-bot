import os
import re

import discord
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv("DISCORD_BOT_TOKEN")

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)


@bot.event
async def on_ready():
    print(f"Logged in as {bot.user.name} ({bot.user.id})")
    print("Bot is ready!")
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} command(s)")
    except Exception as e:
        print(f"Failed to sync commands: {e}")


@bot.command()
async def ping(ctx):
    await ctx.send("Pong!")


@bot.command()
async def hello(ctx):
    await ctx.send(f"Hello, {ctx.author.mention}!")


def build_website_view():
    """Build the Botsy Studios website announcement using Discord Components V2."""
    view = discord.ui.LayoutView(timeout=None)

    container = discord.ui.Container(
        accent_colour=discord.Colour.from_rgb(35, 92, 190)
    )
    container.add_item(
        discord.ui.TextDisplay("## 🌐 Botsy Studios — Official Website")
    )
    container.add_item(discord.ui.Separator())
    container.add_item(
        discord.ui.TextDisplay(
            "Explore Botsy Studios and discover our Discord bot development, "
            "server setup, and custom systems.\n\n"
            "**Your vision. Our creation.**\n\n"
            "[Visit the official website](https://botsystudios.github.io/)"
        )
    )
    container.add_item(discord.ui.Separator())
    container.add_item(
        discord.ui.TextDisplay("Powered by **Botsy Studios**")
    )

    view.add_item(container)
    return view


@bot.event
async def on_message(message):
    if message.author.bot:
        return

    # Respond when "website" appears as a standalone word, regardless of case.
    if re.search(r"\bwebsite\b", message.content, re.IGNORECASE):
        await message.channel.send(
            view=build_website_view(),
            allowed_mentions=discord.AllowedMentions.none(),
        )

    await bot.process_commands(message)


if __name__ == "__main__":
    if not TOKEN:
        raise ValueError(
            "DISCORD_BOT_TOKEN is missing. Add it to your environment variables."
        )
    bot.run(TOKEN)
