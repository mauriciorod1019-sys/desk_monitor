"""Technicals & Seasonality: the Trend Reset (ROC) scanner and calendar seasonality on one page."""
from __future__ import annotations

from views.hubs import hub


def render(demo: bool) -> None:
    hub(demo, "Technicals & Seasonality", "Price-based tools: the Trend Reset scanner (momentum that has cooled off "
        "inside an uptrend) and seasonality (how each month has behaved historically).", "technicals",
        [(":material/trending_up: Trend reset (ROC)", "roc"), (":material/calendar_month: Seasonality", "seasonality")])
