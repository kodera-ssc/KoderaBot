"""
One-time real name verification in #🪪・real-name.
Keeps campus member identities clear and prevents constant nickname/channel spam.
"""

import re
from datetime import datetime, timezone

import discord
from discord import app_commands
from discord.ext import commands

import config
from bot import exec_board_only

# Allow letters, spaces, hyphens, apostrophes, and periods (e.g. "M. B. Shrestha")
NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z\s.\-']{1,31}$")
URL_PATTERN = re.compile(r"https?://|discord\.gg/", re.IGNORECASE)


def _is_valid_real_name(text: str) -> bool:
    """Validate that a submitted string looks like a real person's name."""
    cleaned = " ".join(text.strip().split())
    if not (2 <= len(cleaned) <= 32):
        return False
    if URL_PATTERN.search(cleaned) or "<@" in cleaned or "@" in cleaned:
        return False
    if not NAME_PATTERN.match(cleaned):
        return False
    # Require at least 2 alphabetic characters so punctuation-only strings fail
    if sum(c.isalpha() for c in cleaned) < 2:
        return False
    lowered = cleaned.lower()
    if any(word in lowered for word in config.BLOCKED_WORDS):
        return False
    return True


class RealNameCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def _notify_temp(
        self, message: discord.Message, text: str, delay: float = 8.0
    ) -> None:
        """Send an auto-deleting notice in the channel, falling back to DM if needed."""
        try:
            await message.channel.send(
                f"{message.author.mention} {text}", delete_after=delay
            )
        except (discord.Forbidden, discord.HTTPException):
            try:
                await message.author.send(text)
            except (discord.Forbidden, discord.HTTPException):
                pass

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        if message.channel.id != config.REAL_NAME_CHANNEL_ID:
            return

        existing = await self.bot.db.get_real_name(message.author.id)  # type: ignore[attr-defined]
        if existing is not None:
            # Already verified once—keep the channel clean and remind them to ask the board
            self.bot.mark_ignored_delete(message.id)  # type: ignore[attr-defined]
            try:
                await message.delete()
            except (discord.Forbidden, discord.HTTPException):
                pass
            await self._notify_temp(
                message,
                f"you've already locked in your real name (**{existing['real_name']}**). "
                "Ask an Executive Board member to run `/reset-name` if you need a correction.",
            )
            return

        raw_name = " ".join(message.content.strip().split())
        if not _is_valid_real_name(raw_name):
            self.bot.mark_ignored_delete(message.id)  # type: ignore[attr-defined]
            try:
                await message.delete()
            except (discord.Forbidden, discord.HTTPException):
                pass
            await self._notify_temp(
                message,
                "please type **only your real full name** (2–32 letters, no links or mentions).",
            )
            return

        formatted_name = raw_name.title()
        old_nick = message.author.display_name

        # Persist first so even if nickname edit hits a role-hierarchy limit, the lock is recorded
        await self.bot.db.set_real_name(message.author.id, formatted_name)  # type: ignore[attr-defined]

        nick_updated = True
        try:
            await message.author.edit(
                nick=formatted_name,
                reason="KODERA one-time real name verification",
            )
        except discord.Forbidden:
            # Server owner or members above the bot's top role can't be renamed by the bot
            nick_updated = False
        except discord.HTTPException:
            nick_updated = False

        try:
            await message.add_reaction("✅")
        except (discord.Forbidden, discord.HTTPException):
            pass

        if not nick_updated:
            await self._notify_temp(
                message,
                f"your name (**{formatted_name}**) is recorded, though I couldn't change your "
                "server nickname due to role hierarchy.",
                delay=10.0,
            )

        log_embed = discord.Embed(
            title="Real Name Verified",
            color=config.COLOR_CYAN,
            timestamp=datetime.now(timezone.utc),
        )
        log_embed.set_author(
            name=str(message.author), icon_url=message.author.display_avatar.url
        )
        log_embed.add_field(
            name="Member",
            value=f"{message.author.mention} (`{message.author.id}`)",
            inline=True,
        )
        log_embed.add_field(
            name="Nickname Change",
            value=f"`{old_nick}` → `{formatted_name}`"
            + ("" if nick_updated else " *(nick edit skipped: hierarchy)*"),
            inline=True,
        )
        await self.bot.send_bot_log(log_embed)  # type: ignore[attr-defined]

    @app_commands.command(
        name="reset-name",
        description="Allow a member to re-submit their real name in #real-name (Executive Board only).",
    )
    @app_commands.describe(user="The member whose real-name lock should be reset")
    @exec_board_only()
    async def reset_name(
        self, interaction: discord.Interaction, user: discord.Member
    ) -> None:
        removed = await self.bot.db.reset_real_name(user.id)  # type: ignore[attr-defined]
        if not removed:
            await interaction.response.send_message(
                f"{user.mention} hasn't submitted a real name yet.", ephemeral=True
            )
            return

        await interaction.response.send_message(
            f"Reset real-name lock for {user.mention}. They can now submit again in <#{config.REAL_NAME_CHANNEL_ID}>.",
            ephemeral=True,
        )

        log_embed = discord.Embed(
            title="Real Name Lock Reset",
            color=config.COLOR_WARNING,
            timestamp=datetime.now(timezone.utc),
        )
        log_embed.add_field(name="Member", value=f"{user.mention} (`{user.id}`)", inline=True)
        log_embed.add_field(name="Reset By", value=interaction.user.mention, inline=True)
        await self.bot.send_bot_log(log_embed)  # type: ignore[attr-defined]


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(RealNameCog(bot))
