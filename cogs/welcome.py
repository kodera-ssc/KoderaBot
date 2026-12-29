"""
Welcome & Leave system for KODERA.
Greets newcomers in #👋・welcome and logs join/leave metadata to #🤖・bot-logs.
"""

from datetime import datetime, timezone
import discord
from discord.ext import commands

import config


def _format_account_age(created_at: datetime) -> str:
    """Return a human-friendly account age string."""
    delta = datetime.now(timezone.utc) - created_at
    days = delta.days
    if days >= 365:
        years, rem = divmod(days, 365)
        return f"{years}y {rem}d old"
    if days >= 30:
        months, rem = divmod(days, 30)
        return f"{months}mo {rem}d old"
    return f"{days}d old"


class WelcomeCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if config.GUILD_ID and member.guild.id != config.GUILD_ID:
            return

        welcome_channel = member.guild.get_channel(config.WELCOME_CHANNEL_ID)
        if isinstance(welcome_channel, discord.TextChannel):
            embed = discord.Embed(
                title=f"Welcome to {config.CLUB_NAME}!",
                description=(
                    f"Hey {member.mention}, glad to have you here at **Shramik Shanti Campus's** "
                    f"official IT club.\n\n"
                    f"**Quick Start:**\n"
                    f"• Read the server guidelines in <#{config.RULES_CHANNEL_ID}>\n"
                    f"• Set your real name once in <#{config.REAL_NAME_CHANNEL_ID}>\n"
                    f"• Say hello & share your stack in <#{config.INTRODUCTIONS_CHANNEL_ID}>"
                ),
                color=config.COLOR_CYAN,
                timestamp=datetime.now(timezone.utc),
            )
            embed.set_thumbnail(url=member.display_avatar.url)
            embed.set_footer(
                text=f"Member #{member.guild.member_count} • {config.CLUB_SUBTITLE}"
            )
            try:
                await welcome_channel.send(embed=embed)
            except (discord.Forbidden, discord.HTTPException):
                pass

        # Audit log in #🤖・bot-logs
        log_embed = discord.Embed(
            title="Member Joined",
            color=config.COLOR_SUCCESS,
            timestamp=datetime.now(timezone.utc),
        )
        log_embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        log_embed.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
        log_embed.add_field(
            name="Account Age",
            value=f"{_format_account_age(member.created_at)}\n(<t:{int(member.created_at.timestamp())}:D>)",
            inline=True,
        )
        log_embed.add_field(
            name="Total Members",
            value=str(member.guild.member_count),
            inline=True,
        )
        await self.bot.send_bot_log(log_embed)  # type: ignore[attr-defined]

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        if config.GUILD_ID and member.guild.id != config.GUILD_ID:
            return

        log_embed = discord.Embed(
            title="Member Left",
            color=config.COLOR_WARNING,
            timestamp=datetime.now(timezone.utc),
        )
        log_embed.set_author(name=str(member), icon_url=member.display_avatar.url)
        log_embed.add_field(name="User", value=f"{member.mention} (`{member.id}`)", inline=True)
        log_embed.add_field(
            name="Account Age",
            value=_format_account_age(member.created_at),
            inline=True,
        )
        log_embed.add_field(
            name="Total Members",
            value=str(member.guild.member_count),
            inline=True,
        )
        await self.bot.send_bot_log(log_embed)  # type: ignore[attr-defined]


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(WelcomeCog(bot))
