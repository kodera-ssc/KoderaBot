"""
Smart Link-to-Embed Reposter for KODERA's project & resource channels.
Turns raw URL drops into clean, attributed cards with clickable link buttons.
"""

import io
import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import discord
from discord.ext import commands

import config

URL_REGEX = re.compile(r"https?://[^\s<>\"']+")

# Platform detection table: (domain substring, badge label, embed color)
PLATFORM_STYLES: tuple[tuple[str, str, discord.Color], ...] = (
    ("github.com", "GitHub", discord.Color.from_rgb(36, 41, 47)),
    ("gitlab.com", "GitLab", discord.Color.from_rgb(252, 109, 38)),
    ("youtube.com", "YouTube", discord.Color.from_rgb(255, 0, 0)),
    ("youtu.be", "YouTube", discord.Color.from_rgb(255, 0, 0)),
    ("tryhackme.com", "TryHackMe", discord.Color.from_rgb(193, 28, 28)),
    ("hackthebox.com", "Hack The Box", discord.Color.from_rgb(159, 239, 0)),
    ("vercel.app", "Vercel", discord.Color.from_rgb(0, 0, 0)),
    ("netlify.app", "Netlify", discord.Color.from_rgb(0, 199, 183)),
    ("huggingface.co", "Hugging Face", discord.Color.from_rgb(255, 210, 30)),
    ("kaggle.com", "Kaggle", discord.Color.from_rgb(32, 190, 255)),
    ("arxiv.org", "arXiv", discord.Color.from_rgb(179, 27, 27)),
)


def _detect_platform(url: str) -> tuple[str, discord.Color]:
    host = urlparse(url).netloc.lower()
    for domain, label, color in PLATFORM_STYLES:
        if domain in host:
            return label, color
    return "Shared Link", config.COLOR_CYAN


def _button_label(url: str, index: int) -> str:
    host = urlparse(url).netloc.lower().removeprefix("www.")
    label = f"Open {host}" if host else f"Open Link {index}"
    return label[:80]


class LinkButtonsView(discord.ui.View):
    """Non-persistent view holding link buttons (link buttons don't need bot callbacks)."""

    def __init__(self, urls: list[str]) -> None:
        super().__init__(timeout=None)
        # Discord allows up to 5 buttons per row; cap at 5 to keep the card tidy
        for idx, url in enumerate(urls[:5], start=1):
            self.add_item(
                discord.ui.Button(
                    style=discord.ButtonStyle.link,
                    label=_button_label(url, idx),
                    url=url,
                )
            )


class LinkEmbedsCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.author.bot or message.guild is None:
            return
        if message.channel.id not in config.LINK_EMBED_CHANNEL_IDS:
            return

        urls = URL_REGEX.findall(message.content)
        if not urls:
            return

        # Deduplicate while preserving order
        unique_urls = list(dict.fromkeys(urls))
        badge, color = _detect_platform(unique_urls[0])

        # Preserve image attachments before deleting the original message so CDN links don't break
        image_file: discord.File | None = None
        for attachment in message.attachments:
            if attachment.content_type and attachment.content_type.startswith("image/"):
                try:
                    data = await attachment.read()
                    image_file = discord.File(io.BytesIO(data), filename=attachment.filename)
                except (discord.HTTPException, discord.NotFound):
                    image_file = None
                break

        # Delete original message after reading attachments
        self.bot.mark_ignored_delete(message.id)  # type: ignore[attr-defined]
        try:
            await message.delete()
        except (discord.Forbidden, discord.HTTPException):
            return

        description = message.content.strip()
        embed = discord.Embed(
            description=description if description else None,
            color=color,
            timestamp=datetime.now(timezone.utc),
        )
        embed.set_author(
            name=f"{message.author.display_name} • {badge}",
            icon_url=message.author.display_avatar.url,
        )

        if len(unique_urls) > 5:
            extra_links = "\n".join(f"• {u}" for u in unique_urls[5:])
            embed.add_field(name="More Links", value=extra_links[:1024], inline=False)

        if image_file is not None:
            embed.set_image(url=f"attachment://{image_file.filename}")

        embed.set_footer(text=f"Shared in #{message.channel.name}")

        view = LinkButtonsView(unique_urls)
        kwargs: dict = {"embed": embed, "view": view}
        if image_file is not None:
            kwargs["file"] = image_file

        posted = await message.channel.send(**kwargs)

        # Upvote reactions in #🚀・project-showcase
        if message.channel.id == config.PROJECT_SHOWCASE_CHANNEL_ID:
            for emoji in ("👍", "🔥"):
                try:
                    await posted.add_reaction(emoji)
                except (discord.Forbidden, discord.HTTPException):
                    pass


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(LinkEmbedsCog(bot))
