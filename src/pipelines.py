# src/pipelines.py
import asyncio
from datetime import datetime

# ---- Dummy fetchers (swap with real sources later) ----

async def fetch_conflict_metrics(topic_cfg):
    await asyncio.sleep(0.05)
    # Could branch by topic_cfg to shape data differently
    return {
        "period": "last_7_days",
        "total_events": 12,
        "battles": 2,
        "remote_violence": 7,
        "protests": 3,
        "top_regions": [
            {"name": "Example Oblast", "events": 6, "wow_change_pct": 50}
        ],
        "summary_text": "Localized increase around Example Oblast; moderate escalation."
    }

async def fetch_risk_indices(topic_cfg):
    await asyncio.sleep(0.03)
    return [
        {"country": "Ukraine", "index_name": "GeoRisk", "current_value": 72, "prev_value": 65, "change": 7, "classification": "elevated"}
    ]

async def fetch_key_events(topic_cfg):
    await asyncio.sleep(0.03)
    return [
        {
            "title": "Imagery confirms localized strike",
            "summary_bullets": ["Damage near X", "No reported casualties"],
            "local_source_url": "https://local.example",
            "intl_source_url": "https://intl.example",
            "time": datetime.utcnow().isoformat()
        }
    ]

# ---- Orchestrator ----

async def build_structured_sitrep(topic_id: str, topic_cfg: dict) -> dict:
    """
    Build a structured Sit-Rep object, independent of rendering.
    Branch by topic to include proper sections; reuse core fields.
    """
    # Example: swap sections by topic if you want different dashboards
    include_conflict = topic_cfg.get("include_conflict", True)
    include_risk = topic_cfg.get("include_risk", True)
    include_events = topic_cfg.get("include_events", True)

    conflict = await fetch_conflict_metrics(topic_cfg) if include_conflict else {}
    risks = await fetch_risk_indices(topic_cfg) if include_risk else []
    events = await fetch_key_events(topic_cfg) if include_events else []

    sitrep = {
        "topic_id": topic_id,
        "date_utc": datetime.utcnow().isoformat(),
        "conflict_metrics": conflict,
        "risk_indices": risks,
        "key_events": events,
        "implications": [
            "Energy transit risk may rise.",
            "Regional politics likely harden."
        ],
        "discussion_questions": [
            "What counter-moves are most likely?",
            "Are energy markets pricing this correctly?"
        ],
        "full_report_url": None
    }
    return sitrep
