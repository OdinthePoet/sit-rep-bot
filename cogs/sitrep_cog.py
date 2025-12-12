# cogs/sitrep_cog.py
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple, Optional

import yaml
import pytz
import discord
from discord import app_commands
from discord.ext import commands
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger

from cogs.state import quota_ok_and_increment
from src.render import sitrep_to_embed
from src.pipelines import build_structured_sitrep
from src.llm import summarize_sitrep, explain_metric

CONFIG_PATH = Path("config/topics.yaml")
TZ_UTC = pytz.timezone("UTC")


def parse_cron(spec: str) -> Dict:
    """Accepts 'Daily HH:MM UTC' or 'Mon 14:00 UTC'."""
    s = spec.strip()
    m = re.match(r"(?i)^daily\s+(\d{1,2}):(\d{2})\s+utc$", s)
    if m:
        return dict(hour=int(m.group(1)), minute=int(m.group(2)), timezone=TZ_UTC)
    m = re.match(r"(?i)^(mon|tue|wed|thu|fri|sat|sun)\s+(\d{1,2}):(\d{2})\s+utc$", s)
    if not m:
        raise ValueError(f"Bad schedule: {spec}")
    dow, hh, mm = m.group(1).lower(), int(m.group(2)), int(m.group(3))
    return dict(day_of_week=dow, hour=hh, minute=mm, timezone=TZ_UTC)


class TopicConfig:
    """Hot-load topics + provide simple search for autocomplete."""
    def __init__(self, path: Path):
        self.path = path
        self._cfg: Dict = {}
        self._topics: Dict[str, dict] = {}

    def load(self) -> None:
        data = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
        self._cfg = data
        topics = data.get("topics") or {}
        self._topics = {str(k): v for k, v in topics.items() if isinstance(v, dict) and "channel_id" in v}

    @property
    def cfg(self) -> Dict:
        return self._cfg

    @property
    def topics(self) -> Dict[str, dict]:
        return self._topics

    def search(self, q: str, limit: int = 25) -> List[str]:
        q = (q or "").strip().lower()
        keys = [k for k, v in self._topics.items() if v.get("enabled", True)]
        if not q:
            return sorted(keys)[:limit]
        starts = sorted([k for k in keys if k.lower().startswith(q)])
        contains = sorted([k for k in keys if q in k.lower() and k not in starts])
        return (starts + contains)[:limit]


class SitRepCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.scheduler = AsyncIOScheduler()
        self.topics = TopicConfig(CONFIG_PATH)
        self.topics.load()
        self._scheduler_started = False

    @commands.Cog.listener()
    async def on_ready(self):
        try:
            await self.bot.tree.sync()
        except Exception:
            pass
        if not self._scheduler_started:
            self._register_jobs()
            self.scheduler.start()
            self._scheduler_started = True
            print("Scheduler started and jobs registered from config/topics.yaml")

    # ---------- scheduling ----------
    def _register_jobs(self):
        cfg = self.topics.cfg
        default_sched = (cfg.get("global") or {}).get("default_schedule", [])
        for slug, t in self.topics.topics.items():
            if not t.get("enabled", True):
                continue
            channel_id = int(t["channel_id"])
            schedules = t.get("schedule") or default_sched
            for spec in schedules:
                try:
                    trig = CronTrigger(**parse_cron(spec))
                except Exception as e:
                    print(f"[{slug}] bad schedule '{spec}': {e}")
                    continue
                job_id = f"{slug}:{spec}"
                self.scheduler.add_job(
                    self._post_topic_job,
                    trigger=trig,
                    id=job_id,
                    args=[slug, channel_id],
                    replace_existing=True,
                    misfire_grace_time=120,
                )

    async def _build_structured_and_embed(self, slug: str, tcfg: dict) -> Tuple[Optional[discord.Embed], Optional[str]]:
        """
        Returns (embed, err_msg). err_msg is None on success.
        Why: keep channels clean even if LLM/data fails.
        """
        try:
            structured = await build_structured_sitrep(slug, tcfg)
            try:
                summary = await summarize_sitrep(structured)
            except Exception as e:
                summary = f"(summary unavailable: {e})"
            cm = structured.get("conflict_metrics") or {}
            cm["summary_text"] = summary
            structured["conflict_metrics"] = cm
            embed = sitrep_to_embed(structured)
            return embed, None
        except Exception as e:
            fallback = {
                "title": slug.replace("_", " ").title(),
                "timestamp": __import__("datetime").datetime.utcnow().isoformat() + "Z",
                "key_developments": ["Data source unavailable. Showing minimal placeholder."],
                "implications": ["Verify API keys / network.", "Retry shortly."],
                "conflict_metrics": {"summary_text": f"(fallback due to error: {e})"},
            }
            try:
                embed = sitrep_to_embed(fallback)
            except Exception:
                embed = None
            return embed, f"⚠️ Sit-Rep fallback used: {e}"

    async def _post_topic_job(self, slug: str, channel_id: int):
        try:
            globals_cfg = self.topics.cfg.get("global", {})
            daily_limit = int(globals_cfg.get("daily_post_limit_per_channel", 3))
            if not quota_ok_and_increment(channel_id, daily_limit):
                print(f"[quota] skip {slug} -> {channel_id}")
                return

            topic_cfg = self.topics.topics.get(slug, {})
            if not topic_cfg.get("enabled", True):
                return

            embed, err = await self._build_structured_and_embed(slug, topic_cfg)
            channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
            if embed:
                await channel.send(embed=embed)
            else:
                await channel.send("⚠️ Sit-Rep unavailable due to a transient error. Will retry next run.")
            if err:
                print(f"[posted with fallback] {slug} -> {channel_id}: {err}")
            else:
                print(f"[posted] {slug} -> {channel_id}")
        except Exception as e:
            print(f"[error] job {slug}: {e}")
            try:
                channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
                await channel.send("⚠️ Sit-Rep unavailable due to a transient error. Will retry next run.")
            except Exception:
                pass

    # ---------- autocomplete ----------
    async def _topic_ac(self, interaction: discord.Interaction, current: str):
        try:
            self.topics.load()  # cheap hot-read to keep choices fresh
        except Exception:
            pass
        keys = self.topics.search(current, limit=25)
        return [app_commands.Choice(name=k.replace("_", " "), value=k) for k in keys]

    # ---------- commands ----------
    @app_commands.command(name="sitrep_latest", description="Generate the latest Sit-Rep for a topic and post it here.")
    @app_commands.describe(topic="Topic ID from config/topics.yaml (autocomplete)")
    @app_commands.autocomplete(topic=_topic_ac)
    async def sitrep_latest(self, interaction: discord.Interaction, topic: str):
        await interaction.response.defer(thinking=True)
        tcfg = self.topics.topics.get(topic)
        if not tcfg or not tcfg.get("enabled", True):
            valid = ", ".join(self.topics.search("", limit=10)) or "(none)"
            return await interaction.followup.send(
                f"Unknown/disabled topic `{topic}`. Try: {valid}", ephemeral=True
            )
        embed, err = await self._build_structured_and_embed(topic, tcfg)
        if embed:
            await interaction.followup.send(embed=embed)
        else:
            await interaction.followup.send(err or "⚠️ Error building Sit-Rep.", ephemeral=True)

    @app_commands.command(name="sitrep_explain", description="Explain a metric/index and why it matters.")
    @app_commands.describe(metric="e.g., 'Geopolitical Risk Index', 'Brent crude', '10Y yield'")
    async def sitrep_explain(self, interaction: discord.Interaction, metric: str):
        await interaction.response.defer(thinking=True)
        try:
            text = await explain_metric(metric)
            await interaction.followup.send(f"**{metric} — Why it matters**\n{text}")
        except Exception as e:
            await interaction.followup.send(f"⚠️ Error: `{e}`", ephemeral=True)

    # ---------- admin test commands (no schedule edits) ----------
    @app_commands.command(name="post_now", description="Admin: post a topic to its configured channel immediately.")
    @app_commands.describe(topic="Topic ID from config/topics.yaml (autocomplete)")
    @app_commands.autocomplete(topic=_topic_ac)
    async def post_now(self, interaction: discord.Interaction, topic: str):
        perms = interaction.user.guild_permissions
        if not (perms.administrator or perms.manage_guild):
            return await interaction.response.send_message("You need **Manage Server** to use this.", ephemeral=True)

        await interaction.response.defer(thinking=True, ephemeral=True)
        tcfg = self.topics.topics.get(topic)
        if not tcfg or not tcfg.get("enabled", True):
            return await interaction.followup.send(f"Unknown/disabled topic `{topic}`.", ephemeral=True)

        channel_id = int(tcfg["channel_id"])
        embed, err = await self._build_structured_and_embed(topic, tcfg)
        channel = self.bot.get_channel(channel_id) or await self.bot.fetch_channel(channel_id)
        if embed:
            await channel.send(embed=embed)
            msg = f"Posted `{topic}` to <#{channel_id}>"
            if err:
                msg += f" (fallback: {err})"
            return await interaction.followup.send(msg, ephemeral=True)
        else:
            return await interaction.followup.send(err or "Failed to build embed.", ephemeral=True)

    @app_commands.command(name="post_here", description="Post a topic sitrep into THIS channel (for testing).")
    @app_commands.describe(topic="Topic ID from config/topics.yaml (autocomplete)")
    @app_commands.autocomplete(topic=_topic_ac)
    async def post_here(self, interaction: discord.Interaction, topic: str):
        await interaction.response.defer(thinking=True)
        tcfg = self.topics.topics.get(topic)
        if not tcfg or not tcfg.get("enabled", True):
            return await interaction.followup.send(f"Unknown/disabled topic `{topic}`.", ephemeral=True)

        embed, err = await self._build_structured_and_embed(topic, tcfg)
        if embed:
            await interaction.channel.send(embed=embed)
            if err:
                await interaction.followup.send(f"Posted with fallback: {err}", ephemeral=True)
            else:
                await interaction.followup.send("Posted.", ephemeral=True)
        else:
            await interaction.followup.send(err or "Failed to build embed.", ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(SitRepCog(bot))

