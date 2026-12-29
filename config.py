"""
Configuration for KODERA (The Coding Era) Discord Bot.
Tailored exclusively for Shramik Shanti Campus, Chyasal, Lalitpur.
"""

import discord

# ==============================================================================
# SERVER & ROLE IDs (Fill these in from Discord Developer Mode before running)
# ==============================================================================

GUILD_ID = 1587289455394553939  # Replace with the KODERA Discord Server ID

# Executive Board & Club Roles
PRESIDENT_ROLE_ID = 1587289522767659058
VP_ROLE_ID = 1587290314861711524
SECRETARY_ROLE_ID = 1587290261401112648
TREASURER_ROLE_ID = 1587290096476880956
BRANCH_LEAD_ROLE_ID = 1587290175065825562
MEMBER_ROLE_ID = 1587289814032453773

# Convenience tuple used across cogs for Executive Board permission checks.
# Zeros are ignored at runtime so unfilled placeholders won't accidentally match.
EXEC_BOARD_ROLE_IDS = (
    PRESIDENT_ROLE_ID,
    VP_ROLE_ID,
    SECRETARY_ROLE_ID,
    TREASURER_ROLE_ID,
)

# Users exempt from anti-nuke triggers (e.g., President, trusted tech leads).
# Server owner is always whitelisted automatically.
WHITELISTED_ADMIN_IDS: list[int] = [
    # 123456789012345678,
]


# ==============================================================================
# CHANNEL & CATEGORY IDs
# ==============================================================================

# --- INFORMATION ---
INFO_CATEGORY_ID = 1587289456329621544
WELCOME_CHANNEL_ID = 1587289456329621545
RULES_CHANNEL_ID = 1587289456329621546
ANNOUNCEMENTS_CHANNEL_ID = 1587289456329621547
EVENTS_CHANNEL_ID = 1587291995322191923

# --- GENERAL ---
GENERAL_CHAT_CHANNEL_ID = 1587289456329621549
INTRODUCTIONS_CHANNEL_ID = 1587289456329621550
RESOURCES_CHANNEL_ID = 1587289456329621551
PROJECT_SHOWCASE_CHANNEL_ID = 1587292335845285899
REAL_NAME_CHANNEL_ID = 1587302518596051025

# --- GIT & CORE ---
GIT_GITHUB_CHANNEL_ID = 1587292576677888123
CODE_HELP_CHANNEL_ID = 1587292596965871778

# --- AI • DS • ROBOTICS ---
AI_ROBOTICS_CHAT_CHANNEL_ID = 1587292871051182162
DATASETS_MODELS_CHANNEL_ID = 1587292895956959353
HARDWARE_IOT_CHANNEL_ID = 1587292918379454505

# --- CYBERSECURITY ---
CYBERSEC_CHAT_CHANNEL_ID = 1587293090043928748
CTF_LABS_CHANNEL_ID = 1587293120343711844
LINUX_NETWORKING_CHANNEL_ID = 1587293142451749015

# --- WEB DEVELOPMENT ---
WEBDEV_CHAT_CHANNEL_ID = 1587293374170402850
FRONTEND_UI_CHANNEL_ID = 1587293395548643388
BACKEND_HOSTING_CHANNEL_ID = 1587293414813335612

# --- VOICE LOUNGES ---
VOICE_GENERAL_LOUNGE_ID = 1587294027647164658
VOICE_STUDY_COWORKING_ID = 1587294076565201049
VOICE_STAGE_WORKSHOP_ID = 1587294144278171872
VOICE_BOARD_MEETING_ID = 1587294190910316564

# --- EXECUTIVE BOARD (Private) ---
BOARD_CHAT_CHANNEL_ID = 1587293669818376394
DOCS_FINANCES_CHANNEL_ID = 1587293690546626631
BOT_LOGS_CHANNEL_ID = 1587293713024024597

# Channels monitored by the smart link-to-embed reposter
LINK_EMBED_CHANNEL_IDS = {
    PROJECT_SHOWCASE_CHANNEL_ID,
    RESOURCES_CHANNEL_ID,
    DATASETS_MODELS_CHANNEL_ID,
    HARDWARE_IOT_CHANNEL_ID,
    CTF_LABS_CHANNEL_ID,
}


# ==============================================================================
# BRANDING & EMBED COLORS
# ==============================================================================

CLUB_NAME = "KODERA — The Coding Era"
CLUB_SUBTITLE = "Official IT Club • Shramik Shanti Campus, Chyasal, Lalitpur"

COLOR_PRIMARY = discord.Color.from_rgb(10, 25, 47)      # Deep dark navy
COLOR_CYAN = discord.Color.from_rgb(0, 212, 255)        # KODERA cyan accent
COLOR_SUCCESS = discord.Color.from_rgb(46, 204, 113)    # Clean green
COLOR_WARNING = discord.Color.from_rgb(241, 196, 15)    # Amber warning
COLOR_DANGER = discord.Color.from_rgb(231, 76, 60)      # Alert / mod red
COLOR_INFO = discord.Color.from_rgb(52, 152, 219)       # Neutral info blue


# ==============================================================================
# MODERATION, AUTOMOD & ANTI-NUKE SETTINGS
# ==============================================================================

DATABASE_PATH = "kodera.db"

# Auto-mod thresholds
SPAM_MESSAGE_LIMIT = 5       # Messages allowed within the window
SPAM_WINDOW_SECONDS = 5      # Rolling window for spam detection
SPAM_TIMEOUT_MINUTES = 5     # Timeout duration when spam triggers
MAX_MENTIONS_PER_MSG = 5     # User + role mentions allowed in one message
CAPS_MIN_LENGTH = 15         # Don't flag short acronyms like "HTML" or "SQL"
CAPS_RATIO_THRESHOLD = 0.75  # Flag if >75% of alphabetic chars are uppercase

# Add club-specific slurs or blocked terms here (checked case-insensitively as whole words/substrings)
BLOCKED_WORDS: list[str] = [
    "nigger",
    "nigga",
    "faggot",
    "retard",
    "chink",
    "kike",
]

# Anti-nuke thresholds (actions within ANTI_NUKE_WINDOW_SECONDS trigger lockdown)
ANTI_NUKE_WINDOW_SECONDS = 30
ANTI_NUKE_CHANNEL_THRESHOLD = 3
ANTI_NUKE_ROLE_THRESHOLD = 3
ANTI_NUKE_BAN_KICK_THRESHOLD = 3
