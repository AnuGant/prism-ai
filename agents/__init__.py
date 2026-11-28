"""Deterministic stand-ins for the four research agents."""

import json
from pathlib import Path
from typing import cast

from state import ResearchState


def load_sample_state() -> ResearchState:
    path = Path(__file__).resolve().parents[1] / "fixtures" / "sample_state.json"
    return cast(ResearchState, json.loads(path.read_text(encoding="utf-8")))
