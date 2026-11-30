"""State and union territory knowledge shared by retrieval and case guidance."""

import json
from functools import lru_cache
from pathlib import Path

from app.case.models import IndianState, STATE_NAME_MAP


RESEARCH_DIR = Path(__file__).resolve().parents[2] / "knowledge" / "workersaathi" / "json"


@lru_cache
def load_state_knowledge(directory: Path = RESEARCH_DIR) -> dict:
    path = directory / "state_knowledge.json"
    if not path.is_file():
        return {"replaces": [], "items": []}
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_state(name: str) -> str:
    cleaned = " ".join((name or "").split()).casefold()
    if cleaned in STATE_NAME_MAP:
        return STATE_NAME_MAP[cleaned].value
    return next((state.value for state in IndianState if state.value.casefold() == cleaned), name)


def state_knowledge_for(state: str, *, issue: str = "", worker_type: str = "") -> list[dict]:
    state = normalize_state(state)
    return [
        item for item in load_state_knowledge()["items"]
        if item["state"] == state
        and (not issue or issue in item["issue_categories"])
        and (not worker_type or worker_type in item["worker_types"] or "all_workers" in item["worker_types"])
    ]
