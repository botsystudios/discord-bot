# Botsy Studios Discord Bot

A Python Discord bot using discord.py 2.6.4.

## Current features

- `!ping` and `!hello` prefix commands.
- Automatic Botsy Studios website announcement when a message contains the word "website".
- Persistent Snowball balance stored in SQLite.
- Chat rewards: one Snowball for every five qualifying messages, with a 15-second per-member message cooldown and a maximum of 20 chat-earned Snowballs per day.
- Christmas Advent Calendar from 10–25 December 2026. Members open `/advent`, send at least 10 qualifying messages that day, and press the claim button to receive that day's Snowball reward.
- `/snowballs` displays the member's Snowball balance.

## Environment variables

- `DISCORD_BOT_TOKEN` — required Discord bot token.
- `SNOWBALL_DATABASE_PATH` — optional SQLite database path. Defaults to `snowballs.db`.

Enable the **Message Content Intent** in the Discord Developer Portal. The bot does not require the privileged Members Intent.

## Running

Install dependencies with `pip install -r requirements.txt`, set the environment variables, then run `python bot.py`.

Keep `snowballs.db` on persistent storage. Deleting that file resets Snowball balances, daily progress, and Advent claim history.
