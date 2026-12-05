import os
import random
import sqlite3
from pathlib import Path

import discord
from discord import app_commands
from discord.ext import commands

DATABASE_PATH = Path(os.getenv("SNOWBALL_DATABASE_PATH", "snowballs.db"))

# Prices are editable with /shopsetprice. Role IDs are configured later by admins.
ITEMS = [
    ("snowflake_role", "Roles", "Snowflake Role", "An exclusive snowflake role.", 40, "Common", "role"),
    ("santas_helper", "Roles", "Santa's Helper", "A festive helper role.", 80, "Uncommon", "role"),
    ("christmas_elite", "Roles", "Christmas Elite", "A premium Christmas role.", 150, "Rare", "role"),
    ("snowman_role", "Roles", "Snowman Role", "A snowman-themed role.", 60, "Common", "role"),
    ("christmas_legend", "Roles", "Christmas Legend", "A high-rarity festive role.", 300, "Epic", "role"),
    ("gift_collector", "Roles", "Gift Collector", "A role for event collectors.", 120, "Uncommon", "role"),

    # Gift containers never appear in the prize pool.
    ("small_gift", "Gifts", "Small Gift", "A small mystery prize.", 35, "Common", "gift"),
    ("christmas_box", "Gifts", "Christmas Box", "A better chance at valuable prizes.", 75, "Uncommon", "gift"),
    ("premium_gift", "Gifts", "Premium Gift", "A stronger chance at rare prizes.", 150, "Rare", "gift"),
    ("santa_mystery_box", "Gifts", "Santa's Mystery Box", "A high-tier mystery reward.", 250, "Epic", "gift"),
    ("legendary_gift", "Gifts", "Legendary Gift", "The strongest rarity odds.", 400, "Legendary", "gift"),

    # Custom Server rewards are fulfilled by staff after purchase.
    ("custom_role", "Custom Server", "Custom Role", "Request a personal server role.", 150, "Uncommon", "manual"),
    ("custom_role_colour", "Custom Server", "Custom Role Colour", "Request a custom role colour.", 100, "Common", "manual"),
    ("custom_voice_channel", "Custom Server", "Custom Voice Channel", "Request a personal voice channel.", 300, "Rare", "manual"),
    ("custom_text_channel", "Custom Server", "Custom Text Channel", "Request a personal text channel.", 300, "Rare", "manual"),
    ("custom_server_package", "Custom Server", "Custom Server Package", "Request a bundle of server customisations.", 700, "Epic", "manual"),

    # Special Items are intentionally expensive and difficult to roll.
    ("lucky_charm", "Special Items", "Lucky Charm", "A rare event collectible.", 200, "Epic", "manual"),
    ("snowball_booster", "Special Items", "Snowball Booster", "A special Snowball-earning perk.", 300, "Epic", "manual"),
    ("secret_reward", "Special Items", "Secret Reward", "A rare surprise fulfilled by staff.", 500, "Legendary", "manual"),
    ("vip_pass", "Special Items", "VIP Pass", "An extremely rare event privilege.", 900, "Legendary", "manual"),
]

CATEGORIES = ["Roles", "Gifts", "Custom Server", "Special Items"]
# Snowball consolation chance decreases as gift value increases.
GIFT_SNOWBALL_CHANCES = {
    "small_gift": 65,
    "christmas_box": 35,
    "premium_gift": 15,
    "santa_mystery_box": 5,
    "legendary_gift": 1,
}
GIFT_SNOWBALL_REWARDS = {
    "small_gift": (15, 30),
    "christmas_box": (35, 60),
    "premium_gift": (75, 125),
    "santa_mystery_box": (150, 250),
    "legendary_gift": (300, 500),
}
GIFT_ODDS = {
    "small_gift": {"Common": 70, "Uncommon": 22, "Rare": 7, "Epic": 0.9, "Legendary": 0.1},
    "christmas_box": {"Common": 50, "Uncommon": 30, "Rare": 15, "Epic": 4.5, "Legendary": 0.5},
    "premium_gift": {"Common": 30, "Uncommon": 30, "Rare": 25, "Epic": 13, "Legendary": 2},
    "santa_mystery_box": {"Common": 20, "Uncommon": 25, "Rare": 28, "Epic": 22, "Legendary": 5},
    "legendary_gift": {"Common": 10, "Uncommon": 20, "Rare": 30, "Epic": 30, "Legendary": 10},
}


