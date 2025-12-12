from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
import yaml, re, pytz

from .poster import post_handler

TZ_UTC = pytz.timezone("UTC")

def parse_cron(spec: str):
    """
    Accepts strings like "Mon 14:00 UTC" or "Daily 16:00 UTC".
    Returns CronTrigger kwargs for UTC scheduling.
    """
    spec = spec.strip()
    # Handle "Daily HH:MM UTC"
    m_daily = re.match(r"Daily\s+(\d{1,2}):(\d{2})\s+UTC", spec, re.I)
    if m_daily:
        return dict(hour=int(m_daily.group(1)), minute=int(m_daily.group(2)), timezone=TZ_UTC)

    # Handle "Mon 14:00 UTC"
    m = re.match(r"(\w{3})\s+(\d{1,2}):(\d{2})\s+UTC", spec, re.I)
    if not m:
        raise ValueError(f"Bad schedule: {spec}")
    dow, hh, mm = m.group(1).lower(), int(m.group(2)), int(m.group(3))
    # map 3-letter names to APScheduler (mon..sun)
    valid = {"mon","tue","wed","thu","fri","sat","sun"}
    if dow not in valid:
        raise ValueError(f"Bad day-of-week in: {spec}")
    return dict(day_of_week=dow, hour=hh, minute=mm, timezone=TZ_UTC)

def load_topics(path="topics.yaml"):
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}

def register_jobs(bot, scheduler: AsyncIOScheduler):
    cfg = load_topics()
    globals_cfg = cfg.get("global", {})
    topics = cfg.get("topics", {})

    for slug, t in topics.items():
        if not t.get("enabled"):
            continue
        channel_id = int(t["channel_id"])
        schedules = t.get("schedule")
        if schedules is None:
            schedules = []
        if len(schedules) == 0:
            # fallback to global default unless explicitly []
            schedules = globals_cfg.get("default_schedule", [])

        for spec in schedules:
            trig_kwargs = parse_cron(spec)
            trigger = CronTrigger(**trig_kwargs)
            job_id = f"{slug}:{spec}"
            scheduler.add_job(
                post_handler, trigger, id=job_id,
                args=[bot, slug, channel_id, t, globals_cfg],
                replace_existing=True, misfire_grace_time=120
            )

