"""
Full Audit Logging for KODERA.
Logs message edits/deletions, role & nickname updates, voice activity, and channel changes
to #🤖・bot-logs while skipping intentional bot cleanups.
"""

from datetime import datetime, timezone
import discord
from discord.ext import commands

import config


class LoggingCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    # ------------------------------------------------------------------
    # Messages
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_message_edit(
        self, before: discord.Message, after: discord.Message
    ) -> None:
        if before.author.bot or before.guild is None:
            return
        # Ignore embed-unfurl updates where text content didn't actually change
        if before.content == after.content:
            return

        embed = discord.Embed(
            title="Message Edited",
            color=config.COLOR_INFO,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(
            name=str(before.author), icon_url=before.author.display_avatar.url
        )
        embed.add_field(
            name="Author", value=f"{before.author.mention} (`{before.author.id}`)", inline=True
        )
        embed.add_field(
            name="Channel",
            value=f"{before.channel.mention} ([Jump]({after.jump_url}))",
            inline=True,
        )
        embed.add_field(
            name="Before",
            value=before.content[:1000] if before.content else "*Empty*",
            inline=False,
        )
        embed.add_field(
            name="After",
            value=after.content[:1000] if after.content else "*Empty*",
            inline=False,
        )
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        # Skip messages intentionally deleted by link_embeds, real_name, or automod
        if message.id in self.bot.ignored_deletions:  # type: ignore[attr-defined]
            self.bot.ignored_deletions.discard(message.id)  # type: ignore[attr-defined]
            return

        embed = discord.Embed(
            title="Message Deleted",
            color=config.COLOR_DANGER,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(
            name=str(message.author), icon_url=message.author.display_avatar.url
        )
        embed.add_field(
            name="Author", value=f"{message.author.mention} (`{message.author.id}`)", inline=True
        )
        embed.add_field(name="Channel", value=message.channel.mention, inline=True)
        embed.add_field(
            name="Content",
            value=message.content[:1000] if message.content else "*No text content*",
            inline=False,
        )
        if message.attachments:
            names = ", ".join(a.filename for a in message.attachments)
            embed.add_field(name="Attachments", value=names[:1000], inline=False)
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    # ------------------------------------------------------------------
    # Members (roles & nicknames)
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_member_update(
        self, before: discord.Member, after: discord.Member
    ) -> None:
        if before.nick != after.nick:
            embed = discord.Embed(
                title="Nickname Changed",
                color=config.COLOR_INFO,
                timestamp=datetime.now(timezone.utc),
            )
            embed.set_author(
                name=str(after), icon_url=after.display_avatar.url
            )
            embed.add_field(name="Member", value=after.mention, inline=True)
            embed.add_field(
                name="Change",
                value=f"`{before.nick or before.name}` → `{after.nick or after.name}`",
                inline=True,
            )
            await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

        if before.roles != after.roles:
            before_set = set(before.roles)
            after_set = set(after.roles)
            added = [r.mention for r in after_set - before_set if r != after.guild.default_role]
            removed = [r.mention for r in before_set - after_set if r != after.guild.default_role]
            if not added and not removed:
                return

            embed = discord.Embed(
                title="Member Roles Updated",
                color=config.COLOR_INFO,
                timestamp=datetime.now(timezone.utc),
            )
            embed.set_author(
                name=str(after), icon_url=after.display_avatar.url
            )
            embed.add_field(name="Member", value=after.mention, inline=False)
            if added:
                embed.add_field(name="Added", value=" ".join(added), inline=True)
            if removed:
                embed.add_field(name="Removed", value=" ".join(removed), inline=True)
            await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    # ------------------------------------------------------------------
    # Voice Activity
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_voice_state_update(
        self,
        member: discord.Member,
        before: discord.VoiceState,
        after: discord.VoiceState,
    ) -> None:
        if member.bot or before.channel == after.channel:
            return

        if before.channel is None and after.channel is not None:
            title = "Voice Joined"
            desc = f"{member.mention} joined **{after.channel.name}**"
            color = config.COLOR_SUCCESS
        elif before.channel is not None and after.channel is None:
            title = "Voice Left"
            desc = f"{member.mention} left **{before.channel.name}**"
            color = config.COLOR_WARNING
        else:
            assert before.channel is not None and after.channel is not None
            title = "Voice Switched"
            desc = f"{member.mention} moved from **{before.channel.name}** → **{after.channel.name}**"
            color = config.COLOR_INFO

        embed = discord.Embed(
            title=title,
            description=desc,
            color=color,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    # ------------------------------------------------------------------
    # Channels
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel) -> None:
        embed = discord.Embed(
            title="Channel Created",
            description=f"**Name:** #{channel.name} (`{channel.id}`)\n**Type:** {channel.type.name}",
            color=config.COLOR_SUCCESS,
            timestamp=datetime.now(timezone.utc),
        )
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        embed = discord.Embed(
            title="Channel Deleted",
            description=f"**Name:** #{channel.name} (`{channel.id}`)\n**Type:** {channel.type.name}",
            color=config.COLOR_DANGER,
            timestamp=datetime.now(timezone.utc),
        )
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    @commands.Cog.listener()
    async def on_guild_channel_update(
        self,
        before: discord.abc.GuildChannel,
        after: discord.abc.GuildChannel,
    ) -> None:
        changes: list[str] = []
        if before.name != after.name:
            changes.append(f"**Name:** `{before.name}` → `{after.name}`")
        if getattr(before, "topic", None) != getattr(after, "topic", None):
            changes.append("**Topic updated**")
        if before.category != after.category:
            changes.append(
                f"**Category:** `{before.category}` → `{after.category}`"
            )
        if not changes:
            return

        embed = discord.Embed(
            title="Channel Updated",
            description=f"{after.mention} (`{after.id}`)\n" + "\n".join(changes),
            color=config.COLOR_INFO,
            timestamp=datetime.now(timezone.utc),
        )
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(LoggingCog(bot))