def connect():
    db = sqlite3.connect(DATABASE_PATH)
    db.row_factory = sqlite3.Row
    return db


def initialise_shop():
    with connect() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS shop_items (
                item_id TEXT PRIMARY KEY, category TEXT NOT NULL, name TEXT NOT NULL,
                description TEXT NOT NULL, price INTEGER NOT NULL, rarity TEXT NOT NULL,
                reward_type TEXT NOT NULL, role_id INTEGER,
                enabled INTEGER NOT NULL DEFAULT 1
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS shop_purchases (
                id INTEGER PRIMARY KEY AUTOINCREMENT, guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL, item_id TEXT NOT NULL, price INTEGER NOT NULL,
                reward_item_id TEXT, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        db.execute("""
            CREATE TABLE IF NOT EXISTS shop_settings (
                setting_key TEXT PRIMARY KEY, setting_value TEXT NOT NULL
            )
        """)
        for item in ITEMS:
            db.execute("""
                INSERT OR IGNORE INTO shop_items
                (item_id, category, name, description, price, rarity, reward_type)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, item)
        log_id = os.getenv("SHOP_LOG_CHANNEL_ID")
        if log_id:
            db.execute(
                "INSERT OR IGNORE INTO shop_settings (setting_key, setting_value) VALUES ('log_channel_id', ?)",
                (log_id,),
            )
        panel_id = os.getenv("SHOP_PANEL_CHANNEL_ID") or "1578709933023821875"
        db.execute(
            "INSERT OR IGNORE INTO shop_settings (setting_key, setting_value) VALUES ('panel_channel_id', ?)",
            (panel_id,),
        )
        db.commit()


def shop_status_view(title, body):
    view = discord.ui.LayoutView(timeout=180)
    container = discord.ui.Container(
        accent_colour=discord.Colour.from_rgb(35, 92, 190)
    )
    container.add_item(discord.ui.TextDisplay(f"## {title}"))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay(body))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
    view.add_item(container)
    return view


async def send_shop_status(interaction, title, body):
    await interaction.response.send_message(
        view=shop_status_view(title, body),
        ephemeral=True,
        allowed_mentions=discord.AllowedMentions.none(),
    )


def get_item(item_id):
    with connect() as db:
        return db.execute(
            "SELECT * FROM shop_items WHERE item_id = ? AND enabled = 1", (item_id,)
        ).fetchone()


def get_log_channel_id():
    with connect() as db:
        row = db.execute(
            "SELECT setting_value FROM shop_settings WHERE setting_key = 'log_channel_id'"
        ).fetchone()
        return int(row["setting_value"]) if row else None


def choose_gift_prize(gift_id):
    odds = GIFT_ODDS.get(gift_id)
    if not odds:
        return None

    # Custom Role Colour remains directly purchasable, but is not a mystery-gift prize.
    with connect() as db:
        rows = db.execute("""
            SELECT * FROM shop_items
            WHERE enabled = 1 AND category != 'Gifts'
              AND item_id != 'custom_role_colour'
              AND (reward_type != 'role' OR role_id IS NOT NULL)
        """).fetchall()

    eligible = [row for row in rows if odds.get(row["rarity"], 0) > 0]
    if random.uniform(0, 100) < GIFT_SNOWBALL_CHANCES.get(gift_id, 0):
        low, high = GIFT_SNOWBALL_REWARDS[gift_id]
        amount = random.randint(low, high)
        return {
            "item_id": "snowballs_reward",
            "name": f"{amount} Snowballs",
            "rarity": "Snowballs",
            "reward_type": "snowballs",
            "snowballs": amount,
        }

    if not eligible:
        return None
    rarities = ["Common", "Uncommon", "Rare", "Epic", "Legendary"]
    available = [r for r in rarities if any(x["rarity"] == r for x in eligible)]
    chosen = random.choices(available, weights=[odds[r] for r in available], k=1)[0]
    return random.choice([x for x in eligible if x["rarity"] == chosen])


async def send_purchase_log(bot, guild, buyer, purchased, price, reward=None):
    channel_id = get_log_channel_id()
    if not channel_id:
        return
    channel = guild.get_channel(channel_id)
    if channel is None:
        try:
            channel = await bot.fetch_channel(channel_id)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            return
    view = discord.ui.LayoutView(timeout=None)
    container = discord.ui.Container(
        accent_colour=discord.Colour.from_rgb(35, 92, 190)
    )
    container.add_item(discord.ui.TextDisplay("## 🎄 Christmas Shop Purchase"))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay(
        f"**Member:** {buyer.mention} ({buyer.id})\n"
        f"**Purchased:** {purchased['name']}\n"
        f"**Cost:** {price} Snowballs"
    ))
    if reward:
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay(
            f"**Gift Prize:** {reward['name']} ({reward['rarity']})"
        ))
    container.add_item(discord.ui.Separator())
    container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
    view.add_item(container)
    try:
        await channel.send(view=view, allowed_mentions=discord.AllowedMentions.none())
    except (discord.Forbidden, discord.HTTPException):
        pass


class CategorySelect(discord.ui.Select):
    def __init__(self, parent):
        self.parent_view = parent
        emojis = {"Roles": "🏷️", "Gifts": "🎁", "Custom Server": "🏠", "Special Items": "⭐"}
        super().__init__(
            placeholder="Choose a shop category",
            options=[
                discord.SelectOption(label=c, emoji=emojis[c], default=(c == parent.category))
                for c in CATEGORIES
            ],
        )

    async def callback(self, interaction: discord.Interaction):
        view = ShopView(interaction.user.id, self.values[0])
        view.bot = self.parent_view.bot
        await interaction.response.edit_message(view=view)


class ItemSelect(discord.ui.Select):
    def __init__(self, parent):
        self.parent_view = parent
        with connect() as db:
            rows = db.execute(
                "SELECT * FROM shop_items WHERE category = ? AND enabled = 1 ORDER BY price",
                (parent.category,),
            ).fetchall()
        options = [
            discord.SelectOption(
                label=f"{r['name']} — {r['price']} Snowballs"[:100],
                value=r["item_id"],
                description=f"{r['rarity']} • {r['description']}"[:100],
                default=(r["item_id"] == parent.selected_item_id),
            )
            for r in rows[:25]
        ]
        if not options:
            options = [discord.SelectOption(label="No items available", value="none")]
        super().__init__(
            placeholder="Choose an item",
            options=options,
            disabled=(options[0].value == "none"),
        )

    async def callback(self, interaction: discord.Interaction):
        view = ShopView(
            interaction.user.id, self.parent_view.category, self.values[0]
        )
        view.bot = self.parent_view.bot
        await interaction.response.edit_message(view=view)


class PurchaseButton(discord.ui.Button):
    def __init__(self, parent):
        self.parent_view = parent
        super().__init__(
            label="Purchase Selected Item",
            style=discord.ButtonStyle.success,
            emoji="🛒",
            disabled=(parent.selected_item_id is None),
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.parent_view.user_id:
            await interaction.response.send_message(
                "This shop menu belongs to another member.", ephemeral=True
            )
            return
        item = get_item(self.parent_view.selected_item_id)
        if item is None or interaction.guild is None:
            await interaction.response.send_message(
                "That item is unavailable. Please reopen /shop.", ephemeral=True
            )
            return

        member = interaction.user
        role = None
        if item["reward_type"] == "role":
            if not item["role_id"]:
                await interaction.response.send_message(
                    "This role is not configured yet. An administrator must link its role ID first.",
                    ephemeral=True,
                )
                return
            role = interaction.guild.get_role(int(item["role_id"]))
            if role is None:
                await interaction.response.send_message(
                    "The linked role no longer exists. No Snowballs were charged.",
                    ephemeral=True,
                )
                return
            if role in member.roles:
                await interaction.response.send_message(
                    "You already own this role. No Snowballs were charged.", ephemeral=True
                )
                return

        prize = choose_gift_prize(item["item_id"]) if item["reward_type"] == "gift" else None
        if item["reward_type"] == "gift" and prize is None:
            await interaction.response.send_message(
                "There are no eligible prizes configured. No Snowballs were charged.",
                ephemeral=True,
            )
            return
        if prize and prize["reward_type"] == "role":
            role = interaction.guild.get_role(int(prize["role_id"]))
            if role is None or role in member.roles:
                await interaction.response.send_message(
                    "The selected role prize cannot be granted right now. No Snowballs were charged.",
                    ephemeral=True,
                )
                return

        with connect() as db:
            balance = db.execute(
                "SELECT snowballs FROM member_economy WHERE guild_id = ? AND user_id = ?",
                (interaction.guild.id, member.id),
            ).fetchone()
            current = balance["snowballs"] if balance else 0
            if current < item["price"]:
                await interaction.response.send_message(
                    f"You need {item['price']} Snowballs, but you have {current}.",
                    ephemeral=True,
                )
                return
            db.execute(
                "UPDATE member_economy SET snowballs = snowballs - ? WHERE guild_id = ? AND user_id = ?",
                (item["price"], interaction.guild.id, member.id),
            )
            db.execute("""
                INSERT INTO shop_purchases (guild_id, user_id, item_id, price, reward_item_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                interaction.guild.id, member.id, item["item_id"], item["price"],
                (f"snowballs_{prize['snowballs']}" if prize and prize["reward_type"] == "snowballs"
                 else prize["item_id"] if prize else None),
            ))
            if prize and prize["reward_type"] == "snowballs":
                db.execute(
                    "UPDATE member_economy SET snowballs = snowballs + ? WHERE guild_id = ? AND user_id = ?",
                    (prize["snowballs"], interaction.guild.id, member.id),
                )
            db.commit()

        role_to_grant = role if (
            item["reward_type"] == "role" or (prize and prize["reward_type"] == "role")
        ) else None
        if role_to_grant:
            try:
                await member.add_roles(role_to_grant, reason="Christmas Shop purchase")
            except (discord.Forbidden, discord.HTTPException):
                with connect() as db:
                    db.execute(
                        "UPDATE member_economy SET snowballs = snowballs + ? WHERE guild_id = ? AND user_id = ?",
                        (item["price"], interaction.guild.id, member.id),
                    )
                    db.execute(
                        "DELETE FROM shop_purchases WHERE id = (SELECT MAX(id) FROM shop_purchases WHERE guild_id = ? AND user_id = ?)",
                        (interaction.guild.id, member.id),
                    )
                    db.commit()
                await interaction.response.send_message(
                    "I couldn't grant that role. Your Snowballs were refunded. Check the bot's role permissions.",
                    ephemeral=True,
                )
                return

        await send_purchase_log(
            self.parent_view.bot, interaction.guild, member, item, item["price"], prize
        )
        if prize:
            if prize["reward_type"] == "role":
                result = f"Your gift contained **{prize['name']}** ({prize['rarity']}); the role has been added."
            elif prize["reward_type"] == "snowballs":
                result = f"Your gift contained **{prize['snowballs']} Snowballs**. They have been added to your balance!"
            else:
                result = (
                    f"Your gift contained **{prize['name']}** ({prize['rarity']}). "
                    "Staff will arrange this reward."
                )
        elif item["reward_type"] == "role":
            result = f"Your **{item['name']}** role has been added."
        else:
            result = (
                f"Your **{item['name']}** purchase is confirmed. "
                "Staff will arrange the customisation or special reward."
            )
        await interaction.response.send_message(
            f"✅ Purchase successful!\n{result}\nSpent: **{item['price']} Snowballs**",
            ephemeral=True,
        )


class ShopView(discord.ui.LayoutView):
    def __init__(self, user_id, category="Roles", selected_item_id=None):
        super().__init__(timeout=180)
        self.user_id = user_id
        self.category = category
        self.selected_item_id = selected_item_id
        self.bot = None
        container = discord.ui.Container(
            accent_colour=discord.Colour.from_rgb(35, 92, 190)
        )
        container.add_item(discord.ui.TextDisplay("## 🎄 Botsy Studios — Christmas Shop"))
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay(
            "Four categories. Spend Snowballs on festive rewards.\n"
            "Gifts can award prizes from Roles, Custom Server or Special Items; Gifts never award another Gift."
        ))
        container.add_item(discord.ui.Separator())
        with connect() as db:
            rows = db.execute(
                "SELECT * FROM shop_items WHERE category = ? AND enabled = 1 ORDER BY price",
                (category,),
            ).fetchall()
        lines = []
        for row in rows:
            pending = " • Role ID needed" if row["reward_type"] == "role" and not row["role_id"] else ""
            lines.append(
                f"**{row['name']}** — {row['price']} ❄️\n"
                f"{row['rarity']} • {row['description']}{pending}"
            )
        container.add_item(discord.ui.TextDisplay(
            "\n".join(lines) if lines else "No items available in this category."
        ))
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.ActionRow(CategorySelect(self)))
        container.add_item(discord.ui.ActionRow(ItemSelect(self)))
        container.add_item(discord.ui.ActionRow(PurchaseButton(self)))
        container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
        self.add_item(container)


