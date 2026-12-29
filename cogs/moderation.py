"""
Executive Board moderation & announcement commands for KODERA.
All commands here are strictly gated to President, VP, Secretary, and Treasurer.
"""

from datetime import datetime, timedelta, timezone
import discord
from discord import app_commands
from discord.ext import commands

import config
from bot import exec_board_only


class ModerationCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    def _can_act_on(
        self, actor: discord.Member, target: discord.Member
    ) -> str | None:
        """Return an error reason if hierarchy prevents moderating target, else None."""
        if target.id == actor.id:
            return "You cannot run moderation actions on yourself."
        if target.id == actor.guild.owner_id:
            return "You cannot moderate the server owner."
        if target.top_role >= actor.top_role and actor.id != actor.guild.owner_id:
            return "Your highest role must be above the target member's highest role."
        bot_member = actor.guild.me
        if bot_member and target.top_role >= bot_member.top_role:
            return "My highest role is not high enough to moderate that member."
        return None

    async def _log_mod_action(
        self,
        title: str,
        moderator: discord.Member,
        target: discord.abc.User | None = None,
        reason: str | None = None,
        extra: str | None = None,
        color: discord.Color = config.COLOR_DANGER,
    ) -> None:
        embed = discord.Embed(
            title=title,
            color=color,
            timestamp=datetime.now(timezone.utc),
        )
        embed.add_field(name="Moderator", value=moderator.mention, inline=True)
        if target is not None:
            embed.add_field(
                name="Target", value=f"{target.mention} (`{target.id}`)", inline=True
            )
        if reason:
            embed.add_field(name="Reason", value=reason[:1024], inline=False)
        if extra:
            embed.add_field(name="Details", value=extra[:1024], inline=False)
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    # ------------------------------------------------------------------
    # Warnings (SQLite-backed)
    # ------------------------------------------------------------------

    @app_commands.command(name="warn", description="Issue a warning to a member.")
    @app_commands.describe(user="Member to warn", reason="Reason for the warning")
    @exec_board_only()
    async def warn(
        self, interaction: discord.Interaction, user: discord.Member, reason: str
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        if err := self._can_act_on(interaction.user, user):
            await interaction.response.send_message(err, ephemeral=True)
            return

        warn_id = await self.bot.db.add_warning(user.id, interaction.user.id, reason)  # type: ignore[attr-defined]
        total = len(await self.bot.db.get_warnings(user.id))  # type: ignore[attr-defined]

        # Best-effort DM so the member knows why they were warned
        try:
            await user.send(
                f"You received a warning in **{interaction.guild.name}**.\n"
                f"**Reason:** {reason}\n"
                f"**Total Warnings:** {total}"
            )
        except (discord.Forbidden, discord.HTTPException):
            pass

        await interaction.response.send_message(
            f"Warned {user.mention} (Case `#{warn_id}`). They now have **{total}** warning(s).",
            ephemeral=True,
        )
        await self._log_mod_action(
            f"Member Warned (#{warn_id})",
            interaction.user,
            target=user,
            reason=reason,
            extra=f"Total warnings: {total}",
            color=config.COLOR_WARNING,
        )

    @app_commands.command(name="warnings", description="View a member's warning history.")
    @app_commands.describe(user="Member to inspect")
    @exec_board_only()
    async def warnings(
        self, interaction: discord.Interaction, user: discord.Member
    ) -> None:
        rows = await self.bot.db.get_warnings(user.id)  # type: ignore[attr-defined]
        if not rows:
            await interaction.response.send_message(
                f"{user.mention} has a clean record (0 warnings).", ephemeral=True
            )
            return

        embed = discord.Embed(
            title=f"Warnings for {user.display_name}",
            color=config.COLOR_WARNING,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_thumbnail(url=user.display_avatar.url)
        for row in rows[:15]:
            ts = int(datetime.fromisoformat(row["created_at"]).timestamp())
            embed.add_field(
                name=f"Case #{row['id']} • <t:{ts}:d>",
                value=f"**By:** <@{row['moderator_id']}>\n**Reason:** {row['reason']}",
                inline=False,
            )
        if len(rows) > 15:
            embed.set_footer(text=f"Showing first 15 of {len(rows)} warnings.")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="clearwarns", description="Clear all warnings for a member.")
    @app_commands.describe(user="Member whose warnings should be cleared")
    @exec_board_only()
    async def clearwarns(
        self, interaction: discord.Interaction, user: discord.Member
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        cleared = await self.bot.db.clear_warnings(user.id)  # type: ignore[attr-defined]
        await interaction.response.send_message(
            f"Cleared **{cleared}** warning(s) for {user.mention}.", ephemeral=True
        )
        await self._log_mod_action(
            "Warnings Cleared",
            interaction.user,
            target=user,
            extra=f"Removed {cleared} warning(s)",
            color=config.COLOR_SUCCESS,
        )

    # ------------------------------------------------------------------
    # Timeout / Kick / Ban / Purge
    # ------------------------------------------------------------------

    @app_commands.command(name="timeout", description="Temporarily mute a member.")
    @app_commands.describe(
        user="Member to timeout",
        minutes="Duration in minutes (1 to 40320)",
        reason="Reason for the timeout",
    )
    @exec_board_only()
    async def timeout(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        minutes: app_commands.Range[int, 1, 40320],
        reason: str = "No reason provided",
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        if err := self._can_act_on(interaction.user, user):
            await interaction.response.send_message(err, ephemeral=True)
            return

        until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
        await user.timeout(until, reason=f"{reason} (by {interaction.user})")
        await interaction.response.send_message(
            f"Timed out {user.mention} for **{minutes} minute(s)**.", ephemeral=True
        )
        await self._log_mod_action(
            "Member Timed Out",
            interaction.user,
            target=user,
            reason=reason,
            extra=f"Duration: {minutes} minute(s)",
            color=config.COLOR_WARNING,
        )

    @app_commands.command(name="kick", description="Kick a member from the KODERA server.")
    @app_commands.describe(user="Member to kick", reason="Reason for the kick")
    @exec_board_only()
    async def kick(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str = "No reason provided",
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        if err := self._can_act_on(interaction.user, user):
            await interaction.response.send_message(err, ephemeral=True)
            return

        await user.kick(reason=f"{reason} (by {interaction.user})")
        await interaction.response.send_message(
            f"Kicked {user.mention}.", ephemeral=True
        )
        await self._log_mod_action(
            "Member Kicked", interaction.user, target=user, reason=reason
        )

    @app_commands.command(name="ban", description="Ban a member from the KODERA server.")
    @app_commands.describe(user="Member to ban", reason="Reason for the ban")
    @exec_board_only()
    async def ban(
        self,
        interaction: discord.Interaction,
        user: discord.Member,
        reason: str = "No reason provided",
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        if err := self._can_act_on(interaction.user, user):
            await interaction.response.send_message(err, ephemeral=True)
            return

        await user.ban(reason=f"{reason} (by {interaction.user})", delete_message_days=0)
        await interaction.response.send_message(
            f"Banned {user.mention}.", ephemeral=True
        )
        await self._log_mod_action(
            "Member Banned", interaction.user, target=user, reason=reason
        )

    @app_commands.command(name="purge", description="Bulk delete recent messages in this channel.")
    @app_commands.describe(amount="Number of messages to delete (1–100)")
    @exec_board_only()
    async def purge(
        self,
        interaction: discord.Interaction,
        amount: app_commands.Range[int, 1, 100],
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message(
                "This command only works in text channels.", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(
            f"Deleted **{len(deleted)}** message(s) in {interaction.channel.mention}.",
            ephemeral=True,
        )
        await self._log_mod_action(
            "Messages Purged",
            interaction.user,
            extra=f"Deleted {len(deleted)} messages in {interaction.channel.mention}",
            color=config.COLOR_INFO,
        )

    # ------------------------------------------------------------------
    # Official Announcements & Channel Lockdown
    # ------------------------------------------------------------------

    @app_commands.command(
        name="announce",
        description="Post an official KODERA announcement embed.",
    )
    @app_commands.describe(
        channel="Target channel (e.g. #announcements or #events-and-workshops)",
        title="Announcement headline",
        message="Announcement body (supports Markdown)",
        ping_role="Optional role to ping",
    )
    @exec_board_only()
    async def announce(
        self,
        interaction: discord.Interaction,
        channel: discord.TextChannel,
        title: str,
        message: str,
        ping_role: discord.Role | None = None,
    ) -> None:
        assert isinstance(interaction.user, discord.Member)
        embed = discord.Embed(
            title=title,
            description=message,
            color=config.COLOR_CYAN,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(
            name=config.CLUB_NAME,
            icon_url=interaction.guild.icon.url if interaction.guild.icon else None,
        )
        embed.set_footer(
            text=f"Posted by {interaction.user.display_name} • {config.CLUB_SUBTITLE}",
            icon_url=interaction.user.display_avatar.url,
        )

        content = ping_role.mention if ping_role else None
        allowed = discord.AllowedMentions(roles=True) if ping_role else discord.AllowedMentions.none()
        await channel.send(content=content, embed=embed, allowed_mentions=allowed)

        await interaction.response.send_message(
            f"Announcement published to {channel.mention}.", ephemeral=True
        )
        await self._log_mod_action(
            "Official Announcement Sent",
            interaction.user,
            extra=f"Channel: {channel.mention}\nTitle: {title}",
            color=config.COLOR_CYAN,
        )

    @app_commands.command(
        name="lock", description="Lock the current channel for @everyone."
    )
    @exec_board_only()
    async def lock(self, interaction: discord.Interaction) -> None:
        assert isinstance(interaction.user, discord.Member)
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message(
                "Only text channels can be locked.", ephemeral=True
            )
            return

        overwrite = interaction.channel.overwrites_for(interaction.guild.default_role)
        overwrite.send_messages = False
        await interaction.channel.set_permissions(
            interaction.guild.default_role,
            overwrite=overwrite,
            reason=f"Channel locked by {interaction.user}",
        )
        await interaction.response.send_message(
            f"🔒 {interaction.channel.mention} has been locked by {interaction.user.mention}."
        )
        await self._log_mod_action(
            "Channel Locked",
            interaction.user,
            extra=f"Channel: {interaction.channel.mention}",
            color=config.COLOR_DANGER,
        )

    @app_commands.command(
        name="unlock", description="Unlock the current channel for @everyone."
    )
    @exec_board_only()
    async def unlock(self, interaction: discord.Interaction) -> None:
        assert isinstance(interaction.user, discord.Member)
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message(
                "Only text channels can be unlocked.", ephemeral=True
            )
            return

        overwrite = interaction.channel.overwrites_for(interaction.guild.default_role)
        overwrite.send_messages = None
        await interaction.channel.set_permissions(
            interaction.guild.default_role,
            overwrite=overwrite,
            reason=f"Channel unlocked by {interaction.user}",
        )
        await interaction.response.send_message(
            f"🔓 {interaction.channel.mention} has been unlocked by {interaction.user.mention}."
        )
        await self._log_mod_action(
            "Channel Unlocked",
            interaction.user,
            extra=f"Channel: {interaction.channel.mention}",
            color=config.COLOR_SUCCESS,
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(ModerationCog(bot))
