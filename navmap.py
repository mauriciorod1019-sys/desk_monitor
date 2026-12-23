"""Navigation layout for the market terminal."""
from __future__ import annotations

# group -> [(view module, title, material icon, url slug)]
GROUPS: dict[str, list[tuple[str, str, str, str]]] = {
    "Daily": [("briefing", "Morning Briefing", ":material/wb_sunny:", "briefing")],
    "Macro": [("pilot", "Macro Pilot", ":material/explore:", "pilot"),
              ("ratesfed", "Rates & Fed Pricing", ":material/account_balance:", "rates"),
              ("indicators", "Indicators", ":material/monitoring:", "indicators"),
              ("nowcasts", "Nowcasts & Stress", ":material/speed:", "nowcasts")],
    "Markets": [("bonds", "Bonds & Credit", ":material/stacked_line_chart:", "bonds"),
                ("fxhub", "Currency Strength", ":material/currency_exchange:", "fx"),
                ("cot", "COT Positioning", ":material/groups:", "cot"),
                ("technicals", "Technicals & Seasonality", ":material/trending_up:", "technicals")],
    "Desk Tools": [("desk", "Vol · Regime · Execution", ":material/tune:", "desk")],
    "Trade Ideas": [("opportunities", "Trade Ideas", ":material/my_location:", "opportunities"),
                    ("performance", "Performance", ":material/insights:", "performance"),
                    ("idealab", "Idea Lab", ":material/science:", "ideas")],
}