class ShopPanelOpenButton(discord.ui.Button):
    def __init__(self):
        super().__init__(
            label="Open Christmas Shop",
            style=discord.ButtonStyle.primary,
            emoji="🛍️",
            custom_id="botsy_christmas_shop:open",
        )

    async def callback(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use the shop inside the server.", ephemeral=True)
            return
        view = ShopView(interaction.user.id)
        view.bot = interaction.client
        await interaction.response.send_message(view=view, ephemeral=True)


class ShopPanelView(discord.ui.LayoutView):
    def __init__(self):
        super().__init__(timeout=None)
        container = discord.ui.Container(
            accent_colour=discord.Colour.from_rgb(35, 92, 190)
        )
        container.add_item(discord.ui.TextDisplay("## 🎄 Botsy Studios — Christmas Shop"))
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.TextDisplay(
            "Spend your Snowballs on festive rewards! Browse Roles, Gifts, Custom Server "
            "and Special Items. Gifts can contain prizes from the other categories."
        ))
        container.add_item(discord.ui.Separator())
        container.add_item(discord.ui.ActionRow(ShopPanelOpenButton()))
        container.add_item(discord.ui.TextDisplay("Powered by **Botsy Studios**"))
        self.add_item(container)


class ChristmasShop(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.panel_view = ShopPanelView()
        self.bot.add_view(self.panel_view)

    @commands.Cog.listener()
    async def on_ready(self):
        with connect() as db:
            row = db.execute(
                "SELECT setting_value FROM shop_settings WHERE setting_key = 'panel_channel_id'"
            ).fetchone()
            saved = db.execute(
                "SELECT setting_value FROM shop_settings WHERE setting_key = 'panel_message_id'"
            ).fetchone()
        if not row:
            return
        channel_id = int(row["setting_value"])
        channel = self.bot.get_channel(channel_id)
        if channel is None:
            try:
                channel = await self.bot.fetch_channel(channel_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                return
        message = None
        if saved:
            try:
                message = await channel.fetch_message(int(saved["setting_value"]))
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                message = None
        try:
            if message:
                await message.edit(view=self.panel_view)
            else:
                message = await channel.send(view=self.panel_view)
                with connect() as db:
                    db.execute(
                        "INSERT INTO shop_settings (setting_key, setting_value) VALUES ('panel_message_id', ?) "
                        "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value",
                        (str(message.id),),
                    )
                    db.commit()
        except (discord.Forbidden, discord.HTTPException):
            return

    @app_commands.command(name="shop", description="Browse the Christmas Snowball shop.")
    async def shop(self, interaction: discord.Interaction):
        if interaction.guild is None:
            await interaction.response.send_message("Use the shop inside the server.", ephemeral=True)
            return
        view = ShopView(interaction.user.id)
        view.bot = self.bot
        await interaction.response.send_message(view=view, ephemeral=True)

    @app_commands.command(name="shopsetlogchannel", description="Set the Christmas Shop purchase-log channel.")
    @app_commands.checks.has_permissions(administrator=True)
    async def shopsetlogchannel(self, interaction: discord.Interaction, channel: discord.TextChannel):
        with connect() as db:
            db.execute(
                "INSERT INTO shop_settings (setting_key, setting_value) VALUES ('log_channel_id', ?) "
                "ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value",
                (str(channel.id),),
            )
            db.commit()
        await send_shop_status(interaction, "Purchase Log Channel Updated",
            f"Purchase logs will be sent to {channel.mention}.")

    @app_commands.command(name="shopsetprice", description="Change the Snowball price of a shop item.")
    @app_commands.checks.has_permissions(administrator=True)
    async def shopsetprice(self, interaction: discord.Interaction, item_id: str, price: app_commands.Range[int, 1, 1000000]):
        with connect() as db:
            cursor = db.execute(
                "UPDATE shop_items SET price = ? WHERE item_id = ?",
                (price, item_id.lower()),
            )
            db.commit()
        if cursor.rowcount == 0:
            await send_shop_status(interaction, "Shop Price Not Updated",
                "Unknown item ID. Use /shopitems to view valid item IDs.")
        else:
            await send_shop_status(interaction, "Shop Price Updated",
                f"Updated **{item_id}** to **{price} Snowballs**.")

    @app_commands.command(name="shopsetrole", description="Link a Discord role to a Roles shop item.")
    @app_commands.checks.has_permissions(administrator=True)
    async def shopsetrole(self, interaction: discord.Interaction, item_id: str, role: discord.Role):
        with connect() as db:
            cursor = db.execute(
                "UPDATE shop_items SET role_id = ? WHERE item_id = ? AND reward_type = 'role'",
                (role.id, item_id.lower()),
            )
            db.commit()
        if cursor.rowcount == 0:
            await send_shop_status(interaction, "Role Not Linked",
                "Unknown role item ID. Use /shopitems to view valid item IDs.")
        else:
            await send_shop_status(interaction, "Shop Role Linked",
                f"Linked **{item_id}** to {role.mention}.")

    @app_commands.command(name="shopitems", description="View shop item IDs and setup status.")
    @app_commands.checks.has_permissions(administrator=True)
    async def shopitems(self, interaction: discord.Interaction):
        with connect() as db:
            rows = db.execute(
                "SELECT item_id, category, name, price, rarity, reward_type, role_id FROM shop_items ORDER BY category, price"
            ).fetchall()
        lines = [
            f"{r['item_id']} — {r['name']} — {r['price']} Snowballs — {r['rarity']} — "
            + (f"role ID: {r['role_id']}" if r["reward_type"] == "role" else r["reward_type"])
            for r in rows
        ]
        await send_shop_status(interaction, "Christmas Shop Items",
            "\n".join(lines)[:3800] or "No shop items found.")

    @app_commands.command(name="shoppurchases", description="View the latest Christmas Shop purchases.")
    @app_commands.checks.has_permissions(administrator=True)
    async def shoppurchases(self, interaction: discord.Interaction):
        with connect() as db:
            rows = db.execute("""
                SELECT p.user_id, p.item_id, p.price, p.reward_item_id, p.created_at,
                       i.name AS item_name, r.name AS reward_name
                FROM shop_purchases p
                LEFT JOIN shop_items i ON i.item_id = p.item_id
                LEFT JOIN shop_items r ON r.item_id = p.reward_item_id
                WHERE p.guild_id = ? ORDER BY p.id DESC LIMIT 10
            """, (interaction.guild_id,)).fetchall()
        if not rows:
            message = "No purchases have been recorded yet."
        else:
            message = "\n".join(
                f"<@{r['user_id']}> — **{r['item_name'] or r['item_id']}** "
                f"({r['price']} Snowballs)"
                + (f" → **{r['reward_name']}**" if r["reward_name"] else
                   f" → **{r['reward_item_id'].replace('snowballs_', '')} Snowballs**"
                   if r["reward_item_id"] and r["reward_item_id"].startswith("snowballs_") else "")
                + f" • {r['created_at']}"
                for r in rows
            )
        await send_shop_status(interaction, "Recent Christmas Shop Purchases",
            message[:3800])


async def setup(bot):
    initialise_shop()
    await bot.add_cog(ChristmasShop(bot))
