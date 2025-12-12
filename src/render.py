# src/render.py
import discord
from datetime import datetime

MAX_FIELD_CHARS = 1024

def _short(text: str, limit: int = MAX_FIELD_CHARS) -> str:
    if text is None:
        return ""
    return text if len(text) <= limit else text[: limit - 3] + "..."

def _join(lines, sep="\n", limit=MAX_FIELD_CHARS):
    return _short(sep.join([l for l in lines if l]), limit)

def sitrep_to_embed(s: dict) -> discord.Embed:
    title = f"{s.get('topic_id','Sit-Rep').replace('_',' ').title()} — Sit-Rep {s.get('date_utc','')[:10]}"
    embed = discord.Embed(title=title, color=discord.Color.blue(), timestamp=datetime.utcnow())

    # Conflict snapshot
    cm = s.get("conflict_metrics") or {}
    if cm:
        lines = [
            f"Period: {cm.get('period','last_7_days')}",
            f"Total events: **{cm.get('total_events',0)}** (battles {cm.get('battles',0)}, remote {cm.get('remote_violence',0)}, protests {cm.get('protests',0)})"
        ]
        top = cm.get("top_regions") or []
        if top:
            lines.append(
                "Top regions: " + ", ".join([f"{r['name']} ({r['events']}, {r.get('wow_change_pct',0)}% WoW)" for r in top[:3]])
            )
        embed.add_field(name="Conflict snapshot", value=_join(lines), inline=False)

    # Risk indices
    risks = s.get("risk_indices") or []
    if risks:
        rlines = []
        for r in risks:
            delta = r.get("change", 0)
            arrow = "🔺" if delta > 0 else ("🔻" if delta < 0 else "→")
            rlines.append(f"{r['country']}: {r['index_name']} {r['current_value']} ({arrow}{abs(delta)}) — {r['classification']}")
        embed.add_field(name="Risk index moves", value=_join(rlines), inline=False)

    # Key events
    events = s.get("key_events") or []
    if events:
        elines = []
        for e in events[:3]:
            bullet = (e.get("summary_bullets") or [""])[0]
            elines.append(f"• {e['title']} — {bullet} [(Local)]({e.get('local_source_url','')}) | [(Intl)]({e.get('intl_source_url','')})")
        embed.add_field(name="Key developments", value=_join(elines), inline=False)

    # Implications
    if s.get("implications"):
        embed.add_field(name="Why this matters", value=_join([f"• {x}" for x in s["implications"]]), inline=False)

    # Discussion
    if s.get("discussion_questions"):
        embed.add_field(
            name="Discuss",
            value=_join([f"{i+1}. {q}" for i, q in enumerate(s["discussion_questions"])]),
            inline=False,
        )

    embed.set_footer(text="Data-driven Sit-Rep • Automated synthesis")
    return embed

