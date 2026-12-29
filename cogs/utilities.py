"""
Club utility commands for KODERA members.
Includes /serverinfo, /userinfo, /ping, and /poll.
"""

from datetime import datetime, timezone
import discord
from discord import app_commands
from discord.ext import commands

import config

POLL_EMOJIS = ("1️⃣", "2️⃣", "3️⃣", "4️⃣")


def _format_uptime(start_time: datetime) -> str:
    seconds = int((datetime.now(timezone.utc) - start_time).total_seconds())
    days, rem = divmod(seconds, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, secs = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)


class UtilitiesCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(
        name="serverinfo", description="View KODERA server stats, branches, and bot uptime."
    )
    async def serverinfo(self, interaction: discord.Interaction) -> None:
        guild = interaction.guild
        if guild is None:
            return

        humans = sum(1 for m in guild.members if not m.bot)
        bots = sum(1 for m in guild.members if m.bot)
        uptime = _format_uptime(self.bot.start_time)  # type: ignore[attr-defined]

        embed = discord.Embed(
            title=config.CLUB_NAME,
            description=config.CLUB_SUBTITLE,
            color=config.COLOR_CYAN,
            timestamp=datetime.now(timezone.utc),
        )
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        embed.add_field(
            name="Members",
            value=f"**Total:** {guild.member_count}\n**Humans:** {humans} • **Bots:** {bots}",
            inline=True,
        )
        embed.add_field(
            name="Channels",
            value=f"**Text:** {len(guild.text_channels)}\n**Voice:** {len(guild.voice_channels)}",
            inline=True,
        )
        embed.add_field(name="Bot Uptime", value=f"`{uptime}`", inline=True)
        embed.add_field(
            name="Technical Branches",
            value=(
                "• **Git & Core**\n"
                "• **AI • DS • Robotics**\n"
                "• **Cybersecurity**\n"
                "• **Web Development**"
            ),
            inline=False,
        )
        embed.set_footer(text=f"Server ID: {guild.id}")
        await interaction.response.send_message(embed=embed)

    @app_commands.command(
        name="userinfo", description="View details and verified real name for a member."
    )
    @app_commands.describe(member="Member to inspect (defaults to yourself)")
    async def userinfo(
        self, interaction: discord.Interaction, member: discord.Member | None = None
    ) -> None:
        target = member or interaction.user
        if not isinstance(target, discord.Member):
            return

        real_name_row = await self.bot.db.get_real_name(target.id)  # type: ignore[attr-defined]
        verified_name = (
            real_name_row["real_name"] if real_name_row is not None else "Not submitted"
        )

        roles = [
            r.mention
            for r in reversed(target.roles)
            if r != target.guild.default_role
        ]
        role_text = " ".join(roles[:10]) if roles else "None"

        embed = discord.Embed(
            title=target.display_name,
            color=target.color if target.color.value else config.COLOR_CYAN,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_thumbnail(url=target.display_avatar.url)
        embed.add_field(name="Username", value=f"`{target}`", inline=True)
        embed.add_field(name="Verified Real Name", value=verified_name, inline=True)
        embed.add_field(name="User ID", value=f"`{target.id}`", inline=True)
        embed.add_field(
            name="Account Created",
            value=f"<t:{int(target.created_at.timestamp())}:D>",
            inline=True,
        )
        if target.joined_at:
            embed.add_field(
                name="Joined KODERA",
                value=f"<t:{int(target.joined_at.timestamp())}:D>",
                inline=True,
            )
        embed.add_field(name="Roles", value=role_text, inline=False)
        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="ping", description="Check the KODERA bot's latency.")
    async def ping(self, interaction: discord.Interaction) -> None:
        ms = round(self.bot.latency * 1000)
        await interaction.response.send_message(f"🏓 Pong! Gateway latency: **{ms}ms**")

    @app_commands.command(
        name="poll", description="Create an interactive reaction poll for club voting."
    )
    @app_commands.describe(
        question="The question or topic to vote on",
        option1="First option",
        option2="Second option",
        option3="Optional third option",
        option4="Optional fourth option",
    )
    async def poll(
        self,
        interaction: discord.Interaction,
        question: str,
        option1: str,
        option2: str,
        option3: str | None = None,
        option4: str | None = None,
    ) -> None:
        options = [opt for opt in (option1, option2, option3, option4) if opt]
        lines = [
            f"{POLL_EMOJIS[idx]}  {opt}" for idx, opt in enumerate(options)
        ]

        embed = discord.Embed(
            title=f"📊 {question}",
            description="\n\n".join(lines),
            color=config.COLOR_CYAN,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_footer(
            text=f"Poll started by {interaction.user.display_name}",
            icon_url=interaction.user.display_avatar.url,
        )

        await interaction.response.send_message(embed=embed)
        poll_message = await interaction.original_response()
        for idx in range(len(options)):
            try:
                await poll_message.add_reaction(POLL_EMOJIS[idx])
            except (discord.Forbidden, discord.HTTPException):
                pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(UtilitiesCog(bot))
