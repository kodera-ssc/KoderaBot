# KODERA (The Coding Era) Discord Bot

Custom, single-server Discord bot built exclusively for **KODERA — The Coding Era**, the official IT club of **Shramik Shanti Campus, Chyasal, Lalitpur**.

## Features
- **Welcome & Leave System** (`cogs/welcome.py`): Dark-navy/cyan welcome cards with clickable onboarding links and join/leave audit logs.
- **One-Time Real Name Verification** (`cogs/real_name.py`): Validates real names in `#🪪・real-name`, updates server nicknames automatically, locks re-submissions in SQLite, and provides `/reset-name`.
- **Smart Link-to-Embed Reposter** (`cogs/link_embeds.py`): Turns shared URLs in showcase/resource channels into clean embeds with clickable link buttons, platform badges, and auto-reactions.
- **Executive Board Moderation** (`cogs/moderation.py`): `/warn`, `/warnings`, `/clearwarns`, `/timeout`, `/kick`, `/ban`, `/purge`, `/announce`, `/lock`, `/unlock`.
- **Auto-Moderation** (`cogs/automod.py`): Blocks unauthorized Discord invites, message spam/floods, mass mentions, caps spam, and slurs.
- **Anti-Nuke Protection** (`cogs/anti_nuke.py`): Real-time monitoring of mass channel/role deletions or creations, mass bans/kicks, and unauthorized bot additions with automatic permission stripping and board alerts.
- **Full Audit Logging** (`cogs/logging.py`): Logs message edits/deletions, role/nickname updates, voice activity, and channel changes to `#🤖・bot-logs`.
- **Club Utilities** (`cogs/utilities.py`): `/serverinfo`, `/userinfo`, `/ping`, `/poll`.

## Setup

### 1. Discord Developer Portal
1. Go to the [Discord Developer Portal](https://discord.com/developers/applications) and select your application.
2. Under **Bot → Privileged Gateway Intents**, enable all of the following:
   - **Presence Intent** (optional)
   - **Server Members Intent** (`members`)
   - **Message Content Intent** (`message_content`)
   - *(Note: `guilds` and `moderation` are standard intents enabled in `bot.py`.)*
3. Under **OAuth2 → URL Generator**, select `bot` and `applications.commands`, and grant **Administrator** (recommended so anti-nuke and moderation can act on any channel/role) or the specific moderation/manage permissions.

### 2. Configure `config.py`
Open `config.py` and fill in:
- `GUILD_ID`
- `PRESIDENT_ROLE_ID`, `VP_ROLE_ID`, `SECRETARY_ROLE_ID`, `TREASURER_ROLE_ID`, `BRANCH_LEAD_ROLE_ID`, `MEMBER_ROLE_ID`
- `WHITELISTED_ADMIN_IDS` (user IDs exempt from anti-nuke checks)

Make sure the bot's highest role is placed **above** member and branch roles in **Server Settings → Roles** so it can update nicknames and strip permissions during anti-nuke events.

### 3. Install & Run
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
# Edit .env and set DISCORD_BOT_TOKEN=...

python bot.py
```
