"""
Entry point for the KODERA (The Coding Era) Discord Bot.
"""

import asyncio
import logging
import os
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

import config
from database import Database

# Keep console output clean and readable without drowning in gateway heartbeats
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("kodera")

INITIAL_COGS = (
    "cogs.welcome",
    "cogs.real_name",
    "cogs.link_embeds",
    "cogs.moderation",
    "cogs.automod",
    "cogs.anti_nuke",
    "cogs.logging",
    "cogs.utilities",
)


def is_exec_board(member: discord.abc.User) -> bool:
    """Check whether a member holds an Executive Board role or server admin/owner status."""
    if not isinstance(member, discord.Member):
        return False
    if member.id == member.guild.owner_id or member.guild_permissions.administrator:
        return True
    active_exec_roles = {rid for rid in config.EXEC_BOARD_ROLE_IDS if rid}
    return any(role.id in active_exec_roles for role in member.roles)


def exec_board_only():
    """App command check restricting slash commands to the KODERA Executive Board."""
    async def predicate(interaction: discord.Interaction) -> bool:
        if interaction.guild is None or not is_exec_board(interaction.user):
            raise app_commands.MissingPermissions(["executive_board"])
        return True

    return app_commands.check(predicate)


class KoderaBot(commands.Bot):
    def __init__(self) -> None:
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        intents.guilds = True
        intents.moderation = True
        intents.voice_states = True

        super().__init__(
            command_prefix="!",
            intents=intents,
            help_command=None,
        )

        self.db = Database()
        self.start_time = datetime.now(timezone.utc)
        # Tracks message IDs deleted intentionally by the bot (link embeds, real-name, automod)
        # so the audit logger doesn't report our own cleanup as user deletions.
        self.ignored_deletions: set[int] = set()

    def mark_ignored_delete(self, message_id: int) -> None:
        """Mark a message ID so on_message_delete skips logging it."""
        self.ignored_deletions.add(message_id)
        # Safety cap in case a delete fails or the event never fires
        if len(self.ignored_deletions) > 500:
            self.ignored_deletions.clear()

    async def send_bot_log(self, embed: discord.Embed) -> None:
        """Send an embed to #🤖・bot-logs without crashing if the channel is unreachable."""
        channel = self.get_channel(config.BOT_LOGS_CHANNEL_ID)
        if channel is None:
            try:
                channel = await self.fetch_channel(config.BOT_LOGS_CHANNEL_ID)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                return

        if isinstance(channel, discord.TextChannel):
            try:
                await channel.send(embed=embed)
            except (discord.Forbidden, discord.HTTPException) as exc:
                logger.warning("Failed to send embed to #bot-logs: %s", exc)

    async def setup_hook(self) -> None:
        await self.db.connect()
        logger.info("Connected to SQLite database at %s", config.DATABASE_PATH)

        for cog in INITIAL_COGS:
            try:
                await self.load_extension(cog)
                logger.info("Loaded cog: %s", cog)
            except Exception:
                logger.exception("Failed to load cog: %s", cog)

        # Sync slash commands directly to KODERA's guild for instant updates
        if config.GUILD_ID:
            guild = discord.Object(id=config.GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            logger.info("Synced %d slash commands to guild %s", len(synced), config.GUILD_ID)
        else:
            logger.warning(
                "GUILD_ID is 0 in config.py — syncing globally instead (may take up to an hour to appear)."
            )
            synced = await self.tree.sync()
            logger.info("Synced %d slash commands globally", len(synced))

    async def on_ready(self) -> None:
        assert self.user is not None
        logger.info("Logged in as %s (ID: %s)", self.user, self.user.id)
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.watching,
                name="KODERA • Shramik Shanti Campus",
            )
        )

    async def close(self) -> None:
        await self.db.close()
        await super().close()


bot = KoderaBot()


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction, error: app_commands.AppCommandError
) -> None:
    """Global slash command error handler so users always get a clean response."""
    if isinstance(error, app_commands.MissingPermissions):
        msg = "This command is restricted to the **KODERA Executive Board**."
    elif isinstance(error, app_commands.BotMissingPermissions):
        msg = "I'm missing the Discord permissions needed to run this command."
    elif isinstance(error, app_commands.CommandOnCooldown):
        msg = f"Slow down a bit—try again in `{error.retry_after:.1f}s`."
    else:
        logger.exception("Unhandled slash command error in %s", interaction.command, exc_info=error)
        msg = "Something went wrong while running that command. Check `#🤖・bot-logs` or console."

    if interaction.response.is_done():
        await interaction.followup.send(msg, ephemeral=True)
    else:
        await interaction.response.send_message(msg, ephemeral=True)


async def main() -> None:
    load_dotenv()
    token = os.getenv("DISCORD_BOT_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_BOT_TOKEN is missing. Add it to your .env file.")

    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Shutting down KODERA bot.")
