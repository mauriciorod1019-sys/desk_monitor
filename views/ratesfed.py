"""Rates & Fed Pricing: central banks, futures-implied Fed path, and Kalshi prediction-market odds side by side."""
from __future__ import annotations

from views.hubs import hub


def render(demo: bool) -> None:
    hub(demo, "Rates & Fed Pricing", "Where each central bank stands, what fed funds futures price for the Fed, and "
        "what real-money prediction markets say - disagreements between the two are where the debate is.", None,
        [("🏦 Central banks & futures", "rates"), ("🎲 Prediction markets", "predictions")])
