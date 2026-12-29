"""
Real-time Anti-Nuke Protection for KODERA.
Watches audit logs for mass destructive actions or unauthorized bot additions by
non-whitelisted users, strips their permissions, and alerts the President & VP.
"""

import time
from collections import defaultdict, deque
from datetime import datetime, timezone

import discord
from discord.ext import commands

import config


class AntiNukeCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        # (actor_id, bucket_key) -> deque of monotonic timestamps
        self._action_history: dict[tuple[int, str], deque[float]] = defaultdict(deque)
        # Short cooldown so we don't spam alerts if a nuker triggers 5 events in 1 second
        self._recent_lockdowns: dict[int, float] = {}

    def _is_whitelisted(self, guild: discord.Guild, user_id: int) -> bool:
        if self.bot.user and user_id == self.bot.user.id:
            return True
        if user_id == guild.owner_id:
            return True
        return user_id in config.WHITELISTED_ADMIN_IDS

    async def _find_audit_actor(
        self,
        guild: discord.Guild,
        action: discord.AuditLogAction,
        target_id: int | None = None,
    ) -> discord.Member | discord.User | None:
        """Look up the most recent matching audit log entry to identify who performed an action."""
        try:
            async for entry in guild.audit_logs(limit=5, action=action):
                if target_id is not None and entry.target and getattr(entry.target, "id", None) != target_id:
                    continue
                # Ignore stale entries older than 15 seconds
                age = (datetime.now(timezone.utc) - entry.created_at).total_seconds()
                if age <= 15:
                    return entry.user
        except (discord.Forbidden, discord.HTTPException):
            pass
        return None

    async def _trigger_lockdown(
        self,
        guild: discord.Guild,
        actor: discord.Member | discord.User,
        trigger_type: str,
        details: str,
    ) -> None:
        now = time.monotonic()
        if now - self._recent_lockdowns.get(actor.id, 0.0) < 10.0:
            return
        self._recent_lockdowns[actor.id] = now

        await self.bot.db.log_anti_nuke_event(actor.id, trigger_type, details)  # type: ignore[attr-defined]

        mitigation = "Failed to strip roles (check bot role hierarchy)"
        member = guild.get_member(actor.id)
        if member is not None:
            # Strip every removable role except @everyone; if that fails, fall back to ban
            removable_roles = [
                r for r in member.roles if r != guild.default_role and not r.managed
            ]
            try:
                await member.remove_roles(
                    *removable_roles,
                    reason=f"KODERA Anti-Nuke triggered: {trigger_type}",
                )
                mitigation = f"Stripped {len(removable_roles)} role(s) from {member.mention}"
            except (discord.Forbidden, discord.HTTPException):
                try:
                    await guild.ban(
                        member,
                        reason=f"KODERA Anti-Nuke fallback ban: {trigger_type}",
                    )
                    mitigation = f"Banned {member.mention} (role removal failed)"
                except (discord.Forbidden, discord.HTTPException):
                    pass

        # Build urgent alert pinging @President and @Vice President
        mentions = []
        if config.PRESIDENT_ROLE_ID:
            mentions.append(f"<@&{config.PRESIDENT_ROLE_ID}>")
        if config.VP_ROLE_ID:
            mentions.append(f"<@&{config.VP_ROLE_ID}>")
        ping_text = " ".join(mentions) if mentions else "@President @Vice President"

        alert = discord.Embed(
            title="🚨 ANTI-NUKE TRIGGERED",
            description=(
                f"**Offender:** {actor.mention} (`{actor.id}`)\n"
                f"**Trigger:** {trigger_type}\n"
                f"**Details:** {details}\n"
                f"**Mitigation:** {mitigation}"
            ),
            color=config.COLOR_DANGER,
            timestamp=datetime.now(timezone.utc),
        )
        alert.set_footer(text=config.CLUB_NAME)

        allowed = discord.AllowedMentions(roles=True)
        for ch_id in (config.BOT_LOGS_CHANNEL_ID, config.BOARD_CHAT_CHANNEL_ID):
            ch = guild.get_channel(ch_id)
            if isinstance(ch, discord.TextChannel):
                try:
                    await ch.send(content=ping_text, embed=alert, allowed_mentions=allowed)
                except (discord.Forbidden, discord.HTTPException):
                    pass

    async def _record_and_check(
        self,
        guild: discord.Guild,
        action: discord.AuditLogAction,
        bucket_key: str,
        threshold: int,
        target_id: int | None,
        label: str,
    ) -> None:
        if config.GUILD_ID and guild.id != config.GUILD_ID:
            return

        actor = await self._find_audit_actor(guild, action, target_id=target_id)
        if actor is None or self._is_whitelisted(guild, actor.id):
            return

        now = time.monotonic()
        key = (actor.id, bucket_key)
        bucket = self._action_history[key]
        bucket.append(now)
        while bucket and now - bucket[0] > config.ANTI_NUKE_WINDOW_SECONDS:
            bucket.popleft()

        if len(bucket) >= threshold:
            bucket.clear()
            await self._trigger_lockdown(
                guild,
                actor,
                label,
                f"{threshold}+ actions within {config.ANTI_NUKE_WINDOW_SECONDS}s",
            )

    # ------------------------------------------------------------------
    # Listeners
    # ------------------------------------------------------------------

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        await self._record_and_check(
            channel.guild,
            discord.AuditLogAction.channel_delete,
            "channel_delete",
            config.ANTI_NUKE_CHANNEL_THRESHOLD,
            channel.id,
            "Mass Channel Deletion",
        )

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel) -> None:
        await self._record_and_check(
            channel.guild,
            discord.AuditLogAction.channel_create,
            "channel_create",
            config.ANTI_NUKE_CHANNEL_THRESHOLD,
            channel.id,
            "Mass Channel Creation",
        )

    @commands.Cog.listener()
    async def on_guild_role_delete(self, role: discord.Role) -> None:
        await self._record_and_check(
            role.guild,
            discord.AuditLogAction.role_delete,
            "role_delete",
            config.ANTI_NUKE_ROLE_THRESHOLD,
            role.id,
            "Mass Role Deletion",
        )

    @commands.Cog.listener()
    async def on_guild_role_create(self, role: discord.Role) -> None:
        await self._record_and_check(
            role.guild,
            discord.AuditLogAction.role_create,
            "role_create",
            config.ANTI_NUKE_ROLE_THRESHOLD,
            role.id,
            "Mass Role Creation",
        )

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, user: discord.User) -> None:
        await self._record_and_check(
            guild,
            discord.AuditLogAction.ban,
            "ban_kick",
            config.ANTI_NUKE_BAN_KICK_THRESHOLD,
            user.id,
            "Mass Member Bans/Kicks",
        )

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        await self._record_and_check(
            member.guild,
            discord.AuditLogAction.kick,
            "ban_kick",
            config.ANTI_NUKE_BAN_KICK_THRESHOLD,
            member.id,
            "Mass Member Bans/Kicks",
        )

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        if not member.bot:
            return
        if config.GUILD_ID and member.guild.id != config.GUILD_ID:
            return

        actor = await self._find_audit_actor(
            member.guild, discord.AuditLogAction.bot_add, target_id=member.id
        )
        if actor is None or self._is_whitelisted(member.guild, actor.id):
            return

        # Kick the unauthorized bot immediately, then lock down whoever added it
        try:
            await member.kick(reason="KODERA Anti-Nuke: unauthorized bot addition")
        except (discord.Forbidden, discord.HTTPException):
            pass

        await self._trigger_lockdown(
            member.guild,
            actor,
            "Unauthorized Bot Addition",
            f"Added bot {member.mention} (`{member.id}`) without whitelist approval.",
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AntiNukeCog(bot))
