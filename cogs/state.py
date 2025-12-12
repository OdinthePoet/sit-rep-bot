import json, os, datetime as dt
from pathlib import Path

STATE_PATH = Path(os.getenv("STATE_PATH", "data/state.json"))
STATE_PATH.parent.mkdir(parents=True, exist_ok=True)

def _load():
    if STATE_PATH.exists():
        try:
            return json.loads(STATE_PATH.read_text())
        except Exception:
            return {}
    return {}

def _save(state):
    STATE_PATH.write_text(json.dumps(state))

def today_key():
    # Use UTC by design (your topics.yaml times are expressed in UTC)
    return dt.datetime.utcnow().strftime("%Y-%m-%d")

def quota_ok_and_increment(channel_id: int, daily_limit: int) -> bool:
    """
    Returns True if we can post (and increments the counter).
    Returns False if today's quota for that channel is already reached.
    """
    state = _load()
    day = today_key()
    state.setdefault("posts", {}).setdefault(day, {})
    count = int(state["posts"][day].get(str(channel_id), 0))
    if count >= int(daily_limit):
        return False
    state["posts"][day][str(channel_id)] = count + 1
    _save(state)
    return True
