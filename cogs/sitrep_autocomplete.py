from __future__ import annotations

from pathlib import Path
import yaml
import discord
from discord.ext import commands
from discord import app_commands

CONFIG_PATH = Path("config/topics.yaml")

def _load_topics():
    data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8")) or {}
    topics = data.get("topics") or {}
    return {k: v for k, v in topics.items() if isinstance(v, dict)}

class SitrepHelpers(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @app_commands.command(name="sitrep_topics", description="List enabled topics and their channel targets.")
    async def sitrep_topics(self, interaction: discord.Interaction):
        try:
            topics = _load_topics()
        except Exception as e:
            return await interaction.response.send_message(f"Failed to read topics.yaml: {e}", ephemeral=True)
        enabled = [(k, v) for k, v in topics.items() if v.get("enabled", True)]
        enabled.sort(key=lambda kv: kv[0])
        if not enabled:
            return await interaction.response.send_message("No enabled topics found.", ephemeral=True)
        lines = [f"• `{k}` → <#{v.get('channel_id')}>" for k, v in enabled]
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="sitrep_reload_config", description="Reload topics.yaml (admin only)")
    async def sitrep_reload_config(self, interaction: discord.Interaction):
        perms = interaction.user.guild_permissions
        if not (perms.administrator or perms.manage_guild):
            return await interaction.response.send_message("You need **Manage Server** to do that.", ephemeral=True)
        # Main cog hot-loads the file on each command; acknowledge action
        await interaction.response.send_message("Config reload acknowledged. New reads will use the updated file.", ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(SitrepHelpers(bot))