# Free cloud hosting (Oracle Cloud Always Free)

This deploys the Python bot from this GitHub repository to an Ubuntu VM. GitHub remains the source for the bot code; the VM keeps the Discord connection running. Oracle's Always Free compute has no monthly compute charge within its listed limits, but free VM capacity can be unavailable and Oracle may reclaim qualifying idle instances. This is a free-tier option, so it does not promise uninterrupted uptime.

Official details: [Always Free resources](https://docs.oracle.com/en-us/iaas/Content/FreeTier/freetier_topic-Always_Free_Resources.htm).

## 1. Create the VM

In Oracle Cloud, create an Ubuntu VM in your tenancy's home region. Select a compute shape marked **Always Free Eligible** and stay within Oracle's Always Free limits. The Ampere A1 free allowance is shared across your tenancy (up to 2 OCPUs and 12 GB memory); availability varies by region. If the console reports that capacity is unavailable, wait and try again later.

Keep the SSH private key somewhere safe. In the VM's network security rules, allow inbound SSH (TCP 22) only from your own IP. This bot makes outbound connections to Discord and does not need an inbound port.

## 2. Connect and install

SSH into the Ubuntu VM, then run:

```bash
sudo apt-get update
sudo apt-get install -y git
git clone https://github.com/botsystudios/discord-bot.git
cd discord-bot
sudo bash deploy/oracle-cloud/install.sh
```

The installer creates a restricted `botsybot` service user, installs the Python requirements, and registers a systemd service. It does not start the bot until you add its token.

## 3. Add the Discord token securely

Create a private environment file on the VM:

```bash
sudo install -o root -g root -m 600 /dev/null /etc/botsy-discord-bot.env
sudo nano /etc/botsy-discord-bot.env
```

Put this single line in the file, replacing the value with the bot token from the Discord Developer Portal:

```text
DISCORD_TOKEN=your_real_bot_token
```

Save and close the editor. Never put the token in GitHub, a README, a workflow file, or a command that could be saved in shell history. If a token has ever been exposed, regenerate it in the Discord Developer Portal before using it.

## 4. Start and check the bot

```bash
sudo systemctl enable --now botsy-discord-bot
sudo systemctl status botsy-discord-bot
sudo journalctl -u botsy-discord-bot -f
```

Use Ctrl+C to leave the live log view. The bot will start automatically after VM reboots and systemd will restart it after an unexpected exit.

The bot uses the `!ping`, `!hello`, and `!embed` prefix commands, so enable **Message Content Intent** for the application in the Discord Developer Portal. Slash commands are also synced on startup.

## 5. Update after changing the bot on GitHub

```bash
cd /opt/botsy-discord-bot/app
sudo -u botsybot git pull --ff-only
sudo -u botsybot /opt/botsy-discord-bot/venv/bin/python -m pip install --no-cache-dir -r requirements.txt
sudo systemctl restart botsy-discord-bot
```

The VM pulls code from the public repository. The Discord token stays in the VM's root-owned environment file and is not committed to GitHub.

## Free-tier caveats

Oracle documents that Always Free compute depends on capacity in your home region. It may also reclaim an instance when CPU, network, and (for A1) memory use stay below its idle thresholds over a seven-day period. For a small Discord bot, uptime on the free tier cannot be guaranteed. Avoid creating resources that are not marked Always Free Eligible.
