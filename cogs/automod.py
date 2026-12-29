"""
Auto-Moderation for KODERA.
Protects channels from invite spam, message floods, mass mentions, caps spam, and slurs.
Executive Board members are exempt so announcements and moderation aren't interrupted.
"""

import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import discord
from discord.ext import commands

import config
from bot import is_exec_board

INVITE_REGEX = re.compile(
    r"(?:https?://)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com/invite)/[A-Za-z0-9\-]+",
    re.IGNORECASE,
)


class AutoModCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot
        # Maps user_id -> deque of recent message timestamps (monotonic seconds)
        self._msg_timestamps: dict[int, deque[float]] = defaultdict(deque)
        self._blocked_word_patterns = [
            re.compile(rf"\b{re.escape(word)}\b", re.IGNORECASE)
            for word in config.BLOCKED_WORDS
        ]

    async def _handle_violation(
        self,
        message: discord.Message,
        rule_name: str,
        action_taken: str,
        notice: str,
    ) -> None:
        """Delete the offending message, notify briefly, and log to #🤖・bot-logs."""
        self.bot.mark_ignored_delete(message.id)  # type: ignore[attr-defined]
        try:
            await message.delete()
        except (discord.Forbidden, discord.HTTPException):
            pass

        try:
            await message.channel.send(
                f"{message.author.mention} {notice}", delete_after=6.0
            )
        except (discord.Forbidden, discord.HTTPException):
            pass

        embed = discord.Embed(
            title=f"Auto-Mod: {rule_name}",
            color=config.COLOR_WARNING,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(
            name=str(message.author), icon_url=message.author.display_avatar.url
        )
        embed.add_field(
            name="Member",
            value=f"{message.author.mention} (`{message.author.id}`)",
            inline=True,
        )
        embed.add_field(name="Channel", value=message.channel.mention, inline=True)
        embed.add_field(name="Action", value=action_taken, inline=True)
        content_preview = message.content[:1000] if message.content else "*No text content*"
        embed.add_field(name="Content", value=content_preview, inline=False)
        await self.bot.send_bot_log(embed)  # type: ignore[attr-defined]

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        if is_exec_board(message.author):
            return

        # 1. Message spam / flood check
        now = time.monotonic()
        bucket = self._msg_timestamps[message.author.id]
        bucket.append(now)
        while bucket and now - bucket[0] > config.SPAM_WINDOW_SECONDS:
            bucket.popleft()

        if len(bucket) >= config.SPAM_MESSAGE_LIMIT:
            bucket.clear()
            timeout_note = "Message deleted"
            try:
                until = datetime.now(timezone.utc) + timedelta(
                    minutes=config.SPAM_TIMEOUT_MINUTES
                )
                await message.author.timeout(until, reason="Auto-Mod: message flood")
                timeout_note = f"Deleted & timed out for {config.SPAM_TIMEOUT_MINUTES}m"
            except (discord.Forbidden, discord.HTTPException):
                pass

            await self._handle_violation(
                message,
                "Message Flood / Spam",
                timeout_note,
                f"slow down—you've been timed out for {config.SPAM_TIMEOUT_MINUTES} minutes for spamming.",
            )
            return

        content = message.content
        if not content:
            return

        # 2. Unauthorized Discord invite links
        if INVITE_REGEX.search(content):
            await self._handle_violation(
                message,
                "Unauthorized Discord Invite",
                "Message deleted",
                "external Discord invite links are not allowed here.",
            )
            return

        # 3. Mass mentions
        total_mentions = len(message.mentions) + len(message.role_mentions)
        if total_mentions >= config.MAX_MENTIONS_PER_MSG:
            await self._handle_violation(
                message,
                "Mass Mentions",
                "Message deleted",
                "please don't mass-mention members or roles.",
            )
            return

        # 4. Bad word / slur filter
        if any(pattern.search(content) for pattern in self._blocked_word_patterns):
            await self._handle_violation(
                message,
                "Blocked Language",
                "Message deleted",
                "that language isn't allowed in KODERA.",
            )
            return

        # 5. Caps spam (only evaluate if there are enough letters to be meaningful)
        alpha_chars = [c for c in content if c.isalpha()]
        if len(alpha_chars) >= config.CAPS_MIN_LENGTH:
            upper_ratio = sum(1 for c in alpha_chars if c.isupper()) / len(alpha_chars)
            if upper_ratio > config.CAPS_RATIO_THRESHOLD:
                await self._handle_violation(
                    message,
                    "Excessive Caps",
                    "Message deleted",
                    "please avoid typing in all-caps.",
                )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AutoModCog(bot))
