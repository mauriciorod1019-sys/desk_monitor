"""Currency Strength: the 8-major strength matrix and the regional world map."""
from __future__ import annotations

from views.hubs import hub


def render(demo: bool) -> None:
    hub(demo, "Currency Strength", "Each major scored against the other seven, then the same read on a world map with "
        "regional news.", None, [("💱 Strength matrix", "fxstrength"), ("🌍 World map", "worldmap")])
