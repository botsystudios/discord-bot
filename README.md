# Botsy Studios Discord Bot

A Python Discord bot using discord.py 2.6.4.

## Current features

- `!ping` and `!hello` prefix commands.
- Automatic Botsy Studios website announcement when a message contains the word "website".
- Persistent Snowball balance stored in SQLite.
- Chat rewards: one Snowball for every five qualifying messages, with a 15-second per-member message cooldown and a maximum of 20 chat-earned Snowballs per day.
- Christmas Advent Calendar from 10–25 December 2026. Members open `/advent`, send at least 10 qualifying messages that day, and press the claim button to receive that day's Snowball reward.
- `/snowballs` displays the member's Snowball balance.

## Christmas Shop

- `/shop` opens the interactive four-category shop: Roles, Gifts, Custom Server, and Special Items.
- Gifts roll a rarity-weighted prize from Roles, Custom Server, or Special Items. Gift products are never included in the prize pool.
- Higher-tier gifts have improved odds for higher-rarity prizes. Special Items are Epic or Legendary and remain difficult to obtain.
- Role products require their Discord role IDs to be configured before purchase. Custom Server and staff-fulfilled Special Items are recorded for staff fulfilment.
- Purchases are stored in SQLite. Configure a purchase-log channel with `/shopsetlogchannel`.
- Admin commands: `/shopitems`, `/shopsetrole`, `/shopsetprice`, `/shopsetlogchannel`, and `/shoppurchases`.

Default shop prices are starter values and can be adjusted by an administrator. Role IDs and the purchase-log channel still need to be configured in the server.

## Environment variables

- `DISCORD_BOT_TOKEN` — required Discord bot token.
- `SNOWBALL_DATABASE_PATH` — optional SQLite database path. Defaults to `snowballs.db`.

Enable the **Message Content Intent** in the Discord Developer Portal. The bot does not require the privileged Members Intent.

## Running

Install dependencies with `pip install -r requirements.txt`, set the environment variables, then run `python bot.py`.

Keep `snowballs.db` on persistent storage. Deleting that file resets Snowball balances, daily progress, and Advent claim history.
