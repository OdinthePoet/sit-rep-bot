import os
from typing import Dict, Any, List
from discord import Embed

from .state import quota_ok_and_increment

DRY = os.getenv("DRY_RUN", "0") == "1"
OPS_CHANNEL_ID = int(os.getenv("OPS_CHANNEL_ID", "0"))

def render_post(slug: str, topic_cfg: Dict[str, Any]) -> List[Embed]:
    """
    Placeholder renderer.
    Replace with your real content generator later.
    For now, it shows the topic name and which sections would be posted.
    """
    title = slug.replace("_", " ").title()
    sections = (topic_cfg.get("post_template", {}) or {}).get("sections", [])
    desc = "Sections queued:\n- " + "\n- ".join(sections) if sections else "No sections specified."
    e = Embed(title=title, description=desc)
    return [e]

async def post_handler(bot, slug: str, channel_id: int, topic_cfg: Dict[str, Any], globals_cfg: Dict[str, Any]):
    daily_limit = int(globals_cfg.get("daily_post_limit_per_channel", 3))

    # enforce per-channel daily quota
    if not quota_ok_and_increment(channel_id, daily_limit):
        if OPS_CHANNEL_ID:
            ops = bot.get_channel(OPS_CHANNEL_ID) or await bot.fetch_channel(OPS_CHANNEL_ID)
            await ops.send(f"⏱️ Quota reached for <#{channel_id}>; skipping `{slug}`.")
        return

    embeds = render_post(slug, topic_cfg)

    # Resolve target channel
    target = bot.get_channel(int(channel_id)) or await bot.fetch_channel(int(channel_id))

    if DRY:
        # divert to ops channel during dry runs
        if OPS_CHANNEL_ID:
            ops = bot.get_channel(OPS_CHANNEL_ID) or await bot.fetch_channel(OPS_CHANNEL_ID)
            await ops.send(content=f"[DRY RUN] {slug} → <#{channel_id}>", embeds=embeds[:10])
        else:
            # if no ops channel set, tag the target but label it clearly as DRY
            await target.send(content=f"[DRY RUN] {slug}", embeds=embeds[:10])
    else:
        await target.send(embeds=embeds[:10])

