"""Navigation layout. Desk View = the institutional market terminal only; Study Mode adds the Prep & Learn pages."""
from __future__ import annotations

MODES = ("Desk View", "Study Mode")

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
                    ("performance", "Performance", ":material/insights:", "performance")],
    "Prep & Learn": [("today", "Today", ":material/today:", "today"),
                     ("plan", "Game Plan", ":material/flag:", "plan"),
                     ("interview", "Interview Prep", ":material/record_voice_over:", "interview"),
                     ("learn", "Learn & Glossary", ":material/school:", "learn")],
}
STUDY_GROUPS = ("Prep & Learn",)


PREFS = __import__("pathlib").Path(__file__).resolve().parent / "data" / "ui_prefs.json"


def saved_mode(default: str) -> str:
    """Last mode you picked (survives browser refreshes), so refreshing on Today doesn't bounce you to Desk View."""
    import json
    try:
        m = json.loads(PREFS.read_text()).get("mode")
        return m if m in MODES else default
    except (OSError, ValueError):
        return default


def save_mode(mode: str) -> None:
    import json
    try:
        PREFS.parent.mkdir(exist_ok=True)
        PREFS.write_text(json.dumps({"mode": mode}))
    except OSError:
        pass                                     # read-only deploys just fall back to the default each session


def visible(mode: str) -> dict[str, list[tuple[str, str, str, str]]]:
    study = mode == "Study Mode"
    return {g: p for g, p in GROUPS.items() if study or g not in STUDY_GROUPS}
